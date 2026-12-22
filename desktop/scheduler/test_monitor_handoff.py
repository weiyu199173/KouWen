"""Card 10: interleave two read-only tasks under one run and a fake clock.

The timeline is a single synthetic metadata source. The sink can only record
local observations. There is no capture driver, planner or input executor here.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import Scheduler


class MonitorHandoff(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.path = Path(folder) / "monitor-handoff.sqlite3"
        self.scheduler = Scheduler(self.path, project_id="synthetic", run_id="same-session")
        self.now = 100
        self.projections = []

    def task(self, source="shared-timeline", *, priority=0, kind="monitor"):
        return self.scheduler.create(kind=kind, sources=[source], now=self.now, first_due=self.now,
                                     period=5, expires=150, priority=priority)

    def sample(self, source="shared-timeline", *, observed=None, state="visible"):
        stamp = self.now if observed is None else observed
        return {"projectId": "synthetic", "runId": "same-session", "sourceKind": "synthetic",
                "sourceId": source, "observedAt": stamp, "evidenceId": f"{source}.{stamp}", "state": state}

    def control(self, task, action, revision):
        return self.scheduler.control(run_id="same-session", task_id=task["taskId"],
                                      operation_id=f"{task['taskId']}.{action}.{revision}", action=action,
                                      expected_revision=revision, now=self.now)

    def tick(self, task, *, revision=None, due=None, monitors=1, evidence=None):
        if revision is None:
            revision = task["taskRevision"]
        if due is None:
            due = task["nextDue"]
        return self.scheduler.tick(run_id="same-session", now=self.now,
                                   observations=[self.sample()] if evidence is None else evidence,
                                   monitor_fence=(task["taskId"], revision, due), monitors=monitors, summaries=1)

    def cursor(self, task):
        return self.scheduler.snapshot(now=self.now, task_id=task["taskId"])[0]["nextDue"]

    def project(self, result):
        with self.scheduler.current_result(result, now=self.now) as current:
            if current:
                self.projections.append((result["taskId"], result["taskRevision"], result["status"]))
            return current

    def test_admitted_capture_is_not_routed_by_the_other_tasks_priority(self):
        a = self.task(priority=0)
        b = self.task(priority=9)
        results = self.tick(a)
        self.assertEqual([(r["taskId"], r["status"]) for r in results], [(a["taskId"], "sources_visible")])
        self.assertEqual(self.cursor(b), 100)
        self.assertEqual(self.scheduler.history(b["taskId"]), [])
        self.assertEqual([r["taskId"] for r in self.tick(b)], [b["taskId"]])

    def test_handoff_late_result_restart_and_freshness_use_the_same_run(self):
        a = self.task(priority=0)
        b = self.task(priority=9)
        # Both due at once; the human now gives B the local read-only lane.
        [first_a] = self.tick(a)
        self.assertEqual(first_a["taskId"], a["taskId"])
        self.assertTrue(self.project(first_a))
        self.now = 101
        paused = self.control(a, "pause", 1)
        self.assertEqual((paused["currentStatus"], paused["currentTaskRevision"]), ("paused", 2))
        [first_b] = self.tick(b)
        self.assertEqual(first_b["taskId"], b["taskId"])
        self.assertTrue(self.project(first_b))
        self.assertFalse(self.project(first_a))
        self.now = 105
        # A's old asynchronous readback does not advance B, even if the
        # metadata claims to be from the current second of the same run.
        self.assertEqual(self.tick(a, revision=1, due=105), [])
        self.assertEqual(self.cursor(b), 105)
        [second_b] = self.tick(b, due=105)
        self.assertTrue(self.project(second_b))
        self.now = 106
        self.assertEqual(self.control(b, "stop", 1)["currentStatus"], "stopped")
        resumed = self.control(a, "resume", 2)
        self.assertEqual((resumed["currentStatus"], resumed["currentTaskRevision"]), ("active", 3))
        self.assertEqual(self.cursor(a), 107)
        # Reopen the same SQLite run; fetching metadata restores neither a
        # retired result nor evidence from before the operator's resume.
        self.scheduler = Scheduler(self.path, project_id="synthetic", run_id="same-session")
        self.assertFalse(self.project(first_a))
        self.assertFalse(self.project(second_b))
        self.now = 107
        self.assertEqual(self.tick(a, revision=1, due=107), [])
        self.assertEqual(self.cursor(a), 107)
        [stale_sample] = self.tick(a, revision=3, due=107, evidence=[self.sample(observed=106)])
        self.assertEqual(stale_sample["evidence"], [{"sourceId": "shared-timeline", "status": "needs_fresh_evidence"}])
        self.assertEqual(stale_sample["status"], "unknown")
        self.assertTrue(self.project(stale_sample))
        self.now = 112
        [covered] = self.tick(a, revision=3, due=112, evidence=[self.sample(state="unavailable")])
        self.assertEqual(covered["status"], "sources_unavailable")
        self.assertTrue(self.project(covered))
        self.now = 117
        [fresh] = self.tick(a, revision=3, due=117)
        self.assertEqual(fresh["status"], "sources_visible")
        self.assertTrue(self.project(fresh))
        self.assertEqual(self.projections, [(a["taskId"], 1, "sources_visible"),
                                            (b["taskId"], 1, "sources_visible"),
                                            (b["taskId"], 1, "sources_visible"),
                                            (a["taskId"], 3, "unknown"),
                                            (a["taskId"], 3, "sources_unavailable"),
                                            (a["taskId"], 3, "sources_visible")])
        self.assertEqual(self.scheduler.snapshot(now=self.now, task_id=a["taskId"])[0]["skippedWindows"], 1)

    def test_targeted_monitor_can_share_metadata_with_due_summary_only(self):
        a = self.task("a", priority=0)
        b = self.task("b", priority=9)
        report = self.task("a", kind="summary")
        result = self.tick(a, monitors=16, evidence=[self.sample("a"), self.sample("b")])
        self.assertEqual([(r["taskId"], r["status"]) for r in result],
                         [(a["taskId"], "sources_visible"), (report["taskId"], "sources_visible")])
        self.assertEqual(self.cursor(b), 100)
        self.assertEqual(self.scheduler.history(b["taskId"]), [])

    def test_no_monitor_budget_preserves_its_slot_even_with_a_valid_fence(self):
        watch = self.task()
        report = self.task(kind="summary")
        results = self.tick(watch, monitors=0)
        self.assertEqual([r["taskId"] for r in results], [report["taskId"]])
        self.assertEqual(self.cursor(watch), 100)
        self.assertEqual(self.scheduler.history(watch["taskId"]), [])
