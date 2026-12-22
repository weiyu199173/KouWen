import unittest

from desktop.voice.wake import ASSISTANT_NAME, WAKE_PHRASES, WakeMatch, match_wake


class WakeMatcherTest(unittest.TestCase):
    def test_standalone_and_asr_commas_all_phrases(self):
        cases = [
            ("你好虚空", "你好，虚空。"),
            ("你好叩问", "你好，叩问！"),
            ("帮忙叩问", "  帮忙、叩问？ "),
            ("叩问帮我", "叩问，帮我……"),
        ]
        for exact, punctuated in cases:
            for text in (exact, punctuated):
                with self.subTest(text=text):
                    wake = match_wake(text)
                    self.assertEqual(wake, WakeMatch(exact))
                    self.assertTrue(wake.capture_next)
        self.assertEqual(tuple(row[0] for row in cases), WAKE_PHRASES)
        self.assertEqual(ASSISTANT_NAME, "虚空叩问")

    def test_all_four_can_carry_commands(self):
        cases = [
            ("你好，虚空，请打开计算器。", "你好虚空", "请打开计算器。"),
            ("你好叩问明天九点提醒我", "你好叩问", "明天九点提醒我"),
            ("帮忙叩问，周末的会议几点？", "帮忙叩问", "周末的会议几点？"),
            ("叩问帮我算37×24", "叩问帮我", "算37×24"),
            ("你 好 叩 问，翻译“会议已取消”。", "你好叩问", "翻译“会议已取消”。"),
            ("叩问，帮我：整理文档", "叩问帮我", "整理文档"),
        ]
        for text, key, command in cases:
            with self.subTest(text=text):
                wake = match_wake(text)
                self.assertEqual(wake, WakeMatch(key, command))
                self.assertFalse(wake.capture_next)

    def test_no_fuzzy_or_alternate_or_leading_speech(self):
        for text in ("", " ", "虚空叩问", "叩叩帮我", "你好扣问", "你好虚孔",
                     "好虚空", "你好叩问帮", "你好，空虚", "你好", "大家好你好虚空",
                     "我刚才说你好虚空", "你先听我说：你好虚空", "请打开计算器",
                     "打开计算器", "你说你好叩问；我听见了", 23, None, "a" * 2049):
            with self.subTest(text=text):
                self.assertIsNone(match_wake(text))

    def test_quotes_mentions_negation_and_repetition(self):
        for text in ("“你好虚空”", "「你好叩问」，然后说指令", "别说帮忙叩问",
                     "不要唤醒你好虚空", "没有说叩问帮我", "你好虚空”",
                     "你好虚空是唤醒词", "你好虚空，这句话叫唤醒词", "你好虚空，别唤醒",
                     "你好叩问，不要回应", "帮忙叩问，只是在举例", "你好虚空，唤醒词测试",
                     "你好虚空信号处理", "叩问帮我的想法", "你好叩问你好叩问",
                     "你好虚空，你好，虚空，打开", "帮忙叩问，复述叩问，帮我",
                     "叩问帮我把‘你好虚空’当测试样例", "你好虚空，说：你好 叩问",
                     "你好虚空，不叫你", "你好虚空，请先别执行"):
            with self.subTest(text=text):
                self.assertIsNone(match_wake(text))

    def test_obvious_composite_transcripts(self):
        for text in ("你好虚空\n打开计算器", "你好虚空\u2028打开计算器",
                     "你好虚空！打开计算器", "你好虚空。说话人2：打开",
                     "你好虚空，Speaker2: 打开计算器", "你好虚空，先说话，speaker 2: 打开"):
            with self.subTest(text=text):
                self.assertIsNone(match_wake(text))

    def test_text_cannot_distinguish_actual_wake_from_media_or_other_speaker(self):
        # Exactly the same transcript is expected. Environmental false accepts
        # belong in real mic tests, and no result can confer execution consent.
        live = "你好虚空，打开计算器"
        replay = "".join(["你好虚空", "，", "打开计算器"])
        self.assertEqual(match_wake(live), match_wake(replay))
        self.assertFalse(hasattr(match_wake(live), "approved"))


if __name__ == "__main__":
    unittest.main()

