"""Deterministic order at the actual loopback transport, without live Hermes/tools."""
from contextlib import closing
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

TEXT = "不能误送的合成文本"
REPLY = "迟到的合成答复"
REMINDER = "复核虚构编号 F-09"


class Peer(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.received.append(body["messages"])
        self.server.posted.set()
        data = json.dumps({"choices": [{"finish_reason": "stop",
            "message": {"role": "assistant", "content": REPLY}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Hermes-Session-Id", self.headers["X-Hermes-Session-Id"])
        self.end_headers()
        self.wfile.write(data)


class SendFence(unittest.TestCase):
    def start(self, server):
        self.enterContext(server)
        t = Thread(target=server.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
        t.start()
        self.addCleanup(t.join, 2)
        self.addCleanup(server.shutdown)
        return server

    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "fixture.sqlite"
        peer = self.start(ThreadingHTTPServer(("127.0.0.1", 0), Peer))
        peer.received, peer.posted = [], Event()
        self.peer, self.profile = peer, Assistant(self.path)
        self.os_execution = Mock(side_effect=AssertionError("argument or result must not invoke a native tool"))
        self.host = Host(self.profile, hermes=HermesGateway("only-fixture", peer.server_port),
                         executor=self.os_execution, draft_executor=self.os_execution)
        self.server = self.start(make_server(self.host))

    def call(self, payload=None):
        s = self.server
        with closing(http.client.HTTPConnection("127.0.0.1", s.server_port, timeout=2)) as client:
            h = {"Origin": s.origin, "X-Xukong-Key": s.token, "Content-Type": "application/json"}
            if payload is None:
                client.request("GET", "/api/state", headers=h)
            else:
                client.request("POST", "/api/command", json.dumps(payload), h)
            r = client.getresponse()
            return r.status, json.load(r)

    def text(self, text):
        return self.call({"kind":"text", "text":text})[0]

    def status(self):
        return self.call()[1]

    def stage(self, clear, entered, *, method):
        original = getattr(http.client.HTTPConnection, method)
        def hooked(conn, *args, **kwargs):
            if conn.port == self.peer.server_port:
                # Hold the single live adapter before connection or after admission,
                # never replace socket I/O or gate the independent Host connection.
                entered.set()
                if not clear.wait(3):
                    raise TimeoutError("test gate")
            return original(conn, *args, **kwargs)
        return patch.object(http.client.HTTPConnection, method, hooked)

    def query_profile(self):
        with closing(sqlite3.connect(self.path.as_uri()+"?mode=ro", uri=True)) as db:
            return db.execute("SELECT role,body FROM recent").fetchall(), db.execute(
                "SELECT body FROM reminders ORDER BY id").fetchall()

    def test_stop_before_request_admission_sends_no_text_and_does_not_block_later_local_reminder(self):
        clear, entered = Event(), Event()
        with self.stage(clear, entered, method="connect"):
            try:
                self.assertEqual(self.text("Hermes "+TEXT), 200)
                self.assertTrue(entered.wait(2))
                key = self.status()["localReplyId"]
                self.assertEqual(self.call({"kind":"stop","localReplyId":key})[0], 200)
                self.assertIn("发送前撤回", self.status()["detail"])
                self.assertEqual(self.text("Hermes 并行不允"), 409)
            finally:
                clear.set()
            wait(lambda: self.status()["phase"] == "done")
        self.assertIn("文字未发送", self.status()["detail"])
        self.assertEqual(self.peer.received, [])
        self.assertEqual(self.query_profile(), ([], []))
        self.assertEqual(self.text("十分钟后提醒我"+REMINDER), 200)
        wait(lambda: self.status()["phase"] == "done")
        self.assertIn("已设置",self.status()["detail"])
        self.assertEqual(self.call({"kind":"stop","localReplyId":key})[0], 409)
        self.assertEqual(self.query_profile(), ([], [(REMINDER,)]))
        self.assertEqual(self.peer.received, [])
        self.os_execution.assert_not_called()

    def test_stop_after_admission_does_not_report_unsent_or_publish_late_response(self):
        clear, entered = Event(), Event()
        with self.stage(clear, entered, method="request"):
            try:
                self.assertEqual(self.text("Hermes "+TEXT), 200)
                self.assertTrue(entered.wait(2))
                key = self.status()["localReplyId"]
                self.assertEqual(self.call({"kind":"stop","localReplyId":key})[0], 200)
                self.assertIn("可能仍", self.status()["detail"])
                self.assertNotIn("未发送", self.status()["detail"])
            finally:
                clear.set()
            self.assertTrue(self.peer.posted.wait(2))
            wait(lambda: self.status()["phase"] == "done")
        self.assertNotIn(REPLY, self.status()["detail"])
        self.assertNotIn("未发送", self.status()["detail"])
        self.assertEqual(self.peer.received, [[{"role":"user","content":TEXT}]])
        self.assertEqual(self.query_profile(), ([], []))
        self.os_execution.assert_not_called()

    def test_closing_fences_admission_against_a_reopened_profile(self):
        clear, entered = Event(), Event()
        with self.stage(clear, entered, method="connect"):
            old = self.host
            try:
                self.assertEqual(self.text("Hermes "+TEXT), 200)
                self.assertTrue(entered.wait(2))
                old.begin_shutdown()
                self.server.core = Host(Assistant(self.path), executor=self.os_execution,
                                        draft_executor=self.os_execution)
                self.assertEqual(self.text("十分钟后提醒我"+REMINDER), 200)
                wait(lambda: self.status()["phase"] == "done")
            finally:
                clear.set()
            wait(lambda: old._local_reply is None)
        self.assertEqual(self.peer.received, [])
        self.assertIn("已设置",self.status()["detail"])
        self.assertEqual(self.query_profile(), ([], [(REMINDER,)]))
        self.os_execution.assert_not_called()
