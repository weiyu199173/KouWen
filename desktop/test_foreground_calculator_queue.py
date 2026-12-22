"""Ordinary Host composer and approval with a scoped in-process calculator substitute."""
from contextlib import contextmanager
import http.client
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
import unittest
from unittest.mock import Mock, patch

from desktop.assistant import Assistant
from desktop.host import Host, SupervisedSession, make_server


@contextmanager
def http_host(host):
    with make_server(host) as server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": .01})
        thread.start()

        def call(body=None, expected=200):
            client = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=3)
            try:
                headers = {"X-Xukong-Key": server.token, "Origin": server.origin, "Content-Type": "application/json"}
                client.request("GET" if body is None else "POST",
                               "/api/state" if body is None else "/api/command",
                               body=None if body is None else json.dumps(body), headers=headers)
                response = client.getresponse()
                data = json.loads(response.read())
                if response.status != expected:
                    raise AssertionError((expected, response.status, data))
                return data
            finally:
                client.close()

        try:
            yield call
        finally:
            server.shutdown()
            thread.join(3)


def text(call, content, expected=200):
    return call({"kind": "text", "text": content}, expected=expected)


def wait_worker(host):
    host._worker.join(5)
    if host._worker.is_alive():
        raise AssertionError("worker did not complete")


def verified(a, op, b):
    return {"status": "verified", "result": a+b, "submitted": ["synthetic-readback"],
            "evidence": "native-calculator-display"}


class ForegroundCalculatorQueueTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.profile = Assistant(root / "state.sqlite3")

    def test_busy_host_accepts_bounded_proposals_but_review_waits_after_manual_stop(self):
        entered, release = Event(), Event()
        called = []

        def executor(a, op, b, *, approved, cancelled, on_event):
            called.append((a, op, b, approved))
            if (a,b) == (1,2):
                entered.set()
                self.assertTrue(release.wait(3))
                self.assertTrue(cancelled())
                return {"status": "unverified", "submitted": ["synthetic-uncertain"]}
            return verified(a, op, b)

        host = Host(self.profile, executor=executor)
        with http_host(host) as call:
            original = text(call, "算 1+2")["reviewTaskId"]
            self.assertTrue(call({"kind":"approve","taskId":original})["ok"])
            try:
                self.assertTrue(entered.wait(3))
                self.assertTrue(host._store_voice_draft("fixture draft unrelated to the calculator"))
                current_task, cancel, lease, revision = host.task, host.cancel, host._execution_lease, host._revision
                before = call()
                panel = Mock()
                with patch.object(host, "_dictation_panel", panel):
                    self.assertFalse(text(call,"排队算 1+2",409)["ok"])
                    self.assertTrue(text(call,"排队算 4+2")["ok"])
                    self.assertTrue(text(call,"紧急排队算 7+3")["ok"])
                panel.revoke.assert_not_called()
                after = call()
                self.assertEqual(after["taskId"], original)
                for key in ("phase","taskId","detail","voiceDraft","receipt","receiptCurrent"):
                    self.assertEqual(after[key],before[key],key)
                self.assertIs(host.task,current_task)
                self.assertIs(host.cancel,cancel)
                self.assertIs(host._execution_lease,lease)
                self.assertEqual(host._revision,revision)
                self.assertFalse(cancel.is_set())
                self.assertFalse(text(call,"审阅下一项计算",409)["ok"])
                self.assertTrue(call({"kind":"stop","taskId":original})["ok"])
                self.assertEqual(call()["phase"],"stopping")
                self.assertFalse(text(call,"审阅下一项计算",409)["ok"])
                self.assertEqual(called,[(1,"+",2,True)])
            finally:
                release.set()
                wait_worker(host)
            uncertain = call()
            self.assertEqual((uncertain["receipt"]["status"],uncertain["receipt"]["submittedCount"]),
                             ("unverified",1))
            self.assertIn("不会自动重试",uncertain["detail"])
            self.assertEqual(called,[(1,"+",2,True)])
            urgent = text(call,"审阅下一项计算")["reviewTaskId"]
            self.assertNotEqual(urgent, original)
            self.assertIn("7 + 3", call()["detail"])
            self.assertFalse(call({"kind":"approve","taskId":original},expected=409)["ok"])
            self.assertEqual(called,[(1,"+",2,True)])
            self.assertTrue(call({"kind":"approve","taskId":urgent})["ok"])
            wait_worker(host)
            normal = text(call,"审阅下一项计算")["reviewTaskId"]
            self.assertNotIn(normal,(urgent,original))
            self.assertIn("4 + 2",call()["detail"])
            self.assertTrue(call({"kind":"approve","taskId":normal})["ok"])
            wait_worker(host)
            self.assertFalse(text(call,"审阅下一项计算",409)["ok"])
        self.assertEqual(called,[(1,"+",2,True),(7,"+",3,True),(4,"+",2,True)])

    def test_receipt_published_before_worker_death_does_not_transfer_lease(self):
        receipt_published,release=Event(), Event()
        called = []
        def executor(a,op,b,**options):
            called.append((a,op,b))
            return verified(a,op,b)

        class DelayedDrainHost(Host):
            def _execute(self,task,cancel):
                super()._execute(task,cancel)
                if task.args == (2,"+",2):
                    receipt_published.set()
                    release.wait(3)

        host=DelayedDrainHost(self.profile,executor=executor)
        with http_host(host) as call:
            first=text(call,"算 2+2")["reviewTaskId"]
            self.assertTrue(call({"kind":"approve","taskId":first})["ok"])
            try:
                self.assertTrue(receipt_published.wait(3))
                self.assertEqual(call()["phase"],"done")
                text(call,"排队算 6+2")
                self.assertFalse(text(call,"审阅下一项计算",409)["ok"])
                self.assertEqual(called,[(2,"+",2)])
                ordinary=text(call,"算 1+1")["reviewTaskId"]
                self.assertFalse(call({"kind":"approve","taskId":ordinary},expected=409)["ok"])
                self.assertTrue(call({"kind":"deny","taskId":ordinary})["ok"])
            finally:
                release.set()
                wait_worker(host)
            restored=text(call,"审阅下一项计算")["reviewTaskId"]
            self.assertIn("6 + 2",call()["detail"])
            self.assertNotIn(restored,(first,ordinary))
            self.assertEqual(called,[(2,"+",2)])

    def test_priority_bounded_burst_stop_scope_and_shutdown_expiry(self):
        calls=[]
        host=Host(self.profile,executor=lambda *a,**k:calls.append(a))
        with http_host(host) as call:
            for sentence in ("排队算 1+1","紧急排队算 2+2","紧急排队算 3+3","紧急排队算 4+4"):
                self.assertTrue(text(call,sentence)["ok"])
            counts=text(call,"查看计算队列")
            self.assertTrue(counts["ok"])
            self.assertEqual(call()["replySource"],"calculator_queue")
            self.assertIn("普通 1 项，紧急 3 项，均未授权",call()["detail"])
            for expected in ("2 + 2","3 + 3","1 + 1"):
                offered=text(call,"审阅下一项计算")["reviewTaskId"]
                self.assertIn(expected,call()["detail"])
                self.assertTrue(call({"kind":"deny","taskId":offered})["ok"])
            text(call,"算 7+1")
            self.assertTrue(host.stop_current())  # Native menu: only the current task.
            self.assertTrue(text(call,"查看计算队列")["ok"])
            self.assertIn("紧急 1 项",call()["detail"])
            self.assertTrue(text(call,"清空计算队列")["ok"])
            self.assertFalse(text(call,"审阅下一项计算",409)["ok"])
            self.assertEqual(calls,[])
            self.assertFalse(SupervisedSession.matches("排队算 4+4"))
            self.assertTrue(text(call,"排队算 5+5")["ok"])
            self.assertIsNone(host.begin_shutdown())
            self.assertEqual(host._calculator_queue.counts(),(0,0))
        with http_host(Host(self.profile,executor=lambda *a,**k:calls.append(a))) as restarted:
            self.assertFalse(text(restarted,"审阅下一项计算",409)["ok"])
        self.assertEqual(calls,[])
