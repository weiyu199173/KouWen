"""Real loopback Host, Capture and VAD + actual timeline JS driven in a DOM double."""
from contextlib import ExitStack
import http.client
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from threading import Event, Lock, Thread
from types import SimpleNamespace
from unittest.mock import patch

from desktop.host import Host, make_server
from desktop.voice import local_asr, mic
from desktop.voice.controller import FOLLOW_SILENT_END, SILENT_END
from desktop.voice.test_controller import LOUD, QUIET, wait
from desktop.voice.test_mic import PortAudio


def run(fail_close):
    driver = PortAudio()
    answers = iter(("你好虚空", "不要停止"))
    entered, allow_close = Event(), Event()
    close = driver.close
    driver.fail_close = fail_close

    def gated_close(**kwargs):
        entered.set()
        if not allow_close.wait(8):
            raise RuntimeError("fixture close wait expired")
        close(**kwargs)

    driver.close = gated_close

    class Decoder:
        def validate(self):
            pass

        def decode_pcm16(self, pcm):
            assert len(pcm) > 0
            return next(answers)

    def no_execution(*args, **kwargs):
        raise AssertionError("this fixture must never execute a desktop operation")

    with ExitStack() as stack, TemporaryDirectory(prefix="supervised-mic-") as tmp:
        markers = Path(tmp)
        stack.enter_context(patch.object(mic.Capture, "_active", Lock()))
        stack.enter_context(patch.object(mic.importlib, "import_module", return_value=driver))
        host = Host(SimpleNamespace(due=list), executor=no_execution, draft_executor=no_execution, timeline=True)
        with patch.object(local_asr, "LocalASR", return_value=Decoder()):
            host.configure_voice("unused-synthetic-model")
        server = stack.enter_context(make_server(host))
        worker = Thread(target=server.serve_forever, kwargs={"poll_interval": .02}, daemon=True)
        worker.start()

        def state():
            client = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=2)
            try:
                client.request("GET", "/api/state", headers={"X-Xukong-Key": server.token})
                response = client.getresponse()
                assert response.status == 200
                return json.loads(response.read())
            finally:
                client.close()

        script = Path(__file__).with_name("test_supervised_stop_receipt.cjs")
        env = dict(os.environ, XK_MIC_HTTP_ORIGIN=server.origin, XK_MIC_HTTP_TOKEN=server.token,
                   XK_MIC_MARKERS=tmp, XK_MIC_CLOSE_FAIL=str(int(fail_close)))
        process = None
        try:
            command = ["node", "--test", "--test-name-pattern=loopback Host", str(script)]
            process = subprocess.Popen(command, text=True, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            wait(lambda: (markers / "supervised").exists() or process.poll() is not None)
            if process.poll() is not None:
                out, _ = process.communicate()
                raise AssertionError(out)
            wait(lambda: host.voice.view()["stage"] == "wake")
            adc = 31.
            for silence, next_stage in ((SILENT_END, "instruction"), (FOLLOW_SILENT_END, "wake")):
                capture = host.voice._capture
                for frame in [LOUD]*6 + [QUIET]*silence:
                    with capture._cond:
                        driver.feed(frame, adc=adc)
                    adc += .03
                    wait(lambda: not capture._queue)
                wait(lambda: host.voice.view()["stage"] == next_stage)
            before = state()
            assert before["voiceDraft"]["text"] == "不要停止", "negated speech is a draft, not a stop"
            assert before["taskId"] is None and before["receipt"] is None
            (markers / "speech-verified").touch()
            assert entered.wait(3), "actual Esc did not start Host close"
            wait(lambda: (markers / "release-pending-verified").exists())
            assert state()["voice"]["stage"] == "releasing"
            allow_close.set()
            out, _ = process.communicate(timeout=8)
            print(out, end="")
            assert process.returncode == 0
            after = state()
            assert after["voice"]["stage"] == ("release_unknown" if fail_close else "off")
            assert after["taskId"] is None and after["receipt"] is None
            assert driver.names().count("open") == driver.names().count("close") == 1
        finally:
            allow_close.set()
            if process is not None and process.poll() is None:
                process.terminate()
                out, _ = process.communicate(timeout=3)
                print(out, end="")
            voice = host.mute_voice()
            if voice:
                voice.join(3)
            server.shutdown()
            worker.join(3)


if __name__ == "__main__":
    for fail_close in (False, True):
        run(fail_close)
