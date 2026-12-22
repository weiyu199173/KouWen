"""A finished but empty offline follow-up must not look like a new draft."""
from threading import Lock
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from desktop.host import Host
from . import local_asr, mic
from .controller import FOLLOW_SILENT_END, SILENT_END
from .test_controller import LOUD, QUIET, wait
from .test_mic import PortAudio


class PassiveEmptyFeedback(unittest.TestCase):
    def setUp(self):
        self.device = PortAudio()
        self.decoded = Mock()
        self.executor = Mock(side_effect=AssertionError("passive transcription cannot start desktop actions"))
        self.core = Host(SimpleNamespace(due=list), executor=self.executor)
        decoder = SimpleNamespace(validate=lambda: None, decode_pcm16=self.decoded)
        self.enterContext(patch.object(mic.Capture, "_active", Lock()))
        with patch.object(local_asr, "LocalASR", return_value=decoder):
            self.core.configure_voice("local-fixture")
        self.voice = self.core.voice
        self.addCleanup(self.stop_voice)
        with patch.object(mic.importlib, "import_module", return_value=self.device):
            self.assertTrue(self.core.command({"kind": "voice_capture", "enabled": True, "captureRevision": 0}))
            wait(lambda: self.voice.view()["stage"] == "wake")
        self.adc = 31.0

    def stop_voice(self):
        worker = self.core.mute_voice()
        if worker is not None:
            worker.join(2)
            self.assertFalse(worker.is_alive())
        self.executor.assert_not_called()
        self.assertIsNone(self.core.task)

    def utterance(self, response, *, following=False, stage="wake"):
        self.decoded.return_value = response
        expected = self.decoded.call_count + 1
        capture = self.voice._capture
        silence = FOLLOW_SILENT_END if following else SILENT_END
        for i, frame in enumerate([LOUD] * 8 + [QUIET] * silence):
            with capture._cond:
                self.device.feed(frame, adc=self.adc + i * .03)
            wait(lambda: not capture._queue)
        self.adc += 2
        self.device.time = self.adc - .1
        wait(lambda: self.decoded.call_count == expected and self.voice.view()["stage"] == stage)
        state = self.core.snapshot()
        self.assertEqual(state["voice"]["stage"], stage)
        self.assertIsNone(state["taskId"])
        return state

    def wake(self):
        view = self.utterance("你好虚空", stage="instruction")
        self.assertEqual(view["voice"]["prompt"], "speak")

    def assert_no_new_draft_hint(self, view, draft=None):
        self.assertEqual(view["phase"], "idle")
        self.assertEqual(view["voiceDraft"], draft)
        self.assertTrue(view["voice"]["active"])
        self.assertNotIn("prompt", view["voice"])
        self.assertIn("没有生成新的听写草稿", view["voice"]["hint"])

    def test_empty_followup_is_reported_without_latest_draft(self):
        self.wake()
        self.assert_no_new_draft_hint(self.utterance("", following=True))
        self.assert_no_new_draft_hint(self.utterance("虚构环境音"))

    def test_punctuation_followup_does_not_claim_or_replace_the_earlier_draft(self):
        self.wake()
        old = self.utterance("第一条合成观星记录", following=True)["voiceDraft"]
        self.assertEqual(old["text"], "第一条合成观星记录")
        self.wake()
        self.assert_no_new_draft_hint(self.utterance("……？！", following=True), old)
        self.wake()
        new = self.utterance("第二条合成观星记录", following=True)
        self.assertNotEqual(new["voiceDraft"]["id"], old["id"])
        self.assertEqual(new["voiceDraft"]["text"], "第二条合成观星记录")
        self.assertIn("已生成听写草稿", new["voice"]["hint"])

    def test_uninvited_empty_speech_does_not_show_a_failed_followup(self):
        view = self.utterance("")
        self.assertIsNone(view["voiceDraft"])
        self.assertIn("第 1 步", view["voice"]["hint"])
        self.assertNotIn("没有生成新的听写草稿", view["voice"]["hint"])
