"""Local syntax guidance for an explicit, incomplete observation request."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from desktop.assistant import Assistant


class ObservationHelpTest(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.profile = Assistant(root / "state.sqlite3")

    def test_incomplete_request_names_the_source_without_reading_any_profile_storage(self):
        before = self.profile.path.read_bytes()
        with (
            patch.object(self.profile, "_db", side_effect=AssertionError("opened the profile DB")),
            patch("desktop.observation_ledger.pet_report", side_effect=AssertionError("loaded a report")),
        ):
            for text in ("查看观察简报", "查看观察简报 demo", "查看观察简报 demo run-17"):
                with self.subTest(text=text):
                    result = self.profile.handle(text, allow_cloud=False)
                    self.assertEqual(result["kind"], "clarify")
                    for phrase in ("同一个私有档案", "启动首行", "monitor.projectId", "monitor.runId",
                                   "1 表示第一段", "查看观察简报 lab watch-1 1"):
                        self.assertIn(phrase, result["text"])
                    self.assertNotIn("demo", result["text"])
        self.assertEqual(before, self.profile.path.read_bytes())

    def test_malformed_values_do_not_read_or_disclose_a_report(self):
        with (
            patch.object(self.profile, "_db", side_effect=AssertionError("opened the profile DB")),
            patch("desktop.observation_ledger.pet_report", side_effect=AssertionError("loaded a report")),
        ):
            for text in ("查看观察简报 lab ../bad", "查看观察简报 lab run 0", "查看观察简报 lab run 1 扫描"):
                with self.subTest(text=text):
                    result = self.profile.handle(text, allow_cloud=False)
                    self.assertEqual(result["kind"], "clarify")
                    self.assertNotIn("monitor.projectId", result["text"])
                    self.assertNotIn("../bad", result["text"])

    def test_full_request_still_passes_only_the_explicit_scope(self):
        result = {"kind": "observation_summary", "text": "虚构只读凭据"}
        with (
            patch.object(self.profile, "_db", side_effect=AssertionError("opened the profile DB")),
            patch("desktop.observation_ledger.pet_report", return_value=result) as report,
        ):
            received = self.profile.handle("查看观察简报 lab run-17 2", allow_cloud=False)
        report.assert_called_once_with(self.profile.path, "lab", "run-17", 2)
        self.assertEqual(received, result)
