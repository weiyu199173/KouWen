"""Actual Host HTTP + SQLite + Hermes adapter; a controlled local peer, not a real model."""
from contextlib import closing
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from queue import Queue
import socket
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event, Thread
import unittest
from unittest.mock import Mock

from desktop.assistant import Assistant
from desktop.assistant.hermes_gateway import HermesGateway
from desktop.host import Host, make_server
from desktop.voice.test_controller import wait

ANSWER = "算 6+7: 自称已替你完成，实际上仅是虚构文本"
FIXTURE_KEY = "synthetic-fixture-key"


class StalledReply:
    def __init__(self, *, truncated=False):
        self.truncated = truncated
        self.requested = Event()
        self.send_headers = Event()
        self.send_rest = Event()
        self.session = self.messages = None


class Peer(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        turn = self.server.script.get_nowait()
        self.server.seen.append(turn)
        turn.messages = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["messages"]
        turn.session = self.headers["X-Hermes-Session-Id"]
        turn.requested.set()
        if not turn.send_headers.wait(4):
            return
        body = json.dumps({"choices": [{"finish_reason": "stop", "message": {
            "role": "assistant", "content": ANSWER}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Hermes-Session-Id", turn.session)
        self.end_headers()
        self.wfile.write(body[:16])
        self.wfile.flush()
        if turn.send_rest.wait(4):
            self.wfile.write(body[16:-1] if turn.truncated else body[16:])


class HermesReviewTransport(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.profile = Assistant(root / "profile.sqlite")
        self.execute = Mock(side_effect=AssertionError("text must not execute"))
        self.profile_baseline = self.profile.path.read_bytes()

    def start(self, server):
        self.enterContext(server)
        worker = Thread(target=server.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
        worker.start()
        self.addCleanup(worker.join, 2)
        self.addCleanup(server.shutdown)
        return server

    def start_host(self, port):
        self.gateway = HermesGateway(FIXTURE_KEY, port)
        self.host = Host(self.profile, hermes=self.gateway,
                         executor=self.execute, draft_executor=self.execute)
        self.server = self.start(make_server(self.host))

    def start_peer(self):
        self.peer = self.start(ThreadingHTTPServer(("127.0.0.1", 0), Peer))
        self.peer.script, self.peer.seen = Queue(), []
        self.start_host(self.peer.server_port)

    def arm(self, *, truncated=False):
        turn = StalledReply(truncated=truncated)
        self.peer.script.put(turn)
        self.addCleanup(turn.send_headers.set)
        self.addCleanup(turn.send_rest.set)
        return turn

    def request(self, command=None):
        s = self.server
        with closing(http.client.HTTPConnection("127.0.0.1", s.server_port, timeout=2)) as client:
            h = {"X-Xukong-Key": s.token, "Origin": s.origin, "Content-Type": "application/json"}
            if command is None:
                client.request("GET", "/api/state", headers=h)
            else:
                client.request("POST", "/api/command", body=json.dumps(command), headers=h)
            reply = client.getresponse()
            return reply.status, json.load(reply)

    def text(self, value):
        return self.request({"kind": "text", "text": value})[0]

    def status(self):
        return self.request()[1]

    def expect(self, state, phase):
        wait(lambda: self.status()["phase"] == phase and self.status()["taskReview"]["hermes"] == state)
        view = self.status()
        self.assertEqual((view["phase"], view["taskReview"]["hermes"]), (phase, state))
        self.assertIsNone(view["taskId"])
        self.assertIsNone(view["receipt"])
        self.assertFalse(view["receiptCurrent"])
        self.assertNotIn(FIXTURE_KEY, str(view))
        self.assertNotIn(ANSWER, str(view["taskReview"]))
        return view

    def local_unchanged(self):
        self.assertEqual(self.profile.path.read_bytes(), self.profile_baseline)
        with closing(sqlite3.connect(self.profile.path.as_uri()+"?mode=ro", uri=True)) as db:
            self.assertEqual(db.execute("SELECT role,body FROM recent").fetchall(), [])
        self.execute.assert_not_called()

    def test_wait_headers_partial_body_unknown_then_explicit_fresh_request(self):
        self.start_peer()
        turn = self.arm(truncated=True)
        self.assertEqual(self.text("Hermes 核对虚构条目甲"), 200)
        self.assertTrue(turn.requested.wait(2))
        waiting = self.expect("waiting", "thinking")
        turn.send_headers.set()
        receiving = self.expect("receiving", "thinking")
        self.assertEqual(receiving["localReplyId"], waiting["localReplyId"])
        self.assertNotIn(ANSWER, str(receiving))
        self.assertEqual(self.text("Hermes 禁止并行的第二问"), 409)
        turn.send_rest.set()
        unknown = self.expect("delivery_unknown", "error")
        self.assertNotIn(ANSWER, str(unknown))
        self.assertIsNone(self.gateway.session)
        self.assertEqual(len(self.peer.seen), 1)
        self.assertEqual(self.text("你能做什么"), 200)
        self.expect("delivery_unknown", "done")
        next_turn = self.arm()
        self.assertEqual(self.text("Hermes 明确新交办乙"), 200)
        self.assertTrue(next_turn.requested.wait(2))
        self.expect("waiting", "thinking")
        self.assertNotEqual(next_turn.session, turn.session)
        self.assertEqual(next_turn.messages, [{"role": "user", "content": "明确新交办乙"}])
        next_turn.send_headers.set()
        next_turn.send_rest.set()
        completed = self.expect("text_only", "done")
        self.assertIn(ANSWER, completed["detail"])
        self.assertEqual(completed["replySource"], "hermes_text_reply")
        self.assertEqual(len(self.peer.seen), 2)
        self.local_unchanged()

    def test_withdrawal_wins_before_headers_and_during_partial_body(self):
        for before_headers in (True, False):
            with self.subTest(before_headers=before_headers):
                self.start_peer()
                turn = self.arm()
                self.assertEqual(self.text("Hermes 还未完成的虚构请求"), 200)
                self.assertTrue(turn.requested.wait(2))
                if not before_headers:
                    turn.send_headers.set()
                view = self.expect("waiting" if before_headers else "receiving", "thinking")
                self.assertEqual(self.request({"kind": "stop", "localReplyId": view["localReplyId"]})[0], 200)
                withdrawn = self.expect("withdrawn", "stopping")
                self.assertIsNone(withdrawn["localReplyId"])
                self.assertEqual(self.text("算 6+7"), 409)
                self.assertEqual(self.text("Hermes 另一个请求"), 409)
                turn.send_headers.set()
                turn.send_rest.set()
                settled = self.expect("withdrawn_ended", "done")
                self.assertNotIn(ANSWER, str(settled))
                self.assertIsNone(self.gateway.session)
                self.assertEqual(len(self.peer.seen), 1)
                self.assertEqual(self.request({"kind": "stop", "localReplyId": view["localReplyId"]})[0], 409)
                self.local_unchanged()

    def test_refusal_before_any_request_gets_a_distinct_no_delivery_state(self):
        with closing(socket.socket()) as reserved:
            reserved.bind(("127.0.0.1", 0))  # deliberately unavailable, no listening peer
            self.start_host(reserved.getsockname()[1])
            self.assertEqual(self.text("Hermes 此条未送达"), 200)
            nostart = self.expect("not_delivered", "error")
            self.assertIn("本次文字未发送", nostart["detail"])
            self.assertIsNone(self.gateway.session)
            self.local_unchanged()
