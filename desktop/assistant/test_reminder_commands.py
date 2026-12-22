"""Exercise local text commands against persisted reminders and synthetic clocks."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from .session import Assistant
from .test_session import Capture


class ReminderCommandTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "state.sqlite3"
        self.now = datetime(2026, 12, 31, 18, tzinfo=timezone(timedelta(hours=8)))
        self.local, self.cloud = Capture(), Capture(True)
        self.assistant = Assistant(self.path, local_model=self.local, external_model=self.cloud)

    def send(self, text, **kwargs):
        return self.assistant.handle(text, now=self.now, **kwargs)

    def records(self):
        return Assistant(self.path).due(self.now + timedelta(days=3))

    def test_noon_and_spoken_minutes_round_trip_across_year_boundary(self):
        for when, hour, minute in (("明天中午十一点半", 11, 30), ("明天中午十二点", 12, 0),
                                   ("明天中午一点", 13, 0), ("明早九点零五分", 9, 5),
                                   ("明晚八点〇九", 20, 9), ("明天00:00", 0, 0)):
            with self.subTest(when=when):
                reply = self.send(when + "提醒我核对")
                expected = datetime(2027, 1, 1, hour, minute, tzinfo=self.now.tzinfo)
                self.assertEqual(reply["at"], expected.timestamp())
        moved = self.send("把第1条提醒改到明天中午十一点零三分")
        self.assertIn("2027-01-01 11:03:00", moved["text"])
        rows = self.records()
        self.assertEqual(len(rows), 6)
        self.assertEqual(next(r["at"] for r in rows if r["id"] == 1), moved["at"])

    def test_conflicting_or_ambiguous_times_cannot_create_or_move(self):
        self.send("明早九点提醒我核对")
        before = self.records()
        for when in ("明早晚上八点", "明晚上午九点", "今晚凌晨一点", "明天中午九点",
                     "明早十二点", "明晚十二点", "明天九点零十分"):
            with self.subTest(when=when):
                self.assertEqual(self.send(when + "提醒我出发")["kind"], "clarify")
                self.assertEqual(self.send("把第1条提醒改到" + when)["kind"], "clarify")
                self.assertEqual(self.records(), before)

    def test_incomplete_commands_stay_local_and_do_not_mutate_records(self):
        self.send("明早九点提醒我核对")
        before = self.records()
        for cloud in (False, True):
            for text in ("明早九点提醒我", "明早九点提醒我：", "明早九点提醒我 : ： 。",
                         "明早九点提醒我，", "明早九点提醒我（…）", "明早九点提醒我——", "明早九点提醒我\u200b",
                         "请提醒我", "取消提醒", "请帮我取消提醒全部", "取消提醒第1条和第2条", "取消提醒第一条"):
                with self.subTest(text=text, cloud=cloud):
                    self.assertEqual(self.send(text, allow_cloud=cloud)["kind"], "clarify")
                    self.assertEqual(self.records(), before)
        self.assertEqual(self.local.messages, [])
        self.assertEqual(self.cloud.messages, [])
        self.assertEqual(self.send("取消提醒第1条")["kind"], "cancelled")
        self.assertEqual(self.records(), [])

    def test_valid_body_preserves_internal_punctuation_and_chat_still_works(self):
        self.send("明早九点提醒我：核对 A：B")
        self.assertEqual(self.records()[0]["text"], "核对 A：B")
        self.assertEqual(self.send("如何取消提醒？")["kind"], "chat")
        self.assertEqual(len(self.local.messages), 1)
        self.send("明早十点提醒我🚀")
        self.assertEqual([r["text"] for r in self.records()], ["核对 A：B", "🚀"])

    def test_same_minute_list_distinguishes_seconds_without_renumbering(self):
        self.send("四十秒后提醒我核对")
        self.send("十秒后提醒我核对")
        self.send("一分钟后提醒我核对")
        listing = Assistant(self.path).handle("查看提醒", now=self.now)
        self.assertEqual(listing["text"].splitlines(), [
            "2. 2026-12-31 18:00:10 核对",
            "1. 2026-12-31 18:00:40 核对",
            "3. 2026-12-31 18:01 核对",
        ])
