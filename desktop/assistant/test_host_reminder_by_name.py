"""Actual Host/SQLite with fixed clock and synthetic names; no model or notifications."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier
import time
import unittest

from desktop.host import Host
from . import Assistant
from .test_host_reminder_dedup import DUE_AT, NOW, _host_command
from .test_host_reminder_reschedule import _ClockedAssistant


class ReminderByNameTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.path = Path(work.name)/"state.sqlite3"

    def _fresh_host(self, text):
        process = subprocess.run([sys.executable,"-B","-m","desktop.assistant.test_host_reminder_dedup",
                                  "--worker",str(self.path),text],capture_output=True,encoding="utf-8",
                                 check=True,timeout=8)
        return json.loads(process.stdout)["detail"]

    def _text(self, text, *, now=NOW, path=None):
        p = path or self.path
        if now == NOW:
            return _host_command(p,text)["detail"]
        core = Host(_ClockedAssistant(p,now))
        self.assertTrue(core.command({"kind":"text","text":text}))
        deadline = time.monotonic()+2
        while time.monotonic()<deadline:
            snap = core.snapshot()
            if snap["phase"] != "thinking":
                return snap["detail"]
            time.sleep(.002)
        self.fail("Host request did not settle")

    def _all_state(self, path=None):
        a = Assistant(path or self.path)
        with a._db() as db:
            return (db.execute("SELECT id,at,body FROM reminders ORDER BY id").fetchall(),
                    db.execute("SELECT epoch FROM chat_epoch").fetchall(),
                    db.execute("SELECT role,body FROM recent ORDER BY id").fetchall())

    def test_natural_named_move_keeps_id_body_and_one_row_after_restart(self):
        self.assertIn("已设置",self._fresh_host("明早九点提醒我核对星图"))
        before,epoch,recent = self._all_state()
        changed = self._fresh_host("把「核对星图」这条提醒改到明早十点。")
        self.assertIn("已改期",changed)
        self.assertIn("编号 1",changed)
        self.assertIn("2026-12-19 10:00:00",changed)
        rid,at,body = before[0]
        self.assertEqual(self._all_state(),([(rid,at+3600,body)],epoch,recent))
        self.assertIn("没有改动",self._fresh_host("将“核对星图”提醒改为明早十点"))
        self.assertIn("1. 2026-12-19 10:00 核对星图",self._fresh_host("查看提醒"))

    def test_exact_both_case_and_unicode_no_guess_or_history_write(self):
        self._text("明早九点提醒我给 Ａ组  核对星图")
        with Assistant(self.path)._db() as db:
            db.execute("INSERT INTO recent(role,body) VALUES(?,?)",("user","本机旧上下文"))
        before = self._all_state()
        for selector in ("核对星图","给 A组  核对星图","给 ａ组  核对星图",
                         "给 Ａ组 核对星图"," 给 Ａ组  核对星图"):
            with self.subTest(selector=selector):
                reply = self._text(f"把「{selector}」提醒改到明早十点")
                self.assertIn("没有",reply)
                self.assertIn("查看提醒",reply)
                self.assertEqual(self._all_state(),before)
        self.assertIn("需要",self._text("把给 Ａ组  核对星图提醒改到明早十点"))
        self.assertEqual(self._all_state(),before)
        self.assertIn("已改期",self._text('帮我将"给 Ａ组  核对星图"这条提醒调整到明早十点'))

    def test_names_that_look_like_number_or_command_do_not_select_other_records(self):
        self._text("明早九点提醒我普通事项")
        self._text("明早九点提醒我第1条")
        self._text("明早九点提醒我把提醒改到日历里")
        self.assertIn("编号 2",self._text("把「第1条」提醒改到明早十点"))
        self.assertIn("编号 3",self._text("把「把提醒改到日历里」提醒改到明早十一点"))
        at = int(DUE_AT.timestamp())
        self.assertEqual(self._all_state()[0],[(1,at,"普通事项"),(2,at+3600,"第1条"),
                                              (3,at+7200,"把提醒改到日历里")])

    def test_wrong_quotes_and_non_specific_new_time_cannot_mutate(self):
        self._text("明早九点提醒我看“红色”项目")
        self._text("明早九点提醒我普通事项")
        before = self._all_state()
        for phrase in ("把「看“红色”项目」提醒改到明早十点","把「普通事项”提醒改到明早十点",
                       "把「普通事项」提醒改到明早","把「普通事项」提醒改到今天上午九点",
                       "把「」提醒改到明早十点", "把「普通事项」提醒改到明早十点再取消提醒2"):
            with self.subTest(phrase=phrase):
                self.assertNotIn("已改期",self._text(phrase))
                self.assertEqual(self._all_state(),before)
        self.assertIn("编号",self._text("把「看“红色”项目」提醒改到明早十点"))
        self.assertIn("已改期",self._text("把第1条提醒改到明早十点"))

    def test_multiple_include_due_and_give_ids_but_never_pick_one(self):
        self._text("明早九点提醒我同名星图")
        self._text("明早十点提醒我同名星图")
        self._text("明早十一点提醒我同名星图")
        self._text("明天中午十二点提醒我同名星图")
        before = self._all_state()
        r = self._text("把「同名星图」这条提醒改到明晚八点",now=DUE_AT)
        self.assertIn("多条",r)
        self.assertIn("编号 1",r)
        self.assertIn("编号 2",r)
        self.assertIn("还有",r)
        self.assertIn("已到点",r)
        self.assertEqual(self._all_state(),before)
        self.assertIn("已改期",self._text("把第2条提醒改到明晚八点",now=DUE_AT))

    def test_unique_due_and_imminent_rows_cannot_move_or_be_acknowledged(self):
        self._text("明早九点提醒我已经到期的事项")
        a = Assistant(self.path)
        before = self._all_state()
        for now in (DUE_AT,DUE_AT-timedelta(milliseconds=250)):
            self.assertIn("已到点",self._text("把「已经到期的事项」提醒改到明晚八点",now=now))
            self.assertEqual(self._all_state(),before)
        self.assertTrue(a.ack_reminder(1,now=DUE_AT))
        self.assertIn("没有",self._text("把「已经到期的事项」提醒改到明晚八点",now=DUE_AT))
        self.assertEqual(self._all_state()[0],[])

    def test_only_current_profile_is_consulted(self):
        other = self.path.parent/"different-profile"/"state.sqlite3"
        for cmd in ("明早九点提醒我同名星图","明早十点提醒我同名星图","明早九点提醒我对方事项"):
            self._text(cmd,path=other)
        after_other_setup = self._all_state(other)
        self._text("明早九点提醒我同名星图")
        self.assertIn("已改期",self._text("把「同名星图」提醒改到明早十点"))
        current = self._all_state()
        self.assertIn("没有",self._text("把「对方事项」提醒改到明早十一点"))
        self.assertEqual(self._all_state(),current)
        self.assertEqual(self._all_state(other),after_other_setup)

    def test_concurrent_create_and_named_move_are_serialized_without_target_duplicate(self):
        self.assertIn("已设置",self._fresh_host("明早九点提醒我并发星图"))
        gate = Barrier(2)
        def run(text):
            gate.wait(3)
            return self._fresh_host(text)
        with ThreadPoolExecutor(max_workers=2) as pool:
            moved,new = list(pool.map(run,("把「并发星图」提醒改到明早十点","明早十点提醒我并发星图")))
        rows = self._all_state()[0]
        begin = int(DUE_AT.timestamp())
        self.assertEqual(sum(at == begin+3600 for _,at,_ in rows),1)
        if "已改期" in moved:
            self.assertIn("未重复创建",new)
            self.assertEqual(rows,[(1,begin+3600,"并发星图")])
        else:
            self.assertIn("多条",moved)
            self.assertIn("已设置",new)
            self.assertEqual(rows,[(1,begin,"并发星图"),(2,begin+3600,"并发星图")])


if __name__=="__main__":
    unittest.main()
