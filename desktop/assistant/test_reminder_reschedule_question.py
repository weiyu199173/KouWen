"""Real Host/SQLite across process starts; only clock and text are fixtures."""
from datetime import timedelta
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from desktop.assistant import Assistant
from desktop.assistant.test_host_reminder_dedup import NOW, DUE_AT


def request(path, clock, kind, **fields):
    program = """
from datetime import datetime
import json, sys
from desktop.assistant import Assistant
from desktop.host import Host
from desktop.test_latest_result_unknown import settle
clock=datetime.fromisoformat(sys.argv[2])
class Clocked(Assistant):
    def handle(self,text,**kwargs):
        return super().handle(text,now=clock,**kwargs)
    def due(self,now=None):
        return super().due(clock if now is None else now)
    def ack_due_reminder(self,rid,at,*,now=None):
        return super().ack_due_reminder(rid,at,now=clock if now is None else now)
def forbidden(*args,**kwargs): raise SystemExit("unexpected native operation")
host=Host(Clocked(sys.argv[1]),executor=forbidden,draft_executor=forbidden,enable_draft=True)
accepted=host.command(json.loads(sys.argv[3]))
print(json.dumps({"accepted":accepted,"state":settle(host)},ensure_ascii=False))
"""
    run=subprocess.run([sys.executable,"-B","-c",program,str(path),clock.isoformat(),
                        json.dumps({"kind":kind,**fields},ensure_ascii=False)],check=True,
                       capture_output=True,text=True,timeout=8)
    return json.loads(run.stdout)


class ReminderRescheduleQuestion(unittest.TestCase):
    def setUp(self):
        work=TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.path=Path(work.name)/"owned.sqlite3"
        self.other=self.path.with_name("different-owned.sqlite3")

    def text(self, text, path=None):
        reply=request(self.path if path is None else path,NOW,"text",text=text)
        self.assertTrue(reply["accepted"])
        state=reply["state"]
        self.assertIsNone(state["taskId"])
        self.assertFalse(state["receiptCurrent"])
        return state

    def rows(self,path=None):
        return Assistant(self.path if path is None else path).due(DUE_AT+timedelta(days=3))

    def expect_question(self,state,expected):
        with self.subTest(check="actionable non-write reply"):
            self.assertIn("去掉末尾的问号",state["detail"])
            self.assertIn("把第 1 条提醒改到明早九点",state["detail"])
            self.assertIn("未改期",state["detail"])
            self.assertEqual(state["replySource"],"local_clarification")
        with self.subTest(check="retained SQLite row"):
            self.assertEqual(self.rows(),expected)

    def test_numbered_terminal_question_does_not_move_then_explicit_move_and_ack_once(self):
        body="本机虚构星图 H-201"
        self.assertIn("已设置",self.text("明早十点提醒我"+body)["detail"])
        self.assertIn("已设置",self.text("明早十点提醒我"+body,path=self.other)["detail"])
        original=self.rows()
        foreign=self.rows(self.other)
        self.assertEqual(original,foreign)  # deliberately identical row IDs and due times
        for suffix in ("？","?","？。"):
            with self.subTest(suffix=suffix):
                self.expect_question(self.text("把第 1 条提醒改到明早九点"+suffix),original)

        old=original[0]
        self.assertIn("已改期",self.text("把第 1 条提醒改到明早十一点。")["detail"])
        new=self.rows()[0]
        self.assertEqual(new,{**old,"at":old["at"]+3600})
        self.assertIn("没有改动",self.text("把第一条提醒改到明早十一点")["detail"])
        self.assertEqual(self.rows(),[new])
        at_old=DUE_AT+timedelta(hours=1)
        self.assertFalse(request(self.path,at_old,"ack_reminder",reminderId=old["id"],displayedAt=old["at"])["accepted"])
        self.assertEqual(self.rows(),[new])
        at_new=at_old+timedelta(hours=1)
        self.assertTrue(request(self.path,at_new,"ack_reminder",reminderId=new["id"],displayedAt=new["at"])["accepted"])
        self.assertFalse(request(self.path,at_new,"ack_reminder",reminderId=new["id"],displayedAt=new["at"])["accepted"])
        self.assertEqual(self.rows(),[])
        self.assertEqual(self.rows(self.other),foreign)

    def test_named_question_mark_literal_in_body_is_preserved_for_explicit_move(self):
        body="核对星图？A?第二版"
        self.assertIn("已设置",self.text("明早十点提醒我"+body)["detail"])
        original=self.rows()
        self.assertEqual(original[0]["text"],body)
        self.expect_question(self.text(f"把「{body}」这条提醒改到明早九点?。"),original)
        self.assertIn("已改期",self.text(f"把「{body}」这条提醒改到明早十一点。")["detail"])
        self.assertEqual(self.rows(),[{**original[0],"at":original[0]["at"]+3600}])
        listing=self.text("查看提醒")
        self.assertIn(body,listing["detail"])
        self.assertEqual(len(self.rows()),1)
