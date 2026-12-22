"""A queued screenshot can be newer than the original but older than the posted input.

Deterministic host-clock/device doubles. The change in pixels is NOT an oracle.
"""
from dataclasses import replace
import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from desktop.control.loop import Frame, InputOutcomeUnknown, run


class DispatchReadbackTest(unittest.TestCase):
    def scenario(self, captured, *, domain=None, missing=False, uncertain=False, stop=False):
        # Picture at 10; about to dispatch at 12; synchronous driver returns at 15.
        # At 20 the host receives the second picture. Its *capture* time varies.
        now = [12]
        halted = [False]
        calls = []
        old = Frame(b"original", 10, 10, 42, 10)
        after = Frame(b"changed before OR after posting", 10, 10, 42, captured)
        if domain is not None:
            after = replace(after, clock_domain=domain)
        if missing:
            after = SimpleNamespace(png=b"unknown provenance", width=10, height=10, focus=42)

        def read(*_):
            now[0] = 20
            halted[0] = stop
            return after

        def capture():
            calls.append(None)
            return old if len(calls) == 1 else read()

        def apply(*_):
            now[0] = 15
            if uncertain:
                raise InputOutcomeUnknown
            return True

        screen = Mock()
        screen.capture.side_effect = capture
        screen.capture_for_review.side_effect = read
        screen.review_target_is_current.return_value = True
        screen.apply.side_effect = apply
        local_review, handoff = Mock(), Mock()
        propose = Mock(side_effect=[
            json.dumps(dict(action="key", key="Tab", evidence="sample", expected="change")),
            json.dumps(dict(action="ask", evidence="sample", expected="clarify")),
        ])
        result = run("fictional", screen, propose, lambda _: True, lambda: halted[0], steps=2,
                     clock=lambda: now[0], pause=lambda _: None, review_unknown=local_review,
                     handoff_target=handoff)
        screen.apply.assert_called_once()
        handoff.assert_not_called()
        return result, propose, local_review

    def test_changed_picture_delivered_late_never_reaches_the_planner(self):
        # Includes a frame sampled *during* apply, after its entry fence but
        # before its return. Arrival order, pixel change and focus all agree.
        for at in (10, 11, 13, 15):
            with self.subTest(captured=at):
                result, planner, review = self.scenario(at)
                self.assertEqual(result, "readback_unavailable")
                planner.assert_called_once()
                review.assert_not_called()

    def test_unusable_or_other_clock_cannot_be_repaired_with_arrival_time(self):
        for at, options in [(21, {}), (float("nan"), {}), (None, {}), (True, {}),
                            (17, {"missing": True}), (17, {"domain": "camera-clock"})]:
            with self.subTest(captured=at, case=options):
                result, planner, _ = self.scenario(at, **options)
                self.assertEqual(result, "readback_unavailable")
                planner.assert_called_once()

    def test_fresh_post_dispatch_frame_allows_replanning_not_a_success_report(self):
        result, planner, _ = self.scenario(17)
        self.assertEqual(result, "needs_user")
        self.assertEqual(planner.call_count, 2)
        self.assertFalse(planner.call_args.args[2][0]["verified"])

    def test_local_review_after_uncertain_delivery_is_also_causally_scoped(self):
        for at, count in ((13, 0), (15, 0), (17, 1)):
            with self.subTest(captured=at):
                result, planner, review = self.scenario(at, uncertain=True)
                self.assertEqual(result, "input_outcome_unknown")
                planner.assert_called_once()
                self.assertEqual(review.call_count, count)

    def test_stop_during_readback_wins_over_a_fresh_frame(self):
        result, planner, _ = self.scenario(17, stop=True)
        self.assertEqual(result, "stopped")
        planner.assert_called_once()
