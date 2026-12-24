"""Real private HTTP and owned TLS fixture; never contact official endpoints."""
from contextlib import contextmanager
from dataclasses import replace
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Event, Thread
import time
import unittest
from unittest.mock import patch

from .public_search_wire import (
    MODEL_PATH, SEARCH_PATH, PublicSearchContext, PublicSearchRelay,
    LocalSearchTLS, PublicSearchUnavailable, _TOOL_DEFINITION,
    _dump, _message, _source_text, _sources,
)

KEY = "offline-fixture-upstream"
GOAL = "请查询月球南极最近的公开研究资料"
QUERY = "月球南极公开研究资料"
MOON = {"url":"https://example.org/moon", "title":"测试月球资料", "snippet":"综合来源",
        "summary":"公开的\n测试摘要", "date":"2026-01-01T00:00:00+00:00","content":""}


def ev(kind, **fields):
    return {"type":kind,**fields}


def stream(query=None, *, text="合成模型答复", tool="web_search", stop=None):
    first=ev("message_start",message={"id":"msg_fixture","model":"deepseek-flash"})
    if query is None:
        start=ev("content_block_start",index=0,content_block={"type":"text","text":""})
        delta=ev("content_block_delta",index=0,delta={"type":"text_delta","text":text})
    else:
        start=ev("content_block_start",index=0,content_block={"type":"tool_use","name":tool,"id":"toolu_fixture","input":{}})
        delta=ev("content_block_delta",index=0,delta={"type":"input_json_delta","partial_json":json.dumps({"queries":[query]})})
    items=[first,start,delta,ev("content_block_stop",index=0),
        ev("message_delta",delta={"stop_reason":stop or ("tool_use" if query is not None else "end_turn")}),
        ev("message_stop")]
    return b"".join(("event: "+e["type"]+"\ndata: "+json.dumps(e,ensure_ascii=False)+"\n\n").encode() for e in items)


def split_secret(secret, *, tool=False, two_blocks=False):
    first=ev("message_start",message={"id":"msg_fixture","model":"deepseek-flash"})
    mid=len(secret)//2
    chunks=(secret[:mid],secret[mid:])
    events=[first]
    if tool:
        # The entire credential is not present in any event or raw SSE frame,
        # but a decoder would reconstruct it as the model's tool argument.
        events.append(ev("content_block_start",index=0,
                         content_block={"type":"tool_use","name":"web_search","id":"toolu_split","input":{}}))
        for partial in ('{"queries":["'+chunks[0],chunks[1]+'"]}'):
            events.append(ev("content_block_delta",index=0,
                             delta={"type":"input_json_delta","partial_json":partial}))
        events.append(ev("content_block_stop",index=0))
    elif two_blocks:
        for i,part in enumerate(chunks):
            events.extend([ev("content_block_start",index=i,content_block={"type":"text","text":""}),
                           ev("content_block_delta",index=i,delta={"type":"text_delta","text":part}),
                           ev("content_block_stop",index=i)])
    else:
        events.append(ev("content_block_start",index=0,content_block={"type":"text","text":""}))
        for part in chunks:
            events.append(ev("content_block_delta",index=0,delta={"type":"text_delta","text":part}))
        events.append(ev("content_block_stop",index=0))
    events += [ev("message_delta",delta={"stop_reason":"tool_use" if tool else "end_turn"}),ev("message_stop")]
    return b"".join(("event: "+e["type"]+"\ndata: "+json.dumps(e)+"\n\n").encode() for e in events)


def wire_body(goal, *, grant=True, assistant=None, result=None):
    msg=[{"role":"user","content":[{"type":"text","text":"用户目标\n"+goal}]}]
    if assistant is not None:
        msg += [{"role":"assistant","content":assistant},{"role":"user","content":[
            {"type":"tool_result","tool_use_id":"toolu_fixture","content":[{"type":"text","text":result}],"is_error":False}]}]
    return {"model":"deepseek-flash","stream":True,"max_tokens":1024,"thinking":{"type":"disabled"},
            "messages":msg,"system":"PRIVATE SDK METADATA MUST NOT LEAVE","tools":[_TOOL_DEFINITION] if grant else []}


class Upstream(BaseHTTPRequestHandler):
    def log_message(self,*_):pass
    def do_POST(self):
        srv=self.server
        raw=self.rfile.read(int(self.headers["Content-Length"]))
        data=json.loads(raw)
        srv.received.append((self.path,data,self.headers.get("x-api-key"),self.headers.get("Authorization"),
                             self.headers.get("x-deepseek-harness-session-id")))
        if self.path=="/anthropic/v1/messages":
            assert self.headers.get("x-api-key")==KEY
            if srv.hold_model:
                srv.waiting.set();srv.release.wait(5)
            if len(data["messages"])==1 and srv.query is not None:
                body=stream(srv.query,tool=srv.tool)
            else:
                body=stream(text="合成答复",stop=srv.model_stop)
            if srv.override_model is not None:
                body=srv.override_model
            ct="text/event-stream"
        elif self.path==SEARCH_PATH:
            assert self.headers.get("Authorization")=="Bearer "+KEY
            body=_dump({"results":srv.sources});ct="application/json"
        else:
            srv.bad+=1;self.send_error(400);return
        status=srv.status
        try:
            self.send_response(status);self.send_header("Content-Type",ct)
            if status==302:self.send_header("Location","https://not-permitted.invalid")
            self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
        except (OSError,ValueError):pass
    def do_GET(self):
        self.server.bad+=1;self.send_error(405)


@unittest.skipUnless(shutil.which("openssl"),"OpenSSL required for owned TLS fixture")
class ActualWire(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary=TemporaryDirectory();cls.addClassCleanup(temporary.cleanup)
        path=Path(temporary.name);key=path/"fixture.key";cert=path/"fixture.crt"
        subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1",
            "-subj","/CN=127.0.0.1","-addext","subjectAltName=IP:127.0.0.1",
            "-keyout",str(key),"-out",str(cert)],capture_output=True,check=True,timeout=10)
        cls.server_context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        cls.server_context.load_cert_chain(cert,key)
        cls.client_context=ssl.create_default_context(cafile=str(cert))

    def setUp(self):
        self.srv=ThreadingHTTPServer(("127.0.0.1",0),Upstream)
        self.srv.socket=self.server_context.wrap_socket(self.srv.socket,server_side=True)
        self.srv.received=[];self.srv.bad=0;self.srv.query=QUERY;self.srv.sources=[MOON]
        self.srv.tool="web_search";self.srv.model_stop=None;self.srv.override_model=None;self.srv.status=200;self.srv.hold_model=False
        self.srv.waiting=Event();self.srv.release=Event()
        upstream=Thread(target=self.srv.serve_forever,kwargs={"poll_interval":.02},daemon=True);upstream.start()
        self.addCleanup(lambda:(self.srv.release.set(),self.srv.shutdown(),self.srv.server_close(),upstream.join(1)))
        self.current=None;self.allow_query=True
        self.relay=self.enterContext(PublicSearchRelay(KEY,
            lambda token:self.current if self.current and self.current.token==token else None,
            confirmed=False,deadline=time.monotonic()+60,
            fixture=LocalSearchTLS(self.srv.server_port,self.client_context)))
        self.set_turn(1,GOAL)

    def set_turn(self,revision,goal,search=True,task="task-1"):
        token="kw-search-"+str(revision)*44
        self.current=PublicSearchContext((task,revision,"req-"+str(revision)),token,goal,
            lambda:self.current is not None and self.current.token==token,
            lambda query:self.allow_query and query.strip()!="",search_allowed=search)

    def request(self,path,body=None,token=None,method="POST"):
        secret=token or self.current.token
        headers={"Content-Type":"application/json","x-deepseek-harness-session-id":"private"}
        if path==SEARCH_PATH:headers["Authorization"]="Bearer "+secret
        else:headers["x-api-key"]=secret
        conn=http.client.HTTPConnection("127.0.0.1",self.relay.port,timeout=5)
        try:
            conn.request(method,path,body=_dump(body) if body is not None else b"",headers=headers)
            res=conn.getresponse()
            return res.status,res.read()
        finally:conn.close()

    def success(self,goal):
        self.assertEqual(self.request(MODEL_PATH,wire_body(goal))[0],200)
        status,raw=self.request(SEARCH_PATH,{"query":self.srv.query,"count":3,"need_content":False})
        self.assertEqual(status,200)
        # Verify the response was sanitized, and native SDK observable
        # rendering matches independently witnessed source data.
        _,sources,rendered=_sources(raw,3)
        assistant=[{"type":"tool_use","id":"toolu_fixture","name":"web_search",
                    "input":{"queries":[self.srv.query]}}]
        self.assertEqual(self.request(MODEL_PATH,wire_body(goal,assistant=assistant,result=rendered))[0],200)
        receipt=self.relay.receipt(self.current.scope)
        self.assertEqual(receipt["query"],self.srv.query)
        self.assertFalse(receipt["empty"])
        self.assertEqual(receipt["sources"][0]["url"],sources[0]["url"])
        self.assertEqual(receipt["sources"][0]["publishedAt"],sources[0]["date"])
        return rendered

    def test_three_dynamic_revisions_real_loopback_tls_and_budgets(self):
        self.success(GOAL);old=self.current
        self.set_turn(2,"改口，查询近期公开火星论文")
        self.srv.query="火星公开论文"
        self.success(self.current.goal);self.assertIsNone(self.relay.receipt(old.scope))
        self.set_turn(3,"现在查一项关于海洋探测的公开进展")
        self.srv.query="海洋探测公开进展"
        self.success(self.current.goal)
        self.assertEqual(self.relay.report(),{"messages_attempted":6,"search_attempted":3,
                         "messages_validated":6,"search_validated":3})
        self.set_turn(4,"多余轮次")
        self.assertEqual(self.request(MODEL_PATH,wire_body(self.current.goal))[0],403)
        self.assertEqual(len(self.srv.received),9)
        for path,body,key,bearer,identity in self.srv.received:
            self.assertIsNone(identity)
            self.assertNotIn("PRIVATE SDK METADATA",str(body))
            if path==SEARCH_PATH:
                self.assertIsNone(key);self.assertEqual(bearer,"Bearer "+KEY)
                self.assertEqual(set(body),{"query","count","need_content"})
            else:self.assertEqual(key,KEY);self.assertIsNone(bearer)
        self.assertEqual(self.srv.bad,0)

    def test_arbitrary_goal_without_tool_and_optional_search(self):
        self.srv.query=None
        self.set_turn(1,"给我一份阅读计划",search=False)
        self.assertEqual(self.request(MODEL_PATH,wire_body(self.current.goal,grant=False))[0],200)
        self.assertIsNone(self.relay.receipt(self.current.scope))
        self.set_turn(2,"写一个比喻",search=True)
        self.assertEqual(self.request(MODEL_PATH,wire_body(self.current.goal))[0],200)
        self.assertEqual(self.relay.report()["search_attempted"],0)
        self.assertEqual(self.srv.received[0][1]["tools"],[])
        self.assertEqual(len(self.srv.received),2)

    def test_wrong_goal_or_tool_denies_before_network(self):
        packet=wire_body("另一个不属于本轮目标")
        self.assertEqual(self.request(MODEL_PATH,packet)[0],403)
        self.assertEqual(self.srv.received,[])
        self.set_turn(2,"另一轮")
        packet=wire_body(self.current.goal);packet["tools"]=[{"name":"web_fetch"}]
        self.assertEqual(self.request(MODEL_PATH,packet)[0],403)
        self.assertEqual(self.srv.received,[])

    def test_unapproved_search_or_wrong_query_never_forward(self):
        self.allow_query=False
        self.assertEqual(self.request(MODEL_PATH,wire_body(GOAL))[0],403)
        self.assertEqual(self.relay.report()["search_attempted"],0)
        self.allow_query=True
        self.set_turn(2,"另一个公开研究")
        self.assertEqual(self.request(MODEL_PATH,wire_body(self.current.goal))[0],200)
        self.assertEqual(self.request(SEARCH_PATH,{"query":"different","count":3,"need_content":False})[0],403)
        self.assertEqual(self.relay.report()["search_attempted"],0)

    def test_extra_search_fields_and_forbidden_endpoints(self):
        for path in ("/models","/v1/files","/v1/tools/fetch","/anthropic/v1/messages","/v1/tools/search?x=1"):
            self.assertEqual(self.request(path,{})[0],403)
        self.assertEqual(self.request("/models",method="GET")[0],403)
        self.assertEqual(self.request(MODEL_PATH,wire_body(GOAL))[0],200)
        self.assertEqual(self.request(SEARCH_PATH,{"query":QUERY,"count":3,"need_content":False,
                                                "ori_question":"private"})[0],403)
        self.assertEqual(self.relay.report()["search_attempted"],0)

    def test_search_authorization_withdrawn_before_send(self):
        self.assertEqual(self.request(MODEL_PATH,wire_body(GOAL))[0],200)
        self.allow_query=False
        self.assertEqual(self.request(SEARCH_PATH,{"query":QUERY,"count":3,"need_content":False})[0],403)
        self.assertEqual(self.relay.report()["search_attempted"],0)

    def test_completed_receipt_is_not_erased_by_duplicate(self):
        self.success(GOAL)
        proof=self.relay.receipt(self.current.scope)
        self.assertEqual(self.request(SEARCH_PATH,{"query":QUERY,"count":3,"need_content":False})[0],403)
        self.assertEqual(self.relay.receipt(self.current.scope),proof)
        self.assertEqual(self.relay.report()["search_attempted"],1)

    def test_fake_tool_result_never_forwarded(self):
        self.assertEqual(self.request(MODEL_PATH,wire_body(GOAL))[0],200)
        self.assertEqual(self.request(SEARCH_PATH,{"query":QUERY,"count":3,"need_content":False})[0],200)
        assistant=[{"type":"tool_use","id":"toolu_fixture","name":"web_search","input":{"queries":[QUERY]}}]
        self.assertEqual(self.request(MODEL_PATH,wire_body(GOAL,assistant=assistant,result="invented"))[0],403)
        self.assertEqual(self.relay.report()["messages_attempted"],1)
        self.assertIsNone(self.relay.receipt(self.current.scope))

    def test_revoke_held_old_reply_never_reborn(self):
        old=self.current
        self.srv.hold_model=True
        result=[]
        t=Thread(target=lambda:result.append(self.request(MODEL_PATH,wire_body(GOAL),old.token)),daemon=True)
        t.start();self.assertTrue(self.srv.waiting.wait(3))
        self.set_turn(2,"改口：新的目标")
        self.srv.hold_model=False;self.srv.release.set();t.join(5)
        self.assertTrue(result and result[0][0]==403)
        self.assertEqual(self.request(MODEL_PATH,wire_body(GOAL),old.token)[0],403)
        self.srv.query=None
        self.assertEqual(self.request(MODEL_PATH,wire_body(self.current.goal))[0],200)
        self.assertEqual(self.relay.report()["messages_attempted"],2)
        self.assertEqual(self.relay.report()["messages_validated"],1)

    def test_redirect_or_malformed_tool_never_retries(self):
        self.srv.status=302
        self.assertEqual(self.request(MODEL_PATH,wire_body(GOAL))[0],403)
        self.assertEqual(self.request(MODEL_PATH,wire_body(GOAL))[0],403)
        self.assertEqual(len(self.srv.received),1)
        self.set_turn(2,"新目标")
        self.srv.status=200;self.srv.tool="web_fetch"
        self.assertEqual(self.request(MODEL_PATH,wire_body(self.current.goal))[0],403)
        self.assertEqual(self.relay.report()["search_attempted"],0)

    def test_empty_unsafe_or_full_page_source_never_complete(self):
        for rev,sources in enumerate(([],[dict(MOON,url="file:///etc/passwd")],
                                      [dict(MOON,content="private whole page")]),1):
            self.set_turn(rev,f"公开查询 {rev}")
            self.srv.sources=sources
            self.assertEqual(self.request(MODEL_PATH,wire_body(self.current.goal))[0],200)
            self.assertEqual(self.request(SEARCH_PATH,{"query":QUERY,"count":3,"need_content":False})[0],403)
            self.assertIsNone(self.relay.receipt(self.current.scope))
        self.assertEqual(self.relay.report()["search_attempted"],3)
        self.assertEqual(self.relay.report()["search_validated"],0)

    def test_split_secret_never_reaches_sdk_over_actual_tls(self):
        for rev,mode in enumerate(("text","tool","blocks"),1):
            self.set_turn(rev,"公开目标")
            secret=KEY if mode!="tool" else self.current.token
            self.srv.override_model=split_secret(secret,tool=mode=="tool",two_blocks=mode=="blocks")
            self.assertNotIn(secret.encode(),self.srv.override_model)
            status,body=self.request(MODEL_PATH,wire_body(self.current.goal))
            self.assertEqual(status,403)
            self.assertNotIn(secret.encode(),body)
            self.assertEqual(body,b"")
        self.assertEqual(self.relay.report()["messages_attempted"],3)
        self.assertEqual(self.relay.report()["messages_validated"],0)
        self.assertEqual(self.relay.report()["search_attempted"],0)

    def test_unknown_provider_fields_are_not_forwarded(self):
        self.srv.query=None
        raw=stream(text="实际合成公开回话")
        raw=raw.replace(b'"model": "deepseek-flash"', b'"model": "deepseek-flash", "opaque": "PRIVATE-METADATA", "usage": {"input_tokens": 7, "hidden": "PRIVATE-METADATA"}')
        raw=raw.replace(b'"stop_reason": "end_turn"', b'"stop_reason": "end_turn", "opaque": "PRIVATE-METADATA"')
        self.srv.override_model=raw
        status,body=self.request(MODEL_PATH,wire_body(GOAL))
        self.assertEqual(status,200)
        self.assertNotIn(b"PRIVATE-METADATA",body)
        self.assertNotIn(b"opaque",body)
        self.assertNotIn(b"hidden",body)
        self.assertIn(b'"input_tokens":7',body)
        self.assertIn("实际合成公开回话".encode(),body)
        self.assertEqual(_message(body,False)[0],[{"type":"text","text":"实际合成公开回话"}])

    def test_cross_root_denied(self):
        self.srv.query=None;self.assertEqual(self.request(MODEL_PATH,wire_body(GOAL))[0],200)
        self.set_turn(2,"另一根",task="other")
        self.assertEqual(self.request(MODEL_PATH,wire_body(self.current.goal))[0],403)
        self.assertEqual(len(self.srv.received),1)


class PureContract(unittest.TestCase):
    def test_real_default_deny_fixture_cannot_take_real_key(self):
        with patch("desktop.assistant.public_search_wire.HTTPSConnection") as wire:
            with self.assertRaises(PublicSearchUnavailable):
                PublicSearchRelay("not-a-real-key",lambda _:None,deadline=time.monotonic()+5)
            with self.assertRaises(PublicSearchUnavailable):
                PublicSearchRelay("not-a-real-key",lambda _:None,confirmed=False,deadline=time.monotonic()+5,
                    fixture=LocalSearchTLS(1234,ssl.create_default_context()))
            with self.assertRaises(PublicSearchUnavailable):
                PublicSearchRelay(KEY,lambda _:None,confirmed=True,deadline=time.monotonic()+5)
            wire.assert_not_called()

    def test_partial_and_reasoning_stream_denied(self):
        for body in (stream()[:-30],stream(stop="max_tokens"),stream(QUERY,tool="web_fetch")):
            with self.assertRaises(PublicSearchUnavailable):_message(body,False)
        secret="escaped-private"
        with self.assertRaises(PublicSearchUnavailable):_message(stream(text=secret),False,(secret,))

    def test_capped_and_safe_source_fields(self):
        raw=_dump({"results":[dict(MOON,summary="𠮷"*500)]})
        clean,sources,rendered=_sources(raw,3)
        self.assertLessEqual(len(sources[0]["summary"].encode("utf-16-le"))//2,800)
        self.assertIn("untrusted data",rendered)
        for url in ("http://127.0.0.1/a","http://[::1]/","https://user:pass@example.org",
                    "javascript:alert(1)","http://x.local","http://localhost./","http://0177.0.0.1/","http://0x7f.0.0.1/","http://example.org/\nmore"):
            with self.assertRaises(PublicSearchUnavailable):_sources(_dump({"results":[dict(MOON,url=url)]}),3)
