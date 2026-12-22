"""Use fake X11 replies to exercise actual capture and control-loop boundaries."""
import io
import json
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, call, patch

from desktop.control.loop import run
from desktop.control.x11 import X11


def geometry(width=2, height=3, depth=24):
    return NS(width=width, height=height, depth=depth)


def driver(focus, sizes, *, image_depth=24):
    screen = X11.__new__(X11)
    screen.X = NS(ZPixmap=2, NONE=0, PointerRoot=1)
    server = Mock()
    screen.db = server.db
    screen.root = server.root
    screen.xtest = Mock()
    screen.db.get_input_focus.side_effect = [NS(focus=NS(id=i)) for i in focus]
    screen.root.get_geometry.side_effect = sizes
    screen.root.get_image.return_value = NS(depth=image_depth, data=b"\x05\x10\x20\x00"*6)
    return screen, server


class X11CaptureTests(unittest.TestCase):
    def test_stable_capture_is_one_png_with_the_original_stamp(self):
        from PIL import Image

        screen, server = driver((17, 17), (geometry(), geometry()))
        with patch("desktop.control.x11.time.monotonic", return_value=123) as stamp:
            frame = screen.capture()
        self.assertEqual((frame.width, frame.height, frame.focus, frame.captured), (2, 3, 17, 123))
        stamp.assert_called_once_with()
        with Image.open(io.BytesIO(frame.png)) as png:
            self.assertEqual(png.size, (2, 3))
            self.assertEqual(png.getpixel((1, 2)), (32, 16, 5))
        self.assertEqual(server.mock_calls, [
            call.root.get_geometry(), call.db.get_input_focus(),
            call.root.get_image(0, 0, 2, 3, 2, 0xffffffff),
            call.db.get_input_focus(), call.root.get_geometry(),
        ])
        screen.xtest.fake_input.assert_not_called()

    def test_inconsistent_capture_is_not_encoded_sent_reviewed_or_applied(self):
        for case, end_focus, end, image_depth, message in (
            ("changed focus", 18, geometry(), 24, "inconsistent X11 capture"),
            ("same-area resize", 17, geometry(3, 2), 24, "inconsistent X11 capture"),
            ("changed geometry depth", 17, geometry(depth=32), 24, "inconsistent X11 capture"),
            ("different image depth", 17, geometry(), 32, "unsupported pixel format"),
        ):
            with self.subTest(case=case):
                screen, _ = driver((17, end_focus), (geometry(), end), image_depth=image_depth)
                decide, confirm = Mock(), Mock()
                with patch("PIL.Image.frombytes") as encode, patch.object(screen, "apply") as apply:
                    with self.assertRaisesRegex(ValueError, message):
                        run("synthetic task", screen, decide, confirm, lambda: False)
                for operation in (encode, decide, confirm, apply, screen.xtest.fake_input):
                    operation.assert_not_called()
                screen.root.get_image.assert_called_once()
                screen.db.grab_server.assert_not_called()
                self.assertIsNone(screen.frame)
                self.assertIsNone(screen.last)

    def test_failed_new_capture_invalidates_prior_frame(self):
        screen, _ = driver((17, 17, 17, 18), (geometry(),)*4)
        screen.X.ButtonPress = 4
        screen.X.ButtonRelease = 5
        prior = screen.capture()
        with self.assertRaisesRegex(ValueError, "inconsistent X11 capture"):
            screen.capture()
        decision = dict(action="click", x=0, y=0)
        self.assertFalse(screen.apply(prior, decision, lambda: False))
        self.assertEqual(screen.root.get_image.call_count, 2)
        screen.xtest.fake_input.assert_not_called()
        screen.db.ungrab_server.assert_called_once_with()

    def test_changed_completion_evidence_cannot_verify_old_frame(self):
        screen, _ = driver((17, 17, 17, 17, 17, 18), (geometry(),)*5)
        decide = Mock(return_value=json.dumps(dict(action="done", evidence="visible", expected="done")))
        confirm = Mock(return_value=True)
        with self.assertRaisesRegex(ValueError, "inconsistent X11 capture"):
            run("synthetic task", screen, decide, confirm, lambda: False)
        decide.assert_called_once()
        confirm.assert_called_once()
        self.assertEqual(screen.root.get_image.call_count, 2)
        screen.xtest.fake_input.assert_not_called()
