"""G01/G05: retire stale decisions locally; no provider or desktop is opened."""
import json
import unittest
from unittest.mock import Mock, patch

from desktop.control import loop
from desktop.control.model import ProviderError


class RetireTests(unittest.TestCase):
    def setUp(self):
        self.frame = loop.Frame(b"synthetic frame", 12, 12, 1, 100)
        self.now, self.cancelled = 101, False
        self.screen = Mock()
        self.screen.review_target_is_current.return_value = True
        self.screen.capture.return_value = self.frame
        self.screen.apply.return_value = True  # The Host must guard even this permissive double.
        self.confirm = Mock(return_value=True)
        self.pause = Mock()
        self.click = json.dumps(dict(action="click", evidence="visible mark",
                                     expected="state changes", x=2, y=3))

    def run_loop(self, decide):
        return loop.run("fictional goal", self.screen, decide, self.confirm,
                        lambda: self.cancelled, steps=1, clock=lambda: self.now, pause=self.pause)

    def test_retired_provider_output_or_error_is_not_parsed_or_shown(self):
        for reason in ("stopped", "stale", "clock_backwards"):
            for result in (self.click, "{", TimeoutError("synthetic timeout"), ProviderError(503)):
                with self.subTest(reason=reason, kind=type(result).__name__):
                    self.setUp()
                    def late_return(goal, frame, history):
                        self.assertIs(frame, self.frame)
                        self.assertEqual(history, ())
                        self.now = 99 if reason == "clock_backwards" else 130
                        self.cancelled = reason == "stopped"
                        if isinstance(result, Exception):
                            raise result
                        return result
                    decide = Mock(side_effect=late_return)
                    with patch.object(loop, "proposal", wraps=loop.proposal) as parser:
                        self.assertEqual(self.run_loop(decide), "stopped" if reason == "stopped" else "stale")
                        parser.assert_not_called()
                    decide.assert_called_once()
                    self.confirm.assert_not_called()
                    self.screen.apply.assert_not_called()
                    self.pause.assert_not_called()

    def test_current_transport_and_malformed_decision_errors_still_surface(self):
        for error in (TimeoutError("synthetic timeout"), ProviderError(503)):
            with self.subTest(error=type(error).__name__):
                self.setUp()
                decide = Mock(side_effect=error)
                with self.assertRaises(type(error)) as caught:
                    self.run_loop(decide)
                self.assertIs(caught.exception, error)
                decide.assert_called_once()
                self.confirm.assert_not_called()
                self.screen.apply.assert_not_called()
        with self.assertRaises(ValueError):
            self.run_loop(Mock(return_value="{"))
        self.confirm.assert_not_called()
        self.screen.apply.assert_not_called()

    def test_stop_observed_during_parsing_is_seen_before_confirmation(self):
        for malformed in (False, True):
            with self.subTest(malformed=malformed):
                self.setUp()
                parser = loop.proposal
                def parse(raw, frame):
                    self.cancelled = True
                    return parser("{" if malformed else raw, frame)
                with patch.object(loop, "proposal", side_effect=parse):
                    self.assertEqual(self.run_loop(Mock(return_value=self.click)), "stopped")
                self.confirm.assert_not_called()
                self.screen.apply.assert_not_called()

    def test_confirmation_cannot_extend_ttl_or_override_local_stop(self):
        for action in ("click", "key", "ask", "done"):
            for reason in ("stopped", "stale"):
                with self.subTest(action=action, reason=reason):
                    self.setUp()
                    raw = self.click if action == "click" else json.dumps(
                        dict(action=action, evidence="state", expected="next",
                             **({"key":"Tab"} if action == "key" else {})))
                    def approve(choice):
                        self.assertEqual(choice["action"], action)
                        self.cancelled = reason == "stopped"
                        self.now = 130
                        return True
                    self.confirm.side_effect = approve
                    self.assertEqual(self.run_loop(Mock(return_value=raw)), reason)
                    self.confirm.assert_called_once()
                    self.screen.capture.assert_called_once()
                    self.screen.apply.assert_not_called()

    def test_completion_cannot_outlive_recheck_or_stop_during_recheck(self):
        raw = json.dumps(dict(action="done", evidence="visible", expected="complete"))
        for reason in ("stopped", "stale"):
            with self.subTest(reason=reason):
                self.setUp()
                def capture():
                    if self.screen.capture.call_count == 2:
                        self.now = 130
                        self.cancelled = reason == "stopped"
                    return self.frame
                self.screen.capture.side_effect = capture
                self.assertEqual(self.run_loop(Mock(return_value=raw)), reason)
                self.assertEqual(self.screen.capture.call_count, 2)
                self.screen.apply.assert_not_called()

    def test_current_input_has_one_dispatch_and_no_claim_from_a_final_frame(self):
        def observe():
            self.now += 1
            return loop.Frame(self.frame.png, 12, 12, 1, self.now)
        self.screen.capture.side_effect = observe
        self.assertEqual(self.run_loop(Mock(return_value=self.click)), "readback_focus_unbound")
        self.confirm.assert_called_once()
        self.screen.apply.assert_called_once()
        self.assertEqual(self.screen.capture.call_count, 2)
