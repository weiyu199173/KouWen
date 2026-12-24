"""Actual owned TLS protocol receipt, never a real ASR endpoint or key."""
from dataclasses import replace
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import shutil
import ssl
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event,Thread,current_thread
import time
import unittest
from unittest.mock import patch

from .ordinary_asr import FixtureRequest,MAX_RESPONSE,_request
from .ordinary_asr_wire import LoopbackAsrHTTP
from .test_ordinary_asr import Harness,audio,inspect,reply


class ASRServer(ThreadingHTTPServer):
    def handle_error(self,request,client_address):
        if isinstance(sys.exc_info()[1],OSError):
            self.local_closes+=1
        else:super().handle_error(request,client_address)


class ASRReceiver(BaseHTTPRequestHandler):
    protocol_version="HTTP/1.1"
    def log_message(self,*_):pass
    def do_POST(self):
        self.server.calls+=1
        try:
            h=tuple((k,self.headers[k]) for k in ("Authorization","Content-Type","Content-Length"))
            request=FixtureRequest("POST",self.path,h,self.rfile.read(int(self.headers["Content-Length"])))
            pcm=inspect(request)
            assert self.headers["Host"].startswith("127.0.0.1:")
            assert self.headers["Accept"]=="application/json"
            assert self.headers["Accept-Encoding"]=="identity" and self.headers["Connection"]=="close"
            self.server.received.append(pcm)
            self.server.respond(self,len(pcm)//960)
        except (OSError,ssl.SSLError):pass
        except Exception:
            self.server.rejected+=1
            try:self.send_error(409)
            except OSError:pass
        finally:self.close_connection=True


def response(handler,frames,*,status=200,content_type="application/json",body=None,extra=(),partial=False):
    data=reply("owned-"+str(handler.server.calls),frames).body if body is None else body
    handler.send_response(status)
    handler.send_header("Content-Type",content_type)
    handler.send_header("Content-Length",str(len(data)))
    handler.send_header("Connection","close")
    for name,value in extra:handler.send_header(name,value)
    handler.end_headers()
    if partial:
        handler.wfile.write(data[:1]);handler.wfile.flush();handler.server.held.set()
        handler.server.release.wait(5)
    else:handler.wfile.write(data)


@unittest.skipUnless(shutil.which("openssl"),"owned TLS fixture requires openssl")
class LoopbackASRWire(unittest.TestCase):
    def server(self,respond=response):
        path=Path(self.enterContext(TemporaryDirectory()));cert=path/"cert";key=path/"key"
        subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1",
            "-subj","/CN=127.0.0.1","-addext","subjectAltName=IP:127.0.0.1",
            "-keyout",str(key),"-out",str(cert)],capture_output=True,check=True,timeout=10)
        s=self.enterContext(ASRServer(("127.0.0.1",0),ASRReceiver))
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain(cert,key)
        s.socket=ctx.wrap_socket(s.socket,server_side=True)
        s.calls=s.rejected=s.local_closes=0;s.received=[];s.respond=respond;s.held=Event();s.release=Event()
        t=Thread(target=s.serve_forever,args=(.03,),daemon=True);t.start()
        self.addCleanup(lambda:(s.release.set(),s.shutdown(),t.join(2)))
        self.srv,self.ctx=s,ssl.create_default_context(cafile=str(cert))
        return LoopbackAsrHTTP(s,self.ctx,fixture_only=True)

    def direct(self,wire,request=None,*,before=lambda:True,read=lambda:True,deadline=None):
        lease=object();self.assertTrue(wire.reserve(lease));self.assertTrue(wire.open(lease))
        self.addCleanup(wire.abort,lease)
        r=wire.post(lease,request or _request(audio(40)),before_send=before,receipt_current=read,
                    deadline=time.monotonic()+4 if deadline is None else deadline)
        return lease,r

    def test_actual_single_exact_multipart_post_over_verified_tls(self):
        w=self.server()
        self.assertRaises(ValueError,LoopbackAsrHTTP,self.srv,self.ctx)
        self.assertRaises(ValueError,LoopbackAsrHTTP,self.srv.server_port,self.ctx,fixture_only=True)
        insecure=ssl._create_unverified_context()
        self.assertRaises(ValueError,LoopbackAsrHTTP,self.srv,insecure,fixture_only=True)
        lease,r=self.direct(w)
        self.assertEqual(r.status,200);self.assertEqual(r.content_type,"application/json")
        self.assertEqual(self.srv.received,[audio(40)]);self.assertEqual(self.srv.rejected,0)
        self.assertEqual(w.report(),dict(ownedLoopback=True,connectionAttempts=1,postAttempts=1,drained=True))
        self.assertTrue(w.abort(lease));self.assertFalse(w.open(lease))
        self.assertFalse(w.reserve(object()))

    def test_noncanonical_or_unauthorized_before_connect_zero_wire(self):
        for req in (replace(_request(audio(40)),path="/other"),
                    replace(_request(audio(40)),method="GET"),
                    replace(_request(audio(40)),headers=(("Authorization","Bearer unapproved"),)),
                    replace(_request(audio(40)),body=_request(audio(40)).body+b"x")):
            w=self.server()
            _,r=self.direct(w,req);self.assertIsNone(r)
            self.assertEqual((w.report()["connectionAttempts"],self.srv.calls),(0,0))
        w=self.server()
        _,r=self.direct(w,before=lambda:False)
        self.assertIsNone(r);self.assertEqual((w.report()["connectionAttempts"],self.srv.calls),(0,0))

    def test_current_rechecked_after_actual_tls_handshake_before_post(self):
        w=self.server();checks=[]
        def before():
            checks.append(1);return len(checks)==1
        _,r=self.direct(w,before=before)
        self.assertIsNone(r);self.assertEqual(len(checks),2)
        self.assertEqual((w.report()["connectionAttempts"],w.report()["postAttempts"],self.srv.calls),(1,0,0))

    def test_http_status_and_malformed_bounds_never_retry_or_follow(self):
        for make in (
                lambda h,n:response(h,n,status=302,extra=(("Location","https://example.invalid/"),)),
                lambda h,n:response(h,n,status=503),
                lambda h,n:response(h,n,content_type="text/html"),
                lambda h,n:response(h,n,extra=(("Content-Length","1"),)),
                lambda h,n:response(h,n,extra=(("Transfer-Encoding","chunked"),)),
                lambda h,n:response(h,n,extra=(("Content-Encoding","gzip"),)),
                lambda h,n:response(h,n,body=b"x"*(MAX_RESPONSE+1)),
                lambda h,n:response(h,n,body=b"offline-fixture-asr"),
            ):
            with self.subTest(index=str(make)):
                w=self.server(make)
                _,r=self.direct(w)
                self.assertTrue(r is None or r.status!=200)
                self.assertEqual(self.srv.calls,1);self.assertEqual(w.report()["postAttempts"],1)
                self.assertTrue(w.report()["drained"])

    def test_chunked_json_and_explicit_utf8_normalization(self):
        def chunked(h,frames):
            raw=reply("owned",frames).body
            h.send_response(200);h.send_header("Content-Type","application/json; charset=utf-8")
            h.send_header("Transfer-Encoding","chunked");h.send_header("Connection","close");h.end_headers()
            for part in (raw[:8],raw[8:]):
                h.wfile.write(("%X\r\n"%len(part)).encode()+part+b"\r\n")
            h.wfile.write(b"0\r\n\r\n")
        w=self.server(chunked);_,r=self.direct(w)
        self.assertEqual(r.status,200);self.assertEqual(r.content_type,"application/json")
        self.assertEqual(r.body,reply("owned",40).body)

    def test_abort_during_held_response_body_unblocks_exact_socket(self):
        w=self.server(lambda h,n:response(h,n,partial=True));lease=object()
        self.assertTrue(w.reserve(lease));self.assertTrue(w.open(lease))
        values=[]
        t=Thread(target=lambda:values.append(w.post(lease,_request(audio(40)),before_send=lambda:True,
                      receipt_current=lambda:True,deadline=time.monotonic()+5)),daemon=True)
        t.start();self.assertTrue(self.srv.held.wait(1))
        self.assertTrue(w.abort(lease))
        t.join(.8);self.assertFalse(t.is_alive(),"must retire held body without waiting for fake server")
        self.srv.release.set()
        self.assertEqual(values,[None]);self.assertFalse(w.current(lease))
        self.assertEqual(self.srv.calls,1);self.assertTrue(w.report()["drained"])

    def test_fixed_deadline_while_body_held(self):
        w=self.server(lambda h,n:response(h,n,partial=True));lease=object()
        self.assertTrue(w.reserve(lease));self.assertTrue(w.open(lease))
        started=time.monotonic()
        r=w.post(lease,_request(audio(40)),before_send=lambda:True,receipt_current=lambda:True,
                 deadline=started+.35)
        self.assertIsNone(r);self.assertLess(time.monotonic()-started,1.2)
        self.srv.release.set()
        self.assertEqual(self.srv.calls,1);self.assertTrue(w.report()["drained"])

    def test_revoke_at_post_reservation_cannot_implicitly_reconnect(self):
        from http.client import HTTPSConnection
        w=self.server();lease=object()
        self.assertTrue(w.reserve(lease));self.assertTrue(w.open(lease))
        held,release=Event(),Event();results=[]
        original=HTTPSConnection.request
        def late(conn,*args,**kwargs):
            held.set()
            if not release.wait(2):raise TimeoutError
            return original(conn,*args,**kwargs)
        with patch.object(HTTPSConnection,"request",late):
            t=Thread(target=lambda:results.append(w.post(lease,_request(audio(40)),
                    before_send=lambda:True,receipt_current=lambda:True,deadline=time.monotonic()+4)),daemon=True)
            t.start();self.assertTrue(held.wait(1))
            self.assertTrue(w.abort(lease));release.set();t.join(2)
            self.assertFalse(t.is_alive())
        self.assertEqual(results,[None])
        self.assertEqual((w.report()["connectionAttempts"],w.report()["postAttempts"],self.srv.calls),(1,1,0))
        self.assertTrue(w.report()["drained"])

    def test_loopback_listener_ownership_and_connection_attempt_bound(self):
        w=self.server();lease=object()
        self.assertTrue(w.reserve(lease));self.assertTrue(w.open(lease))
        for _ in range(4):
            self.assertEqual(w.post(lease,_request(audio(40)),before_send=lambda:True,
                 receipt_current=lambda:True,deadline=time.monotonic()+3).status,200)
        # Even misused by the private caller, this transport cannot initiate
        # a fifth handshake/request under the same one-use lease.
        self.assertIsNone(w.post(lease,_request(audio(40)),before_send=lambda:True,
                 receipt_current=lambda:True,deadline=time.monotonic()+3))
        self.assertEqual((w.report()["connectionAttempts"],w.report()["postAttempts"],self.srv.calls),(4,4,4))
        self.srv.shutdown();self.srv.server_close()
        self.assertFalse(w.current(lease));self.assertRaises(ValueError,LoopbackAsrHTTP,self.srv,self.ctx,fixture_only=True)

    def test_hidden_fixture_auth_sentinel_in_normalized_response_rejected(self):
        # JSON escaping evades a raw byte check, but must never turn the
        # fixed fixture credential into candidate text. No actual Key here.
        from .ordinary_asr import _decode
        from .test_ordinary_asr import reply
        raw=reply("owned",40,text="offline-fixture-asr").body.replace(b"offline-fixture-asr",b"\\u006fffline-fixture-asr")
        self.assertNotIn(b"offline-fixture-asr",raw)
        w=self.server(lambda h,n:response(h,n,body=raw))
        _,r=self.direct(w)
        self.assertEqual(r.status,200)
        self.assertEqual(_decode(r,40),(None,"protocol_invalid"))

    def test_unknown_watcher_exit_denies_response_and_successor(self):
        entered,release=Event(),Event()
        def respond(h,n):
            if not entered.wait(1):raise TimeoutError
            response(h,n)
        w=self.server(respond);owner=object();main=current_thread()
        self.assertTrue(w.reserve(owner));self.assertTrue(w.open(owner))
        self.addCleanup(release.set)
        def current():
            if current_thread() is not main:
                entered.set();release.wait(3)
            return True
        first=w.post(owner,_request(audio(40)),before_send=lambda:True,receipt_current=current,
                     deadline=time.monotonic()+4)
        self.assertTrue(entered.is_set())
        self.assertIsNone(first);self.assertFalse(w.report()["drained"]);self.assertFalse(w.current(owner))
        successor=w.post(owner,_request(audio(40)),before_send=lambda:True,receipt_current=lambda:True,
                         deadline=time.monotonic()+4)
        self.assertIsNone(successor)
        self.assertEqual((w.report()["connectionAttempts"],w.report()["postAttempts"],self.srv.calls),(1,1,1))
        release.set()

    def test_actual_certificate_rejected_before_payload(self):
        w=self.server()
        other_ctx=ssl.create_default_context()
        other=LoopbackAsrHTTP(self.srv,other_ctx,fixture_only=True)
        _,r=self.direct(other)
        self.assertIsNone(r);self.assertEqual(self.srv.calls,0)
        self.assertEqual(other.report()["postAttempts"],0)


if __name__=="__main__":unittest.main()
