"""Synthetic timing tests only; deliberately no system/browser surfaces."""
from dataclasses import replace
import threading
import unittest

from .workflow_guard import Loss, SourceCheckpoint, SourceHandoffGate, Stage


def proof(seq=10, *, document=1, foreground=4, binding="owned-test", visible=True):
    return SourceCheckpoint(binding, document, foreground, seq, visible)


class Contract(unittest.TestCase):
    def test_only_one_ordered_turn_no_effect_certified(self):
        g = SourceHandoffGate(proof())
        for n, stage in enumerate((Stage.LAUNCH, Stage.SUBMIT, Stage.READBACK), 11):
            self.assertTrue(g.checkpoint(stage, proof(n)))
        self.assertTrue(g.confirm_readback(owned_exact=True))
        self.assertTrue(g.checkpoint(Stage.REVEAL, proof(14)))
        s = g.state()
        self.assertEqual(s.allowed, (Stage.LAUNCH, Stage.SUBMIT, Stage.READBACK, Stage.REVEAL))
        self.assertTrue(s.independent_readback_confirmed)
        self.assertTrue(s.submission_may_have_started)
        self.assertTrue(s.reveal_may_have_started)
        self.assertFalse(g.checkpoint(Stage.REVEAL, proof(15)))
        self.assertEqual(g.state().loss, Loss.BAD_SEQUENCE)
        self.assertEqual(g.state().allowed, s.allowed)

    def test_exact_binding_document_and_foreground_lifetime(self):
        for patch in ({"binding":"sibling"}, {"document":2}, {"foreground":5},
                      {"foreground_confirmed":False}):
            with self.subTest(patch=patch):
                g = SourceHandoffGate(proof())
                self.assertFalse(g.checkpoint(Stage.LAUNCH, replace(proof(11), **patch)))
                self.assertEqual(g.state().loss, Loss.SOURCE_LOST)
                self.assertFalse(g.checkpoint(Stage.LAUNCH, proof(12)))
                self.assertFalse(g.state().launch_may_have_started)

    def test_never_accepts_copied_stale_proof_missing_proof_or_out_of_order(self):
        for subject, stage, why in (
                (proof(10), Stage.LAUNCH, Loss.BAD_CHECKPOINT),
                (proof(9), Stage.LAUNCH, Loss.BAD_CHECKPOINT),
                (None, Stage.LAUNCH, Loss.OBSERVATION_UNAVAILABLE),
                (proof(11), "launch", Loss.BAD_SEQUENCE),
                (proof(11), Stage.SUBMIT, Loss.BAD_SEQUENCE),
                (proof(11), Stage.REVEAL, Loss.BAD_SEQUENCE)):
            with self.subTest(subject=subject, stage=stage):
                g = SourceHandoffGate(proof())
                self.assertFalse(g.checkpoint(stage, subject))
                self.assertEqual(g.state().loss, why)
                self.assertFalse(g.state().launch_may_have_started)

    def test_reveal_needs_independent_positive_receipt(self):
        for observed in (False, 1, None, "yes"):
            with self.subTest(observed=observed):
                g = self.reading()
                self.assertFalse(g.confirm_readback(owned_exact=observed))
                self.assertFalse(g.checkpoint(Stage.REVEAL, proof(14)))
                self.assertEqual(g.state().loss, Loss.READBACK_REJECTED)
        g = self.reading()
        self.assertFalse(g.checkpoint(Stage.REVEAL, proof(14)))
        self.assertEqual(g.state().loss, Loss.BAD_SEQUENCE)

    def reading(self):
        g = SourceHandoffGate(proof())
        for n, stage in enumerate((Stage.LAUNCH, Stage.SUBMIT, Stage.READBACK), 11):
            self.assertTrue(g.checkpoint(stage, proof(n)))
        return g

    def test_worker_thread_cannot_confirm_or_claim_owner_checkpoint(self):
        g = self.reading()
        witnessed = []
        t = threading.Thread(target=lambda: witnessed.append(g.confirm_readback(owned_exact=True)))
        t.start(); t.join(2)
        self.assertFalse(t.is_alive())
        self.assertEqual(witnessed, [False])
        self.assertFalse(g.checkpoint(Stage.REVEAL, proof(14)))
        self.assertEqual(g.state().loss, Loss.BAD_CHECKPOINT)

    def test_loss_before_each_boundary_denies_that_stage(self):
        stages = (Stage.LAUNCH, Stage.SUBMIT, Stage.READBACK, Stage.REVEAL)
        for i, stage in enumerate(stages):
            with self.subTest(stage=stage):
                g = SourceHandoffGate(proof())
                for serial, earlier in enumerate(stages[:i], 11):
                    self.assertTrue(g.checkpoint(earlier, proof(serial)))
                if stage is Stage.REVEAL:
                    self.assertTrue(g.confirm_readback(owned_exact=True))
                # The event-side loss must latch before the owner reaches the
                # boundary, even though this owner receives a still-old proof.
                ready = threading.Barrier(2, timeout=2)
                ended = threading.Event()
                def invalidate():
                    ready.wait()
                    g.latch_loss(Loss.SOURCE_LOST)
                    ended.set()
                producer = threading.Thread(target=invalidate)
                producer.start()
                ready.wait(); self.assertTrue(ended.wait(2)); producer.join(2)
                self.assertFalse(producer.is_alive())
                self.assertFalse(g.checkpoint(stage, proof(11+i)))
                self.assertEqual(g.state().allowed, stages[:i])
                g.latch_loss(Loss.STOP_REQUESTED)
                self.assertEqual(g.state().loss, Loss.SOURCE_LOST)
                self.assertFalse(g.checkpoint(stage, proof(30, foreground=5)))

    def test_event_after_submission_permit_cannot_claim_no_write(self):
        g = SourceHandoffGate(proof())
        self.assertTrue(g.checkpoint(Stage.LAUNCH, proof(11)))
        granted = threading.Barrier(2, timeout=2)
        ended = threading.Event()
        def invalidate():
            granted.wait()
            g.latch_loss(Loss.STOP_REQUESTED)
            ended.set()
        producer = threading.Thread(target=invalidate)
        producer.start()
        self.assertTrue(g.checkpoint(Stage.SUBMIT, proof(12)))
        granted.wait(); self.assertTrue(ended.wait(2)); producer.join(2)
        self.assertFalse(producer.is_alive())
        self.assertFalse(g.checkpoint(Stage.READBACK, proof(13)))
        self.assertTrue(g.state().submission_may_have_started)
        self.assertFalse(g.state().independent_readback_confirmed)
        self.assertFalse(g.state().reveal_may_have_started)

    def test_loss_while_reading_disregards_late_positive_evidence(self):
        g = self.reading()
        g.latch_loss(Loss.STOP_REQUESTED)
        self.assertFalse(g.confirm_readback(owned_exact=True))
        self.assertFalse(g.checkpoint(Stage.REVEAL, proof(14)))
        self.assertTrue(g.state().submission_may_have_started)
        self.assertFalse(g.state().independent_readback_confirmed)


if __name__ == "__main__":
    unittest.main()
