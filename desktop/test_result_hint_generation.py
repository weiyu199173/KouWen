"""Only owned fixture adapters: real Host commands and independent SQLite connections."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import Mock, patch

from desktop.assistant import Assistant
from desktop.execution import editor_draft
from desktop.execution.test_editor_draft import Driver
from desktop.host import Host
from desktop.test_latest_result_unknown import run_task, settle, submit


QUERY = "上次结果"
DRAFT = "仅用于验证的虚构编辑器内容 B-071"
KNOWN_UNSAVED = "已核对，但未能保存结果"
UNKNOWN = "仍未确认"
VERIFIED_EDITOR = "已核对编辑器草稿，未保存为可引用结果。"
EMPTY = "还没有经过核对的操作结果。"


def calculator(a, op, b, *, approved, cancelled, on_event):
    if approved is not True or cancelled() or op != "+":
        raise AssertionError("unapproved operation in test fixture")
    return {"status":"verified", "evidence":"native-calculator-display", "result":a+b}


class ResultHintGeneration(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "profile.db"
        self.profile = Assistant(self.path)
        self.calc = Mock(side_effect=calculator)
        self.a = Host(self.profile, executor=self.calc)
        self.b = Host(Assistant(self.path), executor=self.calc, draft_executor=editor_draft.execute_draft, enable_draft=True)

    def make_unsaved(self):
        self.profile.record_result("旧已入档的虚构记录 A-019")
        with patch.object(self.profile, "record_result", side_effect=OSError("fixture write failure")):
            receipt = run_task(self.a, "算 3+4")
        self.assertEqual(receipt["receipt"]["status"], "verified")
        self.assertIn("未能保存结果", receipt["detail"])

    def lookup(self, host):
        state = submit(host, QUERY)
        self.assertIsNone(state["taskId"])
        self.assertFalse(state["receiptCurrent"])
        return state["detail"]

    def restart_lookup(self):
        entry = (
            "from desktop.assistant import Assistant; from desktop.host import Host; "
            "from desktop.test_latest_result_unknown import submit; import sys; "
            "print(submit(Host(Assistant(sys.argv[1])), '上次结果')['detail'])"
        )
        child = subprocess.run([sys.executable, "-B", "-c", entry, str(self.path)],
                               text=True, capture_output=True, check=True, timeout=5)
        return child.stdout.strip()

    def reminder_count(self):
        with self.profile._db() as db:
            return db.execute("SELECT COUNT(*) FROM reminders").fetchone()[0]

    def test_same_unresolved_attempt_is_not_a_saved_or_reusable_result(self):
        self.make_unsaved()
        local = Mock()
        self.profile.local_model = local
        self.assertIn(KNOWN_UNSAVED, self.lookup(self.a))
        self.assertIn(UNKNOWN, self.lookup(self.b))
        self.assertIn(UNKNOWN, self.restart_lookup())
        self.assertNotIn("A-019", self.lookup(self.a))
        reminder = submit(self.a, "明早九点提醒我核对这个结果")
        self.assertIn("未添加提醒", reminder["detail"])
        self.assertEqual(self.reminder_count(), 0)
        local.complete.assert_not_called()
        self.calc.assert_called_once()

    def test_newer_verified_editor_and_saved_result_replace_stale_window_hint(self):
        self.make_unsaved()
        driver = Driver(("", DRAFT))
        with patch.object(editor_draft, "_native", return_value=("Notepad", driver)) as factory:
            settled = run_task(self.b, "在系统编辑器写未保存草稿：" + DRAFT)
        self.assertEqual(settled["receipt"]["status"], "verified")
        factory.assert_called_once_with()
        self.assertEqual(driver.calls.count("write"), 1)
        self.assertEqual(self.lookup(self.a), VERIFIED_EDITOR)
        self.assertEqual(self.restart_lookup(), VERIFIED_EDITOR)
        reply = run_task(self.b, "算 9+5")["detail"]
        self.assertEqual(self.lookup(self.a), reply)
        self.assertEqual(self.restart_lookup(), reply)
        # A read-only query must not turn a weak contextual reference into a write.
        self.assertIn("未添加提醒", submit(self.a, "明早九点提醒我核对这个结果")["detail"])
        self.assertEqual(self.reminder_count(), 0)
        self.assertEqual(self.calc.call_count, 2)

    def test_explicit_clear_from_another_window_stays_cleared(self):
        self.make_unsaved()
        self.assertIn("已清空", submit(self.b, "忘掉上次结果")["detail"])
        self.assertEqual(self.lookup(self.a), EMPTY)
        self.assertEqual(self.restart_lookup(), EMPTY)
        self.calc.assert_called_once()

    def test_newer_unknown_beats_the_older_readback_hint(self):
        self.make_unsaved()
        entered, release = Event(), Event()

        def held(*_args, **_kwargs):
            entered.set()
            if not release.wait(3):
                raise TimeoutError("test editor gate")
            return {"status":"unverified", "sent":True, "submittedCount":1}

        new = Host(Assistant(self.path), draft_executor=held, enable_draft=True)
        stage = submit(new, "在系统编辑器写未保存草稿：" + DRAFT)
        self.assertTrue(new.approve(stage["taskId"]))
        try:
            self.assertTrue(entered.wait(2))
            self.assertIn(UNKNOWN, self.lookup(self.a))
            self.assertNotIn(KNOWN_UNSAVED, self.lookup(self.a))
        finally:
            release.set()
            new._worker.join(3)
        self.assertEqual(settle(new)["receipt"]["status"], "unverified")
        self.assertIn(UNKNOWN, self.restart_lookup())
        self.calc.assert_called_once()

    def test_equal_generations_in_an_independent_profile_are_not_authority(self):
        self.make_unsaved()
        independent = Assistant(self.path.with_name("another-profile.db"))
        independent.record_result("完全隔离的虚构已入档结果")
        independent.begin_result_attempt()  # same number as the first profile's unsaved attempt
        other = Host(independent)
        self.assertIn(UNKNOWN, self.lookup(other))
        # No project switch is exposed; this tests future in-process reuse only.
        self.a.assistant = independent
        self.assertIn(UNKNOWN, self.lookup(self.a))
        self.assertNotIn(KNOWN_UNSAVED, self.lookup(self.a))
        self.assertIn(UNKNOWN, self.restart_lookup())
        self.calc.assert_called_once()

    def test_suppresses_result_if_same_profile_object_changes_path_after_read(self):
        other = Assistant(self.path.with_name("switched-profile.db"))
        self.profile.record_result("旧路径的虚构结果 A-082")
        other.record_result("新路径的虚构结果 B-083")
        read, release = Event(), Event()
        real_lookup = self.profile._lookup_result

        def hold(**options):
            answer = real_lookup(**options)
            read.set()
            if not release.wait(3):
                raise TimeoutError("test publication gate")
            return answer

        with patch.object(self.profile, "_lookup_result", side_effect=hold):
            try:
                self.assertTrue(self.a.command({"kind":"text", "text":QUERY}))
                self.assertTrue(read.wait(2))
                self.profile.path = other.path  # fixture only; no product path switch exists
            finally:
                release.set()
            rejected = settle(self.a)
        self.assertEqual(rejected["phase"], "error")
        self.assertIn("档案已变更", rejected["detail"])
        self.assertNotIn("A-082", rejected["detail"])
        self.assertFalse(rejected["receiptCurrent"])
        self.assertEqual(self.lookup(self.a), "新路径的虚构结果 B-083")
        self.assertEqual(self.restart_lookup(), "旧路径的虚构结果 A-082")
        self.calc.assert_not_called()
