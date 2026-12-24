"""Offline wheel contract: synthetic frames and OS-call doubles, never real input."""
import ctypes as c
import json
from dataclasses import replace
from unittest import TestCase
from unittest.mock import Mock, patch

from PIL import Image

from desktop.control.loop import InputOutcomeUnknown, run
from . import macos, windows
from .native import ForegroundScreen, Surface
from .test_platforms import fixture_windows,admitted_windows


class ScrollContract(TestCase):
    def setUp(self):
        self.target = Surface(42, 8, 6, 1, 123)
        self.image = Image.new("RGB", (16, 12))
        self.backend = Mock()
        self.backend.surface.return_value = self.target
        self.backend.grab.return_value = self.image
        self.backend.ready_scroll.return_value = True
        self.screen = ForegroundScreen(self.backend)

    def choice(self, action="scroll_up", x=15, y=11):
        return dict(action=action, x=x, y=y, evidence="visible list", expected="more rows")

    def test_approved_proposal_hits_scaled_point_once_and_requires_readback(self):
        for action, sign in [("scroll_up", 1), ("scroll_down", -1)]:
            with self.subTest(action=action):
                self.backend.reset_mock()
                choice = self.choice(action)
                review = Mock(return_value=True)
                result = run("查看下一行", self.screen, lambda *_: json.dumps(choice),
                             review, lambda: False, steps=1, pause=lambda _: None)
                review.assert_called_once_with(choice)
                self.assertEqual(result, "unverified")  # unchanged new frame is not success
                self.backend.ready_scroll.assert_called_once_with(self.target, (7, 5))
                self.backend.scroll.assert_called_once_with(self.target, (7, 5), sign)
                self.backend.send.assert_not_called()

    def test_one_native_scroll_with_late_old_capture_never_replans_or_retries(self):
        # Actual ForegroundScreen.apply through the native wheel seam with an
        # injected delayed frame. Pixel changes do not repair old timing.
        capture = self.screen.capture
        first = []
        def observe():
            frame = capture()
            if not first:
                first.append(frame)
            if self.backend.scroll.called:
                frame = replace(frame, captured=first[0].captured)
            return frame
        self.backend.scroll.side_effect = lambda *_: self.image.putpixel((0, 0), (255, 0, 0))
        planner = Mock(side_effect=[json.dumps(self.choice()),
                                   json.dumps(dict(action="ask", evidence="e", expected="clarify"))])
        with patch.object(self.screen, "capture", side_effect=observe):
            result = run("fictional", self.screen, planner, lambda _: True, lambda: False,
                         steps=2, pause=lambda _: None)
        self.assertEqual(result, "readback_unavailable")
        planner.assert_called_once()
        self.backend.scroll.assert_called_once()
        self.backend.send.assert_not_called()

    def test_decline_or_stop_during_last_check_is_zero_input(self):
        result = run("view", self.screen, lambda *_: json.dumps(self.choice()),
                     lambda _: False, lambda: False, steps=1)
        self.assertEqual(result, "stopped")
        stopped = False
        def veto(*_):
            nonlocal stopped
            stopped = True
            return True
        self.backend.ready_scroll.side_effect = veto
        self.assertFalse(self.screen.apply(self.screen.capture(), self.choice(), lambda: stopped))
        self.backend.scroll.assert_not_called()
        self.backend.send.assert_not_called()

    def test_preview_does_not_dispatch_even_with_a_positive_review_callback(self):
        from desktop.control.cli import supervised
        choice = self.choice()
        with patch("desktop.control.cli.review", return_value=True) as dialog:
            result = supervised("view", self.screen, lambda *_: json.dumps(choice), lambda: False,
                                steps=1, allow_input=False, target="synthetic", pause=lambda _: None)
        self.assertEqual(result, "stopped")
        self.assertFalse(dialog.call_args.args[2])
        self.backend.scroll.assert_not_called()
        self.backend.send.assert_not_called()

    def test_missing_wheel_overlay_target_change_or_changed_pixels_reject(self):
        frame = self.screen.capture()
        for replacement in [dict(focus=90), dict(owner=90), dict(display=90), dict(width=16)]:
            self.backend.surface.return_value = replace(self.target, **replacement)
            self.assertFalse(self.screen.apply(frame, self.choice(), lambda: False))
        self.backend.surface.return_value = self.target
        self.image.putpixel((0, 0), (255, 0, 0))
        self.assertFalse(self.screen.apply(frame, self.choice(), lambda: False))
        self.backend.ready_scroll.return_value = False  # overlay, held input or permission veto
        frame = self.screen.capture()
        self.assertFalse(self.screen.apply(frame, self.choice(), lambda: False))
        self.backend.ready_scroll.return_value = True
        self.assertFalse(self.screen.apply(frame, self.choice(), lambda: False))  # permit consumed
        self.backend.ready_scroll = None
        self.assertFalse(self.screen.apply(self.screen.capture(), self.choice(), lambda: False))
        self.backend.scroll.assert_not_called()
        self.backend.send.assert_not_called()

    def test_outside_or_non_integer_coordinates_reject(self):
        for x, y in [(-1, 0), (16, 0), (0, 12), (True, 1), (2.0, 0), (None, 0)]:
            self.assertFalse(self.screen.apply(self.screen.capture(), self.choice(x=x, y=y), lambda: False))
        self.backend.scroll.assert_not_called()
        self.backend.send.assert_not_called()

    def test_failed_post_is_unknown_without_retry_or_fallback(self):
        frame = self.screen.capture()
        self.backend.scroll.side_effect = OSError("unknown delivery")
        with self.assertRaises(InputOutcomeUnknown):
            self.screen.apply(frame, self.choice(), lambda: False)
        self.assertFalse(self.screen.apply(frame, self.choice(), lambda: False))
        self.backend.scroll.assert_called_once()
        self.backend.send.assert_not_called()


class NativeWheelCalls(TestCase):
    target = Surface(45, 1000, 500, 1, 22)

    def test_windows_batch_is_one_move_and_one_signed_vertical_notch(self):
        for sign in (-1, 1):
            win=fixture_windows(self)
            kind="scroll_up" if sign==1 else "scroll_down"
            win.api.SendInput.return_value = 2
            with admitted_windows(self,win,kind):
                win.scroll(self.target, (999, 499), sign)
            args = win.api.SendInput.call_args.args
            self.assertEqual((args[0], args[2]), (2, c.sizeof(windows.Input)))
            move, tick = (v.data.mouse for v in args[1])
            self.assertEqual((move.flags, move.dx, move.dy), (0x8001, 65503, 65470))
            self.assertEqual((tick.flags, c.c_int32(tick.data).value), (0x0800, sign * 120))
            win.api.SendInput.assert_called_once()
            for count in (0, 1):
                win.api.reset_mock()
                win.api.SendInput.return_value = count
                with admitted_windows(self,win,kind), self.assertRaises(RuntimeError):
                    win.scroll(self.target, (999, 499), sign)
                win.api.SendInput.assert_called_once()  # no blind wheel retry

    def test_windows_ready_refuses_wrong_window_modifiers_or_clipped_pointer(self):
        win=fixture_windows(self)
        def clip(rect):
            rect = c.cast(rect, c.POINTER(windows.w.RECT)).contents
            rect.left, rect.top, rect.right, rect.bottom = (5, 10, 70, 80)
            return True
        win.api.GetClipCursor.side_effect = clip
        win.api.GetAsyncKeyState.return_value = 0
        win.api.GetAncestor.return_value = self.target.focus
        self.assertTrue(win.ready_scroll(self.target, (69, 79)))
        self.assertFalse(win.ready_scroll(self.target, (70, 79)))
        self.assertFalse(win.ready_scroll(self.target, (5, 9)))
        self.assertFalse(win.ready_scroll(replace(self.target, width=32769), (6, 11)))
        win.api.GetAsyncKeyState.return_value = 0x8000
        self.assertFalse(win.ready_scroll(self.target, (6, 11)))
        win.api.GetAsyncKeyState.return_value = 0
        win.api.GetAncestor.return_value = 46
        self.assertFalse(win.ready_scroll(self.target, (6, 11)))
        win.api.SendInput.assert_not_called()

    def test_mac_located_single_line_without_click_key_or_retry(self):
        for sign in (1, -1):
            mac = macos.Mac.__new__(macos.Mac)
            mac.q = q = Mock()
            mac.scroll(self.target, (800, 400), sign)
            q.CGEventCreateScrollWheelEvent2.assert_called_once_with(None, q.kCGScrollEventUnitLine, 1, sign, 0, 0)
            wheel = q.CGEventCreateScrollWheelEvent2.return_value
            q.CGEventSetLocation.assert_called_once_with(wheel, (800, 400))
            q.CGEventPost.assert_called_once_with(q.kCGHIDEventTap, wheel)
            q.CGEventCreateKeyboardEvent.assert_not_called()
            q.CGEventCreateMouseEvent.assert_not_called()
            q.reset_mock()
            q.CGEventCreateScrollWheelEvent2.return_value = None
            with self.assertRaises(RuntimeError):
                mac.scroll(self.target, (800, 400), sign)
            q.CGEventPost.assert_not_called()

    def test_mac_wheel_requires_supported_api_permission_and_uncovered_point(self):
        mac = macos.Mac.__new__(macos.Mac)
        mac.q = q = Mock()
        q.kCGWindowBounds, q.kCGWindowNumber, q.kCGWindowOwnerPID = "rect", "id", "pid"
        rect = dict(X=0, Y=0, Width=1000, Height=500)
        mac.windows = lambda: [dict(rect=rect, id=45, pid=self.target.owner)]
        q.CGEventSourceButtonState.return_value = q.CGEventSourceKeyState.return_value = False
        q.CGPreflightPostEventAccess.return_value = False
        self.assertFalse(mac.ready_scroll(self.target, (50, 50)))
        q.CGPreflightPostEventAccess.return_value = True
        self.assertTrue(mac.ready_scroll(self.target, (50, 50)))
        mac.windows = lambda: [dict(rect=rect, id=46, pid=self.target.owner), dict(rect=rect, id=45, pid=self.target.owner)]
        self.assertFalse(mac.ready_scroll(self.target, (50, 50)))
        mac.windows = lambda: [dict(rect=rect, id=45, pid=self.target.owner)]
        q.CGEventCreateScrollWheelEvent2 = None
        self.assertFalse(mac.ready_scroll(self.target, (50, 50)))
        q.CGEventPost.assert_not_called()
