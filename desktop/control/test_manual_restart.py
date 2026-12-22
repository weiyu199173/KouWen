"""Separate supervised CLI starts, fictional frames and local transport/input doubles."""
import base64
import io
from email.message import Message
import json
import os
import runpy
import struct
import sys
import time
import unittest
import zlib
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from unittest.mock import MagicMock, Mock, patch

from desktop.control import cli
from desktop.control.loop import Frame

GOALS = ("调整虚构画布的显示模式", "查看虚构便笺的下一项")
NOTICE = "此前已有输入提交，结果尚未核实"


def png(shade):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes((0, shade)))) + chunk(b"IEND", b""))


@unittest.skipUnless(sys.platform == "linux", "Linux visual CLI")
class ManualRestart(unittest.TestCase):
    def launch(self, goal, shades, replies, *, focus, enable, accept):
        marks = iter(shades)
        screen = Mock()
        screen.review_target_is_current.return_value = True
        def capture():
            screen.frame = Frame(png(next(marks)), 1, 1, focus, time.monotonic())
            return screen.frame
        screen.capture.side_effect = capture
        screen.apply.return_value = True  # No window is opened and no system input is sent.
        contexts, permissions = [], []
        statuses = iter(replies)
        conn = Mock()
        def request(method, path, raw, headers):
            self.assertEqual((method, path), ("POST", "/v1/chat/completions"))
            self.assertNotIn("Authorization", headers)
            ctx, img = json.loads(raw)["messages"][1]["content"]
            contexts.append((json.loads(ctx["text"]), base64.b64decode(img["image_url"]["url"].split(",")[1])))
        def response():
            step = next(statuses)
            if step == 503:
                return Mock(status=503)
            choice = dict(action="key", key="Tab", evidence="fictional", expected="visible change")
            body = {"choices": [{"finish_reason": "stop", "message": {
                "role": "assistant", "content": json.dumps(choice)}}]}
            return Mock(status=200, headers=Message(), read=Mock(return_value=json.dumps(body).encode()))
        def review(frame, choice, allowed, goal, revoke):
            permissions.append(allowed)
            return allowed and accept
        conn.request.side_effect = request
        conn.getresponse.side_effect = response
        stdout, stderr = io.StringIO(), io.StringIO()
        with ExitStack() as st:
            st.enter_context(patch.dict(os.environ, {"DISPLAY": ":91"}, clear=True))
            st.enter_context(patch.object(cli.socket, "socket", return_value=MagicMock()))
            st.enter_context(patch.object(cli, "X11", return_value=screen))
            st.enter_context(patch("desktop.control.model.HTTPConnection", return_value=conn))
            st.enter_context(patch("builtins.input", return_value=goal))
            st.enter_context(patch.object(cli.time, "sleep"))
            st.enter_context(patch.object(cli, "review", side_effect=review))
            args = ["desktop", "--send-screen", "--local-port", "8191", "--model", "fixture", "--steps", "2"]
            st.enter_context(patch.object(sys, "argv", args + (["--allow-input"] if enable else [])))
            st.enter_context(redirect_stdout(stdout))
            st.enter_context(redirect_stderr(stderr))
            with self.assertRaises(SystemExit) as end:
                runpy.run_module("desktop", run_name="__main__")
        screen.close.assert_called_once()
        return end.exception.code, stderr.getvalue(), contexts, permissions, screen.apply.call_count

    def test_known_submission_then_service_failure_and_fresh_start(self):
        for old, new in (GOALS, GOALS[::-1]):
            with self.subTest(old=old):
                rc, err, reqs, perms, submissions = self.launch(
                    old, [10, 12], ["input", 503], focus=101, enable=True, accept=True)
                self.assertEqual((rc, len(reqs), perms, submissions), (2, 2, [True], 1))
                self.assertEqual(reqs[0][0]["history"], [])
                self.assertIs(reqs[1][0]["history"][0]["verified"], False)
                self.assertIn("HTTP 503", err)
                self.assertIn(NOTICE, err)
                self.assertNotIn(old, err)
                for enabled in (False, True):
                    rc, err, reqs, perms, submissions = self.launch(
                        new, [50], ["input"], focus=202, enable=enabled, accept=False)
                    self.assertEqual((rc, len(reqs), perms, submissions), (1, 1, [enabled], 0))
                    self.assertEqual((reqs[0][0]["goal"], reqs[0][0]["history"], reqs[0][1]),
                                     (new, [], png(50)))
                    self.assertNotIn(NOTICE, err)

    def test_failure_before_any_submission_has_no_submission_notice(self):
        rc, err, reqs, perms, count = self.launch(
            GOALS[0], [10], [503], focus=101, enable=True, accept=True)
        self.assertEqual((rc, len(reqs), perms, count), (2, 1, [], 0))
        self.assertIn("HTTP 503", err)
        self.assertNotIn(NOTICE, err)
