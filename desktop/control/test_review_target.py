"""CLI+X11 metadata logic with synthetic frames; no live service, Tk, or X server."""
import io
import json
import os
import sys
import time
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

from desktop.control import cli
from desktop.control.loop import Frame, run
from desktop.control.x11 import X11


class StaleReviewTests(unittest.TestCase):
    def trial(self, action, drift, *, approve=False):
        screen = X11.__new__(X11)
        screen.X = SimpleNamespace(NONE=0, PointerRoot=1)
        screen.root, screen.db = Mock(), Mock()
        state = {"focus": 100, "width": 12, "height": 12}
        screen.db.get_input_focus.side_effect = lambda: SimpleNamespace(
            focus=SimpleNamespace(id=state["focus"]))

        def geometry():
            if drift == "during_query":
                state["focus"] = 200
            if drift == "connection_lost":
                raise OSError("synthetic X protocol fault")
            return SimpleNamespace(width=state["width"], height=state["height"])

        screen.root.get_geometry.side_effect = geometry
        original = Frame(b"fictional", 12, 12, 100, time.monotonic())
        screen.frame = original
        screen.capture = Mock(side_effect=lambda: original if screen.capture.call_count == 1 else
                              Frame(original.png, 12, 12, 100, time.monotonic()))
        screen.apply = Mock(return_value=True)
        screen.close = Mock()
        decisions = []

        def delayed_decision(goal, frame, history):
            decisions.append((frame, history))
            # Deterministic order: the owner changes focus after the original
            # frame is sent and *before* any answer can reach the review.
            if drift == "other_window":
                state["focus"] = 200
            elif drift == "wider":
                state["width"] += 1
            elif drift == "shorter":
                state["height"] -= 1
            answer = dict(action=action, evidence="original synthetic frame", expected="visible")
            if action == "click":
                answer.update(x=2, y=4)
            return json.dumps(answer)

        model = Mock(side_effect=delayed_decision)
        model.metrics = None
        out, err = io.StringIO(), io.StringIO()
        with ExitStack() as scope:
            scope.enter_context(patch.dict(os.environ, {"DISPLAY": ":82"}, clear=True))
            scope.enter_context(patch.object(cli.socket, "socket", return_value=MagicMock()))
            scope.enter_context(patch.object(cli, "X11", return_value=screen))
            scope.enter_context(patch.object(cli, "VisionModel", return_value=model))
            scope.enter_context(patch("builtins.input", return_value="review fictional window"))
            scope.enter_context(patch.object(cli.time, "sleep"))
            review = scope.enter_context(patch.object(cli, "review", return_value=approve))
            scope.enter_context(redirect_stdout(out))
            scope.enter_context(redirect_stderr(err))
            rc = cli.main(["--local-port", "8022", "--model", "offline-stand-in",
                           "--steps", "1", "--send-screen"] + (["--allow-input"] if approve else []))
        self.assertEqual(decisions, [(original, ())])
        screen.root.get_image.assert_not_called()
        screen.close.assert_called_once()
        return screen, review, rc, out.getvalue(), err.getvalue()

    @unittest.skipUnless(sys.platform == "linux", "Linux CLI")
    def test_switched_focus_never_shows_old_frame_for_any_review(self):
        for action in ("click", "ask", "done"):
            for approve in (False, True):
                with self.subTest(action=action, approve=approve):
                    screen, review, rc, out, _ = self.trial(action, "other_window", approve=approve)
                    self.assertEqual(rc, 1)
                    self.assertIn("stale_review", out)
                    screen.capture.assert_called_once()
                    screen.root.get_geometry.assert_not_called()
                    review.assert_not_called()
                    screen.apply.assert_not_called()

    @unittest.skipUnless(sys.platform == "linux", "Linux CLI")
    def test_geometry_or_focus_drift_and_connection_error_fail_closed(self):
        for drift in ("wider", "shorter", "during_query", "connection_lost"):
            with self.subTest(drift=drift):
                screen, review, rc, out, err = self.trial("click", drift, approve=True)
                self.assertEqual(rc, 2 if drift == "connection_lost" else 1)
                if drift == "connection_lost":
                    self.assertIn("OSError", err)
                else:
                    self.assertIn("stale_review", out)
                screen.capture.assert_called_once()
                review.assert_not_called()
                screen.apply.assert_not_called()

    @unittest.skipUnless(sys.platform == "linux", "Linux CLI")
    def test_stable_metadata_is_only_a_veto_not_approval(self):
        screen, review, rc, out, _ = self.trial("click", "none")
        self.assertEqual((rc, review.call_count, screen.apply.call_count), (1, 1, 0))
        self.assertIn("stopped", out)
        screen, review, rc, out, _ = self.trial("click", "none", approve=True)
        self.assertEqual((rc, review.call_count, screen.apply.call_count), (1, 1, 1))
        self.assertIn("unverified", out)
        self.assertEqual(screen.capture.call_count, 2)  # final readback, not another request

    def test_ambiguous_focus_or_replaced_frame_never_queries_pixels(self):
        screen = X11.__new__(X11)
        screen.X = SimpleNamespace(NONE=0, PointerRoot=1)
        screen.root, screen.db = Mock(), Mock()
        for focus in (0, 1):
            screen.frame = Frame(b"fake", 12, 12, focus, 10)
            self.assertIs(screen.review_target_is_current(screen.frame), False)
        screen.frame = Frame(b"fake", 12, 12, 100, 10)
        self.assertIs(screen.review_target_is_current(Frame(b"fake", 12, 12, 100, 10)), False)
        screen.db.get_input_focus.assert_not_called()
        screen.root.get_image.assert_not_called()

    def test_stop_expiry_or_inconclusive_metadata_during_query_never_review(self):
        for failure in ("stop", "expired", "not_boolean"):
            with self.subTest(failure=failure):
                now, stop = [12.0], [False]
                screen, confirm = Mock(), Mock(return_value=True)
                screen.capture.return_value = Frame(b"fake", 12, 12, 100, 10)
                def gate(frame):
                    if failure == "stop":
                        stop[0] = True
                    if failure == "expired":
                        now[0] = 40
                    return True if failure != "not_boolean" else 1
                screen.review_target_is_current.side_effect = gate
                decide = Mock(return_value='{"action":"ask","expected":"ok","evidence":"visible"}')
                result = run("goal", screen, decide, confirm, lambda: stop[0],
                             clock=lambda: now[0], steps=1)
                self.assertEqual(result, {"stop":"stopped", "expired":"stale",
                                          "not_boolean":"stale_review"}[failure])
                decide.assert_called_once()
                confirm.assert_not_called()
                screen.apply.assert_not_called()
