"""User-initiated saved-result display after a restart; synthetic profiles, no I/O adapter."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event, Thread
import unittest
from unittest.mock import Mock, patch

from desktop.assistant import Assistant
from desktop.host import Host
from desktop.test_latest_result_unknown import submit


class ResultViewRevocation(unittest.TestCase):
    A, B = "synthetic-result-A-017", "synthetic-result-B-927"

    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory()))
        self.path = self.folder / "state.sqlite3"
        # Seed the previous session in a separate interpreter that then exits.
        subprocess.run([sys.executable, "-B", "-c",
                        "import sys; from desktop.assistant import Assistant; "
                        "Assistant(sys.argv[1]).record_result(sys.argv[2])",
                        str(self.path), self.A], check=True, timeout=5)
        self.model = Mock(cloud=False)
        self.gateway = Mock(session=None)
        self.executor = Mock(side_effect=AssertionError("no input permitted"))
        self.profile = Assistant(self.path, local_model=self.model)
        self.a = Host(self.profile, executor=self.executor, draft_executor=self.executor, hermes=self.gateway)
        self.b = Host(Assistant(self.path), executor=self.executor, draft_executor=self.executor)
        self.assertIn(self.A, submit(self.a, "上次结果")["detail"])
        self.assertFalse(self.a.stop_current())

    def tearDown(self):
        self.executor.assert_not_called()
        self.model.complete.assert_not_called()
        self.gateway.ask.assert_not_called()

    def blocked(self, *, native=False):
        state = self.a.snapshot(native=native)
        self.assertEqual(state["phase"], "error")
        self.assertIn("请重新查看", state["detail"])
        self.assertNotIn(self.A, str(state)); self.assertNotIn(self.B, str(state))
        self.assertIsNone(state["taskId"]); self.assertIsNone(state["receipt"])
        self.assertFalse(state["receiptCurrent"])
        if native:
            self.assertEqual(state["dueReminderOccurrences"], ())
        return state

    def test_shared_forget_invalidates_view_not_merely_a_new_query(self):
        self.assertIn("清空", submit(self.b, "忘掉上次结果")["detail"])
        self.blocked(); self.blocked(native=True)
        fresh = submit(self.a, "上次结果")
        self.assertIn("还没有经过核对", fresh["detail"])
        self.assertNotIn(self.A, str(fresh))

    def test_later_polls_keep_due_reminders_without_reopening_the_result(self):
        reminder = self.b.assistant.handle("五分钟后提醒我复核虚构样例",
            now=datetime.now(timezone.utc)-timedelta(minutes=10))
        self.assertEqual(self.a.snapshot()["reminder"]["id"], reminder["id"])
        submit(self.b, "忘掉上次结果")
        self.blocked(native=True)  # The in-flight mixed frame is discarded once.
        with patch.object(self.profile,"poll_result_view",side_effect=AssertionError("old result reopened")):
            later = self.a.snapshot()
            self.assertEqual(later["reminder"]["id"], reminder["id"])
            native = self.a.snapshot(native=True)
            self.assertEqual(native["dueReminderOccurrences"], ((reminder["id"], reminder["at"]),))
            self.assertEqual(native["reminder"]["text"], "复核虚构样例")
            for state in (later, native):
                self.assertNotIn(self.A, str(state))
                self.assertIsNone(state["receipt"])
                self.assertEqual(state["phase"], "error")

    def test_replacement_result_not_revealed_without_fresh_request(self):
        self.b.assistant.record_result(self.B)
        self.blocked(); self.blocked()
        self.assertEqual(submit(self.a, "上次结果")["detail"], self.B)

    def test_unknown_to_editor_changes_without_generation_increment(self):
        generation = self.b.assistant.begin_result_attempt()
        self.blocked()
        self.assertIn("仍未确认", submit(self.a, "上次结果")["detail"])
        self.b.assistant.record_editor_readback(generation)
        self.blocked()
        self.assertIn("已核对编辑器草稿，未保存", submit(self.a, "上次结果")["detail"])

    def test_other_profile_same_numbers_do_not_invalidate(self):
        other = Assistant(self.folder / "other.sqlite3")
        other.record_result(self.B)
        other.handle("忘掉上次结果")
        self.assertEqual(self.a.snapshot()["detail"], self.A)
        self.a.assistant = other
        self.blocked()

    def test_locked_guard_latches_redaction_after_unlock_without_waiting_or_writing(self):
        with sqlite3.connect(self.path) as writer:
            writer.execute("BEGIN EXCLUSIVE")
            self.blocked()
            writer.rollback()
        with patch.object(self.profile, "poll_result_view", side_effect=AssertionError("must not re-read")):
            self.blocked(native=True)
        self.assertEqual(submit(self.a, "上次结果")["detail"], self.A)

    def test_new_ui_turn_during_poll_cannot_publish_old_snapshot(self):
        entered, release = Event(), Event()
        real = self.profile.poll_result_view
        def wait(*args):
            rows = real(*args)
            entered.set()
            assert release.wait(3)
            return rows
        seen=[]
        with patch.object(self.profile, "poll_result_view", side_effect=wait):
            thread = Thread(target=lambda: seen.append(self.a.snapshot()))
            thread.start()
            try:
                self.assertTrue(entered.wait(2))
                self.assertTrue(self.a.command({"kind":"text","text":"你能做什么"}))
            finally:
                release.set(); thread.join(3)
        self.assertFalse(thread.is_alive())
        self.assertNotIn(self.A, str(seen[0]))
        self.assertNotIn("请重新查看", self.a.snapshot()["detail"])

if __name__ == "__main__":
    unittest.main()
