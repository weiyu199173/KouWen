"""Actual desktop HTTP + gateway adapter; fixed loopback, no real model."""
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from threading import Event, Thread
import unittest

from desktop.assistant import Assistant
from desktop.assistant.hermes_gateway import HermesGateway
from desktop.host import Host, make_server
from desktop.voice.test_controller import wait

KEY = "fixture-no-real-credential"
HIDDEN_BODY = "测试用不可展示响应"


class HermesFaultTriageTest(unittest.TestCase):
    def _start(self, server):
        s = self.enterContext(server)
        worker = Thread(target=s.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
        worker.start()
        self.addCleanup(worker.join, 2)
        self.addCleanup(s.shutdown)
        return s

    def _desk(self, port):
        root = Path(self.enterContext(TemporaryDirectory()))
        gateway = HermesGateway(KEY, port)
        desktop = self._start(make_server(Host(Assistant(root / "state.sqlite3"), hermes=gateway)))
        def request(text=None):
            c = http.client.HTTPConnection("127.0.0.1", desktop.server_port, timeout=2)
            headers = {"Origin": desktop.origin, "X-Xukong-Key": desktop.token,
                       "Content-Type": "application/json"}
            try:
                if text is None:
                    c.request("GET", "/api/state", headers=headers)
                else:
                    payload = {"kind": "text", "text": "Hermes " + text} if isinstance(text, str) else text
                    body = json.dumps(payload)
                    c.request("POST", "/api/command", body, headers)
                response = c.getresponse()
                data = response.read()
                self.assertEqual(response.status, 200)
                self.assertNotIn(KEY.encode(), data)
                self.assertNotIn(HIDDEN_BODY.encode(), data)
                value = json.loads(data)
                self.assertNotIn(HIDDEN_BODY, str(value))  # Also checks escaped Unicode.
                return value
            finally:
                c.close()
        return gateway, request

    def _send(self, request, text):
        self.assertEqual(request(text), {"ok": True})
        wait(lambda: request()["phase"] != "thinking")
        current = request()
        self.assertIsNone(current["taskId"])
        self.assertIsNone(current["receipt"])
        return current

    def _gateway(self, modes, *, entered=None, release=None):
        seen = []

        class Loopback(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                sid = self.headers.get("X-Hermes-Session-Id")
                mode = modes[len(seen)]
                seen.append((sid, body["messages"]))
                if entered is not None:
                    entered.set()
                    if not release.wait(4):
                        return
                if mode == "drop":
                    return  # Gateway read the request, then lost reply; effect unknown.
                if type(mode) is int:
                    self.send_response(mode)
                    self.end_headers()
                    self.wfile.write((HIDDEN_BODY + KEY).encode())
                    return
                data = json.dumps({"choices": [{"finish_reason": "stop", "message": {
                    "role": "assistant", "content": "回复只是一段文字"}}]}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("X-Hermes-Session-Id", sid)
                self.end_headers()
                self.wfile.write(data)

        return self._start(ThreadingHTTPServer(("127.0.0.1", 0), Loopback)), seen

    def test_refused_connect_reports_no_delivery(self):
        # Keep port reserved with no listener, so the OS refuses the connection.
        unused = self.enterContext(socket.socket())
        unused.bind(("127.0.0.1", 0))
        gateway, request = self._desk(unused.getsockname()[1])
        view = self._send(request, "检查虚构本机网关")
        self.assertEqual(view["phase"], "error")
        self.assertIn("未连接本机 Hermes 网关", view["detail"])
        self.assertIn("本次文字未发送", view["detail"])
        self.assertIsNone(gateway.session)

    def test_auth_refusal_names_access_class_without_body_or_key(self):
        for status in (401, 403):
            with self.subTest(status=status):
                server, seen = self._gateway(("ok", status, "ok"))
                gateway, request = self._desk(server.server_port)
                first = self._send(request, "虚构对话甲")
                self.assertEqual(first["phase"], "done")
                sid = gateway.session
                denied = self._send(request, "虚构对话乙")
                self.assertEqual(denied["phase"], "error")
                self.assertIn("请核对本机网关密钥和访问权限", denied["detail"])
                self.assertIn("服务端结果未知，未重试", denied["detail"])
                self.assertNotIn("未发送", denied["detail"])
                self.assertIsNone(gateway.session)
                self.assertEqual(seen, [(sid, [{"role": "user", "content": t}])
                                        for t in ("虚构对话甲", "虚构对话乙")])
                third = self._send(request, "明确另发虚构对话丙")
                self.assertEqual(third["phase"], "done")
                self.assertNotEqual(gateway.session, sid)
                self.assertEqual(len(seen), 3)

    def test_after_delivery_disconnect_or_gateway_failure_remains_unknown(self):
        for failure in ("drop", 503):
            with self.subTest(failure=failure):
                server, seen = self._gateway((failure,))
                gateway, request = self._desk(server.server_port)
                view = self._send(request, "虚构对话丁")
                self.assertEqual(view["phase"], "error")
                self.assertIn("服务端结果未知，未重试", view["detail"])
                self.assertNotIn("未发送", view["detail"])
                self.assertNotIn("密钥", view["detail"])
                self.assertIsNone(gateway.session)
                self.assertEqual(len(seen), 1)


    def test_local_retraction_beats_a_late_access_refusal(self):
        entered, release = Event(), Event()
        server, seen = self._gateway((403,), entered=entered, release=release)
        gateway, request = self._desk(server.server_port)
        try:
            self.assertEqual(request("待撤回的虚构文字"), {"ok": True})
            self.assertTrue(entered.wait(1))
            active = request()
            self.assertEqual(active["phase"], "thinking")
            self.assertEqual(request({"kind": "stop", "localReplyId": active["localReplyId"]}), {"ok": True})
            withdrawn = request()
            self.assertEqual(withdrawn["phase"], "stopping")
            self.assertIn("Hermes 可能仍在", withdrawn["detail"])
        finally:
            release.set()
        wait(lambda: request()["phase"] == "done")
        completed = request()
        self.assertIn("本页未展示回复", completed["detail"])
        self.assertNotIn("拒绝访问", completed["detail"])
        self.assertIsNone(completed["taskId"])
        self.assertIsNone(completed["receipt"])
        self.assertIsNone(gateway.session)
        self.assertEqual(len(seen), 1)
