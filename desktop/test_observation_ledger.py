import contextlib
import io
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
import time
import unittest
from unittest.mock import Mock, patch

from desktop.assistant import Assistant
from desktop.host import Host
from desktop.observation_ledger import (
    Scope, cover, main, observe, purge, read_history, read_report, register, retract,
)


class LedgerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "state.sqlite3"
        self.assistant = Assistant(self.path)
        self.scope = Scope("lab", "run", "display", "synthetic")
        self.t = 1800000000
        self.register(self.scope)

    def write(self, fn, *args, profile=None, **kwargs):
        with (profile or self.assistant)._db() as db:
            db.execute("BEGIN IMMEDIATE")
            return fn(db, *args, **kwargs)

    def register(self, scope, *, profile=None, duration=14400):
        return self.write(register, scope, self.t, self.t + duration, 31.2, 103.5, 50, profile=profile)

    def event(self, eid, rev, when, mag, lat=0, lon=0, reviewed=None, depth=12, scope=None):
        return self.write(observe, scope or self.scope, eid, rev, self.t + when, mag, lat, lon,
                          depth, self.t + (when if reviewed is None else reviewed))

    def cov(self, key, lo, hi, state="observed", *, gap=None, reviewed=None, scope=None):
        return self.write(cover, scope or self.scope, key, self.t + lo, self.t + hi, state,
                          self.t + (hi if reviewed is None else reviewed), gap=gap)

    def view(self, segment=1, *, scope=None, path=None):
        scope = scope or self.scope
        return read_report(path or self.path, scope.project_id, scope.run_id, segment)

    def test_two_periods_replay_revision_boundary_no_external_receipt(self):
        self.cov("all", 0, 14400)
        self.event("E00", 1, -1, 5)
        self.event("E01", 1, 0, 1)
        self.event("E02", 1, 1937, 3.2, 31.2356, 103.5621)
        self.assertFalse(self.event("E02", 1, 1937, 3.2, 31.2356, 103.5621, reviewed=1980))
        self.event("E03", 1, 3480, 3.9)
        self.event("E03", 2, 3480, 4, reviewed=3900)
        self.event("E04", 1, 4801, 6.9)
        self.event("E05", 1, 6000, 7)
        self.event("E06", 1, 7199, 0.8)
        self.event("E07", 1, 7200, 2.5, 31.21, 103.51, depth=8)
        self.event("E08", 1, 14399, 4.6)
        self.event("E09", 1, 14400, 5.8)
        one, two = self.view(), self.view(2)
        self.assertEqual((one["total"], one["bands"]), (6, [1, 2, 2, 1]))
        self.assertEqual((two["total"], two["bands"]), (2, [0, 1, 1, 0]))
        self.assertEqual(one["nearby"], [dict(eventId="E02", revision=1, occurred=self.t + 1937,
                                             firstRecordedReview=self.t + 1937,
                                             versionReviewed=self.t + 1937, magnitude=3.2,
                                             lat=31.2356, lon=103.5621, depthKm=12)])
        self.assertEqual([r["eventId"] for r in two["nearby"]], ["E07"])
        self.assertNotIn("submitted", one)
        self.assertEqual((one["projectId"], one["sourceId"], one["sourceKind"]),
                         ("lab", "display", "synthetic"))

    def test_unknown_not_zero_ordinary_fresh_coverage_does_not_erase_gap(self):
        self.assertEqual((self.view()["total"], self.view()["coverage"]), (None, "unknown"))
        self.cov("all", 0, 7200)
        self.cov("offline", 20, 200, "gap")
        self.cov("late", 0, 7200, reviewed=8000)  # renewed observation is not historical backfill
        self.assistant = Assistant(self.path)
        self.assertEqual(self.view()["gaps"], [[self.t + 20, self.t + 200]])
        self.assertIsNone(self.view()["total"])
        self.cov("half", 40, 80, "backfill", gap="offline", reviewed=8100)
        self.assertEqual(self.view()["gaps"], [[self.t + 20, self.t + 40], [self.t + 80, self.t + 200]])
        self.assertIsNone(self.view()["total"])
        self.cov("repair", 20, 200, "backfill", gap="offline")
        self.assertEqual(self.view()["total"], 0)
        detail = {v["witnessId"]: v for v in self.view()["coverageWitnesses"]}
        self.assertEqual((detail["repair"]["state"], detail["repair"]["gapId"]),
                         ("backfill", "offline"))
        self.assertIsNone(self.view(2)["total"])

    def test_same_coverage_witness_replay_does_not_repair_or_hide_conflict(self):
        self.assertTrue(self.cov("evidence", 0, 7200))
        before = self.view()
        self.assertFalse(self.cov("evidence", 0, 7200, reviewed=9000))
        self.assertEqual(self.view(), before)
        self.assertTrue(self.cov("evidence", 0, 100, "gap"))
        self.cov("new", 0, 7200)
        self.assertEqual(self.view()["disputedWitnesses"], ["evidence"])
        self.assertIsNone(self.view()["total"])
        self.assertRaises(ValueError, self.cov, "repair", 0, 100, "backfill", gap="evidence")

    def test_every_overlapping_gap_needs_its_own_backfill(self):
        self.cov("observed", 0, 7200)
        self.cov("A", 5, 30, "gap")
        self.cov("B", 15, 45, "gap")
        self.cov("A-repair", 5, 30, "backfill", gap="A")
        self.assertEqual(self.view()["gaps"], [[self.t + 15, self.t + 45]])
        self.assertRaises(ValueError, self.cov, "B-over", 14, 45, "backfill", gap="B")
        self.cov("B-repair", 15, 45, "backfill", gap="B")
        self.assertEqual(self.view()["gaps"], [])
        self.cov("A-repair", 5, 30, "gap")
        self.assertIn("A-repair", self.view()["disputedWitnesses"])
        self.assertEqual(self.view()["gaps"], [[self.t + 5, self.t + 30]])

    def test_repair_replay_after_reference_dispute_cannot_restore_confidence(self):
        self.cov("old", 0, 7200, "gap")
        self.cov("repair", 0, 7200, "backfill", gap="old")
        self.assertEqual(self.view()["total"], 0)
        self.cov("old", 0, 20, "observed")
        before = self.view()
        self.assertIsNone(before["total"])
        self.assertFalse(self.cov("repair", 0, 7200, "backfill", gap="old"))
        self.assertEqual(self.view(), before)

    def test_same_revision_conflict_marks_prior_and_candidate_windows(self):
        self.cov("all", 0, 14400)
        self.event("X", 1, 7189, 3)
        self.event("X", 2, 7201, 4)
        self.event("X", 2, 7202, 2)
        for segment in (1, 2):
            self.assertEqual(self.view(segment)["conflicts"], ["X"])
            self.assertIsNone(self.view(segment)["total"])
        self.event("X", 3, 7204, 2)
        self.assertEqual([self.view()["total"], self.view(2)["total"]], [0, 1])
        self.assertEqual([v["revision"] for v in read_history(self.path, "lab", "run", "X")["versions"]],
                         [1, 2, 2, 3])

    def test_late_high_revision_tombstone_and_out_of_order_review_times(self):
        self.cov("all", 0, 14400)
        self.event("Z", 2, 7199, 4.9, reviewed=9300)
        self.event("Z", 1, 7200, 2, reviewed=7250)
        self.assertEqual([self.view()["total"], self.view(2)["total"]], [1, 0])
        self.assertFalse(self.event("Z", 2, 7199, 4.9, reviewed=8200))
        versions = read_history(self.path, "lab", "run", "Z")["versions"]
        self.assertEqual([v["versionReviewed"] for v in versions], [self.t + 7250, self.t + 9300])
        self.event("Z", 3, 7200, 5, reviewed=8320)
        self.assertEqual([self.view()["total"], self.view(2)["total"]], [0, 1])
        self.assertTrue(self.write(retract, self.scope, "Z", 4, self.t + 8340))
        self.assertFalse(self.write(retract, self.scope, "Z", 4, self.t + 9000))
        self.event("Z", 2, 7199, 1, reviewed=9900)
        self.assertEqual([self.view()["total"], self.view(2)["total"]], [0, 0])
        self.assertTrue(read_history(self.path, "lab", "run", "Z")["versions"][-1]["retracted"])

    def test_incomplete_tail_has_half_open_boundary_and_real_zero_only_with_coverage(self):
        short = Scope("lab", "tail", "display", "synthetic")
        self.register(short, duration=7202)
        self.cov("all", 0, 7202, scope=short)
        for eid, when in (("ONE", 7199), ("TWO", 7200), ("THREE", 7202)):
            self.event(eid, 1, when, 2, scope=short)
        self.assertEqual(self.view(scope=short)["total"], 1)
        tail = self.view(2, scope=short)
        self.assertEqual((tail["start"], tail["end"], tail["total"]), (self.t+7200, self.t+7202, 1))
        self.assertRaises(ValueError, self.view, 3, scope=short)

    def test_wrong_project_source_kind_and_range_fail_closed(self):
        wrong = Scope("other", "run", "display", "synthetic")
        self.assertRaises(ValueError, self.register, wrong)
        self.assertRaises(ValueError, self.view, scope=wrong)
        self.assertRaises(ValueError, read_history, self.path, "other", "run", "X")
        for wrong_source in ("display", "other"):
            self.assertRaises(ValueError, self.event, "X", 1, 1, 1,
                              scope=Scope("lab", "run", wrong_source, "manual-review"))
        self.assertRaises(ValueError, Scope, "lab", "run", "display", "live")
        self.assertRaises(ValueError, self.event, "X", 1, 1, float("nan"))
        self.assertRaises(ValueError, self.event, "X", 1, 1, 1, reviewed=0)
        self.assertRaises(ValueError, self.cov, "bad", -1, 10)
        self.assertRaises(ValueError, self.cov, "bad", 0, 10, reviewed=9)
        self.assertRaises(ValueError, self.view, 0)
        self.assertRaises(ValueError, self.register, self.scope, duration=7200)
        self.assertEqual(self.view()["ledgerRevision"], 0)

    def test_actual_host_reopens_exact_project_without_model_history_or_executor(self):
        self.cov("all", 0, 7200)
        self.event("A", 1, 90, 5)
        peer = Scope("peer", "run", "display", "synthetic")
        other = Assistant(Path(self.tmp.name) / "other" / "state.sqlite3")
        self.register(peer, profile=other)
        executor = Mock(side_effect=AssertionError("no OS or network action"))
        local = Mock(cloud=False)
        external = Mock(cloud=True)
        self.assertEqual(Assistant(self.path, local_model=local, external_model=external).handle(
            "查看观察简报 lab run 1", allow_cloud=True)["kind"], "observation_summary")
        self.assertEqual((local.mock_calls, external.mock_calls), ([], []))
        for profile, text, snippet in [
            (Assistant(self.path), "查看观察简报 lab run 1", "记录数 1"),
            (other, "查看观察简报 lab run 1", "没有该项目"),
            (other, "查看观察简报 peer run 1", "总数未知"),
            (other, "查看观察简报 run 1", "请给出项目"),
        ]:
            with self.subTest(input=text, database=profile.path.name):
                host = Host(profile, executor=executor)
                self.assertTrue(host.command({"kind": "text", "text": text}))
                for _ in range(200):
                    if host.snapshot()["phase"] != "thinking":
                        break
                    time.sleep(.005)
                snap = host.snapshot()
                self.assertIn(snippet, snap["detail"])
                self.assertIsNone(snap["taskId"])
                self.assertIsNone(snap["receipt"])
                with profile._db() as db:
                    self.assertEqual(db.execute("SELECT COUNT(*) FROM recent").fetchone()[0], 0)
        executor.assert_not_called()

    def test_new_host_profile_does_not_receive_old_hosts_delayed_reply(self):
        self.cov("all", 0, 7200)
        self.event("OLD_PRIVATE_ID", 1, 90, 5, 31.2, 103.5)
        old_profile = Assistant(self.path)
        old = Host(old_profile)
        new_path = Path(self.tmp.name) / "peer" / "state.sqlite3"
        self.register(Scope("peer", "run", "display", "synthetic"), profile=Assistant(new_path))
        observed, release = threading.Event(), threading.Event()
        old_handle = old_profile.handle

        def late(*args, **kwargs):
            result = old_handle(*args, **kwargs)
            observed.set()
            if not release.wait(3):
                raise AssertionError("test did not release delayed result")
            return result

        try:
            with patch.object(old_profile, "handle", side_effect=late):
                self.assertTrue(old.command({"kind": "text", "text": "查看观察简报 lab run 1"}))
                self.assertTrue(observed.wait(2))
                new = Host(Assistant(new_path))
                self.assertTrue(new.command({"kind": "text", "text": "查看观察简报 peer run 1"}))
                for _ in range(200):
                    if new.snapshot()["phase"] != "thinking":
                        break
                    time.sleep(.005)
                before = new.snapshot()
                self.assertIn("总数未知", before["detail"])
                self.assertNotIn("OLD_PRIVATE_ID", before["detail"])
                release.set()
                for _ in range(200):
                    if old.snapshot()["phase"] != "thinking":
                        break
                    time.sleep(.005)
                self.assertIn("OLD_PRIVATE_ID", old.snapshot()["detail"])
                self.assertEqual(new.snapshot()["detail"], before["detail"])
                self.assertIsNone(new.snapshot()["receipt"])
        finally:
            release.set()

    def test_purge_is_exact_atomic_and_old_observer_cannot_recreate_retired_run(self):
        other = Scope("lab", "keep", "display", "synthetic")
        self.register(other)
        self.event("DELETE_ME", 1, 90, 5)
        self.cov("DELETE_COVERAGE", 0, 7200)
        self.event("KEEP_ME", 1, 90, 5, scope=other)
        self.assertRaises(ValueError, self.write, purge, self.scope, "keep")
        self.assertEqual(self.view()["total"], 1)
        self.write(purge, self.scope, "run")
        for action in [lambda: self.view(), lambda: self.register(self.scope),
                       lambda: self.event("A", 1, 90, 3)]:
            self.assertRaises(ValueError, action)
        self.assertEqual(self.view(scope=other)["known"], 1)
        self.assertNotIn(b"DELETE_ME", self.path.read_bytes())
        self.assertNotIn(b"DELETE_COVERAGE", self.path.read_bytes())

    def test_newest_source_revision_visible_to_two_consumers_under_writer_race(self):
        self.cov("all", 0, 7200)
        revisions = list(range(1, 41)) + [40] * 12
        with ThreadPoolExecutor(max_workers=8) as pool:
            added = list(pool.map(lambda r: self.event("A", r, 90, r % 9), reversed(revisions)))
        self.assertEqual(sum(added), 40)
        self.assistant = Assistant(self.path)
        one, two = self.view(), read_report(self.path, "lab", "run", 1)
        self.assertEqual(one, two)
        self.assertEqual((one["ledgerRevision"], one["total"], one["bands"]), (41, 1, [0, 0, 1, 0]))
        versions = read_history(self.path, "lab", "run", "A")["versions"]
        self.assertEqual([v["revision"] for v in versions], list(range(1, 41)))

    def test_uncommitted_child_crash_leaves_no_fact_generation_or_lazy_schema(self):
        code = """
import os, sqlite3, sys
from desktop.observation_ledger import Scope, observe, register
path = sys.argv[1]
t = 1800000000
db = sqlite3.connect(path)
db.execute('BEGIN IMMEDIATE')
scope = Scope('lab','run','display','synthetic')
if sys.argv[2] == 'init':
    register(db,scope,t,t+14400,31.2,103.5,50)
observe(db,scope,'never-committed',1,t+90,2,0,0,0,t+90)
os._exit(63)
"""
        standalone = Assistant(Path(self.tmp.name) / "crash" / "state.sqlite3")
        for path, mode in ((self.path, "event"), (standalone.path, "init")):
            child = subprocess.run([sys.executable, "-B", "-c", code, str(path), mode], check=False)
            self.assertEqual(child.returncode, 63)
        self.assertEqual((self.view()["ledgerRevision"], self.view()["known"]), (0, 0))
        self.assertRaises(ValueError, self.view, path=standalone.path)
        self.event("committed", 1, 90, 2)
        self.assertEqual(self.view()["known"], 1)

    def test_cli_manual_records_utc_explicit_and_readonly_query(self):
        args = ["--profile", self.tmp.name, "--project", "lab"]

        def run(*cmd):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(main(args + list(cmd)), 0)
            return out.getvalue()

        t = "2026-12-20T"
        scope = ("cli", "scr", "synthetic")
        run("register", *scope, t+"14:00:00+08:00", t+"16:00:00+08:00", "0", "0", "50")
        run("coverage", *scope, "all", "observed", t+"06:00:00+00:00", t+"08:00:00+00:00", t+"08:01:00+00:00")
        run("event", *scope, "Z", "1", t+"14:05:00+08:00", "4", "0", "0", "2", t+"14:06:00+08:00")
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as problem:
            run("event", *scope, "Z", "2", t+"14:05:00", "4", "0", "0", "2", t+"14:06:00")
        self.assertEqual(problem.exception.code, 2)
        before = self.path.read_bytes()
        out = json.loads(run("report", "cli", "1"))
        self.assertEqual((out["total"], out["nearby"][0]["eventId"]), (1, "Z"))
        self.assertEqual(before, self.path.read_bytes())
        run("retract", *scope, "Z", "2", t+"14:10:00+08:00")
        self.assertEqual(json.loads(run("report", "cli", "1"))["total"], 0)
        self.assertTrue(json.loads(run("history", "cli", "Z"))["versions"][-1]["retracted"])
        run("purge", *scope, "--confirm-run", "cli")
        self.assertRaises(ValueError, self.view, scope=Scope("lab", *scope))
