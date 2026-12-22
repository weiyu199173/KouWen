"""Stop while a real SQLite writer is held; no native app or device calls."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import Mock, patch

from desktop.assistant import Assistant
from desktop.host import Host
from desktop.test_latest_result_unknown import settle, submit


DRAFT = "在系统编辑器写未保存草稿：虚构记录 B-007"


class ResultMarkerStop(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.app = Assistant(Path(tmp.name) / "profile.db")
        self.adapter = Mock(side_effect=AssertionError("must not access the editor"))
        self.host = Host(self.app, draft_executor=self.adapter, enable_draft=True, timeline=True)

    def marker(self):
        with self.app._db() as db:
            return db.execute("SELECT generation,state FROM result_guard WHERE k=1").fetchone()

    def approve_draft(self):
        v = submit(self.host, DRAFT)
        self.assertEqual(v["phase"], "awaiting_approval")
        self.assertTrue(self.host.approve(v["taskId"]))
        return v["taskId"]

    def run_before_checkpoint(self):
        initial = self.marker()
        entered = Event()
        real = self.app.begin_result_attempt

        def reserve(*args, **kwargs):
            entered.set()
            return real(*args, **kwargs)

        previous = self.app.handle("上次结果")["text"]
        with self.app._db() as writer, patch.object(self.app, "begin_result_attempt", side_effect=reserve):
            writer.execute("BEGIN IMMEDIATE")
            tid = self.approve_draft()
            self.assertTrue(entered.wait(2))
            self.assertTrue(self.host.stop(tid))
            self.assertEqual(self.host.snapshot()["phase"], "stopping")
            self.adapter.assert_not_called()  # SQLite writer remains held during Stop.
        settled = settle(self.host)
        self.adapter.assert_not_called()
        self.assertEqual((settled["phase"], settled["receipt"]["status"]), ("paused", "not-started"))
        self.assertIn("未启动系统编辑器", settled["detail"])
        self.assertEqual(self.marker(), initial)
        self.assertEqual(self.host.timeline.snapshot()["projection"], "paused")
        self.assertEqual(submit(Host(Assistant(self.app.path)), "上次结果")["detail"], previous)

    def test_stop_before_marker_keeps_confirmed_editor_history(self):
        g = self.app.begin_result_attempt()
        self.app.record_editor_readback(g)
        self.run_before_checkpoint()

    def test_stop_before_marker_keeps_previous_unknown_unknown(self):
        self.app.record_result("此前计算的示例结果")
        self.app.begin_result_attempt()
        self.run_before_checkpoint()

    def test_stop_before_marker_does_not_restore_cleared_result(self):
        self.app.record_result("应保持清空的示例结果")
        self.app.handle("忘掉上次结果")
        self.run_before_checkpoint()

    def test_stop_after_marker_never_restores_older_evidence(self):
        self.app.record_result("旧核实结果")
        entered, release = Event(), Event()
        real = self.app.begin_result_attempt

        def reserve(*args, **kwargs):
            value = real(*args, **kwargs)
            entered.set()
            if not release.wait(3):
                raise TimeoutError("test reservation barrier timed out")
            return value

        with patch.object(self.app, "begin_result_attempt", side_effect=reserve):
            try:
                tid = self.approve_draft()
                self.assertTrue(entered.wait(2))
                self.assertEqual(self.marker()[1], "unknown")
                self.assertTrue(self.host.stop(tid))
            finally:
                release.set()
                if self.host._worker is not None:
                    self.addCleanup(self.host._worker.join, 2)
            self.assertEqual(settle(self.host)["receipt"]["status"], "stopped")
        self.adapter.assert_not_called()
        reopened = submit(Host(Assistant(self.app.path)), "上次结果")
        self.assertIn("仍未确认", reopened["detail"])
        self.assertNotIn("旧核实结果", reopened["detail"])
