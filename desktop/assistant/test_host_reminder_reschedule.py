"""Real Host and SQLite; only the simulated date/time and synthetic text are injected."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier
import time
import unittest
from zoneinfo import ZoneInfo

from desktop.host import Host
from . import Assistant
from .test_host_reminder_dedup import NOW,DUE_AT,_host_command


class _ClockedAssistant(Assistant):
    def __init__(self,path,now):
        super().__init__(path)
        self.now=now
    def handle(self,text,**kwargs):
        return super().handle(text,now=self.now,**kwargs)


class ReminderRescheduleTests(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.path=Path(t.name)/"state.sqlite3"

    def restart(self,text):
        run=subprocess.run([sys.executable,"-m","desktop.assistant.test_host_reminder_dedup",
                            "--worker",str(self.path),text],capture_output=True,
                            encoding="utf-8",timeout=8,check=True)
        return json.loads(run.stdout)

    def text(self,text,now=NOW):
        if now == NOW:
            return _host_command(self.path,text)["detail"]
        h=Host(_ClockedAssistant(self.path,now))
        self.assertTrue(h.command({"kind":"text","text":text}))
        deadline=time.monotonic()+2
        while time.monotonic()<deadline:
            s=h.snapshot()
            if s["phase"]!="thinking":
                return s["detail"]
            time.sleep(.002)
        self.fail("Host request did not settle")

    def records(self):
        return Assistant(self.path).due(DUE_AT+timedelta(days=15))

    def test_restart_reschedule_keeps_id_and_body_no_second_pending_item(self):
        self.assertIn("已设置",self.restart("明早十点提醒我核对星图")["detail"])
        original=self.records()
        changed=self.restart("把第 1 条提醒改到明早九点。")
        self.assertIn("已改期",changed["detail"])
        self.assertIn("2026-12-19 09:00:00",changed["detail"])
        self.assertEqual(self.records(),[{**original[0],"at":int(DUE_AT.timestamp())}])
        self.assertIn("1. 2026-12-19 09:00 核对星图",self.restart("查看提醒")["detail"])
        self.assertIn("没有改动",self.restart("把第一条提醒改到明早九点")["detail"])

    def test_unknown_ambiguous_past_and_equivalent_other_rows_are_noops(self):
        self.text("明早九点提醒我交星图")
        self.text("明早十点提醒我交星图")
        original=self.records()
        controls=(("把第99条提醒改到明早十一点","没有这个编号"),
                  ("把交星图提醒改到明早十一点","请给出"),
                  ("把第1条提醒改到明早","明确"),
                  ("把第1条提醒改到今天九点","明确"),
                  ("把第1条提醒改到明早十点","已有同样"))
        for phrase,expected in controls:
            with self.subTest(phrase=phrase):
                self.assertIn(expected,self.text(phrase))
                self.assertEqual(self.records(),original)

    def test_due_pending_unknown_notification_cannot_move_or_get_acknowledged(self):
        self.text("明早九点提醒我核对条目")
        a=Assistant(self.path)
        due=a.due(DUE_AT)
        self.assertEqual(len(due),1)
        self.assertIn("已到点",self.text("把第1条提醒改到明天九点",now=DUE_AT))
        self.assertEqual(a.due(DUE_AT),due)
        self.assertTrue(a.ack_reminder(due[0]["id"],now=DUE_AT))
        self.assertIn("没有这个编号",self.text("把第1条提醒改到明天九点",now=DUE_AT))
        self.assertEqual(a.due(DUE_AT+timedelta(days=2)),[])

    def test_near_due_row_is_left_alone(self):
        self.text("明早九点提醒我备份")
        original=self.records()
        just_before=DUE_AT-timedelta(milliseconds=200)
        self.assertIn("即将到点",self.text("把第1条提醒改到明早十点",now=just_before))
        self.assertEqual(self.records(),original)

    def test_existing_resolved_result_text_is_not_resolved_again(self):
        a=Assistant(self.path)
        a.record_result("旧的核对结果")
        self.text("明早十点提醒我保存这个结果")
        original=self.records()
        a.record_result("新的核对结果")
        self.assertIn("已改期",self.text("把第1条提醒改到明早十一点"))
        self.assertEqual(self.records(),[{**original[0],"at":int(DUE_AT.timestamp())+7200}])
        self.assertEqual(self.records()[0]["text"],"保存旧的核对结果")

    def test_nonexistent_and_repeated_wall_clock_time_use_existing_dst_rejection(self):
        for i,(now,when) in enumerate(((datetime(2026,3,7,18,tzinfo=ZoneInfo("America/Los_Angeles")),"明天02:30"),
                                        (datetime(2026,10,31,18,tzinfo=ZoneInfo("America/Los_Angeles")),"明天01:30")),1):
            with self.subTest(when=when):
                self.text(f"后天九点提醒我测试夏令时{i}",now=now)
                existing=self.records()
                self.assertIn("明确",self.text(f"把第{i}条提醒改到{when}",now=now))
                self.assertEqual(self.records(),existing)

    def test_two_writers_cannot_move_equal_text_to_same_instant(self):
        self.text("明早九点提醒我并发交星图")
        self.text("明早十点提醒我并发交星图")
        go=Barrier(2)
        def request(id):
            go.wait(3)
            return self.restart(f"把第{id}条提醒改到明早十一点")["detail"]
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies=list(pool.map(request,(1,2)))
        self.assertEqual(sum("已改期" in s for s in replies),1)
        self.assertEqual(sum("已有同样" in s for s in replies),1)
        stored=self.records()
        self.assertEqual({r["id"] for r in stored},{1,2})
        self.assertEqual(sum(r["at"]==int(DUE_AT.timestamp())+7200 for r in stored),1)

    def test_unknown_memory_id_does_not_clear_recent_or_change_epoch(self):
        a=Assistant(self.path)
        a.handle("记住：需要保留的显式记忆")
        # Imported synthetic prior chat: no endpoint or fake model needed.
        with a._db() as db:
            db.execute("INSERT INTO recent(role,body) VALUES(?,?)",("user","已有会话上下文"))
        def state():
            with a._db() as db:
                return (db.execute("SELECT epoch FROM chat_epoch").fetchall(),
                        db.execute("SELECT role,body FROM recent").fetchall(),
                        db.execute("SELECT id,body FROM notes").fetchall())
        before=state()
        self.assertIn("没有这个编号",self.restart("忘掉第99条")["detail"])
        self.assertEqual(state(),before)
        self.assertIn("已删除",self.restart("忘掉第1条")["detail"])
        self.assertEqual(state()[1:],([],[]))
