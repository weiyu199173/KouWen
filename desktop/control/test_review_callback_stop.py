"""A failed local review callback must never give the synthetic input sink a permit."""
import contextlib
import io
import json
import os
import runpy
import signal
import sys
import time
import unittest
from unittest.mock import Mock, patch

from desktop.control import cli
from desktop.control.loop import Frame

try:
    import tkinter as tk
    from PIL import Image, ImageTk
except ImportError:
    tk = None


@unittest.skipIf(tk is None, "needs Tk/Tcl and Pillow; no display is used")
class ReviewCallbackStop(unittest.TestCase):
    def task(self, action, fault):
        if signal.getsignal(signal.SIGINT) is not signal.default_int_handler:
            self.skipTest("self-SIGINT requires the ordinary standalone CLI signal handler")
        # Real Tcl and tkinter callback dispatch, without loading Tk widgets, X11 or
        # a live display. Only the visible widgets, transport, lease and sink are doubles.
        root = tk.Tcl()
        buttons, submitted, stopped_in_callback = {}, [], []
        renders = io.BytesIO()
        Image.new("RGB", (16, 16), "gray").save(renders, "PNG")
        frame = Frame(renders.getvalue(), 16, 16, 11, time.monotonic())
        screen = Mock(frame=frame)
        screen.review_target_is_current.return_value = True
        screen.capture.side_effect = lambda: Frame(frame.png, 16, 16, 11, time.monotonic())

        def apply(_frame, choice, _stopped):
            submitted.append(choice["action"])
            return True

        screen.apply.side_effect = apply
        choice = dict(action=action, evidence="visible", expected="changed")
        choice.update({"x": 5, "y": 6} if action == "click" else {"key": "Tab"})
        model = Mock(return_value=json.dumps(choice), metrics={})

        def button(_root, *, text, command):
            buttons[text] = command
            return Mock()

        def interrupt():
            stopped_in_callback.append(True)
            signal.raise_signal(signal.SIGINT)  # self only; no keyboard event

        def quit_review():
            if not stopped_in_callback and fault in {"on-accept", "callback-error"}:
                if fault == "on-accept":
                    interrupt()
                stopped_in_callback.append(True)
                raise RuntimeError("fixture detail must stay private")

        def pump():
            if fault == "before-accept":
                root.after(0, interrupt)
            root.after(0, buttons["允许这一步"])
            root.tk.call("update")  # real CallWrapper, including queued late accept

        def clean_up():
            if fault == "cleanup":
                root.after(0, interrupt)
                root.tk.call("update")
            for timer in root.tk.splitlist(root.tk.call("after", "info")):
                root.after_cancel(timer)

        output, errors = io.StringIO(), io.StringIO()
        with contextlib.ExitStack() as stack:
            for cm in (
                contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors),
                patch.object(tk, "Tk", return_value=root), patch.object(tk, "Button", button),
                patch.object(tk, "Label"), patch.object(ImageTk, "PhotoImage"),
                patch.multiple(root, title=Mock(), winfo_screenwidth=lambda: 800,
                               winfo_screenheight=lambda: 600, bind=Mock(), protocol=Mock(),
                               mainloop=pump, quit=quit_review, destroy=clean_up),
                patch.object(cli, "X11", return_value=screen),
                patch.object(cli, "VisionModel", return_value=model),
                patch.object(cli.socket, "socket"), patch.object(cli.time, "sleep"),
                patch.dict(os.environ, {"DISPLAY": ":99"}), patch("builtins.input", return_value="fixture"),
                patch.object(sys, "argv", ["desktop", "--send-screen", "--allow-input",
                                            "--local-port", "1", "--model", "fixture", "--steps", "1"]),
            ):
                stack.enter_context(cm)
            with self.assertRaises(SystemExit) as result:
                runpy.run_module("desktop", run_name="__main__")
        self.assertEqual(len(stopped_in_callback), int(fault is not None))
        model.assert_called_once()
        screen.close.assert_called_once()
        return result.exception.code, submitted, output.getvalue(), errors.getvalue()

    def test_ctrl_c_during_callback_then_late_accept(self):
        for action in ("key", "click"):
            with self.subTest(action=action):
                code, submitted, output, _ = self.task(action, "before-accept")
                self.assertEqual((code, submitted), (130, []))
                self.assertIn("已停止", output)

    def test_ctrl_c_inside_approval_callback(self):
        code, submitted, _, _ = self.task("click", "on-accept")
        self.assertEqual((code, submitted), (130, []))

    def test_ctrl_c_in_callback_during_review_teardown(self):
        code, submitted, _, _ = self.task("key", "cleanup")
        self.assertEqual((code, submitted), (130, []))

    def test_other_local_callback_failure_is_not_a_permit(self):
        code, submitted, _, errors = self.task("key", "callback-error")
        self.assertEqual((code, submitted), (2, []))
        self.assertNotIn("fixture detail", errors)

    def test_unaffected_review_can_still_submit_one_step_to_sink(self):
        code, submitted, output, _ = self.task("click", None)
        self.assertEqual((code, submitted), (1, ["click"]))
        self.assertIn("unverified", output)
