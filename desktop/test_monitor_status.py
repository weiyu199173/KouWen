"""Public Host command + SQLite; all identifiers and watch registrations are fictional."""
from contextlib import contextmanager
from datetime import datetime, timezone
import http.client
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event, Thread
import time
import unittest
from unittest.mock import Mock, patch

from desktop.assistant import Assistant
from desktop.host import Host, make_server
from desktop.scheduler import Scheduler
from desktop.screen_watch import Watch


@contextmanager
def http_host(host):
    with make_server(host) as server:
        worker = Thread(target=server.serve_forever, kwargs={"poll_interval": .01})
        worker.start()

        def request(body=None, *, expected=200):
            conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=3)
            headers = {"X-Xukong-Key":server.token, "Origin":server.origin, "Content-Type":"application/json"}
            try:
                if body is None:
                    conn.request("GET", "/api/state", headers=headers)
                else:
                    conn.request("POST", "/api/command", json.dumps(body).encode(), headers)
                reply = conn.getresponse()
                if reply.status != expected:
                    raise AssertionError(reply.status)
                return json.loads(reply.read())
            finally:
                conn.close()
        try:
            yield request
        finally:
            server.shutdown()
            worker.join()


def settled(request):
    until = time.monotonic() + 2
    while (state := request())["phase"] == "thinking" and time.monotonic() < until:
        time.sleep(.002)
    return state


@unittest.skipUnless(sys.platform == "linux", "Linux private monitor status")
class StatusTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.start = int(time.time()) - 10
        self.path = self.root / "state.sqlite3"
        self.plan = self.root / "watch-watch.sqlite3"

    def watch(self):
        return Watch(self.root, "lab", "watch", "fiction", self.start, 300, (0.,0.), 20., 3)

    def query(self, assistant, token, *, now=None):
        return assistant.handle(f"查看监看状态 lab watch {token}",
                                now=datetime.fromtimestamp(now or self.start + 10, timezone.utc))

    def test_separate_process_exited_and_control_receipt_through_real_host(self):
        # Actual external Python process *registers* a monitor then exits. No pixel or OCR.
        child = """from desktop.screen_watch import Watch
from pathlib import Path
import sys
w=Watch(Path(sys.argv[1]),'lab','watch','fiction',int(sys.argv[2]),300,(0.,0.),20.,3)
print(w.monitor['taskId'])"""
        token = subprocess.check_output([sys.executable, "-B", "-c", child, str(self.root), str(self.start)],
                                        text=True, timeout=6).strip()
        assistant = Assistant(self.path)
        device = Mock(side_effect=AssertionError("no device access"))
        model = Mock(cloud=False)
        assistant.local_model = model
        scheduler = Scheduler(self.plan, project_id="lab", run_id="watch")

        with http_host(Host(assistant, executor=device, draft_executor=device)) as request:
            def check(text, phase="done", detail=""):
                before = self.path.read_bytes(), self.plan.read_bytes()
                self.assertTrue(request({"kind":"text", "text":text})["ok"])
                state = settled(request)
                self.assertEqual(state["phase"], phase)
                self.assertEqual(state["replySource"], "monitor_status")
                self.assertIsNone(state["taskId"])
                self.assertFalse(state["receiptCurrent"])
                self.assertIsNone(state["receipt"])
                self.assertIn(detail, state["detail"])
                self.assertEqual(before, (self.path.read_bytes(), self.plan.read_bytes()))
                return state["detail"]
            text = "查看监看状态 lab watch " + token
            self.assertIn("不能据此判断进程正在采屏", check(text, detail="版本 1"))
            for rev,(action,label) in enumerate((("pause","暂停请求"),("resume","监看调度已启用"),("stop","停止请求")), 1):
                response = scheduler.control(run_id="watch", task_id=token, operation_id=f"op-{rev}",
                    action=action, expected_revision=rev, now=self.start+rev)
                self.assertTrue(response["current"])
                out = check(text, detail=label)
                self.assertIn(f"版本 {rev+1}", out)
                self.assertIn("是否已释放未核实", out)
            check(text.replace("lab", "other"), "error", "状态未知")
            check("查看监看状态 lab watch " + "f"*32, "error", "状态未知")
        device.assert_not_called()
        self.assertEqual(model.mock_calls, [])

    def test_close_note_only_for_a_verified_monitor_not_a_missing_or_unrelated_scope(self):
        w = self.watch()
        token = w.monitor["taskId"]
        state = self.query(w.agent, token)
        self.assertEqual(state["kind"], "monitor_status")
        text = state["text"]
        self.assertIn("监看调度已启用", text)
        self.assertIn("关闭桌宠不会向独立监看发出停止命令", text)
        self.assertIn("不会取消独立简报", text)
        self.assertIn("末段简报是否生成", text)
        self.assertNotIn("简报已生成", text)
        for wrong in (w.summary["taskId"], "0"*32):
            unbound = self.query(w.agent, wrong)
            self.assertEqual(unbound["kind"], "unavailable")
            self.assertNotIn("关闭桌宠", unbound["text"])
        self.plan.rename(self.root/"archived-plan")
        unknown = self.query(w.agent, token)
        self.assertEqual(unknown["kind"], "unavailable")
        self.assertNotIn("关闭桌宠", unknown["text"])
        self.assertFalse(self.plan.exists())

    def test_missing_private_or_mismatched_schedule_is_not_a_live_result(self):
        w = self.watch()
        token = w.monitor["taskId"]
        def unknown(token=token):
            r = self.query(w.agent, token)
            self.assertEqual(r["kind"], "unavailable")
            self.assertIn("状态未知", r["text"])
        unknown(w.summary["taskId"])
        unknown("0"*32)
        saved = self.plan.with_name("paused-copy")
        self.plan.rename(saved)
        unknown()
        self.assertFalse(self.plan.exists())
        self.plan.symlink_to(saved)
        unknown()
        self.plan.unlink()
        saved.rename(self.plan)
        self.plan.chmod(0o640)
        unknown()
        self.plan.chmod(0o600)
        self.assertEqual(self.query(w.agent, token)["kind"], "monitor_status")
        for sql,args in [
            ("UPDATE scheduler_identity SET project=?", ("foreign",)),
            ("UPDATE scheduler_identity SET run=?", ("retired",)),
            ("UPDATE scheduler_task SET sources=? WHERE id=?", ('["another"]',token)),
            ("UPDATE scheduler_task SET expires=expires+1 WHERE id=?", (token,)),
            ("UPDATE scheduler_task SET state='stopped',revision=2 WHERE id=?", (token,)),
        ]:
            baseline = self.plan.read_bytes()
            with sqlite3.connect(self.plan) as db: db.execute(sql,args)
            unknown()
            self.plan.write_bytes(baseline)
        w.scheduler.create(kind="monitor", sources=["fiction"], now=self.start,
                           period=3, expires=self.start+300)
        unknown()   # ambiguous plan even though one id still matches

    def test_time_and_expiry_do_not_establish_worker_liveness(self):
        w = self.watch()
        token = w.monitor["taskId"]
        self.assertIn("超过登记", self.query(w.agent, token, now=w.end)["text"])
        self.assertIn("状态未知", self.query(w.agent, token, now=w.start-1)["text"])
        self.assertEqual(w.agent.handle("查看监看状态 lab ../bad")["kind"], "clarify")

    def test_profile_switched_while_reading_cannot_publish_the_old_answer(self):
        w = self.watch()
        host = Host(w.agent)
        waiting,go = Event(),Event()
        replacement = Assistant(self.root/"other"/"state.sqlite3")
        def blocked(*args, **kwargs):
            waiting.set()
            if not go.wait(2): raise AssertionError("test barrier")
            return {"kind":"monitor_status", "text":"foreign snapshot"}
        with patch("desktop.monitor_status.pet_monitor_status",side_effect=blocked), http_host(host) as request:
            self.assertTrue(request({"kind":"text","text":"查看监看状态 lab watch "+w.monitor["taskId"]})["ok"])
            self.assertTrue(waiting.wait(2))
            with host.lock: host.assistant = replacement
            go.set()
            out = settled(request)
        self.assertEqual(out["phase"], "error")
        self.assertIsNone(out["replySource"])
        self.assertNotIn("foreign", out["detail"])
        self.assertIn("档案已变更", out["detail"])


@unittest.skipUnless(sys.platform == "linux", "Linux private synthetic monitor")
class StopTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.start = int(time.time()) - 10
        self.watch = Watch(self.root, "lab", "watch", "fiction", self.start, 3600, (0.,0.), 20., 3)
        self.path, self.plan = self.watch.agent.path, self.watch.path
        self.token = self.watch.monitor["taskId"]
        self.query = "查看监看状态 lab watch " + self.token

    def offer(self, request, query=None):
        self.assertTrue(request({"kind":"text","text":query or self.query})["ok"])
        return settled(request)["monitorStopOffer"]

    def monitor(self):
        return self.watch.scheduler.snapshot(task_id=self.token, now=int(time.time()))[0]

    def test_flag_off_and_ad_hoc_stop_are_read_only(self):
        with http_host(Host(self.watch.agent)) as request:
            self.assertIsNone(self.offer(request))
            self.assertFalse(request({"kind":"stop_monitor","offerId":"f"*32},expected=409)["ok"])
        with http_host(Host(self.watch.agent, monitor_stop=True)) as request:
            self.assertTrue(request({"kind":"text", "text":self.query+" 并停止"})["ok"])
            self.assertIsNone(settled(request)["monitorStopOffer"])
        self.assertEqual(self.monitor()["taskRevision"],1)

    def test_desktop_stop_token_stops_only_the_bound_monitor_once(self):
        device = Mock(side_effect=AssertionError("must not operate a device"))
        model = Mock(cloud=False)
        self.watch.agent.local_model=model
        summary_id=self.watch.summary["taskId"]
        summary=lambda:self.watch.scheduler.snapshot(task_id=summary_id, now=self.start+40)[0]
        before = summary(), self.path.read_bytes()
        core = Host(self.watch.agent, monitor_stop=True, executor=device, draft_executor=device)
        with http_host(core) as request:
            offer = self.offer(request)
            stop = {"kind":"stop_monitor",**offer}
            self.assertFalse(request({**stop,"taskId":summary_id},expected=409)["ok"])
            self.assertTrue(request(stop)["ok"])
            out = request()
            self.assertIn("停止请求已由调度器确认",out["detail"])
            self.assertIn("资源是否已释放未核实",out["detail"])
            self.assertIn("关闭桌宠不会向独立监看发出停止命令",out["detail"])
            self.assertIsNone(out["taskId"])
            self.assertFalse(out["receiptCurrent"])
            self.assertIsNone(out["monitorStopOffer"])
            self.assertFalse(request(stop,expected=409)["ok"])  # lost HTTP reply replay
            self.assertIsNone(self.offer(request))
        self.assertEqual(before,(summary(),self.path.read_bytes()))
        self.assertEqual(self.monitor()["status"],"stopped")
        self.assertEqual(self.monitor()["taskRevision"],2)
        receipt=self.watch.scheduler.receipt(run_id="watch", task_id=self.token,
            operation_id=offer["offerId"], now=int(time.time()))
        self.assertTrue(receipt["current"])
        self.assertEqual(self.watch.step(device, lambda: self.start+60), [])
        device.assert_not_called()
        self.assertEqual(model.mock_calls,[])

    def test_confirmed_stop_after_wall_clock_rollback_keeps_summary_independent(self):
        from dataclasses import replace
        core = Host(self.watch.agent, monitor_stop=True)
        scheduler = self.watch.scheduler
        summary_id = self.watch.summary["taskId"]
        clock_floor = self.start + 5
        rolled_back = self.start - 5
        self.assertEqual(scheduler.tick(run_id="watch", now=clock_floor, monitors=0), [])
        summary_before = scheduler.snapshot(task_id=summary_id, now=clock_floor)[0]
        ledger_before = self.path.read_bytes()

        with http_host(core) as request:
            expired = self.offer(request)
            with core.lock:
                core._monitor_offer = replace(core._monitor_offer, deadline=time.monotonic() - 1)
            with patch("desktop.host.time.time", return_value=rolled_back):
                self.assertFalse(request({"kind":"stop_monitor", **expired}, expected=409)["ok"])
            withdrawn = self.offer(request)
            current = self.offer(request)
            with patch("desktop.host.time.time", return_value=rolled_back):
                self.assertFalse(request({"kind":"stop_monitor", **withdrawn}, expected=409)["ok"])
                self.assertFalse(request({"kind":"stop_monitor", "offerId":"f"*32}, expected=409)["ok"])
                self.assertTrue(request({"kind":"stop_monitor", **current})["ok"])
                self.assertIn("停止请求已由调度器确认", request()["detail"])
                self.assertFalse(request({"kind":"stop_monitor", **current}, expected=409)["ok"])

        self.assertEqual(self.monitor()["status"], "stopped")
        self.assertEqual(self.monitor()["taskRevision"], 2)
        receipt = scheduler.receipt(run_id="watch", task_id=self.token,
            operation_id=current["offerId"], now=rolled_back)
        self.assertTrue(receipt["current"])
        self.assertEqual(receipt["recordedAt"], clock_floor)
        for unused in (expired, withdrawn, {"offerId":"f"*32}):
            rejected = scheduler.receipt(run_id="watch", task_id=self.token,
                operation_id=unused["offerId"], now=rolled_back)
            self.assertEqual(rejected["controlOutcome"], "unknown")
        self.assertEqual(self.path.read_bytes(), ledger_before)
        self.assertEqual(scheduler.snapshot(task_id=summary_id, now=clock_floor)[0], summary_before)
        due = summary_before["nextDue"]
        self.assertEqual([row["taskId"] for row in scheduler.tick(run_id="watch", now=due)], [summary_id])

    def test_wall_clock_rollback_cannot_revive_exhausted_monitor_deadline(self):
        with http_host(Host(self.watch.agent, monitor_stop=True)) as request:
            current = self.offer(request)
            # The independent summary can already have advanced the shared
            # clock to monitor expiry while the local Stop offer is visible.
            self.watch.scheduler.tick(run_id="watch", now=self.watch.end, monitors=0)
            before = self.plan.read_bytes()
            with patch("desktop.host.time.time", return_value=self.start + 10):
                self.assertTrue(request({"kind":"stop_monitor", **current})["ok"])
                self.assertIn("没有可确认的监看停止回执", request()["detail"])
            self.assertEqual(self.plan.read_bytes(), before)
            self.assertEqual(self.monitor()["status"], "expired")

    def test_newer_view_and_newer_cli_revision_refuse_old_stop(self):
        with http_host(Host(self.watch.agent, monitor_stop=True)) as request:
            offer = self.offer(request)
            stop = {"kind":"stop_monitor",**offer}
            newer = self.offer(request)
            self.assertNotEqual(offer,newer)
            self.assertFalse(request(stop,expected=409)["ok"])
            receipt=self.watch.scheduler.control(run_id="watch",task_id=self.token,
                operation_id="terminal-pause",action="pause",expected_revision=1,now=int(time.time()))
            self.assertTrue(receipt["current"])
            before=self.plan.read_bytes()
            self.assertTrue(request({"kind":"stop_monitor", **newer})["ok"])
            self.assertIn("没有可确认",request()["detail"])
            self.assertEqual(before,self.plan.read_bytes())
            paused=self.offer(request)
            self.assertTrue(request({"kind":"stop_monitor",**paused})["ok"])
            self.assertIn("停止请求已由调度器确认",request()["detail"])
        self.assertEqual(self.monitor()["taskRevision"],3)

    def test_profile_switch_while_request_waits_and_concurrent_duplicate(self):
        core=Host(self.watch.agent,monitor_stop=True)
        other=Assistant(self.root/"other"/"state.sqlite3")
        waiting, go = Event(),Event()
        from desktop.host import stop_confirmed_target
        def delayed(*args,**kwargs):
            waiting.set()
            if not go.wait(3): raise AssertionError("test barrier")
            return stop_confirmed_target(*args,**kwargs)
        before=self.plan.read_bytes(),self.path.read_bytes()
        with patch("desktop.host.stop_confirmed_target",side_effect=delayed),http_host(core) as request:
            stop={"kind":"stop_monitor",**self.offer(request)}
            first=[]
            worker=Thread(target=lambda:first.append(request(stop)["ok"]))
            worker.start()
            try:
                self.assertTrue(waiting.wait(2))
                self.assertFalse(request(stop,expected=409)["ok"])
                with core.lock: core.assistant=other
                self.assertIsNone(request()["monitorStopOffer"])
            finally:
                go.set();worker.join()
            self.assertEqual(first,[True])
            self.assertNotIn("停止请求已由调度器确认",request()["detail"])
        self.assertEqual(before,(self.plan.read_bytes(),self.path.read_bytes()))

    def test_missing_archive_and_replaced_same_content_db_fail_closed(self):
        core=Host(self.watch.agent,monitor_stop=True)
        with http_host(core) as request:
            stop={"kind":"stop_monitor",**self.offer(request)}
            self.plan.rename(self.plan.with_name("old-plan"))
            self.assertTrue(request(stop)["ok"])
            self.assertIn("没有可确认",request()["detail"])
            self.assertFalse(self.plan.exists())
            self.plan.with_name("old-plan").rename(self.plan)
            stop={"kind":"stop_monitor",**self.offer(request)}
            archived=self.plan.with_name("old-plan")
            self.plan.rename(archived)
            old=archived.read_bytes()
            self.plan.touch(mode=0o600)
            self.plan.write_bytes(old)
            self.assertTrue(request(stop)["ok"])
            self.assertIn("没有可确认",request()["detail"])
            self.assertEqual(old,self.plan.read_bytes())
        self.assertEqual(self.monitor()["taskRevision"],1)

    def test_reserved_ledger_writer_does_not_block_scoped_stop(self):
        before=self.path.read_bytes()
        with http_host(Host(self.watch.agent,monitor_stop=True)) as request:
            stop={"kind":"stop_monitor",**self.offer(request)}
            with self.watch.agent._db() as db:
                db.execute("BEGIN IMMEDIATE")
                self.assertTrue(request(stop)["ok"])
                self.assertIn("停止请求已由调度器确认",request()["detail"])
            self.assertFalse(request(stop,expected=409)["ok"])
        self.assertEqual(before,self.path.read_bytes())
        self.assertEqual((self.monitor()["status"],self.monitor()["taskRevision"]),("stopped",2))

    def test_exclusive_or_wal_ledger_uses_no_stop_control(self):
        with http_host(Host(self.watch.agent,monitor_stop=True)) as request:
            for mode in ("exclusive", "wal"):
                stop={"kind":"stop_monitor",**self.offer(request)}
                before=self.plan.read_bytes()
                with self.watch.agent._db() as db:
                    if mode=="exclusive":
                        db.execute("BEGIN EXCLUSIVE")
                    else:
                        self.assertEqual(db.execute("PRAGMA journal_mode=wal").fetchone(), ("wal",))
                    self.assertTrue(request(stop)["ok"])
                self.assertIn("没有可确认",request()["detail"])
                self.assertEqual(before,self.plan.read_bytes())
                self.assertEqual(self.monitor()["taskRevision"],1)

    def test_retirement_cannot_commit_between_validation_and_stop(self):
        from desktop.observation_ledger import purge
        from contextlib import closing
        gate, proceed = Event(), Event()
        original=Scheduler._control_locked
        def pause(before_commit,*args):
            gate.set()
            if not proceed.wait(2): raise AssertionError("test barrier")
            return original(before_commit,*args)
        with http_host(Host(self.watch.agent,monitor_stop=True)) as request, closing(
                sqlite3.connect(self.path,timeout=.02,isolation_level=None)) as ledger:
            stop={"kind":"stop_monitor",**self.offer(request)}
            ledger.execute("BEGIN IMMEDIATE")
            purge(ledger,self.watch.scope,"watch") # Writer's retirement is not committed.
            out=[]
            with patch.object(Scheduler,"_control_locked",pause):
                submitter=Thread(target=lambda:out.append(request(stop)["ok"]))
                submitter.start()
                try:
                    self.assertTrue(gate.wait(2))
                    with self.assertRaises(sqlite3.OperationalError) as blocked:
                        ledger.commit()
                    self.assertEqual(blocked.exception.sqlite_errorcode,sqlite3.SQLITE_BUSY)
                finally:
                    proceed.set()
                    submitter.join()
            self.assertEqual(out,[True])
            self.assertEqual(self.monitor()["status"],"stopped")
            ledger.commit()  # The next ledger revision is now free to retire.
            self.assertIsNone(ledger.execute("SELECT run FROM observation_runs").fetchone())
            self.assertIn("停止请求已由调度器确认",request()["detail"])

    def test_retired_ledger_run_and_monotonic_deadline_do_not_stop(self):
        from dataclasses import replace
        from desktop.observation_ledger import purge
        core=Host(self.watch.agent,monitor_stop=True)
        with http_host(core) as request:
            stop={"kind":"stop_monitor",**self.offer(request)}
            with core.lock:
                core._monitor_offer=replace(core._monitor_offer,deadline=time.monotonic()-1)
            self.assertFalse(request(stop,expected=409)["ok"])
            stop={"kind":"stop_monitor",**self.offer(request)}
            with self.watch.agent._db() as db:
                db.execute("BEGIN IMMEDIATE")
                purge(db,self.watch.scope,"watch")
            before=self.plan.read_bytes()
            self.assertTrue(request(stop)["ok"])
            self.assertIn("没有可确认",request()["detail"])
            self.assertEqual(before,self.plan.read_bytes())


if __name__ == "__main__":
    unittest.main()
