"""Original authenticated session startup and explicit direct Host claim.

Synthetic local transport, synthetic credential marker, actual original
DeepSeek provider strict SSE over MockTransport. No network/real devices.
"""
import asyncio,json,os,time,unittest,tempfile
from unittest.mock import patch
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
        await self.s.create({"modes":["dry-run","guide"],"mode":"guide","platform":"linux",
            "capture":"screen","capabilities":[],"displays":[{"id":1}]})
        self.assertIsNotNone(self.s._direct_owner_runtime)
        self.assertEqual(self.config.key_envs["deepseek"],[KEY_SLOT])
        self.assertIsNone(self.s._first_provider_relay)

    async def event(self,op):
        while True:
            item=await asyncio.wait_for(self.ws.messages.get(),1.)
            if item.get("type")==EVENT and item["data"].get("op")==op:return item["data"]
    async def send(self,data):
        return await self.s.receive(json.dumps({"type":EVENT,"data":data}))
    def header(self,seq,allowed,scope="none",input_scope="none",dsh=None):
        b=Binding("profile","task-"+str(seq),1,"utter-"+str(seq),1,1,1,4,format(seq,"032x"),
            NAME,time.monotonic_ns()+3_000_000_000,"synthetic")
        g=direct_grant(CONFIGURATION,dsh,scope,input_scope,allowed)
        return b,reserve_message(b,request_seq=seq,clock_ref=CLOCK,want_frame=scope!="none",direct=g)
    async def submit(self,b,h):
        await self.send(h);r=await self.event("reserved")
        await self.send(request_message(h,r,b.final_text))
        self.assertEqual((await self.event("submitted"))["op"],"submitted")
        return r,await self.event("receipt")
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
        self.enterContext(patch.dict(os.environ,{"HOME":home,DIRECT_MARKER:"1",GENERATION_SLOT:"4",CLOCK_SLOT:CLOCK,
            CAP_SLOT:"512",KEY_SLOT:"synthetic-test-only"},clear=True))
        self.enterContext(patch("computer_engine.runtime.direct_owner_bootstrap.local_clock_ref",return_value=CLOCK))
        self.enterContext(patch("computer_engine.runtime.native_frame_factory.local_clock_ref",return_value=CLOCK))
        self.enterContext(patch.object(httpx.AsyncHTTPTransport,"handle_async_request",side_effect=AssertionError("no external HTTP allowed")))
        self.config=Config(provider=NAME,decider="local",stt="off",base_urls={"deepseek":BASE_URL},
            max_tokens=512,app_response_timeout_s=.15,max_turns=2,log_sessions=False,app_notes=False)
        self.ws=WS();self.s=ComputerSession(self.config,self.ws);self.s.owner=True;self.s.owner_proof="synthetic-original-owner-proof"
        self.addAsyncCleanup(self.s.close)
        self.posts=[];self.commands=[];self.seq=0;self.at=10.
        self.effect_started=asyncio.Event();self.effect_wait=None;self.route_override=None
        async def frame(color,at):
            self.at=at;self.seq+=1;s=self.s
            await s.receive(HEADER.pack(1,at+.01,self.seq)+jpeg(color))
            g=dict(v=1,native_session=s.id,seq=self.seq,display=1,scope_kind="screen",scope_ref="b"*64,
                source_ref="c"*64,source_kind="x11_sync",clock_ref=CLOCK,capture_epoch=1,layout_revision=1,
                source_size=[320,180],frame_size=[320,180],region=[0.,0.,320.,180.],width_cap=1280,
                captured_mono_ns=time.monotonic_ns()-100,buffer_observed_ns=None,buffer_seq=None,native_captured=at)
            await s.receive(json.dumps(dict(type="media.frame.meta",id="fixture",session=s.id,ts=at+.02,
                data=dict(seq=self.seq,width=320,height=180,display=1,scale=1.,captured=at,kouwen_geometry=g))))
        async def send(raw):
            m=json.loads(raw);self.ws.messages.put_nowait(m)
            if m["type"]!="computer.commands":return
            for cmd in m["data"]["cmds"]:
                self.commands.append(cmd)
                at=self.at+.05
                await self.s.receive(json.dumps(dict(type="computer.command.results",id="fixture",session=self.s.id,ts=at,
                    data={"results":[dict(cmd_id=cmd["cmd_id"],ok=True,at=at)]})))
                if cmd["line"].startswith("click"):await frame("red",at+.10)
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
                text=self.route_override or '{"v":1,"route":"C","relation":"new","goal":"synthetic fixture","proposal":"click 500 500"}\n'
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
            return httpx.Response(200,headers={"content-type":"text/event-stream"},content=sse(text))
        self.client=httpx.AsyncClient(transport=httpx.MockTransport(http))
        self.addAsyncCleanup(self.client.aclose)
        self.enterContext(patch.object(_http,"client",return_value=self.client))
        await self.s.create({"modes":["dry-run","drive"],"mode":"drive","drive_consent":True,"platform":"linux",
            "capture":"screen","capabilities":[CAPABILITY],"displays":[{"id":1,"x":0,"y":0,"width":320,"height":180}]})
        self.s.state={"held":[]}
        await frame("blue",self.at)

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

    # Base text tests use a distinct text-only fixture; do not inherit them
    # into this explicitly visual fixture.
    test_real_direct_A_no_brain_no_legacy_model_path=None
    test_visual_not_available_never_sends_text_only=None
    test_unreviewed_or_stale_grant_never_sends=None
    test_direct_D_claim_only_original_Host_executes=None

if __name__=="__main__":unittest.main()
