"""Desktop's actual command/state handlers with an HTTP-only Hermes substitute."""
import http.client
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from desktop.assistant import Assistant
from desktop.assistant.hermes_gateway import HermesGateway
from desktop.host import Host, make_server
from desktop.voice.test_controller import wait


class SessionEchoTest(unittest.TestCase):
    def _run_echo(self, bad_echo):
        visited = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                sid = self.headers.get("X-Hermes-Session-Id")
                turn = len(visited)
                visited.append((self.path, sid, body))
                reply = json.dumps({"choices": [{"finish_reason": "stop", "message": {
                    "role": "assistant", "content": "样例答复" + str(turn)}}]}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(reply)))
                for value in (bad_echo(sid) if turn == 1 else [sid]):
                    self.send_header("X-Hermes-Session-Id", value)
                self.end_headers()
                self.wfile.write(reply)

        def start(server):
            s = self.enterContext(server)
            thread = Thread(target=s.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
            thread.start()
            self.addCleanup(thread.join, 2)
            self.addCleanup(s.shutdown)
            return s

        gateway = HermesGateway("fixture", start(ThreadingHTTPServer(("127.0.0.1", 0), Handler)).server_port)
        profile = Path(self.enterContext(TemporaryDirectory())) / "state.sqlite3"
        actions = []
        def run(*args, **kwargs):
            actions.append((args, kwargs))
        local = start(make_server(Host(Assistant(profile), hermes=gateway, executor=run, draft_executor=run)))

        def request(text=None):
            c = http.client.HTTPConnection("127.0.0.1", local.server_port, timeout=2)
            headers = {"Origin": local.origin, "X-Xukong-Key": local.token}
            try:
                if text is None:
                    c.request("GET", "/api/state", headers=headers)
                else:
                    headers["Content-Type"] = "application/json"
                    c.request("POST", "/api/command", json.dumps({"kind": "text", "text": text}), headers)
                response = c.getresponse()
                return response.status, json.loads(response.read())
            finally:
                c.close()

        def send(text):
            # A local 200 accepts the request; only status polling can show a reply.
            self.assertEqual(request(text), (200, {"ok": True}))
            wait(lambda: request()[1]["phase"] != "thinking")
            status, view = request()
            self.assertEqual(status, 200)
            self.assertIsNone(view["taskId"])
            self.assertFalse(actions)
            return view

        self.assertEqual(visited, [])
        local_view = send("记住：样例本机信息")
        self.assertEqual(local_view["phase"], "done")
        self.assertEqual(visited, [])
        first = send("Hermes 样例问题一")
        self.assertEqual(first["detail"], "Hermes · 样例答复0")
        sid_a = gateway.session
        self.assertRegex(sid_a, r"^xukong-[0-9a-f]{32}$")

        second = send("Hermes 样例问题二")
        if bad_echo(sid_a) == [sid_a]:
            self.assertEqual(second["detail"], "Hermes · 样例答复1")
            self.assertEqual(gateway.session, sid_a)
        else:
            self.assertEqual(second["phase"], "error")
            self.assertIn("结果未知", second["detail"])
            self.assertNotIn("样例答复1", second["detail"])
            self.assertIsNone(gateway.session)
        self.assertEqual(len(visited), 2)

        third = send("Hermes 样例新问题")
        self.assertEqual(third["detail"], "Hermes · 样例答复2")
        sid_c = gateway.session
        if bad_echo(sid_a) != [sid_a]:
            self.assertRegex(sid_c, r"^xukong-[0-9a-f]{32}$")
            self.assertNotEqual(sid_c, sid_a)
        else:
            self.assertEqual(sid_c, sid_a)
        self.assertEqual(visited, [
            ("/v1/chat/completions", sid, {"model": "hermes-agent", "stream": False,
                                        "messages": [{"role": "user", "content": text}]})
            for sid, text in zip((sid_a, sid_a, sid_c), ("样例问题一", "样例问题二", "样例新问题"))
        ])

    def test_accepted_echo_preserves_conversation(self):
        self._run_echo(lambda sid: [sid])

    def test_other_valid_identifier_is_not_this_turn(self):
        self._run_echo(lambda sid: ["different-conversation"])

    def test_identical_duplicate_is_not_a_single_acknowledgment(self):
        self._run_echo(lambda sid: [sid, sid])

    def test_conflicting_duplicates_are_rejected(self):
        self._run_echo(lambda sid: [sid, "another-session"])

    def test_missing_echo_is_not_a_confirmation(self):
        self._run_echo(lambda sid: [])

    def test_malformed_echo_is_rejected(self):
        self._run_echo(lambda sid: ["invalid session"])
