"""Actual Linux CLI and local HTTP with synthetic PCM, ASR and a DOM double."""
from contextlib import ExitStack, redirect_stdout
from io import StringIO
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event, Lock, Thread
from types import SimpleNamespace
from unittest.mock import patch

from desktop import host
from desktop.voice import local_asr, mic
from desktop.voice.controller import FOLLOW_SILENT_END, SILENT_END
from desktop.voice.test_controller import LOUD, QUIET, wait
from desktop.voice.test_mic import PortAudio


def run(recovery=False):
    audio = PortAudio()
    replies = iter(("你好虚空", "不要发送，改成手工核对"))
    dependencies_ready = Event()
    started, servers, errors = Event(), [], []
    make_server = host.make_server

    class Decoder:
        def __init__(self, model_dir):
            assert model_dir.name == "fixture-model"

        def validate(self):
            if recovery and not dependencies_ready.is_set():
                raise local_asr.ASRError("synthetic unavailable local model")

        def decode_pcm16(self, pcm):
            assert len(pcm) > 0
            return next(replies)

    def observe_server(core):
        server = make_server(core)
        servers.append(server)
        started.set()
        return server

    def main():
        try:
            host.main()
        except Exception as error:
            errors.append(error)
            started.set()

    with TemporaryDirectory(prefix="linux-dock-voice-") as tmp, ExitStack() as stack:
        root = Path(tmp)
        stack.enter_context(patch.object(sys, "argv", ["desktop.host", "--no-browser", "--profile",
                                                      str(root / "profile"), "--voice-model-dir",
                                                      str(root / "fixture-model")]))
        stack.enter_context(redirect_stdout(StringIO()))  # Never emit the real test session token
        stack.enter_context(patch.object(host, "make_server", observe_server))
        stack.enter_context(patch.object(local_asr, "LocalASR", Decoder))
        stack.enter_context(patch.object(mic.Capture, "_active", Lock()))
        stack.enter_context(patch.object(mic, "importlib", SimpleNamespace(import_module=lambda name: audio)))
        worker = Thread(target=main, daemon=True)
        worker.start()
        assert started.wait(2), "production entry did not bind its local server"
        assert not errors, errors
        server = servers[0]
        assert audio.names() == [], "CLI access alone must not open the microphone"
        env = dict(os.environ, XK_DOCK_HTTP_ORIGIN=server.origin, XK_DOCK_HTTP_TOKEN=server.token,
                   XK_DOCK_MARKERS=tmp)
        pattern = "Linux CLI mic recovery" if recovery else "Linux CLI loopback Host"
        command = ["node", "--test", "--test-name-pattern", pattern,
                   str(Path(__file__).with_name("test_voice_caption_tail.cjs"))]
        node = None
        output = ""
        try:
            node = subprocess.Popen(command, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            voice = server.core.voice
            if recovery:
                wait(lambda: (root / "restore-dependency").exists())
                assert not audio.names()
                dependencies_ready.set()
                (root / "dependency-restored").touch()
            wait(lambda: voice.view()["stage"] == "wake" or node.poll() is not None)
            adc = 31.
            turns = ((SILENT_END, "instruction"),) if recovery else (
                (SILENT_END, "instruction"), (FOLLOW_SILENT_END, "wake"))
            for cutoff, expected in turns:
                capture = voice._capture
                for frame in [LOUD] * 6 + [QUIET] * cutoff:
                    with capture._cond:
                        audio.feed(frame, adc=adc)
                    adc += .03
                    wait(lambda: not capture._queue)
                if expected == "instruction":
                    if not recovery:
                        wait(lambda: voice.view()["stage"] == expected)
                    wait(lambda: (root / "wake-displayed").exists())
            output, _ = node.communicate(timeout=6)
            if node.returncode != 0:
                raise AssertionError(output)
            assert voice.view()["stage"] == "off"
            assert audio.names().count("open") == audio.names().count("close") == 1
            assert not errors
        finally:
            if node is not None and node.poll() is None:
                node.terminate()
                output, _ = node.communicate(timeout=3)
            voice = server.core.mute_voice()
            if voice is not None:
                voice.join(3)
            server.shutdown()
            worker.join(3)
    print(output, end="")


if __name__ == "__main__":
    run("--recovery" in sys.argv[1:])
