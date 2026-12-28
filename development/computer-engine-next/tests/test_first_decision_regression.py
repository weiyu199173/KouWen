"""Real original ComputerSession/SessionBrain and provider, synthetic HTTP only.

No model API, microphone, OS input, DSH Session or data from a real user.
Requires reviewed frame/route contracts, FrameLease and full SSE patch in the
prepared Freefall tree. No Brain until claimed C; any C Brain is dry-run and
only handed to a fictional seed installer, never run.
"""
import asyncio
import base64
from dataclasses import replace
from hashlib import sha256
import json
import unittest
from unittest.mock import patch

import httpx
from PIL import Image
from freefall.capture import encode_jpeg
from freefall.commands import LineParser, NORM1000
from freefall.config import Config
from freefall.providers import _http
from freefall.providers.deepseek import DeepSeekProvider
from freefall.server import session as sm
from freefall.types import Frame

from computer_engine.runtime.first_decision import FirstDecisionAttempt, action_grammar, owner_action_grammar
from computer_engine.runtime.frame_contract import FrameIdentity, FrameMapping, FrameMailbox
from computer_engine.runtime.frame_lease import FrameLease
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.unified_route import Authority, Binding

URL="https://first-decision.invalid"
VERBS=frozenset(("click","double","drag","scroll","press","type"))
def route(r,**kw):return json.dumps(dict(v=1,route=r,**kw),ensure_ascii=False)+"\n"
A=route("A",disposition="ready")+"fixture answer"
C=route("C",relation="new",goal="fixture goal",proposal="click 500 500")
D=route("D",relation="continue",goal="continue fixture")
def event(content=None,reason=None):
    d={} if content is None else {"content":content}
    return b"data: "+json.dumps({"choices":[{"index":0,"delta":d,"finish_reason":reason}]},
                              ensure_ascii=False).encode()+b"\n\n"
DONE=b"data: [DONE]\n\n"

class Stream(httpx.AsyncByteStream):
    def __init__(self,parts,stall=False):
        self.parts,self.stall=parts,stall
        self.waiting=asyncio.Event()
        self.closed=False
    async def __aiter__(self):
        for item in self.parts:yield item
        if self.stall:
            self.waiting.set()
            await asyncio.Event().wait()
    async def aclose(self):self.closed=True

class FirstDecisionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.no_external=patch.object(httpx.AsyncHTTPTransport,"handle_async_request",
                                   side_effect=AssertionError("no real HTTP"))
        self.no_external.start()
        self.s=ComputerSession(Config(provider="deepseek:deepseek-flash",decider="fake",
            stt="fake",log_sessions=False,app_notes=False,coordinate_space=NORM1000,max_tokens=512))
        self.addAsyncCleanup(self.s.close)
        # Fictional authentication result on the actual session owner lane.
        # Real native handshake authorization is separately tested; no grant
        # is loaded from a user profile or from a renderer in this fixture.
        self.s.owner=True
        self.s.platform="linux"
        self.provider=DeepSeekProvider("deepseek-flash","fixture-not-a-real-key",URL)
        # Synthetic actual provider reservation from the independent owner,
        # not from a speculative Brain factory or credential store.
        self.provider.strict_action_stream=True
        self.assertIsNone(self.s.planning)
        jpg=encode_jpeg(Image.new("RGB",(320,180),"blue"))
        self.frame=self.s.ring.push(Frame(jpg,320,180,0.0,
                                     meta={"meta_received":True,"captured":10.0,"client_ts":10.01}))
        self.ident=FrameIdentity(1,1,"scope","source","clock",self.frame.seq,10,
              FrameMapping("display",1,640,360,320,180,(0,0,640,360)),sha256(jpg).hexdigest())
        self.box=FrameMailbox(self.ident.epoch)
        self.assertTrue(self.box.publish(self.ident,received_ns=20,now_clock_ref="clock"))
        self.now=20
        self.live=True
        self.target=True
        self.seen=set()
        self.stop=asyncio.Event()
        self.requests=[]
        self.routes=[]
        self.text=[]
    async def asyncTearDown(self):
        self.no_external.stop()

    def binding(self,image=True,session_ref=None,request="request"):
        return Binding("profile","task",1,"utt",1,2,3,1,request,self.provider.name,
                    200,"fixture utterance",frame_identity=self.ident if image else None,dsh_session_ref=session_ref)

    def attempt(self,b,*,computer=True, image=True, verbs=None, **kw):
        self.a=Authority(b,model_allowed=True,image_allowed=image,computer_allowed=computer,
                         input_allowed=computer,dsh_allowed=True,dsh_create_allowed=True,accepted_relation="new")
        lease=(FrameLease(b,ring=self.s.ring,mailbox=self.box,authority=lambda:self.a,
                          now_ns=lambda:self.now,clock_ref="clock",max_age_ns=80,
                          target_current=lambda *_:self.target) if b.frame_identity else None)
        def consume(bound,provider):
            if bound!=b or provider is not self.provider or bound.request_id in self.seen:return False
            self.seen.add(bound.request_id)
            return True
        allowed=(VERBS if b.frame_identity and computer else frozenset()) if verbs is None else verbs
        def owner(bound,provider,session,brain,space,cap,verbs):
            if not self.live or bound!=b or provider is not self.provider or cap!=512:return False
            if b.frame_identity:return session is self.s and brain is None and space==NORM1000 and verbs==allowed
            return session is None and brain is None and space is None and not verbs
        opts=dict(session=self.s if b.frame_identity else None,brain=None,
            verbs=allowed,frame_lease=lease,
            reserve_once=consume,authority=lambda bound:self.a if bound==b else None,
            owner_current=owner,now_ns=lambda:self.now,stop=self.stop,max_tokens=512,
            on_route=self.routes.append,on_text=self.text.append)
        opts.update(kw)
        return FirstDecisionAttempt(b,self.provider,**opts),lease

    def transport(self,parts,stall=False):
        stream=Stream(parts,stall)
        async def receive(request):
            self.assertEqual(str(request.url),URL+"/chat/completions")
            self.requests.append(json.loads(await request.aread()))
            return httpx.Response(200,headers={"content-type":"text/event-stream"},stream=stream)
        c=httpx.AsyncClient(transport=httpx.MockTransport(receive))
        self.addAsyncCleanup(c.aclose)
        return c,stream

    async def run_reply(self,attempt,body):
        c,s=self.transport([event(body),event(reason="stop"),DONE])
        # Any accidental additional Session/Brain/act path would fail.
        with patch.object(_http,"client",return_value=c), \
             patch.object(self.s,"brain",side_effect=AssertionError("duplicate brain")), \
             patch.object(self.s,"start",side_effect=AssertionError("new task")):
            r=await attempt.run()
        self.assertTrue(s.closed)
        return r

    async def test_first_C_single_original_provider_frame_grammar(self):
        b=self.binding()
        x,lease=self.attempt(b,minimal_context="fictional selected task",context_allowed=True)
        r=await self.run_reply(x,C)
        self.assertEqual(r.status,"completed")
        self.assertIs(r.lease,lease)
        self.assertIs(r.lease.original_for_owner(),self.frame)
        self.assertEqual(r.space,NORM1000)
        self.assertEqual(len(self.requests),1)
        wire=self.requests[0]
        self.assertNotIn("tools",wire)
        prompt=wire["messages"][0]["content"]
        self.assertIn("0-1000 grid",prompt)
        self.assertIn("click X Y",prompt)
        self.assertIn('type "text"',prompt)
        self.assertNotIn("Reply with command lines ONLY",prompt)
        self.assertNotIn("point \"",prompt)
        parts=wire["messages"][-1]["content"]
        self.assertEqual([p["type"] for p in parts],["image_url","text"])
        self.assertEqual(base64.b64decode(parts[0]["image_url"]["url"].split(",",1)[1]),self.frame.jpeg)
        self.assertEqual(json.loads(parts[1]["text"]),{"utterance":b.final_text,
                                             "authorized_context":"fictional selected task","frame_size":[320,180]})
        cmd=LineParser(width=320,height=180,space=r.space).feed(r.decision.proposal+"\n")[0]
        self.assertEqual((cmd.args["x"],cmd.args["y"]),(160,90))
        self.assertTrue(self.provider.timing.full_completion_verified)
        self.assertEqual(self.routes,["C"]); self.assertEqual(self.text,[])
        self.assertEqual((await x.run()).status,"not_admitted")
        self.assertEqual(len(self.requests),1)
        # Native task is allocated only now, by the original authorized Host.
        # The fixture maps it on the actual local Session task store; no DSH
        # Session is created. Real SessionSeed is agent3's original owner hook.
        claim=r.turn.claim(self.a,now_ns=20,frame_current=lambda f:f==self.ident and lease.original_for_owner() is self.frame)
        self.assertIsNotNone(claim)
        task=self.s.tasks.add(b.final_text,activate=True)
        self.s.current=task.id
        self.s.user_tasks.add(task.id)
        seeds=[]
        def current(result,actual_claim,brain):
            return (self.live and actual_claim is claim and self.s.current==task.id
                    and result.provider is self.provider and result.session is self.s
                    and (brain is None or brain.provider is self.provider))
        def install(brain,actual_claim,actual_lease):
            seeds.append((brain,actual_claim,actual_lease))
            return True
        with patch.object(self.s,"brain",wraps=self.s.brain) as create, \
             patch.object(self.s,"start",side_effect=AssertionError("duplicate task")):
            actual=r.adopt_c(claim,owner_current=current,install_seed=install)
            self.assertIsNotNone(actual)
            self.assertIs(actual.provider,self.provider)
            self.assertIs(actual.ring,self.s.ring)
            self.assertEqual(actual.space,r.space)
            self.assertEqual(action_grammar(actual,VERBS),r.grammar)
            self.assertEqual(seeds,[(actual,claim,lease)])
            self.assertIsNone(r.adopt_c(claim,owner_current=current,install_seed=install))
            self.assertEqual(create.call_count,1)
        self.assertEqual(len(self.requests),1)

    async def test_A_and_D_image_without_computer_input(self):
        for i,body in enumerate((A,D)):
            b=self.binding(request=f"r{i}",session_ref="one-existing-session")
            x,lease=self.attempt(b,computer=False)
            r=await self.run_reply(x,body)
            self.assertEqual(r.status,"completed")
            self.assertIsNone(r.lease)
            self.assertIsNone(r.expected_brain)
            self.assertIsNone(lease.original_for_model())
            self.assertIsNone(self.s.planning)
            if body==A:
                self.assertEqual(r.decision.answer,"fixture answer")
                self.assertIsNone(r.turn.claim(self.a,now_ns=20).dsh_session_ref)
            else:
                claim=r.turn.claim(replace(self.a,accepted_relation="continue"),now_ns=20)
                self.assertEqual(claim.dsh_session_ref,"one-existing-session")
        self.assertEqual(len(self.requests),2)

    async def test_text_only_without_brain_and_C_blocked(self):
        for i,body in enumerate((A,D,C)):
            b=self.binding(image=False,request=f"text-{i}",session_ref="old")
            x,lease=self.attempt(b,computer=False,image=False)
            self.assertIsNone(lease)
            r=await self.run_reply(x,body)
            self.assertEqual(r.status,"blocked_visual" if body==C else "completed")
            self.assertIsInstance(self.requests[-1]["messages"][-1]["content"],str)
            self.assertNotIn("click X Y",self.requests[-1]["messages"][0]["content"])
            if body==C:self.assertIsNone(r.turn);self.assertIsNone(r.decision)
        self.assertEqual(len(self.requests),3)

    async def test_unsupported_C_or_ungranted_input_never_returns_lease(self):
        for i,(body,computer) in enumerate(((route("C",relation="new",goal="fixture",proposal='point "click"'),True),
                                      (route("C",relation="new",goal="fixture",proposal="click #1"),True),
                                      (C,False))):
            x,lease=self.attempt(self.binding(request=f"blocked-{i}"),computer=computer)
            r=await self.run_reply(x,body)
            self.assertEqual(r.status,"blocked_visual")
            self.assertIsNone(r.turn)
            self.assertIsNone(lease.original_for_model())

    async def test_replay_across_attempts_and_wrong_scope_no_request(self):
        b=self.binding(image=False)
        x,_=self.attempt(b,image=False,computer=False)
        self.assertEqual((await self.run_reply(x,A)).status,"completed")
        x,_=self.attempt(b,image=False,computer=False)
        self.assertEqual((await x.run()).status,"not_admitted")
        x,lease=self.attempt(self.binding(request="new"))
        self.target=False
        self.assertEqual((await x.run()).status,"not_admitted")
        self.assertIsNone(lease.original_for_model())
        self.assertEqual(len(self.requests),1)

    async def test_revoke_while_waiting_terminal_and_no_retry(self):
        b=self.binding()
        x,lease=self.attempt(b)
        c,s=self.transport([event(C),event(reason="stop"),DONE],stall=True)
        with patch.object(_http,"client",return_value=c):
            job=asyncio.create_task(x.run())
            await asyncio.wait_for(s.waiting.wait(),0.5)
            self.assertFalse(job.done())
            self.a=replace(self.a,image_allowed=False)
            r=await asyncio.wait_for(job,0.5)
        self.assertEqual(r.status,"unknown")
        self.assertFalse(self.provider.timing.full_completion_verified)
        self.assertTrue(s.closed)
        self.assertIsNone(lease.original_for_model())
        self.assertEqual(len(self.requests),1)

    async def test_authorized_grammar_and_exact_owner(self):
        self.assertIn("open \"",owner_action_grammar(self.s,self.provider,VERBS|{"open"},max_tokens=512))
        with self.assertRaises(ValueError):owner_action_grammar(self.s,self.provider,frozenset({"point"}),max_tokens=512)
        with self.assertRaises(ValueError):self.attempt(self.binding(),session=None)
        with self.assertRaises(ValueError):self.attempt(self.binding(),minimal_context="unapproved")
        with self.assertRaises(ValueError):self.attempt(self.binding(),max_tokens=513)
        x,lease=self.attempt(self.binding(request="notowner"))
        self.s.owner=False
        self.assertEqual((await x.run()).status,"not_admitted")
        self.assertEqual(self.requests,[])

    async def test_config_change_before_C_adoption_denies_without_brain(self):
        x,lease=self.attempt(self.binding())
        r=await self.run_reply(x,C)
        claim=r.turn.claim(self.a,now_ns=20,frame_current=lambda _:True)
        self.assertIsNotNone(claim)
        self.s.cfg.coordinate_space="pixels"
        with patch.object(self.s,"brain",side_effect=AssertionError("stale configuration")) as create:
            self.assertIsNone(r.adopt_c(claim,owner_current=lambda *_:True,install_seed=lambda *_:True))
            self.assertEqual(create.call_count,0)
        self.assertIsNone(lease.original_for_owner())

    async def test_existing_provider_busy_not_shared(self):
        # One dry-run Brain only for this negative fixture; no run.
        running=self.s.brain(planning=True,model=self.provider)
        self.s.planning=running
        x,lease=self.attempt(self.binding())
        self.assertEqual((await x.run()).status,"not_admitted")
        self.assertEqual(self.requests,[])
        self.assertIsNone(lease.original_for_model())
        self.s.planning=None

if __name__=="__main__":unittest.main()
