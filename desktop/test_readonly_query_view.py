"""Local-only query status regressions; no model, mic, capture or OS execution."""

from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
import unittest
from unittest.mock import Mock

from desktop.assistant import Assistant
from desktop.host import Host
from desktop.observation_ledger import Scope, register, observe


def settled(h, phase):
    end = monotonic() + 2
    while monotonic() < end:
        s = h.snapshot()
        if s["phase"] == phase:
            return s
        sleep(.005)
    raise AssertionError((phase, h.snapshot()["phase"]))


class ReadOnlyQueryProjectionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = self.enterContext(TemporaryDirectory())
        self.gateway = Mock(session=None)
        self.executor = Mock(return_value={"status":"verified",
                                           "evidence":"native-calculator-display",
                                           "result":31})
        self.path = Path(self.tmp) / "state.sqlite3"
        self.profile = Assistant(self.path)
        self.local_model = Mock(cloud=False)
        self.profile.local_model = self.local_model
        self.h = Host(self.profile, hermes=self.gateway, executor=self.executor, timeline=True)

    def ask(self, text, phase="done"):
        self.assertTrue(self.h.command({"kind":"text","text":text}))
        return settled(self.h, phase)

    def assert_query(self, info, source):
        self.assertEqual(info["replySource"], source)
        self.assertFalse(info["receiptCurrent"])
        self.assertIsNone(info["taskId"])
        self.gateway.ask.assert_not_called()
        self.assertEqual(self.local_model.mock_calls, [])

    def test_previous_result_before_and_after_a_separately_approved_execution(self):
        before = self.path.read_bytes()
        empty = self.ask("刚才的结果")
        self.assert_query(empty, "local_result_query")
        self.assertIn("还没有经过核对的操作结果", empty["detail"])
        self.assertIsNone(empty["receipt"])
        self.assertEqual(self.path.read_bytes(), before)
        self.executor.assert_not_called()

        pending = self.ask("算 17+14", "awaiting_approval")
        self.assertTrue(self.h.approve(pending["taskId"]))
        native = settled(self.h, "done")
        self.assertEqual(native["receipt"]["result"], 31)
        self.assertTrue(native["receiptCurrent"])
        self.assertIsNone(native["replySource"])
        before = self.path.read_bytes()
        previous = self.ask("刚才的结果")
        self.assert_query(previous, "local_result_query")
        self.assertIn("31", previous["detail"])
        self.assertEqual(previous["receipt"], native["receipt"])
        self.assertEqual(previous["taskReview"]["receipt"], "verified")
        self.assertEqual(self.path.read_bytes(), before)
        self.assertFalse(self.h.approve(pending["taskId"]))
        self.executor.assert_called_once()

    def test_unknown_previous_result_reports_no_retry_not_a_success_or_current_receipt(self):
        self.profile.begin_result_attempt()
        before = self.path.read_bytes()
        unknown = self.ask("刚才的结果", "error")
        self.assert_query(unknown, "local_result_query")
        self.assertIn("仍未确认", unknown["detail"])
        self.assertIn("没有重新执行", unknown["detail"])
        self.assertIsNone(unknown["receipt"])
        self.assertEqual(self.path.read_bytes(), before)
        self.executor.assert_not_called()

    def test_screen_summary_has_unverified_candidate_and_not_an_operation_or_model_reply(self):
        start = 1800000000
        scope = Scope("lab", "watch", "emit", "screen-ocr")
        with self.profile._db() as db:
            db.execute("BEGIN IMMEDIATE")
            register(db, scope, start, start + 7200, 0, 0, 50)
            observe(db, scope, "27", 1, start + 1, 2, 0, 0, 6, start + 3)
        before = self.path.read_bytes()
        summary = self.ask("查看观察简报 lab watch 1")
        self.assert_query(summary, "observation_summary")
        self.assertIn("总数未知，识别候选 1", summary["detail"])
        self.assertIn("不是实时监测、目标程序写入或外发回执", summary["detail"])
        self.assertIsNone(summary["receipt"])
        wrong = self.ask("查看观察简报 other watch 1")
        self.assert_query(wrong, "local_clarification")
        self.assertNotIn("候选 1", wrong["detail"])
        self.assertEqual(self.path.read_bytes(), before)
        self.executor.assert_not_called()
