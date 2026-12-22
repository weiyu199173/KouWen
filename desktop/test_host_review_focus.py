"""A DOM focus receipt names only the task from that exact HTTP submission."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from desktop.assistant import Assistant
from desktop.host import Host, make_server


class ReviewFocusHTTPTest(unittest.TestCase):
    def test_out_of_order_help_response_does_not_pick_up_other_window_task(self):
        processed, release = Event(), Event()
        execute = Mock(side_effect=AssertionError("review receipt must not execute"))
        with TemporaryDirectory() as temp, make_server(Host(Assistant(Path(temp)/"fake.sqlite3"),
                                                          executor=execute)) as server:
            host = server.core
            command = host.command
            seen = {}

            def gated(payload):
                accepted = command(payload)
                if payload.get("text") == "功能说明":
                    seen["help"] = accepted
                    processed.set()
                    if not release.wait(4):
                        raise RuntimeError("fixture didn't release help")
                return accepted

            def post(**payload):
                body = json.dumps(payload).encode()
                req = Request(server.origin+"/api/command", data=body, headers={
                    "X-Xukong-Key": server.token, "Origin": server.origin, "Content-Type": "application/json"})
                try:
                    with urlopen(req, timeout=7) as response:
                        return response.status, json.load(response)
                except HTTPError as exc:
                    with exc:
                        return exc.code, json.load(exc)

            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with patch.object(host, "command", side_effect=gated), ThreadPoolExecutor(max_workers=2) as workers:
                    help_reply = workers.submit(post, kind="text", text="功能说明", reviewTaskId="a"*24)
                    try:
                        self.assertTrue(processed.wait(3))
                        self.assertIs(seen["help"], True)
                        self.assertIsNone(host.snapshot()["taskId"])
                        status, review = post(kind="text", text="计算器算 37*24", reviewTaskId="b"*24)
                        task = host.snapshot()["taskId"]
                        self.assertRegex(task, "^[a-f0-9]{24}$")
                        self.assertEqual((status, review), (200, {"ok":True, "reviewTaskId":task}))
                        self.assertEqual(host.snapshot()["phase"], "awaiting_approval")
                        self.assertEqual(post(kind="text", text="计算器算 12*7"), (409, {"ok":False, "blockedByReviewTaskId":task}))
                        execute.assert_not_called()
                    finally:
                        release.set()
                    self.assertEqual(help_reply.result(timeout=5), (200, {"ok":True}))
                self.assertEqual(post(kind="deny", taskId=task), (200, {"ok":True}))
                self.assertEqual(host.snapshot()["receipt"]["status"], "not-started")
                execute.assert_not_called()
            finally:
                server.shutdown()
                thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
