"""Local Host → explicit approval → actual calculator contract → SQLite.

Keys is a first-party fake driver. No OS calculator, remote provider or user data.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from desktop.assistant import Assistant
from desktop.execution import calculator
from desktop.execution.test_calculator import Keys
from desktop.host import Host
from desktop.test_latest_result_unknown import settle, submit


class CalculationPreflight(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "profile.db"
        self.app = Assistant(self.path)
        self.driver = Keys()
        native = patch.object(calculator, "_native", return_value=self.driver)
        self.make = native.start()
        self.addCleanup(native.stop)
        self.host = Host(self.app, executor=calculator.execute, timeline=True)

    def test_unsupported_division_does_not_replace_the_previous_verified_result(self):
        previous = self.app.begin_result_attempt()
        self.app.record_result("从系统计算器读回：3 + 4 = 7。", generation=previous)
        for text, message in (("算7÷0", "除数不能为 0"),
                              ("算7÷2", "目前只支持能整除的除法"),
                              ("帮我计算七除以二", "目前只支持能整除的除法")):
            with self.subTest(text=text), patch.object(self.app, "begin_result_attempt",
                                                       wraps=self.app.begin_result_attempt) as begin:
                core = Host(self.app, executor=calculator.execute, timeline=True)
                v = submit(core, text)
                self.assertEqual((v["phase"], v["replySource"]), ("done", "local_validation_rejection"))
                self.assertIn(message, v["detail"])
                self.assertIn("未操作系统计算器", v["detail"])
                self.assertIsNone(v["taskId"])
                self.assertFalse(v["receiptCurrent"])
                self.assertFalse(core.approve("no-current-task"))
                begin.assert_not_called()
                self.make.assert_not_called()
                self.assertEqual(core.timeline.snapshot()["events"], [])
                reopened = Host(Assistant(self.path))
                self.assertEqual(submit(reopened, "上次结果")["detail"], "从系统计算器读回：3 + 4 = 7。")

    def test_exact_division_still_requires_its_own_explicit_approval(self):
        v = submit(self.host, "帮我计算零除以二")
        self.assertEqual(v["phase"], "awaiting_approval")
        self.assertIsNotNone(v["taskId"])
        self.assertIsNone(v["replySource"])
        self.assertFalse(self.host.approve("different-task"))
        self.make.assert_not_called()
        self.assertEqual(self.driver.events, [])
        self.assertTrue(self.host.command({"kind": "approve", "taskId": v["taskId"]}))
        done = settle(self.host)
        self.assertEqual((done["phase"], done["receipt"]["status"], done["receipt"]["result"]),
                         ("done", "verified", 0))
        self.assertEqual(self.driver.events, ["open", "clear", "0", "/", "2", "="])
        self.make.assert_called_once_with()
        reopened = Host(Assistant(self.path))
        self.assertIn("0 / 2 = 0", submit(reopened, "上次结果")["detail"])
        self.make.assert_called_once_with()

    def test_direct_calculator_entry_still_checks_division_without_host(self):
        for a, b, message in ((7, 2, "目前只支持能整除的除法"), (0, 0, "除数不能为 0")):
            with self.subTest(a=a, b=b):
                result = calculator.execute(a, "÷", b, approved=True)
                self.assertEqual(result["status"], "invalid")
                self.assertIn(message, result["detail"])
                self.assertEqual(result["submitted"], [])
        self.make.assert_not_called()
