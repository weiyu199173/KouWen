"""Software-only public prepared-tree regression on the real owner SessionBrain.

The socket, provider, decider, JPEGs, native receipt and scope callbacks are
fixtures; do not claim device/authority acceptance from them.
"""
import asyncio, hashlib, json, unittest
from dataclasses import replace
from io import BytesIO
from PIL import Image
from freefall.config import Config
from freefall.decide.fake import FakeDecider
from freefall.providers.base import StreamTiming
from freefall.providers.fake import FakeProvider
from freefall.server.dispatch import WireGate,WireSink,SessionBrain
from freefall.types import Frame
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.frame_contract import FrameIdentity,FrameMapping,FrameMailbox
from computer_engine.runtime.frame_lease import FrameLease
from computer_engine.runtime.unified_route import Binding,Authority,DecisionTurn
from computer_engine.runtime.session_seed import SessionSeed

def jpeg(color):
    b=BytesIO();Image.new("RGB",(320,180),color).save(b,format="JPEG")
    return b.getvalue()

class RouteFixture:
    name="fixture:planner"
    strict_action_stream=True
    def __init__(self):self.timing=StreamTiming(request_start=1,headers_at=2,first_token_at=3)
    def finish(self):
        self.timing.done_at=4;self.timing.terminal_event=True
        self.timing.complete_body=True;self.timing.full_completion_verified=True

class RecordingPlanner(FakeProvider):
    def __init__(self):
        super().__init__(script='done "fixture"\n');self.name=RouteFixture.name;self.frames=[]
    async def stream(self,messages,*,images=(),tools=(),max_tokens=800):
        self.frames.append(tuple(images))
        async for c in super().stream(messages,images=images,tools=tools,max_tokens=max_tokens):
            yield c

class NativeSocketFixture:
    def __init__(self,scenario):
        self.scenario=scenario;self.commands=[];self.events=[]
    async def send(self,raw):
        event=json.loads(raw);self.events.append(event["type"])
        if event["type"]=="computer.label.updated" and event["data"]["label"]=="Working":
            if self.scenario.stop_working:self.scenario.brain.killswitch.trigger("user Stop")
            if self.scenario.revoke_working:self.scenario.authority=replace(self.scenario.authority,input_allowed=False)
        if event["type"]!="computer.commands":return
        for cmd in event["data"]["cmds"]:
            self.commands.append(cmd)
            if cmd["line"].startswith(("scroll","click","press","type","open")) and self.scenario.after!="none":
                self.scenario.now+=5
                at=10.4 if self.scenario.after=="before" else 11.0
                self.scenario.publish(self.scenario.now,at,"black")
            reply={"cmd_id":cmd["cmd_id"],"ok":True}
            if self.scenario.ack!="no_at":reply["at"]=10.5
            await self.scenario.session.receive(json.dumps({
                "type":"computer.command.results","data":{"results":[reply]}}))

class Scenario:
    def __init__(self,*,proposal="scroll 100 50 0 200",space="pixels",
                 verifier=0.99,after="fresh",ack="ok",effect=True,
                 stop_working=False,revoke_working=False,seed_enabled=True):
        self.now=20;self.after=after;self.ack=ack;self.effect=effect
        self.stop_working,self.revoke_working=stop_working,revoke_working
        self.ws=NativeSocketFixture(self)
        self.session=s=ComputerSession(Config(decider="fake",app_notes=False,max_turns=3,
              app_response_timeout_s=0.08,coordinate_space=space),ws=self.ws)
        s.owner=True;s.platform="linux";s.capture_mode="screen";s.mode="drive"
        s.modes={"drive"};s.consent=True;s.capabilities=set()
        s.state={"frontmost_app":"Fixture","held":[]}
        self.task=t=s.tasks.add("scroll down",activate=True);s.current=t.id;s.user_tasks.add(t.id)
        self.mapping=FrameMapping("display",1,320,180,320,180,(0,0,320,180))
        self.identities={}
        self.frame,self.identity=self.publish(10,10.0,"white",initial=True)
        self.box=FrameMailbox(self.identity.epoch)
        self.box.publish(self.identity,received_ns=self.now,now_clock_ref="host")
        self.planner=p=RecordingPlanner()
        self.binding=Binding("profile","host-task",1,"utt",0,1,1,1,"req",p.name,1000,
                             t.title,frame_identity=self.identity)
        self.authority=Authority(self.binding,model_allowed=True,image_allowed=True,
               computer_allowed=True,input_allowed=True,accepted_relation="new")
        self.lease=FrameLease(self.binding,ring=s.ring,mailbox=self.box,
               authority=lambda:self.authority,now_ns=lambda:self.now,clock_ref="host",
               max_age_ns=100,target_current=lambda *_: True)
        assert self.lease.take() is self.frame.jpeg
        route=p;route.strict_action_stream=True
        route.timing=StreamTiming(request_start=1,headers_at=2,first_token_at=3)
        turn=DecisionTurn(self.binding)
        turn.feed(route,json.dumps({"v":1,"route":"C","relation":"new",
           "goal":"scroll down","proposal":proposal})+"\n")
        route.timing.done_at=4;route.timing.terminal_event=True
        route.timing.complete_body=True;route.timing.full_completion_verified=True
        assert turn.finish(route,exhausted=True) is not None
        self.claim=turn.claim(self.authority,now_ns=self.now,
              frame_current=lambda i:i==self.identity and self.lease.original_for_owner() is self.frame)
        assert self.claim is not None
        # The actual public owner factory, exactly once and only AFTER C
        # claim. It reuses the same provider; fake decider is local fixture.
        self.brain=b=s.brain(planning=True,model=p)
        self.decider=d=b.decider
        assert isinstance(d,FakeDecider)
        d.answers={"step_done":verifier}
        self.gate=b.gate;self.sink=b.executor
        assert isinstance(self.gate,WireGate) and isinstance(self.sink,WireSink)
        assert isinstance(b,SessionBrain)
        b.cfg.replan_check=False
        self.seed=None
        if seed_enabled:self.seed=SessionSeed(self.claim,self.lease,provider=p,space=space,
            task_current=self.task_current,scope_current=self.scope_current,
            observation_current=self.observation_current,identity_for=lambda f,s:self.identities.get(f.seq),
            effect_current=lambda b,c,f,i,p:self.effect and f.jpeg==jpeg("black") and i==self.identities[f.seq])
        if self.seed is not None:s._install_session_seed(b,t.id,self.seed)
        if ack=="unknown":
            old=s.request
            async def no_ack(key,kind,timeout,**data):
                if kind=="computer.commands":
                    self.ws.commands.extend(data["cmds"])
                    return None
                return await old(key,kind,timeout,**data)
            s.request=no_ack

    def publish(self,ns,at,color,initial=False):
        s=self.session
        f=s.ring.push(Frame(jpeg(color),320,180,s.clock.now(),meta={
            "meta_received":True,"captured":at,"client_ts":at+0.01,
            "display":0,"scale":1.0,"region":None}))
        i=FrameIdentity(1,1,"screen","native","host",f.seq,ns,self.mapping,
                         hashlib.sha256(f.jpeg).hexdigest())
        self.identities[f.seq]=i
        if not initial:assert self.box.publish(i,received_ns=self.now,now_clock_ref="host")
        return f,i
    def task_current(self,b,s,tid):
        a=self.authority
        return a.binding==b and s is self.session and tid==self.task.id and a.computer_allowed and a.input_allowed
    def scope_current(self,b,cmd,f,s,tid):
        return self.task_current(b,s,tid) and self.observation_current(b,f,s,tid)
    def observation_current(self,b,f,s,tid):
        i=self.identities.get(f.seq)
        return (self.task_current(b,s,tid) and self.authority.image_allowed
                and self.authority.model_allowed and i is not None and self.now-i.captured_ns<=100
                and any(x is f for x in s.ring.latest(8)))
    async def run_fixture(self):
        s,b,t=self.session,self.brain,self.task
        # Socket and DryRunBackend are in-memory, not native input. The public
        # Session.plan and Brain.run are still the actual caller. For a
        # read-only test harness, skip only the file lock in the environment
        # externally, not in production code (see test runner).
        old=b.run;results=[]
        async def run(task,**kw):
            result=await old(task,**kw);results.append(result);return result
        b.run=run
        s.job=asyncio.create_task(s.plan(b,t))
        await s.job
        if not results:raise AssertionError("original Session.plan did not return Brain result: "+repr(s.stopped))
        return results[0]

class SeedTests(unittest.IsolatedAsyncioTestCase):
    async def test_actual_turn_no_duplicate_planner_and_readback(self):
        f=Scenario()
        f.now=21;beat,_=f.publish(21,10.2,"white")
        self.assertIsNot(beat,f.frame)
        r=await f.run_fixture()
        self.assertEqual((r.status,r.commands),("done",1))
        self.assertIs(f.brain.provider,f.planner);self.assertIs(f.brain.gate,f.gate)
        self.assertEqual(f.planner.calls,[])
        self.assertEqual(len(f.ws.commands),1);self.assertEqual(f.ws.commands[0]["frame_seq"],1)
        self.assertEqual(sum("risk" in c["questions"] for c in f.decider.calls),0)
        self.assertEqual(sum("step_done" in c["questions"] for c in f.decider.calls),1)
        self.assertNotIn("confirm.request",f.ws.events)
        self.assertIsNotNone(f.seed._proof)
        self.assertIs(f.seed._proof.original,f.session.ring.newest())
        self.assertEqual(f.session.ring.seq,3)

    async def test_same_brain_continuation_uses_readback_without_new_frame(self):
        f=Scenario(verifier=0.2)
        old=f.decider.decide
        async def decide(*a,**kw):
            answer=await old(*a,**kw)
            if any(q.name=="step_done" for q in a[0]):f.decider.answers["step_done"]=0.99
            return answer
        f.decider.decide=decide
        r=await f.run_fixture()
        self.assertEqual(len(f.planner.calls),1)
        self.assertIs(f.planner.frames[0][-1],f.seed._proof.original)
        self.assertEqual(f.session.ring.seq,2)
        self.assertEqual(sum(c["line"].startswith("scroll ") for c in f.ws.commands),1)
        self.assertTrue(any(line.startswith("scroll 100 50 0 200") for line in f.brain.confirmed))
        self.assertEqual(r.status,"done")

    async def test_norm1000_original_parser(self):
        f=Scenario(proposal="click 500 500",space="norm1000")
        r=await f.run_fixture()
        self.assertEqual(r.status,"done")
        self.assertEqual((f.ws.commands[0]["target"]["x"],f.ws.commands[0]["target"]["y"]),(160,90))
        self.assertEqual(f.planner.calls,[])
        self.assertEqual(sum("risk" in c["questions"] for c in f.decider.calls),0)

    async def test_unknown_no_ack_no_fresh_or_effect(self):
        for kw in ({"ack":"unknown"},{"ack":"no_at"},{"after":"none"},
                  {"after":"before"},{"effect":False}):
            with self.subTest(kw=kw):
                f=Scenario(**kw);r=await f.run_fixture()
                self.assertNotEqual(r.status,"done")
                self.assertEqual(len(f.ws.commands),1)
                self.assertEqual(f.planner.calls,[])
                self.assertIsNone(f.seed._proof)

    async def test_stop_and_revoke_before_native_wire(self):
        for kw in ({"stop_working":True},{"revoke_working":True}):
            with self.subTest(kw=kw):
                f=Scenario(**kw);r=await f.run_fixture()
                self.assertNotEqual(r.status,"done")
                self.assertEqual(f.ws.commands,[])
                self.assertEqual(f.planner.calls,[])

    async def test_original_hard_deny_and_no_fake_confirmation(self):
        for line in ('type "rm -rf /"', "press alt+F4"):
            with self.subTest(line=line):
                f=Scenario(proposal=line);r=await f.run_fixture()
                self.assertNotEqual(r.status,"done")
                self.assertEqual(f.ws.commands,[])
                self.assertNotIn("confirm.request",f.ws.events)
                self.assertEqual(f.planner.calls,[])

    async def test_text_only_verifier_never_completes_visual_task(self):
        f=Scenario(); f.decider.text_only=True
        r=await f.run_fixture()
        self.assertNotEqual(r.status,"done")
        self.assertEqual(len(f.ws.commands),1)
        self.assertEqual(f.planner.calls,[])
        self.assertIsNone(f.seed._proof)

    async def test_expired_lease_before_run_zero_native_and_planner(self):
        f=Scenario(); f.lease.cancel()
        r=await f.run_fixture()
        self.assertNotEqual(r.status,"done")
        self.assertEqual(f.ws.commands,[])
        self.assertEqual(f.planner.calls,[])

    async def test_default_old_route_no_seed_same_original_provider(self):
        f=Scenario(seed_enabled=False)
        self.assertIsNone(getattr(f.brain,"_kouwen_session_seed",None))
        self.assertIsNone(getattr(f.brain.gate,"_kouwen_scope_admit",None))
        f.planner.scripts=['scroll 100 50 0 200\ndone "fixture"\n']
        r=await f.run_fixture()
        self.assertEqual(r.status,"done")
        self.assertEqual(len(f.planner.calls),1)
        self.assertEqual(sum(c["line"].startswith("scroll ") for c in f.ws.commands),1)

    async def test_existing_request_cannot_rewrap_seed(self):
        f=Scenario()
        another=SessionSeed(f.claim,f.lease,provider=f.planner,space=f.brain.space,
            task_current=f.task_current,scope_current=f.scope_current,
            observation_current=f.observation_current,identity_for=lambda frame,s:f.identities[frame.seq],
            effect_current=lambda *_:True)
        f.brain._kouwen_session_seed=None
        with self.assertRaises(ValueError):
            f.session._install_session_seed(f.brain,f.task.id,another)

if __name__=="__main__":
    unittest.main()
