"""Synthetic host-only scope admission. No provider, native pixels, or input device."""
from dataclasses import replace
import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from desktop.control.loop import Frame, ReadbackTarget, note_changed_target, offer_unknown_review, run
from desktop.control.readback import TargetScope, scope_issue


SCOPE = TargetScope(owner=1234, display=7, width=20, height=10, generation=11)
FIRST = Frame(b"fictional", 40, 20, 404, 10, target_scope=SCOPE)


class LocalTargetScope(unittest.TestCase):
    def test_same_pixels_are_not_a_receipt_for_a_different_instance_or_geometry(self):
        for changed, expected in (
                (replace(SCOPE, owner=5678), "readback_target_changed"),
                (replace(SCOPE, display=8), "readback_target_changed"),
                (replace(SCOPE, generation=12), "readback_target_changed"),
                (replace(SCOPE, generation=None), "readback_scope_unbound"),
                (replace(SCOPE, width=40, height=20), "readback_geometry_changed"),
                (None, "readback_scope_unbound")):
            new = replace(FIRST, target_scope=changed, captured=11)
            with self.subTest(scope=changed):
                for old, other in ((FIRST, new), (new, FIRST)):
                    self.assertEqual(scope_issue(old, other), expected)
                    self.assertFalse(old.matches(other))
        self.assertTrue(FIRST.matches(replace(FIRST, captured=11)))
        self.assertNotIn("1234", repr(FIRST))

    def test_missing_or_ill_typed_witness_is_not_legacy_or_a_valid_empty_scope(self):
        legacy = replace(FIRST, target_scope=None)
        self.assertIsNone(scope_issue(legacy, legacy))
        self.assertEqual(scope_issue(legacy, legacy, required=True), "readback_scope_unbound")
        unknown = SimpleNamespace(focus=404, width=40, height=20)  # missing field, not legacy
        self.assertEqual(scope_issue(unknown, unknown), "readback_scope_unbound")
        for scope in ({"owner": 1234}, replace(SCOPE, owner=True), replace(SCOPE, owner=0),
                      replace(SCOPE, display=False), replace(SCOPE, display=-1),
                      replace(SCOPE, width=1.0), replace(SCOPE, height=-1),
                      replace(SCOPE, generation=True), replace(SCOPE, generation=0)):
            frame = replace(FIRST, target_scope=scope)
            with self.subTest(scope=scope):
                self.assertEqual(scope_issue(frame, frame), "readback_scope_unbound")
                self.assertFalse(frame.matches(frame))
        for field, value in (("width", True), ("height", 20.0), ("height", 0)):
            frame = replace(FIRST, **{field: value})
            self.assertEqual(scope_issue(frame, frame), "readback_scope_unbound")
        # Fewer platform witnesses are weaker, not a substitute for a known generation.
        partial = replace(FIRST, target_scope=replace(SCOPE, generation=None, display=0))
        self.assertIsNone(scope_issue(partial, partial, required=True))

    def test_native_driver_cannot_silently_enter_older_x11_mode_or_send_invalid_first_frame(self):
        for frame in (replace(FIRST, target_scope=None), replace(FIRST, target_scope=1),
                      replace(FIRST, target_scope=replace(SCOPE, owner=False)), replace(FIRST, focus=True)):
            with self.subTest(frame=frame):
                screen = Mock(requires_target_scope=True)
                screen.capture.return_value = frame
                decide, confirm = Mock(), Mock()
                status = run("sample", screen, decide, confirm, lambda: False, clock=lambda: 11)
                self.assertEqual(status, "stale_review")  # no claim of a submission
                decide.assert_not_called()
                confirm.assert_not_called()
                screen.apply.assert_not_called()

    def test_wait_does_not_consume_mismatched_target_as_an_unchanged_frame(self):
        for after in (replace(FIRST, target_scope=None),
                      replace(FIRST, target_scope=replace(SCOPE, display=8))):
            with self.subTest(frame=after):
                screen = Mock(requires_target_scope=True)
                # A later return to the first scope must not wash out the intervening mismatch.
                screen.capture.side_effect = [FIRST, replace(after, captured=11), replace(FIRST, captured=12)]
                model = Mock(return_value=json.dumps(dict(action="wait", evidence="sample", expected="change")))
                confirm = Mock()
                result = run("sample", screen, model, confirm, lambda: False, wait_polls=2, steps=2,
                             clock=lambda: 13, pause=lambda _: None)
                self.assertEqual(result, "stale_review")
                self.assertEqual(screen.capture.call_count, 2)
                model.assert_called_once()
                confirm.assert_not_called()
                screen.apply.assert_not_called()

    def test_native_uncertain_review_requires_same_scope_and_current_local_metadata(self):
        for old, scope, final, gate_calls, reviews in (
                (FIRST, SCOPE, True, 1, 1), (FIRST, SCOPE, False, 1, 0),
                (FIRST, SCOPE, 1, 1, 0), (FIRST, replace(SCOPE, owner=5678), True, 0, 0),
                (FIRST, None, True, 0, 0), (replace(FIRST, target_scope=None), None, True, 0, 0)):
            with self.subTest(scope=scope, final=final):
                now = [11]
                current = replace(FIRST, captured=12, target_scope=scope)
                screen = Mock(requires_target_scope=True)
                def capture(*_):
                    now[0] = 12
                    return current
                screen.capture_for_review.side_effect = capture
                screen.review_capture_is_current.return_value = final
                review = Mock()
                offer_unknown_review(screen, old, lambda: False, lambda: now[0], review, dispatched_by=11)
                self.assertEqual(screen.review_capture_is_current.call_count, gate_calls)
                self.assertEqual(review.call_count, reviews)
                screen.apply.assert_not_called()

    def test_final_success_rechecks_current_native_target_after_matching_capture(self):
        screen = Mock(requires_target_scope=True)
        screen.capture.side_effect = [FIRST, replace(FIRST, captured=11)]
        screen.review_target_is_current.side_effect = [True, False]
        model = Mock(return_value=json.dumps(dict(action="done", evidence="sample", expected="complete")))
        result = run("sample", screen, model, lambda _: True, lambda: False, steps=1, clock=lambda: 11)
        self.assertEqual(result, "stale")
        self.assertEqual(screen.review_target_is_current.call_count, 2)
        model.assert_called_once()
        screen.apply.assert_not_called()

    def test_final_target_check_does_not_refresh_either_frame_or_override_stop(self):
        for delay, stop_after, expected in ((0,False,"user_verified"),(28,False,"user_verified"),
                (29,False,"stale"),(31,False,"stale"),(31,True,"stopped")):
            with self.subTest(delay=delay, stop=stop_after):
                now=[11]; stopped=[False]
                screen=Mock(requires_target_scope=True)
                last=replace(FIRST,captured=11)
                screen.capture.side_effect=[FIRST,last]
                def check(frame):
                    if frame is last: now[0]+=delay; stopped[0]=stop_after
                    return True
                screen.review_target_is_current.side_effect=check
                model=Mock(return_value=json.dumps(dict(action="done",evidence="test",expected="test")))
                self.assertEqual(run("fixture",screen,model,lambda _:True,lambda:stopped[0],
                    steps=1,clock=lambda:now[0]),expected)
                screen.apply.assert_not_called();model.assert_called_once()

    def test_native_target_cannot_be_armed_or_observed_through_legacy_handoff(self):
        other = replace(FIRST, focus=405, captured=11)
        handoff = Mock()
        for left, right in ((FIRST, other), (FIRST, replace(other, target_scope=None)),
                            (replace(FIRST, target_scope=None), other)):
            note_changed_target(left, right, handoff)
        handoff.assert_not_called()
        target = ReadbackTarget(other.focus, other.width, other.height, other.captured)
        self.assertFalse(target.matches(other))
        self.assertTrue(target.matches(replace(other, target_scope=None)))
