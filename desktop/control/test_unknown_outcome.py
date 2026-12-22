"""Local G03 regressions: synthetic surfaces, driver calls and rendering only."""
from io import BytesIO
import json
import os
import sys
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from desktop.control import cli
from desktop.control.loop import Frame, InputOutcomeUnknown, run
from desktop.control.x11 import X11


BEFORE = Frame(b"old", 96, 64, 23, 10)
KEY = dict(action="key", key="space", evidence="test", expected="test")
CLICK = dict(action="click", x=17, y=23, evidence="test", expected="test")


class UnknownOutcomeTests(unittest.TestCase):
    def invoke(self, screen, *, review=None, stopped=lambda: False, clock=lambda: 11):
        decide = Mock(return_value=json.dumps(KEY))
        confirm = Mock(return_value=True)
        result = run("test goal", screen, decide, confirm, stopped, clock=clock,
                     pause=lambda _: None, review_unknown=review)
        decide.assert_called_once_with("test goal", BEFORE, ())
        confirm.assert_called_once_with(KEY)
        screen.capture.assert_called_once()
        screen.apply.assert_called_once()
        return result

    def test_pre_delivery_false_is_not_unknown(self):
        screen = Mock()
        screen.review_target_is_current.return_value = True
        screen.capture.return_value = BEFORE
        screen.apply.return_value = False
        review = Mock()
        self.assertEqual(self.invoke(screen, review=review), "stale")
        screen.capture_for_review.assert_not_called()
        review.assert_not_called()

    def test_capture_and_ui_are_independently_guarded(self):
        for case in ("no reviewer", "stopped before", "stopped during", "expired", "bad capture",
                     "missing image", "other window", "other size", "older frame", "newer than clock",
                     "UI error", "unchanged"):
            with self.subTest(case=case):
                screen = Mock()
                screen.review_target_is_current.return_value = True
                screen.capture.return_value = BEFORE
                review = Mock()
                stopped, now = False, 11

                def attempt(*_):
                    nonlocal stopped, now
                    stopped = case == "stopped before"
                    now = 40 if case == "expired" else 11
                    raise InputOutcomeUnknown

                def read(*_):
                    nonlocal stopped, now
                    now += .25  # fresh pixel acquisition after the uncertain attempt
                    stopped = case == "stopped during"
                    if case == "bad capture":
                        raise OSError
                    params = {
                        "missing image": (b"", 96, 64, 23, now),
                        "other window": (b"new", 96, 64, 24, now),
                        "other size": (b"new", 95, 64, 23, now),
                        "older frame": (b"new", 96, 64, 23, 9),
                        "newer than clock": (b"new", 96, 64, 23, 12),
                        "unchanged": (BEFORE.png, 96, 64, 23, now),
                    }
                    return Frame(*params.get(case, (b"new", 96, 64, 23, now)))

                screen.apply.side_effect = attempt
                screen.capture_for_review.side_effect = read
                if case == "UI error":
                    review.side_effect = RuntimeError
                result = self.invoke(screen, review=None if case == "no reviewer" else review,
                                     stopped=lambda: stopped, clock=lambda: now)
                self.assertEqual(result, "input_outcome_unknown")
                self.assertEqual(screen.capture_for_review.call_count,
                                 int(case not in {"stopped before", "expired", "no reviewer"}))
                self.assertEqual(review.call_count, int(case in {"UI error", "unchanged"}))

    def test_capture_interrupt_not_swallowed(self):
        screen = Mock()
        screen.review_target_is_current.return_value = True
        screen.capture.return_value = BEFORE
        screen.apply.side_effect = InputOutcomeUnknown
        screen.capture_for_review.side_effect = KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            self.invoke(screen, review=Mock())
        screen.apply.assert_called_once()
        screen.capture_for_review.assert_called_once()


class X11CallTests(unittest.TestCase):
    def setUp(self):
        self.screen = screen = X11.__new__(X11)
        screen.X = SimpleNamespace(NONE=0, PointerRoot=1, KeyPress=2, KeyRelease=3, ButtonPress=4,
                                   ButtonRelease=5, MotionNotify=6, LockMask=2, Mod2Mask=4)
        screen.last = (96, 64, 23, b"raw")
        screen._pixels = Mock(return_value=screen.last)
        screen.frame = BEFORE
        self.calls, self.handler = [], None
        self.failure = {}
        self.async_failure = False

        def record(event):
            self.calls.append(event)
            if event in self.failure:
                raise self.failure[event]

        def set_error_handler(handler):
            self.handler = handler
            record("watch" if handler else "reset")

        def sync():
            record("sync")
            if self.async_failure:
                self.handler(OSError("native protocol error"), None)

        screen.root = SimpleNamespace(query_pointer=lambda: SimpleNamespace(mask=0))
        screen.db = SimpleNamespace(query_keymap=lambda: [0]*32, grab_server=lambda: record("grab"),
                                    ungrab_server=lambda: record("ungrab"),
                                    sync=sync, set_error_handler=set_error_handler,
                                    keysym_to_keycode=lambda _: 39,
                                    keycode_to_keysym=lambda *args: 44)
        screen.XK = SimpleNamespace(string_to_keysym=lambda _: 44)
        screen.xtest = SimpleNamespace(fake_input=lambda _, kind, *args, **kw: record(kind))

    def apply(self, choice=KEY):
        with patch("desktop.control.x11.time.monotonic", return_value=11):
            return self.screen.apply(BEFORE, choice, lambda: False)

    def test_press_exception_sync_error_and_queued_error_all_unknown(self):
        for breakdown in (2, 3, "ungrab", "sync", "protocol"):
            with self.subTest(breakdown=breakdown):
                self.setUp()
                if breakdown == "protocol":
                    self.async_failure = True
                else:
                    self.failure = {breakdown: OSError("fixture")}
                with self.assertRaises(InputOutcomeUnknown):
                    self.apply()
                self.assertEqual(self.calls, ["grab", "watch", 2, 3, "ungrab", "sync", "reset"])
                self.assertIsNone(self.handler)

    def test_rejected_or_failed_before_press_is_not_unknown(self):
        self.screen._pixels.return_value = (96, 64, 37, b"raw")
        self.assertFalse(self.apply())
        self.assertEqual(self.calls, ["grab", "ungrab", "sync"])
        self.setUp()
        self.failure = {6: OSError("motion")}
        with self.assertRaises(OSError):
            self.apply(CLICK)
        self.assertEqual(self.calls, ["grab", 6, "ungrab", "sync"])

    def test_key_interrupt_still_unwinds_without_replay(self):
        self.failure = {2: KeyboardInterrupt(), 3: OSError("release")}
        with self.assertRaises(KeyboardInterrupt):
            self.apply()
        self.assertEqual(self.calls, ["grab", "watch", 2, 3, "ungrab", "sync", "reset"])

    def test_review_requires_same_focus_and_invalidates_cached_input_frame(self):
        for focus_ids, returned_focus, shown, captures in (
            ([24], 24, False, 0), ([23, 24], 23, False, 1), ([23], 24, False, 1),
            ([23, 23], 23, True, 1),
        ):
            self.setUp()
            current = Frame(b"new", 96, 64, returned_focus, 11)
            self.screen._focus_id = Mock(side_effect=focus_ids)
            self.screen.capture = Mock(return_value=current)
            r = self.screen.capture_for_review(BEFORE, lambda: True)
            self.assertIs(r, current if shown else None)
            self.assertEqual(self.screen.capture.call_count, captures)
            if captures:
                self.assertIsNone(self.screen.frame)
                self.assertIsNone(self.screen.last)


try:
    from PIL import Image, ImageDraw, ImageTk
except ImportError:
    Image = ImageDraw = ImageTk = None


@unittest.skipIf(Image is None, "Pillow required for synthetic scenes")
class LocalReviewIntegration(unittest.TestCase):
    def make_frame(self, case, changed):
        image = Image.new("RGB", (96, 64), (248, 251, 255))
        pen = ImageDraw.Draw(image)
        if case == "toggle":
            pen.text((7, 12), "Grid", fill="black")
            pen.rectangle((45, 11, 58, 24), outline="black")
            if changed:
                pen.line([(46, 17), (50, 21), (57, 13)], fill="black", width=2)
        else:
            pen.text((12, 41), "Note 416" + ("" if changed else "!"), fill="black")
        buffer = BytesIO()
        image.save(buffer, format="PNG")
        return Frame(buffer.getvalue(), 96, 64, 23, time.monotonic())

    def test_cli_only_sends_pre_frame_even_when_visible_result_appears(self):
        for case, key in (("toggle", "space"), ("draft", "BackSpace")):
            for changed in (False, True):
                with self.subTest(case=case, changed=changed):
                    old = self.make_frame(case, False)
                    captured = []
                    screen = Mock()
                    screen.review_target_is_current.return_value = True
                    screen.frame = screen.capture.return_value = old
                    def read(*_):
                        captured.append(self.make_frame(case, changed))
                        return captured[-1]
                    screen.capture_for_review.side_effect = read
                    screen.apply.side_effect = InputOutcomeUnknown
                    choice = {**KEY, "key": key}
                    model = Mock(return_value=json.dumps(choice))
                    model.metrics = {}
                    review = Mock(side_effect=[True, True])
                    with patch.object(cli, "X11", return_value=screen), \
                         patch.object(cli, "VisionModel", return_value=model), \
                         patch.object(cli, "review", review), \
                         patch.object(cli.socket, "socket"), patch.object(cli.time, "sleep"), \
                         patch.dict(os.environ, DISPLAY=":42"), \
                         patch("builtins.input", return_value="Test visible surface"), \
                         patch("builtins.print") as output:
                        code = cli.main(["--local-port", "8000", "--model", "offline-only",
                                         "--send-screen", "--allow-input"])
                    self.assertEqual(code, 1)
                    model.assert_called_once_with("Test visible surface", old, ())
                    screen.apply.assert_called_once()
                    screen.capture_for_review.assert_called_once()
                    self.assertEqual(review.call_count, 2)
                    self.assertEqual(review.call_args.args, (captured[0], None, False))
                    output.assert_any_call("本次状态", "input_outcome_unknown")

    def test_local_review_never_has_an_approval_button(self):
        fake_tk = Mock()
        fake_tk.Tk.return_value.winfo_screenwidth.return_value = 800
        fake_tk.Tk.return_value.winfo_screenheight.return_value = 600
        with patch.dict(sys.modules, tkinter=fake_tk), patch.object(ImageTk, "PhotoImage"), \
             patch.object(cli.time, "sleep"):
            self.assertFalse(cli.review(self.make_frame("toggle", True), None, True))
        self.assertEqual([call.kwargs["text"] for call in fake_tk.Button.call_args_list], ["关闭"])
        self.assertTrue(any("结果未知" in call.kwargs.get("text", "")
                            for call in fake_tk.Label.call_args_list))
