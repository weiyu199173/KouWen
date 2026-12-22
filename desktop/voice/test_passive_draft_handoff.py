"""Real Handler, Host, Controller and Capture, without a physical mic."""
import threading
import unittest
from unittest.mock import patch

from desktop.host import Host, PendingTask
from . import local_asr, mic
from .controller import SILENT_END, VoiceController
from .test_controller import LOUD, QUIET, wait
from .test_mic import Abort, PortAudio
from .test_passive_release import _post


class HandoffTests(unittest.TestCase):
    def test_known_overflow_at_the_host_lock_does_not_replace_draft(self):
        for old, fault in ((None, False), (None, True), ({"id": "old", "text": "早先的合法草稿"}, True)):
            with self.subTest(old=old, fault=fault):
                self.exercise(old, fault)

    def exercise(self, old, fault):
        host, p = Host(None), PortAudio()
        entered = threading.Event()
        host._voice_draft = old
        lock = host.lock

        class ExistingLock:
            def __enter__(self):
                if host.voice is not None and threading.current_thread() is host.voice._thread:
                    entered.set()
                return lock.__enter__()

            def __exit__(self, *exc):
                return lock.__exit__(*exc)

        class Decoder:
            def validate(self):
                pass

            def decode_pcm16(self, _):
                return "你好虚空，把一条测试记录写成草稿"

        host.lock = ExistingLock()
        with patch.object(local_asr, "LocalASR", return_value=Decoder()):
            host.configure_voice("local-fixture")
        voice = host.voice
        try:
            with patch.object(mic.importlib, "import_module", return_value=p):
                self.assertEqual(_post(host, {"kind": "voice_capture", "enabled": True,
                                  "captureRevision": voice.view()["captureRevision"]}), (200, {"ok": True}))
                wait(lambda: voice.view()["stage"] == "wake")
            capture = voice._capture
            with host.lock:
                for i, frame in enumerate([LOUD] * 8 + [QUIET] * SILENT_END):
                    p.feed(frame, adc=30. + .03 * i)
                    wait(lambda: not capture._queue)
                self.assertTrue(entered.wait(2))
                for i in range(mic.MAX_QUEUE if fault else mic.MAX_QUEUE-2):
                    p.feed(QUIET, adc=31. + .03 * i)
                if fault:
                    with self.assertRaises(Abort):
                        p.feed(QUIET, adc=32.)
                host.task = PendingTask("fixture-manual-stop", "editor_draft", ())
                host.phase = "acting"
                self.assertEqual(_post(host, {"kind": "stop", "taskId": host.task.id}), (200, {"ok": True}))
                self.assertTrue(host.cancel.is_set())
                self.assertEqual(host.phase, "stopping")
            if fault:
                wait(lambda: voice.view()["stage"] == "error")
                self.assertIn("输入中断", voice.view()["hint"])
                self.assertIs(host._voice_draft, old)
            else:
                wait(lambda: host._voice_draft is not None)
                self.assertEqual(host._voice_draft["text"], "把一条测试记录写成草稿")
        finally:
            worker = voice.mute()
            if worker is not None:
                worker.join(3)
                self.assertFalse(worker.is_alive())
        self.assertEqual(p.names().count("open"), 1)
        self.assertEqual(p.names().count("close"), 1)

    def test_permit_cannot_escape_its_synchronous_owner_or_be_reused(self):
        p = PortAudio()
        event = threading.Event()
        with patch.object(mic.importlib, "import_module", return_value=p):
            capture = mic.Capture.start(authorized=True, cancelled=event)
        observed, escaped = [], []

        def sink(_text, permit):
            escaped.append(permit)
            outsider = threading.Thread(target=lambda: observed.append(permit()))
            outsider.start()
            outsider.join(1)
            self.assertFalse(outsider.is_alive())
            value = permit()
            observed.extend((value, permit()))
            return value

        voice = VoiceController(None, None, None, None, deliver_passive=sink)
        try:
            voice._capture, voice._signal = capture, event
            with voice._lock:
                self.assertTrue(voice._publish_passive_locked("草稿", event, capture))
                self.assertEqual(observed, [False, True, False])
                self.assertFalse(escaped[0]())
                voice._signal = threading.Event()
                self.assertFalse(voice._publish_passive_locked("旧草稿", event, capture))
                voice._signal = event
                voice._deliver_passive = lambda _text, _permit: True
                self.assertFalse(voice._publish_passive_locked("未核实", event, capture))
        finally:
            capture.close()

    def test_missing_permit_does_not_replace_a_draft(self):
        host = Host(None)
        for initial in (None, {"id":"old", "text":"早先的合法草稿"}):
            for denied in (False, None, 1):
                with self.subTest(initial=initial, denied=denied):
                    host._voice_draft = initial
                    self.assertFalse(host._store_passive_voice_draft("不可用", lambda:denied))
                    self.assertIs(host._voice_draft, initial)
