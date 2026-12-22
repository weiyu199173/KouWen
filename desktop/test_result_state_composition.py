"""Composition checks on a real Host/SQLite profile with owned, in-process adapters only."""
from contextlib import contextmanager
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event, current_thread
import unittest
from unittest.mock import Mock, patch

from desktop.assistant import Assistant
from desktop.host import Host
from desktop.test_latest_result_unknown import run_task, settle, submit


LOOKUP = "上次结果"
DRAFT = "在系统编辑器写未保存草稿：仅测试本地虚构样本 C-27"
UNSAVED = "已核对，但未能保存结果"
UNKNOWN = "仍未确认"


def calculator(a, op, b, *, approved, cancelled, on_event):
    if approved is not True or cancelled() or op != "+":
        raise AssertionError("unapproved fixture call")
    return {"status": "verified", "evidence": "native-calculator-display", "result": a+b}


class ResultStateComposition(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.path = Path(work.name) / "fixture.db"
        self.profile = Assistant(self.path)
        self.provider = Mock()
        self.profile.local_model = self.provider
        self.calc = Mock(side_effect=calculator)
        self.editor = Mock(side_effect=AssertionError("no editor operation is allowed"))
        self.a = Host(self.profile, executor=self.calc, draft_executor=self.editor,
                      enable_draft=True, timeline=True)
        self.b = Host(Assistant(self.path), executor=self.calc)

    def make_unsaved_a(self):
        self.profile.record_result("旧核实的虚构已入档结果 A-019")
        with patch.object(self.profile, "record_result", side_effect=OSError("fixture")):
            result = run_task(self.a, "算 3+4")
        self.assertEqual(result["receipt"]["status"], "verified")
        self.assertIn("未能保存结果", result["detail"])
        self.assertIn(UNSAVED, self.lookup(self.a))

    def marker(self):
        with self.profile._db() as db:
            return db.execute("""SELECT generation,state,body FROM result_guard
                                  LEFT JOIN results USING(k) WHERE k=1""").fetchone()

    def lookup(self, host):
        view = submit(host, LOOKUP)
        self.assertFalse(view["receiptCurrent"])
        self.assertIsNone(view["taskId"])
        return view["detail"]

    def restart_lookup(self):
        entry = """
import sys
from desktop.assistant import Assistant
from desktop.host import Host
from desktop.test_latest_result_unknown import submit
def unexpected(*a, **kw):
    raise SystemExit("restart lookup tried to execute")
host = Host(Assistant(sys.argv[1]), executor=unexpected, draft_executor=unexpected, enable_draft=True)
state = submit(host, '上次结果')
assert state["taskId"] is None and not state["receiptCurrent"]
print(state["detail"])
"""
        child = subprocess.run([sys.executable, "-B", "-c", entry, str(self.path)],
                               text=True, capture_output=True, check=True, timeout=5)
        return child.stdout.strip()

    def approve_draft(self):
        staged = submit(self.a, DRAFT)
        self.assertEqual(staged["phase"], "awaiting_approval")
        self.assertTrue(self.a.approve(staged["taskId"]))
        self.addCleanup(self.a._worker.join, 3)
        return staged["taskId"]

    def stop_while_sqlite_writer_held(self, expected_during, initial):
        at_sql, updates = Event(), []
        real_db = self.profile._db

        def trace(sql):
            sql = sql.strip().upper()
            # On the former implementation the first relevant statement was
            # the UPDATE itself; on the joined version it is the writer gate.
            if sql == "BEGIN IMMEDIATE" or sql.startswith("UPDATE RESULT_GUARD"):
                if sql.startswith("UPDATE"):
                    updates.append(sql)
                at_sql.set()

        @contextmanager
        def observed_db():
            with real_db() as db:
                if current_thread().name == "xukong-desktop-task":
                    db.set_trace_callback(trace)
                yield db

        with patch.object(self.profile, "_db", new=observed_db):
            with real_db() as writer:
                writer.execute("BEGIN IMMEDIATE")
                tid = self.approve_draft()
                self.assertTrue(at_sql.wait(2))
                self.assertTrue(self.a.stop(tid))
                self.assertEqual(self.a.snapshot()["phase"], "stopping")
                self.assertIn(expected_during, self.lookup(self.b))
                self.editor.assert_not_called()
            settled = settle(self.a)
        with self.subTest(proof="persistent marker/body"):
            self.assertEqual(self.marker(), initial)
        with self.subTest(proof="no generation update"):
            self.assertFalse(updates)
        self.assertEqual((settled["phase"], settled["receipt"]["status"]), ("paused", "not-started"))
        self.assertEqual(settled["receipt"]["taskId"], tid)
        self.assertEqual(self.a.timeline.snapshot()["projection"], "paused")

    def assert_no_side_effects(self, expected_calculator_calls):
        with self.profile._db() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM reminders").fetchone()[0], 0)
        self.provider.complete.assert_not_called()
        self.editor.assert_not_called()
        self.assertEqual(self.calc.call_count, expected_calculator_calls)

    def test_stop_before_sqlite_checkpoint_does_not_discard_old_local_readback(self):
        self.make_unsaved_a()
        initial = self.marker()
        self.assertEqual(initial[1], "unknown")
        self.stop_while_sqlite_writer_held(UNKNOWN, initial)
        local = self.lookup(self.a)
        self.assertIn(UNSAVED, local)
        self.assertNotIn("A-019", local)
        self.assertIn(UNKNOWN, self.lookup(self.b))
        self.assertIn(UNKNOWN, self.restart_lookup())
        self.assertIn("未添加提醒", submit(self.a, "明早九点提醒我核对这个结果")["detail"])
        self.assert_no_side_effects(1)

    def test_newest_saved_evidence_survives_stop_before_sqlite_checkpoint(self):
        self.make_unsaved_a()
        saved = run_task(self.b, "算 9+5")
        self.assertEqual(saved["receipt"]["status"], "verified")
        initial = self.marker()
        self.assertEqual(initial[1:], ("saved", saved["detail"]))
        self.stop_while_sqlite_writer_held(saved["detail"], initial)
        self.assertEqual(self.lookup(self.a), saved["detail"])
        self.assertEqual(self.lookup(self.b), saved["detail"])
        self.assertEqual(self.restart_lookup(), saved["detail"])
        self.assertIn("未添加提醒", submit(self.a, "明早九点提醒我核对这个结果")["detail"])
        self.assert_no_side_effects(2)

    def test_stop_after_sqlite_checkpoint_leaves_new_unknown_and_never_restores_a(self):
        self.make_unsaved_a()
        initial = self.marker()
        committed, release = Event(), Event()
        real_begin = self.profile.begin_result_attempt

        def after_commit(*args, **kwargs):
            generation = real_begin(*args, **kwargs)
            committed.set()
            if not release.wait(3):
                raise TimeoutError("test scheduling barrier")
            return generation

        with patch.object(self.profile, "begin_result_attempt", side_effect=after_commit):
            try:
                tid = self.approve_draft()
                self.assertTrue(committed.wait(2))
                self.assertEqual(self.marker()[:2], (initial[0]+1, "unknown"))
                self.assertTrue(self.a.stop(tid))
                self.assertIn(UNKNOWN, self.lookup(self.b))
            finally:
                release.set()
            result = settle(self.a)
        self.assertEqual(result["receipt"]["status"], "stopped")
        self.assertEqual(self.marker()[:2], (initial[0]+1, "unknown"))
        local = self.lookup(self.a)
        self.assertIn(UNKNOWN, local)
        self.assertNotIn(UNSAVED, local)
        self.assertNotIn("A-019", local)
        self.assertIn(UNKNOWN, self.restart_lookup())
        self.assertIn("未添加提醒", submit(self.a, "明早九点提醒我核对这个结果")["detail"])
        self.assert_no_side_effects(1)
