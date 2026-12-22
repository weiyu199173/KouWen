"""Local review intent wiring; synthetic pixels, Tk events, model and X11."""
from contextlib import ExitStack, redirect_stdout
from io import StringIO
import json
import os
import sys
import time
import unittest
from unittest.mock import MagicMock, Mock, patch

from . import cli
from .loop import Frame


class LocalReviewIntent(unittest.TestCase):
    def drive(self, gesture, action, *, allow=False, before_gesture=None):
        tk, pillow = Mock(), Mock()
        window = tk.Tk.return_value
        pillow.Image.open.return_value.convert.return_value.width = 32
        window.winfo_screenwidth.return_value = 800
        window.winfo_screenheight.return_value = 600
        handlers = {}
        window.bind.side_effect = lambda key, op: handlers.update({key:op})
        window.protocol.side_effect = window.bind.side_effect
        window.after.side_effect = lambda delay, op: handlers.update({"timeout":op})
        def button(owner, *, text, command):
            handlers[text] = command
            return Mock()
        tk.Button.side_effect = button
        def mainloop():
            if before_gesture:
                before_gesture()
            if gesture == "<Escape>":
                handlers[gesture](object())
            else:
                handlers[gesture]()
        window.mainloop.side_effect = mainloop

        def frame():
            screen.frame = Frame(b"synthetic", 32, 32, 3, time.monotonic())
            return screen.frame
        screen = Mock()
        screen.review_target_is_current.return_value = True
        screen.capture.side_effect = frame
        screen.apply.return_value = True
        choice = {"action":action, "evidence":"visible", "expected":"review"}
        if action == "key":
            choice["key"] = "Tab"
        model = Mock(return_value=json.dumps(choice)); model.metrics = {}
        with ExitStack() as stack:
            def replace(obj, name, value):
                return stack.enter_context(patch.object(obj, name, value))
            replace(cli, "X11", Mock(return_value=screen))
            replace(cli, "VisionModel", Mock(return_value=model))
            replace(cli.socket, "socket", MagicMock())
            replace(cli, "time", Mock())
            stack.enter_context(patch("builtins.input", return_value="查看虚构的示例"))
            stack.enter_context(patch.dict(os.environ, {"DISPLAY":":99"}))
            stack.enter_context(patch.dict(sys.modules, {"tkinter":tk, "PIL":pillow}))
            output = stack.enter_context(redirect_stdout(StringIO()))
            code = cli.main(["--local-port","8123","--model","fixture","--send-screen",
                             "--steps","1"] + (["--allow-input"] if allow else []))
        window.destroy.assert_called_once()
        status = output.getvalue().splitlines()[-1]
        return code, status, screen.apply.call_count, handlers

    def test_explicit_local_stop_works_for_readonly_question_and_input_review(self):
        for gesture in ("关闭并停止", "<Escape>", "WM_DELETE_WINDOW"):
            for action in ("ask", "key"):
                with self.subTest(gesture=gesture, action=action):
                    got = self.drive(gesture, action, allow=(action=="key"))
                    self.assertEqual(got[:3], (1, "本次状态 stopped", 0))

    def test_timeout_is_not_an_explicit_ask_stop(self):
        self.assertEqual(self.drive("timeout", "ask")[:3], (1, "本次状态 needs_user", 0))

    def test_old_window_cannot_stop_new_turn_and_confirm_is_not_stop(self):
        *_, old = self.drive("关闭并停止", "ask")
        # Even a delayed event from this destroyed window must only affect its
        # own CLI invocation. A fresh human confirmation is still necessary.
        c = self.drive("允许这一步", "key", allow=True, before_gesture=old["关闭并停止"])
        self.assertEqual(c[:3], (1, "本次状态 unverified", 1))
