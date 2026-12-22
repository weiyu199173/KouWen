"""Actual host exit wrapper + real VoiceController; all I/O devices substituted."""
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import monotonic, sleep
import unittest
from unittest.mock import patch

from desktop.assistant import Assistant
from desktop.grounding.test_order_pet_preview import channel, no_native
from desktop.host import Host, make_server, serve_native
from desktop.voice.controller import VoiceController
from desktop.voice.test_controller import wait


class DelayedClose:
    def __init__(self, mode):
        self.mode = mode
        self.stop, self.entered, self.finished, self.gate = (Event() for _ in range(4))
        self.close_calls = 0

    def read_chunk(self, timeout):
        self.stop.wait(min(.02, timeout))
        return None

    def request_stop(self):
        self.stop.set()

    def close(self):
        self.close_calls += 1
        self.entered.set()
        if self.mode == "raise":
            raise RuntimeError("fixture private device detail")
        assert self.gate.wait(4), "fixture left a driver thread blocked"
        self.finished.set()


class NativeVoiceExitTest(unittest.TestCase):
    def run_case(self, mode):
        temp = self.enterContext(TemporaryDirectory())
        mic = DelayedClose(mode)
        host = Host(Assistant(Path(temp)/"test.sqlite"), no_native, draft_executor=no_native)
        voice = host.voice = VoiceController(lambda _: mic, lambda _: None, None, None)
        self.assertTrue(voice.toggle())
        wait(lambda: voice.view()["stage"] == "wake")
        stopper = None
        if mode == "ok":
            def allow_when_entered():
                if mic.entered.wait(2):
                    # Outlast the HTTP shutdown poll, but stay within voice budget.
                    sleep(.15)
                    mic.gate.set()
            stopper=Thread(target=allow_when_entered, daemon=True)
            stopper.start()
        log=StringIO()
        started=monotonic()
        try:
            with make_server(host) as server:
                start=server.serve_forever
                server.serve_forever=lambda: start(poll_interval=.01)
                def platform_runner(server):
                    self.assertEqual(channel(server)("/api/state")[0],200)
                    self.assertFalse(host.stop_current())
                    self.assertFalse(mic.stop.is_set(), "task Stop must not mute the microphone")
                    self.assertFalse(mic.entered.is_set(), "exit wait starts after real runner returns")
                    return 4
                with redirect_stderr(log), patch("desktop.host._VOICE_SHUTDOWN_BUDGET_S",.5 if mode=="ok" else .06):
                    self.assertEqual(serve_native(server,platform_runner),4)
                self.assertLess(monotonic()-started,1.5)
                self.assertTrue(mic.entered.is_set())
                self.assertEqual(mic.close_calls,1)
                self.assertIsNone(host.snapshot()["receipt"],"a microphone close is never an operation receipt")
                self.assertNotIn("fixture private device detail",log.getvalue())
                if mode=="ok":
                    self.assertEqual(log.getvalue(),"")
                    self.assertTrue(mic.finished.is_set(), "known close was waited for")
                    self.assertEqual(voice.view()["stage"],"off")
                else:
                    self.assertEqual(log.getvalue().count("未能确认麦克风已释放"),1)
                    self.assertFalse(mic.finished.is_set())
                    self.assertEqual(voice.view()["stage"],"releasing" if mode=="timeout" else "release_unknown")
        finally:
            mic.gate.set()
            worker=voice.mute()
            if worker:
                worker.join(2)
                self.assertFalse(worker.is_alive())
            if stopper:
                stopper.join(2)
            self.assertEqual(mic.close_calls,1,"no cleanup retry")

    def test_waits_for_existing_confirmation_after_runner_returns(self):
        self.run_case("ok")

    def test_timeout_is_unknown_without_a_second_close_or_task_receipt(self):
        self.run_case("timeout")

    def test_worker_return_with_release_failure_is_not_confirmed(self):
        self.run_case("raise")

    def test_plain_stop_and_shutdown_admission_do_not_wait_for_voice(self):
        with TemporaryDirectory() as temp:
            mic=DelayedClose("timeout")
            host=Host(Assistant(Path(temp)/"test.sqlite"),no_native,draft_executor=no_native)
            voice=host.voice=VoiceController(lambda _: mic,lambda _:None,None,None)
            voice.toggle()
            wait(lambda:voice.view()["stage"]=="wake")
            log=StringIO()
            try:
                with redirect_stderr(log):
                    self.assertIsNone(host.begin_shutdown())
                self.assertTrue(mic.entered.wait(1))
                self.assertFalse(mic.finished.is_set())
                self.assertEqual(log.getvalue(),"")
                self.assertIsNone(host.snapshot()["receipt"])
            finally:
                mic.gate.set()
                worker=voice.mute()
                if worker: worker.join(2)


if __name__=="__main__":
    unittest.main()
