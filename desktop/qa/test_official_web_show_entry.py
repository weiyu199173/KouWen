"""Pure gate checks, no GUI, tokens/hosts are fictional, no actual sockets."""
from unittest import TestCase
from desktop.qa.native_dsh_official_web_show import _PrivateEntry,_MAX_LINE,_MAX_TOTAL

ORIGIN="http://127.0.0.1:34567"
URL=ORIGIN+"/?token="+"A"*43
LINE=("dsh web: "+URL+"\n").encode()

class PrivateEntryTest(TestCase):
    def test_exact_single_matching_entry(self):
        entry=_PrivateEntry();entry.feed(b"ordinary discarded startup\n");entry.feed(LINE)
        self.assertTrue(entry.take(ORIGIN)==URL)
        self.assertTrue(entry.valid())
        self.assertIsNone(entry.take(ORIGIN));self.assertFalse(entry.valid())

    def test_reject_other_or_wrong_origin_and_noncanonical_shape(self):
        for raw in (LINE.replace(b"127.0.0.1",b"localhost"),LINE.replace(b"34567",b"65536"),
                    LINE.replace(b"/?token",b"/connect?token"),LINE[:-1]+b"&extra=1\n",
                    LINE[:-2]+b"B\n",LINE[:-2]+b"\n",LINE[:-1],LINE.replace(b"http:",b"https:")):
            entry=_PrivateEntry();entry.feed(raw);self.assertIsNone(entry.take(ORIGIN))
        entry=_PrivateEntry();entry.feed(LINE);self.assertIsNone(entry.take(ORIGIN.replace("34567","34568")))

    def test_duplicate_before_and_after_consuming_is_permanently_invalid(self):
        entry=_PrivateEntry();entry.feed(LINE);entry.feed(LINE);self.assertIsNone(entry.take(ORIGIN))
        entry=_PrivateEntry();entry.feed(LINE);self.assertTrue(entry.take(ORIGIN)==URL)
        entry.feed(LINE);self.assertFalse(entry.valid())

    def test_bounded_discard_and_veto(self):
        entry=_PrivateEntry();entry.feed(LINE);entry.feed(b"x"*(_MAX_LINE+1)+b"\n")
        self.assertIsNone(entry.take(ORIGIN))
        entry=_PrivateEntry();entry.feed(LINE)
        for _ in range(_MAX_TOTAL//_MAX_LINE+1):entry.feed(b"x"*(_MAX_LINE-1)+b"\n")
        self.assertIsNone(entry.take(ORIGIN))
        entry=_PrivateEntry();entry.feed(LINE);self.assertTrue(entry.take(ORIGIN)==URL)
        entry.invalidate();self.assertFalse(entry.valid())
