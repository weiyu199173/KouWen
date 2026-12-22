"""Spoken calculator grammar: what is merged into `计算A<op>B`, and what is left alone.

The boundaries are pinned here on purpose. A sentence this module declines to
merge is not a promise that the assistant should understand it; the Host simply
keeps the original text. Each merged form is also checked against the Host's own
`CALC` pattern, so a change here cannot silently produce text the consumer drops.
"""
import unittest

from desktop.host import CALC
from desktop.voice.commands import normalize_calculator, number


class NumberTests(unittest.TestCase):
    def test_single_digits_include_the_two_spoken_variants(self):
        for text, value in (("零",0),("〇",0),("一",1),("两",2),("二",2),("九",9)):
            self.assertEqual(number(text), value, text)

    def test_tens_accept_a_missing_leading_digit(self):
        for text, value in (("十",10),("一十",10),("十七",17),("二十",20),("九十",90)):
            self.assertEqual(number(text), value, text)

    def test_hundreds_accept_zero_and_tens_inflections(self):
        for text, value in (("一百",100),("两百",200),("一百一十",110),("一百二十",120),
                            ("一百零五",105),("一百二十三",123),("九百九十九",999)):
            self.assertEqual(number(text), value, text)

    def test_digits_stay_within_the_host_three_digit_bound(self):
        for text, value in (("0",0),("007",7),("123",123),("999",999)):
            self.assertEqual(number(text), value, text)
        self.assertIsNone(number("1000"))

    def test_incomplete_or_ambiguous_forms_are_not_guessed(self):
        for text in ("", "百", "十十", "一二", "一百零", "一百百", "一二三", "1234"):
            self.assertIsNone(number(text), text)


class NormalizeTests(unittest.TestCase):
    def merged(self, said, expected):
        got = normalize_calculator(said)
        self.assertEqual(got, expected, said)
        self.assertIsNotNone(CALC.fullmatch(got), f"Host cannot consume {got!r}")
        self.assertEqual(normalize_calculator(got), got, "second pass must be stable")

    def test_plain_commands_and_prefixes_merge(self):
        self.merged("计算 3 乘 4", "计算3*4")
        self.merged("算一下 12 加 8", "计算12+8")
        self.merged("算 32 减 5", "计算32-5")
        self.merged("帮我算 9 乘以 9", "计算9*9")
        self.merged("请帮我打开计算器，算 7 除以 2", "计算7/2")
        self.merged("系统计算器：计算 6 除以 2", "计算6/2")

    def test_chinese_number_words_merge(self):
        self.merged("算 三十二 减 五", "计算32-5")
        self.merged("算 一百零五 加 零", "计算105+0")
        self.merged("算 九百九十九 乘 九", "计算999*9")
        self.merged("算 十 减 一", "计算10-1")
        self.merged("算 两 乘 〇", "计算2*0")
        self.merged("算 一十一 加 一", "计算11+1")
        self.merged("算 一百一十 减 十", "计算110-10")

    def test_sentence_ending_punctuation_is_accepted(self):
        self.merged("算 3 乘 4。", "计算3*4")
        self.merged("算 3 乘 4！", "计算3*4")
        self.merged("算 3 乘 4!", "计算3*4")

    def test_unmerged_input_returns_the_original_sentence(self):
        for said in (
            "算 37×24",            # symbol operators are the Host's own grammar
            "算 3 乘 4？",          # a question mark is not an ending this rule accepts
            "算 12 除 3",          # only 除以 is a spoken division
            "算 一千 乘 二",        # no thousands in the pinned grammar
            "算 二百五 乘 二",      # colloquial shorthand is ambiguous, so not merged
            "算 九九 乘 二",
            "算 1234 乘 2",        # beyond the three digit bound
            "算 一 十 二 乘 二",    # digits must be contiguous
            "8 加 9",              # no 算/计算 verb
            "计算 三 的 平方",
        ):
            self.assertEqual(normalize_calculator(said), said, said)

    def test_whitespace_around_the_whole_sentence_does_not_change_the_verdict(self):
        self.assertEqual(normalize_calculator("  算 3 乘 4  "), "计算3*4")
        self.assertEqual(normalize_calculator("  算 一千 乘 二  "), "算 一千 乘 二")


if __name__ == "__main__":
    unittest.main()
