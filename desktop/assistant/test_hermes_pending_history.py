"""Real Host HTTP, Hermes HTTP adapter and SQLite; delayed tool-free loopback peer."""
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event, Thread
import unittest
from unittest.mock import Mock, patch

from desktop.assistant import Assistant
from desktop.assistant.hermes_gateway import HermesGateway
from desktop.host import Host, make_server
from desktop.voice.test_controller import wait


class PendingHistory(unittest.TestCase):
    def start(self, server):
        self.enterContext(server)
        t = Thread(target=server.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
        t.start()
        self.addCleanup(t.join, 2)
        self.addCleanup(server.shutdown)
        return server

    def setUp(self):
        self.entered, self.release = Event(), Event()
        self.requests = []

        class Peer(BaseHTTPRequestHandler):
            def log_message(server, *_):
                pass

            def do_POST(server):
                self.requests.append(json.loads(server.rfile.read(int(server.headers["Content-Length"]))))
                self.entered.set()
                if not self.release.wait(6):
                    server.send_error(503)
                    return
                payload = {"choices": [{"finish_reason": "stop", "message": {
                    "role": "assistant", "content": "迟到的虚构远端答复"}}]}
                body = json.dumps(payload).encode()
                server.send_response(200)
                server.send_header("Content-Length", str(len(body)))
                server.send_header("X-Hermes-Session-Id", server.headers["X-Hermes-Session-Id"])
                server.end_headers()
                server.wfile.write(body)

        peer = self.start(ThreadingHTTPServer(("127.0.0.1", 0), Peer))
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.profile = Assistant(self.root / "first.sqlite")
        self.seed = [("user", "本地合成问题甲"), ("assistant", "仅保存在本机的合成答案乙")]
        with sqlite3.connect(self.profile.path) as db:
            db.executemany("INSERT INTO recent(role,body) VALUES(?,?)", self.seed)
        self.native = Mock(side_effect=AssertionError("read must not execute a tool"))
        self.host = Host(self.profile, hermes=HermesGateway("fixture", peer.server_port),
                         executor=self.native, draft_executor=self.native)
        self.server = self.start(make_server(self.host))
        self.addCleanup(self.release.set)

    def call(self, data=None, token=None):
        c = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        h = {"X-Xukong-Key": token or self.server.token, "Origin": self.server.origin,
             "Content-Type": "application/json"}
        try:
            if data is None:
                c.request("GET", "/api/state", headers=h)
            else:
                c.request("POST", "/api/command", data if isinstance(data,bytes) else json.dumps(data), h)
            r = c.getresponse()
            return r.status, json.loads(r.read())
        finally:
            c.close()

    def withdraw(self):
        self.assertEqual(self.call({"kind":"text","text":"Hermes 虚构远端问题"})[0], 200)
        self.assertTrue(self.entered.wait(2))
        state = self.call()[1]
        self.assertNotIn("withdrawnHistoryId", state)
        query = {"kind":"read_withdrawn_history","replyId":state["localReplyId"]}
        self.assertEqual(self.call(query), (409, {"ok":False}))
        self.assertEqual(self.call({"kind":"stop","localReplyId":query["replyId"]})[0], 200)
        return query

    def test_read_during_remote_wait_is_private_and_opens_no_other_command(self):
        query = self.withdraw()
        state = self.call()[1]
        self.assertEqual((state["phase"],state["taskReview"]["hermes"],state["withdrawnHistoryId"]),
                         ("stopping","withdrawn",query["replyId"]))
        for invalid in (dict(query,replyId="0"*24),dict(query,text="多余"),dict(query,replyId=False)):
            self.assertEqual(self.call(invalid), (409, {"ok":False}))
        self.assertEqual(self.call(query,token="wrong")[0], 404)
        self.assertEqual(self.call(b'{"kind":"read_withdrawn_history","replyId":"x","replyId":"y"}')[0], 400)
        for text in ("Hermes 第二笔","算 4+5","记住：错误分支"):
            self.assertEqual(self.call({"kind":"text","text":text})[0], 409)
        disk = self.profile.path.read_bytes()
        status, receipt = self.call(query)
        self.assertEqual(status, 200)
        self.assertIn(self.seed[1][1], receipt["history"])
        self.assertEqual(self.call()[1], state)
        self.assertNotIn(self.seed[1][1], str(state))
        self.assertEqual(self.profile.path.read_bytes(), disk)
        self.release.set()
        wait(lambda: self.call()[1]["phase"] == "done")
        self.assertEqual(self.call(query), (409, {"ok":False}))
        self.assertNotIn("withdrawnHistoryId", self.call()[1])
        self.assertNotIn("迟到的虚构远端答复", self.call()[1]["detail"])
        self.assertEqual(len(self.requests), 1)
        self.assertEqual(self.requests[0]["messages"], [{"role":"user","content":"虚构远端问题"}])
        self.native.assert_not_called()

    def test_changed_profile_not_read_under_old_turn(self):
        query = self.withdraw()
        self.host.assistant = Assistant(self.root / "second.sqlite")
        self.assertNotIn("withdrawnHistoryId", self.call()[1])
        self.assertEqual(self.call(query), (409, {"ok":False}))

    def test_local_read_finishing_after_hermes_response_is_discarded(self):
        query = self.withdraw()
        entered, proceed = Event(), Event()
        original = self.profile._recent_dialogue_reply
        def delayed(path):
            result = original(path)
            entered.set()
            proceed.wait(3)
            return result
        results = []
        with patch.object(self.profile, "_recent_dialogue_reply", delayed):
            t = Thread(target=lambda: results.append(self.call(query)))
            t.start()
            try:
                self.assertTrue(entered.wait(1))
                self.release.set()
                wait(lambda: self.call()[1]["phase"] == "done")
            finally:
                proceed.set()
                t.join(3)
        self.assertEqual(results, [(409, {"ok":False})])
        self.native.assert_not_called()
