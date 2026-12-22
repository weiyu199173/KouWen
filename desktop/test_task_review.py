"""Actual Host, SQLite profile and local HTTP. External and native effects are doubles."""

import http.client
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import monotonic, sleep
import unittest
from unittest.mock import ANY, Mock, patch

from desktop.assistant import Assistant
from desktop.host import Host, make_server
from desktop.task_review import project_task_review


def wait_for(predicate):
    limit = monotonic() + 2
    while not predicate():
        if monotonic() >= limit:
            raise AssertionError("Host result did not settle")
        sleep(.005)


def notice(host):
    return host.snapshot()["taskReview"]


class TaskReviewTest(unittest.TestCase):
    def setUp(self):
        self.tmp = self.enterContext(TemporaryDirectory())
        self.profile = Assistant(Path(self.tmp) / "main.sqlite3")

    def test_actual_local_http_reads_pending_without_replacing_approval_or_affecting_profile(self):
        native = Mock(side_effect=AssertionError("read must not invoke a system tool"))
        host = Host(self.profile, executor=native, draft_executor=native, enable_draft=True, timeline=True)
        self.assertEqual(notice(host)["receipt"], "none")
        prompt = "在系统编辑器写未保存草稿：我的虚构秘密"
        self.assertTrue(host.command({"kind": "text", "text": prompt}))
        pending = host.snapshot()
        disk = self.profile.path.read_bytes()
        rev = host._revision
        with make_server(host) as server:
            thread = Thread(target=server.serve_forever, kwargs={"poll_interval": .01})
            thread.start()

            def get(route, token):
                conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=2)
                try:
                    conn.request("GET", route, headers={"X-Xukong-Key": token})
                    r = conn.getresponse()
                    return r.status, r.getheader("Cache-Control"), r.read()
                finally:
                    conn.close()

            try:
                denied, _, raw = get("/api/state", "wrong-session")
                self.assertEqual(denied, 404)
                self.assertNotIn(b"taskReview", raw)
                for _ in range(3):
                    rc, cache, body = get("/api/state", server.token)
                    self.assertEqual((rc, cache), (200, "no-store"))
                    state = json.loads(body)
                    review = state["taskReview"]
                    self.assertEqual(review, dict(schema=1, local="awaiting_approval",
                                                 operation="editor_draft", step=None,
                                                 receipt="none", hermes="disabled"))
                    self.assertEqual(state["taskId"], pending["taskId"])
                    self.assertNotIn("虚构秘密", str(review))
                rc, _, asset = get("/task-review.js", "")
                self.assertEqual(rc, 200)
                self.assertIn(b"XukongTaskReview", asset)
            finally:
                server.shutdown()
                thread.join()
        self.assertEqual(host._revision, rev)
        self.assertEqual(self.profile.path.read_bytes(), disk)
        self.assertTrue(host.stop(pending["taskId"]))
        self.assertEqual(notice(host)["receipt"], "not-started")
        self.assertFalse(host.approve(pending["taskId"]))
        native.assert_not_called()

    def test_readback_stage_is_not_a_result_and_stop_request_is_not_a_stop_receipt(self):
        entered, release = Event(), Event()
        calls = []

        def executor(*args, approved, cancelled, on_event):
            self.assertTrue(approved)
            calls.append(args)
            on_event({"stage": "readback"})
            entered.set()
            if not release.wait(3):
                raise AssertionError("test did not release blocked executor")
            # Late callbacks are not allowed to act as end evidence.
            on_event({"stage": "readback"})
            return {"status": "unverified"}

        host = Host(self.profile, executor=executor, timeline=True)
        self.assertTrue(host.command({"kind": "text", "text": "算 4+5"}))
        try:
            task = host.snapshot()["taskId"]
            self.assertTrue(host.approve(task))
            self.assertTrue(entered.wait(2))
            review = notice(host)
            self.assertEqual((review["local"], review["step"], review["receipt"]),
                             ("acting", "readback", "none"))
            self.assertTrue(host.stop(task))
            review = notice(host)
            self.assertEqual((review["local"], review["step"], review["receipt"]),
                             ("stopping", None, "none"))
            release.set()
            wait_for(lambda: host.snapshot()["phase"] == "error")
            review = notice(host)
            self.assertEqual((review["local"], review["step"], review["receipt"]),
                             ("none", None, "unknown"))
            self.assertEqual(len(calls), 1)
            self.assertFalse(host.approve(task))
        finally:
            release.set()
            if host._worker:
                host._worker.join(3)

    def test_new_task_cannot_inherit_the_last_review_step_and_profiles_remain_separate(self):
        hold, entered = Event(), Event()

        def executor(a, _op, b, *, approved, cancelled, on_event):
            if a == 4:
                on_event({"stage": "readback"})
                return {"status": "verified", "evidence": "native-calculator-display", "result": a + b}
            entered.set()
            hold.wait(3)
            return {"status": "unverified"}

        host = Host(self.profile, executor=executor, timeline=True)
        self.assertTrue(host.command({"kind": "text", "text": "算 4+5"}))
        self.assertTrue(host.approve(host.snapshot()["taskId"]))
        wait_for(lambda: host.snapshot()["phase"] == "done")
        self.assertEqual(notice(host)["receipt"], "verified")
        self.assertTrue(host.command({"kind": "text", "text": "你能做什么"}))
        self.assertFalse(host.snapshot()["receiptCurrent"])
        self.assertEqual(notice(host)["receipt"], "verified")
        # Another running Host does not share model memory, tasks or receipts.
        other = Host(Assistant(Path(self.tmp) / "other.sqlite3"), executor=executor, timeline=True)
        self.assertEqual(notice(other)["receipt"], "none")
        self.assertTrue(host.command({"kind": "text", "text": "算 1+5"}))
        host.timeline.record(host._revision - 1, "executor", "readback")
        task = host.snapshot()["taskId"]
        try:
            self.assertTrue(host.approve(task))
            self.assertTrue(entered.wait(2))
            self.assertEqual((notice(host)["step"], notice(host)["receipt"]), (None, "none"))
            self.assertEqual(notice(other)["local"], "none")
        finally:
            hold.set()
            if host._worker:
                host._worker.join(3)

    def test_hermes_withdrawal_reports_only_local_wait_and_never_adds_a_request(self):
        release, started = Event(), Event()
        gateway = Mock(session=None)

        def fake(prompt, session, *, before_send, on_response_headers):
            self.assertEqual((prompt, session), ("合成问题", None))
            self.assertTrue(before_send())
            started.set()
            release.wait(3)
            return "合成答复", "private-fixture-session"

        gateway.ask.side_effect = fake
        host = Host(self.profile, hermes=gateway)
        self.assertEqual(notice(host)["hermes"], "not_waiting")
        gateway.ask.assert_not_called()
        try:
            self.assertTrue(host.command({"kind": "text", "text": "Hermes 合成问题"}))
            self.assertTrue(started.wait(2))
            waiting = host.snapshot()
            self.assertEqual(waiting["taskReview"]["hermes"], "waiting")
            self.assertTrue(host.command({"kind": "stop", "localReplyId": waiting["localReplyId"]}))
            self.assertEqual(notice(host)["hermes"], "withdrawn")
            self.assertEqual(notice(host)["receipt"], "none")
        finally:
            release.set()
        wait_for(lambda: notice(host)["hermes"] == "withdrawn_ended")
        self.assertNotIn("private-fixture-session", str(notice(host)))
        state = host.snapshot()
        self.assertNotIn("合成答复", state["detail"])
        self.assertEqual(state["replySource"], "hermes_reply_withdrawn")
        self.assertFalse(state["receiptCurrent"])
        self.assertIsNone(state["taskId"])
        self.assertIsNone(gateway.session)
        gateway.ask.assert_called_once_with("合成问题", None, before_send=ANY, on_response_headers=ANY)

    def test_hermes_text_is_separate_from_an_older_verified_local_result(self):
        executor = Mock(return_value={"status": "verified", "evidence": "native-calculator-display", "result": 9})
        gateway = Mock(session="synthetic-thread-a")
        gateway.ask.return_value = ("模型声称操作已完成 666", "synthetic-thread-a")
        host = Host(self.profile, hermes=gateway, executor=executor, timeline=True)
        self.assertTrue(host.command({"kind": "text", "text": "算 4+5"}))
        self.assertTrue(host.approve(host.snapshot()["taskId"]))
        wait_for(lambda: host.snapshot()["phase"] == "done")
        original = host.snapshot()["receipt"]
        self.assertEqual(original["status"], "verified")
        self.assertTrue(host.command({"kind": "text", "text": "Hermes 合成问题"}))
        wait_for(lambda: host.snapshot()["phase"] == "done")
        status = host.snapshot()
        self.assertEqual(status["replySource"], "hermes_text_reply")
        self.assertIn("模型声称操作已完成 666", status["detail"])
        self.assertIsNone(status["taskId"])
        self.assertEqual(status["receipt"], original)
        self.assertFalse(status["receiptCurrent"])
        self.assertEqual(status["taskReview"]["hermes"], "text_only")
        executor.assert_called_once()
        gateway.ask.assert_called_once_with("合成问题", "synthetic-thread-a", before_send=ANY, on_response_headers=ANY)
        self.assertTrue(host.command({"kind": "text", "text": "你能做什么"}))
        self.assertIsNone(host.snapshot()["replySource"])
        gateway.ask.assert_called_once()

    def test_persistence_refusal_never_starts_and_is_not_a_cancellation(self):
        native = Mock(side_effect=AssertionError("operation cannot start without a result marker"))
        host = Host(self.profile, executor=native, timeline=True)
        self.assertTrue(host.command({"kind": "text", "text": "算 4+5"}))
        task_id = host.snapshot()["taskId"]
        with patch.object(self.profile, "begin_result_attempt",
                          side_effect=sqlite3.OperationalError("synthetic storage failure")):
            self.assertTrue(host.approve(task_id))
            wait_for(lambda: host.snapshot()["phase"] == "error")
        state = host.snapshot()
        self.assertEqual(state["receipt"], {"taskId": task_id, "status": "not-started"})
        self.assertEqual((state["taskReview"]["local"], state["taskReview"]["receipt"]),
                         ("none", "not-started"))
        self.assertIn("无法记录操作状态", state["detail"])
        self.assertNotIn("取消", state["detail"])
        self.assertIn("start_failed", [row["kind"] for row in host.timeline.snapshot()["events"]])
        native.assert_not_called()

    def test_terminal_vocabulary_fails_closed_without_matching_evidence(self):
        def status(receipt):
            return project_task_review("done", None, receipt, None, hermes_enabled=False,
                                       hermes_request_state="not_waiting")["receipt"]

        self.assertEqual(status({"status": "verified", "taskKind": "editor_draft",
                                 "evidence": "native-calculator-display"}), "unknown")
        self.assertEqual(status({"status": "verified", "taskKind": "editor_draft"}), "unknown")
        self.assertEqual(status({"status": "stopped", "stopConfirmed": False}), "unknown")
        self.assertEqual(status({"status": "stopped", "stopConfirmed": True}), "stopped")
        self.assertEqual(status({"status": "unavailable"}), "unavailable")
