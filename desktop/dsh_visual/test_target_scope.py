"""P0-2 integration: real control/adapter, synthetic surfaces, no OS input or network."""
from dataclasses import replace
import json
import unittest
from unittest.mock import Mock, patch

from PIL import Image

from desktop.control.loop import run
from desktop.dsh_visual import VisualModel, preview
from desktop.dsh_visual.native import ForegroundScreen, Surface


def decision(action):
    value = dict(action=action, evidence="fixture", expected="review")
    if action == "click":
        value.update(x=1, y=1)
    return json.dumps(value)


class TargetScopeTests(unittest.TestCase):
    def make_screen(self):
        backend = Mock()
        backend.surface.return_value = Surface(focus=451, width=16, height=8,
                                               display=511966, owner=817322)
        backend.grab.return_value = Image.new("RGB", (32, 16))
        backend.ready.return_value = True
        return backend, ForegroundScreen(backend)

    def test_changed_owner_display_or_logical_size_after_submit(self):
        for edit in (dict(owner=817323), dict(display=511967), dict(width=32, height=16)):
            with self.subTest(edit=edit):
                backend, screen = self.make_screen()
                def send(*_):
                    backend.surface.return_value = replace(backend.surface.return_value, **edit)
                    backend.grab.return_value = Image.new("RGB", (32, 16), "blue")
                backend.send.side_effect = send
                model = VisualModel("offline-fixture", lambda: False, fixture_port=1)
                confirm = Mock(return_value=True)
                with patch.object(model, "_exchange", side_effect=[decision("click"), decision("done")]) as wire:
                    status = run("fixture", screen, model, confirm, lambda: False, steps=2, pause=lambda _: None)
                expected = "readback_geometry_changed" if "width" in edit else "readback_target_changed"
                self.assertEqual(status, expected)
                wire.assert_called_once()
                backend.send.assert_called_once()
                confirm.assert_called_once()

    def test_wait_scope_change_vetoes_same_pixels_and_new_pixels(self):
        for changed_pixels in (False, True):
            with self.subTest(changed_pixels=changed_pixels):
                backend, screen = self.make_screen()
                decide = Mock(side_effect=[decision("wait"), decision("click")])
                def pause(_):
                    backend.surface.return_value = replace(backend.surface.return_value, owner=817324)
                    if changed_pixels:
                        backend.grab.return_value = Image.new("RGB", (32, 16), "red")
                status = run("fixture", screen, decide, lambda _: True, lambda: False,
                             steps=2, pause=pause, wait_polls=3)
                self.assertEqual(status, "stale_review")
                decide.assert_called_once()
                backend.send.assert_not_called()

    def test_wait_with_prior_submission_never_forwards_history_to_replacement(self):
        backend, screen = self.make_screen()
        model = VisualModel("offline-fixture", lambda: False, fixture_port=1)
        def send(*_):
            backend.grab.return_value = Image.new("RGB", (32, 16), "blue")
        backend.send.side_effect = send
        def pause(_):
            if wire.call_count == 2:
                backend.surface.return_value = replace(backend.surface.return_value, display=511967)
                backend.grab.return_value = Image.new("RGB", (32, 16), "red")
        with patch.object(model, "_exchange", side_effect=[
                decision("click"), decision("wait"), decision("done")]) as wire:
            status = run("fixture", screen, model, lambda _: True, lambda: False,
                         steps=3, pause=pause, wait_polls=3)
        self.assertEqual(status, "readback_target_changed")
        self.assertEqual(wire.call_count, 2)
        history = json.loads(wire.call_args.args[2]["goal"].splitlines()[-1])["history"]
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["verified"], False)
        backend.send.assert_called_once()

    def test_scope_changes_during_final_confirmation(self):
        backend, screen = self.make_screen()
        decide = Mock(return_value=decision("done"))
        def confirm(_):
            backend.surface.return_value = replace(backend.surface.return_value, display=511967)
            return True
        status = run("fixture", screen, decide, confirm, lambda: False)
        self.assertEqual(status, "stale")
        decide.assert_called_once()
        backend.send.assert_not_called()

    def test_unknown_delivery_never_shows_an_unrelated_local_review(self):
        for same_scope in (False, True):
            with self.subTest(same_scope=same_scope):
                backend, screen = self.make_screen()
                def uncertain(*_):
                    if not same_scope:
                        backend.surface.return_value = replace(backend.surface.return_value, owner=817323)
                    raise OSError("synthetic uncertain delivery")
                backend.send.side_effect = uncertain
                review, decide = Mock(), Mock(return_value=decision("click"))
                status = run("fixture", screen, decide, lambda _: True, lambda: False, review_unknown=review)
                self.assertEqual(status, "input_outcome_unknown")
                self.assertEqual(review.call_count, int(same_scope))
                decide.assert_called_once()
                backend.send.assert_called_once()

    def test_identity_preserved_through_resize_but_not_in_model_request(self):
        backend, screen = self.make_screen()
        backend.grab.return_value = Image.new("RGB", (1344, 672))
        frame = screen.capture()
        small = preview(frame)
        self.assertEqual((small.width, small.height), (1280, 640))
        self.assertIsNotNone(small.target_scope)
        self.assertEqual(small.target_scope, frame.target_scope)
        self.assertEqual((small.target_scope.width, small.target_scope.height), (16, 8))
        self.assertEqual((small.focus, small.captured, small.clock_domain),
                         (frame.focus, frame.captured, frame.clock_domain))
        model = VisualModel("offline-fixture", lambda: False, fixture_port=1)
        with patch.object(model, "_exchange", return_value=decision("ask")) as wire:
            model("fixture", frame, ())
        content = wire.call_args.args[2]
        self.assertEqual(set(content), {"goal", "png"})
        # These two functions are local vetoes, not serialized model metadata.
        # The actual outgoing field/value allow-list above remains unchanged.
        self.assertEqual(set(wire.call_args.kwargs), {"timeout", "current", "before_write"})
        self.assertTrue(callable(wire.call_args.kwargs["current"]))
        self.assertTrue(callable(wire.call_args.kwargs["before_write"]))
        self.assertEqual(json.loads(content["goal"].splitlines()[-1]), dict(
            goal="fixture", width=1280, height=640, monotonicSeconds=frame.captured,
            history=[], historyPixelSize=[1344, 672]))
        for private_id in (frame.target_scope.owner, frame.target_scope.display):
            self.assertNotIn(str(private_id), content["goal"])

    def test_invalid_supplied_witness_is_never_sent(self):
        _, screen = self.make_screen()
        frame = screen.capture()
        model = VisualModel("offline-fixture", lambda: False, fixture_port=1)
        for witness in ({"owner": 123}, replace(frame.target_scope, owner=True),
                        replace(frame.target_scope, display=None), replace(frame.target_scope, width=0)):
            with self.subTest(witness=witness), patch.object(model, "_exchange") as wire:
                with self.assertRaises(ValueError):
                    model("fixture", replace(frame, target_scope=witness), ())
                wire.assert_not_called()

    def test_native_source_may_not_silently_return_legacy_frames(self):
        _, screen = self.make_screen()
        stripped = replace(screen.capture(), target_scope=None)
        with patch.object(screen, "capture", return_value=stripped):
            decide = Mock(return_value=decision("done"))
            status = run("fixture", screen, decide, lambda _: True, lambda: False)
            self.assertEqual(status, "stale_review")
            decide.assert_not_called()

    def test_readback_does_not_downgrade_on_lost_scope(self):
        backend, screen = self.make_screen()
        capture = screen.capture
        def sample():
            frame = capture()
            return replace(frame, target_scope=None) if backend.send.called else frame
        def send(*_):
            backend.grab.return_value = Image.new("RGB", (32, 16), "blue")
        backend.send.side_effect = send
        decide = Mock(side_effect=[decision("click"), decision("done")])
        with patch.object(screen, "capture", side_effect=sample):
            status = run("fixture", screen, decide, lambda _: True, lambda: False, pause=lambda _: None)
        self.assertEqual(status, "readback_scope_unbound")
        decide.assert_called_once()
        backend.send.assert_called_once()

    def test_same_ids_but_changed_or_missing_observed_generation(self):
        for later in (9325, None):
            with self.subTest(later=later):
                backend, screen = self.make_screen()
                backend.surface.return_value = replace(backend.surface.return_value, generation=9324)
                def send(*_):
                    backend.surface.return_value = replace(backend.surface.return_value, generation=later)
                    backend.grab.return_value = Image.new("RGB", (32, 16), "blue")
                backend.send.side_effect = send
                decide = Mock(side_effect=[decision("click"), decision("done")])
                status = run("fixture", screen, decide, lambda _: True, lambda: False, pause=lambda _: None)
                # A missing generation is unbound, not evidence of a replacement.
                self.assertEqual(status, "readback_scope_unbound" if later is None else "readback_target_changed")
                decide.assert_called_once()
                backend.send.assert_called_once()

    def test_legacy_unscoped_model_entry_does_not_invent_proof(self):
        _, screen = self.make_screen()
        frame = replace(screen.capture(), target_scope=None)
        self.assertIsNone(preview(frame).target_scope)
        model = VisualModel("offline-fixture", lambda: False, fixture_port=1)
        with patch.object(model, "_exchange", return_value=decision("ask")) as wire:
            self.assertEqual(json.loads(model("fixture", frame, ()))["action"], "ask")
            wire.assert_called_once()

    def test_stable_native_scope_can_complete_with_independent_readback(self):
        backend, screen = self.make_screen()
        def send(*_):
            backend.grab.return_value = Image.new("RGB", (32, 16), "blue")
        backend.send.side_effect = send
        decide = Mock(side_effect=[decision("click"), decision("done")])
        confirm = Mock(return_value=True)
        status = run("fixture", screen, decide, confirm, lambda: False, steps=2, pause=lambda _: None)
        self.assertEqual(status, "user_verified")
        self.assertEqual(decide.call_count, 2)
        self.assertEqual(confirm.call_count, 2)
        self.assertEqual(backend.grab.call_count, 4)  # initial, pre-input, readback, final confirmation
        backend.send.assert_called_once()
