"""Real independent Watch worker/Host + SQLite; all processing and input are synthetic."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
import select
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import Mock

from desktop.assistant import Assistant
from desktop.host import Host
from desktop.observation_ledger import read_report
from desktop.scheduler import Scheduler
from desktop.screen_drain import WorkerDrain
from desktop.screen_watch import Watch
from desktop.test_monitor_status import http_host, settled


CHILD = r"""
from datetime import datetime, timezone, timedelta
import os
from pathlib import Path
import sys
import time
from unittest.mock import patch
from desktop.screen_watch import Watch

profile = Path(sys.argv[1])
mode = sys.argv[2]
start = int(sys.argv[3])
watch = Watch(profile,"lab","watch","fiction",start,3600,(0.,0.),20.,3,worker_drain=True)
print(watch.monitor["taskId"],flush=True)
assert input() == "go"
class Picture:
    size = (50,50)
    mode = "L"
    def tobytes(self): return bytes(2500)

def grab():
    if mode in ("grab", "crash"):
        print("working",flush=True)
        assert input() == "return"
        if mode == "crash":
            os._exit(75)  # QA child crash, no artificial exit receipt
    return Picture()

def recognize(*args, **kwargs):
    if mode == "ocr":
        print("working",flush=True)
        assert input() == "return"
    stamp=datetime.fromtimestamp(start+1,timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M:%S")
    return "fiction\n12345 1 " + stamp + " 0.0 0.0 3.2 12.0"

with patch("desktop.screen_watch.recognize",recognize):
    assert watch.step(grab,time.time) == []
print("step returned",flush=True)
assert input() == "final summary"
def no_grab():
    raise AssertionError("a drained worker cannot capture")
report, = watch.step(no_grab,lambda:watch.end)
assert report["segment"] == 1
print("summary only",flush=True)
"""


@unittest.skipUnless(sys.platform == "linux", "Linux private Watch worker fixture")
class DrainTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.path = self.root / "state.sqlite3"
        self.plan = self.root / "watch-watch.sqlite3"
        self.start = int(time.time()) - 12
        self.query_at = None

    def open_host(self):
        model = Mock(cloud=False)
        device = Mock(side_effect=AssertionError("this Host route is read-only"))
        validation = self
        class QueryClock(Assistant):
            def handle(self, text, **kwargs):
                if validation.query_at is not None:
                    kwargs["now"] = datetime.fromtimestamp(validation.query_at,timezone.utc)
                return super().handle(text, **kwargs)
        assistant = QueryClock(self.path, local_model=model)
        self.addCleanup(device.assert_not_called)
        self.addCleanup(lambda:self.assertEqual(model.mock_calls, []))
        return http_host(Host(assistant, executor=device, draft_executor=device))

    def view(self, request, token):
        before = self.path.read_bytes(), self.plan.read_bytes()
        self.assertTrue(request({"kind":"text","text":f"查看监看状态 lab watch {token}"})["ok"])
        state = settled(request)
        self.assertEqual((state["phase"],state["replySource"]), ("done","monitor_status"))
        self.assertIsNone(state["taskId"])
        self.assertFalse(state["receiptCurrent"])
        self.assertEqual(before,(self.path.read_bytes(),self.plan.read_bytes()))
        self.assertIn("资源是否已释放未核实",state["detail"])
        return state["detail"]

    def child_case(self, mode):
        with subprocess.Popen([sys.executable,"-B","-c",CHILD,str(self.root),mode,str(self.start)],
                              stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True) as child:
            def read():
                self.assertTrue(select.select([child.stdout],[],[],3)[0], "child synchronization timed out")
                return child.stdout.readline().strip()

            def send(text):
                child.stdin.write(text+"\n")
                child.stdin.flush()

            try:
                token=read()
                self.assertEqual(len(token),32)
                with self.open_host() as request:
                    send("go")
                    self.assertEqual(read(),"working")
                    # CLI-like independent writer, no Host write feature needed.
                    scheduler=Scheduler(self.plan,project_id="lab",run_id="watch")
                    applied=scheduler.control(run_id="watch",task_id=token,operation_id="control-stop",
                        expected_revision=1,action="stop",now=int(time.time()))
                    self.assertTrue(applied["current"])
                    stale=self.view(request,token)
                    self.assertIn("停止请求已由调度器确认",stale)
                    self.assertIn("处理是否排空未核实",stale)
                    self.assertIsNone(child.poll())
                    send("return")
                    if mode=="crash":
                        self.assertEqual(child.wait(3),75)
                        self.assertEqual(self.view(request,token),stale)
                        WorkerDrain().after_step(scheduler,token,int(time.time()))
                        self.assertEqual(self.view(request,token),stale)
                        with self.assertRaises(FileExistsError):
                            Watch(self.root,"lab","watch","fiction",self.start,3600,(0.,0.),20.,3,worker_drain=True)
                        self.assertEqual(read_report(self.path,"lab","watch",1)["known"],0)
                        return
                    self.assertEqual(read(),"step returned")
                    returned=self.view(request,token)
                    self.assertIn("本轮同一工作进程已确认监看处理排空",returned)
                    self.assertIsNone(child.poll())  # Worker is still alive, not a release receipt.
                    self.assertEqual(read_report(self.path,"lab","watch",1)["known"],0)
                    self.assertEqual(scheduler.history(token),[])
                    send("final summary")
                    self.assertEqual(read(),"summary only")
                    self.assertEqual(child.wait(3),0)
                    self.query_at = self.start + 3600  # Match the test-only summary clock.
                    self.assertIn("本轮同一工作进程已确认监看处理排空",self.view(request,token))
                    with sqlite3.connect(self.plan) as db:
                        # Only synthetic stale proof, not a study of attack techniques.
                        db.execute("UPDATE scheduler_screen_drain SET stop_revision=1")
                    self.assertIn("处理是否排空未核实",self.view(request,token))
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait(3)

    def test_worker_reports_drain_after_fake_grab_returns_not_while_blocked(self):
        self.child_case("grab")

    def test_worker_reports_drain_after_fake_ocr_returns_not_while_blocked(self):
        self.child_case("ocr")

    def test_worker_crash_and_new_owner_cannot_supply_acknowledgement(self):
        self.child_case("crash")

    def test_default_worker_has_no_enrollment_and_cannot_claim_drain(self):
        watch=Watch(self.root,"lab","watch","fiction",self.start,3600,(0.,0.),20.,3)
        token=watch.monitor["taskId"]
        self.assertTrue(watch.scheduler.control(run_id="watch",task_id=token,operation_id="control-stop",
            expected_revision=1,action="stop",now=int(time.time()))["current"])
        self.assertEqual(watch.step(None,time.time),[])
        with self.open_host() as request:
            self.assertIn("处理是否排空未核实",self.view(request,token))
        with sqlite3.connect(self.plan) as db:
            self.assertIsNone(db.execute("SELECT 1 FROM sqlite_master WHERE name='scheduler_screen_drain'").fetchone())

    def test_second_step_cannot_start_capture_while_original_worker_drains(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event
        watch=Watch(self.root,"lab","watch","fiction",self.start,3600,(0.,0.),20.,3,worker_drain=True)
        token=watch.monitor["taskId"]
        entered,go = Event(),Event()
        def inflight():
            entered.set()
            if not go.wait(2): raise AssertionError("test barrier")
            raise OSError("synthetic unavailable frame")
        grab=Mock(side_effect=AssertionError("no another capture"))
        with ThreadPoolExecutor(max_workers=2) as pool, self.open_host() as request:
            first=pool.submit(watch.step,inflight,time.time)
            try:
                self.assertTrue(entered.wait(2))
                self.assertTrue(watch.scheduler.control(run_id="watch",task_id=token,operation_id="control-stop",
                    expected_revision=1,action="stop",now=int(time.time()))["current"])
                pending=pool.submit(watch.step,grab,time.time)
                self.assertIn("处理是否排空未核实",self.view(request,token))
                self.assertFalse(first.done())
                self.assertFalse(pending.done())
            finally:
                go.set()
            self.assertEqual(first.result(2),[])
            self.assertEqual(pending.result(2),[])
            self.assertIn("本轮同一工作进程已确认监看处理排空",self.view(request,token))
        grab.assert_not_called()

    def test_worker_retires_after_stop_with_no_late_capture_even_if_path_is_replaced(self):
        watch=Watch(self.root,"lab","watch","fiction",self.start,3600,(0.,0.),20.,3,worker_drain=True)
        token=watch.monitor["taskId"]
        old=self.plan.read_bytes()
        self.assertTrue(watch.scheduler.control(run_id="watch",task_id=token,operation_id="control-stop",
            expected_revision=1,action="stop",now=int(time.time()))["current"])
        grab=Mock(side_effect=AssertionError("no late device operation"))
        self.assertEqual(watch.step(grab,time.time),[])
        self.assertTrue(watch._drain.recorded)
        backup=self.plan.with_name("stopped-plan")
        self.plan.rename(backup)
        self.plan.touch(mode=0o600)
        self.plan.write_bytes(old)
        # The worker that previously attested drain must not resume on old state,
        # even at a summary boundary where a tick would progress the old plan.
        self.assertEqual(watch.step(grab,lambda:watch.end),[])
        self.assertEqual(old,self.plan.read_bytes())
        grab.assert_not_called()
        with self.open_host() as request:
            self.assertIn("处理是否排空未核实",self.view(request,token))
