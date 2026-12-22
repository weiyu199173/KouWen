"""Pixel-scope evidence ONLY. No screen backend constructor, SDK, input or network."""
from dataclasses import replace
import io
import unittest
from unittest.mock import Mock, patch
from PIL import Image, ImageGrab
from desktop.dsh_visual import preview
from desktop.dsh_visual.native import ForegroundScreen, Surface
from desktop.dsh_visual.windows import Windows
from desktop.control.readback import scope_issue, shows_after_dispatch


class SyntheticPixelScope(unittest.TestCase):
    def setUp(self):
        self.target = Surface(focus=503, width=1440, height=200, display=7, owner=13, generation=101)
        self.backend = Mock()
        self.backend.surface.return_value = self.target
        self.pixels = Image.new("RGB", (1440, 200), "blue")
        # Right-hand marker stands for content OUTSIDE the putative target window.
        self.pixels.paste((255, 64, 16), (1200, 0, 1440, 200))
        self.backend.grab.return_value = self.pixels
        self.screen = ForegroundScreen(self.backend)

    def test_reviewed_target_does_not_crop_other_content_in_resized_display(self):
        # Exercise the actual Win adapter method without ever loading user32 or reading a display.
        with patch.object(ImageGrab, "grab", return_value=self.pixels) as fake_grab:
            self.backend.grab.side_effect = lambda target: Windows.grab(None, target)
            captured = self.screen.capture()
            thumb = preview(captured)
        fake_grab.assert_called_once_with(include_layered_windows=True)
        self.assertEqual(thumb.target_scope, captured.target_scope)
        with Image.open(io.BytesIO(thumb.png)) as image:
            self.assertEqual(image.width, 1280)
            self.assertEqual(image.getpixel((10, image.height // 2)), (0, 0, 255))
            self.assertEqual(image.getpixel((image.width - 10, image.height // 2)), (255, 64, 16))
        self.backend.send.assert_not_called()

    def test_revoked_before_or_during_local_review_returns_no_reference(self):
        initial = self.screen.capture()
        self.backend.grab.reset_mock()
        self.assertIsNone(self.screen.capture_for_review(initial, lambda: False))
        self.backend.grab.assert_not_called()
        self.assertFalse(self.screen.review_target_is_current(initial))
        initial = self.screen.capture()
        self.backend.grab.reset_mock()
        active = iter((True, True, False))
        self.assertIsNone(self.screen.capture_for_review(initial, lambda: next(active)))
        self.backend.grab.assert_called_once()
        self.assertFalse(self.screen.review_target_is_current(initial))
        self.backend.send.assert_not_called()

    def test_changed_scope_never_returns_or_grabs_a_replacement_for_old_local_review(self):
        for key, value in (("focus", 504), ("owner", 14), ("generation", 102),
                           ("display", 8), ("width", 1441)):
            with self.subTest(field=key):
                self.backend.surface.return_value = self.target
                initial = self.screen.capture()
                self.backend.grab.reset_mock()
                self.backend.surface.return_value = replace(self.target, **{key: value})
                self.assertIsNone(self.screen.capture_for_review(initial, lambda: True))
                self.backend.grab.assert_not_called()
                self.backend.surface.return_value = self.target
                self.assertFalse(self.screen.review_target_is_current(initial))
        self.backend.send.assert_not_called()

    def test_geometry_and_post_dispatch_time_are_independent_evidence(self):
        initial = self.screen.capture()
        t = initial.captured
        old = replace(initial, captured=t)
        other = replace(initial, captured=t+1,
                        target_scope=replace(initial.target_scope, display=8))
        self.assertIsNone(scope_issue(initial, old, required=True))
        self.assertFalse(shows_after_dispatch(old, t, t+1))
        self.assertTrue(shows_after_dispatch(other, t, t+1))
        self.assertEqual(scope_issue(initial, other, required=True), "readback_target_changed")
        self.assertFalse(shows_after_dispatch(replace(other, clock_domain="arrival"), t, t+1))


if __name__ == "__main__":
    unittest.main()
