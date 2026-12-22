from concurrent.futures import ThreadPoolExecutor
import json
import sqlite3
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import Scheduler


class SchedulerTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.path = Path(folder) / "plan.sqlite"
        self.scheduler = Scheduler(self.path, project_id="fixture", run_id="run-a")
        self.serial = 0

    def monitor(self, source, **opts):
        return self.scheduler.create(**dict({"kind": "monitor", "sources": [source], "now": 100, "period": 5,
                                             "expires": 1000}, **opts))

    def summary(self, sources, **opts):
        return self.scheduler.create(**dict({"kind": "summary", "sources": sources, "now": 100, "period": 10,
                                             "expires": 1000}, **opts))

    def control(self, task_id, action, expected_revision, *, now, op=None, run_id="run-a"):
        self.serial += 1
        return self.scheduler.control(run_id=run_id, task_id=task_id, action=action,
                                      expected_revision=expected_revision, operation_id=op or f"op-{self.serial}", now=now)

    def evidence(self, source, stamp, status="visible"):
        return {"projectId":"fixture", "runId":"run-a", "sourceKind":"synthetic", "sourceId": source, "observedAt": stamp, "evidenceId": f"{source}.{stamp}", "state": status}

    def test_shared_clock_and_lane_budgets_do_not_starve(self):
        urgent = self.monitor("a", priority=9, first_due=110)
        older = self.monitor("b", priority=0)
        summary = self.summary(["a", "b"], priority=1)
        a, b = self.evidence("a", 110), self.evidence("b", 110, "unavailable")
        initial = self.scheduler.tick(run_id="run-a", now=110, observations=[a, b], monitors=1, summaries=1)
        self.assertEqual([r["taskId"] for r in initial], [older["taskId"], summary["taskId"]])
        self.assertEqual(initial[0]["skippedWindows"], 2)
        self.assertEqual(initial[1]["status"], "sources_partial")
        self.assertEqual((initial[1]["visibleSources"], initial[1]["expectedSources"]), (1,2))
        self.assertEqual(self.scheduler.tick(run_id="run-a", now=110, observations=[a], monitors=1)[0]["taskId"], urgent["taskId"])
        self.assertEqual(self.scheduler.tick(run_id="run-a", now=110), [])

    def test_equal_due_high_priority_then_next_task_keeps_turn(self):
        low = self.monitor("a", priority=0)
        high = self.monitor("b", priority=9)
        self.assertEqual(self.scheduler.tick(run_id="run-a", now=100, monitors=1)[0]["taskId"], high["taskId"])
        self.assertEqual(self.scheduler.tick(run_id="run-a", now=105, monitors=1)[0]["taskId"], low["taskId"])

    def test_pause_resume_stop_are_task_scoped_and_stale_controls_rejected(self):
        watch = self.monitor("a")["taskId"]
        report = self.summary(["a"])["taskId"]
        self.scheduler.tick(run_id="run-a", now=100, observations=[self.evidence("a", 100)])
        self.assertEqual(self.control(watch, "pause", 1, now=101)["currentStatus"], "paused")
        refuse = self.control(watch, "stop", 1, now=102)
        self.assertEqual((refuse["controlOutcome"], refuse["current"]), ("not_applied", False))
        self.assertEqual([r["taskId"] for r in self.scheduler.tick(run_id="run-a", now=110)], [report])
        self.assertEqual(self.control(watch, "resume", 2, now=111)["currentTaskRevision"], 3)
        old = self.scheduler.tick(run_id="run-a", now=112, observations=[self.evidence("a", 111)])[0]
        self.assertEqual(old["status"], "unknown")
        fresh = self.scheduler.tick(run_id="run-a", now=117, observations=[self.evidence("a", 117)])[0]
        self.assertEqual(fresh["status"], "sources_visible")
        self.control(watch, "stop", 3, now=118)
        self.assertEqual([r["taskId"] for r in self.scheduler.tick(run_id="run-a", now=120)], [report])
        refused = self.control(watch, "resume", 4, now=120)
        self.assertEqual((refused["controlOutcome"], refused["currentStatus"]), ("not_applied", "stopped"))

    def test_resume_summary_does_not_burst_or_use_old_observations(self):
        report = self.summary(["a"])["taskId"]
        self.control(report, "pause", 1, now=102)
        self.assertEqual(self.scheduler.tick(run_id="run-a", now=130), [])
        self.control(report, "resume", 2, now=135)
        self.assertEqual(self.scheduler.snapshot(now=135, task_id=report)[0]["nextDue"], 140)
        result = self.scheduler.tick(run_id="run-a", now=140, observations=[self.evidence("a", 135)])[0]
        self.assertEqual(result["status"], "unknown")
        self.assertEqual(self.scheduler.snapshot(now=140, task_id=report)[0]["skippedWindows"], 3)

    def test_separate_task_readbacks_share_input_but_not_replay(self):
        self.monitor("a")
        r = self.summary(["a"], first_due=100, period=5)["taskId"]
        old = self.evidence("a", 100)
        result = self.scheduler.tick(run_id="run-a", now=100, observations=[old])
        self.assertEqual([o["status"] for o in result], ["sources_visible", "sources_visible"])
        other = Scheduler(self.path, project_id="fixture")
        self.assertEqual(other.snapshot(now=102, task_id=r)[0]["lastResult"]["evidence"][0]["evidenceId"], "a.100")
        self.assertEqual([o["status"] for o in other.tick(run_id="run-a", now=105)], ["unknown", "unknown"])
        self.assertEqual([o["status"] for o in other.tick(run_id="run-a", now=110, observations=[old])], ["unknown", "unknown"])
        self.assertEqual([o["status"] for o in other.tick(run_id="run-a", now=115, observations=[self.evidence("a",115)])],
                         ["sources_visible", "sources_visible"])
        self.assertEqual([o["due"] for o in other.history(r)], [100, 105, 110, 115])

    def test_capture_fence_checks_due_cursor_without_consuming_new_slot(self):
        watch = self.monitor("a")["taskId"]
        report = self.summary(["a"])["taskId"]
        # Another tick moves due without a control or revision change.
        self.scheduler.tick(run_id="run-a", now=105)
        stale = self.scheduler.tick(run_id="run-a", now=110, observations=[self.evidence("a", 110)],
                                    monitor_fence=(watch, 1, 100))
        self.assertEqual([(r["taskId"], r["status"]) for r in stale], [(report, "unknown")])
        self.assertEqual(len(self.scheduler.history(watch)), 1)
        fresh = self.scheduler.tick(run_id="run-a", now=110, observations=[self.evidence("a", 110)],
                                    monitor_fence=(watch, 1, 110))
        self.assertEqual([(r["taskId"], r["status"]) for r in fresh], [(watch, "sources_visible")])

    def test_summary_cannot_witness_capture_and_invalid_guard_does_not_advance(self):
        watch = self.monitor("a")["taskId"]
        report = self.summary(["a"], first_due=100)["taskId"]
        with self.assertRaises(ValueError):
            self.scheduler.tick(run_id="run-a", now=100, observations=[self.evidence("a", 100)],
                                monitor_fence=(report, 1, 100))
        self.assertEqual(self.scheduler.history(report), [])
        self.assertEqual(self.scheduler.history(watch), [])

    def test_unknown_never_counted_as_zero_events_or_unavailable_for_all(self):
        self.summary(["a","b"], first_due=100)
        result = self.scheduler.tick(run_id="run-a", now=100, observations=[self.evidence("b", 100, "unavailable")])[0]
        self.assertEqual(result["status"], "sources_partial")
        self.assertNotIn("events", result)
        self.assertEqual([e["status"] for e in result["evidence"]], ["needs_fresh_evidence", "unavailable"])

    def test_scope_expiry_crash_reopen_and_clock_rollback(self):
        watch = self.monitor("a", expires=105)
        self.assertEqual(self.scheduler.tick(run_id="run-a", now=100)[0]["status"], "unknown")
        reloaded = Scheduler(self.path, project_id="fixture")
        self.assertEqual(reloaded.tick(run_id="run-a", now=105), [])
        with self.assertRaises(ValueError):
            reloaded.tick(run_id="run-a", now=104)
        expired = reloaded.control(run_id="run-a",task_id=watch["taskId"],operation_id="expired",
                                   action="pause",expected_revision=1,now=105)
        self.assertEqual((expired["controlOutcome"], expired["currentStatus"]), ("not_applied", "expired"))
        self.assertEqual(reloaded.snapshot(now=100)[0]["status"], "expired")

    def test_concurrent_ticks_commit_single_result_per_window(self):
        task = self.monitor("a")["taskId"]
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: self.scheduler.tick(run_id="run-a", now=100), range(24)))
        self.assertEqual(sum(map(len, results)), 1)
        self.assertEqual(len(self.scheduler.history(task)), 1)

    def test_only_authorized_metadata_is_retained_and_history_is_bounded(self):
        task = self.monitor("a", period=1)["taskId"]
        for now in range(100, 170):
            self.scheduler.tick(run_id="run-a", now=now, observations=[self.evidence("a", now), self.evidence("other", now)])
        history = self.scheduler.history(task)
        self.assertEqual((len(history), history[0]["due"], history[-1]["due"]), (64,106,169))
        self.assertTrue(all(list(result["evidence"][0].values()).count("a") == 1 for result in history))
        self.assertNotIn(b"other.169", self.path.read_bytes())

    def test_invalid_future_duplicate_extra_fields_and_actions_do_not_progress(self):
        self.monitor("a")
        for sample in ([self.evidence("a", 101)], [self.evidence("a", 100)] * 2,
                       [{**self.evidence("a", 100), "rawImage": "not permitted"}]):
            with self.assertRaises(ValueError):
                self.scheduler.tick(run_id="run-a", now=100, observations=sample)
        with self.assertRaises(ValueError):
            self.monitor("a", kind="write")
        self.assertIsNone(self.scheduler.snapshot(now=100)[0]["lastResult"])

    def test_actual_cli_independent_processes_and_history(self):
        def call(op, now, request, *, project="fixture", selected_run=None):
            args = [sys.executable, "-B", "-m", "desktop.scheduler", "--db", str(self.path),
                    "--project", project, "--now", str(now)]
            if selected_run is not None:
                args += ["--run", selected_run]
            return subprocess.run([*args, op], input=json.dumps(request), text=True,
                                  capture_output=True, check=False, timeout=5)
        def output(op, now, request):
            p = call(op, now, request)
            self.assertEqual((p.returncode, p.stderr), (0, ""))
            return json.loads(p.stdout)["result"]
        run = output("identity", 100, {})["runId"]
        monitor = output("create", 100, {"kind":"monitor", "sources":["desk"], "period":5, "expires":540})
        summary = output("create", 100, {"kind":"summary", "sources":["desk"], "period":10, "expires":540})
        out = output("tick", 110, {"run_id":run, "observations":[self.evidence("desk", 110)]})
        self.assertEqual([r["taskId"] for r in out], [monitor["taskId"], summary["taskId"]])
        a, b = monitor["taskId"], summary["taskId"]
        def control_args(task, op_id, action, rev):
            return {"run_id":run, "task_id":task, "operation_id":op_id, "action":action, "expected_revision":rev}
        a_pause = control_args(a,"a-pause","pause",1)
        held = call("control",111,a_pause)  # Drop the response. The local transaction survives process exit.
        self.assertEqual(held.returncode,0)
        a_before = output("receipt",111,{"run_id":run,"task_id":a,"operation_id":"a-pause"})
        self.assertEqual((a_before["controlOutcome"], a_before["currentStatus"]), ("applied", "paused"))
        b_during = output("tick",120,{"run_id":run,"observations":[self.evidence("desk", 120)]})
        self.assertEqual([(r["taskId"],r["status"]) for r in b_during],[(b,"sources_visible")])
        before = self.path.read_bytes()
        for scope in ({"project": "another-project", "selected_run": run},
                      {"project": "fixture", "selected_run": "different-run"}):
            with self.subTest(scope=scope):
                for op, data in (("snapshot", {}), ("control", control_args(b, "not-for-b", "pause", 1))):
                    refused = call(op, 121, data, **scope)
                    self.assertEqual((refused.returncode, refused.stdout), (2, ""))
                    self.assertFalse(json.loads(refused.stderr)["ok"])
        self.assertEqual(self.path.read_bytes(), before)
        old_projection = output("snapshot",121,{"task_id":b})[0]["lastResult"]
        self.assertEqual((old_projection["evaluatedAt"], old_projection["authority"]), (120,"none"))
        output("control",121,control_args(a,"a-resume","resume",2))
        a_old = output("tick",122,{"run_id":run,"observations":[self.evidence("desk", 121)]})
        self.assertEqual([(r["taskId"],r["status"]) for r in a_old],[(a,"unknown")])
        a_new = output("tick",127,{"run_id":run,"observations":[self.evidence("desk", 127)]})
        self.assertEqual([(r["taskId"],r["status"]) for r in a_new],[(a,"sources_visible")])
        a_late = output("control",127,a_pause)
        self.assertEqual((a_late["current"], a_late["recordedStatus"], a_late["currentStatus"]),(False,"paused","active"))
        b_wrong = call("control",128,control_args(b,"a-pause","pause",1))
        self.assertEqual(b_wrong.returncode,2)
        self.assertEqual(json.loads(b_wrong.stderr)["controlOutcome"],"unknown")
        receipt = output("receipt",128,{"run_id":run,"task_id":b,"operation_id":"a-pause"})
        self.assertEqual((receipt["controlOutcome"], receipt["currentStatus"]),("unknown","active"))
        ack = output("control",128,control_args(a,"a-stop","stop",3))
        self.assertEqual((ack["controlOutcome"],ack["currentStatus"],ack["authority"]),("applied","stopped","none"))
        # A saved result and an old sample cannot be reused as present evidence.
        after = output("tick",130,{"run_id":run,"observations":[self.evidence("desk", 120)]})
        self.assertEqual([(r["taskId"],r["status"],r["authority"]) for r in after],[(b,"unknown","none")])
        self.assertEqual(after[0]["evidence"],[{"sourceId":"desk","status":"needs_fresh_evidence"}])
        self.assertEqual(len(output("history",130,{"task_id":b})),3)

    def test_scope_rejects_forged_project_run_and_cross_task_replay(self):
        a = self.monitor("a")["taskId"]
        b = self.monitor("b")["taskId"]
        with self.assertRaises(ValueError):
            Scheduler(self.path, project_id="other")
        with self.assertRaises(ValueError):
            self.control(a,"stop",1,now=100,run_id="old-run")
        with self.assertRaises(ValueError):
            self.scheduler.tick(run_id="run-a",now=100,observations=[{**self.evidence("a",100),"runId":"old-run"}])
        self.control(b,"pause",1,now=100,op="b-pause")
        self.control(b,"resume",2,now=101,op="b-resume")
        with self.assertRaises(ValueError):
            self.control(a,"stop",1,now=101,op="b-pause")
        late_b = self.scheduler.receipt(run_id="run-a", task_id=b, operation_id="b-pause", now=101)
        self.assertEqual((late_b["current"],late_b["currentTaskRevision"],late_b["recordedTaskRevision"]),(False,3,2))
        self.assertEqual(self.scheduler.snapshot(now=101,task_id=a)[0]["status"],"active")

    def test_concurrent_identical_controls_cannot_advance_twice(self):
        t = self.monitor("a")["taskId"]
        args = dict(run_id="run-a", task_id=t, operation_id="pause-1", action="pause", expected_revision=1, now=100)
        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(lambda _: self.scheduler.control(**args),range(18)))
        self.assertEqual({(item["recordedTaskRevision"],item["controlOutcome"]) for item in results},{(2,"applied")})
        self.assertEqual(self.scheduler.snapshot(now=100,task_id=t)[0]["taskRevision"],2)

    def test_wall_clock_rollback_blocks_tick_and_resume_but_not_pause_or_stop(self):
        a, b = self.monitor("a")["taskId"], self.monitor("b")["taskId"]
        self.scheduler.tick(run_id="run-a",now=110)
        result = self.control(a,"pause",1,now=109)
        self.assertEqual((result["controlOutcome"],result["recordedAt"]),("applied",110))
        with self.assertRaises(ValueError):
            self.control(a,"resume",2,now=109)
        self.assertEqual(self.control(a,"stop",2,now=109)["currentStatus"],"stopped")
        self.assertEqual([r["taskId"] for r in self.scheduler.tick(run_id="run-a", now=115)], [b])

    def test_wrong_database_is_not_modified(self):
        other = self.path.with_name("existing.sqlite")
        with sqlite3.connect(other) as db:
            db.execute("CREATE TABLE app_data(value INTEGER)")
        before = other.read_bytes()
        with self.assertRaises(ValueError):
            Scheduler(other, project_id="fixture")
        self.assertEqual(other.read_bytes(),before)

    def test_storage_limit_preserves_per_task_terminal_stop(self):
        a, b = self.monitor("a")["taskId"], self.monitor("b")["taskId"]
        self.control(a,"pause",1,now=100,op="fill")
        with patch("desktop.scheduler._CONTROL_LIMIT",1):
            with self.assertRaises(ValueError):
                self.control(b,"pause",1,now=100)
            with self.assertRaises(ValueError):
                self.control(a,"stop",1,now=100)
            for task,revision in ((a,2),(b,1)):
                receipt = self.control(task,"stop",revision,now=100,op=f"stop-{task}")
                self.assertEqual((receipt["controlOutcome"],receipt["currentStatus"]),("applied","stopped"))
                with self.assertRaises(ValueError):
                    self.control(task,"stop",revision+1,now=100)
        self.assertEqual(self.scheduler.tick(run_id="run-a",now=100),[])
