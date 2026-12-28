"""Joint synthetic regression: original Host+SQLite -> native typed pipe ->
original ComputerSession -> original strict stream/planner/verification.

The file is run against the pinned prepared Freefall source. Wire forwarding
is in memory, frames/input ACK/OS consent are fictional and HTTP is denied
outside MockTransport. This is NOT a real device, service or timing result.
"""
import asyncio
import json
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from desktop.assistant import Assistant
from desktop.assistant.official_desktop_link import OfficialDesktopLink,_json,_mac
from desktop.assistant.persistent_interaction_consent import InteractionReceiver
from desktop.assistant.native_first_application import NativeFirstApplication,NativeFirstCapability
from desktop.qa.native_official_companion_text import CompanionHost
from desktop.qa.test_first_decision_host import Writer
from computer_engine.runtime.first_decision_ipc import EVENT
from computer_engine.runtime.native_control import NativePipeOwner
from computer_engine.runtime.direct_first_provider import CONFIGURATION,PROVIDER,ENDPOINT,NAME
from computer_engine.runtime.native_handoff_wire import KIND
from computer_engine.runtime.active_c_handoff import handoffs


class JointNativeC(unittest.IsolatedAsyncioTestCase):
    async def start_original(self,*,command_clock=False):
        # Existing pinned ComputerSession.create fixture uses original task
        # and acting file lock in an isolated temporary HOME.
        from tests.test_direct_owner_bootstrap_regression import ActualDirectC,CLOCK
        if command_clock:
            from computer_engine.runtime.session import ComputerSession
            from computer_engine.runtime.verified_readback import COMMAND_CLOCK_CAPABILITY
            create=ComputerSession.create
            async def advertise(owner,data):
                return await create(owner,dict(data,capabilities=[*data.get("capabilities",[]),COMMAND_CLOCK_CAPABILITY]))
            with patch.object(ComputerSession,"create",advertise):
                await ActualDirectC.asyncSetUp(self)
        else:await ActualDirectC.asyncSetUp(self)
        root=Path(self.enterContext(TemporaryDirectory()));pair=root/"pair";pair.mkdir(mode=0o700)
        self.link=OfficialDesktopLink(pair,"a"*64,object(),listening_native=True)
        self.host=CompanionHost(Assistant(root/"private.sqlite3"),dsh=self.link,dsh_text_only=True)
        audio=InteractionReceiver("deepseek-official","https://api.deepseek.com/v1/tools/asr","a"*64)
        model=InteractionReceiver(PROVIDER,ENDPOINT,CONFIGURATION)
        status=pair/"native-listening-provider-status.json"
        status.write_bytes(_json(dict(kind="native-listening-provider-status",ready=True,recipient=audio.value(),
            proof=_mac(self.link.secret,["kouwen-native-listening-provider-status-v2",True,audio.provider,
                audio.endpoint,audio.configuration]))));status.chmod(0o600)
        cap=NativeFirstCapability(object(),4,model,NAME,"selected-display","selected-display",True,512)
        self.reader=asyncio.StreamReader();self.writer=Writer();self.pipe=NativePipeOwner(self.reader,self.writer)
        await self.pipe.start(brain_url="ws://127.0.0.1:8765/v1/session",mode="dry-run")
        self.assertEqual((await self.writer.items.get())["kind"],"open")
        self.feed(dict(type="ready",session=self.s.id));await self.pipe.poll()
        self.finished=asyncio.Queue();self.authorized={};self.headers=[];self.seen=[]
        self.releases=asyncio.Queue();self.resumes=[];self.started=asyncio.Event();self.never=asyncio.Event()
        self.hold_final=False;self.held_final=asyncio.Event();self.release_final=asyncio.Event()
        self.hold_when="before_input"
        def authorize(ticket,proposal,reserved,prior,dsh):
            self.assertTrue(self.host.lock._is_owned())
            rid=ticket.binding.request_id
            t=self.app.ingress._turns[rid]
            if t.ticket is not ticket or reserved!=t.reserved or not self.app.ingress.authoritative_reservation(t.header):
                return False
            self.authorized[rid]=(ticket,prior)
            return True
        async def close_owner():return True
        self.app=NativeFirstApplication(self.host,self.link,pipe=self.pipe,loop=asyncio.get_running_loop(),
            owner_generation=4,clock_ref=CLOCK,ttl_ns=6_000_000_000,capability=lambda:cap,
            capability_current=lambda c:c is cap,os_permission=lambda _:True,authorize_owner=authorize,
            claimed_c_current=lambda t,p:self.authorized.get(t.binding.request_id)==(t,p),
            retire_input=lambda sel,status:self.finished.put_nowait((sel,status)),stop_c=lambda *_:False,
            close_owner=close_owner)
        self.assertTrue(self.host.bind_native_first_application(self.app))
        consent=self.host._interaction_consent;self.owner=consent._owner
        self.enterContext(patch("desktop.assistant.persistent_interaction_consent.present_native_interaction_scope",return_value=True))
        self.enterContext(patch.object(consent,"_start",return_value=True))
        self.assertTrue(consent.enable(self.owner))
        self.s.capabilities.add(KIND);original_send=self.ws.send
        async def native_send(raw):
            m=json.loads(raw);kind=m["type"];d=m["data"]
            if kind==EVENT:
                if self.hold_final and d["op"]=="receipt":
                    self.hold_final=False;self.held_final.set();await self.release_final.wait()
                self.seen.append(d);self.feed(dict(type="first_decision",data=d));return
            if self.hold_when=="before_input" and kind=="computer.label.updated" and d.get("label")=="Thinking" and not self.started.is_set():
                self.started.set();await self.never.wait()
            if kind==KIND:
                if d["op"]=="release":self.releases.put_nowait(d);return
                if d["op"]=="resume":
                    self.resumes.append(d)
                    await self.send_native(KIND,dict(d,op="resume_receipt"),self.at+.01);return
                self.fail("unexpected synthetic native handoff op")
            await original_send(raw)
            if (self.hold_when=="after_input_ack" and kind=="computer.commands" and not self.started.is_set()
                    and any(c["line"].startswith("click") for c in d["cmds"])):
                self.started.set();await self.never.wait()
        self.ws.send=native_send;self.revisions=0;self.frame_color="green"
        self.tasks=[asyncio.create_task(self.pump()),asyncio.create_task(self.forward())]
        self.addAsyncCleanup(self.close_joint)

    async def close_joint(self):
        self.host.begin_shutdown()
        if self.app._shutdown_future is not None:await asyncio.wrap_future(self.app._shutdown_future)
        self.reader.feed_eof()
        for t in self.tasks:t.cancel()
        for result in await asyncio.gather(*self.tasks,return_exceptions=True):
            if isinstance(result,Exception):raise result
        creator=getattr(self.host.assistant,"_dsh_live_creator",None)
        if creator is not None:creator.close()

    def synthetic_first(self,data):
        text=data["utterance"]
        if text=="chat":return '{"v":1,"route":"A","disposition":"ready"}\nsynthetic answer'
        if text=="first":rel,act="new","click 500 500"
        elif text=="change":
            self.revisions+=1;rel="revise";act="click 400 400" if self.revisions==1 else "click 750 500"
        else:self.fail("unexpected synthetic utterance")
        return json.dumps(dict(v=1,route="C",relation=rel,goal="synthetic fixture",proposal=act))+"\n"

    def feed(self,m):self.reader.feed_data(json.dumps(m).encode()+b"\n")
    async def send_native(self,kind,data,at):
        await self.s.receive(json.dumps(dict(type=kind,id="fixture",session=self.s.id,ts=at,data=data)))
    async def pump(self):
        while await self.pipe.poll() is not False:pass
    async def forward(self):
        while True:
            msg=await self.writer.items.get()
            if msg["kind"]!="input":continue
            event=msg["event"]
            if event["type"]!="first_decision":continue
            req=event["request"]
            if req["op"]=="reserve":
                self.assertTrue(self.app.ingress.authoritative_reservation(req))
                self.headers.append(req)
            await self.s.receive(json.dumps(dict(type=EVENT,data=req)))
    async def submit(self,text):
        self.assertTrue(self.host.native_first_text(self.owner,text,1))
        return (await asyncio.wait_for(self.finished.get(),2.))[1]

    async def native_release(self,req):
        rb=req["binding"];at=self.at+.1
        await self.send_native("computer.input.nack",dict(scope="user-input",released=[],cmd_ids=[],kouwen_handoff=rb),at)
        await self.send_native(KIND,dict(v=1,op="release_receipt",binding=rb,receipt=dict(session=self.s.id,
            handoff_seq=rb["handoff_seq"],handoff_id=rb["handoff_id"],status="released",
            at=at,frame_floor=self.seq,cancelled_cmd_ids=[],released=[])),at)
        await self.frame("yellow",at+.1)

    async def test_active_update_and_unrelated_answer_cross_both_original_endpoints(self):
        await self.start_original()
        await self.active_update_and_unrelated_answer()

    async def active_update_and_unrelated_answer(self):
        self.assertEqual(await self.submit("first"),"claimed")
        await asyncio.wait_for(self.started.wait(),1)
        prior=self.app.native_c_prior();self.assertIsNotNone(prior)
        self.assertEqual(await self.submit("change"),"deferred")
        req=await asyncio.wait_for(self.releases.get(),1)
        await self.wait_c_state(prior,"computer_handoff")
        self.assertFalse(self.commands)
        self.assertEqual(await self.submit("chat"),"claimed")
        self.assertEqual(self.host.detail,"synthetic answer")
        self.assertIsNone(self.host._dsh_task)
        self.assertEqual(self.app.native_c_prior(),prior)
        await self.native_release(req)
        self.assertEqual((await asyncio.wait_for(self.finished.get(),2))[1],"claimed")
        latest=self.app.native_c_prior()
        self.assertEqual((latest.task_id,latest.revision,latest.native_task_id),
                         (prior.task_id,2,prior.native_task_id))
        await asyncio.wait_for(self.s.job,2)
        a,b=self.headers[1],self.headers[-1]
        self.assertNotEqual(a["request_id"],b["request_id"])
        self.assertEqual((a["utterance_id"],a["task_id"],a["revision"]),(b["utterance_id"],b["task_id"],b["revision"]))
        self.assertEqual([c["line"] for c in self.commands if c["line"].startswith("click")],["click 240 90 left"])
        self.assertEqual((len(self.posts),len(self.resumes)),(5,1))
        self.assertFalse(handoffs(self.s))
        self.assertFalse(self.app.ingress._kept_c)
        self.assertIn("computer_reobserved",{x["status"] for x in self.app.view()["records"]})

    async def test_ack_only_old_input_releases_but_both_endpoints_decline_replay(self):
        await self.start_original()
        self.hold_when="after_input_ack"
        self.assertEqual(await self.submit("first"),"claimed")
        await asyncio.wait_for(self.started.wait(),1)
        self.assertEqual([c["line"] for c in self.commands if c["line"].startswith("click")],["click 160 90 left"])
        self.assertEqual(await self.submit("change"),"deferred")
        req=await asyncio.wait_for(self.releases.get(),1)
        await self.native_release(req)
        async with asyncio.timeout(1):
            while self.app.ingress._kept_c:await asyncio.sleep(.001)
        self.assertEqual((len(self.posts),len(self.resumes)),(2,0))
        self.assertEqual(self.app.view()["records"][-1]["status"],"computer_update_unverified")
        self.assertEqual([c["line"] for c in self.commands if c["line"].startswith("click")],["click 160 90 left"])
        self.assertEqual(self.app.native_c_prior().revision,1)
        self.assertEqual(await self.submit("chat"),"claimed")
        self.assertEqual(self.host.detail,"synthetic answer")

    async def targeted_stop_during_model(self,text):
        await self.start_original()
        self.assertEqual(await self.submit("first"),"claimed")
        await asyncio.wait_for(self.started.wait(),1)
        prior=self.app.native_c_prior()
        self.assertEqual(await self.submit("change"),"deferred")
        req=await asyncio.wait_for(self.releases.get(),1)
        self.hold_final=True
        pending=asyncio.create_task(self.submit(text));self.addAsyncCleanup(self.settle_pending,pending)
        await asyncio.wait_for(self.held_final.wait(),1)
        # The same v1 task/revision is attached to potential A *and* update
        # here; Stop cannot infer the independent utterance's eventual lane.
        self.assertTrue(self.host.native_first_stop(self.owner,prior.task_id,prior.revision+1))
        self.release_final.set()
        status=await asyncio.wait_for(pending,1)
        await self.native_release(req)
        self.assertFalse(self.app.ingress._kept_c);self.assertEqual(len(self.posts),3)
        self.assertFalse(self.commands);self.assertFalse(self.resumes)
        return status

    async def settle_pending(self,task):
        self.release_final.set();await asyncio.gather(task,return_exceptions=True)

    async def test_targeted_stop_while_answer_unclassified_preserves_the_independent_answer(self):
        self.assertEqual(await self.targeted_stop_during_model("chat"),"claimed")
        self.assertEqual(self.host.detail,"synthetic answer")

    async def test_targeted_stop_while_update_unclassified_blocks_its_late_C_claim(self):
        self.assertEqual(await self.targeted_stop_during_model("change"),"retired")
        self.assertFalse(any(r["op"]=="claimed" and r["route"]=="C" and r["native_ref"]["revision"]==2 for r in self.seen))

    async def test_same_clock_release_active_revise_and_proven_new_effect(self):
        await self.start_original(command_clock=True)
        from computer_engine.runtime.verified_readback import COMMAND_CLOCK_FIELD
        from tests.test_direct_owner_bootstrap_regression import CLOCK
        # Simulate only the physical backend's post-return absolute clock
        # on command results. Original owner/ledger/verifier validate it.
        receive=self.s.receive;stamps={}
        async def receive_stamped(msg):
            if not isinstance(msg,bytes):
                e=json.loads(msg)
                if e.get("type")=="computer.command.results":
                    for row in e["data"]["results"]:
                        n=time.monotonic_ns();stamps[row["cmd_id"]]=n
                        row[COMMAND_CLOCK_FIELD]=dict(clock_ref=CLOCK,mono_ns=n)
                    msg=json.dumps(e)
            return await receive(msg)
        self.s.receive=receive_stamped
        await self.active_update_and_unrelated_answer()
        seed=self.s.last_planned[1]._kouwen_session_seed;proof=seed._proof
        click=next(c for c in self.commands if c["line"].startswith("click"))
        self.assertTrue(seed.action_ledger.ready)
        self.assertEqual(proof.ack_clock.mono_ns,stamps[click["cmd_id"]])
        self.assertGreaterEqual(proof.identity.captured_ns,proof.ack_clock.mono_ns)
        await self.wait_c_state(self.app.native_c_prior(),"computer_verified")

    async def wait_c_state(self,ref,status):
        async with asyncio.timeout(1.5):
            while not any(r["requestId"]==ref.request_id and r["status"]==status
                          for r in self.app.view()["records"]):
                await asyncio.sleep(.001)

    async def test_original_running_and_unknown_are_not_success_on_unverified_ack(self):
        await self.start_original(command_clock=True)
        self.hold_when="after_input_ack"
        self.assertEqual(await self.submit("first"),"claimed")
        prior=self.app.native_c_prior()
        await asyncio.wait_for(self.started.wait(),1)
        await self.wait_c_state(prior,"computer_running")
        # An original task.updated saying done is not the visual effect.
        self.feed(dict(type="task",data=dict(task_id=prior.native_task_id,state="done",title="synthetic")))
        await self.wait_c_state(prior,"computer_running")
        self.never.set()
        await asyncio.wait_for(self.s.job,2)
        await self.wait_c_state(prior,"computer_unknown")
        self.assertNotIn("computer_verified",{r["status"] for r in self.app.view()["records"]})

    async def test_original_exact_task_stop_updates_status_without_claiming_effect(self):
        await self.start_original()
        self.assertEqual(await self.submit("first"),"claimed")
        await asyncio.wait_for(self.started.wait(),1)
        prior=self.app.native_c_prior()
        await self.send_native("kouwen.speech.cancel",dict(scope="task",id=str(prior.native_task_id)),self.at+.05)
        await self.wait_c_state(prior,"computer_stopped")
        self.assertFalse(self.commands)
        self.assertEqual(await self.submit("chat"),"claimed")
        self.assertEqual(self.host.detail,"synthetic answer")

    async def test_old_identity_wrong_nonce_and_repeated_state_cannot_overwrite_C(self):
        await self.start_original()
        self.hold_when="after_input_ack"
        self.assertEqual(await self.submit("first"),"claimed")
        prior=self.app.native_c_prior()
        await asyncio.wait_for(self.started.wait(),1)
        await self.wait_c_state(prior,"computer_running")
        running=next(r for r in self.seen if r["op"]=="computer_state")
        self.feed(dict(type="first_decision",data=dict(running,status="verified",nonce="0"*64)))
        self.feed(dict(type="first_decision",data=dict(running,status="verified",
             native_ref=dict(running["native_ref"],revision=prior.revision+1))))
        await asyncio.sleep(.01)
        await self.wait_c_state(prior,"computer_running")
        self.never.set()
        await asyncio.wait_for(self.s.job,2)
        await self.wait_c_state(prior,"computer_verified")
        self.feed(dict(type="first_decision",data=running))
        await self.wait_c_state(prior,"computer_verified")

    async def test_original_brain_stopped_after_failed_ack_is_unknown_not_user_stop(self):
        await self.start_original()
        self.hold_when="never"
        receive=self.s.receive
        async def refused(msg):
            if not isinstance(msg,bytes):
                e=json.loads(msg)
                if e.get("type")=="computer.command.results":
                    for result in e["data"]["results"]:result["ok"]=False
                    msg=json.dumps(e)
            return await receive(msg)
        self.s.receive=refused
        self.assertEqual(await self.submit("first"),"claimed")
        prior=self.app.native_c_prior()
        await asyncio.wait_for(self.s.job,2)
        await self.wait_c_state(prior,"computer_unknown")
        self.assertTrue(self.commands)
        self.assertFalse(any(r["status"]=="computer_stopped" for r in self.app.view()["records"]))
