"""Card 05: no transport, service, real display, clipboard or target application API."""
import json
import time
import unittest
from unittest.mock import Mock

from desktop.control.loop import Frame, proposal, run
from desktop.control.x11 import X11


def response(text):
    return json.dumps(dict(action="type_text", text=text, evidence="Blank visible field",
                           expected="Exact draft appears"))


class ShortText(unittest.TestCase):
    def setUp(self):
        self.frame = Frame(b"before", 80, 64, 22, time.monotonic())

    def test_literal_is_preserved_and_controls_or_invisible_text_are_not_admitted(self):
        for value in ("Moon 42", "看书", "A" * 32):
            self.assertEqual(proposal(response(value), self.frame)["text"], value)
        for value in (None, [], "", "a" * 33, " leading", "end ", "extra  space", "ab\tcd",
                      "x\ny", "a\x1bb", "a\u200bb", "a\u202eb", "x\u2066y", "e\u0301",
                      "ab;cd", "x=1", "A\u00a0B", "\udfff"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                proposal(response(value), self.frame)

    def harness(self, screen, *, confirm=None, stopped=lambda: False, steps=4):
        self.decide = Mock(return_value=response("Moon 42"))
        self.confirm = Mock(return_value=True) if confirm is None else confirm
        self.review = Mock()
        return run("draft only", screen, self.decide, self.confirm, stopped,
                   steps=steps, pause=lambda _: None, review_unknown=self.review)

    def screen(self, authorized=True):
        screen = Mock()
        screen.capture.return_value = self.frame
        screen.supports_visible_text.return_value = authorized
        screen.review_target_is_current.return_value = True
        screen.apply.return_value = True
        screen.capture_for_review.side_effect = lambda *_: Frame(
            b"fresh", 80, 64, 22, time.monotonic())
        return screen

    def test_absent_or_ambiguous_capability_never_offers_approval_or_dispatch(self):
        for result in (False, None, 1, "supported", Mock(), "absent"):
            with self.subTest(result=result):
                screen = self.screen(result)
                if result == "absent":
                    del screen.supports_visible_text
                self.assertEqual(self.harness(screen), "text_input_unavailable")
                self.confirm.assert_not_called()
                screen.apply.assert_not_called()
                self.review.assert_not_called()
        # No Display connection, even for a direct call on the native adapter.
        x = X11.__new__(X11)
        self.assertIs(x.apply(self.frame, {"action": "type_text"}, lambda: False), False)

    def test_denial_focus_and_stop_are_independent_vetoes(self):
        for case, expected in (("decline", "stopped"), ("focus", "stale_review"),
                               ("stop during preflight", "stopped"), ("stale at apply", "stale")):
            with self.subTest(case=case):
                stop = []
                screen = self.screen()
                if case == "focus":
                    screen.review_target_is_current.return_value = False
                if case == "stop during preflight":
                    screen.supports_visible_text.side_effect = lambda *_: not stop.append(1)
                if case == "stale at apply":
                    screen.apply.return_value = False
                result = self.harness(screen, confirm=Mock(return_value=case != "decline"),
                                      stopped=lambda: bool(stop))
                self.assertEqual(result, expected)
                self.assertEqual(screen.apply.call_count, int(case == "stale at apply"))
                self.review.assert_not_called()

    def test_text_is_terminal_even_after_changed_or_missing_local_readback(self):
        for observed in ("same", "changed", "old sample", "mid-input cached", "missing", "wrong focus"):
            with self.subTest(observed=observed):
                screen = self.screen()
                if observed == "same":
                    screen.capture_for_review.side_effect = lambda *_: Frame(
                        self.frame.png, 80, 64, 22, time.monotonic())
                elif observed == "old sample":
                    screen.capture_for_review.side_effect = lambda *_: self.frame
                elif observed == "mid-input cached":
                    def save_intermediate(*_):
                        prefix = Frame(b"prefix", 80, 64, 22, time.monotonic())
                        screen.capture_for_review.side_effect = lambda *_: prefix
                        return True
                    screen.apply.side_effect = save_intermediate
                elif observed == "missing":
                    screen.capture_for_review.side_effect = lambda *_: None
                elif observed == "wrong focus":
                    screen.capture_for_review.side_effect = lambda *_: Frame(b"new", 80, 64, 23, time.monotonic())
                self.assertEqual(self.harness(screen), "unverified")
                self.assertEqual(self.review.call_count, int(observed in ("same", "changed")))
                self.decide.assert_called_once_with("draft only", self.frame, ())
                screen.apply.assert_called_once()
                screen.capture_for_review.assert_called_once()
                screen.capture.assert_called_once()

    def test_mutating_a_review_payload_cannot_substitute_different_text(self):
        screen = self.screen()
        self.assertEqual(self.harness(screen, confirm=lambda choice: not choice.update(text="other")),
                         "unverified")
        self.assertEqual(screen.apply.call_args.args[1]["text"], "Moon 42")

    def test_ambiguous_focus_and_non_boolean_confirmation_veto_text(self):
        for focus in (0, 1, None, True):
            with self.subTest(focus=focus):
                screen = self.screen()
                screen.capture.return_value = Frame(b"before", 80, 64, focus, time.monotonic())
                self.assertEqual(self.harness(screen), "stale_review")
                self.confirm.assert_not_called()
                screen.supports_visible_text.assert_not_called()
                screen.apply.assert_not_called()
        screen = self.screen()
        self.assertEqual(self.harness(screen, confirm=Mock(return_value="yes")), "stopped")
        screen.apply.assert_not_called()

    def test_partial_or_lost_receipt_never_replays(self):
        from desktop.control.loop import InputOutcomeUnknown
        screen = self.screen()
        screen.apply.side_effect = InputOutcomeUnknown("only part may have arrived")
        self.assertEqual(self.harness(screen), "input_outcome_unknown")
        self.decide.assert_called_once()
        screen.apply.assert_called_once()
        self.review.assert_called_once()
