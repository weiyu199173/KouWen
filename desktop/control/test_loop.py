import base64
import io
import json
import os
import subprocess
import sys
import threading
import unittest
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import Mock, patch

from desktop.control.loop import Frame, proposal, run
from desktop.control.model import VisionModel

CLICK = dict(action="click", evidence="visible", expected="change", x=2, y=4)
DONE = dict(action="done", evidence="visible", expected="complete")
A = Frame(b"a", 12, 12, 101, 10)
B = Frame(b"b", 12, 12, 101, 11)


class ControlTests(unittest.TestCase):
    def task(self, decisions, frames, confirm=lambda _:True, stopped=lambda:False, *, start=10):
        self.screen = Mock()
        self.screen.capture.side_effect = frames
        self.screen.review_target_is_current.return_value = True
        self.screen.apply.return_value = True
        self.decide = Mock(side_effect=decisions)
        return run("goal", self.screen, self.decide, confirm, stopped,
                   clock=lambda:max(start, 9 + self.screen.capture.call_count), pause=lambda _:None, steps=3)

    def test_fresh_pixels_and_human_required(self):
        script = [json.dumps(CLICK), json.dumps(DONE)]
        self.assertEqual(self.task(script, [A,B,Frame(B.png, B.width, B.height, B.focus, 12)]), "user_verified")
        self.assertFalse(self.decide.call_args.args[-1][0]["verified"])
        self.screen.apply.assert_called_once()
        self.assertEqual(self.task(script, [A,Frame(A.png, A.width, A.height, A.focus, 11)]), "unverified")
        self.assertEqual(self.task(script, [A,B,A]), "stale")
        self.assertEqual(self.task(script, [A], lambda _:False), "stopped")
        self.screen.apply.assert_not_called()

    def test_done_rejects_invalid_confirmation_witness(self):
        fresh = Frame(A.png, A.width, A.height, A.focus, 12)
        unbound = Frame(A.png, A.width, A.height, 1, A.captured)
        expired = Frame(A.png, A.width, A.height, A.focus, 11)
        future = Frame(A.png, A.width, A.height, A.focus, 13)
        for case, reviewed, witness in (
            ("cached object", A, A),
            ("repackaged old image", A, expired),
            ("future timestamp", A, future),
            ("unbound focus", unbound, Frame(A.png, A.width, A.height, 1, 12)),
        ):
            with self.subTest(case=case):
                self.assertEqual(self.task([json.dumps(DONE)], [reviewed, witness], start=12), "stale")
                self.screen.apply.assert_not_called()
                self.decide.assert_called_once()
        self.assertEqual(self.task([json.dumps(DONE)], [A, fresh], start=12), "user_verified")
        self.screen.apply.assert_not_called()

    def test_stop_during_confirmation_capture_still_wins(self):
        for fail in (False, True):
            with self.subTest(capture_raises=fail):
                stopped = False
                screen = Mock()

                def capture():
                    nonlocal stopped
                    if screen.capture.call_count == 1:
                        return A
                    stopped = True
                    if fail:
                        raise OSError("capture closed after stopping")
                    return Frame(A.png, A.width, A.height, A.focus, 12)

                screen.capture.side_effect = capture
                screen.review_target_is_current.return_value = True
                decide = Mock(return_value=json.dumps(DONE))
                self.assertEqual(run("goal", screen, decide, lambda _:True, lambda:stopped,
                                     clock=lambda:12, steps=1), "stopped")
                decide.assert_called_once()
                screen.apply.assert_not_called()

    def test_wait_cannot_send_a_different_window_or_carry_over_history(self):
        wait = json.dumps(dict(DONE, action="wait"))
        switched = Frame(b"other", 12, 12, 202, 12)
        self.assertEqual(self.task([wait], [A, switched], start=12), "stale_review")
        self.decide.assert_called_once()
        self.screen.apply.assert_not_called()
        for after, expected in ((switched, "readback_focus_changed"),
                                (Frame(b"resize", 13, 12, 101, 12), "readback_geometry_changed"),
                                (OSError(), "readback_unavailable")):
            with self.subTest(expected=expected):
                self.assertEqual(self.task([json.dumps(CLICK), wait], [A, B, after]), expected)
                self.assertEqual(self.decide.call_count, 2)
                self.screen.apply.assert_called_once()

    def test_bad_response_never_reaches_input(self):
        for text in ["{", "[]", '{"action":"wait","action":"done","expected":"x","evidence":"y"}',
                     *[json.dumps({**CLICK, **d}) for d in (dict(x=True), dict(y=12), dict(x=-1),
                      dict(command="extra"), dict(action="shell"), dict(evidence=""))]]:
            with self.assertRaises(ValueError):
                self.task([text], [A])
            self.screen.apply.assert_not_called()
        with self.assertRaises(TimeoutError):
            self.task([TimeoutError()], [A])
        self.screen.apply.assert_not_called()

    def test_stop_on_return_and_expiry(self):
        self.assertEqual(self.task([json.dumps(CLICK)], [A], stopped=Mock(side_effect=[False,False,True])),
                         "stopped")
        self.screen.apply.assert_not_called()
        self.assertEqual(self.task([], [Frame(b"p",12,12,1,-40)]), "stale")
        self.decide.assert_not_called()
        self.assertEqual(self.task([json.dumps(dict(DONE, action="wait"))]*3, [A,B,B]), "limit")
        self.screen.apply.assert_not_called()

    def test_http_image_and_no_credential_on_loopback(self):
        received = []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass
            def do_POST(self):
                received.append((self.path, self.headers.get("Authorization"),
                                 json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                self.send_response(200)
                self.end_headers()
                message = dict(role="assistant",content=json.dumps(CLICK))
                self.wfile.write(json.dumps(dict(choices=[dict(message=message,finish_reason="stop")])).encode())
        with HTTPServer(("127.0.0.1",0), Handler) as server:
            worker = threading.Thread(target=server.handle_request, daemon=True)
            worker.start()
            model = VisionModel("fixture", local_port=server.server_port)
            self.assertEqual(proposal(model("hello", A, ()), A), CLICK)
            worker.join(2)
        path, auth, request = received[0]
        self.assertIsNone(auth)
        self.assertEqual(path, "/v1/chat/completions")
        context, image = request["messages"][1]["content"]
        self.assertEqual(json.loads(context["text"])["goal"],"hello")
        self.assertEqual(base64.b64decode(image["image_url"]["url"].split(",")[1]), A.png)

    def test_host_has_no_default_device_adapters(self):
        from desktop.host import Host
        import inspect
        for key in ("executor","draft_executor","owned_x11_draft_executor"):
            self.assertIsNone(inspect.signature(Host).parameters[key].default)
        for option in ("--owned-x11-draft", "--editor-draft"):
            result = subprocess.run([sys.executable,"-m","desktop.host",option,"--no-browser"],
                                    capture_output=True, timeout=6)
            self.assertEqual(result.returncode,2)

    @unittest.skipUnless(os.getenv("XK_TEST_VISUAL_X11") == "1", "private Linux X11 test")
    def test_real_pixels_keyboard_mouse_and_stale_frame(self):
        from desktop.qa.private_fixture_x11 import without_desktop_session
        result = subprocess.run(["xvfb-run","-a","-s","-screen 0 800x600x24 -nolisten tcp",
                                 sys.executable,"-c","from desktop.control.test_loop import trial; trial()"],
                                capture_output=True, text=True, timeout=25, env=without_desktop_session())
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn("passed", result.stdout)


def trial():
    import tkinter as tk
    from desktop.qa.private_fixture_x11 import require_private_xvfb
    from desktop.control.x11 import X11
    require_private_xvfb()
    root = tk.Tk()
    root.geometry("580x300+30+50")
    entry = tk.Entry(root, insertwidth=0)
    entry.pack()
    entry.insert(0,"abc")
    entry.focus_force()
    hits = []
    def pressed(event):
        hits.append((event.x_root,event.y_root))
        root.configure(background="blue")
    root.bind("<Button-1>", pressed)
    root.update()
    screen = X11()
    try:
        def pump(_):
            root.update()
        def decide(goal, frame, history):
            assert frame.png.startswith(b"\x89PNG")
            return json.dumps([dict(CLICK,x=230,y=198),
                               dict(DONE, action="key", key="BackSpace"), DONE][len(history)])
        status = run("fictional task", screen, decide, lambda _:True, lambda:False, pause=pump)
        assert status == "user_verified", (status,hits,entry.get())
        assert hits == [(230,198)] and entry.get()=="ab"
        old = screen.capture()
        root.geometry("+130+150")
        root.update()
        assert not screen.apply(old, CLICK, lambda:False)
        root.update()
        assert len(hits)==1
        # Switch between real X windows at two distinct points. Neither window's
        # contents may be interpreted as proof of an effect in the other.
        other = tk.Toplevel(root)
        other.geometry("90x60+0+0")
        other.update()
        def take_focus(*_):
            other.focus_force()
            root.update()
        def late(*_):
            take_focus()
            return json.dumps(dict(DONE, action="key", key="BackSpace"))
        entry.focus_force()
        root.update()
        confirm = Mock(return_value=True)
        assert run("goal", screen, late, confirm, lambda: False) == "stale_review"
        confirm.assert_not_called()
        entry.focus_force()
        root.update()
        propose = Mock(return_value=json.dumps(dict(DONE, action="key", key="BackSpace")))
        def handoff(_):
            root.update()
            take_focus()
        status = run("goal", screen, propose, confirm, lambda: False, pause=handoff)
        assert status == "readback_focus_changed", status
        assert entry.get() == "a"
        propose.assert_called_once()
        confirm.assert_called_once()
        other.destroy()
        entry.focus_force()
        root.update()
        transfer(root, screen)
        print("passed")
    finally:
        screen.close()
        root.destroy()


def transfer(root, screen):
    """Offline transport fixture only. Different screenshots must reach the service."""
    import tkinter as tk
    from PIL import Image

    seen = []

    class PixelFixture(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            text, image = body["messages"][1]["content"]
            if body["model"] == "deepseek-flash":
                assert self.path == "/chat/completions"
                assert self.headers.get("Authorization") == "Bearer offline-fixture"
                assert body["reasoning_effort"] == "none"
                assert image["image_url"]["detail"] == "original"
            else:
                assert self.path == "/v1/chat/completions" and "Authorization" not in self.headers
            assert len(json.loads(text["text"])["history"]) == len(seen) % 2
            data = base64.b64decode(image["image_url"]["url"].split(",")[1])
            frame = Image.open(io.BytesIO(data)).convert("RGB")
            red = next(((x,y) for x in range(0,frame.width,5) for y in range(0,frame.height,5)
                        if frame.getpixel((x,y)) == (255,0,0)), None)
            seen.append(red)
            answer = dict(CLICK, x=red[0]+5, y=red[1]+5) if red else DONE
            message = dict(role="assistant", content=json.dumps(answer))
            self.send_response(200)
            payload = json.dumps({"choices":[{"finish_reason":"stop","message":message}]}).encode()
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    target = tk.Frame(root, bg="red", width=70, height=60)
    target.bind("<Button-1>", lambda _:target.configure(bg="blue"))
    with HTTPServer(("127.0.0.1",0), PixelFixture) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            def local_transport(host, timeout):
                assert host == "api.deepseek.com"
                return HTTPConnection("127.0.0.1",server.server_port,timeout=timeout)

            with patch("desktop.control.model.HTTPSConnection", side_effect=local_transport):
                for model in (VisionModel("pixel-fixture", local_port=server.server_port),
                              VisionModel(provider="deepseek", token="offline-fixture")):
                    seen.clear()
                    for x in (35,435):
                        target.configure(bg="red")
                        target.place(x=x,y=150)
                        root.update()
                        status = run("same goal", screen, model, lambda _:True, lambda:False,
                                     pause=lambda _:root.update())
                        assert status == "user_verified" and target.cget("bg") == "blue"
                    assert seen[0] != seen[2] and seen[1] is None and seen[3] is None
        finally:
            server.shutdown()
            worker.join(2)
