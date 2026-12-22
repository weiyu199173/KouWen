"""A rejected second turn must not leave passive listening authorized for a third."""
import time
import unittest
from unittest.mock import patch

from . import mic as audio
from .controller import FOLLOW_SILENT_END, MAX_FRAMES, SILENT_END, VoiceController
from .kws_policy import AcousticWake
from .test_controller import LOUD, QUIET, Mic, long_utterance, wait
from .test_mic import PortAudio


class FollowupResetTests(unittest.TestCase):
    def exercise(self, rejected, *, oversized=False, acoustic=False):
        normal = long_utterance()
        middle = [True] * (MAX_FRAMES + 1) + [False] * FOLLOW_SILENT_END if oversized else normal
        mic = Mic(normal, middle, normal, normal, normal, normal)
        answers = ["你好虚空"]
        if not oversized:
            answers.append(rejected)
        if not acoustic:
            answers.extend(["停止", "没有唤醒的对话"])
        answers.extend(["你好虚空", "立即停止"])
        decoded, effects, detections = [], [], []

        def decode(_):
            decoded.append(answers[len(decoded)])
            return decoded[-1]

        def detect(pcm):
            detections.append(True)
            if len(detections) in (2, 3):
                return None  # Neither intervening utterance has a wake word.
            return AcousticWake("你好虚空", .1, .55, len(pcm) / 32000)

        voice = VoiceController(lambda _: mic, decode, lambda s: effects.append(("draft", s)),
                                lambda: effects.append(("stop", len(decoded))) or True,
                                detect_wake=detect if acoustic else None)
        self.assertTrue(voice.toggle())
        try:
            wait(lambda: len(decoded) == len(answers) and voice.view()["stage"] == "wake")
            self.assertEqual(effects, [("stop", len(answers))])
            if acoustic:
                self.assertEqual(len(detections), 4)
        finally:
            voice.mute().join(2)

    def test_empty_or_invalid_final_consumes_the_invitation(self):
        for rejected in ("", "   ", "，。", None, "字" * 2001, "隐藏\u202e文字", "\x00", "\ud800"):
            with self.subTest(rejected=repr(rejected)[:20]):
                self.exercise(rejected)

    def test_acoustic_gate_is_restored_after_empty_final(self):
        self.exercise("", acoustic=True)

    def test_oversized_turn_discards_through_silence_then_requires_new_wake(self):
        self.exercise(None, oversized=True)

    def test_real_capture_does_not_treat_unrelated_next_sentence_as_stop(self):
        driver = PortAudio()
        opened, effects, heard = [], [], []
        expected = iter(("你好虚空", "，。", "停止", "你好虚空", "停止"))

        def start(event):
            with patch.object(audio.importlib, "import_module", return_value=driver):
                opened.append(audio.Capture.start(authorized=True, cancelled=event))
                return opened[0]

        def decode(_):
            text = next(expected)
            heard.append(text)
            return text

        def speech(adc, quiet_frames):
            for i, frame in enumerate([LOUD] * 8 + [QUIET] * quiet_frames):
                driver.feed(frame, adc=adc + i * .03)
                wait(lambda: not opened[0]._queue)

        voice = VoiceController(start, decode, effects.append, lambda: effects.append("stop") or True)
        self.assertTrue(voice.toggle())
        try:
            wait(lambda: voice.view()["stage"] == "wake")
            speech(28., SILENT_END)
            wait(lambda: voice.view()["stage"] == "instruction")
            speech(31., FOLLOW_SILENT_END)
            wait(lambda: len(heard) == 2 and voice.view()["stage"] == "wake")
            speech(33., SILENT_END)
            wait(lambda: len(heard) == 3 and voice.view()["stage"] == "wake")
            self.assertEqual(effects, [])
            driver.time = 36.
            speech(35., SILENT_END)
            wait(lambda: voice.view()["stage"] == "instruction")
            speech(37., FOLLOW_SILENT_END)
            wait(lambda: len(heard) == 5 and voice.view()["stage"] == "wake")
            self.assertEqual(effects, ["stop"])
        finally:
            voice.mute().join(2)


class PassiveOnsetDeadlineHostTests(unittest.TestCase):
    def setUp(self):
        from .test_passive_draft_withdrawal import VoiceDraftWithdrawal
        self.flow = VoiceDraftWithdrawal()
        self.addCleanup(self.flow.doCleanups)
        self.flow.setUp()
        self.clock = time.monotonic()
        self.enterContext(patch.object(self.flow.host.voice, "_clock", lambda: self.clock))
        self.flow.invite()

    def feed(self, frames):
        capture = self.flow.host.voice._capture
        for frame in frames:
            with capture._cond:
                self.flow.driver.feed(frame, adc=self.flow.adc)
            self.flow.adc += .03
            wait(lambda: not capture._queue)

    def test_click_before_expiry_cannot_pull_late_chinese_speech_into_old_invitation(self):
        from .controller import FOLLOW_SECONDS
        self.clock += FOLLOW_SECONDS - .35
        self.feed([LOUD] + [QUIET] * 12)
        self.clock += .40
        self.flow.speech("不要停止")
        view = self.flow.state()
        self.assertIsNone(view["voiceDraft"], "noise alone kept expired invitation able to accept later speech")
        self.assertIsNone(view["taskId"])
        self.assertIsNone(view["receipt"])
        self.flow.draft("重新唤醒后的听写")

    def test_consecutive_speech_reaching_confirmation_just_after_expiry_is_not_lost(self):
        from .controller import FOLLOW_SECONDS
        self.clock += FOLLOW_SECONDS - .06
        self.feed([LOUD] * 2)
        self.clock += .08
        self.flow.speech("这个不是，改成二号")
        self.assertEqual(self.flow.state()["voiceDraft"]["text"], "这个不是，改成二号")
        self.assertFalse(self.flow.executions)

    def test_confirmed_onset_keeps_pause_and_corrected_final_across_expiry(self):
        from .controller import FOLLOW_SECONDS
        self.clock += FOLLOW_SECONDS - .25
        self.feed([LOUD] * 6 + [QUIET] * 12)
        self.clock += .40
        self.flow.speech("停止，不是，继续听写")
        view = self.flow.state()
        self.assertEqual(view["voiceDraft"]["text"], "停止，不是，继续听写")
        self.assertIsNone(view["taskId"])
        self.assertIsNone(view["receipt"])
