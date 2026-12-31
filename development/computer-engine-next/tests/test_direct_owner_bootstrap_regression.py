"""Original authenticated session startup and explicit direct Host claim.

Synthetic local transport, synthetic credential marker, actual original
DeepSeek provider strict SSE over MockTransport. No network/real devices.
"""
import asyncio,json,os,time,unittest,tempfile
from unittest.mock import patch
from dataclasses import replace
import httpx
from freefall.config import Config
from freefall.providers import _http
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.direct_first_provider import BASE_URL,KEY_SLOT,CONFIGURATION,NAME
from computer_engine.runtime.direct_owner_bootstrap import DIRECT_MARKER,GENERATION_SLOT,CLOCK_SLOT,CAP_SLOT
from computer_engine.runtime.first_decision_ipc import (EVENT,reserve_message,request_message,accept_message,direct_grant)
from computer_engine.runtime.unified_route import Binding

CLOCK="linux-monotonic:"+"a"*64

class WS:
    def __init__(self):self.messages=asyncio.Queue()
    async def send(self,raw):self.messages.put_nowait(json.loads(raw))
    async def close(self):pass

class DirectBootstrap(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        home=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ,{"HOME":home,DIRECT_MARKER:"1",GENERATION_SLOT:"4",CLOCK_SLOT:CLOCK,
            CAP_SLOT:"512",KEY_SLOT:"synthetic-test-only"},clear=True))
        self.enterContext(patch("computer_engine.runtime.direct_owner_bootstrap.local_clock_ref",return_value=CLOCK))
        self.enterContext(patch.object(httpx.AsyncHTTPTransport,"handle_async_request",side_effect=AssertionError("no external HTTP allowed")))
        self.config=Config(provider=NAME,decider="local",stt="off",base_urls={"deepseek":BASE_URL},
            max_tokens=512,log_sessions=False,app_notes=False)
        self.ws=WS();self.s=ComputerSession(self.config,self.ws);self.s.owner=True;self.s.owner_proof="synthetic-original-owner-proof"
        self.addAsyncCleanup(self.s.close)
        self.posts=[];self.response='{"v":1,"route":"A","disposition":"ready"}\nsynthetic answer'
        async def http(req):
            self.assertEqual(str(req.url),BASE_URL+"/chat/completions")
            self.assertEqual(req.headers["authorization"],"Bearer synthetic-test-only")
            self.posts.append(json.loads(await req.aread()))
            chunks=[{"choices":[{"index":0,"delta":{"content":self.response},"finish_reason":None}]},
                {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}]
            content="".join("data: "+json.dumps(c)+"\n\n" for c in chunks)+"data: [DONE]\n\n"
            return httpx.Response(200,headers={"content-type":"text/event-stream"},content=content)
        self.client=httpx.AsyncClient(transport=httpx.MockTransport(http))
        self.addAsyncCleanup(self.client.aclose)
        self.enterContext(patch.object(_http,"client",return_value=self.client))
        await self.s.create({"modes":["dry-run"],"mode":"dry-run","platform":"linux","input_backend":"dry-run",
            "capabilities":["kouwen.no-screen.v1"],"displays":[]})
        self.assertTrue(self.s._direct_no_screen)
        self.assertEqual(self.s.capture_mode,"app");self.assertEqual(self.s.displays,{})
        self.assertIsNotNone(self.s._direct_owner_runtime)
        self.assertEqual(self.config.key_envs["deepseek"],[KEY_SLOT])
        self.assertIsNone(self.s._first_provider_relay)

    async def event(self,op):
        while True:
            item=await asyncio.wait_for(self.ws.messages.get(),1.)
            if item.get("type")==EVENT and item["data"].get("op")==op:return item["data"]
    async def send(self,data):
        return await self.s.receive(json.dumps({"type":EVENT,"data":data}))
    def header(self,seq,allowed,scope="none",input_scope="none",dsh=None,target_signature=None):
        b=Binding("profile","task-"+str(seq),1,"utter-"+str(seq),1,1,1,4,format(seq,"032x"),
            NAME,time.monotonic_ns()+3_000_000_000,"synthetic")
        g=direct_grant(CONFIGURATION,dsh,scope,input_scope,allowed,target_signature=target_signature)
        return b,reserve_message(b,request_seq=seq,clock_ref=CLOCK,want_frame=scope!="none",direct=g)
    async def submit(self,b,h):
        await self.send(h);r=await self.event("reserved")
        await self.send(request_message(h,r,b.final_text))
        self.assertEqual((await self.event("submitted"))["op"],"submitted")
        return r,await self.event("receipt")
    async def test_actual_direct_v2_A_D_selected_target_no_competing_brain(self):
        from computer_engine.runtime.multi_target_route import ExecutionTarget,TargetSet
        from computer_engine.runtime.multi_target_wire import reserve_message as reserve_v2,HostTargetTransaction
        for i,route in enumerate(("D","A"),1):
            b,base=self.header(i,{("A",None),("D","new"),("D","continue")},dsh="b"*64)
            e=TargetSet(b,(
                ExecutionTarget("new",b.task_id,1,frozenset({("D","new")})),
                ExecutionTarget("t1","owned-1",2,frozenset({("D","continue")}),1,dsh_session_ref="session-"+"1"*32),
                ExecutionTarget("t2","owned-2",4,frozenset({("D","continue")}),3,dsh_session_ref="session-"+"2"*32)))
            h=reserve_v2(e,request_seq=i,clock_ref=CLOCK,direct=base["direct_grant"])
            tx=HostTargetTransaction(e,h)
            obj={"v":2,"route":route}
            if route=="A":obj["disposition"]="ready"
            else:obj.update(target="t2",relation="continue",goal="selected actual synthetic task")
            self.response=json.dumps(obj,separators=(",",":"))+"\n"+("ordinary reply" if route=="A" else "")
            with patch.object(self.s,"brain",side_effect=AssertionError("no competing Brain")):
                await self.send(h);r=await self.event("reserved")
                await self.send(tx.request(r));await self.event("submitted")
                proposal=await self.event("receipt")
                self.assertEqual(proposal["route"],route)
                a=tx.accept(proposal,now_ns=time.monotonic_ns(),current=lambda *_:True)
                await self.send(a);claimed=await self.event("claimed")
                fact=tx.claim(claimed,now_ns=time.monotonic_ns(),current=lambda *_:True)
            self.assertIsNotNone(fact);self.assertIs(fact.request_binding,b)
            if route=="A":self.assertEqual(fact.answer,"ordinary reply");self.assertIsNone(fact.execution)
            else:self.assertEqual(fact.execution.dsh_session_ref,"session-"+"2"*32)
        self.assertEqual(len(self.posts),2)
        self.assertIsNone(self.s.planning);self.assertIsNone(self.s._direct_owner_runtime.pending)

    async def test_real_direct_A_no_brain_no_legacy_model_path(self):
        for kind,d in (("input.text.append",{"text":"legacy"}),("kouwen.speech.transcript",{"id":"x","text":"legacy"}),
                       ("live.start",{}),("task.activate",{})):
            with self.assertRaises(ValueError):await self.s.receive(json.dumps({"type":kind,"data":d}))
        with self.assertRaises(ValueError):await self.s.call("act")
        self.assertIsNone(self.s.connecting)
        with patch.object(self.s,"brain",side_effect=AssertionError("no Brain for direct A")):
            b,h=self.header(1,{("A",None)})
            r,res=await self.submit(b,h)
            self.assertEqual(res["answer"],"synthetic answer")
            self.assertIsNone(self.s._direct_owner_runtime.pending.accepted)
            await self.send(accept_message(h,r,res));a=await self.event("claimed")
            self.assertEqual(a["route"],"A")
            self.assertIsNone(self.s._direct_owner_runtime.pending)
        self.assertEqual(len(self.posts),1)
        self.assertEqual(self.posts[0]["thinking"],{"type":"disabled"})
        self.assertFalse(any(isinstance(m["content"],list) and any(x.get("type")=="image_url" for x in m["content"]) for m in self.posts[0]["messages"]))
    async def test_no_screen_owner_refuses_any_frame_or_audio_bytes_and_metadata(self):
        with self.assertRaises(ValueError):await self.s.receive(b"synthetic-unapproved-media")
        with self.assertRaises(ValueError):await self.s.receive(json.dumps({"type":"media.frame.meta","data":{}}))
        self.assertEqual(self.posts,[])
    async def test_visual_not_available_never_sends_text_only(self):
        b,h=self.header(1,{("A",None)},scope="selected-display")
        await self.send(h)
        self.assertEqual((await self.event("unavailable"))["op"],"unavailable")
        self.assertEqual(self.posts,[])
    async def test_unreviewed_or_stale_grant_never_sends(self):
        b,h=self.header(1,{("A",None)})
        no=dict(h);no.pop("direct_grant")
        await self.send(no);self.assertEqual((await self.event("unavailable"))["op"],"unavailable")
        b,h=self.header(2,{("A",None)})
        h["direct_grant"]["configuration"]="b"*64
        await self.send(h);self.assertEqual((await self.event("unavailable"))["op"],"unavailable")
        self.assertEqual(self.posts,[])
    async def test_reviewed_owner_connection_hint_is_cold_once_and_cancelable(self):
        from freefall.providers import _http
        import asyncio
        entered=asyncio.Event();ended=asyncio.Event();calls=[]
        async def head(req):
            self.assertEqual(req.method,"HEAD")
            self.assertEqual(str(req.url),BASE_URL+"/")
            self.assertNotIn("authorization",req.headers);self.assertEqual(await req.aread(),b"")
            calls.append(req.method);entered.set()
            try:await asyncio.Event().wait()
            finally:ended.set()
        runtime=self.s._direct_owner_runtime
        async def hint(**changes):
            data=dict(owner_generation=4,scope_revision=2,generation=1,ordinal=1,active=True);data.update(changes)
            await self.s.receive(json.dumps({"type":"kouwen.connection.hint","data":data}))
        async with httpx.AsyncClient(transport=httpx.MockTransport(head)) as cold:
            with patch.object(_http,"client",return_value=cold),patch.dict(_http._clients,{},clear=True):
                await hint(owner_generation=5);await hint(ordinal=0);await asyncio.sleep(0)
                self.assertEqual(calls,[])
                await hint();await asyncio.wait_for(entered.wait(),1.)
                await hint();await hint(ordinal=2);await asyncio.sleep(0);self.assertEqual(calls,["HEAD"])
                await hint(ordinal=1,active=False) # stale end cannot cancel newer hint
                self.assertFalse(ended.is_set())
                await hint(ordinal=2,active=False);await asyncio.wait_for(ended.wait(),1.)
                await hint(ordinal=3);await asyncio.sleep(0)
                self.assertEqual(calls,["HEAD"]);self.assertEqual(self.posts,[])
                self.assertTrue(runtime._cold_warm_attempted)
    async def test_actual_reservation_never_waits_for_optional_warm(self):
        from freefall.providers import _http
        entered=asyncio.Event();cancelled=asyncio.Event()
        async def head(req):
            self.assertEqual(req.method,"HEAD");entered.set()
            try:await asyncio.Event().wait()
            finally:cancelled.set()
        async with httpx.AsyncClient(transport=httpx.MockTransport(head)) as cold:
            with patch.object(_http,"client",return_value=cold),patch.dict(_http._clients,{},clear=True):
                data=dict(owner_generation=4,scope_revision=2,generation=1,ordinal=1,active=True)
                await self.s.receive(json.dumps({"type":"kouwen.connection.hint","data":data}))
                await asyncio.wait_for(entered.wait(),1.)
                b,h=self.header(1,{("A",None)})
                await self.send(h);r=await self.event("reserved")
                self.assertEqual(r["op"],"reserved")
                await asyncio.wait_for(cancelled.wait(),1.)
                self.assertEqual(self.posts,[])
    async def test_direct_D_claim_only_original_Host_executes(self):
        self.response='{"v":1,"route":"D","relation":"new","goal":"synthetic task"}\n'
        b,h=self.header(1,{("A",None),("D","new")},dsh="b"*64)
        with patch.object(self.s,"brain",side_effect=AssertionError("no Brain for direct D")):
            r,res=await self.submit(b,h)
            self.assertEqual(res["route"],"D")
            await self.send(accept_message(h,r,res));a=await self.event("claimed")
            self.assertEqual(a["route"],"D");self.assertIsNone(a["dsh_session_ref"])
        self.assertEqual(len(self.posts),1)


class ActualDirectC(DirectBootstrap):
    # Reuse only the fixture helpers, not the text-only test cases.
    async def asyncSetUp(self):
        from computer_engine.runtime.native_frame_factory import CAPABILITY
        from freefall.server.session import HEADER
        from tests.test_direct_c_original_scheduler import jpeg,sse
        from computer_engine.runtime.direct_action_effect import EFFECT_NAME,VERIFIED
        home=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ,{"HOME":home,DIRECT_MARKER:"1",
            GENERATION_SLOT:str(getattr(self,"fixture_owner_generation",4)),CLOCK_SLOT:CLOCK,
            CAP_SLOT:str(getattr(self,"fixture_token_cap",512)),KEY_SLOT:getattr(self,"fixture_key","synthetic-test-only")},clear=True))
        self.enterContext(patch("computer_engine.runtime.direct_owner_bootstrap.local_clock_ref",return_value=CLOCK))
        self.enterContext(patch("computer_engine.runtime.native_frame_factory.local_clock_ref",return_value=CLOCK))
        self.enterContext(patch.object(httpx.AsyncHTTPTransport,"handle_async_request",side_effect=AssertionError("no external HTTP allowed")))
        self.config=Config(provider=NAME,decider="local",stt="off",base_urls={"deepseek":BASE_URL},
            max_tokens=512,app_response_timeout_s=.15,max_turns=2,log_sessions=False,app_notes=False,
            coordinate_space=getattr(self,"fixture_coordinate_space","norm1000"))
        self.ws=WS();self.s=ComputerSession(self.config,self.ws);self.s.owner=True;self.s.owner_proof="synthetic-original-owner-proof"
        self.addAsyncCleanup(self.s.close)
        self.posts=[];self.commands=[];self.seq=0;self.at=10.;self.relation="new";self.proposal="click 500 500";self.frame_color="red"
        self.effect_started=asyncio.Event();self.effect_wait=None;self.route_override=None
        self.half_frame_model=False;self.half_frame_effect=False
        self.witness_signature=getattr(self,"fixture_witness_signature",None)
        if self.witness_signature is None and self._testMethodName=="test_actual_signed_display_never_admits_missing_or_wrong_target":
            self.witness_signature="f"*64
        selected_display=getattr(self,"fixture_selected_display",1)
        async def frame(color,at,*,metadata=True):
            self.at=at;self.seq+=1;s=self.s
            await s.receive(HEADER.pack(1,at+.01,self.seq)+jpeg(color))
            g=dict(v=1,native_session=s.id,seq=self.seq,display=selected_display,scope_kind="screen",scope_ref="b"*64,
                source_ref="c"*64,source_kind="x11_sync",clock_ref=CLOCK,capture_epoch=1,layout_revision=1,
                source_size=[320,180],frame_size=[320,180],region=[0.,0.,320.,180.],width_cap=1280,
                captured_mono_ns=time.monotonic_ns()-100,buffer_observed_ns=None,buffer_seq=None,native_captured=at)
            if self.witness_signature is not None:
                from hashlib import sha256
                g["target_signature"]=self.witness_signature
                g["source_ref"]=sha256(f"{s.id}:{selected_display}:x11_sync:{self.witness_signature}".encode()).hexdigest()
            meta=json.dumps(dict(type="media.frame.meta",id="fixture",session=s.id,ts=at+.02,
                data=dict(seq=self.seq,width=320,height=180,display=selected_display,scale=1.,captured=at,kouwen_geometry=g)))
            if metadata:await s.receive(meta)
            return meta
        self.frame=frame
        async def send(raw):
            m=json.loads(raw);self.ws.messages.put_nowait(m)
            if m["type"]!="computer.commands":return
            for cmd in m["data"]["cmds"]:
                self.commands.append(cmd)
                at=self.at+.05
                await self.s.receive(json.dumps(dict(type="computer.command.results",id="fixture",session=self.s.id,ts=at,
                    data={"results":[dict(cmd_id=cmd["cmd_id"],ok=True,at=at)]})))
                if cmd["line"].startswith("click"):await frame(self.frame_color,at+.10)
        self.ws.send=send
        async def http(req):
            self.assertEqual(str(req.url),BASE_URL+"/chat/completions")
            body=json.loads(await req.aread());self.posts.append(body)
            content=body["messages"][-1]["content"]
            payload=next(x["text"] for x in content if x["type"]=="text")
            pictures=[x for x in content if x["type"]=="image_url"]
            data=json.loads(payload)
            if "questions" not in data:
                self.assertEqual(len(pictures),1)
                text=self.route_override or (json.dumps(dict(v=1,route="C",relation=self.relation,goal="synthetic fixture",proposal=self.proposal),separators=(",",":"))+"\n")
                if hasattr(self,"synthetic_first"):text=self.synthetic_first(data)
            else:
                self.assertEqual(len(pictures),2)
                self.effect_started.set()
                if self.effect_wait is not None:await self.effect_wait.wait()
                rows=[]
                for q in data["questions"]:
                    row=dict(name=q["name"],type=q["type"])
                    if q["name"]==EFFECT_NAME:row["choice"]=VERIFIED
                    else:row["probability"]=.99 if q["name"]=="step_done" else 0.
                    rows.append(row)
                text=json.dumps({"answers":rows})
            if (self.half_frame_effect if "questions" in data else self.half_frame_model):
                fixture=self;effect="questions" in data
                first,rest=sse(text).split("\n\n",1)
                class SplitFrameStream(httpx.AsyncByteStream):
                    async def __aiter__(stream):
                        from computer_engine.runtime.native_frame_factory import native_factory
                        meta=await frame("red" if effect else "blue",fixture.at+.15,metadata=False)
                        factory=native_factory(fixture.s)
                        fixture.assertIsNone(factory.latest)
                        fixture.assertIsNotNone(factory.scope_observation(3_000_000_000,allow_pending=True))
                        permit=fixture.s._direct_owner_runtime.executing if effect else fixture.s._direct_owner_runtime.pending
                        fixture.assertTrue(permit.provider_current())
                        yield (first+"\n\n").encode()
                        await asyncio.sleep(.01)
                        await fixture.s.receive(meta)
                        yield rest.encode()
                    async def aclose(stream):pass
                return httpx.Response(200,headers={"content-type":"text/event-stream"},stream=SplitFrameStream())
            return httpx.Response(200,headers={"content-type":"text/event-stream"},content=sse(text))
        self.client=httpx.AsyncClient(transport=httpx.MockTransport(http))
        self.addAsyncCleanup(self.client.aclose)
        self.enterContext(patch.object(_http,"client",return_value=self.client))
        from computer_engine.runtime.direct_timing import MARKER
        self.enterContext(patch.dict(os.environ,{MARKER:"1"}))
        from contextlib import redirect_stdout
        from io import StringIO
        self.timing_stdout=self.enterContext(redirect_stdout(StringIO()))
        from computer_engine.runtime.native_frame_factory import DISPLAY_WITNESS_CAPABILITY
        caps=[CAPABILITY]+([DISPLAY_WITNESS_CAPABILITY] if self.witness_signature is not None else [])
        await self.s.create({"modes":["dry-run","drive"],"mode":"drive","drive_consent":True,"platform":"linux",
            "capture":"screen","capabilities":caps,"displays":getattr(self,"fixture_displays",[{"id":1,"x":0,"y":0,"width":320,"height":180}])})
        self.s.state={"held":[]}
        await frame("blue",self.at)

    async def test_actual_direct_v2_fresh_C_uses_original_session_and_effect(self):
        from computer_engine.runtime.multi_target_route import ExecutionTarget,TargetSet
        from computer_engine.runtime.multi_target_wire import reserve_message as reserve_v2,HostTargetTransaction
        b,base=self.header(1,{("A",None),("C","new"),("D","new")},scope="selected-display",input_scope="selected-display",dsh="b"*64)
        e=TargetSet(b,(ExecutionTarget("new",b.task_id,1,frozenset({("C","new"),("D","new")})),))
        h=reserve_v2(e,request_seq=1,clock_ref=CLOCK,direct=base["direct_grant"])
        tx=HostTargetTransaction(e,h)
        self.route_override=json.dumps(dict(v=2,route="C",target="new",relation="new",goal="synthetic fixture",proposal="click 500 500"))+"\n"
        await self.send(h);r=await self.event("reserved")
        await self.send(tx.request(r));await self.event("submitted")
        proposal=await self.event("receipt")
        self.assertEqual(proposal["route"],"C");self.assertFalse(self.commands);self.assertEqual(len(self.posts),1)
        a=tx.accept(proposal,now_ns=time.monotonic_ns(),current=lambda *_:True)
        await self.send(a);claimed=await self.event("claimed")
        fact=tx.claim(claimed,now_ns=time.monotonic_ns(),current=lambda *_:True)
        self.assertIsNotNone(fact);self.assertEqual(dict(fact.native_ref)["task_id"],b.task_id)
        await asyncio.wait_for(self.s.job,5)
        self.assertEqual([c["line"] for c in self.commands if c["line"].startswith("click")],["click 160 90 left"])
        self.assertEqual(len(self.posts),2)

    async def test_actual_direct_owner_c_first_action_one_original_plan_and_exact_effect(self):
        b,h=self.header(1,{("A",None),("C","new")},scope="selected-display",input_scope="selected-display")
        r,res=await self.submit(b,h)
        self.assertEqual(res.get("route"),"C",(res.get("status"),len(self.posts)))
        self.assertFalse(self.commands)
        self.assertEqual(len(self.posts),1)
        await self.send(accept_message(h,r,res))
        reply=await self.event("claimed")
        self.assertEqual(reply["route"],"C");self.assertEqual(reply["native_ref"]["task_id"],b.task_id)
        self.assertEqual(reply["native_ref"]["phase"],"scheduled")
        await asyncio.wait_for(self.s.job,5)
        clicks=[c for c in self.commands if c["line"].startswith("click")]
        self.assertEqual(len(clicks),1);self.assertEqual(clicks[0]["line"],"click 160 90 left")
        self.assertEqual(len(self.posts),2)
        from computer_engine.runtime.direct_timing import PREFIX,checked_summary
        perf=self.s._direct_owner_runtime.metrics.snapshot()
        self.assertEqual(perf["lanes"]["first"]["counts"]["postAttempt"],1)
        self.assertEqual(perf["lanes"]["verify"]["counts"]["postAttempt"],1)
        self.assertEqual(perf["lanes"]["continuation"]["counts"]["postAttempt"],0)
        for role in ("first","verify"):
            self.assertEqual(perf["lanes"][role]["counts"]["strictVerified"],1)
            self.assertEqual(perf["lanes"][role]["samples"]["sendToHeaders"]["n"],1)
        native=perf["lanes"]["native"]
        self.assertEqual(native["counts"]["ackTrue"],1)
        self.assertEqual(native["counts"]["independentEffect"],1)
        self.assertEqual(native["counts"]["taskVerified"],1)
        self.assertEqual(native["samples"]["reserveToVerifiedTask"]["n"],1)
        self.assertEqual(native["samples"]["reserveToFirstInputIntent"]["n"],1)
        self.assertEqual(native["samples"]["ackToIndependentEffect"]["n"],1)
        await self.s.close()
        lines=[x for x in self.timing_stdout.getvalue().encode().splitlines() if x.startswith(PREFIX)]
        self.assertEqual(len(lines),1);self.assertEqual(checked_summary(lines[0]),perf)
        self.assertNotIn(b"synthetic",lines[0]);self.assertNotIn(b"base64",lines[0])
        self.assertNotIn(b"task_id",lines[0])
        perf["lanes"]["native"]["samples"]["screenshot"]="private"
        self.assertIsNone(checked_summary(PREFIX+json.dumps(perf).encode()))

    async def test_exact_stop_c_does_not_retire_independent_pending_a(self):
        self.effect_wait=asyncio.Event()
        b,h=self.header(1,{("A",None),("C","new")},scope="selected-display",input_scope="selected-display")
        r,res=await self.submit(b,h)
        await self.send(accept_message(h,r,res));claim=await self.event("claimed")
        native_id=claim["native_ref"]["native_task_id"]
        await asyncio.wait_for(self.effect_started.wait(),1.)
        b2,h2=self.header(2,{("A",None)},scope="selected-display",input_scope="selected-display")
        await self.send(h2);r2=await self.event("reserved")
        runtime=self.s._direct_owner_runtime;retained=runtime.pending
        async def stop(n):
            await self.s.receive(json.dumps({"type":"kouwen.speech.cancel","data":{"scope":"task","id":str(n)}}))
        await stop(native_id+1)
        self.assertIsNotNone(runtime.executing);self.assertIs(runtime.pending,retained)
        await stop(native_id)
        self.assertIsNone(runtime.executing);self.assertIs(runtime.pending,retained)
        self.route_override='{"v":1,"route":"A","disposition":"ready"}\nindependent reply'
        await self.send(request_message(h2,r2,b2.final_text));await self.event("submitted")
        reply=await self.event("receipt");self.assertEqual(reply["answer"],"independent reply")
        await self.send(accept_message(h2,r2,reply));self.assertEqual((await self.event("claimed"))["route"],"A")
        self.assertEqual(len([c for c in self.commands if c["line"].startswith("click")]),1)

    async def _completed_first(self):
        b,h=self.header(1,{("A",None),("C","new")},scope="selected-display",input_scope="selected-display")
        r,result=await self.submit(b,h);await self.send(accept_message(h,r,result))
        got=await self.event("claimed");await asyncio.wait_for(self.s.job,5);await asyncio.sleep(0)
        self.assertEqual(len(self.posts),2)
        return b,got["native_ref"]

    async def _follow(self,b,prior,rel):
        self.relation=rel;self.proposal="click 750 500";self.frame_color="green"
        b=replace(b,revision=2,request_id="2"*32,utterance_id="next",final_text="synthetic next",deadline_ns=time.monotonic_ns()+3_000_000_000)
        g=direct_grant(CONFIGURATION,None,"selected-display","selected-display",{("A",None),("C",rel)},prior_c=prior)
        h=reserve_message(b,request_seq=2,clock_ref=CLOCK,want_frame=True,direct=g)
        r,result=await self.submit(b,h)
        self.assertEqual(result.get("relation"),rel)
        await self.send(accept_message(h,r,result))
        return b,r,result

    async def test_verified_same_native_task_continues_without_repeating_prior_action(self):
        b,prior=await self._completed_first()
        old=self.s.last_planned
        await self._follow(b,prior,"continue")
        got=await self.event("claimed");new=got["native_ref"]
        self.assertEqual((new["native_task_id"],new["task_id"],new["revision"]),(prior["native_task_id"],prior["task_id"],2))
        await asyncio.wait_for(self.s.job,5)
        self.assertEqual([c["line"] for c in self.commands if c["line"].startswith("click")],["click 160 90 left","click 240 90 left"])
        self.assertEqual(len(self.posts),4)  # one first and one actual readback per user command
        self.assertEqual(self.s.last_planned[0],old[0])

    async def test_revise_does_not_adopt_a_changed_or_unknown_prior(self):
        b,prior=await self._completed_first();first=self.s.job
        prior=dict(prior,native_task_id=prior["native_task_id"]+1)
        await self._follow(b,prior,"revise")
        self.assertIs(first,self.s.job)
        self.assertEqual(len(self.posts),3)
        self.assertEqual(len([c for c in self.commands if c["line"].startswith("click")]),1)

    async def test_active_revise_requires_retained_final_native_release_and_exact_fresh_route(self):
        from computer_engine.runtime.native_handoff_wire import KIND
        from computer_engine.runtime.active_c_handoff import handoffs
        self.s.capabilities.add(KIND)
        started=asyncio.Event();blocked=asyncio.Event();release_requests=[];resume_requests=[]
        send=self.ws.send
        async def native_event(kind,data,at):
            return await self.s.receive(json.dumps(dict(type=kind,id="fixture",session=self.s.id,ts=at,data=data)))
        async def peer(raw):
            m=json.loads(raw)
            if m["type"]=="computer.label.updated" and m["data"].get("label")=="Thinking" and not started.is_set():
                started.set();await blocked.wait()
            if m["type"]==KIND:
                data=m["data"]
                if data["op"]=="release":
                    release_requests.append(data);return
                if data["op"]=="resume":
                    resume_requests.append(data)
                    return await native_event(KIND,dict(data,op="resume_receipt"),self.at+.01)
            return await send(raw)
        self.ws.send=peer
        b,h=self.header(1,{("A",None),("C","new")},scope="selected-display",input_scope="selected-display")
        r,res=await self.submit(b,h);await self.send(accept_message(h,r,res))
        prior=(await self.event("claimed"))["native_ref"];await asyncio.wait_for(started.wait(),1)
        old=self.s.job
        b=replace(b,revision=2,request_id="2"*32,utterance_id="changed",final_text="synthetic correction",deadline_ns=time.monotonic_ns()+5_000_000_000)
        self.relation="revise";self.proposal="click 400 400"
        g=direct_grant(CONFIGURATION,None,"selected-display","selected-display",{("A",None),("C","revise")},prior_c=prior)
        h=reserve_message(b,request_seq=2,clock_ref=CLOCK,want_frame=True,direct=g);r,res=await self.submit(b,h)
        await self.send(accept_message(h,r,res,retained_final="a"*64))
        got=await self.event("deferred");self.assertTrue(got["local_only"]);self.assertFalse(self.commands)
        async with asyncio.timeout(2):
            while not release_requests:await asyncio.sleep(.001)
        self.assertTrue(old.done());self.assertEqual(self.commands,[])
        req=release_requests[0];rb=req["binding"];at=self.at+.1
        await native_event("computer.input.nack",dict(scope="user-input",released=[],cmd_ids=[],kouwen_handoff=rb),at)
        await native_event(KIND,dict(v=1,op="release_receipt",binding=rb,receipt=dict(session=self.s.id,
            handoff_seq=rb["handoff_seq"],handoff_id=rb["handoff_id"],status="released",
            at=at,frame_floor=self.seq,cancelled_cmd_ids=[],released=[])),at)
        await self.frame("yellow",at+.1)
        ready=await self.event("reobserve");self.assertEqual((ready["status"],ready["retained_final"]),("ready","a"*64))
        self.assertEqual(len(self.posts),2);self.assertEqual(self.commands,[])
        fresh=replace(b,request_id="3"*32);h=reserve_message(fresh,request_seq=3,clock_ref=CLOCK,want_frame=True,direct=g)
        self.proposal="click 750 500";r,res=await self.submit(fresh,h);await self.send(accept_message(h,r,res,retained_final="b"*64))
        done=await self.event("claimed");self.assertEqual(done["native_ref"]["revision"],2)
        self.assertEqual(prior["native_task_id"],done["native_ref"]["native_task_id"])
        await asyncio.wait_for(self.s.job,2)
        self.assertEqual(len(resume_requests),1)
        self.assertEqual([c["line"] for c in self.commands if c["line"].startswith("click")],["click 240 90 left"])
        self.assertEqual(len(self.posts),4);self.assertFalse(handoffs(self.s))

    async def test_no_Host_retention_does_not_cancel_active_C(self):
        from computer_engine.runtime.native_handoff_wire import KIND
        self.s.capabilities.add(KIND)
        started=asyncio.Event();release=asyncio.Event();send=self.ws.send
        async def peer(raw):
            m=json.loads(raw)
            if m["type"]=="computer.label.updated" and m["data"].get("label")=="Thinking" and not started.is_set():
                started.set();await release.wait()
            return await send(raw)
        self.ws.send=peer
        b,h=self.header(1,{("A",None),("C","new")},scope="selected-display",input_scope="selected-display")
        r,res=await self.submit(b,h);await self.send(accept_message(h,r,res))
        prior=(await self.event("claimed"))["native_ref"];await asyncio.wait_for(started.wait(),1)
        old=self.s.job
        await self._follow(b,prior,"revise") # deliberately no actual retention witness
        self.assertIs(self.s.job,old);self.assertFalse(old.done());self.assertEqual(self.commands,[])
        release.set();await asyncio.wait_for(old,2)
        self.assertEqual([c["line"] for c in self.commands if c["line"].startswith("click")],["click 160 90 left"])

    async def test_acknowledged_but_not_verified_click_never_restarts_after_freeze(self):
        from computer_engine.runtime.native_handoff_wire import KIND
        self.s.capabilities.add(KIND);old_posted=asyncio.Event();blocked=asyncio.Event()
        release=asyncio.Queue();send=self.ws.send
        async def native_event(kind,data,at):
            await self.s.receive(json.dumps(dict(type=kind,id="fixture",session=self.s.id,ts=at,data=data)))
        async def peer(raw):
            m=json.loads(raw)
            if m["type"]==KIND:
                self.assertEqual(m["data"]["op"],"release");release.put_nowait(m["data"]);return
            await send(raw)
            if m["type"]=="computer.commands" and any(c["line"].startswith("click") for c in m["data"]["cmds"]):
                old_posted.set();await blocked.wait()
        self.ws.send=peer
        b,h=self.header(1,{("A",None),("C","new")},scope="selected-display",input_scope="selected-display")
        r,res=await self.submit(b,h);await self.send(accept_message(h,r,res))
        prior=(await self.event("claimed"))["native_ref"];await asyncio.wait_for(old_posted.wait(),1)
        self.assertEqual(len(self.commands),1)
        b=replace(b,revision=2,request_id="2"*32,utterance_id="change",final_text="synthetic correction",
            deadline_ns=time.monotonic_ns()+5_000_000_000)
        self.relation="revise";self.proposal="click 750 500"
        h=reserve_message(b,request_seq=2,clock_ref=CLOCK,want_frame=True,direct=direct_grant(CONFIGURATION,None,
            "selected-display","selected-display",{("A",None),("C","revise")},prior_c=prior))
        r,res=await self.submit(b,h);await self.send(accept_message(h,r,res,retained_final="a"*64))
        await self.event("deferred");req=await asyncio.wait_for(release.get(),1);rb=req["binding"];at=self.at+.1
        await native_event("computer.input.nack",dict(scope="user-input",released=[],cmd_ids=[],kouwen_handoff=rb),at)
        await native_event(KIND,dict(v=1,op="release_receipt",binding=rb,receipt=dict(session=self.s.id,
            handoff_seq=rb["handoff_seq"],handoff_id=rb["handoff_id"],status="released",
            at=at,frame_floor=self.seq,cancelled_cmd_ids=[],released=[])),at)
        await self.frame("yellow",at+.1)
        status=await self.event("reobserve")
        self.assertEqual((status["status"],status["frame_hash"]),("unverified",None))
        self.assertEqual(len(self.posts),2)
        self.assertEqual([c["line"] for c in self.commands if c["line"].startswith("click")],["click 160 90 left"])

    async def test_half_frame_during_first_and_readback_sse_preserves_single_actual_task(self):
        self.half_frame_model=True;self.half_frame_effect=True
        b,h=self.header(1,{("A",None),("C","new")},scope="selected-display",input_scope="selected-display")
        r,res=await self.submit(b,h)
        self.assertEqual(res.get("route"),"C")
        await self.send(accept_message(h,r,res));reply=await self.event("claimed")
        self.assertEqual(reply["route"],"C")
        await asyncio.wait_for(self.s.job,5)
        clicks=[c for c in self.commands if c["line"].startswith("click")]
        self.assertEqual(len(clicks),1);self.assertEqual(len(self.posts),2)
        self.assertIsNotNone(self.s.last_planned[1]._kouwen_session_seed._proof)
    async def test_half_frame_at_claim_or_new_reserve_does_not_mint_input_or_image(self):
        b,h=self.header(1,{("A",None),("C","new")},scope="selected-display",input_scope="selected-display")
        r,res=await self.submit(b,h);self.assertEqual(res.get("route"),"C")
        meta=await self.frame("blue",self.at+.15,metadata=False)
        await self.send(accept_message(h,r,res))
        self.assertFalse(self.commands)
        self.assertIsNone(self.s._direct_owner_runtime.pending)
        self.assertIsNone(self.s.current)
        b2,h2=self.header(2,{("A",None)},scope="selected-display",input_scope="selected-display")
        await self.send(h2);self.assertEqual((await self.event("unavailable"))["op"],"unavailable")
        self.assertEqual(len(self.posts),1)
        await self.s.receive(meta)
        self.assertFalse(self.commands)

    async def test_actual_selected_screen_owner_cannot_be_downgraded_to_no_screen(self):
        self.assertFalse(self.s._direct_no_screen)
        b,h=self.header(1,{("A",None)})
        await self.send(h)
        self.assertEqual((await self.event("unavailable"))["op"],"unavailable")
        self.assertEqual(self.posts,[])

    async def test_actual_signed_display_never_admits_missing_or_wrong_target(self):
        # This fixture starts with the signed physical source. Switching
        # from a previous source would correctly retire the whole owner.
        self.assertEqual(self.witness_signature,"f"*64)
        for seq,target in [(1,None),(2,"e"*64)]:
            b,h=self.header(seq,{("A",None),("C","new")},scope="selected-display",input_scope="selected-display",target_signature=target)
            await self.send(h);self.assertEqual((await self.event("unavailable"))["op"],"unavailable")
            self.assertEqual(self.posts,[]);self.assertEqual(self.commands,[])
        b,h=self.header(3,{("A",None),("C","new")},scope="selected-display",input_scope="selected-display",target_signature=self.witness_signature)
        r,res=await self.submit(b,h);self.assertEqual(res["route"],"C")
        await self.send(accept_message(h,r,res));self.assertEqual((await self.event("claimed"))["route"],"C")
        await asyncio.wait_for(self.s.job,5)
        self.assertEqual(len([c for c in self.commands if c["line"].startswith("click")]),1)

    # Base text tests use a distinct text-only fixture; do not inherit them
    # into this explicitly visual fixture.
    test_actual_direct_v2_A_D_selected_target_no_competing_brain=None
    test_no_screen_owner_refuses_any_frame_or_audio_bytes_and_metadata=None
    test_real_direct_A_no_brain_no_legacy_model_path=None
    test_visual_not_available_never_sends_text_only=None
    test_unreviewed_or_stale_grant_never_sends=None
    test_direct_D_claim_only_original_Host_executes=None
    test_reviewed_owner_connection_hint_is_cold_once_and_cancelable=None
    test_actual_reservation_never_waits_for_optional_warm=None

if __name__=="__main__":unittest.main()
