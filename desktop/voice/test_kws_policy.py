from dataclasses import replace
import unittest
from types import SimpleNamespace

from .kws_policy import AcousticWake, WakeDecision, decide_wake
from .wake import WAKE_PHRASES


class WakeFusionPolicy(unittest.TestCase):
    def setUp(self):
        self.hit = AcousticWake("你好虚空", .10, .91, 1.30)

    def test_exact_agreement_all_phrases(self):
        for name in WAKE_PHRASES:
            with self.subTest(name=name):
                hit = replace(self.hit, phrase=name)
                self.assertEqual(
                    decide_wake(name + "，打开计算器", hit),
                    WakeDecision(name, "打开计算器", "agreement"))
                self.assertTrue(decide_wake(name, hit).capture_next)

    def test_detector_dataclass_is_structural(self):
        raw = SimpleNamespace(phrase="你好虚空", start_s=.10, end_s=.9, utterance_s=1.20)
        self.assertEqual(decide_wake("你好虚空",raw), WakeDecision("你好虚空",None,"agreement"))

    def test_configured_kws_never_falls_back_on_miss(self):
        asr = "你好虚空，打开计算器"
        self.assertIsNone(decide_wake(asr, None))
        self.assertEqual(decide_wake(asr, None, require_acoustic=False).source, "asr_only")
        self.assertIsNone(decide_wake("你好旭孔打开计算器", None, require_acoustic=False))
        self.assertIsNone(decide_wake(asr, replace(self.hit, start_s=.90), require_acoustic=False))

    def test_unrecognized_wake_never_infers_same_breath_command(self):
        for text in ("你好旭孔打开计算器", "你好叩汶，算三乘八", "打开计算器", "嗯", "", "。"):
            with self.subTest(text=text):
                d = decide_wake(text, self.hit)
                self.assertEqual(d, WakeDecision("你好虚空", None, "acoustic_followup"))
                self.assertTrue(d.capture_next)
        self.assertIsNone(decide_wake("", replace(self.hit, utterance_s=10.0)))

    def test_exact_conflict_or_context_is_rejected(self):
        for text in (
            "你好叩问，打开计算器", "我说「你好虚空」", "你好，虚空，不要执行",
            "你好虚空是个词", "你好虚空你好虚空", "这句话里的你好虚空",
            "你好虚空！打开计算器", "你好旭孔\n打开计算器", "不要唤醒，泥好需空",
            "例如拟好旭空，打开计算器", "视频在说拟好虚孔", "念一遍你号旭空",
            "“拟好旭空”", "speaker 2:你好旭孔", "你好旭孔，乔装录音回放", "你好旭孔，重复一下",
        ):
            with self.subTest(text=text):
                self.assertIsNone(decide_wake(text, self.hit))

    def test_reject_invalid_or_late_acoustic_results(self):
        for hit in (
            replace(self.hit, phrase="你号旭空"), replace(self.hit, start_s=.36),
            replace(self.hit, start_s=True), replace(self.hit, start_s=-.1),
            replace(self.hit, end_s=.15), replace(self.hit, end_s=.01),
            replace(self.hit, end_s=1.32), replace(self.hit, end_s=float("nan")),
            replace(self.hit, utterance_s=0.2), replace(self.hit, utterance_s=16.0),
            [self.hit, self.hit], {"phrase": "你好虚空"}, None,
        ):
            with self.subTest(hit=hit):
                self.assertIsNone(decide_wake("你好虚空，打开计算器", hit))

    def test_no_authorization_from_exact_indistinguishable_replay(self):
        exact = decide_wake("你好虚空，打开计算器", self.hit)
        sound_from_speaker = decide_wake("你好虚空，打开计算器", self.hit)
        self.assertEqual(exact, sound_from_speaker)
        for name in ("approved", "verified_speaker", "live"):
            self.assertFalse(hasattr(exact, name))


if __name__ == "__main__":
    unittest.main()

