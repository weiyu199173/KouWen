"""Real original SessionBrain / Ring / WireSink, in-memory safe fixture.

Root's concrete DirectPermit bootstrap is exercised separately; this suite
supplies a deliberately synthetic private permit and uses actual strict SSE
via httpx MockTransport, actual media.FrameMeta/factory and native ACK wire.
No real network, screen, input, OS permission, credential, external provider
or persisted user grant is read. Test does not patch the production gate.
"""
from __future__ import annotations
import tempfile
import asyncio,base64,hashlib,json,os,time,types,sys,unittest
from dataclasses import asdict
from io import BytesIO
from unittest.mock import patch
import httpx
from PIL import Image
from freefall.config import Config
from freefall.decide.structured import StructuredDecider
from freefall.providers import _http
from freefall.providers.deepseek import DeepSeekProvider
from freefall.server.session import HEADER
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.native_frame_factory import CAPABILITY
from computer_engine.runtime.first_decision import FirstDecisionAttempt
from computer_engine.runtime.first_decision_ipc import (digest,direct_accept_payload,direct_grant,reserve_message)
from computer_engine.runtime.unified_route import Authority,Binding
from computer_engine.runtime.direct_first_provider import (CONFIGURATION,NAME,ENDPOINT,BASE_URL,
    KEY_SLOT,DirectFirstDeepSeekProvider,DirectFirstReceiver)
from computer_engine.runtime.c_scheduler import CExecutionBarrier
from computer_engine.runtime.direct_c_scheduler import DirectCScheduler
from computer_engine.runtime.direct_action_effect import EFFECT_NAME,VERIFIED,UNKNOWN

CLOCK="linux-monotonic:"+"1"*64
def jpeg(color):
    b=BytesIO();Image.new("RGB",(320,180),color).save(b,format="JPEG")
    return b.getvalue()

def sse(content,complete=True):
    def chunk(delta,reason=None):
        return "data: "+json.dumps({"choices":[{"index":0,"delta":delta,"finish_reason":reason}]})+"\n\n"
    return chunk({"role":"assistant","content":content})+(chunk({},"stop")+"data: [DONE]\n\n" if complete else "")

class FixtureEffectProvider(DirectFirstDeepSeekProvider):
    # Synthetic only: force original strict two-frame SSE completion. The
    # real owner bootstrap supplies its guarded effect-only provider.
    async def stream(self,messages,*,images=(),tools=(),max_tokens=800,full_completion=False):
        if not self._check():raise ValueError("fixture recipient retired")
        async for delta in DeepSeekProvider.stream(self,messages,images=images,tools=tools,
                  max_tokens=max_tokens,full_completion=True):
            yield delta

class FixturePermit:
    """Explicit test-only counterpart; never installed in production."""
    def __init__(self,owner,binding,lease,grant):
        self.owner=owner;self.binding=binding;self.lease=lease;self.grant=grant
        # Match the production private owner witness explicitly; these
        # legacy scheduler fixtures intentionally exercise unrestricted
        # existing software behavior rather than the new C1-only mode.
        self.runtime=types.SimpleNamespace(selection=types.SimpleNamespace(c_trial=None))
        self.header=reserve_message(binding,"",request_seq=1,clock_ref=CLOCK,
                  context_allowed=False,want_frame=True,direct=grant)
        self.native_ref=None;self.phase="prepared";self.accepted=None
        self._c3_unknown_revision=None;self._c3_intent_release=None
        self.decider=None;self.revoked=False;self.bad_recipient=False
        self.provider=DirectFirstDeepSeekProvider(owner.cfg,DirectFirstReceiver(),self.live)
    def live(self):return self.request_current() or self.execution_current()
    def request_current(self):
        return not self.revoked and self.phase in ("prepared","accepted") and time.monotonic_ns()<self.binding.deadline_ns
    def execution_current(self):
        return not self.revoked and self.phase=="transferred" and self.native_ref is not None
    def make_effect_decider(self,brain):
        if self.bad_recipient:return None
        self.decider=StructuredDecider(FixtureEffectProvider(self.owner.cfg,DirectFirstReceiver(),self.live))
        return self.decider
    def visual_recipient_current(self,brain):
        return not self.bad_recipient and self.live() and brain.decider is self.decider
    def retire(self,reason="retired"):self.phase="retired"

class Wire:
    def __init__(self,fixture):
        self.f=fixture;self.commands=[];self.events=[]
    async def send(self,data):
        m=json.loads(data);self.events.append(m)
        if m["type"]!="computer.commands":return
        for cmd in m["data"]["cmds"]:
            self.commands.append(cmd)
            at=self.f.at+.05
            await self.f.s.receive(json.dumps(dict(type="computer.command.results",id="fixture",session=self.f.s.id,
                 ts=at,data={"results":[dict(cmd_id=cmd["cmd_id"],ok=True,at=at)]})))
            if cmd["line"].startswith(("click","press","scroll","type","open")):
                await self.f.frame("red",at+.10)

class DirectC(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        home=self.enterContext(tempfile.TemporaryDirectory())
        self.env=self.enterContext(patch.dict(os.environ,{"HOME":home,KEY_SLOT:"fixture-not-real"},clear=True))
        self.enterContext(patch("computer_engine.runtime.native_frame_factory.local_clock_ref",return_value=CLOCK))
        synthetic=types.ModuleType("computer_engine.runtime.direct_owner_bootstrap")
        synthetic.DirectPermit=FixturePermit
        self.enterContext(patch.dict(sys.modules,{"computer_engine.runtime.direct_owner_bootstrap":synthetic}))
        self.at=10.;self.seq=0;self.wire=Wire(self)
        self.s=ComputerSession(Config(provider=NAME,decider="local",stt="fake",app_notes=False,log_sessions=False,
            max_turns=2,app_response_timeout_s=.12,coordinate_space="norm1000",max_tokens=512,
            key_envs={"deepseek":[KEY_SLOT]},base_urls={"deepseek":BASE_URL}),ws=self.wire)
        s=self.s;s.owner=True;s.platform="linux";s.mode="drive";s.modes={"drive"}
        s.capture_mode="screen";s.consent=True;s.display=1;s.displays={1:{"id":1}}
        s.capabilities={CAPABILITY};s.state={"held":[]}
        self.addAsyncCleanup(s.close)
        await self.frame("blue",self.at);self.factory=s.bind_native_frame_factory(7,CLOCK)
        self.assertIsNotNone(self.factory.latest)
        self.requests=[];self.effect=VERIFIED;self.cut_effect=False;self.proposal="click 500 500"
        self.client=await self.enterAsyncContext(httpx.AsyncClient(transport=httpx.MockTransport(self.respond)))
        self.enterContext(patch.object(_http,"client",return_value=self.client))

    async def frame(self,color,at):
        self.at=at;self.seq+=1
        s=self.s;data=jpeg(color)
        await s.receive(HEADER.pack(1,at+.01,self.seq)+data)
        g=dict(v=1,native_session=s.id,seq=self.seq,display=1,scope_kind="screen",scope_ref="b"*64,
            source_ref="c"*64,source_kind="x11_sync",clock_ref=CLOCK,capture_epoch=1,layout_revision=1,
            source_size=[320,180],frame_size=[320,180],region=[0.,0.,320.,180.],width_cap=1280,
            captured_mono_ns=time.monotonic_ns()-100,buffer_observed_ns=None,buffer_seq=None,native_captured=at)
        d=dict(seq=self.seq,width=320,height=180,display=1,scale=1.,captured=at,kouwen_geometry=g)
        await s.receive(json.dumps(dict(type="media.frame.meta",id="fixture",session=s.id,ts=at+.02,data=d)))
        return data

    async def respond(self,req):
        self.assertEqual(str(req.url),ENDPOINT)
        body=json.loads(await req.aread());self.requests.append(body)
        content=body["messages"][-1]["content"]
        if isinstance(content,list):
            payload=next(x["text"] for x in content if x["type"]=="text")
            images=[x["image_url"]["url"] for x in content if x["type"]=="image_url"]
        else:payload=content;images=[]
        try:questions=json.loads(payload)["questions"]
        except (ValueError,KeyError,TypeError):questions=None
        if questions is None:
            self.assertEqual(len(images),1)
            result=json.dumps(dict(v=1,route="C",relation="new",goal="fixture",proposal=self.proposal))+"\n"
            return httpx.Response(200,headers={"content-type":"text/event-stream"},content=sse(result))
        self.assertEqual([q["name"] for q in questions][-1],EFFECT_NAME)
        self.assertEqual(len(images),2)
        self.assertEqual(images[0],"data:image/jpeg;base64,"+base64.b64encode(jpeg("blue")).decode())
        self.assertEqual(images[1],"data:image/jpeg;base64,"+base64.b64encode(jpeg("red")).decode())
        rows=[]
        for q in questions:
            r=dict(name=q["name"],type=q["type"])
            if q["name"]==EFFECT_NAME:r["choice"]=self.effect
            else:r["probability"]=.99 if q["name"]=="step_done" else 0.
            rows.append(r)
        return httpx.Response(200,headers={"content-type":"text/event-stream"},
             content=sse(json.dumps({"answers":rows}),not self.cut_effect))

    async def decision(self):
        b=Binding("profile","task",1,"utterance",1,1,3,7,"d"*32,NAME,time.monotonic_ns()+10_000_000_000,
                 "fixture click",frame_identity=self.factory.latest)
        p=None
        authority=lambda:Authority(b,model_allowed=True,image_allowed=True,computer_allowed=True,input_allowed=True,accepted_relation="new")
        lease=self.factory.lease(b,authority,max_age_ns=4_000_000_000)
        g=direct_grant(CONFIGURATION,None,"selected-display","selected-display",frozenset({("A",None),("C","new")}))
        p=FixturePermit(self.s,b,lease,g)
        a=FirstDecisionAttempt(b,p.provider,session=self.s,verbs=DirectCScheduler(self.s).first_verbs(p),
            frame_lease=lease,reserve_once=lambda bound,provider:bound is b and provider is p.provider,
            authority=lambda bound:authority(),
            owner_current=lambda bound,provider,session,brain,space,cap,verbs:bound is b and session is self.s and p.request_current(),
            now_ns=time.monotonic_ns,stop=asyncio.Event(),max_tokens=512)
        result=await a.run();self.assertEqual(result.status,"completed")
        r={"route":"C","relation":"new"}
        reserved={"frame_hash":digest(asdict(b.frame_identity))}
        p.accepted=direct_accept_payload(p.header,reserved,r);p.phase="accepted"
        claim=result.turn.claim(authority(),now_ns=time.monotonic_ns(),frame_current=lambda i:i==self.factory.latest)
        self.assertIsNotNone(claim)
        return p,result,claim

    async def schedule(self,p,result,claim,*,transfer=True):
        barrier=CExecutionBarrier()
        receipt=await DirectCScheduler(self.s).accept(result,claim,barrier,permit=p)
        if receipt.status=="scheduled":
            self.assertFalse(self.wire.commands)
            if transfer:p.phase="transferred";self.assertTrue(barrier.release())
            else:self.assertTrue(barrier.cancel())
            await asyncio.wait_for(receipt.job,4)
        return receipt

    def acting(self):return [x for x in self.wire.commands if not x["line"].startswith("release")]
    async def test_exact_single_original_click_and_independent_effect_same_request(self):
        p,r,c=await self.decision();receipt=await self.schedule(p,r,c)
        self.assertEqual(receipt.status,"scheduled")
        self.assertEqual(len(self.acting()),1);self.assertEqual(self.acting()[0]["line"],"click 160 90 left")
        self.assertEqual(len(self.requests),2) # one first brain + existing independent verify
        native=self.s.tasks.get(receipt.native_ref.native_task_id)
        self.assertEqual(native.status,"done")
        seed=self.s.last_planned[1]._kouwen_session_seed
        self.assertTrue(seed.action_ledger.ready);self.assertIsNotNone(seed._proof)
        self.assertEqual(p.phase,"retired")
    async def test_whole_task_yes_without_exact_action_effect_no_proof_no_retry(self):
        self.effect=UNKNOWN
        p,r,c=await self.decision();receipt=await self.schedule(p,r,c)
        self.assertEqual(receipt.status,"scheduled")
        self.assertEqual(len(self.acting()),1);self.assertEqual(len(self.requests),2)
        seed=self.s.last_planned[1]._kouwen_session_seed
        self.assertIsNone(seed._proof);self.assertFalse(seed.action_ledger.ready)
    async def test_truncated_visual_verdict_unknown_no_retry(self):
        self.cut_effect=True
        p,r,c=await self.decision();receipt=await self.schedule(p,r,c)
        self.assertEqual(receipt.status,"scheduled")
        self.assertEqual(len(self.acting()),1);self.assertEqual(len(self.requests),2)
        self.assertIsNone(self.s.last_planned[1]._kouwen_session_seed._proof)
    async def test_actual_transfer_failure_no_input(self):
        p,r,c=await self.decision();receipt=await self.schedule(p,r,c,transfer=False)
        self.assertEqual(receipt.status,"scheduled");self.assertFalse(self.acting());self.assertEqual(len(self.requests),1)
        self.assertEqual(p.phase,"retired")
    async def test_mismatched_recipient_or_revoked_owner_no_input(self):
        p,r,c=await self.decision();p.bad_recipient=True
        receipt=await self.schedule(p,r,c)
        self.assertEqual(receipt.status,"retired");self.assertFalse(self.acting());self.assertEqual(len(self.requests),1)
    async def test_multi_display_global_press_denied_without_focus_proof(self):
        self.proposal="press enter"
        p,r,c=await self.decision();self.s.displays[2]={"id":2}
        receipt=await self.schedule(p,r,c)
        self.assertEqual(receipt.status,"not_admitted");self.assertFalse(self.acting());self.assertEqual(len(self.requests),1)
