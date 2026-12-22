"""Former demo commands cannot execute, create a review offer, or reach chat."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from desktop.assistant import Assistant
from desktop.host import Host
from desktop.test_monitor_status import http_host


class RetiredActions(unittest.TestCase):
    def test_no_action_or_chat_fallback(self):
        with TemporaryDirectory() as folder:
            profile = Assistant(Path(folder) / "state.sqlite3")
            executor = Mock()
            host = Host(profile, executor=executor, enable_draft=True,
                        draft_executor=executor, owned_x11_draft_executor=executor)
            with patch.object(profile, "handle") as chat, http_host(host) as call:
                for text in ("录入附近事件 lab run 12302", "在 Mousepad 保存测试记录：314159"):
                    call({"kind": "text", "text": text})
                    state = call()
                    self.assertEqual(state["phase"], "error")
                    self.assertIsNone(state["taskId"])
                    self.assertIn("已移除", state["detail"])
                    self.assertNotIn(text, state["detail"])
                executor.assert_not_called()
                chat.assert_not_called()
            self.assertFalse(list(Path(folder).glob("*/Record.txt")))

    def test_removed_switch_rejected(self):
        run = subprocess.run([sys.executable, "-m", "desktop.host", "--no-browser",
                              "--mousepad-record"], capture_output=True, text=True, timeout=10)
        self.assertEqual(run.returncode, 2)
        self.assertIn("--mousepad-record", run.stderr)
