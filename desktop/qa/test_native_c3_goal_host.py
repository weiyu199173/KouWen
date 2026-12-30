"""Original C3 Host + selected scope with a fictional authenticated native peer.

No actual model, display, input, microphone or DSH. A real synthetic PCM/VAD
and sealed ListeningFinal use the original local activation/Host/IPC paths.
The peer's release/readback replies are explicit software fixtures only.
"""
from dataclasses import asdict
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from computer_engine.runtime import multi_target_wire as wire
from computer_engine.runtime.c_scheduler import NativeCTaskRef
from desktop.assistant.native_c_trial import C_TRIAL_GOAL_CONTINUOUS,C_TRIAL_VOICE_KEYBOARD_MULTIACTION
from desktop.assistant.direct_listening_asr import DirectListeningAsrAccess
from desktop.qa import test_native_direct_asr_p0 as base
from desktop.qa.test_direct_native_launcher import Writer


class GoalPeer(base.AOnlyWriter):
    def __init__(self,reader):
        super().__init__(reader)
        self.plans={};self.defer_once=set();self.reobservations={};self.claimed={}
        self.accepted=[];self.held_text=set();self.observed_inputs={};self.app=None
        self.replies=[];self.next_native_id=11;self.cancelled=[];self.pauses=[]
        self.hold_claim_text=set();self.delayed_claims={};self.overlay_answers={}

    def write(self,raw):
        Writer.write(self,raw)
        ctl=json.loads(raw)
        if ctl["kind"]!="input" or ctl["event"]["type"]!="first_decision":return
        d=ctl["event"]["request"];rid=d["request_id"];op=d["op"]
        if op=="reserve":
            self.headers[rid]=d
            r=wire.owner_reserved(d,nonce="f"*64,frame_hash="e"*64 if d["want_frame"] else None,max_tokens=600)
            self.reservations[rid]=r;self._reply(r);return
        h,r=self.headers[rid],self.reservations[rid]
        if op=="request":
            self.model_requests.append(d)
            if self.app is not None:
                t=self.app.ingress._active_turn
                assert t.ticket.binding.request_id==rid
                self.observed_inputs[rid]=t.ticket.input
            text=d["text"];plan=self.plans.get(text,("A",None,None))
            route,rel,goal=plan[:3]
            transition=plan[3] if len(plan)==4 and "c3_reobserve_new" not in h["direct_grant"] else None
            self._reply(wire.owner_reply(h,r,"submitted",local_only=True))
            attrs=dict(status="completed",model_terminal=True,route=route)
            if route=="A":
                attrs.update(answer=self.overlay_answers.get(text,"合成答复："+text),disposition=rel or "ready")
                if text in self.overlay_answers:attrs["overlay_count"]=1
            else:
                attrs.update(relation=rel,goal=goal,target_alias="new" if rel=="new" else "t1",proposal_hash="c"*64)
                if transition is not None:attrs["transition"]=transition
            rec=wire.owner_reply(h,r,"receipt",**attrs)
            self.receipts[rid]=rec
            if text in self.held_text:self.pending=rec
            else:self._reply(rec)
        elif op=="accept":
            rec=self.receipts[rid];self.accepted.append(d)
            if rec["route"]=="A":
                self._reply(wire.owner_reply(h,r,"claimed",route="A",local_only=True,dsh_session_ref=None,receipt_hash=d["receipt_hash"],
                    **({"overlay_presented":True} if "overlay_count" in rec else {})))
                return
            if self.technical_c:
                self._reply(wire.owner_reply(h,r,"retired",local_only=True));return
            target=next(x for x in h["targets"] if x["alias"]==rec["target_alias"])
            # Native peer constructs exact selected reference from actual
            # Host sealed target envelope; no inferred task from user text.
            tx=self.app.ingress._turns[rid].target_tx
            x=wire.execution_ref(tx.envelope,target["alias"])
            kw=dict(route="C",local_only=True,receipt_hash=d["receipt_hash"],target_alias=target["alias"],execution_ref=asdict(x))
            text=tx.envelope.request.final_text
            if text in self.defer_once or rec.get("transition") is not None:
                self.defer_once.discard(text)
                extra={}
                if rec.get("transition") is not None:
                    extra=dict(transition=rec["transition"],
                        retained_goal_deadline_ns=d["direct_accept"]["retained_goal_deadline_ns"])
                self.reobservations[text]=wire.owner_reply(h,r,"reobserve",route="C",status="ready",
                    retained_final=d["direct_accept"]["retained_final"],frame_hash="d"*64,
                    receipt_hash=d["receipt_hash"],target_alias=target["alias"],execution_ref=asdict(x),**extra)
                self._reply(wire.owner_reply(h,r,"deferred",**kw,**extra));return
            native=target.get("native_task_id")
            if native is None:native=self.next_native_id;self.next_native_id+=1
            n=asdict(NativeCTaskRef.from_binding(x,native))
            n["phase"]="scheduled"
            self.claimed[rid]=dict(kw,native_ref=n)
            reply=wire.owner_reply(h,r,"claimed",dsh_session_ref=None,**self.claimed[rid])
            if text in self.hold_claim_text:self.delayed_claims[rid]=reply
            else:self._reply(reply)
        elif op=="pause":
            self.pauses.append(d) # no fabricated released/paused result
        elif op=="cancel":
            self.cancelled.append(d)
            self._reply(wire.owner_reply(h,r,"retired",local_only=True))

    def state(self,rid,status):
        kw={k:v for k,v in self.claimed[rid].items() if k!="local_only"}
        return wire.owner_reply(self.headers[rid],self.reservations[rid],"computer_state",status=status,**kw)


class GoalHost(unittest.TestCase):
    c_trial=C_TRIAL_GOAL_CONTINUOUS
    capture_with_driver=True
    def eventually(self,check,timeout=5):
        # Real Capture keeps providing quiet PCM while model/native owner
        # release is pending. Keep the synthetic driver fed as well; never
        # suppress the actual source's stall detection or fake authority.
        import time
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            result=check()
            if result:return result
            d=getattr(self,"_voice_driver",None);src=getattr(self,"_voice_src",None)
            if d is not None and src is not None and src.reason is None and d.q.qsize()<2:
                d.push(d.frame(0))
            time.sleep(.02)
        self.fail("fixture condition not reached")
    native_send=base.StandaloneIntegration.native_send
    guide_review=base.StandaloneIntegration.guide_review
    answered=base.StandaloneIntegration.answered

    def setUp(self):
        self.enterContext(patch.object(base,"AOnlyWriter",GoalPeer))
        base.StandaloneIntegration.setUp(self)
        self.h._measure_native_first=True

    def warm(self):
        self.guide_review();self.native_send("initial A")
        self.eventually(lambda:self.answered("initial A"))
        self.writer=self.processes[0].writer
        self.app=self.h._native_first_application;self.writer.app=self.app

    def start_goal(self,text="organize papers",goal="Collect papers and summarize into document"):
        self.writer.plans[text]=("C","new",goal);self.native_send(text)
        ref=self.eventually(lambda:self.app.native_c_prior())
        self.eventually(lambda:self.app.ingress._active_turn is None)
        self.assertEqual(self.app._c_observed[11],goal)
        self.assertEqual(ref.revision,1)
        return ref

    def send_peer(self,message):
        self.launcher.loop.call_soon_threadsafe(self.writer._reply,message)

    def latest_header(self):
        return list(self.writer.headers.values())[-1]

    def open_voice(self,driver):
        from desktop.voice.test_continuous import wait
        self.assertTrue(self.consent.enable(self.owner))
        src=self.h._listening_fixture._source
        self.assertTrue(wait(lambda:src._scope is not None))
        for _ in range(34):driver.push(driver.frame(0))
        self.assertTrue(wait(lambda:src.diagnostic_view()["quietGatePasses"]==1))
        self._voice_driver=driver;self._voice_src=src
        return src

    def test_exact_owner_eof_keeps_bound_dialogue_and_same_voice_receipt(self):
        self._exercise_owner_eof_dialogue(exit_code=0)

    def test_unknown_physical_release_keeps_dialogue_without_new_owner(self):
        self._exercise_owner_eof_dialogue(exit_code=7)

    def _exercise_owner_eof_dialogue(self,exit_code):
        from desktop.voice.test_continuous import Driver
        from freefall.providers import _http
        from computer_engine.runtime.direct_first_provider import ENDPOINT
        import asyncio,httpx
        self.warm();driver=Driver(self,ordered=True)
        # Hold the automatic restart to isolate this existing EOF/audio
        # regression. The next test exercises the actual reconnect.
        gate=asyncio.Event();recover=self.launcher._recover_physical
        async def hold_recovery(old):
            await gate.wait();return await recover(old)
        self.enterContext(patch.object(self.launcher,"_recover_physical",side_effect=hold_recovery))
        self.addCleanup(lambda:self.launcher.loop.call_soon_threadsafe(gate.set))
        received=[]
        async def respond(req):
            self.assertEqual(str(req.url),ENDPOINT)
            p=json.loads(await req.aread())
            self.assertNotIn("image_url",json.dumps(p))
            content=p["messages"][1]["content"]
            if type(content) is list:content=content[-1]["text"]
            received.append(json.loads(content)["utterance"])
            raw='{"v":2,"route":"A","disposition":"ready"}\nreal offline synthetic answer'
            chunks=[{"object":"chat.completion.chunk","id":"fixture","model":"deepseek-flash","choices":[{"index":0,"delta":{"role":"assistant","content":raw},"finish_reason":None}]},
                    {"object":"chat.completion.chunk","id":"fixture","model":"deepseek-flash","choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}]
            return httpx.Response(200,headers={"content-type":"text/event-stream"},content="".join("data: "+json.dumps(x)+"\n\n" for x in chunks)+"data: [DONE]\n\n")
        client=httpx.AsyncClient(transport=httpx.MockTransport(respond))
        self.addCleanup(lambda:asyncio.run(client.aclose()))
        with patch.object(_http,"client",return_value=client),patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,return_value="offline synthetic question"):
            src=self.open_voice(driver);a=self.consent._active;owner=self.consent._owner_authority
            requests=len(self.writer.model_requests)
            self.processes[0].exit_code=exit_code
            self.launcher.loop.call_soon_threadsafe(self.writer.reader.feed_eof)
            self.eventually(lambda:self.app.ingress._physical_detached)
            if exit_code:
                self.eventually(lambda:self.consent._owner_release_unknown is owner)
                self.assertIsNotNone(self.launcher.state)
            else:self.eventually(lambda:self.launcher.state is None)
            self.assertIs(self.consent._active,a)
            self.assertTrue(a.dialogue_current())
            self.assertFalse(owner.owner_scope_current())
            self.assertIs(self.h._native_first_application,self.app)
            driver.utterance(3700,voiced=10,quiet=33)
            self.eventually(lambda:any(r.get("status")=="answer" and r.get("text")=="real offline synthetic answer" for r in self.app.projection.conversation()))
            self.assertEqual(received,["offline synthetic question"])
            self.assertIs(self.h._listening_fixture._source,src)
            self.assertEqual(len(self.writer.model_requests),requests)
            self.assertEqual(len(self.processes),1)
            self.assertTrue(self.consent.revoke(self.owner))
            self.assertTrue(src.join(2))
            self.assertFalse(a.dialogue_current())
            if exit_code:
                self.assertFalse(self.consent.enable(self.owner)) # no positive physical release
                self.assertEqual(len(self.processes),1)

    def test_clean_owner_release_reattaches_same_live_voice_and_retained_cloud_goal(self):
        import asyncio,httpx
        from desktop.voice.test_continuous import Driver
        from freefall.providers import _http
        from computer_engine.runtime.direct_first_provider import ENDPOINT
        from desktop.assistant.persistent_interaction_consent import PhysicalPreparation
        self.warm();driver=Driver(self,ordered=True)
        original_generation=self.app.generation;oldpipe=self.app.pipe;oldwriter=self.writer
        gate=asyncio.Event();recover=self.launcher._recover_physical
        async def delayed(old):
            await gate.wait();return await recover(old)
        self.enterContext(patch.object(self.launcher,"_recover_physical",side_effect=delayed))
        self.addCleanup(lambda:self.launcher.loop.call_soon_threadsafe(gate.set))
        final="新的完整语音目标等待新桌面";goal="New independent synthetic goal after owner replacement"
        cloud=[]
        async def respond(req):
            self.assertEqual(str(req.url),ENDPOINT)
            p=json.loads(await req.aread());self.assertNotIn("image_url",json.dumps(p))
            content=p["messages"][1]["content"]
            if type(content) is list:content=content[-1]["text"]
            cloud.append(json.loads(content)["utterance"])
            raw=json.dumps(dict(v=2,route="C",target="new",relation="new",goal=goal))
            chunks=[{"object":"chat.completion.chunk","id":"fixture","model":"deepseek-flash","choices":[{"index":0,"delta":{"role":"assistant","content":raw},"finish_reason":None}]},
                    {"object":"chat.completion.chunk","id":"fixture","model":"deepseek-flash","choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}]
            return httpx.Response(200,headers={"content-type":"text/event-stream"},content="".join("data: "+json.dumps(x)+"\n\n" for x in chunks)+"data: [DONE]\n\n")
        client=httpx.AsyncClient(transport=httpx.MockTransport(respond));self.addCleanup(lambda:asyncio.run(client.aclose()))
        with patch.object(_http,"client",return_value=client),patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,return_value=final):
            src=self.open_voice(driver);a=self.consent._active;old_witness=self.consent._owner_authority
            requests=len(oldwriter.model_requests)
            self.launcher.loop.call_soon_threadsafe(oldwriter.reader.feed_eof)
            self.eventually(lambda:self.app.ingress._physical_detached and self.launcher.state is None)
            self.assertTrue(self.processes[0].stopped);self.assertFalse(old_witness.owner_scope_current())
            driver.utterance(3700,voiced=10,quiet=33)
            k=self.eventually(lambda:self.app.ingress._intent_wait)
            self.assertEqual(cloud,[final]);self.assertEqual(k.goal,goal)
            self.assertEqual(k.original.binding.owner_generation,original_generation)
            self.launcher.loop.call_soon_threadsafe(gate.set)
            self.eventually(lambda:len(self.processes)==2 and not self.app.ingress._physical_detached,timeout=5)
            new=self.consent._owner_authority
            self.assertIs(type(new),PhysicalPreparation);self.assertIs(new.activation,a)
            self.assertIs(self.consent._active,a);self.assertFalse(a.preparing)
            self.assertIs(self.h._listening_fixture._source,src)
            self.assertIs(self.h._native_first_application,self.app)
            self.assertIsNot(self.app.pipe,oldpipe);self.assertNotEqual(self.app.generation,original_generation)
            self.assertTrue(new.owner_scope_current());self.assertTrue(a.dialogue_current())
            self.assertIs(self.app.ingress._intent_wait,k)
            self.assertIsNone(self.app.native_c_prior())
            writer=self.processes[1].writer;writer.app=self.app;writer.plans[goal]=("C","new",goal)
            cues=[m["event"] for m in writer.sent if m["kind"]=="input" and m["event"].get("type")=="capture_hint"]
            self.assertTrue(cues and cues[-1]["active"] is True)
            self.assertEqual(cues[-1]["generation"],a.generation)
            self.launcher.loop.call_soon_threadsafe(writer.push,dict(type="frame",sent=True,frame_seq=1))
            ref=self.eventually(lambda:self.app.native_c_prior(),timeout=5)
            self.assertEqual(ref.owner_generation,self.app.generation)
            self.assertEqual(ref.task_id,k.decision.envelope.request.task_id)
            self.assertEqual([r["text"] for r in writer.model_requests],[goal])
            self.assertEqual(len(oldwriter.model_requests),requests);self.assertEqual(cloud,[final])
            self.assertEqual(len(self.reviews),0) # guide's existing exact durable review
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(src.join(2))

    def test_failed_owner_recovery_preserves_mic_and_positive_cleanup_allows_reopen(self):
        from desktop.voice.test_continuous import Driver
        from desktop.assistant.persistent_interaction_consent import PhysicalPreparation
        from desktop.assistant.direct_native_launcher import OwnerLaunchStageError
        self.warm();driver=Driver(self,ordered=True);src=self.open_voice(driver)
        a=self.consent._active;old=self.consent._owner_authority
        self.launch_faults.append(OwnerLaunchStageError("activationBeforeNative"))
        self.launcher.loop.call_soon_threadsafe(self.writer.reader.feed_eof)
        self.eventually(lambda:type(self.consent._owner_retirement) is PhysicalPreparation and self.launcher.state is None)
        self.assertIs(self.consent._active,a);self.assertTrue(a.dialogue_current());self.assertFalse(old.owner_scope_current())
        self.assertIs(self.h._listening_fixture._source,src)
        self.assertIs(self.h._native_first_application,self.app);self.assertTrue(self.app.ingress._physical_detached)
        self.assertEqual(len(self.processes),1);self.assertEqual(self.reviews,[])
        self.assertTrue(self.consent.mute(self.owner));self.assertTrue(src.join(2))
        src2=self.open_voice(driver)
        self.assertIsNot(self.consent._active,a);self.assertIsNot(self.h._native_first_application,self.app)
        self.assertEqual(len(self.processes),2);self.assertEqual(self.reviews,[])
        self.assertTrue(self.consent.mute(self.owner));self.assertTrue(src2.join(2))

    def test_revocation_during_physical_recovery_never_creates_new_input_owner(self):
        import asyncio
        from desktop.voice.test_continuous import Driver
        from desktop.assistant.persistent_interaction_consent import PhysicalPreparation
        from desktop.assistant.direct_native_launcher import OwnerGeneration,OwnerLaunchStageError
        self.warm();driver=Driver(self,ordered=True);src=self.open_voice(driver)
        a=self.consent._active
        gate=asyncio.Event();launch=OwnerGeneration.launch
        async def wait_launch(**kw):
            await gate.wait()
            if not kw["direct_activation_current"]():raise OwnerLaunchStageError("activationBeforeNative")
            return await launch(**kw)
        with patch.object(OwnerGeneration,"launch",side_effect=wait_launch):
            self.launcher.loop.call_soon_threadsafe(self.writer.reader.feed_eof)
            self.eventually(lambda:type(self.consent._physical_preparation) is PhysicalPreparation)
            w=self.consent._physical_preparation;self.assertIs(w.activation,a)
            self.assertTrue(self.consent.revoke(self.owner));self.assertFalse(a.dialogue_current())
            self.launcher.loop.call_soon_threadsafe(gate.set)
            self.eventually(lambda:self.launcher.state is None)
            self.assertTrue(src.join(2));self.assertFalse(w.owner_scope_current())
            self.assertEqual(len(self.processes),1)

    def test_isolated_c3_old_ui_and_dsh_records_do_not_block_model_new_or_a(self):
        self.warm()
        with self.h.lock:
            old=(self.h.task,self.h._local_reply,self.h._dsh_task)
            # The isolated constructor has no legacy executor or DSH.
            # Old presentation/foreign history slots are not physical grants.
            self.h.task=self.h._local_reply=self.h._dsh_task=object()
        try:
            self.native_send("A despite stale UI records")
            self.eventually(lambda:any(r.get("status")=="answer" and r.get("text")=="合成答复：A despite stale UI records"
                                       for r in self.app.projection.conversation()))
            text="C despite stale UI records"
            self.writer.plans[text]=("C","new","Independent synthetic goal")
            self.native_send(text)
            ref=self.eventually(lambda:self.app.native_c_prior())
            self.assertEqual([t["alias"] for t in self.writer.headers[ref.request_id]["targets"]],["new"])
            self.assertEqual(self.app._c_observed_goal,"Independent synthetic goal")
        finally:
            with self.h.lock:self.h.task,self.h._local_reply,self.h._dsh_task=old

    def test_c3_host_wait_requires_fresh_scope_on_reply_but_not_every_empty_poll(self):
        import time
        self.warm()
        text="Slow synthetic model"
        self.writer.held_text.add(text)
        self.native_send(text)
        self.eventually(lambda:self.writer.pending is not None)
        turn=self.app.ingress._active_turn;old_live=self.app.ingress._live
        # No packets during this short interval. Only periodic fresh reads,
        # not a full SQLite/OS/capability request every 25ms.
        with patch.object(self.app.ingress,"_live",wraps=old_live) as checked:
            time.sleep(.18)
            self.assertLessEqual(checked.call_count,4)
            # A model packet arriving after actual authority becomes
            # unavailable must never use the previous positive idle result.
            checked.side_effect=lambda *_:False
            self.send_peer(self.writer.pending)
            self.eventually(lambda:self.app.ingress._active_turn is None)
            self.assertGreaterEqual(checked.call_count,1)
        self.assertFalse(self.answered(text))

    def test_c3_transient_host_consent_busy_rechecks_actual_persisted_scope(self):
        import sqlite3
        self.warm();c=self.h._interaction_consent
        scope=self.app.selected();real=c.store.observe
        calls=[]
        busy=sqlite3.OperationalError("synthetic busy");busy.sqlite_errorcode=sqlite3.SQLITE_BUSY
        def observe():
            calls.append(1)
            if len(calls)==1:raise busy
            return real()
        with self.h.lock,patch.object(c.store,"observe",side_effect=observe):
            self.assertIsNotNone(self.app._consent(scope))
        self.assertGreaterEqual(len(calls),2)

    def test_c3_exact_live_voice_onset_safety_veto_does_not_require_provider_ready(self):
        from desktop.voice.test_continuous import Driver
        import time
        self.warm();driver=Driver(self,ordered=True);src=self.open_voice(driver)
        generation=self.consent._active.generation
        def hints():
            return [m["event"] for m in self.writer.sent if m["kind"]=="input"
                    and m["event"].get("type")=="capture_hint"]
        count=len(hints())
        with patch.object(self.app,"ready",return_value=False),patch.object(self.app,"os_permission",return_value=False):
            self.app.capture_hint(generation+1,410,True)
            self.app.capture_hint(generation,411,True)
            self.eventually(lambda:len(hints())>count)
            self.assertEqual(hints()[-1],dict(type="capture_hint",generation=generation,ordinal=411,active=True))
            self.assertFalse(any(e["generation"]==generation+1 for e in hints()))
        self.assertTrue(self.consent.mute(self.owner));self.assertTrue(src.join(2))
        self.app.capture_hint(generation,412,True);time.sleep(.07)
        self.assertFalse(any(e["ordinal"]==412 for e in hints()))

    def test_c3_terminal_claim_gap_does_not_block_next_voice_and_old_plan_is_cancelled(self):
        from desktop.voice.test_continuous import Driver
        self.warm();driver=Driver(self,ordered=True)
        first="old goal has no claim receipt";question="independent ordinary question";new="new distinct goal"
        self.writer.plans[first]=("C","new","Old synthetic goal")
        self.writer.plans[new]=("C","new","New synthetic goal")
        self.writer.hold_claim_text.add(first)
        with patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,side_effect=[first,question,new]):
            src=self.open_voice(driver)
            driver.utterance(3700,voiced=10,quiet=33)
            rid=self.eventually(lambda:next(iter(self.writer.delayed_claims),None))
            self.eventually(lambda:self.app.ingress._claim_lane(self.app.ingress._turns[rid]))
            self.assertIsNone(self.app.ingress._active_turn)
            driver.utterance(3700,voiced=10,quiet=33)
            self.eventually(lambda:self.answered(question),timeout=3)
            self.eventually(lambda:rid not in self.app.ingress._turns) # old ACK is historical only
            self.eventually(lambda:any(c["request_id"]==rid for c in self.writer.cancelled))
            self.assertIsNone(self.app.native_c_prior())
            driver.utterance(3700,voiced=10,quiet=33)
            newer=self.eventually(lambda:self.app.native_c_prior(),timeout=3)
            self.assertNotEqual(newer.request_id,rid)
            self.assertEqual(self.app._c_observed_goal,"New synthetic goal")
            # Genuine old exact claim arrives only after a genuinely newer
            # physical identity. It cannot override current foreground.
            self.send_peer(self.writer.delayed_claims[rid])
            self.eventually(lambda:rid not in self.app.ingress._turns)
            self.assertEqual(self.app.native_c_prior(),newer)
            self.assertEqual(self.app._c_observed_goal,"New synthetic goal")
            self.send_peer(self.writer.state(rid,"running"))
            self.send_peer(self.writer.state(rid,"stopped"))
            self.assertEqual([r["text"] for r in self.writer.model_requests[-3:]],[first,question,new])
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(src.join(2))

    def test_exact_stop_menu_handles_pending_claim_side_lane_not_newer_goal(self):
        from dataclasses import replace
        self.warm();old="synthetic pending C claim"
        self.writer.plans[old]=("C","new","synthetic old goal")
        self.writer.hold_claim_text.add(old)
        self.native_send(old)
        rid=self.eventually(lambda:next(iter(self.writer.delayed_claims),None))
        self.eventually(lambda:self.app.ingress._claim_lane(self.app.ingress._turns[rid]))
        self.assertIsNone(self.app.ingress._active_turn)
        self.assertIsNone(self.app.native_c_prior())
        actions=self.h.native_first_user_actions()
        self.assertTrue(self.h.snapshot(native=True)["nativeFirstControls"]["stop"])
        choice=next(x for x in actions["stop_choices"]() if x.intent_request_id==rid)
        target=self.app.ingress._turns[rid].ticket.selection.target.selected_target
        self.assertEqual((choice.task_id,choice.revision),(target.task_id,target.revision))
        self.assertFalse(actions["stop_choice"](replace(choice,intent_request_id="stale")))
        self.assertFalse(actions["stop_choice"](replace(choice,revision=choice.revision+1)))
        self.assertFalse(self.app.ingress._turns[rid].veto.is_set())
        self.assertEqual(actions["stop_choice"](choice),"pending_requested")
        self.eventually(lambda:rid not in self.app.ingress._turns)
        self.eventually(lambda:any(c["request_id"]==rid for c in self.writer.cancelled))
        self.assertEqual(len([c for c in self.writer.cancelled if c["request_id"]==rid]),1)
        self.assertEqual(self.writer.cancelled[-1]["nonce"],self.writer.reservations[rid]["nonce"])
        self.assertEqual(self.app.projection._items[rid]["status"],"withdrawn_unknown")
        self.assertIsNone(self.app.native_c_prior())
        self.assertFalse(actions["stop_choice"](choice))
        new="synthetic different new goal";self.writer.plans[new]=("C","new","new objective")
        self.native_send(new)
        ref=self.eventually(lambda:self.app.native_c_prior())
        self.assertNotEqual(ref.request_id,rid)
        self.send_peer(self.writer.delayed_claims[rid])
        self.assertFalse(actions["stop_choice"](choice))
        self.assertEqual(self.app.native_c_prior(),ref)
        self.assertFalse(any(c["request_id"]==ref.request_id for c in self.writer.cancelled))

    def test_c3_pending_claim_retired_on_exact_voice_mute(self):
        from desktop.voice.test_continuous import Driver
        self.warm();driver=Driver(self,ordered=True)
        first="old goal pending mute"
        self.writer.plans[first]=("C","new","Old goal")
        self.writer.hold_claim_text.add(first)
        with patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,return_value=first):
            src=self.open_voice(driver);driver.utterance(3700,voiced=10,quiet=33)
            rid=self.eventually(lambda:next(iter(self.writer.delayed_claims),None))
            self.eventually(lambda:self.app.ingress._claim_lane(self.app.ingress._turns[rid]))
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(src.join(2))
            self.eventually(lambda:rid not in self.app.ingress._turns)
            self.eventually(lambda:any(c["request_id"]==rid for c in self.writer.cancelled))
            self.send_peer(self.writer.delayed_claims[rid])
            self.native_send("ordinary keyboard after mute")
            self.eventually(lambda:self.answered("ordinary keyboard after mute"))
            self.assertIsNone(self.app.native_c_prior())

    def test_c3_pending_claim_is_closed_on_app_shutdown(self):
        self.warm();first="old pending on exit"
        self.writer.plans[first]=("C","new","Old goal")
        self.writer.hold_claim_text.add(first)
        self.native_send(first)
        rid=self.eventually(lambda:next(iter(self.writer.delayed_claims),None))
        self.eventually(lambda:self.app.ingress._claim_lane(self.app.ingress._turns[rid]))
        self.h.begin_shutdown()
        self.eventually(lambda:self.app.ingress._closed and not self.app.ingress._turns)
        self.assertIsNone(self.app.native_c_prior())

    def test_capture_failure_in_native_claim_gap_does_not_orphan_new_goal_model_admission(self):
        from desktop.voice.test_continuous import Driver
        self.warm();driver=Driver(self,ordered=True)
        first="滚动网页，第一次原生声明未收到"
        second="重新开麦后打开计算器"
        self.writer.plans[first]=("C","new","Initial synthetic goal")
        self.writer.plans[second]=("C","new","New independent synthetic goal")
        self.writer.hold_claim_text.add(first)
        with patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,side_effect=[first,second]):
            src=self.open_voice(driver);activation=self.consent._active
            driver.utterance(3700,voiced=10,quiet=33)
            rid=self.eventually(lambda:next(iter(self.writer.delayed_claims),None))
            # Model accepted and native peer has its actual scheduled
            # identity, but the Host has not consumed the claim. Reproduce
            # real source retirement while original await is in the gap.
            self.assertTrue(self.app.ingress._turns[rid].accepted)
            self.assertTrue(self.app.ingress._claim_lane(self.app.ingress._turns[rid]))
            self.assertIsNone(self.app.native_c_prior())
            self.assertTrue(src.stop("capture_failed"));self.assertTrue(src.join(2))
            self.eventually(lambda:rid not in self.app.ingress._turns)
            self.eventually(lambda:any(c["request_id"]==rid for c in self.writer.cancelled))
            self.assertIsNone(self.app.native_c_prior())
            self.assertIsNone(self.app._c_trial_claim)
            self.assertFalse(activation.local_current())
            # Same scoped review, next genuine microphone activation. An
            # old local latch must not erase the new request's C candidate.
            src2=self.open_voice(driver);self.assertIsNot(self.consent._active,activation)
            driver.utterance(3700,voiced=10,quiet=33)
            new=self.eventually(lambda:(ref if (ref:=self.app.native_c_prior()) and ref.request_id!=rid else None))
            self.eventually(lambda:self.app.ingress._active_turn is None)
            self.assertEqual([t["alias"] for t in self.writer.headers[new.request_id]["targets"]],["new"])
            self.assertNotIn("prior_c",self.writer.headers[new.request_id]["direct_grant"])
            self.assertEqual(self.app._c_trial_claim,new.request_id)
            self.assertEqual(len([m for m in self.writer.model_requests if m["text"]==second]),1)
            # Late old authenticated native state and claim are historical
            # only. They cannot revive old input or replace the new exact
            # foreground (never fabricate old claim/complete evidence).
            self.send_peer(self.writer.delayed_claims[rid])
            self.send_peer(self.writer.state(rid,"running"));self.send_peer(self.writer.state(rid,"stopped"))
            self.native_send("ordinary answer after late old claim")
            self.eventually(lambda:self.answered("ordinary answer after late old claim"))
            self.assertEqual(self.app.native_c_prior(),new)
            self.assertFalse(any(row.get("requestId")==rid and row.get("status") in ("computer_scheduled","computer_verified")
                                 for row in self.app.projection.view()))
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(src2.join(2))

    def test_durable_c2_scope_not_inherited_and_new_goal_target(self):
        from desktop.qa.native_startup_guide import Display,_NativeGuideReview
        d=Display(2,"Synthetic selected display",1440,900,1.,"c"*64)
        guide=_NativeGuideReview(SimpleNamespace(profile=self.h.assistant.path,audio_transport="direct",
            c_trial=C_TRIAL_VOICE_KEYBOARD_MULTIACTION),d)
        self.assertTrue(guide.commit(d,confirmed=True))
        self.assertFalse(self.consent.store.matches(self.consent.store.observe(),self.launcher.selected()))
        self.assertEqual(json.loads(self.launcher.selected().canonical())["schema"],9)
        # The new reviewed grant is explicit, rather than a second launch.
        self.warm();ref=self.start_goal()
        self.assertEqual(self.latest_header()["targets"][0]["alias"],"new")
        self.assertIsNone(self.latest_header()["direct_grant"]["dsh_configuration"])
        self.assertIsNone(self.h._listening_fixture)
        self.assertEqual(len(self.processes),1)
        self.assertEqual(self.app.native_c_prior(),ref)

    def test_sealed_voice_cloud_pause_continue_then_end_preserves_open_mic(self):
        from desktop.voice.test_continuous import Driver
        self.warm();driver=Driver(self,ordered=True)
        goal="synthetic long paper goal";start="合成任务目标"
        pause="好，先等我一下吧";resume="接着它刚才还没做完的事情";end="这一件事作罢"
        ordinary="请介绍一下暂停这个词的含义"
        self.writer.plans[start]=("C","new",goal)
        self.writer.plans[pause]=("A","pause",None)
        self.writer.plans[resume]=("C","continue",goal)
        self.writer.plans[end]=("A","end",None)
        with patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,
                          side_effect=[start,ordinary,pause,resume,end]):
            src=self.open_voice(driver);activation=self.consent._active
            driver.utterance(3700,voiced=10,quiet=33)
            old=self.eventually(lambda:self.app.native_c_prior())
            self.eventually(lambda:self.app.ingress._active_turn is None)
            self.send_peer(self.writer.state(old.request_id,"running"))
            self.eventually(lambda:self.app._c_observed[9]=="running")
            driver.utterance(3700,voiced=10,quiet=33)
            self.eventually(lambda:self.answered(ordinary))
            # Every genuine new complete final now retires the older plan.
            # A ready answer is not an instruction to resume old mechanics.
            self.eventually(lambda:self.writer.pauses)
            old_park=dict(self.app.native_c_cancel(old.task_id,old.revision),op="pause")
            self.assertEqual(self.writer.pauses[0],old_park)
            # Actual mechanical park receipt, never manufactured by A.
            self.assertEqual(self.app._c_observed[9],"running")
            self.send_peer(self.writer.state(old.request_id,"goal_paused"))
            self.eventually(lambda:self.app._c_observed[9]=="goal_paused")
            driver.utterance(3700,voiced=10,quiet=33)
            self.eventually(lambda:any(m["text"]==pause for m in self.writer.model_requests))
            self.eventually(lambda:self.app.ingress._active_turn is None)
            self.assertFalse(self.answered(pause))
            self.assertEqual(self.app._c_observed[9],"goal_paused")
            self.assertTrue(all(w==old_park for w in self.writer.pauses))
            driver.utterance(3700,voiced=10,quiet=33)
            new=self.eventually(lambda:(r if (r:=self.app.native_c_prior()) and r.revision==2 else None))
            self.eventually(lambda:self.app.ingress._active_turn is None)
            self.assertEqual((new.task_id,new.native_task_id),(old.task_id,old.native_task_id))
            self.assertEqual({t["alias"] for t in self.latest_header()["targets"]},{"new","t1"})
            self.assertTrue(any(m["text"]==resume for m in self.writer.model_requests))
            self.assertEqual(self.app._c_observed[11],goal)
            self.assertIs(self.consent._active,activation)
            self.send_peer(self.writer.state(new.request_id,"running"))
            self.eventually(lambda:self.app._c_observed[9]=="running")
            driver.utterance(3700,voiced=10,quiet=33)
            self.eventually(lambda:self.writer.cancelled)
            self.assertEqual(self.writer.cancelled[-1],self.app.native_c_cancel(new.task_id,new.revision))
            self.assertTrue(any(m["text"]==end for m in self.writer.model_requests))
            self.assertFalse(self.answered(end))
            self.send_peer(self.writer.state(new.request_id,"stopped"))
            self.eventually(lambda:self.app._c_observed[9]=="stopped")
            self.assertIs(self.consent._active,activation)
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(src.join(2))

    def test_current_goal_identity_retained_voice_reobserve_and_late_old_reply(self):
        from desktop.voice.test_continuous import Driver
        self.warm();old=self.start_goal()
        self.send_peer(self.writer.state(old.request_id,"running"))
        self.eventually(lambda:self.app._c_observed[9]=="running")
        text="revise destination";new_goal="Collect papers and summarize into another document"
        self.writer.plans[text]=("C","revise",new_goal)
        self.writer.defer_once.add(text);driver=Driver(self,ordered=True)
        with patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,return_value=text):
            src=self.open_voice(driver)
            activation=self.consent._active
            driver.utterance(3700,voiced=10,quiet=33)
            kept=self.eventually(lambda:next((k for k in self.app.ingress._kept_c.values() if k.confirmed),None))
            self.assertIs(kept.voice_activation,activation)
            self.assertEqual(kept.prior,old)
            self.assertEqual((kept.execution_ref.task_id,kept.execution_ref.revision),(old.task_id,2))
            self.assertEqual([t["alias"] for t in self.latest_header()["targets"]],["new","t1"])
            self.assertTrue(self.latest_header()["direct_grant"]["c3_new_goal"])
            self.assertEqual(self.latest_header()["direct_grant"]["prior_c"],asdict(old))
            self.assertEqual(self.latest_header()["targets"][1]["allowed"],[["C","continue"],["C","revise"]])
            # No newer completed final: this is still the latest sealed
            # intent, so physical reobservation may plan the retained goal.
            self.assertEqual(self.app.native_c_prior(),old)
            self.send_peer(self.writer.reobservations[text])
            now=self.eventually(lambda:(r if (r:=self.app.native_c_prior()) and r.revision==2 else None))
            self.assertEqual((now.task_id,now.native_task_id),(old.task_id,old.native_task_id))
            self.assertEqual(self.app._c_observed[11],new_goal)
            ad=self.writer.observed_inputs[now.request_id]
            self.assertIsNone(ad.receipt)
            self.assertIs(ad.voice_activation,activation)
            self.assertEqual(ad.utterance_id,kept.binding.utterance_id)
            self.assertEqual(ad.source_generation,kept.generation)
            self.assertEqual(len([m for m in self.writer.model_requests if m["text"]==text]),2)
            self.assertEqual(self.app.ingress.performance_snapshot()["sources"]["voice"]["counts"]["admitted"],2)
            # Old authenticated status and duplicate ready are not current.
            self.send_peer(self.writer.state(old.request_id,"verified"))
            self.send_peer(self.writer.reobservations[text])
            self.native_send("another A")
            self.eventually(lambda:self.answered("another A"))
            self.assertEqual(self.app.native_c_prior(),now)
            self.assertNotEqual(self.app._c_observed[9],"verified")
            self.assertEqual(len([m for m in self.writer.model_requests if m["text"]==text]),2)
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(src.join(2))

    def test_mute_discards_retained_old_voice_but_not_keyboard_or_a(self):
        from desktop.voice.test_continuous import Driver
        self.warm();old=self.start_goal()
        self.writer.plans["old voice revision"]=("C","revise","Revised goal")
        self.writer.defer_once.add("old voice revision");driver=Driver(self,ordered=True)
        with patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,return_value="old voice revision"):
            src=self.open_voice(driver);first=self.consent._active
            driver.utterance(3700,voiced=10,quiet=33)
            kept=self.eventually(lambda:next((k for k in self.app.ingress._kept_c.values() if k.confirmed),None))
            self.assertIs(kept.voice_activation,first)
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(src.join(2))
            self.assertFalse(self.app.ingress._kept_c)
            self.send_peer(self.writer.reobservations["old voice revision"])
            self.native_send("keyboard A after mute");self.eventually(lambda:self.answered("keyboard A after mute"))
            self.assertEqual(self.app.native_c_prior(),old)
            self.assertEqual(len([m for m in self.writer.model_requests if m["text"]=="old voice revision"]),1)
            # New mic generation must not revive the previous receipt.
            src2=self.open_voice(driver);self.assertIsNot(self.consent._active,first)
            self.send_peer(self.writer.reobservations["old voice revision"])
            self.native_send("keyboard A with new mic");self.eventually(lambda:self.answered("keyboard A with new mic"))
            self.assertEqual(len([m for m in self.writer.model_requests if m["text"]=="old voice revision"]),1)
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(src2.join(2))
        self.assertEqual(len(self.processes),1)

    def test_goal_paused_retains_current_task_and_continue_preserves_goal(self):
        self.warm();old=self.start_goal();goal=self.app._c_observed[11]
        self.send_peer(self.writer.state(old.request_id,"goal_paused"))
        self.eventually(lambda:self.app._c_observed[9]=="goal_paused")
        self.native_send("question during pause");self.eventually(lambda:self.answered("question during pause"))
        self.assertEqual([t["alias"] for t in self.latest_header()["targets"]],["new","t1"])
        self.assertTrue(self.latest_header()["direct_grant"]["c3_new_goal"])
        self.assertTrue(any(r["status"]=="computer_goal_paused" for r in self.app.projection.conversation()))
        self.writer.plans["continue my task"]=("C","continue","continue")
        self.native_send("continue my task")
        now=self.eventually(lambda:(r if (r:=self.app.native_c_prior()) and r.revision==2 else None))
        self.assertEqual((now.task_id,now.native_task_id),(old.task_id,old.native_task_id))
        self.assertEqual(self.app._c_observed[11],goal)
        self.send_peer(self.writer.state(now.request_id,"verified"))
        self.eventually(lambda:self.app._c_observed[9]=="verified")
        self.native_send("question after verified");self.eventually(lambda:self.answered("question after verified"))
        self.assertEqual([t["alias"] for t in self.latest_header()["targets"]],["new"])

    def test_c3_paused_only_exact_native_stop_can_end_same_revision(self):
        self.warm();old=self.start_goal()
        self.send_peer(self.writer.state(old.request_id,"goal_paused"))
        self.eventually(lambda:self.app._c_observed[9]=="goal_paused")
        old_row=next(r for r in self.app.projection.conversation() if r["requestId"]==old.request_id)
        self.send_peer(self.writer.state(old.request_id,"verified"))
        self.native_send("A still paused");self.eventually(lambda:self.answered("A still paused"))
        self.assertEqual(self.app._c_observed[9],"goal_paused")
        self.assertIsNotNone(self.app.native_c_cancel(old.task_id,old.revision))
        self.assertIsNone(self.app.native_c_cancel(old.task_id,old.revision+1))
        # The pause caused by a newer final is mechanical, not an end.
        # Exercise the actual explicit Stop entry before the native receipt.
        self.assertTrue(self.app.stop_task(old.task_id,old.revision))
        self.eventually(lambda:self.writer.cancelled)
        self.assertEqual(self.writer.cancelled[-1],self.app.native_c_cancel(old.task_id,old.revision))
        self.send_peer(self.writer.state(old.request_id,"stopped"))
        self.eventually(lambda:self.app._c_observed[9]=="stopped")
        row=next(r for r in self.app.projection.conversation() if r["requestId"]==old.request_id)
        self.assertEqual(row["status"],"computer_stopped")
        self.assertEqual(row.get("elapsedMs"),old_row.get("elapsedMs"))
        self.assertEqual(self.app.native_c_prior(),old)

    def test_pending_voice_target_veto_does_not_cancel_unclassified_a(self):
        from desktop.voice.test_continuous import Driver
        self.warm();old=self.start_goal()
        driver=Driver(self,ordered=True)
        text="ordinary voice question with current goal"
        self.writer.held_text.add(text)
        with patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,return_value=text):
            src=self.open_voice(driver)
            driver.utterance(3700,voiced=10,quiet=33)
            self.eventually(lambda:self.writer.pending is not None)
            turn=self.app.ingress._active_turn
            self.assertIn(("C","revise"),turn.ticket.selection.allowed)
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(src.join(2))
            self.assertIn("t1",turn.target_veto)
            self.assertFalse(turn.veto.is_set())
            self.send_peer(self.writer.pending)
            self.eventually(lambda:self.answered(text))
            self.assertEqual(self.app.native_c_prior(),old)
        text="late C revise"
        self.writer.plans[text]=("C","revise","new goal")
        self.writer.held_text.add(text);self.writer.pending=None
        with patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,return_value=text):
            src=self.open_voice(driver)
            driver.utterance(3700,voiced=10,quiet=33)
            self.eventually(lambda:self.writer.pending is not None)
            turn=self.app.ingress._active_turn
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(src.join(2))
            self.assertIn("t1",turn.target_veto)
            n=len(self.writer.accepted)
            self.send_peer(self.writer.pending)
            self.eventually(lambda:self.app.ingress._active_turn is None)
            self.assertEqual(len(self.writer.accepted),n)
            self.assertEqual(self.app.native_c_prior(),old)

    def pending_new(self,transition,text="another goal",goal="new independent full goal"):
        self.writer.plans[text]=("C","new",goal,transition)
        self.native_send(text)
        k=self.eventually(lambda:(v if (v:=self.app.ingress.pending_c3_new()) is not None and v.confirmed and v.binding.final_text==text else None))
        self.eventually(lambda:self.app.ingress._active_turn is None)
        self.assertEqual(k.transition,transition)
        self.assertEqual(k.goal,goal)
        self.assertNotEqual(k.execution_ref.task_id,k.prior.task_id)
        self.assertEqual(k.execution_ref.revision,1)
        self.assertIsNone(k.execution_ref.native_task_id)
        self.assertGreater(k.deadline,k.binding.deadline_ns)
        return k

    def test_distinct_replace_requires_old_exact_terminal_then_same_new_task_id(self):
        self.warm();old=self.start_goal("calculator","calculate a result")
        self.send_peer(self.writer.state(old.request_id,"running"));self.eventually(lambda:self.app._c_observed[9]=="running")
        k=self.pending_new("replace","now open paper","Find Baidu research paper")
        self.assertEqual(self.app.native_c_prior(),old)
        self.assertEqual([t["alias"] for t in self.latest_header()["targets"]],["new","t1"])
        self.assertEqual(self.latest_header()["direct_grant"]["prior_c"],asdict(old))
        self.assertTrue(self.latest_header()["direct_grant"]["c3_new_goal"])
        self.assertEqual(self.writer.accepted[-1]["direct_accept"]["transition"],"replace")
        self.assertEqual(self.writer.accepted[-1]["direct_accept"]["retained_goal_deadline_ns"],k.deadline)
        ready=self.writer.reobservations["now open paper"]
        self.send_peer(dict(ready,retained_goal_deadline_ns=k.deadline+1))
        self.send_peer(dict(ready,transition="queue"))
        self.assertIs(self.app.ingress.pending_c3_new(),k);self.assertEqual(self.app.native_c_prior(),old)
        self.assertEqual([t["alias"] for t in self.latest_header()["targets"]],["new","t1"])
        self.send_peer(self.writer.state(old.request_id,"interrupted"));self.eventually(lambda:self.app._c_observed[9]=="interrupted")
        self.send_peer(ready)
        now=self.eventually(lambda:(r if (r:=self.app.native_c_prior()) and r.task_id==k.execution_ref.task_id else None))
        self.assertEqual(now.revision,1);self.assertNotEqual(now.native_task_id,old.native_task_id)
        self.assertNotEqual(now.request_id,k.request_id);self.assertEqual(self.app._c_observed[11],k.goal)
        hdr=self.writer.headers[now.request_id]
        self.assertEqual([t["alias"] for t in hdr["targets"]],["new"])
        self.assertEqual(hdr["task_id"],k.execution_ref.task_id)
        self.assertEqual(hdr["direct_grant"]["c3_reobserve_new"],k.token)
        self.assertEqual(hdr["direct_grant"]["prior_c"],asdict(old))
        self.assertEqual(hdr["utterance_id"],k.binding.utterance_id)
        self.assertEqual(self.writer.observed_inputs[now.request_id].retained_new,k)
        rows=self.app.projection.conversation()
        self.assertTrue(any(r["taskId"]==old.task_id and r["status"]=="computer_interrupted" for r in rows))
        self.assertEqual(sum(r["taskId"]==now.task_id and r["revision"]==1 for r in rows),1)
        self.send_peer(ready);self.send_peer(self.writer.state(old.request_id,"verified"))
        self.native_send("A after fresh task");self.eventually(lambda:self.answered("A after fresh task"))
        self.assertEqual(self.app.native_c_prior(),now)
        self.assertEqual(len([m for m in self.writer.model_requests if m["text"]=="now open paper"]),2)

    def test_replace_voice_outer_session_stays_open_after_old_goal_feedback(self):
        from desktop.voice.test_continuous import Driver
        self.warm();old=self.start_goal();driver=Driver(self,ordered=True)
        text="open new paper";goal="Read paper instead of current goal"
        self.writer.plans[text]=("C","new",goal,"replace")
        with patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,return_value=text):
            src=self.open_voice(driver);activation=self.consent._active
            driver.utterance(3700,voiced=10,quiet=33)
            k=self.eventually(lambda:(v if (v:=self.app.ingress.pending_c3_new()) is not None and v.confirmed else None))
            self.assertEqual(k.transition,"replace");self.assertIs(k.voice_activation,activation)
            self.assertEqual(self.app.native_c_prior(),old)
            # The newest final remains retained while actual release is
            # pending. No newer complete final is inserted into this case.
            self.assertEqual(self.app.native_c_prior(),old)
            self.send_peer(self.writer.state(old.request_id,"verified"));self.eventually(lambda:self.app._c_observed[9]=="verified")
            self.assertTrue(self.h.snapshot(native=True)["voice"]["active"]);self.assertIs(self.consent._active,activation)
            self.send_peer(self.writer.reobservations[text])
            now=self.eventually(lambda:(r if (r:=self.app.native_c_prior()) and r.task_id==k.execution_ref.task_id else None))
            ad=self.writer.observed_inputs[now.request_id];self.assertIsNone(ad.receipt)
            self.assertIs(ad.voice_activation,activation);self.assertEqual(ad.utterance_id,k.binding.utterance_id)
            self.send_peer(self.writer.state(now.request_id,"verified"));self.eventually(lambda:self.app._c_observed[9]=="verified")
            self.assertTrue(self.h.snapshot(native=True)["voice"]["active"])
            self.assertIs(self.consent._active,activation)
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(src.join(2))
        self.assertEqual(len(self.processes),1)

    def test_pending_replace_stop_only_cancels_own_retained_nonce_not_old(self):
        self.warm();old=self.start_goal();k=self.pending_new("replace")
        self.assertIsNone(self.app.ingress.retained_prior_for_stop(k.execution_ref.task_id,1))
        self.assertFalse(self.app.stop_task(k.execution_ref.task_id,2))
        self.assertTrue(self.app.stop_task(k.execution_ref.task_id,1))
        self.eventually(lambda:any(c["request_id"]==k.request_id for c in self.writer.cancelled))
        self.assertFalse(self.app.ingress._kept_c);self.assertEqual(self.app.native_c_prior(),old)
        self.assertFalse(any(c["request_id"]==old.request_id for c in self.writer.cancelled))
        self.send_peer(self.writer.reobservations["another goal"])
        self.native_send("keyboard A after cancelling queue");self.eventually(lambda:self.answered("keyboard A after cancelling queue"))
        self.assertEqual(len([m for m in self.writer.model_requests if m["text"]=="another goal"]),1)
        self.assertEqual(self.app.native_c_prior(),old)

    def test_retained_new_voice_mute_cancels_only_that_generation(self):
        from desktop.voice.test_continuous import Driver
        self.warm();old=self.start_goal();driver=Driver(self,ordered=True)
        text="replace voice goal";self.writer.plans[text]=("C","new","independent goal","replace")
        with patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,return_value=text):
            src=self.open_voice(driver);activation=self.consent._active
            driver.utterance(3700,voiced=10,quiet=33)
            k=self.eventually(lambda:(v if (v:=self.app.ingress.pending_c3_new()) is not None and v.confirmed else None))
            self.assertIs(k.voice_activation,activation)
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(src.join(2))
            self.eventually(lambda:any(c["request_id"]==k.request_id for c in self.writer.cancelled))
            self.assertFalse(any(c["request_id"]==old.request_id for c in self.writer.cancelled))
            self.send_peer(self.writer.state(old.request_id,"verified"));self.eventually(lambda:self.app._c_observed[9]=="verified")
            src2=self.open_voice(driver);self.assertIsNot(self.consent._active,activation)
            self.send_peer(self.writer.reobservations[text])
            self.native_send("keyboard A after new mic");self.eventually(lambda:self.answered("keyboard A after new mic"))
            self.assertEqual(len([m for m in self.writer.model_requests if m["text"]==text]),1)
            self.assertEqual(self.app.native_c_prior(),old)
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(src2.join(2))

    def test_fresh_resume_cannot_change_retained_exact_goal(self):
        self.warm();old=self.start_goal();k=self.pending_new("replace")
        self.send_peer(self.writer.state(old.request_id,"verified"));self.eventually(lambda:self.app._c_observed[9]=="verified")
        self.writer.plans["another goal"]=("C","new","a different invented goal","replace")
        n=len(self.writer.accepted)
        self.send_peer(self.writer.reobservations["another goal"])
        self.eventually(lambda:any(c["request_id"]==k.request_id for c in self.writer.cancelled))
        self.assertEqual(len(self.writer.accepted),n)
        self.assertEqual(self.app.native_c_prior(),old)
        self.assertTrue(any(r["taskId"]==k.execution_ref.task_id and r["status"]=="computer_update_unverified"
                            for r in self.app.projection.conversation()))

    def test_old_revision_changed_while_new_waits_no_silent_rebinding(self):
        self.warm();old=self.start_goal();k=self.pending_new("replace")
        self.writer.plans["correct old task"]=("C","revise","Changed only old goal")
        self.native_send("correct old task")
        newer=self.eventually(lambda:(r if (r:=self.app.native_c_prior()) and r.revision==2 else None))
        self.assertEqual(newer.task_id,old.task_id)
        self.send_peer(self.writer.state(newer.request_id,"verified"))
        self.eventually(lambda:self.app._c_observed[9]=="verified")
        self.send_peer(self.writer.reobservations["another goal"])
        self.eventually(lambda:any(c["request_id"]==k.request_id for c in self.writer.cancelled))
        self.assertEqual(self.app.native_c_prior(),newer)
        self.assertEqual(len([m for m in self.writer.model_requests if m["text"]=="another goal"]),1)
        self.assertTrue(any(r["taskId"]==k.execution_ref.task_id and r["status"]=="computer_update_stopped"
                            for r in self.app.projection.conversation()))

    def test_ready_without_exact_old_release_refuses_new_input(self):
        self.warm();old=self.start_goal();k=self.pending_new("replace")
        self.send_peer(self.writer.reobservations["another goal"])
        self.eventually(lambda:self.app.ingress.pending_c3_new() is None)
        self.eventually(lambda:any(c["request_id"]==k.request_id for c in self.writer.cancelled))
        self.native_send("A after unverified release");self.eventually(lambda:self.answered("A after unverified release"))
        self.assertEqual(len([m for m in self.writer.model_requests if m["text"]=="another goal"]),1)
        self.assertEqual(self.app.native_c_prior(),old)

    def test_latest_model_replacement_supersedes_old_retained_candidate(self):
        self.warm();old=self.start_goal()
        self.send_peer(self.writer.state(old.request_id,"running"))
        self.eventually(lambda:self.app._c_observed[9]=="running")
        first=self.pending_new("replace","first new goal","First independent goal")
        second=self.pending_new("replace","second new goal","Latest independent goal")
        self.assertNotEqual(first.request_id,second.request_id)
        self.assertEqual(self.app.ingress.pending_c3_new(),second)
        self.assertNotIn(first.request_id,self.app.ingress._kept_c)
        self.eventually(lambda:any(c["request_id"]==first.request_id for c in self.writer.cancelled))
        self.send_peer(self.writer.reobservations["first new goal"])
        self.assertEqual(self.app.native_c_prior(),old)
        self.assertIs(self.app.ingress.pending_c3_new(),second)
        self.send_peer(self.writer.state(old.request_id,"interrupted"))
        self.eventually(lambda:self.app._c_observed[9]=="interrupted")
        self.send_peer(self.writer.reobservations["second new goal"])
        now=self.eventually(lambda:(r if (r:=self.app.native_c_prior()) and r.task_id==second.execution_ref.task_id else None))
        self.assertNotEqual(now.task_id,first.execution_ref.task_id)
        self.assertEqual(self.app._c_observed[11],second.goal)
        self.assertEqual(len([m for m in self.writer.model_requests if m["text"]=="first new goal"]),1)

    def test_obsolete_automatic_queue_or_suspend_does_not_override_replace_policy(self):
        self.warm();old=self.start_goal()
        n=len(self.writer.accepted)
        for transition in ("queue","suspend"):
            text="obsolete mode "+transition
            self.writer.plans[text]=("C","new","independent new goal",transition)
            self.native_send(text)
            self.eventually(lambda:any(m["text"]==text for m in self.writer.model_requests))
            self.eventually(lambda:self.app.ingress._active_turn is None)
            self.assertEqual(len(self.writer.accepted),n)
            self.assertIsNone(self.app.ingress.pending_c3_new())
            self.assertEqual(self.app.native_c_prior(),old)
            self.assertTrue(any(r["status"]=="blocked_owner_input" for r in self.app.projection._items.values()))
            self.assertFalse(any(r["status"]=="route_not_authorized" for r in self.app.projection._items.values()))

    def test_transition_new_goal_without_required_mode_rejected(self):
        self.warm();old=self.start_goal()
        self.writer.plans["bad new proposal"]=("C","new","new unrelated goal")
        n=len(self.writer.accepted)
        self.native_send("bad new proposal")
        self.eventually(lambda:self.app.ingress._active_turn is None)
        self.assertEqual(len(self.writer.accepted),n)
        self.assertEqual(self.app.native_c_prior(),old)
        self.assertIsNone(self.app.ingress.pending_c3_new())

    def test_exact_known_no_claim_does_not_permanently_block_new(self):
        self.warm();self.writer.technical_c=True
        self.writer.plans["first attempt"]=("C","new","goal")
        self.native_send("first attempt")
        self.eventually(lambda:self.app.ingress._intent_wait is not None and any(r["status"]=="computer_deferred" for r in self.app.projection._items.values()))
        self.eventually(lambda:self.app.ingress._active_turn is None)
        self.assertIsNone(self.app.native_c_prior())
        self.writer.technical_c=False
        self.native_send("another question");self.eventually(lambda:self.answered("another question"))
        self.assertEqual([t["alias"] for t in self.latest_header()["targets"]],["new"])

if __name__=="__main__":unittest.main()
