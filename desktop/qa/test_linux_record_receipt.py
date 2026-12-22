"""Local counterexamples; optional UI test creates its own private Xvfb."""
import os
import shutil
import subprocess
import sys
import unittest
from unittest.mock import Mock

from desktop.qa.linux_record_receipt import SaveUnknown, verify_single_save


class SaveReceiptTests(unittest.TestCase):
    row = "001 006 001 002 002 001"

    def run_case(self, *, status="RECORD SAVED", new_count="ROWS 002",
                 row=None, title="RECORD LOADED", view_error=None, click_error=None):
        click = Mock(side_effect=click_error)
        ack = Mock(side_effect=status if isinstance(status, Exception) else None,
                   return_value=status)
        view = Mock(side_effect=view_error, return_value=(title, new_count,
                    self.row if row is None else row))
        calls = Mock()
        for name, fn in (("click", click), ("ack", ack), ("view", view)):
            calls.attach_mock(fn, name)
        try:
            result = verify_single_save(self.row, 1, click_save=click,
                                        visible_ack=ack, reopened_view=view)
        except SaveUnknown as exc:
            result = exc
        self.assertEqual(click.call_count, 1)
        order = [call[0] for call in calls.mock_calls]
        self.assertEqual(order, ["click"] if click_error else ["click", "ack", "view"])
        return result

    def test_acknowledged_save_still_needs_readback(self):
        self.assertIs(self.run_case(), True)

    def test_missing_or_failing_ack_recovers_from_reopened_view_without_resend(self):
        for status in ("", "RECORD INPUT", OSError("OCR unavailable")):
            with self.subTest(status=status):
                self.assertIs(self.run_case(status=status), False)

    def test_unchanged_or_double_increment_is_not_proof_even_if_row_matches(self):
        for status in ("RECORD SAVED", ""):
            for n in ("ROWS 001", "ROWS 003", "", "ROWS 00I"):
                with self.subTest(status=status, n=n):
                    self.assertIsInstance(self.run_case(status=status, new_count=n), SaveUnknown)

    def test_wrong_identity_wrong_field_prefix_and_wrong_title_are_unknown(self):
        for args in (dict(row="002 006 001 002 002 001"),
                     dict(row="001 006 001 002 003 001"),
                     dict(row=self.row + " 004"), dict(title="RECORD SAVED"),
                     dict(row=""), dict(title="RECORD READY", new_count="ROWS 000")):
            with self.subTest(args=args):
                self.assertIsInstance(self.run_case(**args), SaveUnknown)

    def test_restart_error_preserves_ack_state_and_hides_raw_exception_text(self):
        for ack, expected in (("RECORD SAVED", "observed"), ("", "missing")):
            outcome = self.run_case(status=ack, view_error=OSError("private OCR text"))
            self.assertIsInstance(outcome, SaveUnknown)
            self.assertIn("ack=" + expected, str(outcome))
            self.assertNotIn("private OCR", str(outcome))

    def test_uncertain_input_release_halts_before_another_action(self):
        outcome = self.run_case(click_error=OSError("lost connection"))
        self.assertIsInstance(outcome, SaveUnknown)
        self.assertIn("input delivery", str(outcome))


@unittest.skipUnless(os.environ.get("XK_RUN_PRIVATE_X11_TRIAL") == "1" and
                     shutil.which("xvfb-run"), "opt in with private Xvfb and Linux trial dependencies")
class IsolatedNativeLostAck(unittest.TestCase):
    def test_only_status_ocr_is_withheld_four_restarted_rows_remain_verifiable(self):
        script = """
from unittest.mock import patch
from desktop import screen_watch
actual = screen_watch.recognize
def lose_saved_status(image, **kwargs):
    text = actual(image, **kwargs)
    return '' if text.strip().upper() == 'RECORD SAVED' else text
with patch.object(screen_watch, 'recognize', lose_saved_status):
    from desktop.qa.linux_record_trial import _isolated_trial
    _isolated_trial()
"""
        p = subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 1400x650x24 -nolisten tcp",
                            sys.executable, "-c", script], check=False,
                           capture_output=True, text=True, timeout=170)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stdout.count("Save acknowledgement missing;"), 4)
        self.assertEqual(p.stdout.count("Verified after restart:"), 4)
        self.assertIn("Verified both local checkpoints", p.stdout)
