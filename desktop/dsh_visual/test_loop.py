"""Real DSH + synthetic service, optionally with isolated X11 pixels and input."""
import json
import os
import subprocess
import sys
import time
import unittest
from dataclasses import replace
from http.server import ThreadingHTTPServer
from threading import Thread, Event
from unittest.mock import Mock, patch

from PIL import Image
from desktop.assistant.test_dsh import Messages, SDK
from desktop.control.loop import InputOutcomeUnknown, run
from desktop.dsh_visual import VisualModel, preview, scale
from desktop.dsh_visual.__main__ import cancellable
from desktop.dsh_visual.native import ForegroundScreen, Surface


def serve():
    mock = ThreadingHTTPServer(("127.0.0.1", 0), Messages)
    mock.calls, mock.hold = [], False
    actions = [dict(action="click", x=240, y=200), dict(action="done")]
    mock.answer = lambda body: json.dumps(dict(actions[len(mock.calls)-1],
                                               evidence="可见", expected="核对画面"))
    Thread(target=mock.serve_forever, args=(.02,), daemon=True).start()
    return mock


def check(screen, pump):
    with serve() as mock:
        model = VisualModel("offline-fixture", lambda: False, fixture_port=mock.server_port)
        try:
            decide = cancellable(model, Event(), screen.review_target_is_current)
            status = run("虚构界面", screen, decide, lambda _: True, lambda: False, pause=pump, steps=2)
            assert status == "user_verified", status
            assert len(mock.calls) == 2
            images = []
            for body in mock.calls:
                assert not body.get("tools")
                messages = body["messages"]
                assert len(messages) == 1 and messages[0]["role"] == "user"
                blocks = messages[0]["content"]
                images.append([b["source"]["data"] for b in blocks if b["type"] == "image"])
                assert len(images[-1]) == 1
            assert images[0] != images[1]
            assert '"verified": false' in str(mock.calls[1]["messages"])
        finally:
            model.reset()
            mock.shutdown()


def trial():
    import tkinter as tk
    from desktop.qa.private_fixture_x11 import require_private_xvfb
    from desktop.control.x11 import X11
    require_private_xvfb()
    root = tk.Tk()
    root.geometry("580x300+30+50")
    hits = []

    def click(event):
        hits.append((event.x_root, event.y_root))
        root.configure(background="blue")

    root.bind("<Button-1>", click)
    root.focus_force()
    root.update()
    screen = X11()
    try:
        check(screen, lambda _: root.update())
        assert hits == [(240, 200)], hits
    finally:
        screen.close()
        root.destroy()


class VisualTests(unittest.TestCase):
    def setUp(self):
        self.backend = Mock()
        self.surface = Surface(42, 800, 600, 1, 123)
        self.backend.surface.return_value = self.surface
        self.backend.grab.return_value = Image.new("RGB", (1600, 1200))
        self.backend.ready.return_value = True
        self.screen = ForegroundScreen(self.backend)
        self.click = dict(action="click", x=1599, y=1199)

    def test_preview_scaling_and_single_use(self):
        frame = self.screen.capture()
        self.assertTrue(self.screen.apply(frame, self.click, lambda: False))
        self.backend.send.assert_called_once_with(self.surface, (799, 599), None)
        self.assertFalse(self.screen.apply(frame, self.click, lambda: False))
        self.assertLess(scale(1279, 1280, 3840), 3840)
        with self.assertRaises(ValueError):
            scale(1280, 1280, 3840)

    def test_veto(self):
        frame = self.screen.capture()
        for state in [dict(focus=77), dict(owner=90), dict(display=2), dict(width=900)]:
            self.backend.surface.return_value = replace(self.surface, **state)
            self.assertFalse(self.screen.apply(frame, self.click, lambda: False))
        self.backend.surface.return_value = self.surface
        self.assertFalse(self.screen.apply(frame, self.click, lambda: True))
        self.backend.grab.return_value.putpixel((0, 0), (255, 0, 0))
        self.assertFalse(self.screen.apply(frame, self.click, lambda: False))
        self.backend.ready.return_value = False
        self.assertFalse(self.screen.apply(self.screen.capture(), self.click, lambda: False))
        self.backend.send.assert_not_called()

    def test_cancel_during_decision(self):
        stop = Event()
        model = Mock(spec=('decide_observed','reset'))
        model.decide_observed.side_effect = lambda *args: stop.set() or "late answer"
        with self.assertRaises(RuntimeError):
            cancellable(model, stop, self.screen.review_target_is_current)("goal", self.screen.capture(), ())
        model.reset.assert_called_once()
        self.backend.send.assert_not_called()

    def test_unknown_delivery(self):
        self.backend.send.side_effect = OSError()
        with self.assertRaises(InputOutcomeUnknown):
            self.screen.apply(self.screen.capture(), self.click, lambda: False)
        self.backend.send.assert_called_once()

    def test_preview_preserves_capture_clock_provenance(self):
        frame = replace(self.screen.capture(), clock_domain="other-clock")
        small = preview(frame)
        self.assertEqual(small.clock_domain, frame.clock_domain)
        self.assertEqual(small.captured, frame.captured)

    def test_direct_visual_entry_rejects_foreign_or_unknown_capture_clock(self):
        model = VisualModel("offline-fixture", lambda: False, fixture_port=1)
        frame = self.screen.capture()
        with patch.object(model, "_exchange") as wire:
            for candidate in (replace(frame, clock_domain="other-clock"),
                              replace(frame, clock_domain=""), replace(frame, captured=None)):
                with self.subTest(candidate=candidate.clock_domain):
                    with self.assertRaises(ValueError):
                        model("goal", candidate, ())
            wire.assert_not_called()

    def test_expired_and_out_of_bounds(self):
        model = VisualModel("offline-fixture", lambda: False, fixture_port=1)
        frame = self.screen.capture()
        with patch.object(model, "_exchange") as wire:
            with self.assertRaises(ValueError):
                model("goal", replace(frame, captured=time.monotonic()-31), ())
            wire.assert_not_called()
            wire.return_value = json.dumps(dict(self.click, evidence="e", expected="x"))
            with self.assertRaises(ValueError):
                model("goal", frame, ())

    @unittest.skipUnless(SDK.is_dir(), "install xk-agent dependencies")
    def test_vision(self):
        def send(surface, point, key):
            self.assertEqual(point, (150, 125))
            self.backend.grab.return_value = Image.new("RGB", (1600, 1200), "blue")
        self.backend.send.side_effect = send
        check(self.screen, lambda _: None)
        self.backend.send.assert_called_once()

    @unittest.skipUnless(os.getenv("XK_TEST_VISUAL_X11") == "1" and SDK.is_dir(), "isolated X11")
    def test_private_x11(self):
        from desktop.qa.private_fixture_x11 import without_desktop_session
        subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 800x600x24 -nolisten tcp",
                        sys.executable, "-c", "from desktop.dsh_visual.test_loop import trial; trial()"],
                       timeout=50, check=True, env=without_desktop_session())

    @unittest.skipUnless(SDK.is_dir(), "install xk-agent dependencies")
    def test_synthetic_scorer_through_real_sdk(self):
        from desktop.qa.dsh_probe import Synthetic, measure
        with serve() as mock:
            model = VisualModel("offline-fixture", lambda: False, fixture_port=mock.server_port)
            # Test the scorer and coordinate transform, not real recognition.
            script = [dict(action="click", x=160, y=216), dict(action="click", x=1066, y=288),
                      dict(action="ask")]
            mock.answer = lambda _: json.dumps(dict(script[len(mock.calls)-1], evidence="sample", expected="test"))
            try:
                self.assertTrue(measure(Synthetic(model)))
                self.assertEqual(len(mock.calls), 3)
            finally:
                model.reset()
                mock.shutdown()

    def test_wait_local_only_until_changed(self):
        wait = json.dumps(dict(action="wait", evidence="e", expected="later"))
        ask = json.dumps(dict(action="ask", evidence="e", expected="clarify"))
        decide = Mock(side_effect=[wait, ask])
        image = self.backend.grab.return_value
        def pause(_):
            if self.backend.grab.call_count == 3:
                image.putpixel((5, 5), (100, 100, 100))
        status = run("goal", self.screen, decide, lambda _: False, lambda: False,
                     steps=2, pause=pause, wait_polls=4)
        self.assertEqual(status, "needs_user")
        self.assertEqual(decide.call_count, 2)
        self.assertEqual(self.backend.grab.call_count, 4)
        self.backend.send.assert_not_called()

    def test_wait_has_local_budget_and_no_resend(self):
        decide = Mock(return_value=json.dumps(dict(action="wait", evidence="e", expected="later")))
        status = run("goal", self.screen, decide, lambda _: True, lambda: False,
                     steps=3, pause=lambda _: None, wait_polls=2)
        self.assertEqual(status, "no_change")
        decide.assert_called_once()
        self.backend.send.assert_not_called()

    def test_numbered_pet_veto_only_applies_to_matching_dsh_task(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from desktop.assistant import Assistant, visual_progress
        from desktop.host import Host
        from desktop.dsh_visual.__main__ import Stop
        with TemporaryDirectory() as root:
            path = Path(root)
            host = Host(Assistant(path / "state.sqlite3"))
            record, revoked = visual_progress.begin(path, dsh=True)
            stop = Stop()
            stop.revoked = revoked
            self.assertTrue(record("waiting_model", live=True))
            self.assertFalse(stop.is_set())
            self.assertTrue(host.command(dict(kind="text", text="停止 DSH 看屏 1")))
            self.assertIn("已请求停止", host.snapshot()["detail"])
            self.assertTrue(stop.is_set())
            self.assertTrue(record("stopped"))
            newer, veto = visual_progress.begin(path, dsh=True)
            self.assertFalse(visual_progress.request_stop(host.assistant, 1))
            self.assertFalse(veto())
            self.assertFalse(record("user_verified"))
            legacy = visual_progress.begin(path)
            self.assertTrue(veto())
            self.assertFalse(visual_progress.request_stop(host.assistant, 3))
            self.assertFalse(newer("stopped"))
            self.assertTrue(legacy("stopped"))
