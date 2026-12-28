"""Actual original native scheduler, actual strict provider SSE fixture.

All JPEGs, grants, effect proofs, socket and HTTP are synthetic. No real
device, API, OS action, ChatGPT account or separate scheduler.
"""
import asyncio, hashlib, json, unittest
from dataclasses import replace
from io import BytesIO
from unittest.mock import patch
import httpx
from PIL import Image
from freefall.config import Config
from freefall.providers import _http
from freefall.providers.deepseek import DeepSeekProvider
from freefall.types import Frame
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.first_decision import FirstDecisionAttempt
from computer_engine.runtime.frame_contract import FrameIdentity, FrameMapping, FrameMailbox
from computer_engine.runtime.frame_lease import FrameLease
from computer_engine.runtime.session_seed import admissible_seed_request
from computer_engine.runtime.unified_route import Binding, Authority

URL="https://c-scheduler.invalid"
VERBS=frozenset(("click","scroll","press","type"))

def jpeg(color):
    b=BytesIO();Image.new("RGB",(320,180),color).save(b,format="JPEG");return b.getvalue()
def event(content=None,reason=None):
    delta={} if content is None else {"content":content}
    return b"data: "+json.dumps({"choices":[{"index":0,"delta":delta,"finish_reason":reason}]}).encode()+b"\n\n"
class Wire:
    """Only in-memory native protocol acknowledgements and actual ring frames."""
    def __init__(self,sc):
        self.sc=sc;self.commands=[];self.events=[]
        self.pause=False;self.working=asyncio.Event();self.release=asyncio.Event()
    async def send(self,raw):
        data=json.loads(raw);kind=data["type"];self.events.append(kind)
        if kind=="computer.label.updated" and data["data"]["label"]=="Working" and self.pause:
            self.working.set();await self.release.wait()
        if kind!="computer.commands":return
        for cmd in data["data"]["cmds"]:
            self.commands.append(cmd)
            if cmd["line"].startswith(("click","scroll","press","type")):
                posted=self.sc.client_at+0.5
                new=self.sc.publish("red" if self.sc.client_at%2==0 else "blue",self.sc.client_at+1.0)
                self.sc.ack_frames[cmd["cmd_id"]]=new
            else:posted=self.sc.client_at
            await self.sc.s.receive(json.dumps({"type":"computer.command.results","id":"native-fixture","session":self.sc.s.id,"ts":posted,"data":{"results":[
                {"cmd_id":cmd["cmd_id"],"ok":True,"at":posted}]}}))

class Fixture:
    def __init__(self,owner):
        self.ws=Wire(self)
        self.s=owner(Config(provider="deepseek:deepseek-flash",decider="fake",app_notes=False,
                max_turns=3,app_response_timeout_s=0.08,coordinate_space="norm1000",
                max_tokens=512),ws=self.ws)
        s=self.s;s.owner=True;s.platform="linux";s.mode="drive";s.modes={"drive"}
        s.consent=True;s.capture_mode="screen";s.capabilities=set()
        s.state={"frontmost_app":"Fixture","held":[]}
        self.provider=DeepSeekProvider("deepseek-flash","fixture-key-not-real",URL)
        self.provider.strict_action_stream=True
        self.now=20;self.client_at=9.0;self.identities={};self.ack_frames={}
        self.mapping=FrameMapping("display",1,320,180,320,180,(0,0,320,180))
        self.publish("white",10.0)
        self.box=FrameMailbox(self.identity.epoch);self.box.publish(self.identity,received_ns=self.now,now_clock_ref="host")
        self.authorities={};self.claims={};self.reservations={};self.maps={};self.retired=[]
        self.requests=[];self.brains=[];self.known_release=True;self.bind_ok=True;self.retire_ok=True
    def publish(self,color,client_at):
        self.client_at=client_at;self.now+=1
        s=self.s
        f=s.ring.push(Frame(jpeg(color),320,180,s.clock.now(),meta={"meta_received":True,
             "captured":client_at,"client_ts":client_at+0.01,"display":0,"scale":1.0,"region":None}))
        i=FrameIdentity(1,1,"scope","native","host",f.seq,self.now,self.mapping,
                        hashlib.sha256(f.jpeg).hexdigest())
        self.identities[f.seq]=i;self.frame=f;self.identity=i
        if hasattr(self,"box"):assert self.box.publish(i,received_ns=self.now,now_clock_ref="host")
        return f
    def authority(self,b):return self.authorities.get(b.request_id)
    def task_live(self,b):
        a=self.authority(b)
        return (a is not None and a.binding==b and a.model_allowed and a.image_allowed and a.computer_allowed and a.input_allowed)
    def host_current(self,r,c,nid,brain):
        b=c.decision.binding
        if not (self.claims.get(b.request_id) is c and self.task_live(b)
                and r.session is self.s and r.provider is self.provider
                and (brain is None or brain.provider is self.provider)):
            return False
        if nid is None:return True
        return self.maps.get(b.request_id)==nid or self.reservations.get(b.task_id)==nid
    def bind(self,r,c,nid,prior):
        b=c.decision.binding
        if not self.bind_ok:return False
        if b.task_id in self.reservations and self.reservations[b.task_id]!=nid:return False
        self.reservations[b.task_id]=nid;self.maps[b.request_id]=nid
        return True
    def retire(self,r,c,nid,reason):
        self.retired.append((c.decision.binding.request_id,nid,reason))
        return self.retire_ok
    def resume(self,r,c,prior,brain):
        return self.known_release and (brain is None or prior.native_task_id==self.s.last_planned[0])
    def scope(self,b,cmd,f,s,nid):
        return self.observation(b,f,s,nid)
    def observation(self,b,f,s,nid):
        i=self.identities.get(f.seq)
        return self.task_live(b) and self.maps.get(b.request_id)==nid and s is self.s and i is not None and self.now-i.captured_ns<100
    def effect(self,b,c,f,i,p):
        return self.ack_frames.get(c) is f and self.identities[f.seq]==i
    def callbacks(self,context=""):
        return dict(host_current=self.host_current,bind_native=self.bind,
           retire_native=self.retire,resume_current=self.resume,scope_current=self.scope,
           observation_current=self.observation,identity_for=lambda f,s:self.identities.get(f.seq),
           effect_current=self.effect,approved_context=context,context_current=lambda *_:True)
    async def claim(self,req,*,relation="new",text="open bookmarks",revision=1,task="task",route="C",deadline=None,utterance_id=None):
        b=Binding("profile",task,revision,utterance_id or "utt-"+req,0,1,1,1,req,self.provider.name,
                 deadline if deadline is not None else self.now+200,text,
                 frame_identity=self.identity,dsh_session_ref=None)
        self.authorities[req]=Authority(b,model_allowed=True,image_allowed=True,
             computer_allowed=True,input_allowed=True,dsh_allowed=True,dsh_create_allowed=True,
             accepted_relation=relation)
        lease=FrameLease(b,ring=self.s.ring,mailbox=self.box,authority=lambda:self.authority(b),
                    now_ns=lambda:self.now,clock_ref="host",max_age_ns=100,
                    target_current=lambda *_:True)
        def reserve(bound,provider):
            if bound!=b or provider is not self.provider or req in self.claims:return False
            return True
        def current(bound,provider,session,brain,space,cap,verbs):
            return bound==b and provider is self.provider and session is self.s and self.task_live(bound)
        attempt=FirstDecisionAttempt(b,self.provider,session=self.s,
                brain=self.s.planning if self.s.planning is not None else None,
                verbs=VERBS,frame_lease=lease,reserve_once=reserve,authority=self.authority,
                owner_current=current,now_ns=lambda:self.now,stop=asyncio.Event(),max_tokens=512)
        if route=="A":body=json.dumps(dict(v=1,route="A",disposition="ready"))+"\nfixture answer"
        elif route=="D":body=json.dumps(dict(v=1,route="D",relation="new",goal="fixture"))+"\n"
        else:body=json.dumps(dict(v=1,route="C",relation=relation,goal=text,proposal="click 500 500"))+"\n"
        async def http(request):
            assert str(request.url)==URL+"/chat/completions"
            self.requests.append(json.loads(await request.aread()))
            return httpx.Response(200,headers={"content-type":"text/event-stream"},
                 content=event(body)+event(reason="stop")+b"data: [DONE]\n\n")
        async with httpx.AsyncClient(transport=httpx.MockTransport(http)) as client:
            with patch.object(_http,"client",return_value=client):
                result=await attempt.run()
        assert result.status=="completed",result.status
        claim=result.turn.claim(self.authority(b),now_ns=self.now,
                     frame_current=lambda ident:ident==self.identity and lease.original_for_owner() is self.frame)
        assert claim is not None
        self.claims[req]=claim
        return result,claim
    async def schedule(self,r,c,context="",execution_barrier=None):
        s=self.s;old=s.brain
        def factory(*args,**kw):
            b=old(*args,**kw)
            b.decider.answers={"step_done":0.99}
            b.cfg.replan_check=False
            self.brains.append(b)
            return b
        # The actual original ComputerSession factory is called only if C
        # adoption succeeds. Do not substitute a planner or gate.
        with patch.object(s,"brain",side_effect=factory),patch.object(s,"start",
                           side_effect=AssertionError("legacy Session.start would replan")):
            return await s._schedule_claimed_c(r,c,execution_barrier=execution_barrier,**self.callbacks(context))

class SchedulerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.f=Fixture(ComputerSession)
        self.external=patch.object(httpx.AsyncHTTPTransport,"handle_async_request",
                                    side_effect=AssertionError("real HTTP forbidden"))
        self.external.start()
        self.addAsyncCleanup(self.f.s.close)
    async def asyncTearDown(self):self.external.stop()
    async def test_c_actual_scheduler_one_native_task_one_original_factory(self):
        f=self.f;r,c=await f.claim("r1")
        self.assertEqual(f.brains,[]);self.assertEqual(f.s.tasks.list(),[])
        result=await f.schedule(r,c)
        self.assertEqual(result.status,"scheduled")
        self.assertEqual(len(f.brains),1);self.assertIs(f.brains[0].provider,f.provider)
        self.assertEqual(result.native_ref.native_task_id,f.s.current)
        await result.job
        self.assertEqual(len(f.requests),1);self.assertEqual(len(f.ws.commands),1)
        self.assertEqual(f.s.last_planned[0],result.native_ref.native_task_id)
        self.assertIsNotNone(f.brains[0]._kouwen_session_seed._proof)
        self.assertEqual(len(f.s.tasks.list()),1)
    async def test_original_plan_cannot_post_until_reservation_transfer(self):
        from computer_engine.runtime.c_scheduler import CExecutionBarrier
        f=self.f;r,c=await f.claim("gated");barrier=CExecutionBarrier()
        result=await f.schedule(r,c,execution_barrier=barrier)
        self.assertEqual(result.status,"scheduled")
        await asyncio.sleep(0)
        self.assertEqual(f.ws.commands,[])
        self.assertTrue(barrier.release())
        await result.job
        self.assertEqual(len(f.ws.commands),1)
        self.assertEqual(len(f.requests),1)

    async def test_failed_transfer_retires_original_task_without_post(self):
        from computer_engine.runtime.c_scheduler import CExecutionBarrier
        f=self.f;r,c=await f.claim("cancel-gate");barrier=CExecutionBarrier()
        result=await f.schedule(r,c,execution_barrier=barrier)
        self.assertEqual(result.status,"scheduled")
        await asyncio.sleep(0)
        self.assertEqual(f.ws.commands,[])
        self.assertTrue(barrier.cancel());self.assertFalse(barrier.release())
        await result.job
        self.assertEqual(f.ws.commands,[])
        self.assertIsNone(f.s.current)
        self.assertIsNone(r.lease.original_for_owner())

    async def _actual_ipc_to_scheduler(self,transfer_ok):
        from computer_engine.runtime.first_decision_ipc import (
            EVENT,FirstOwnerIPC,OwnerReservation,reserve_message,request_message,accept_message)
        f=self.f;s=f.s;rid="a"*32
        b=Binding("profile","ipc-task",1,"utt-ipc",0,1,1,1,rid,f.provider.name,
                  f.now+1_000_000_000,"open bookmarks",frame_identity=f.identity,dsh_session_ref=None)
        f.authorities[rid]=Authority(b,model_allowed=True,image_allowed=True,
                 computer_allowed=True,input_allowed=True,dsh_allowed=True,dsh_create_allowed=True,
                 accepted_relation="new")
        output=[];finishes=[];scheduled=[]
        def prepare(header):
            def current(h,bound):
                return h==header and (bound is None or bound==b) and f.task_live(b)
            def make(bound,ctx,stop,consume,on_route,on_text):
                lease=FrameLease(bound,ring=s.ring,mailbox=f.box,authority=lambda:f.authority(b),
                    now_ns=lambda:f.now,clock_ref="host",max_age_ns=100,target_current=lambda *_:True)
                return FirstDecisionAttempt(bound,f.provider,session=s,verbs=VERBS,frame_lease=lease,
                    reserve_once=consume,authority=f.authority,
                    owner_current=lambda *args:current(header,bound),now_ns=lambda:f.now,stop=stop,
                    max_tokens=512,on_route=on_route,on_text=on_text)
            def finish(reason):
                self.assertEqual(f.ws.commands,[])
                finishes.append(reason)
                return transfer_ok if reason=="transferred" else True
            return OwnerReservation(f.provider,s,f.identity,512,True,current,f.authority,make,finish)
        async def accept(result,claim,barrier):
            f.claims[rid]=claim
            receipt=await f.schedule(result,claim,execution_barrier=barrier)
            scheduled.append(receipt)
            await asyncio.sleep(0)
            self.assertEqual(f.ws.commands,[])
            return receipt.status=="scheduled"
        lane=FirstOwnerIPC(session=s,generation=1,clock_ref="host",now_ns=lambda:f.now,
                          channel_current=lambda:True,prepare=prepare,emit=output.append,accept_c=accept)
        self.assertTrue(s.bind_first_ipc(lane))
        async def send(value):return await s.receive(json.dumps({"type":EVENT,"data":value}))
        async def http(req):
            f.requests.append(json.loads(await req.aread()))
            body=json.dumps(dict(v=1,route="C",relation="new",goal="bookmarks",proposal="click 500 500"))+"\n"
            return httpx.Response(200,headers={"content-type":"text/event-stream"},
                 content=event(body)+event(reason="stop")+b"data: [DONE]\n\n")
        header=reserve_message(b,"",request_seq=1,clock_ref="host",want_frame=True)
        reserved=await send(header)
        self.assertEqual(reserved["op"],"reserved")
        async with httpx.AsyncClient(transport=httpx.MockTransport(http)) as client:
            with patch.object(_http,"client",return_value=client):
                self.assertEqual((await send(request_message(header,reserved,b.final_text,"")))["op"],"submitted")
                async with asyncio.timeout(1):
                    while not any(x.get("op")=="receipt" for x in output):await asyncio.sleep(.001)
                result=next(x for x in output if x.get("op")=="receipt")
                self.assertEqual(result["route"],"C")
                ack=await send(accept_message(header,reserved,result))
        self.assertEqual(finishes,["transferred"])
        self.assertEqual(len(scheduled),1)
        await scheduled[0].job
        self.assertEqual(len(f.requests),1)
        self.assertEqual(len(f.brains),1)
        if transfer_ok:
            self.assertEqual(ack["op"],"claimed")
            self.assertEqual(len(f.ws.commands),1)
        else:
            self.assertIsNone(ack)
            self.assertEqual(f.ws.commands,[])
            self.assertIsNone(s.current)

    async def test_actual_owner_ipc_transfer_then_original_plan(self):
        await self._actual_ipc_to_scheduler(True)

    async def test_actual_owner_ipc_failed_transfer_no_input(self):
        await self._actual_ipc_to_scheduler(False)

    async def test_a_and_d_never_create_native_task_or_brain(self):
        f=self.f
        for route in ("A","D"):
            r,c=await f.claim(route,route=route)
            result=await f.schedule(r,c)
            self.assertEqual(result.status,"not_admitted")
        self.assertEqual(f.brains,[]);self.assertEqual(f.s.tasks.list(),[]);self.assertEqual(f.ws.commands,[])
    async def test_same_task_idle_continue_new_final_and_revise(self):
        f=self.f;r,c=await f.claim("r1")
        first=await f.schedule(r,c);await first.job
        native=first.native_ref.native_task_id;old=f.brains[0]
        old._sent=[(1,("send","target","fixture prior"))] # duplicate-send safety state
        r,c=await f.claim("r2",relation="continue",text="scroll further")
        second=await f.schedule(r,c,"prior verified bookmark view");await second.job
        self.assertEqual(second.status,"scheduled")
        self.assertEqual(second.native_ref.native_task_id,native)
        self.assertEqual(second.native_ref.revision,1)
        self.assertEqual(f.brains[1].task,"scroll further")
        self.assertEqual(f.s.tasks.get(native).title,"open bookmarks")
        self.assertIn((0,("send","target","fixture prior")),f.brains[1]._sent)
        self.assertIn("Authorized ongoing task context: prior verified bookmark view",f.brains[1].private_hints)
        r,c=await f.claim("r3",relation="revise",revision=2,text="open another item")
        third=await f.schedule(r,c);await third.job
        self.assertEqual(third.native_ref.native_task_id,native)
        self.assertEqual(third.native_ref.revision,2)
        self.assertEqual(f.brains[2].task,"open another item")
        self.assertEqual(len(f.s.tasks.list()),1)
        self.assertEqual(len(f.requests),3);self.assertEqual(len(f.ws.commands),3)
    async def test_active_duplicate_and_new_final_never_interrupt_existing_job(self):
        f=self.f;r,c=await f.claim("r1")
        r2,c2=await f.claim("r2",relation="revise",revision=2,text="new revision")
        f.ws.pause=True
        first=await f.schedule(r,c);await asyncio.wait_for(f.ws.working.wait(),2)
        duplicate=await f.schedule(r,c)
        self.assertEqual(duplicate.status,"already_adopted")
        self.assertIsNotNone(r.lease.original_for_owner())
        blocked=await f.schedule(r2,c2)
        self.assertEqual(blocked.status,"blocked_active")
        self.assertIs(f.s.job,first.job);self.assertFalse(first.job.done())
        self.assertIsNone(r2.lease.original_for_owner())
        self.assertEqual(len(f.brains),1);self.assertEqual(len(f.s.tasks.list()),1)
        f.ws.release.set();await first.job
        self.assertEqual(len(f.ws.commands),1)
    async def test_targeted_original_stop_no_native_input(self):
        f=self.f;r,c=await f.claim("r1");f.ws.pause=True
        receipt=await f.schedule(r,c);await asyncio.wait_for(f.ws.working.wait(),2)
        f.ws.pause=False
        await f.s.stop_task(receipt.native_ref.native_task_id)
        self.assertTrue(receipt.job.done())
        self.assertEqual(f.ws.commands,[])
        self.assertIn(receipt.native_ref.native_task_id,f.s.stopped)
    async def test_unknown_prior_never_resume(self):
        f=self.f;r,c=await f.claim("r1")
        first=await f.schedule(r,c);await first.job
        f.known_release=False
        r,c=await f.claim("r2",relation="continue",text="more")
        blocked=await f.schedule(r,c)
        self.assertEqual(blocked.status,"blocked_prior_outcome")
        self.assertEqual(len(f.brains),1);self.assertEqual(len(f.s.tasks.list()),1)
        self.assertIsNone(r.lease.original_for_owner())
    async def test_mapping_failure_not_new_native_duplicate(self):
        f=self.f;f.bind_ok=False;f.retire_ok=False
        r,c=await f.claim("r1")
        fail=await f.schedule(r,c)
        self.assertEqual(fail.status,"retired")
        self.assertIn("retirement unconfirmed",fail.reason)
        self.assertEqual(f.brains,[]);self.assertEqual(f.ws.commands,[])
        self.assertIn(fail.native_ref.native_task_id,f.s.stopped)
        r2,c2=await f.claim("r2")
        self.assertEqual((await f.schedule(r2,c2)).status,"not_admitted")
        self.assertEqual(len(f.s.tasks.list()),1)
    async def test_deadline_replay_window_not_lifetime_count(self):
        f=self.f;r,c=await f.claim("r1",deadline=f.now+20)
        self.assertTrue(admissible_seed_request(f.s,c.decision.binding,r.lease,commit=True))
        self.assertFalse(admissible_seed_request(f.s,c.decision.binding,r.lease))
        # Valid entries cannot be evicted. Historical expired entries can.
        f.s._kouwen_seed_requests.update({"old"+str(i):f.now-1 for i in range(4096)})
        f.now+=21
        self.assertFalse(admissible_seed_request(f.s,c.decision.binding,r.lease))
        r2,c2=await f.claim("r2")
        self.assertTrue(admissible_seed_request(f.s,c2.decision.binding,r2.lease))
        self.assertLess(len(f.s._kouwen_seed_requests),2)
        self.assertTrue(admissible_seed_request(f.s,c2.decision.binding,r2.lease,commit=True))
        self.assertFalse(admissible_seed_request(f.s,c2.decision.binding,r2.lease))
    async def test_expired_c_before_scheduler_no_task_or_brain(self):
        f=self.f;r,c=await f.claim("r1",deadline=f.now+1)
        f.now+=2
        out=await f.schedule(r,c)
        self.assertEqual(out.status,"not_admitted")
        self.assertEqual(f.brains,[]);self.assertEqual(f.s.tasks.list(),[])

if __name__=="__main__":unittest.main()
