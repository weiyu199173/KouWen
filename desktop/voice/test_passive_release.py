"""Passive microphone release receipts, with no physical microphone."""
from threading import Event, Lock
import unittest
from unittest.mock import Mock, patch

from . import mic
from .controller import VoiceController
from .test_controller import Mic, wait
from .test_mic import PortAudio


class PassiveReleaseTests(unittest.TestCase):
    def controller(self, start):
        return VoiceController(start, self.fail, self.fail, self.fail,
                               start_dictation_capture=self.fail, deliver_dictation=self.fail)

    def assert_locked(self, voice):
        state = voice.view()
        self.assertEqual(state["stage"], "release_unknown")
        self.assertTrue(state["active"])
        self.assertIn("未确认", state["hint"])
        voice.mute()
        self.assertFalse(voice.toggle())
        self.assertFalse(voice.start_dictation())
        self.assertEqual(voice.view(), state)

    def test_failure_after_mute_keeps_real_capture_slot_and_warning(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from desktop.assistant import Assistant
        from desktop.host import Host

        self.enterContext(patch.object(mic.Capture, "_active", Lock()))
        audio = PortAudio()
        audio.fail_close = True

        def start(event):
            with patch.object(mic.importlib, "import_module", return_value=audio):
                return mic.Capture.start(authorized=True, cancelled=event)

        folder = self.enterContext(TemporaryDirectory())
        core = Host(Assistant(Path(folder) / "session.db"))
        voice = core.voice = self.controller(start)
        def change_capture(enabled):
            return _post(core, {"kind":"voice_capture", "enabled":enabled,
                                "captureRevision":voice.view()["captureRevision"]})

        try:
            self.assertEqual(change_capture(True), (200, {"ok":True}))
            wait(lambda: voice.view()["stage"] == "wake")
            worker = voice._thread
            self.assertEqual(change_capture(False), (200, {"ok":True}))
            worker.join(2)
            self.assertFalse(worker.is_alive())
            self.assertTrue(audio.closed)  # Python wrapper, not a hardware receipt
            self.assert_locked(voice)
            self.assertIn("系统麦克风", voice.view()["hint"])
            self.assertNotIn("private fixture", voice.view()["hint"])
            for enabled in (False, True):
                self.assertEqual(change_capture(enabled), (409, {"ok":False}))
            self.assertEqual(_post(core, {"kind":"text", "text":"你能做什么"}), (200, {"ok":True}))
            self.assertEqual(core.phase, "done")  # local typed help is still available
            self.assertEqual(voice.view()["stage"], "release_unknown")
            self.assertEqual(audio.names().count("close"), 1)
            self.assertEqual(audio.names().count("open"), 1)
            self.assertTrue(mic.Capture._active.locked())
        finally:
            worker = voice.mute()
            if worker is not None:
                worker.join(2)

    def test_cancelled_permission_grant_with_failed_cleanup_is_not_off(self):
        entered, resume = Event(), Event()

        def start(event):
            entered.set()
            resume.wait(2)
            raise mic.MicrophoneTeardownError("private device name")

        voice = self.controller(start)
        voice.toggle()
        self.assertTrue(entered.wait(2))
        worker = voice.mute()
        resume.set()
        worker.join(2)
        self.assert_locked(voice)
        self.assertNotIn("private device name", voice.view()["hint"])

    def test_pending_close_blocks_reopen_then_success_allows_fresh_start(self):
        entered, resume = Event(), Event()
        first, second = Mic(), Mic()

        def close():
            entered.set()
            resume.wait(2)

        first.close = close
        start = Mock(side_effect=[first, second])
        voice = self.controller(start)
        voice.toggle()
        wait(lambda: voice.view()["stage"] == "wake")
        worker = voice.mute()
        try:
            self.assertTrue(entered.wait(2))
            self.assertEqual(voice.view()["stage"], "releasing")
            self.assertFalse(voice.toggle())
            self.assertFalse(voice.start_dictation())
        finally:
            resume.set()
            worker.join(2)
        self.assertEqual(voice.view()["stage"], "off")
        self.assertIn("已关闭", voice.view()["hint"])
        self.assertTrue(voice.toggle())
        wait(lambda: voice.view()["stage"] == "wake")
        voice.mute().join(2)
        self.assertEqual(start.call_count, 2)


def _post(core, command):
    """Exercise the authenticated local HTTP handler without opening a socket."""
    from email.message import Message
    from io import BytesIO
    import json
    from types import SimpleNamespace
    from desktop.host import Handler

    body = json.dumps(command).encode("utf-8")
    h = object.__new__(Handler)
    h.server = SimpleNamespace(core=core, origin="http://127.0.0.1:29183", token="fixture-local-only")
    h.headers = Message()
    for field, value in (
        ("Host", "127.0.0.1:29183"), ("Origin", h.server.origin),
        ("X-Xukong-Key", h.server.token), ("Content-Type", "application/json"),
        ("Content-Length", str(len(body))),
    ):
        h.headers[field] = value
    h.path, h.request_version, h.command = "/api/command", "HTTP/1.1", "POST"
    h.requestline = "POST /api/command HTTP/1.1"
    h.connection = SimpleNamespace(settimeout=lambda _: None)
    h.rfile, h.wfile = BytesIO(body), BytesIO()
    h.do_POST()
    header, value = h.wfile.getvalue().split(b"\r\n\r\n", 1)
    return int(header.split(b" ", 2)[1]), json.loads(value)


class PassiveReleaseHostTests(unittest.TestCase):
    def request(self, core, enabled, revision=None):
        if revision is None:
            revision=core.voice.view()["captureRevision"]
        return _post(core, {"kind":"voice_capture", "enabled":enabled, "captureRevision":revision})

    def test_generation_keeps_closed_and_new_captures_safe(self):
        from desktop.host import Host, PendingTask

        closing, release = Event(), Event()
        first, second = Mic(), Mic()
        start = Mock(side_effect=[first, second])
        original_close = first.close

        def close():
            closing.set()
            if not release.wait(3):
                raise RuntimeError("test close gate not released")
            original_close()

        first.close = close
        core = Host(None)
        voice = core.voice = VoiceController(start, self.fail, self.fail, self.fail)
        denied = (409, {"ok":False})
        accepted = (200, {"ok":True})
        try:
            original_revision = voice.view()["captureRevision"]
            self.assertEqual(self.request(core, False), denied)
            self.assertEqual(self.request(core, 1), denied)
            self.assertEqual(_post(core, {"kind":"voice"}), denied)
            self.assertEqual(self.request(core, True), accepted)
            wait(lambda: voice.view()["stage"] == "wake")
            starting = voice.view()["captureRevision"]
            self.assertNotEqual(starting, original_revision)
            self.assertEqual(self.request(core, True, original_revision), denied)
            worker = voice._thread
            self.assertEqual(self.request(core, False, starting), accepted)
            self.assertTrue(closing.wait(2))
            self.assertEqual(voice.view()["stage"], "releasing")
            self.assertEqual(self.request(core, True), denied)
            core.task = PendingTask("scoped-stop-fixture", "editor_draft", ())
            core.phase = "acting"
            self.assertEqual(_post(core, {"kind":"stop", "taskId":core.task.id}), accepted)
            self.assertTrue(core.cancel.is_set())
            self.assertEqual(voice.view()["stage"], "releasing")
            release.set()
            worker.join(2)
            self.assertFalse(worker.is_alive())
            self.assertEqual(voice.view()["stage"], "off")
            self.assertEqual(self.request(core, False, starting), denied)
            self.assertEqual(self.request(core, False), denied)
            self.assertEqual(start.call_count, 1)
            self.assertEqual(self.request(core, True), accepted)
            wait(lambda: voice.view()["stage"] == "wake")
            self.assertEqual(self.request(core, False, starting), denied)
            self.assertEqual(voice.view()["stage"], "wake")
            self.assertEqual(start.call_count, 2)
        finally:
            release.set()
            worker = voice.mute()
            if worker is not None:
                worker.join(3)

    def test_unknown_release_returns_conflict_for_both_directions(self):
        from desktop.host import Host

        start=Mock(side_effect=mic.MicrophoneTeardownError("private fixture details"))
        core=Host(None)
        voice=core.voice=VoiceController(start, self.fail, self.fail, self.fail)
        self.assertEqual(self.request(core, True), (200, {"ok":True}))
        wait(lambda: voice.view()["stage"] == "release_unknown")
        current=voice.view()
        for enabled in (False, True):
            self.assertEqual(self.request(core, enabled), (409, {"ok":False}))
        self.assertEqual(voice.view(), current)
        self.assertEqual(start.call_count, 1)

    def test_failed_worker_start_does_not_reuse_the_open_request(self):
        from desktop.host import Host

        start=Mock(return_value=Mic())
        core=Host(None)
        voice=core.voice=VoiceController(start, self.fail, self.fail, self.fail)
        older=voice.view()["captureRevision"]
        with patch("desktop.voice.controller.threading.Thread.start", side_effect=RuntimeError):
            self.assertEqual(self.request(core, True, older), (409, {"ok":False}))
        self.assertEqual(voice.view()["stage"], "error")
        self.assertEqual(self.request(core, True, older), (409, {"ok":False}))
        self.assertEqual(start.call_count, 0)
        try:
            self.assertEqual(self.request(core, True), (200, {"ok":True}))
            wait(lambda: voice.view()["stage"] == "wake")
            self.assertEqual(start.call_count, 1)
        finally:
            worker=voice.mute()
            if worker is not None:worker.join(2)
