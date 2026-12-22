"""Actual app chat client against a loopback TLS fixture. No real key or provider."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch

from .model import ChatEndpoint
from .session import Assistant

HOST = "fixture.void.invalid"
KEY = "fixture-token-not-a-provider-key"
BODY = "这是虚空叩问模拟接口的固定测试回复。"
QUESTION = "请简单介绍这个测试会话。"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        srv = self.server
        params = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        srv.calls.append((self.path, self.headers.get("Authorization"), params))
        status = srv.status
        choice = {"finish_reason": "stop", "message": {"role": "assistant", "content": BODY}}
        payload = json.dumps({"choices": [choice]}, ensure_ascii=False).encode()
        if srv.mode == "timeout":
            srv.release.wait(4)
        if srv.mode == "malformed":
            payload = b"not a valid completion"
        if srv.mode == "tools":
            choice["message"]["tool_calls"] = [{"id": "fixture-only"}]
            payload = json.dumps({"choices": [choice]}).encode()
        if srv.mode == "redirect":
            status = 302
        try:
            self.send_response(status)
            if status == 302:
                self.send_header("Location", "https://outbound.invalid/should-not-be-contacted")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError, ssl.SSLError):
            pass


@unittest.skipUnless(shutil.which("openssl"), "OpenSSL is required for temporary TLS fixtures")
class RealTransportFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        profile = tempfile.TemporaryDirectory()
        cls.addClassCleanup(profile.cleanup)
        cls.path = Path(profile.name)
        key, cert = cls.path / "fixture.key", cls.path / "fixture.crt"
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                        "-subj", "/CN=" + HOST, "-addext", "subjectAltName=DNS:" + HOST,
                        "-keyout", str(key), "-out", str(cert)],
                       check=True, capture_output=True, timeout=12)
        # Use a real verification chain for this isolated fixture. Never
        # alter system trust, verification flags, host resolver or proxies.
        cls.trust = ssl.create_default_context(cafile=str(cert))
        cls.default_trust = ssl.create_default_context()
        cls.server_tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        cls.server_tls.load_cert_chain(cert, key)

    def setUp(self):
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.srv.daemon_threads = True
        self.srv.calls, self.srv.status, self.srv.mode = [], 200, "normal"
        self.srv.release = threading.Event()
        self.srv.socket = self.server_tls.wrap_socket(self.srv.socket, server_side=True)
        t = threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
        t.start()
        self.addCleanup(self.close_fixture, t)
        self.orig_connect = socket.create_connection
        self.connection_attempts = []
        self.port = self.srv.server_port
        self.endpoint = ChatEndpoint(f"https://{HOST}:{self.port}/v1/chat/completions",
                                     "void-fixture", api_key=KEY, cloud=True, timeout=1)
        self.db = tempfile.TemporaryDirectory(dir=self.path)
        self.addCleanup(self.db.cleanup)
        self.app = Assistant(Path(self.db.name) / "assistant.sqlite", external_model=self.endpoint)
        self.tls = self.trust
        for p in (patch("socket.create_connection", self.fixed_connect),
                  patch("desktop.assistant.model.ssl.create_default_context", lambda: self.tls)):
            # ChatEndpoint's HTTP client uses the stdlib socket module itself.
            # Patch only the transport edge within this test process.
            p.start()
            self.addCleanup(p.stop)

    def fixed_connect(self, address, *args, **kwargs):
        self.connection_attempts.append(address)
        if address != (HOST, self.port):
            raise AssertionError("unexpected external connection")
        return self.orig_connect(("127.0.0.1", self.port), *args, **kwargs)

    def close_fixture(self, t):
        self.srv.release.set()
        self.srv.shutdown()
        self.srv.server_close()
        t.join(timeout=1)

    def test_explicit_consent_only_and_no_private_context(self):
        self.app.handle("记住：不发送的哨兵")
        self.app.record_result("不外发的结果")
        self.assertEqual(self.app.handle(QUESTION)["kind"], "unavailable")
        self.assertFalse(self.connection_attempts)
        with self.assertRaises(PermissionError):
            self.endpoint.complete([{"role": "user", "content": QUESTION}])
        self.assertFalse(self.connection_attempts)
        r = self.app.handle(QUESTION, allow_cloud=True)
        self.assertEqual((r["kind"], r["text"], r["source"]), ("chat", BODY, "external"))
        [(path, auth, params)] = self.srv.calls
        self.assertEqual((path, auth), ("/v1/chat/completions", "Bearer " + KEY))
        self.assertEqual(params["messages"][-1], {"role": "user", "content": QUESTION})
        self.assertEqual(len(params["messages"]), 2)
        self.assertNotIn("tools", params)
        self.assertNotIn("哨兵", str(params))
        self.assertNotIn("不外发的结果", str(params))

    def test_provider_401_429_503_no_retry_or_fallback(self):
        for status in (401, 429, 503):
            with self.subTest(status=status):
                self.srv.status = status
                n = len(self.srv.calls)
                self.assertEqual(self.app.handle(QUESTION, allow_cloud=True)["kind"], "unavailable")
                self.assertEqual(len(self.srv.calls), n + 1)

    def test_invalid_payload_and_tool_request_are_not_accepted(self):
        for mode in ("malformed", "tools"):
            with self.subTest(mode=mode):
                self.srv.mode = mode
                n = len(self.srv.calls)
                self.assertEqual(self.app.handle(QUESTION, allow_cloud=True)["kind"], "unavailable")
                self.assertEqual(len(self.srv.calls), n + 1)

    def test_redirect_is_not_followed(self):
        self.srv.mode = "redirect"
        self.assertEqual(self.app.handle(QUESTION, allow_cloud=True)["kind"], "unavailable")
        self.assertEqual(self.connection_attempts, [(HOST, self.port)])

    def test_read_timeout_no_second_provider(self):
        self.srv.mode = "timeout"
        self.assertEqual(self.app.handle(QUESTION, allow_cloud=True)["kind"], "unavailable")
        self.assertEqual(len(self.srv.calls), 1)

    def test_untrusted_cert_does_not_send_http_body(self):
        self.tls = self.default_trust
        self.assertEqual(self.app.handle(QUESTION, allow_cloud=True)["kind"], "unavailable")
        self.assertFalse(self.srv.calls)
