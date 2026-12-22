"""Pinned-loopback TLS integration for the strict codec/gate, not runtime transport."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import shutil
import socket
import ssl
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch

from .external_text_policy import SessionTextConsent, TextMode
from .openai_text_wire import MAX_RESPONSE_BYTES, TextWireError, TextWireRequest, decode_reply, encode_request
from .test_openai_text_wire import PROFILE, SESSION, _fixture


_HOST = "wire.xukong.invalid"
_LOOPBACK = "127.0.0.1"
_TEST_TOKEN = "wire-test-token-not-a-provider-key"
_QUESTION = "  只发这一次的合成文字。\n不要附上其他资料。\t"
_ANSWER = "正常的合成回音。"
_CODED_ORIGIN = "https://api.openai.com"  # metadata only; never used to open a socket
_CODED_PATH = "/v1/chat/completions"


class _PeerHandler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_POST(self):
        server = self.server
        mode = server.mode
        size = int(self.headers.get("Content-Length","0"))
        if not 0 < size <= 4096:
            self.send_error(400)
            return
        body = self.rfile.read(size)
        server.calls.append((self.path,self.headers.get("Host"),self.headers.get("Authorization"),
                             self.client_address[0],self.connection.version(),body))
        server.received.set()
        if mode == "delayed" and not server.release.wait(4):
            self.send_error(500)
            return

        payload = _fixture()
        status = 200
        c = payload["choices"][0]
        if mode == "tools":
            # Syntactically valid text plus forbidden typed field.
            c["message"]["tool_calls"] = [{"id":"fixture-only","type":"function"}]
        elif mode == "refusal":
            c["message"]["refusal"] = "这是合成拒绝。"
        elif mode == "length":
            c["finish_reason"] = "length"
        elif mode == "http-error":
            status = 429  # Body otherwise valid: status still controls.
        elif mode == "redirect":
            status = 307
        raw = json.dumps(payload,ensure_ascii=False).encode()
        if mode == "json-truncated":
            raw = raw[:-1]

        self.send_response(status)
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(raw)+(8 if mode == "http-truncated" else 0)))
        if mode == "redirect":
            self.send_header("Location","https://outside-wire.invalid/v1/chat/completions")
        self.end_headers()
        self.wfile.write(raw)


class _PinnedTestConnection(http.client.HTTPSConnection):
    """Test-only literal address. Never call the default connector or DNS."""

    def __init__(self, listener, trust, attempts):
        if listener.server_address != (_LOOPBACK,listener.server_port):
            raise ValueError("test listener is not pinned loopback")
        self._test_peer = (_LOOPBACK,listener.server_port)
        self._test_context = trust
        self._test_attempts = attempts
        super().__init__(_HOST,listener.server_port,context=trust,timeout=3)

    def connect(self):
        # Deliberately do not derive a peer from the request path, origin,
        # response, proxy config, request metadata, or any DNS result.
        sock = socket.socket(socket.AF_INET,socket.SOCK_STREAM)
        sock.settimeout(self.timeout)
        try:
            self._test_attempts.append(self._test_peer)
            sock.connect(self._test_peer)
            self.sock = self._test_context.wrap_socket(sock,server_hostname=_HOST)
        except BaseException:
            sock.close()
            raise


@unittest.skipUnless(shutil.which("openssl"), "OpenSSL is required for a temporary local TLS certificate")
class StrictWireLoopbackTLS(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        key, cert = Path(temp.name)/"local.key", Path(temp.name)/"local.crt"
        subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1",
                        "-subj","/CN="+_HOST,"-addext","subjectAltName=DNS:"+_HOST,
                        "-keyout",str(key),"-out",str(cert)], check=True,capture_output=True,timeout=12)
        cls.private_trust = ssl.create_default_context(cafile=str(cert))
        cls.no_test_trust = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        cls.server_tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        cls.server_tls.load_cert_chain(cert,key)

    def setUp(self):
        self.server = ThreadingHTTPServer((_LOOPBACK,0),_PeerHandler)
        self.server.daemon_threads = True
        self.server.mode, self.server.calls = "ok", []
        self.server.release, self.server.received = threading.Event(), threading.Event()
        self.server.socket = self.server_tls.wrap_socket(self.server.socket,server_side=True)
        self.thread = threading.Thread(target=self.server.serve_forever,kwargs={"poll_interval": .01},daemon=True)
        self.thread.start()
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.addCleanup(self._close_fixture)
        self.lock = threading.Lock()
        self.policy = SessionTextConsent(SESSION)
        self.trust = self.private_trust
        self.attempts, self.publications, self.terminal, self.decoded = [], [], [], []
        self.live_dns = self.enterContext(patch("socket.getaddrinfo",side_effect=AssertionError("no DNS in TLS test")))

    def _close_fixture(self):
        self.server.release.set()
        self.pool.shutdown(wait=True,cancel_futures=True)
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.assertFalse(self.thread.is_alive())

    def _exchange(self, request):
        # A test-only adapter. The provider origin remains data, and no
        # production credential, URL configuration or HTTP fallback exists.
        if (type(request) is not TextWireRequest or request.origin != _CODED_ORIGIN
                or request.path != _CODED_PATH):
            raise TextWireError("not the supported in-process TLS test envelope")
        conn = _PinnedTestConnection(self.server,self.trust,self.attempts)
        try:
            conn.request("POST",_CODED_PATH,body=request.body,headers={
                "Content-Type":"application/json","Accept":"application/json","Authorization":"Bearer "+_TEST_TOKEN,
            })
            response = conn.getresponse()
            content_type = response.headers.get_all("Content-Type") or []
            lengths = response.headers.get_all("Content-Length") or []
            if (len(content_type) != 1 or len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,5}",lengths[0])
                    or not 0 < int(lengths[0]) <= MAX_RESPONSE_BYTES
                    or response.headers.get_all("Transfer-Encoding") or response.headers.get_all("Content-Encoding")):
                raise TextWireError("unexpected fixture framing")
            raw = response.read(MAX_RESPONSE_BYTES+1)
            if len(raw) != int(lengths[0]):
                raise TextWireError("incomplete fixture response")
            return decode_reply(raw,PROFILE,status_code=response.status,content_type=content_type[0])
        finally:
            conn.close()

    def _run(self, accepted):
        with self.lock:
            if not self.policy.claim_live_dispatch(accepted):
                return "not-claimed"
        try:
            reply = self._exchange(encode_request(accepted,PROFILE))
        except (OSError,TextWireError,http.client.HTTPException):
            reply = None
        with self.lock:
            self.decoded.append(reply)
            if not self.policy.claim_live_completion(accepted):
                return "discarded"
            self.terminal.append((accepted.ref,"display" if reply is not None else "failed"))
            if reply is not None:
                self.publications.append(reply)
            return self.terminal[-1][1]

    def _approve(self, text=_QUESTION):
        with self.lock:
            self.policy.configure(TextMode.EXTERNAL_TEXT,"openai_text")
            preview = self.policy.prepare(text)
            return self.policy.accept(preview.ref)

    def test_preview_zero_io_then_real_tls_exactly_once_for_one_user_text(self):
        self.assertIs(self.policy.mode,TextMode.OFF)
        self.assertIsNone(self.policy.prepare(_QUESTION))
        with self.lock:
            self.policy.configure(TextMode.EXTERNAL_TEXT,"openai_text")
            preview = self.policy.prepare(_QUESTION)
        self.assertEqual(preview.text,_QUESTION)
        self.assertEqual(self._run(preview),"not-claimed")
        self.assertEqual((self.attempts,self.server.calls),([],[]))
        with self.lock:
            self.assertIsNone(self.policy.accept(replace(preview.ref,serial=99)))
            approval = self.policy.accept(preview.ref)
            self.assertIsNone(self.policy.accept(preview.ref))
        self.assertEqual(self._run(replace(approval)),"not-claimed")
        self.assertEqual((self.attempts,self.server.calls),([],[]))
        self.assertEqual(self._run(approval),"display")
        self.assertEqual(self._run(approval),"not-claimed")
        self.assertFalse(self.policy.claim_live_completion(approval))
        self.assertEqual(self.publications,[_ANSWER])
        self.assertEqual(self.terminal,[(approval.ref,"display")])
        self.assertEqual(self.attempts,[(_LOOPBACK,self.server.server_port)])
        self.live_dns.assert_not_called()
        [(path,host,auth,peer,tls_version,body)] = self.server.calls
        self.assertEqual((path,host,auth,peer),(_CODED_PATH,f"{_HOST}:{self.server.server_port}",
                                               "Bearer "+_TEST_TOKEN,_LOOPBACK))
        self.assertIn(tls_version,("TLSv1.2","TLSv1.3"))
        self.assertEqual(json.loads(body),{"model":"gpt-6.2-sol","messages":[{"role":"user","content":_QUESTION}],
                        "stream":False,"n":1,"max_completion_tokens":256,"store":False,"service_tier":"default"})
        self.assertNotIn(_TEST_TOKEN.encode(),body)
        self.assertNotIn(SESSION.encode(),body)

    def test_cancel_while_real_tls_reply_in_flight_discards_verified_late_text(self):
        self.server.mode = "delayed"
        accepted = self._approve()
        worker = self.pool.submit(self._run,accepted)
        self.assertTrue(self.server.received.wait(2))
        self.assertFalse(worker.done())
        self.assertEqual(self._run(accepted),"not-claimed")
        with self.lock:
            self.assertTrue(self.policy.cancel(accepted.ref))
            newer = self.policy.prepare("下一次仍要明确批准的合成新预览")
        self.server.release.set()
        self.assertEqual(worker.result(timeout=3),"discarded")
        self.assertEqual(self.decoded,[_ANSWER])
        self.assertEqual(self.publications,[])
        self.assertEqual(self.terminal,[])
        self.assertEqual(self.policy.pending,newer)
        self.assertEqual(self._run(accepted),"not-claimed")
        self.assertEqual((len(self.attempts),len(self.server.calls)),(1,1))
        self.live_dns.assert_not_called()

    def test_errors_and_truncation_are_first_failed_terminal_never_retried(self):
        for mode in ("tools","refusal","length","http-error","redirect","json-truncated","http-truncated"):
            with self.subTest(mode=mode):
                self.server.mode = mode
                old = len(self.attempts)
                accepted = self._approve()
                self.assertEqual(self._run(accepted),"failed")
                self.assertEqual(self.terminal[-1],(accepted.ref,"failed"))
                self.assertEqual(self._run(accepted),"not-claimed")
                self.assertFalse(self.policy.claim_live_completion(accepted))
                self.assertEqual((len(self.attempts),len(self.server.calls)),(old+1,old+1))
        self.assertEqual(self.publications,[])
        self.assertTrue(all(addr == (_LOOPBACK,self.server.server_port) for addr in self.attempts))
        self.live_dns.assert_not_called()

    def test_untrusted_certificate_cannot_transmit_http_body(self):
        self.trust = self.no_test_trust
        accepted = self._approve()
        self.assertEqual(self._run(accepted),"failed")
        self.assertEqual(self.attempts,[(_LOOPBACK,self.server.server_port)])
        self.assertEqual(self.server.calls,[])
        self.assertEqual(self._run(accepted),"not-claimed")
        self.live_dns.assert_not_called()

    def test_no_live_destination_path_for_mock_copy_or_nonloopback_listener(self):
        with self.lock:
            with self.assertRaises(ValueError):
                self.policy.configure(TextMode.EXTERNAL_TEXT,"https://outside-wire.invalid")
            self.policy.configure(TextMode.MOCK)
            mock = self.policy.accept_mock(self.policy.prepare_mock(_QUESTION,"a"*24).ref)
        self.assertEqual(self._run(mock),"not-claimed")
        with self.assertRaises(TextWireError):
            self._exchange(_LiveOriginRequest(b"not sent"))
        with self.assertRaises(ValueError):
            _PinnedTestConnection(_Listener(443,("192.0.2.1",443)),self.trust,self.attempts)
        accepted = self._approve()
        self.assertTrue(self.policy.cancel(accepted.ref))
        self.assertEqual(self._run(accepted),"not-claimed")
        self.assertEqual(self.attempts,[])
        self.assertEqual(self.server.calls,[])
        self.live_dns.assert_not_called()


class _LiveOriginRequest(TextWireRequest):
    @property
    def origin(self):
        return "https://outside-wire.invalid"


@dataclass(frozen=True)
class _Listener:
    server_port: int
    server_address: tuple


if __name__ == "__main__":
    unittest.main()
