"""Exercise the real Host and local chat wire with two owned loopback servers."""
from contextlib import closing, contextmanager
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from queue import Queue
import sqlite3
import sys
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import monotonic, sleep
import unittest

from desktop.assistant import Assistant, ChatEndpoint
from desktop.host import Host, make_server

OLD, NEW, ANSWER = "请先拟虚构展签 A-031 的说明", "改成只拟虚构展签 B-062 的说明", "这是一条会迟到的测试建议"


class DelayedChat(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self.send_error(404)
            return
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        slot = self.server.slots.get_nowait()
        slot["messages"] = payload["messages"]
        slot["arrived"].set()
        if not slot["release"].wait(9):
            self.send_error(503)
            return
        body = json.dumps({"choices": [{"finish_reason": "stop",
                           "message": {"role": "assistant", "content": slot["answer"]}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        slot["sent"].set()


class MeasuredAssistant(Assistant):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.finished = Queue()
        self.hold_recent_insert = None

    @contextmanager
    def _db(self):
        with super()._db() as db:
            gate = getattr(self, "hold_recent_insert", None)
            if gate is not None:
                entered, release = gate

                def trace(sql):
                    if not entered.is_set() and sql.startswith("INSERT INTO recent"):
                        entered.set()
                        release.wait(5)  # fixture only: observe exactly after publication admission

                db.set_trace_callback(trace)
            yield db

    def handle(self, *args, **kwargs):
        try:
            return super().handle(*args, **kwargs)
        finally:
            self.finished.put(None)


def serve(server):
    thread = Thread(target=server.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
    thread.start()
    return thread


class Fixture:
    def __enter__(self):
        self.temp = TemporaryDirectory()
        self.path = Path(self.temp.name) / "profile.sqlite"
        self.slots = []
        self.model = ThreadingHTTPServer(("127.0.0.1", 0), DelayedChat)
        self.model.slots = Queue()
        self.model_worker = serve(self.model)
        self.endpoint = ChatEndpoint(f"http://127.0.0.1:{self.model.server_port}/v1/chat/completions", "fixture", timeout=7)
        self.app = MeasuredAssistant(self.path, local_model=self.endpoint)
        self.calls = []

        def never_execute(*args, **kwargs):
            self.calls.append("unexpected")
            raise AssertionError("text suggestions must not execute tools")

        self.never_execute = never_execute
        self.host = Host(self.app, executor=never_execute, draft_executor=never_execute)
        self.server = make_server(self.host)
        self.server_worker = serve(self.server)
        return self

    def __exit__(self, *_):
        for slot in self.slots:
            slot["release"].set()
        self.host.begin_shutdown()
        for server, worker in ((self.server, self.server_worker), (self.model, self.model_worker)):
            server.shutdown()
            worker.join(2)
            server.server_close()
        self.temp.cleanup()

    def reopen(self):
        self.host.begin_shutdown()
        self.app = MeasuredAssistant(self.path, local_model=self.endpoint)
        self.host = Host(self.app, executor=self.never_execute, draft_executor=self.never_execute)
        self.server.core = self.host

    def arm(self, answer=ANSWER):
        slot = {key: Event() for key in ("arrived", "release", "sent")}
        slot["answer"] = answer
        self.slots.append(slot)
        self.model.slots.put(slot)
        return slot

    def request(self, method, route, value=None):
        with closing(HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)) as conn:
            headers = {"X-Xukong-Key": self.server.token, "Origin": self.server.origin,
                       "Content-Type": "application/json"}
            conn.request(method, route, None if value is None else json.dumps(value).encode(), headers)
            result = conn.getresponse()
            return result.status, json.loads(result.read())

    def state(self):
        status, value = self.request("GET", "/api/state")
        if status != 200:
            raise AssertionError(status)
        return value

    def text(self, s):
        return self.request("POST", "/api/command", {"kind": "text", "text": s})[0]

    def stop(self, **binding):
        return self.request("POST", "/api/command", {"kind": "stop", **binding})[0]

    def wait_phase(self, *phases):
        due = monotonic() + 3
        while monotonic() < due:
            state = self.state()
            if state["phase"] in phases:
                return state
            sleep(.005)
        raise AssertionError("Host did not settle in " + repr(phases))

    def rows(self):
        with closing(sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True)) as db:
            return db.execute("SELECT role,body FROM recent ORDER BY id").fetchall()


def measure_baseline():
    report = {}
    for interruption in ("manual", "shutdown"):
        with Fixture() as f:
            old = f.arm()
            assert f.text(OLD) == 200
            assert old["arrived"].wait(3)
            stop_status = f.stop() if interruption == "manual" else None
            if interruption == "shutdown":
                f.host.begin_shutdown()
            old["release"].set()
            f.app.finished.get(timeout=3)
            state = f.wait_phase("done", "idle")
            report[interruption] = {
                "stop_http": stop_status, "reply_visible": state["detail"] == ANSWER,
                "present_after_profile_reopen": len(f.rows()) == 2,
                "executor_calls": list(f.calls),
            }
    print(json.dumps(report, ensure_ascii=False))


class LocalReplyStopTests(unittest.TestCase):
    def test_stop_then_correct_and_stale_request_cannot_cancel_the_new_reply(self):
        with Fixture() as f:
            old = f.arm()
            self.assertEqual(f.text(OLD), 200)
            self.assertTrue(old["arrived"].wait(3))
            a = f.state()["localReplyId"]
            self.assertRegex(a, r"^[a-f0-9]{24}$")
            self.assertEqual(f.stop(), 409)
            self.assertEqual(f.stop(localReplyId=a), 200)
            self.assertEqual(f.stop(localReplyId=a), 409)
            view = f.state()
            self.assertEqual((view["phase"], view["taskId"], view["receiptCurrent"]), ("stopping", None, False))
            self.assertIs(view["localReplyDraining"], True)
            self.assertIsNone(view["localReplyId"])
            self.assertEqual(f.text(NEW), 409)  # no overlapping provider calls while it drains
            old["release"].set()
            f.app.finished.get(timeout=3)
            after = f.wait_phase("done")
            self.assertEqual(after["replySource"], "local_chat_cancelled")
            self.assertNotIn(ANSWER, after["detail"])
            self.assertEqual(f.rows(), [])

            new_answer = "只拟 B-062。"
            fresh = f.arm(new_answer)
            self.assertEqual(f.text(NEW), 200)
            self.assertTrue(fresh["arrived"].wait(3))
            b = f.state()["localReplyId"]
            self.assertNotEqual(a, b)
            self.assertEqual(f.stop(localReplyId=a), 409)  # old tab/old request held A
            self.assertEqual(f.stop(localReplyId=b, taskId=b), 409)
            self.assertEqual(f.state()["localReplyId"], b)
            self.assertNotIn(OLD, repr(fresh["messages"]))
            fresh["release"].set()
            f.app.finished.get(timeout=3)
            done = f.wait_phase("done")
            self.assertEqual((done["detail"], done["replySource"]), (new_answer, "local_chat"))
            self.assertEqual(f.rows(), [("user", NEW), ("assistant", new_answer)])
            self.assertEqual(f.stop(localReplyId=b), 409)  # no claim to undo committed text
            self.assertEqual(f.calls, [])

    def test_host_shutdown_reopens_clean_history_and_old_reply_cannot_return(self):
        with Fixture() as f:
            old = f.arm()
            self.assertEqual(f.text(OLD), 200)
            self.assertTrue(old["arrived"].wait(3))
            a = f.state()["localReplyId"]
            old_app = f.app
            old_host = f.host
            f.reopen()  # the old provider response is still held; a fresh Host opens the SQLite profile
            self.assertEqual(f.state()["phase"], "idle")
            self.assertEqual(f.stop(localReplyId=a), 409)
            newest = f.arm("重开之后仅有 B-062。")
            self.assertEqual(f.text(NEW), 200)
            self.assertTrue(newest["arrived"].wait(3))
            b = f.state()["localReplyId"]

            old["release"].set()
            old_app.finished.get(timeout=3)
            self.assertEqual(f.state()["localReplyId"], b)
            self.assertNotIn(ANSWER, old_host.snapshot()["detail"])
            self.assertEqual(f.rows(), [])
            newest["release"].set()
            f.app.finished.get(timeout=3)
            self.assertEqual(f.wait_phase("done")["detail"], "重开之后仅有 B-062。")
            self.assertEqual(f.rows(), [("user", NEW), ("assistant", "重开之后仅有 B-062。")])
            self.assertEqual(f.calls, [])

    def test_stop_while_writer_slot_is_reserved_wins_before_reply_commit(self):
        with Fixture() as f:
            old = f.arm()
            self.assertEqual(f.text(OLD), 200)
            self.assertTrue(old["arrived"].wait(3))
            a = f.state()["localReplyId"]
            with closing(sqlite3.connect(f.path)) as db:
                db.execute("BEGIN IMMEDIATE")
                old["release"].set()
                self.assertTrue(old["sent"].wait(3))
                # Reply now competes for SQLite's writer slot, but Stop does not.
                self.assertEqual(f.stop(localReplyId=a), 200)
                self.assertEqual(f.state()["phase"], "stopping")
                db.rollback()
            f.app.finished.get(timeout=3)
            self.assertEqual(f.wait_phase("done")["replySource"], "local_chat_cancelled")
            self.assertEqual(f.rows(), [])
            self.assertEqual(f.calls, [])

    def test_stop_after_publication_admission_is_not_reported_as_accepted(self):
        with Fixture() as f:
            pending = f.arm()
            self.assertEqual(f.text(OLD), 200)
            self.assertTrue(pending["arrived"].wait(3))
            a = f.state()["localReplyId"]
            entered, release = Event(), Event()
            f.app.hold_recent_insert = (entered, release)
            pending["release"].set()
            try:
                self.assertTrue(entered.wait(3))
                self.assertEqual(f.rows(), [])  # none committed yet; admission is distinct
                self.assertIsNone(f.state()["localReplyId"])
                self.assertEqual(f.stop(localReplyId=a), 409)
            finally:
                release.set()
            f.app.finished.get(timeout=3)
            self.assertEqual(f.wait_phase("done")["detail"], ANSWER)
            self.assertEqual(f.rows(), [("user", OLD), ("assistant", ANSWER)])
            self.assertEqual(f.calls, [])

    def test_text_reply_token_cannot_affect_desktop_confirmation_or_literal_reminder(self):
        with Fixture() as f:
            self.assertEqual(f.text("算3+4"), 200)
            card = f.state()
            self.assertEqual(card["phase"], "awaiting_approval")
            self.assertIsNone(card["localReplyId"])
            enabled = []

            class DictationProbe:
                def revoke(self, **request):
                    enabled.append(request)

            f.host._dictation_panel = DictationProbe()
            self.assertEqual(f.stop(localReplyId=card["taskId"]), 409)
            self.assertEqual(enabled, [])
            self.assertEqual(f.state()["taskId"], card["taskId"])
            self.assertEqual(f.stop(taskId=card["taskId"]), 200)
            self.assertEqual(enabled, [{}])
            f.host._dictation_panel = None
            self.assertEqual(f.state()["receipt"]["status"], "not-started")
            self.assertEqual(f.text("十分钟后提醒我核对虚构展签 B-062"), 200)
            f.app.finished.get(timeout=3)
            self.assertIn("已设置", f.wait_phase("done")["detail"])
            self.assertEqual(f.calls, [])
            self.assertEqual(f.rows(), [])


def projection_samples():
    with Fixture() as f:
        old = f.arm()
        assert f.text(OLD) == 200 and old["arrived"].wait(3)
        first = f.state()
        assert f.stop(localReplyId=first["localReplyId"]) == 200
        draining = f.state()
        old["release"].set()
        f.app.finished.get(timeout=3)
        withdrawn = f.wait_phase("done")
        new = f.arm("仅返回 B-062 的文字建议。")
        assert f.text(NEW) == 200 and new["arrived"].wait(3)
        second = f.state()
        new["release"].set()
        f.app.finished.get(timeout=3)
        completed = f.wait_phase("done")
        print(json.dumps({"first": first, "draining": draining, "withdrawn": withdrawn,
                          "second": second, "completed": completed}, ensure_ascii=False))


if __name__ == "__main__":
    if sys.argv[1:] == ["--baseline"]:
        measure_baseline()
    elif sys.argv[1:] == ["--projection"]:
        projection_samples()
    else:
        unittest.main()
