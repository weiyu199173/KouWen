"""Actual Host text commands and SQLite round trips across independent processes."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
import subprocess
import sys
import tempfile
from threading import Barrier
import time
import unittest

from desktop.host import Host
from . import Assistant

NOW = datetime(2026,12,18,18,0,tzinfo=timezone(timedelta(hours=8)))
DUE_AT = NOW.replace(day=19,hour=9)


class _FixedClockAssistant(Assistant):
    """Only replace current time; parsing/data/storage/Host/model-off stay real."""
    def handle(self,text,**kwargs):
        return super().handle(text,now=NOW,**kwargs)


def _host_command(path,text):
    h=Host(_FixedClockAssistant(path))
    if not h.command({"kind":"text","text":text}):
        raise AssertionError("Host refused the text command")
    deadline=time.monotonic()+2
    while time.monotonic()<deadline:
        view=h.snapshot()
        if view["phase"]!="thinking":
            return view
        time.sleep(.002)
    raise AssertionError("Host command did not settle")


def _worker(db,text):
    v=_host_command(db,text)
    print(json.dumps({"phase":v["phase"],"detail":v["detail"]},ensure_ascii=False))


class ReminderRestartTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db=Path(tmp.name)/"state.sqlite3"

    def command_from_fresh_process(self,text):
        got=subprocess.run([sys.executable,"-m","desktop.assistant.test_host_reminder_dedup",
                            "--worker",str(self.db),text],
                            capture_output=True,text=True,encoding="utf-8",timeout=8,check=True)
        return json.loads(got.stdout)

    def test_exact_repeated_schedule_creates_only_one_due_reminder_after_restart(self):
        first=self.command_from_fresh_process("明早九点提醒我核对星图")
        self.assertEqual(first["phase"],"done")
        self.assertIn("已设置",first["detail"])
        original=Assistant(self.db).due(DUE_AT)
        self.assertEqual(len(original),1)
        repeated=self.command_from_fresh_process("明天09:00提醒我核对星图")
        self.assertEqual(repeated["phase"],"done")
        again=Assistant(self.db).due(DUE_AT)
        self.assertEqual(again,original, "same timestamp and body must retain the original ID as one item")
        self.assertIn("已有",repeated["detail"])
        self.assertIn("未重复创建",repeated["detail"])
        # The same persisted item remains independently visible and acknowledgeable.
        visible=self.command_from_fresh_process("查看提醒")
        self.assertEqual(visible["detail"].count("核对星图"),1)
        restarted=Assistant(self.db)
        self.assertTrue(restarted.ack_reminder(original[0]["id"],now=DUE_AT))
        self.assertEqual(Assistant(self.db).due(DUE_AT),[])

    def test_concurrent_host_processes_admit_only_one_exact_pending_row(self):
        # Pre-create schema so these independent writers race on the actual
        # creation path rather than first-time profile setup.
        Assistant(self.db)
        start=Barrier(4)
        def submit(n):
            start.wait(4)
            return self.command_from_fresh_process(
                "明早九点提醒我并发核对" if n%2 else "明天09:00提醒我并发核对"
            )
        with ThreadPoolExecutor(max_workers=4) as pool:
            replies=list(pool.map(submit,range(4)))
        self.assertEqual(sum("已设置" in r["detail"] for r in replies),1)
        self.assertEqual(sum("已有" in r["detail"] and "未重复创建" in r["detail"] for r in replies),3)
        self.assertEqual(len(Assistant(self.db).due(DUE_AT)),1)

    def test_canceled_and_acknowledged_items_leave_no_tombstones(self):
        prompt="明早九点提醒我核对星图"
        self.assertIn("已设置",self.command_from_fresh_process(prompt)["detail"])
        first=Assistant(self.db).due(DUE_AT)[0]["id"]
        self.assertIn("已取消",self.command_from_fresh_process("取消提醒"+str(first))["detail"])
        self.assertIn("已设置",self.command_from_fresh_process(prompt)["detail"])
        second=Assistant(self.db).due(DUE_AT)[0]["id"]
        self.assertNotEqual(first,second)
        self.assertTrue(Assistant(self.db).ack_reminder(second,now=DUE_AT))
        self.assertEqual(Assistant(self.db).due(DUE_AT),[])
        future="明早九点一分提醒我核对星图"
        self.assertIn("已设置",self.command_from_fresh_process(future)["detail"])
        self.assertEqual(len(Assistant(self.db).due(DUE_AT+timedelta(minutes=1))),1)

    def test_different_text_or_time_does_not_get_merged(self):
        for s in ("明早九点提醒我核对星图","明早九点提醒我提交封面","明早九点一分提醒我核对星图"):
            self.assertIn("已设置",_host_command(self.db,s)["detail"])
        rows=Assistant(self.db).due(DUE_AT+timedelta(minutes=1))
        self.assertEqual([(r["text"],r["at"]) for r in rows],
                         [("核对星图",int(DUE_AT.timestamp())),
                          ("提交封面",int(DUE_AT.timestamp())),
                          ("核对星图",int(DUE_AT.timestamp())+60)])
        self.assertEqual(len({r["id"] for r in rows}),3)


if __name__=="__main__":
    if len(sys.argv)==4 and sys.argv[1]=="--worker": _worker(sys.argv[2],sys.argv[3])
    else: unittest.main()
