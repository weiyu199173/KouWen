import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread, Event
import unittest

from desktop.assistant import Assistant
from desktop.assistant.hermes_gateway import HermesGateway
from desktop.host import Host
from desktop.voice.test_controller import wait


class GatewayTest(unittest.TestCase):
    def test_explicit_turns_share_only_gateway_session(self):
        seen = []
        release = Event()
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                seen.append((self.path, self.headers["Authorization"],
                             self.headers.get("X-Hermes-Session-Id"), data["messages"]))
                if len(seen) == 3:
                    release.wait(3)
                self.send_response(200)
                self.send_header("X-Hermes-Session-Id", self.headers["X-Hermes-Session-Id"])
                self.end_headers()
                self.wfile.write(json.dumps({"choices":[{"finish_reason":"stop","message":{
                    "role":"assistant", "content":"计算1+2"}}]}).encode())

        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server, TemporaryDirectory() as tmp:
            Thread(target=server.serve_forever, daemon=True).start()
            self.addCleanup(server.shutdown)
            gateway = HermesGateway("fixture", server.server_port)
            host = Host(Assistant(Path(tmp)/"data"), hermes=gateway)
            def send(text):
                self.assertTrue(host.command({"kind":"text","text":text}))
            send("记住：本地偏好")
            wait(lambda: host.phase == "done")
            self.assertEqual(seen, [])
            send("Hermes 你好")
            wait(lambda: host.phase == "done")
            self.assertRegex(seen[0][2], r"^xukong-[a-f0-9]{32}$")
            self.assertEqual(seen[0], ("/v1/chat/completions", "Bearer fixture", seen[0][2],
                                       [{"role":"user","content":"你好"}]))
            self.assertIsNone(host.task)
            send("邪月 比较版本")
            wait(lambda: host.phase == "done")
            self.assertEqual(seen[1][2], seen[0][2])
            self.assertIn("xieyue_compare", seen[1][3][0]["content"])
            self.assertNotIn("本地偏好", str(seen))
            send("Hermes 撤回测试")
            wait(lambda: len(seen) == 3)
            self.assertTrue(host.stop_current())
            release.set()
            wait(lambda: host.phase == "done")
            self.assertIsNone(gateway.session)
            self.assertNotIn("计算1+2", host.detail)
            self.assertIsNone(host.task)

    def test_no_missing_or_multiline_key(self):
        for key in (None, "", "a\nb"):
            with self.assertRaises(ValueError):
                HermesGateway(key)
