"""A projected local caption must not outlive its original capture request."""
from threading import Event, Lock
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from desktop import host
from . import local_asr, mic
from .controller import SILENT_END
from .test_controller import LOUD, QUIET, wait
from .test_mic import PortAudio
from .test_passive_session_expiry import AFTER, BEFORE, END, VirtualClock


class CaptionExpiry(unittest.TestCase):
    def check_blocked_preview(self, *, manual_stop=False, fail_close=False):
        clock, driver = VirtualClock(), PortAudio()
        driver.fail_close = fail_close
        entered, release = Event(), Event()
        previews, decodes = [], []

        def preview(_pcm):
            previews.append(1)
            if len(previews) == 1:
                return "虚构的临时星名"
            entered.set()
            if not release.wait(4):
                raise RuntimeError("fixture timeout")
            return "迟到的校订"

        def decode(_pcm):
            decodes.append(1)
            return "你好虚空"

        core = host.Host(SimpleNamespace(due=list))
        decoder = SimpleNamespace(validate=lambda: None, decode_pcm16=decode)
        with (patch.object(local_asr, "LocalASR", return_value=decoder),
              patch.object(local_asr, "PartialStream", return_value=SimpleNamespace(feed=preview)),
              patch.object(host, "time", clock), patch.object(mic, "time", clock),
              patch.object(mic.Capture, "_active", Lock())):
            core.configure_voice("fixture-only", partials=True)
            core.voice._clock = clock.monotonic
            worker = None
            try:
                with patch.object(mic.importlib, "import_module", return_value=driver):
                    self.assertTrue(core.command(dict(kind="voice_capture", enabled=True, captureRevision=0)))
                    worker = core.voice._thread
                    wait(lambda: core.voice.view()["stage"] == "wake")

                def feed(chunks, adc):
                    for i, chunk in enumerate(chunks):
                        driver.feed(chunk, adc=adc + i * .03)
                        wait(lambda: not core.voice._capture._queue)

                feed([LOUD] * 8 + [QUIET] * SILENT_END, 28)
                wait(lambda: core.voice.view()["stage"] == "instruction")
                feed([LOUD] * 16, 31)
                self.assertTrue(entered.wait(1))
                clock.advance_to(BEFORE)
                before = core.snapshot()["voice"]
                self.assertEqual((before["prompt"], before["partial"]), ("speak", "虚构的临时星名"))
                for boundary in (END, AFTER):
                    clock.advance_to(boundary)
                    snapshot = core.snapshot()
                    state = snapshot["voice"]
                    self.assertNotIn("partial", state)
                    self.assertNotIn("prompt", state)
                    self.assertIn("已到时限", state["hint"])
                    self.assertNotIn("已关闭", state["hint"])
                    self.assertTrue(state["active"])
                    self.assertEqual(state["captureRevision"], before["captureRevision"])
                    self.assertIsNone(snapshot["voiceDraft"])
                    self.assertIsNone(snapshot["taskId"])
                if manual_stop:
                    self.assertTrue(core.command(dict(kind="voice_capture", enabled=False,
                                                      captureRevision=before["captureRevision"])))
            finally:
                release.set()
                if worker is not None:
                    if clock.now < END:
                        core.mute_voice()
                    worker.join(3)
                    self.assertFalse(worker.is_alive())
            snapshot = core.snapshot()
            expected = "release_unknown" if fail_close else ("off" if manual_stop else "expired")
            self.assertEqual(snapshot["voice"]["stage"], expected)
            self.assertNotIn("partial", snapshot["voice"])
            self.assertIsNone(snapshot["voiceDraft"])
            self.assertIsNone(snapshot["taskId"])
            self.assertEqual(len(decodes), 1)  # only the separate wake turn
            self.assertEqual(driver.names().count("close"), 1)

    def test_expiry_hides_old_caption_and_late_revision(self):
        self.check_blocked_preview()

    def test_manual_stop_remains_available_while_waiting(self):
        self.check_blocked_preview(manual_stop=True)

    def test_close_failure_is_not_reported_as_closed(self):
        self.check_blocked_preview(fail_close=True)
