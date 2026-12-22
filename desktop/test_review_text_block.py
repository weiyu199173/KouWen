"""Actual local HTTP + Host using synthetic messages; no device or provider."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener
import json
import sys
import unittest

from desktop.assistant import Assistant
from desktop.host import Host, MockTextFixture, make_server

FIELD = "blockedByReviewTaskId"

@contextmanager
def client(host):
    with make_server(host) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        opener = build_opener(ProxyHandler({}))
        def submit(data):
            req = Request(server.origin + "/api/command", json.dumps(data,ensure_ascii=False).encode(),
                {"X-Xukong-Key":server.token,"Origin":server.origin,"Content-Type":"application/json"})
            try:
                with opener.open(req, timeout=2) as reply:
                    return reply.status, json.load(reply)
            except HTTPError as reply:
                with reply:
                    return reply.code, json.load(reply)
        try:
            yield submit
        finally:
            server.shutdown()
            worker.join(3)

def fixtures(host, submit):
    ok, a = submit({"kind":"text","text":"算 3+4"})
    if ok != 200 or not a.get("reviewTaskId"):
        raise AssertionError("expected a pending fixture")
    b = {"kind":"text","text":"你能做什么"}
    status, body = submit(b)
    return {"taskId":a["reviewTaskId"], "status":status, "receipt":body}

class ReviewBlockTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.assistant = Assistant(Path(temp.name) / "profile.sqlite3")

    def test_local_review_only_blocks_ordinary_text_without_auto_cancellation(self):
        host=Host(self.assistant, executor=lambda *_,**__:self.fail("no device"))
        with client(host) as submit:
            got = fixtures(host, submit)
            tid = got["taskId"]
            self.assertEqual((got["status"],got["receipt"]), (409,{"ok":False,FIELD:tid}))
            self.assertEqual((host.snapshot()["phase"],host.snapshot()["taskId"]),("awaiting_approval",tid))
            self.assertEqual(submit({"kind":"deny","taskId":tid}),(200,{"ok":True}))
            self.assertEqual(submit({"kind":"text","text":"你能做什么"}),(200,{"ok":True}))
            self.assertIsNone(host.snapshot()["taskId"])

    def test_bad_input_never_gets_review_reason(self):
        host=Host(self.assistant)
        with client(host) as submit:
            self.assertEqual(submit({"kind":"text","text":"算 3+4"})[0],200)
            for value in (None," ","字"*2001):
                self.assertEqual(submit({"kind":"text","text":value}),(409,{"ok":False}))

    def test_external_approval_never_gets_local_task_reason(self):
        host=Host(self.assistant,external_mock=MockTextFixture(lambda _:self.fail("must not confirm mock")))
        with client(host) as submit:
            self.assertEqual(submit({"kind":"external_request","text":"虚构文本"}),(200,{"ok":True}))
            self.assertEqual(submit({"kind":"text","text":"你能做什么"}),(409,{"ok":False}))
            self.assertIsNone(host.snapshot()["taskId"])

    def test_executing_stopping_and_closing_are_not_review(self):
        entered, release = Event(), Event()
        def executor(*_, **__):
            entered.set()
            release.wait(2)
            return {"status":"stopped"}
        host=Host(self.assistant,executor=executor)
        b={"kind":"text","text":"你能做什么"}
        with client(host) as submit:
            tid=submit({"kind":"text","text":"算 3+4"})[1]["reviewTaskId"]
            try:
                self.assertTrue(host.approve(tid))
                self.assertTrue(entered.wait(1))
                self.assertEqual(submit(b),(409,{"ok":False}))
                self.assertTrue(host.stop(tid))
                self.assertEqual(host.snapshot()["phase"],"stopping")
                self.assertEqual(submit(b),(409,{"ok":False}))
                host.begin_shutdown()
                self.assertEqual(submit(b),(409,{"ok":False}))
            finally:
                release.set()
                if host._worker:
                    host._worker.join(2)


if __name__ == "__main__":
    if sys.argv[1:] == ["--fixture"]:
        with TemporaryDirectory() as temp:
            host=Host(Assistant(Path(temp)/"profile.sqlite3"))
            with client(host) as submit:
                print(json.dumps(fixtures(host, submit)))
    else:
        unittest.main()
