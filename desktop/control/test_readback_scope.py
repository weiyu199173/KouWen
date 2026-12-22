"""CLI regression with real request serialization; synthetic display, replies and input."""
import base64
from contextlib import ExitStack, redirect_stdout
from dataclasses import replace
import io
from email.message import Message
import json
import os
import struct
import sys
import time
import unittest
from unittest.mock import MagicMock, Mock, patch
import zlib

from desktop.control import cli
from desktop.control.loop import Frame


def image(width, height, gray):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data)))
    rows = (b"\0" + bytes([gray]) * width) * height
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">2I5B", width, height, 8, 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


@unittest.skipUnless(sys.platform == "linux", "Linux visual CLI")
class ReadbackScope(unittest.TestCase):
    def trial(self, focus=101, after_focus=101, size=(6, 4), *, steps=2, gray=200,
              pictures=None, action=None, read_error=None, time_offset=0,
              replay_confirmation=False):
        now = time.monotonic()
        if pictures is None:
            first, original_size = image(6, 4, 17), (6, 4)
            second = image(*size, gray)
        else:
            first, second, original_size = pictures
        a = Frame(first, *original_size, focus, now)
        b = Frame(second, *size, after_focus, now + time_offset)
        screen = Mock()
        screen.review_target_is_current.return_value = True
        captured_b = None
        def capture():
            nonlocal captured_b
            if read_error is not None and screen.capture.call_count == 2:
                raise read_error
            if screen.capture.call_count == 3:
                screen.frame = captured_b if replay_confirmation else replace(b, captured=time.monotonic())
            elif screen.capture.call_count == 2:
                captured_b = replace(b, captured=time.monotonic() + time_offset)
                screen.frame = captured_b
            else:
                screen.frame = a
            return screen.frame
        screen.capture.side_effect = capture
        screen.apply.return_value = True
        requests, histories = [], []
        def fake_request(method, path, payload, headers):
            self.assertEqual((method, path), ("POST", "/v1/chat/completions"))
            self.assertNotIn("Authorization", headers)
            ctx, img = json.loads(payload)["messages"][1]["content"]
            requests.append(base64.b64decode(img["image_url"]["url"].split(",")[1]))
            histories.append(json.loads(ctx["text"])["history"])

        connection = Mock()
        connection.request.side_effect = fake_request
        def fake_response():
            choice = {"action": "done", "evidence": "synthetic", "expected": "new pixels"}
            if len(requests) == 1:
                choice.update(action or dict(action="click", x=2, y=1))
            reply = {"choices": [{"finish_reason": "stop", "message": {
                "role": "assistant", "content": json.dumps(choice)}}]}
            return Mock(status=200, headers=Message(), read=Mock(return_value=json.dumps(reply).encode()))
        connection.getresponse.side_effect = fake_response
        out = io.StringIO()
        with ExitStack() as stack:
            stack.enter_context(patch.dict(os.environ, {"DISPLAY": ":99"}, clear=True))
            stack.enter_context(patch.object(cli.socket, "socket", return_value=MagicMock()))
            stack.enter_context(patch.object(cli, "X11", return_value=screen))
            stack.enter_context(patch("desktop.control.model.HTTPConnection", return_value=connection))
            stack.enter_context(patch("builtins.input", return_value="observe the fictional change"))
            stack.enter_context(patch.object(cli.time, "sleep"))
            review = stack.enter_context(patch.object(cli, "review", return_value=True))
            stack.enter_context(redirect_stdout(out))
            rc = cli.main(["--local-port", "8109", "--model", "stand-in",
                           "--send-screen", "--allow-input", "--steps", str(steps)])
        self.assertEqual(requests[0], a.png)
        self.assertEqual(histories[0], [])
        self.assertEqual(screen.apply.call_count, 1)
        screen.close.assert_called_once()
        self.output = out.getvalue()
        return self.output.splitlines()[-1].split()[-1], rc, requests, histories, review.call_count, screen.capture.call_count

    def test_cli_refuses_success_for_replayed_matching_confirmation(self):
        status, rc, requests, _, reviews, captures = self.trial(replay_confirmation=True)
        self.assertEqual((status, rc, len(requests), reviews, captures), ("stale", 1, 2, 2, 3))

    def test_changed_target_never_becomes_evidence_for_last_submission(self):
        # An expected dialog and a user switching away look the same here.
        for steps in (1, 2):
            for name, target, size, issue, label in (
                    ("different window", 203, (6, 4), "focus_changed", "焦点指向不同窗口"),
                    ("expected dialog", 305, (6, 4), "focus_changed", "焦点指向不同窗口"),
                    ("new width", 101, (7, 4), "geometry_changed", "桌面尺寸不同"),
                    ("new height", 101, (6, 5), "geometry_changed", "桌面尺寸不同")):
                with self.subTest(name=name, steps=steps):
                    result = self.trial(after_focus=target, size=size, steps=steps)
                    status, rc, requests, histories, reviews, captures = result
                    self.assertEqual((status, rc), ("readback_" + issue, 1))
                    self.assertEqual((len(requests), histories, reviews, captures), (1, [[]], 1, 2))
                    self.assertIn(label, self.output)
                    self.assertIn("本次已停止，不会重发", self.output)

    def test_unbound_x11_focus_cannot_link_two_frames(self):
        for focus, after in ((0, 0), (1, 1), (9, 0), (1, 9)):
            with self.subTest(focus=focus, after=after):
                status, rc, req, _, ui, count = self.trial(focus, after)
                self.assertEqual((status, rc, len(req), ui, count), ("readback_focus_unbound", 1, 1, 1, 2))
                self.assertIn("不能断言发生了切窗", self.output)

    def test_same_target_with_visible_change_keeps_supervised_loop(self):
        status, rc, requests, histories, reviews, captures = self.trial()
        self.assertEqual((status, rc, len(requests), reviews, captures), ("user_verified", 0, 2, 2, 3))
        self.assertNotEqual(requests[0], requests[1])
        self.assertEqual(len(histories[1]), 1)
        self.assertIs(histories[1][0]["verified"], False)

    def test_unchanged_pixels_and_last_step_do_not_call_model_again(self):
        for params in (dict(gray=17), dict(steps=1)):
            with self.subTest(params=params):
                status, rc, req, _, ui, count = self.trial(**params)
                self.assertEqual((status, rc, len(req), ui, count), ("unverified", 1, 1, 1, 2))

    def test_no_usable_new_frame_keeps_submitted_fact_and_does_not_guess_focus(self):
        for steps in (1, 2):
            for params in (dict(read_error=ValueError("fictional capture error")),
                           dict(time_offset=-1), dict(time_offset=-35), dict(time_offset=35)):
                with self.subTest(steps=steps, params=params):
                    status, rc, req, histories, ui, count = self.trial(steps=steps, **params)
                    self.assertEqual((status, rc, len(req), histories, ui, count),
                                     ("readback_unavailable", 1, 1, [[]], 1, 2))
                    self.assertIn("没有可用的新画面", self.output)
                    self.assertNotIn("焦点指向不同窗口", self.output)
                    self.assertNotIn("fictional capture error", self.output)

    def test_two_different_pixel_interfaces_do_not_identify_who_changed_focus(self):
        # Pictures and decisions are synthetic; the model transport never sees
        # the second surface. Its stored pixels are not a success oracle.
        from desktop.control.test_outcome_evidence import Image, Scene, SIZE
        if Image is None:
            self.skipTest("Pillow required for synthetic pixel evidence")
        settings = Scene("toggle", 11, []).draw()
        draft = Scene("draft", 29, []).draw()
        self.assertNotEqual(settings, draft)
        for a, b, action in ((settings, draft, dict(action="click", x=23, y=42)),
                             (draft, settings, dict(action="key", key="Tab"))):
            for steps in (1, 2):
                with self.subTest(action=action, steps=steps):
                    status, rc, requests, histories, ui, count = self.trial(
                        size=SIZE, after_focus=279, steps=steps, pictures=(a, b, SIZE), action=action)
                    self.assertEqual((status, rc, requests, histories, ui, count),
                                     ("readback_focus_changed", 1, [a], [[]], 1, 2))
                    self.assertIn("不能证明是操作打开的对话框，也不能证明是人为切窗", self.output)
                    self.assertIn("未核实前不要重复操作", self.output)
