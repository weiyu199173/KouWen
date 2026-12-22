"""Real SQLite, Watch/Host and abrupt child exit; no capture or external side effects."""

from datetime import datetime, timezone
from pathlib import Path
import http.client
import json
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep
import unittest
from unittest.mock import Mock

from desktop.assistant import Assistant
from desktop.host import Host, make_server
from desktop.observation_ledger import Scope, observe, read_report
from desktop.observation_resume import read_resume
from desktop.scheduler import Scheduler
from desktop.screen_watch import Watch


START = 1800000000
PERIOD = 7200

CRASH = """
from pathlib import Path
from unittest.mock import patch
import os
import sys
from desktop.screen_watch import Watch

t=1800000000
watch=Watch(Path(sys.argv[1]),"lab","watch","emit",t,21600,(0.,0.),50.,1)
watch.scheduler.control(run_id="watch",task_id=watch.monitor["taskId"],
                        operation_id="pause-1",action="pause",expected_revision=1,now=t)
# The first completed result isn't printed (simulate losing stdout).
report,=watch.step(None, lambda:t+7200)
assert report["segment"]==1 and report["total"] is None and report["coverage"]=="unknown"
# Commit segment 2's scheduler result, then exit before the ledger marker.
with patch("desktop.screen_watch.prepare_summary",side_effect=lambda *a:os._exit(63)):
    watch.step(None, lambda:t+14400)
os._exit(65)
"""


class ResumeTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.path = self.root/"state.sqlite3"
        self.scheduler = self.root/"watch-watch.sqlite3"

    def interrupted(self):
        p = subprocess.run([sys.executable, "-B", "-c", CRASH, str(self.root)],
                           capture_output=True, timeout=6)
        self.assertEqual((p.returncode,p.stdout,p.stderr),(63,b"",b""))

    def view(self):
        return read_resume(self.path,"lab","watch")["segments"]

    def test_actual_process_crash_lost_stdout_and_unstarted_distinguished_after_restart(self):
        self.interrupted()
        self.assertEqual(
            [(row["status"],row["evidence"]) for row in self.view()],
            [("verified_local","durable-local-projection"),
             ("unknown","no-matching-durable-checkpoint"),
             ("not_started","schedule-cursor-not-past-segment")])
        self.assertIsNone(read_report(self.path,"lab","watch",1)["total"])
        bytes_before = self.scheduler.read_bytes(), self.path.read_bytes()
        with self.assertRaises(FileExistsError):
            Watch(self.root,"lab","watch","emit",START,21600,(0.,0.),50.,1)
        profile=Assistant(self.path)
        device=Mock(side_effect=AssertionError("read-only recovery cannot execute a system tool"))
        model=Mock(cloud=False)
        profile.local_model=model
        host=Host(profile,executor=device,draft_executor=device)
        with make_server(host) as server:
            thread=Thread(target=server.serve_forever,kwargs={"poll_interval":.01})
            thread.start()

            def request(data=None):
                conn=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=2)
                headers={"X-Xukong-Key":server.token,"Origin":server.origin,
                         "Content-Type":"application/json"}
                try:
                    if data is None:
                        conn.request("GET","/api/state",headers=headers)
                    else:
                        conn.request("POST","/api/command",
                                     json.dumps(data,ensure_ascii=False).encode(),headers)
                    response=conn.getresponse()
                    self.assertEqual(response.status,200)
                    return json.loads(response.read())
                finally:
                    conn.close()

            try:
                self.assertTrue(request({"kind":"text","text":"查看观察续办 lab watch"})["ok"])
                until=monotonic()+2
                while (state:=request())["phase"]=="thinking" and monotonic()<until:
                    sleep(.005)
                self.assertEqual((state["phase"],state["replySource"]),("done","observation_resume"))
                self.assertIs(state["receiptCurrent"],False)
            finally:
                server.shutdown()
                thread.join()
        for phrase in ("第 1 段：已核实本地生成","第 2 段：未知","第 3 段：未开始","未恢复截图或授权"):
            self.assertIn(phrase,state["detail"])
        self.assertIsNone(state["taskId"])
        self.assertIsNone(state["receipt"])
        device.assert_not_called()
        self.assertEqual(model.mock_calls,[])
        self.assertEqual(bytes_before,(self.scheduler.read_bytes(),self.path.read_bytes()))

    def test_missing_plan_or_wrong_run_cannot_turn_absence_into_not_started(self):
        self.interrupted()
        self.scheduler.rename(self.root/"old-plan")
        self.assertEqual([row["status"] for row in self.view()],["verified_local","unknown","unknown"])
        self.assertFalse(self.scheduler.exists())
        self.scheduler.touch(mode=0o600)
        Scheduler(self.scheduler,project_id="lab",run_id="unrelated")
        before=self.scheduler.read_bytes()
        self.assertEqual([row["status"] for row in self.view()],["verified_local","unknown","unknown"])
        self.assertEqual(before,self.scheduler.read_bytes())
        self.assertRaises(ValueError,read_resume,self.path,"another","watch")

    def test_resume_does_not_present_stopped_paused_or_overdue_summary_as_future_work(self):
        for name,action,query_at,phrase in (
            ("active",None,START+PERIOD-1,"未开始"),
            ("due",None,START+PERIOD,"未知"),
            ("expired",None,START+PERIOD+61,"未知"),
            ("paused","pause",START+PERIOD-1,"未知"),
            ("stopped","stop",START+PERIOD+2,"未知"),
        ):
            with self.subTest(run=name):
                watch=Watch(self.root,"lab",name,"emit",START,PERIOD,(0.,0.),50.,1)
                if action:
                    self.assertTrue(watch.scheduler.control(run_id=name,task_id=watch.summary["taskId"],
                        operation_id="human-summary-control",action=action,
                        expected_revision=1,now=START+1)["current"])
                before=(self.path.read_bytes(),watch.path.read_bytes())
                result=watch.agent.handle(f"查看观察续办 lab {name}",
                    now=datetime.fromtimestamp(query_at,timezone.utc))
                self.assertEqual(result["kind"],"observation_resume")
                self.assertIn(f"第 1 段：{phrase}",result["text"])
                self.assertIn("本次未重做任务、未恢复截图或授权",result["text"])
                self.assertEqual(before,(self.path.read_bytes(),watch.path.read_bytes()))

    def test_completed_checkpoint_survives_later_summary_stop(self):
        w=Watch(self.root,"lab","watch","emit",START,2*PERIOD,(0.,0.),50.,1)
        self.assertTrue(w.scheduler.control(run_id="watch",task_id=w.monitor["taskId"],
            operation_id="monitor-stop",action="stop",expected_revision=1,now=START)["current"])
        one,=w.step(None,lambda:START+PERIOD)
        self.assertEqual(one["segment"],1)
        self.assertTrue(w.scheduler.control(run_id="watch",task_id=w.summary["taskId"],
            operation_id="summary-stop",action="stop",expected_revision=1,now=START+PERIOD+1)["current"])
        reply=w.agent.handle("查看观察续办 lab watch",now=datetime.fromtimestamp(START+PERIOD+2,timezone.utc))
        self.assertIn("第 1 段：已核实本地生成",reply["text"])
        self.assertIn("第 2 段：未知",reply["text"])

    def test_historical_generation_is_not_proof_current_ledger_is_unchanged(self):
        self.interrupted()
        opened=Assistant(self.path)
        with opened._db() as db:
            db.execute("BEGIN IMMEDIATE")
            observe(db,Scope("lab","watch","emit","screen-ocr"),"27",1,START+1,2,0,0,6,START+3)
        rows=self.view()
        self.assertEqual((rows[0]["status"],rows[0]["evidence"]),
                         ("verified_local","durable-historical-projection"))
        self.assertEqual(rows[1]["status"],"unknown")

    def test_older_database_with_scheduler_records_but_no_local_checkpoints(self):
        self.interrupted()
        with sqlite3.connect(self.path) as db:
            db.execute("DROP TABLE observation_summary_checkpoint")
        self.assertEqual([row["status"] for row in self.view()],["unknown","unknown","not_started"])
