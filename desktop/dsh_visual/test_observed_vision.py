"""Original private Host/Scope/Executor + owned 127 TLS provider.

Pixels, task, credential, responses and input are fictional. No device,
official DSH process, external API, or user profile is accessed.
"""
import base64
from contextlib import nullcontext, closing
from http.client import HTTPSConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import shutil
import socket
import sqlite3
import ssl
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw
from desktop.dsh_visual.native import Surface
from desktop.dsh_visual.pet_scope import Platform, ScopeAccess
from desktop.dsh_visual.observed_vision import DirectVisionReceiver
from desktop.dsh_visual import test_pet_scope as fixture
from desktop.qa.owned_window_readback import OwnedBoundary, Witness

KEY = "synthetic-vision-receiver-only"
COLORS = {"红": (221, 32, 44), "蓝": (22, 65, 219)}
MARK = (40, 210, 80)


class Pixels:
    def __init__(self, color, rectangle):
        self.color, self.rectangle = color, rectangle
        self.surface = Surface(55, 96, 72, 1, 8, 32)
        self.attempts = []
        self.changed = False

    def sample(self):
        return Witness(self.surface, (13, 17))

    def pixels(self):
        im = Image.new("RGB", (96, 72), (6, 7, 9))
        ImageDraw.Draw(im).rectangle(self.rectangle, fill=MARK if self.changed else COLORS[self.color])
        return im

    def click(self, witness, point):
        assert witness == self.sample()
        x, y = point
        a, b, c, d = self.rectangle
        assert a <= x <= c and b <= y <= d and not self.changed
        self.attempts.append(point)
        self.changed = True


class Receiver(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        srv = self.server
        try:
            assert self.path == "/chat/completions"
            assert self.headers.get("Authorization") == "Bearer " + KEY
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            assert (body["model"], body["max_tokens"], body["reasoning_effort"]) == ("deepseek-flash", 768, "none")
            assert body["response_format"] == {"type": "json_object"}
            assert len(body["messages"]) == 2 and "tools" not in body
            context, image = body["messages"][1]["content"]
            c = json.loads(context["text"])
            assert len(c["history"]) <= 1 and c["goal"] == srv.goal
            assert image["type"] == "image_url" and image["image_url"]["detail"] == "original"
            raw = base64.b64decode(image["image_url"]["url"].removeprefix("data:image/png;base64,"), validate=True)
            with Image.open(io.BytesIO(raw), formats=("PNG",)) as im:
                assert im.size == (c["width"], c["height"]) == (96, 72)
                pixels = im.convert("RGB")
                wanted = COLORS[srv.color] if not c["history"] else MARK
                matches = [(x, y) for y in range(im.height) for x in range(im.width)
                           if pixels.getpixel((x, y)) == wanted]
            assert matches
            center = (sum(x for x, _ in matches)//len(matches), sum(y for _, y in matches)//len(matches))
            if c["history"]:
                assert c["history"][0]["pixelsChanged"] is True and c["history"][0]["verified"] is False
                proposal = dict(action="done", evidence="虚构色块变为绿色", expected="请核对")
            else:
                proposal = dict(action="click", x=center[0], y=center[1], evidence="虚构色块", expected="变绿")
            # Record only fictional non-media evidence; do not keep the image.
            srv.received.append((center, bool(c["history"])))
            srv.seen.set()
            if srv.hold:
                srv.release.wait(4)
            response = json.dumps({"choices":[{"finish_reason":"stop","message":{"role":"assistant",
                "content":json.dumps(proposal, ensure_ascii=False)}}],
                "model":"deepseek-flash","usage":{"total_tokens":67}}).encode()
            self.send_response(srv.status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response)))
            self.end_headers()
            self.wfile.write(response)
        except (BrokenPipeError, ConnectionError, ssl.SSLError):
            pass
        except Exception:
            srv.denied += 1
            self.send_error(409)


@unittest.skipUnless(shutil.which("openssl"), "owned TLS requires openssl")
class DirectObserved(unittest.TestCase):
    setup_app = fixture.PetScope.setup_app
    call = fixture.PetScope.call
    wait = fixture.PetScope.wait
    prepared = fixture.PetScope.prepared
    watching = fixture.PetScope.watching
    wait_for_terminal = fixture.PetScope.wait_for_terminal

    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cert, key = Path(directory.name)/"cert.pem", Path(directory.name)/"key.pem"
        subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1",
            "-subj","/CN=127.0.0.1","-addext","subjectAltName=IP:127.0.0.1",
            "-keyout",str(key),"-out",str(cert)],check=True,capture_output=True,timeout=10)
        cls.server_tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        cls.server_tls.load_cert_chain(cert, key)
        cls.trust = ssl.create_default_context(cafile=str(cert))

    def arrange(self, color, rectangle, *, cancel_connect=False, hold=False, status=200):
        self.device = Pixels(color, rectangle)
        self.source = OwnedBoundary(self.device)
        self.api = self.enterContext(ThreadingHTTPServer(("127.0.0.1",0), Receiver))
        self.api.socket = self.server_tls.wrap_socket(self.api.socket, server_side=True)
        self.api.received, self.api.denied = [], 0
        self.api.color, self.api.goal = color, f"DSH 点击虚构{color}色块"
        self.api.seen, self.api.release = threading.Event(), threading.Event()
        self.api.hold, self.api.status = hold, status
        t = threading.Thread(target=self.api.serve_forever,args=(.02,),daemon=True)
        t.start()
        self.addCleanup(lambda:(self.api.release.set(),self.api.shutdown(),t.join(2)))
        self.connects, self.models = [], []
        original_model = DirectVisionReceiver.model
        def construct(receiver, *args):
            model = original_model(receiver, *args)
            self.models.append(model)
            return model
        self.enterContext(patch.object(DirectVisionReceiver,"model",construct))
        outer = self
        class Owned(HTTPSConnection):
            def connect(self):
                super().connect()
                if cancel_connect:
                    outer.host.stop_current()
        def connect(host, *, timeout):
            self.assertEqual(host, "api.deepseek.com")
            self.connects.append(host)
            return Owned("127.0.0.1", self.api.server_port, timeout=timeout, context=self.trust)
        self.enterContext(patch("desktop.control.model.HTTPSConnection",side_effect=connect))
        self.enterContext(patch("socket.create_connection",side_effect=self.only_loopback))
        p = Platform()
        p.focus_delay, p.open, p.screen_lease = 0, self.source.open, nullcontext
        p.destination = DirectVisionReceiver(KEY, 768)
        self.assertNotIn(KEY, repr(p.destination))
        self.setup_app(ScopeAccess(p, frozenset({"local", "send", "input"})))
        self.assertTrue(self.host.command(dict(kind="text",text=self.api.goal)))
        self.wait(lambda:self.host.snapshot().get("dshPreview",{}).get("status")=="ready")
        self.task = self.host._dsh_task
        self.api.goal = self.task.goal
        self.watch_token = None
        self.ids = dict(taskId=self.task.task_id, revision=self.task.revision)
        self.ids["offerId"] = self.call("dsh_preview_prepare")["previewOffer"]["offerId"]
        self.assertEqual(self.call("dsh_preview_start"), {})
        self.wait(lambda:self.host._pet_preview.attempt.status=="awaiting_permissions")

    @staticmethod
    def only_loopback(address, *args, _connect=socket.create_connection, **kwargs):
        assert address[0] == "127.0.0.1", "unexpected external socket"
        return _connect(address,*args,**kwargs)

    def counters(self):
        return self.source.grabs, len(self.api.received), len(self.device.attempts)

    def grant(self, mode="input"):
        token = self.prepared(mode)
        detail = self.call("dsh_scope_read",scopeId=token)["permissionScope"]
        self.assertEqual(detail["routePaths"], ["/chat/completions"])
        self.assertIn("不用 Files",detail["recipient"])
        self.assertNotIn(KEY, str(detail)+str(self.host.snapshot()))
        self.assertEqual(self.connects,[])
        self.watching()
        self.assertEqual(self.call("dsh_scope_grant",scopeId=token), {})
        return token, self.host._pet_preview.attempt.scope

    def scenario(self, color, rectangle):
        self.arrange(color, rectangle)
        token, own = self.grant()
        self.wait(lambda:own.phase=="step")
        first = self.call("dsh_scope_read",scopeId=token)["permissionScope"]
        self.assertEqual((first["action"]["x"],first["action"]["y"]),self.api.received[0][0])
        self.assertEqual(self.device.attempts,[])
        self.assertIs(self.host._dsh_task,self.task)
        self.assertEqual(self.call("dsh_scope_step",scopeId=token,actionId=first["actionId"],accept=True),{})
        self.wait(lambda:own.phase=="step" and own.action_proof and own.action_proof!=first["actionId"])
        self.assertEqual(own.action["action"],"done")
        self.assertEqual(len(self.device.attempts),1)
        self.assertEqual(self.call("dsh_scope_step",scopeId=token,actionId=own.action_proof,accept=True),{})
        self.wait_for_terminal("finished")
        self.assertEqual(own.outcome,"user_verified")
        self.assertEqual(self.api.received, [(self.device.attempts[0],False),(self.device.attempts[0],True)])
        self.assertEqual(len(self.connects),2)
        self.assertEqual(self.api.denied,0)
        with closing(sqlite3.connect(self.app.path)) as db:
            self.assertEqual(db.execute("SELECT task_id,revision FROM visual_delegation").fetchall(),
                             [(self.task.task_id,self.task.revision)])
            self.assertEqual(db.execute("SELECT state FROM visual_input_receipt").fetchall(),[("submitted",)])

    def test_red_dynamic_original_host_click_then_fresh_verification(self):
        self.scenario("红",(9,17,23,33))

    def test_blue_different_dynamic_pixels_original_host(self):
        self.scenario("蓝",(61,45,75,61))

    def test_stop_after_tls_connect_before_body(self):
        self.arrange("红",(9,17,23,33),cancel_connect=True)
        _, scope = self.grant()
        self.wait(lambda:scope.stop.is_set() and len(self.connects)==1)
        self.assertEqual(self.api.received,[])
        self.assertEqual(self.device.attempts,[])

    def test_stop_after_body_cannot_promote_late_reply_or_input(self):
        self.arrange("蓝",(61,45,75,61),hold=True)
        _, scope = self.grant()
        self.assertTrue(self.api.seen.wait(4))
        self.assertTrue(self.host.stop_current())
        self.wait(lambda:scope.stop.is_set())
        # Local transport must drain while the independent provider still
        # withholds the response. Remote receipt/processing remains unknown.
        self.wait(lambda:self.models and self.models[0]._retired.is_set()
                  and self.models[0]._connection is None and not self.models[0]._active)
        self.api.release.set()
        self.assertIsNone(scope.action_proof)
        self.assertEqual(len(self.api.received),1)
        self.assertEqual(self.device.attempts,[])

    def test_provider_error_is_not_retried(self):
        self.arrange("红",(9,17,23,33),status=503)
        self.grant("send")
        self.wait_for_terminal("finished", "unavailable")
        self.assertEqual(len(self.api.received),1)
        self.assertEqual(len(self.connects),1)
        self.assertEqual(self.device.attempts,[])
