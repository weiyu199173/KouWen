"""Card 07: ordinary CLI and Tk callbacks, with two synthetic targets and no live input."""
import io
import json
import os
import runpy
import sys
import time
import unittest
from contextlib import ExitStack, redirect_stdout
from unittest.mock import Mock, patch

from desktop.control import cli
from desktop.control.loop import Frame
from desktop.control.x11 import X11

try:
    import tkinter as tk
    from PIL import Image, ImageDraw, ImageTk
except ImportError:
    tk = None


@unittest.skipUnless(tk is not None and sys.platform == "linux", "requires Tk, Pillow and Linux CLI")
class LocalHandoff(unittest.TestCase):
    def trial(self, cause, *, steps=2, selection="yes", enable=True, final_focus=202,
              break_during_capture=False, borrow_old_frame=False, resize=False):
        focused, trace, windows, shots, rendered, pending_permit = 101, [], [], [], [], []
        capture_tick = 0
        labels = {"dialog": ("Display preferences", "Settings dialog"), "switch": ("Draft editor", "Scratchpad")}
        screen = Mock()
        screen.X.NONE, screen.X.PointerRoot = 0, 1
        screen._focus_id.side_effect = lambda: focused
        screen.review_target_is_current.return_value = True
        action = ({"action": "click", "x": 12, "y": 34} if cause == "dialog"
                  else {"action": "key", "key": "BackSpace"})
        model = Mock(return_value=json.dumps(dict(action, evidence="fictional", expected="observe")), metrics={})

        def capture():
            nonlocal capture_tick, focused
            capture_tick += 1
            layout = labels[cause][focused != 101]
            size = (256, 100) if resize and capture_tick == 3 else (240, 100)
            pixels = Image.new("RGB", size, (capture_tick * 17, 244, 240))
            ImageDraw.Draw(pixels).text((12, 34), layout + str(capture_tick), fill="black")
            buf = io.BytesIO()
            pixels.save(buf, "PNG")
            timestamp = time.monotonic() if not (borrow_old_frame and capture_tick == 3) else shots[-1].captured
            shot = Frame(buf.getvalue(), *size, focused, timestamp)
            shots.append(shot)
            screen.frame = shot
            if break_during_capture and capture_tick == 3:
                focused = 303
            return shot

        def apply(_frame, _choice, old_scope_stopped):
            nonlocal focused
            pending_permit.append(old_scope_stopped)
            trace.append(("input", focused))
            if cause == "dialog":
                focused = 202
                trace.append(("dialog", focused))
            return True

        def sleep(seconds):
            nonlocal focused
            if seconds == .35 and cause == "switch":
                focused = 202
                trace.append(("manual_switch", focused))
            if seconds == 3 and windows:
                self.assertTrue(pending_permit[0](), "handoff must be after revocation of original input scope")
                focused = final_focus
                trace.append(("selected_focus", focused))

        create_tcl = tk.Tk

        def window():
            root = create_tcl(useTk=False)
            root.buttons, root.labels = {}, []
            root.title, root.bind, root.protocol = Mock(), Mock(), Mock()
            root.winfo_screenwidth, root.winfo_screenheight = lambda: 900, lambda: 600
            root.quit = Mock()
            windows.append(root)
            n = len(windows)
            real_after = root.after

            def sampled_after(milliseconds, callback):
                return real_after(0 if n == 2 and selection.startswith("timeout") and milliseconds == 20000
                                  else milliseconds, callback)

            root.after = sampled_after

            def pump():
                if n == 1:
                    root.after(0, root.buttons["允许这一步"])
                elif n == 2:
                    self.assertEqual(set(root.buttons), {"只在本机重看", "关闭"})
                    if selection in ("no", "close_then_yes"):
                        root.after(0, root.buttons["关闭"])
                    if selection in ("yes", "close_then_yes", "timeout_then_yes"):
                        root.after(0, root.buttons["只在本机重看"])
                else:
                    self.assertEqual(set(root.buttons), {"关闭"})
                    self.assertIn("新窗口 · 本机只读", root.labels)
                    root.after(0, root.buttons["关闭"])
                root.tk.call("update")

            def clean():
                if n == 2 and selection == "timeout_teardown_yes":
                    root.after(0, root.buttons["只在本机重看"])
                    root.tk.call("update")
                for timer in root.tk.splitlist(root.tk.call("after", "info")):
                    root.after_cancel(timer)

            root.mainloop, root.destroy = pump, clean
            return root

        def button(root, *, text, command):
            root.buttons[text] = command
            return Mock()

        def label(root, *, text=None, **_kwargs):
            root.labels.append(text)
            return Mock()

        screen.capture.side_effect = capture
        screen.apply.side_effect = apply
        screen.capture_for_review.side_effect = lambda target, active: X11.capture_for_review(screen, target, active)
        argv = ["desktop", "--send-screen", "--local-port", "1", "--model", "fixture",
                "--allow-input", "--steps", str(steps)] + (["--local-handoff"] if enable else [])
        output = io.StringIO()
        with ExitStack() as st:
            for cm in (
                patch.object(tk, "Tk", side_effect=window), patch.object(tk, "Button", side_effect=button),
                patch.object(tk, "Label", side_effect=label),
                patch.object(ImageTk, "PhotoImage", side_effect=lambda image, **_: rendered.append(image.copy())),
                patch.object(cli, "X11", return_value=screen), patch.object(cli, "VisionModel", return_value=model),
                patch.object(cli.socket, "socket"), patch.object(cli.time, "sleep", side_effect=sleep),
                patch.dict(os.environ, {"DISPLAY": ":99"}, clear=True), patch("builtins.input", return_value="fixture"),
                patch.object(sys, "argv", argv), redirect_stdout(output),
            ):
                st.enter_context(cm)
            with self.assertRaises(SystemExit) as result:
                runpy.run_module("desktop", run_name="__main__")
        self.assertEqual(result.exception.code, 1)
        self.assertNotIn("user_verified", output.getvalue())
        model.assert_called_once()
        self.assertEqual(model.call_args.args, ("fixture", shots[0], ()))
        screen.apply.assert_called_once()
        screen.close.assert_called_once()
        return trace, shots, windows, rendered

    def test_two_causes_one_explicit_new_observation_never_an_attributed_receipt(self):
        for steps in (1, 2):
            for cause, event in (("dialog", "dialog"), ("switch", "manual_switch")):
                with self.subTest(cause=cause, steps=steps):
                    trace, shots, windows, rendered = self.trial(cause, steps=steps)
                    self.assertEqual(trace, [("input", 101), (event, 202), ("selected_focus", 202)])
                    self.assertEqual([s.focus for s in shots], [101, 202, 202])
                    self.assertEqual((len(windows), len(rendered)), (3, 2))
                    self.assertEqual(rendered[1].getpixel((0, 0)), (51, 244, 240))
                    self.assertNotEqual(shots[1].png, shots[2].png)

    def test_old_scope_stop_without_opt_in_or_gesture_never_recaptures(self):
        for enable, selection, expected_dialogs in ((False, "yes", 1), (True, "no", 2),
                                                    (True, "close_then_yes", 2), (True, "timeout", 2)):
            with self.subTest(enable=enable, selection=selection):
                trace, shots, windows, rendered = self.trial("switch", enable=enable, selection=selection)
                self.assertEqual(trace, [("input", 101), ("manual_switch", 202)])
                self.assertEqual((len(shots), len(windows), len(rendered)), (2, expected_dialogs, 1))

    def test_timed_out_selection_is_latched_against_late_clicks(self):
        # Dispatch only the selection timer early; the candidate frame is
        # still fresh, just like the 20s selection timeout inside a 30s lease.
        for selection in ("timeout_then_yes", "timeout_teardown_yes"):
            with self.subTest(selection=selection):
                trace, shots, windows, rendered = self.trial("switch", selection=selection)
                self.assertEqual(trace, [("input", 101), ("manual_switch", 202)])
                self.assertEqual((len(shots), len(windows), len(rendered)), (2, 2, 1))

    def test_unrelated_window_or_a_return_to_original_is_never_shown(self):
        for focus in (101, 303, 1):
            with self.subTest(focus=focus):
                _, shots, windows, rendered = self.trial("switch", final_focus=focus)
                self.assertEqual((len(shots), len(windows), len(rendered)), (2, 2, 1))

    def test_inflight_focus_change_or_old_image_is_never_shown(self):
        for params in ({"break_during_capture": True}, {"borrow_old_frame": True}, {"resize": True}):
            with self.subTest(params=params):
                _, shots, windows, rendered = self.trial("dialog", **params)
                self.assertEqual((len(shots), len(windows), len(rendered)), (3, 2, 1))
