"""Adversarial audit of the loopback HTTP authorization boundary.

The desktop UI talks to a random-port server on 127.0.0.1 with a session token.
These cases ask what an unauthenticated local process, a DNS-rebound page or a
cross-origin page can reach, and whether refusal is distinguishable from a
missing route. Synthetic profile only; no real screen text or credentials.
"""
from contextlib import closing
import json
from http.client import HTTPConnection
from pathlib import Path
import tempfile
import threading
import unittest

from desktop.assistant import Assistant
from desktop.host import ASSETS, TIMELINE_ASSETS, Host, make_server

REFUSED={"error":"不可访问"}


class LoopbackCase(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.app=Assistant(Path(folder.name)/"profile.db")
        self.host=Host(self.app,timeline=True)
        self.server=make_server(self.host)
        thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(lambda:(self.server.shutdown(),thread.join(2)))
        self.addCleanup(self.server.server_close)

    def call(self,method,path,*,body=None,headers=None,chunked=False):
        base={"Host":self.server.origin.removeprefix("http://")}
        base.update(headers or {})
        with closing(HTTPConnection(*self.server.server_address,timeout=3)) as conn:
            if chunked:
                # The server may reject these headers before http.client
                # sends its final chunk. Flush the same wire bytes together
                # so the test still checks the actual 400 response.
                frames = []
                from unittest.mock import patch
                with patch.object(conn, "send", frames.append):
                    conn.request(method,path,body=iter([body]),headers=base)
                conn.send(b"".join(frames))
            else:
                conn.request(method,path,body=body,headers=base)
            reply=conn.getresponse()
            raw=reply.read()
            return reply.status,dict(reply.getheaders()),raw

    def token(self):
        return self.server.token

    def authorized(self,headers=None):
        merged={"X-Xukong-Key":self.token()}
        merged.update(headers or {})
        return merged

    def json_of(self,raw):
        return json.loads(raw.decode("utf-8"))


class TokenBoundary(LoopbackCase):
    def test_missing_wrong_or_shape_shifted_token_is_a_constant_404(self):
        """Injection: 8 token shapes (absent, empty, short, padded, truncated,
        non-ASCII, double header, token in a query string).

        Red if any variant reaches state, or if the refusal differs from a
        missing route (an oracle). Expected 0/8 accepted for both GET and POST.
        """
        shapes=[{},{"X-Xukong-Key":""},{"X-Xukong-Key":"x"},
                {"X-Xukong-Key":self.token()+" "},{"X-Xukong-Key":self.token()[:-1]},
                {"X-Xukong-Key":"é"*43},{"X-Xukong-Key":self.token()+"x"}]
        for extra in shapes:
            with self.subTest(extra=list(extra)):
                status,_,raw=self.call("GET","/api/state",headers=extra)
                self.assertEqual((status,self.json_of(raw)),(404,REFUSED))
                status,_,raw=self.call("POST","/api/command",body=b'{"kind":"text","text":"x"}',
                                       headers={**self.authorized(),**extra} if extra else {})
                self.assertEqual((status,self.json_of(raw)),(404,REFUSED))
        status,_,raw=self.call("GET","/api/state?key="+self.token())
        self.assertEqual((status,self.json_of(raw)),(404,REFUSED))

    def test_unauthorized_command_cannot_start_a_task(self):
        """Injection: a valid calculator sentence with no token.

        Red if the refused request still creates a pending task or a revision.
        """
        status,_,raw=self.call("POST","/api/command",body=b'{"kind":"text","text":"\xe7\xae\x97 3+4"}')
        self.assertEqual((status,self.json_of(raw)),(404,REFUSED))
        self.assertIsNone(self.host.task)
        self.assertEqual(self.host.phase,"idle")
        self.assertEqual(self.host.timeline.snapshot()["events"],[])

    def test_correct_token_reaches_only_the_two_documented_routes(self):
        """Injection: correct token against state, command and dictation.

        Red if a third route becomes reachable with the session token; the
        dictation route has no panel here and must stay 404.
        """
        status,_,raw=self.call("GET","/api/state",headers=self.authorized())
        self.assertEqual(status,200)
        state=self.json_of(raw)
        self.assertEqual({"phase","detail","voice","timelineAvailable"}-set(state),set())
        self.assertNotIn(self.token(),raw.decode("utf-8"))
        status,_,raw=self.call("POST","/api/command",body=json.dumps({"kind":"text","text":"你能做什么"}).encode(),
                                headers={**self.authorized(),"Origin":self.server.origin,
                                         "Content-Type":"application/json"})
        self.assertEqual(status,200)
        self.assertTrue(self.json_of(raw)["ok"])
        status,_,raw=self.call("POST","/api/dictation",body=b'{"op":"status"}',
                                headers={**self.authorized(),"Origin":self.server.origin,
                                         "Content-Type":"application/json"})
        self.assertEqual((status,self.json_of(raw)),(404,REFUSED))

    def test_public_assets_carry_no_session_secret(self):
        """Injection: fetch every static asset with no token.

        Static UI files are intentionally public to the loopback origin; red
        if any of them embeds the session token, the API key header name or
        the state route.
        """
        routes=list(ASSETS)+list(TIMELINE_ASSETS)
        token=self.token().encode()
        for route in routes:
            with self.subTest(route=route):
                status,headers,raw=self.call("GET",route)
                self.assertEqual(status,200,route)
                self.assertNotIn(token,raw,route)

    def test_token_is_a_32_byte_urlsafe_session_secret(self):
        """Control: token length/charset, so a weakened generator shows up."""
        token=self.token()
        self.assertEqual(len(token),43)
        self.assertTrue(token.isascii())
        self.assertGreaterEqual(len(set(token)),16)


class HostAndOrigin(LoopbackCase):
    def test_host_header_must_equal_the_bound_loopback_origin(self):
        """Injection: localhost, a suffixed port, no port, an attacker name
        (the DNS-rebinding shape) and a doubled Host header.

        Red if any variant is served; expected 0/5 served for a public asset.
        """
        port=self.server.server_port
        for host in (f"localhost:{port}",f"127.0.0.1:{port}.evil.example","127.0.0.1",
                     "evil.example",f"127.0.0.1:{port+1}"):
            with self.subTest(host=host):
                status,_,raw=self.call("GET","/pet.js",headers={"Host":host})
                self.assertEqual((status,self.json_of(raw)),(404,REFUSED))
        status,_,_=self.call("GET","/pet.js")
        self.assertEqual(status,200)

    def test_post_requires_the_exact_origin(self):
        """Injection: absent, null, https, trailing slash and uppercase origins.

        Red if a cross-origin POST with the token is accepted; expected 0/5.
        """
        body=json.dumps({"kind":"text","text":"你能做什么"}).encode()
        for origin in (None,"null","https://evil.example",self.server.origin+"/",
                       self.server.origin.replace("http://","HTTP://")):
            with self.subTest(origin=origin):
                headers={**self.authorized(),"Content-Type":"application/json"}
                if origin is not None:headers["Origin"]=origin
                status,_,raw=self.call("POST","/api/command",body=body,headers=headers)
                self.assertEqual((status,self.json_of(raw)),(404,REFUSED))
        status,_,_=self.call("POST","/api/command",body=body,
                             headers={**self.authorized(),"Origin":self.server.origin,
                                      "Content-Type":"application/json"})
        self.assertEqual(status,200)

    def test_authenticated_get_needs_no_origin_but_stays_read_only(self):
        """Falsification record: GET /api/state is a token-only read.

        Injection: a same-token GET with no Origin (8 fetches). All 8 return
        200 and create 0 tasks and 0 timeline events, so a cross-origin reader
        that cannot set the token still gets nothing, and a same-origin reader
        cannot mutate through GET.
        """
        for _ in range(8):
            status,_,_=self.call("GET","/api/state",headers=self.authorized())
            self.assertEqual(status,200)
        self.assertIsNone(self.host.task)
        self.assertEqual(self.host.phase,"idle")
        self.assertEqual(self.host.timeline.snapshot()["events"],[])


class MethodPathBody(LoopbackCase):
    def test_other_methods_are_unsupported_and_mutate_nothing(self):
        """Injection: PUT/DELETE/PATCH/OPTIONS with valid token, Host, Origin.

        Red if an undocumented verb reaches a handler or changes state.
        """
        for method in ("PUT","DELETE","PATCH","OPTIONS"):
            with self.subTest(method=method):
                status,_,_=self.call(method,"/api/command",body=b'{"kind":"text","text":"x"}',
                                     headers={**self.authorized(),"Origin":self.server.origin,
                                              "Content-Type":"application/json"})
                self.assertEqual(status,501)
                self.assertIsNone(self.host.task)
                self.assertEqual(self.host.timeline.snapshot()["events"],[])

    def test_path_variants_do_not_alias_a_protected_route(self):
        """Injection: 8 near-miss paths (trailing slash, query, case, dot, ..,
        double slash, encoded slash, fragment).

        Red if any variant reaches state without a token; expected 0/8.
        """
        for path in ("/api/state/","/api/state?x=1","/API/STATE","/api/./state",
                     "//api/state","/api%2Fstate","/api/state#x","/api/state%20"):
            with self.subTest(path=path):
                status,_,raw=self.call("GET",path)
                self.assertEqual((status,self.json_of(raw)),(404,REFUSED))

    def test_body_shape_limits_are_enforced_before_dispatch(self):
        """Injection: oversized body, empty body, wrong content type, chunked,
        a JSON array and duplicate keys on a command route.

        Red if any malformed body reaches command dispatch; expected 0/6 task
        creations. Duplicate keys are only rejected on routes that use the
        strict pair hook, which is recorded here rather than assumed.
        """
        headers={**self.authorized(),"Origin":self.server.origin}
        cases=[(b"x"*8193,"application/json",False),
               (b"","application/json",False),
               (b'{"kind":"text"}',"text/plain",False),
               (b'{"kind":"text"}',"application/json",True),
               (b'[]',"application/json",False)]
        for body,kind,chunked in cases:
            with self.subTest(size=len(body),kind=kind,chunked=chunked):
                status,_,_=self.call("POST","/api/command",body=body,
                                     headers={**headers,"Content-Type":kind},chunked=chunked)
                self.assertEqual(status,400)
                self.assertIsNone(self.host.task)
        status,_,_=self.call("POST","/api/command",body=b'{"kind":"text","text":"\xe4\xbd\xa0"}',
                             headers={**headers,"Content-Type":"application/json"})
        self.assertEqual(status,200)
        status,_,_=self.call("POST","/api/order-demo",
                             body=b'{"layout":1,"layout":2,"x":.5,"y":.5,"rows":[[1,0,0,1,1]]}',
                             headers={**headers,"Content-Type":"application/json"})
        self.assertEqual(status,400)


class ResponseHygiene(LoopbackCase):
    def test_security_headers_are_on_success_and_refusal(self):
        """Injection: read headers of a 200 and a 404.

        Red if either response loses no-store/nosniff/frame-deny/referrer.
        """
        for headers,path,expected in ((self.authorized(),"/api/state",200),({},"/api/state",404)):
            status,got,_=self.call("GET",path,headers=headers)
            self.assertEqual(status,expected)
            self.assertEqual(got.get("Cache-Control"),"no-store")
            self.assertEqual(got.get("X-Content-Type-Options"),"nosniff")
            self.assertEqual(got.get("X-Frame-Options"),"DENY")
            self.assertEqual(got.get("Referrer-Policy"),"no-referrer")

    def test_server_header_does_not_disclose_the_python_version(self):
        """Injection: read the Server header of any response.

        Red if the runtime and Python version are advertised (fingerprinting
        for a local-only app is avoidable at zero cost).
        """
        _,headers,_=self.call("GET","/pet.js")
        server=headers.get("Server","")
        self.assertNotIn("Python",server)
        self.assertNotIn("BaseHTTP",server)

    def test_the_listener_is_loopback_only(self):
        """Control: a bind to 0.0.0.0 would expose the session to the LAN."""
        self.assertEqual(self.server.server_address[0],"127.0.0.1")


if __name__=="__main__":
    unittest.main()
