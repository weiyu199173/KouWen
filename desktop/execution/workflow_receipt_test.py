"""Synthetic writer failures, with no browser or OS effects."""
import unittest

from .workflow import EditorAttempt, WorkflowBusy
from .workflow_test import A, EDITOR_ID, Lab, ROW_A, ROW_B, editor_receipt


class EditorReceiptTests(unittest.TestCase):
    def run_attempt(self, receipt, *, stop=False):
        lab = Lab()
        approval = lab.w.begin(ROW_A)

        def write(*_):
            if stop:
                lab.w.stop()
            return EditorAttempt(receipt, EDITOR_ID)

        lab.writer_override = write
        result = lab.w.approve(approval.revision, approval.capability, approved=True)
        self.assertEqual(lab.steps().count("submit"), 1)
        self.assertNotIn("independent-read", lab.steps())
        return lab, result

    def test_false_sent_flag_alone_cannot_unlock_another_write(self):
        for receipt in (
            dict(status="unverified", sent=False, submittedCount=1),
            dict(status="unverified", sent=False),
            dict(status="busy", sent=False, submittedCount=False),
            dict(status="unavailable", sent=False, submittedCount=0, length=12),
            dict(status="denied", sent=False, submittedCount=0, evidence="native-editor-readback"),
            dict(status="verified", sent=False, submittedCount=0),
        ):
            with self.subTest(receipt=receipt):
                lab, result = self.run_attempt(receipt)
                self.assertEqual(result.phase, "unverified")
                self.assertIsNone(result.submitted)
                for retry in (lab.w.begin, lab.w.correct):
                    with self.assertRaises(WorkflowBusy):
                        retry(ROW_B)
                self.assertEqual(lab.steps().count("browser"), 2)
                self.assertEqual(lab.w.view(), result)

    def test_conflicting_stop_does_not_rearm_the_workflow(self):
        receipt = dict(status="stopped", sent=False, submittedCount=1,
                       stopRequested=True, stopConfirmed=True)
        lab, result = self.run_attempt(receipt, stop=True)
        self.assertEqual(result.phase, "stop-unconfirmed")
        self.assertIsNone(result.submitted)
        self.assertFalse(result.stop_confirmed)
        with self.assertRaises(WorkflowBusy):
            lab.w.correct(ROW_B)

    def test_consistent_zero_still_allows_a_fresh_approval(self):
        for status in ("unverified", "busy", "unavailable", "stopped"):
            with self.subTest(status=status):
                stop = status == "stopped"
                lab, result = self.run_attempt(dict(status=status, sent=False, submittedCount=0,
                    stopRequested=stop, stopConfirmed=stop), stop=stop)
                self.assertIs(result.submitted, False)
                self.assertEqual(result.phase, "stopped" if stop else "unverified")
                self.assertIsNotNone(lab.w.begin(ROW_B))
                self.assertEqual(lab.steps().count("submit"), 1)

    def test_late_mutation_during_readback_cannot_turn_success_into_a_confirmed_stop(self):
        lab = Lab()
        receipt = editor_receipt(A)
        lab.writer_override = lambda *_: EditorAttempt(receipt, EDITOR_ID)

        def read(*_):
            lab.w.stop()
            receipt.clear()
            receipt.update(status="stopped", sent=True, submittedCount=1,
                           stopRequested=True, stopConfirmed=True)

        lab.editor_override = read
        approval = lab.w.begin(ROW_A)
        result = lab.w.approve(approval.revision, approval.capability, approved=True)
        self.assertEqual(result.phase, "stop-unconfirmed")
        self.assertTrue(result.submitted)
        self.assertFalse(result.stop_confirmed)
        with self.assertRaises(WorkflowBusy):
            lab.w.begin(ROW_B)
