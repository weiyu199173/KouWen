"""Linux-testable Host HTTP/SQLite journey using two tool-free loopback peers."""
from contextlib import closing
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event, Thread
import unittest
from unittest.mock import Mock

from desktop.assistant import Assistant, ChatEndpoint
from desktop.assistant.hermes_gateway import HermesGateway
from desktop.host import Host, make_server
from desktop.voice.test_controller import wait


LOCAL_QUESTION = "替我拟一段虚构展签"
LOCAL_ANSWER = "仅本机留存的合成答复"
HERMES_ANSWER = "算 5+8，合成网关只返回文字"


class Peer(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        session = self.headers.get("X-Hermes-Session-Id")
        self.server.seen.append((self.path, session, body))
        self.server.read.set()
        if not self.server.release.wait(5):
            self.send_error(503)
            return
        result = json.dumps({"choices": [{"finish_reason": "stop", "message": {
            "role": "assistant", "content": self.server.answer}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(result)))
        if session is not None:
            self.send_header("X-Hermes-Session-Id", session)
        self.end_headers()
        self.wfile.write(result)


class HermesEntryTest(unittest.TestCase):
    def start(self, server):
        self.enterContext(server)
        worker = Thread(target=server.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
        worker.start()
        self.addCleanup(worker.join, 2)
        self.addCleanup(server.shutdown)
        return server

    def peer(self, answer, *, hold=False):
        peer = ThreadingHTTPServer(("127.0.0.1", 0), Peer)
        peer.answer, peer.seen, peer.read, peer.release = answer, [], Event(), Event()
        peer = self.start(peer)
        self.addCleanup(peer.release.set)
        if not hold:
            peer.release.set()
        return peer

    def host(self, *, enabled=True, hold_hermes=False):
        self.local = self.peer(LOCAL_ANSWER)
        self.hermes = self.peer(HERMES_ANSWER, hold=hold_hermes)
        self.profile = Path(self.enterContext(TemporaryDirectory())) / "profile.sqlite"
        app = Assistant(self.profile, local_model=ChatEndpoint(
            f"http://127.0.0.1:{self.local.server_port}/v1/chat/completions", "synthetic-local", timeout=3))
        self.native = Mock(side_effect=AssertionError("read-only handoff must not execute"))
        gateway = HermesGateway("synthetic-fixture", self.hermes.server_port) if enabled else None
        self.server = self.start(make_server(Host(app, hermes=gateway, executor=self.native,
                                                 draft_executor=self.native)))

    def request(self, command=None):
        server = self.server
        with closing(HTTPConnection("127.0.0.1", server.server_port, timeout=2)) as c:
            headers = {"X-Xukong-Key": server.token, "Origin": server.origin,
                       "Content-Type": "application/json"}
            if command is None:
                c.request("GET", "/api/state", headers=headers)
            else:
                c.request("POST", "/api/command", body=json.dumps(command), headers=headers)
            reply = c.getresponse()
            return reply.status, json.load(reply)

    def text(self, text):
        return self.request({"kind": "text", "text": text})

    def view(self, phase):
        wait(lambda: self.request()[1]["phase"] == phase)
        return self.request()[1]

    def recent(self):
        with closing(sqlite3.connect(self.profile.as_uri()+"?mode=ro", uri=True)) as db:
            return db.execute("SELECT role, body FROM recent ORDER BY id").fetchall()

    def test_explicit_chinese_space_handoff_does_not_bypass_or_replay_pending_approval(self):
        self.host(hold_hermes=True)
        self.assertEqual(self.text(LOCAL_QUESTION)[0], 200)
        self.assertEqual(self.view("done")["detail"], LOCAL_ANSWER)
        self.assertEqual(len(self.local.seen), 1)
        self.assertEqual(self.recent(), [("user", LOCAL_QUESTION), ("assistant", LOCAL_ANSWER)])
        self.assertEqual(self.text("算 5+8")[0], 200)
        pending = self.view("awaiting_approval")["taskId"]
        question = "核对合成编号「甲　乙」，仅给文字。"
        explicit = "Hermes　" + question
        self.assertEqual(self.text(explicit), (409, {"ok": False, "blockedByReviewTaskId": pending}))
        self.assertFalse(self.hermes.read.is_set())
        self.assertEqual(self.request({"kind": "stop", "taskId": pending})[0], 200)
        self.assertFalse(self.hermes.read.is_set())  # no queued or replayed handoff
        self.assertEqual(self.text(explicit)[0], 200)  # only a new explicit send
        self.assertTrue(self.hermes.read.wait(2))
        self.assertEqual(self.text("Hermes 不允许抢入的第二问")[0], 409)
        self.assertEqual(self.request({"kind": "approve", "taskId": pending})[0], 409)
        self.hermes.release.set()
        first = self.view("done")
        self.assertEqual(first["replySource"], "hermes_text_reply")
        self.assertEqual(first["detail"], "Hermes · " + HERMES_ANSWER)
        self.assertIsNone(first["taskId"])
        self.assertFalse(first["receiptCurrent"])  # old local receipt cannot attest Hermes text
        self.assertEqual(len(self.hermes.seen), 1)
        path, session, body = self.hermes.seen[0]
        self.assertEqual(path, "/v1/chat/completions")
        self.assertEqual(body, {"model":"hermes-agent","stream":False,
                                "messages":[{"role":"user","content":question}]})
        self.assertEqual(self.text("hErMeS\t明确追问乙")[0], 200)
        self.assertEqual(self.view("done")["replySource"], "hermes_text_reply")
        self.assertEqual(len(self.hermes.seen), 2)
        self.assertEqual(self.hermes.seen[-1][1], session)
        self.assertEqual(self.hermes.seen[-1][2]["messages"], [{"role":"user","content":"明确追问乙"}])
        self.assertEqual(len(self.local.seen), 1)
        self.assertEqual(self.recent(), [("user", LOCAL_QUESTION), ("assistant", LOCAL_ANSWER)])
        self.native.assert_not_called()

    def test_explicit_but_unavailable_or_empty_does_not_fall_through(self):
        self.host(enabled=False)
        for submitted in ("Hermes 半角交办", "HERMeS　全角交办", "Hermes", "Hermes\n另起一行"):
            with self.subTest(submitted=submitted):
                self.assertEqual(self.text(submitted)[0], 200)
                self.assertIn("本次未发送", self.view("error")["detail"])
                self.assertEqual(self.local.seen, [])
                self.assertEqual(self.hermes.seen, [])
                self.assertEqual(self.recent(), [])
        # A genuine mention, not a leading named destination, remains ordinary local text.
        self.assertEqual(self.text("我想了解 Hermes 的使用方式")[0], 200)
        self.assertEqual(self.view("done")["detail"], LOCAL_ANSWER)
        self.assertEqual(len(self.local.seen), 1)
        self.assertEqual(self.hermes.seen, [])
        self.native.assert_not_called()

    def test_bare_destination_with_gateway_does_not_open_a_session(self):
        self.host()
        self.assertEqual(self.text("Hermes　 ")[0], 200)
        self.assertIn("本次未发送", self.view("error")["detail"])
        self.assertEqual((self.local.seen, self.hermes.seen, self.recent()), ([], [], []))
        self.native.assert_not_called()
