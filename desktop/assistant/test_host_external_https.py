"""The real local Host and ChatEndpoint against one pinned HTTPS fake provider.

This is HTTP route + real TLS evidence, not UI/desktop/microphone, real model,
Hermes, or an installable product feature. No external network or live key.
"""
from dataclasses import replace
import http.client
import json
import shutil
import threading
import time
import unittest

from desktop.host import Host, MockTextFixture, make_server
from . import test_external_https as provider

QUESTION = "只发本次合成问题，不执行桌面操作。"


def wait_until(predicate, timeout=3):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.01)
    raise AssertionError("the expected state was not observed before the deadline")


class PeerProbe:
    """Observe a real ChatEndpoint's response, not synthesize its behavior."""

    def __init__(self, endpoint):
        self.endpoint = endpoint
        self.answer = None
        self.returned = threading.Event()

    def respond(self, messages):
        # Only this TLS fixture supplies the compatibility flag. The fixture's
        # socket edge rejects everything but the pinned local test listener.
        self.answer = self.endpoint.complete(messages, cloud_consent=True)
        self.returned.set()
        return self.answer


@unittest.skipUnless(shutil.which("openssl"), "OpenSSL is needed for the temporary HTTPS certificate")
class HostExternalHTTPS(unittest.TestCase):
    # Reuse the pinned fixture's verified private CA, app database and TLS server.
    # Alias methods rather than inheriting its separate transport test cases.
    setUpClass = classmethod(provider.RealTransportFixture.setUpClass.__func__)
    close_fixture = provider.RealTransportFixture.close_fixture

    def setUp(self):
        self.local_address = None
        self.host_connections = []
        provider.RealTransportFixture.setUp(self)
        self.probe = PeerProbe(replace(self.endpoint, timeout=3))
        self.action_attempted = threading.Event()
        self.addCleanup(lambda: self.assertFalse(self.action_attempted.is_set()))
        self.core = Host(self.app, self._must_not_dispatch, draft_executor=self._must_not_dispatch,
                         enable_draft=True, external_mock=MockTextFixture(self.probe.respond))
        self.local = make_server(self.core)
        self.local_address = ("127.0.0.1", self.local.server_port)
        thread = threading.Thread(target=self.local.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
        thread.start()
        self.addCleanup(self._close_local, thread)

    def _must_not_dispatch(self, *args, **kwargs):
        self.action_attempted.set()
        raise AssertionError("desktop operation is forbidden during the mock text test")

    def fixed_connect(self, address, *args, **kwargs):
        if address == self.local_address:
            self.host_connections.append(address)
            return self.orig_connect(address, *args, **kwargs)
        # Allows only the expected fake hostname/fixture port, then physically
        # maps to a specific loopback port; anything else fails before DNS.
        return provider.RealTransportFixture.fixed_connect(self, address, *args, **kwargs)

    def _close_local(self, thread):
        self.core.begin_shutdown()
        self.srv.release.set()
        try:
            wait_until(lambda: self.core._external_thread is None)
        finally:
            self.local.shutdown()
            self.local.server_close()
            thread.join(timeout=1)
            self.assertFalse(thread.is_alive())

    def request(self, route, body=None, *, origin=None, authenticated=True):
        headers = {"X-Xukong-Key": self.local.token} if authenticated else {}
        conn = http.client.HTTPConnection(*self.local_address, timeout=2)
        try:
            if body is None:
                conn.request("GET", route, headers=headers)
            else:
                headers.update({"Content-Type":"application/json",
                                "Origin":self.local.origin if origin is None else origin})
                conn.request("POST", route, body=json.dumps(body,ensure_ascii=False).encode(), headers=headers)
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        finally:
            conn.close()

    def state(self):
        code, state = self.request("/api/state")
        self.assertEqual(code, 200)
        return state

    def post(self, kind, **fields):
        return self.request("/api/command", {"kind":kind, **fields})[0]

    def stage(self, text=QUESTION):
        self.assertEqual(self.post("external_request", text=text), 200)
        state = self.state()
        self.assertEqual(state["phase"], "awaiting_approval")
        self.assertEqual(state["externalApproval"]["text"], text)
        self.assertEqual(state["externalApproval"]["destination"], "本机模拟服务")
        self.assertIsNone(state["taskId"])
        return state["externalApproval"]["requestId"]

    def test_same_authenticated_host_path_uses_real_verified_https_and_current_text_only(self):
        self.app.handle("记住：不应发送的合成记忆哨兵")
        self.app.record_result("不应发送的合成结果哨兵")
        with self.app._db() as db:
            db.execute("INSERT INTO recent(role,body) VALUES('user','不应发送的合成历史哨兵')")

        request = {"kind":"external_request","text":QUESTION}
        self.assertEqual(self.request("/api/command",request,authenticated=False)[0], 404)
        self.assertEqual(self.request("/api/command",request,origin="https://wrong-origin.invalid")[0],404)
        self.assertEqual(self.post("external_confirm", requestId="0"*24),409)
        denied_id = self.stage()
        self.assertEqual(self.post("external_decline",requestId=denied_id),200)
        self.assertEqual(self.post("external_confirm",requestId=denied_id),409)
        confirmed_id = self.stage()
        self.assertEqual(self.connection_attempts, [])
        self.assertEqual(self.srv.calls, [])
        self.assertEqual(self.post("external_confirm",requestId=confirmed_id),200)
        self.assertEqual(self.post("external_confirm",requestId=confirmed_id),409)
        self.assertTrue(self.probe.returned.wait(2))
        wait_until(lambda: self.state()["phase"]=="done")
        view=self.state()
        self.assertEqual(view["replySource"],"mock_external")
        self.assertEqual(view["detail"],provider.BODY)
        self.assertIsNone(view["receipt"])
        self.assertIsNone(view["taskId"])
        self.assertEqual(self.connection_attempts,[(provider.HOST,self.port)])
        [(path, auth, params)] = self.srv.calls
        self.assertEqual(path, "/v1/chat/completions")
        self.assertEqual(auth, "Bearer "+provider.KEY)
        self.assertEqual(len(params["messages"]),2)
        self.assertEqual(params["messages"][0]["role"],"system")
        self.assertEqual(params["messages"][1],{"role":"user","content":QUESTION})
        self.assertNotIn("tools",params)
        self.assertNotIn("哨兵",str(params))
        self.assertNotIn(provider.KEY,json.dumps(view))
        self.assertTrue(self.host_connections)

    def test_cancel_after_peer_read_ignores_a_real_late_tls_answer(self):
        self.srv.mode="timeout"  # Fixture holds reply until release; actual client timeout is three seconds.
        rid=self.stage()
        self.assertEqual(self.post("external_confirm",requestId=rid),200)
        wait_until(lambda: len(self.srv.calls)==1)
        self.assertFalse(self.probe.returned.is_set())
        self.assertEqual(self.post("external_cancel",requestId="0"*24),409)
        self.assertEqual(self.post("external_cancel",requestId=rid),200)
        after_cancel=self.state()
        self.assertIn("服务可能已收到",after_cancel["detail"])
        self.assertIsNone(after_cancel["externalActive"])
        self.assertIsNone(after_cancel["replySource"])
        self.assertTrue(after_cancel["externalBusy"])
        # Local actions are still usable while waiting for completion of the
        # abandoned mock turn; this valid new UI state must not be overwritten.
        self.assertEqual(self.post("text",text="你好"),200)
        wait_until(lambda: self.state()["phase"]=="done")
        fresh=self.state()["detail"]
        self.srv.release.set()
        self.assertTrue(self.probe.returned.wait(2))
        self.assertEqual(self.probe.answer,provider.BODY)
        wait_until(lambda: not self.state()["externalBusy"])
        final=self.state()
        self.assertEqual(final["detail"],fresh)
        self.assertNotEqual(final["detail"],provider.BODY)
        self.assertIsNone(final["replySource"])
        self.assertIsNone(final["receipt"])
        self.assertEqual(self.connection_attempts,[(provider.HOST,self.port)])
        self.assertEqual(len(self.srv.calls),1)

    def test_tool_shaped_reply_without_valid_text_completion_fails_closed(self):
        self.srv.mode="tools"
        rid=self.stage()
        self.assertEqual(self.post("external_confirm",requestId=rid),200)
        wait_until(lambda: self.state()["phase"]=="error")
        state=self.state()
        self.assertIsNone(state["replySource"])
        self.assertIsNone(state["receipt"])
        self.assertIsNone(state["taskId"])
        self.assertFalse(self.probe.returned.is_set())
        self.assertIn("未切换服务",state["detail"])
        self.assertEqual(self.connection_attempts,[(provider.HOST,self.port)])
        self.assertEqual(len(self.srv.calls),1)


if __name__ == "__main__":
    unittest.main()
