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
            if route=="A":attrs.update(answer="合成答复："+text,disposition="ready")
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
                self._reply(wire.owner_reply(h,r,"claimed",route="A",local_only=True,dsh_session_ref=None,receipt_hash=d["receipt_hash"]))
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
            self._reply(wire.owner_reply(h,r,"claimed",dsh_session_ref=None,**self.claimed[rid]))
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
    eventually=base.StandaloneIntegration.eventually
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
        return src

    def test_durable_c2_scope_not_inherited_and_new_goal_target(self):
        from desktop.qa.native_startup_guide import Display,_NativeGuideReview
        d=Display(2,"Synthetic selected display",1440,900,1.,"c"*64)
        guide=_NativeGuideReview(SimpleNamespace(profile=self.h.assistant.path,audio_transport="direct",
            c_trial=C_TRIAL_VOICE_KEYBOARD_MULTIACTION),d)
        self.assertTrue(guide.commit(d,confirmed=True))
        self.assertFalse(self.consent.store.matches(self.consent.store.observe(),self.launcher.selected()))
        self.assertEqual(json.loads(self.launcher.selected().canonical())["schema"],8)
        # The new reviewed grant is explicit, rather than a second launch.
        self.warm();ref=self.start_goal()
        self.assertEqual(self.latest_header()["targets"][0]["alias"],"new")
        self.assertIsNone(self.latest_header()["direct_grant"]["dsh_configuration"])
        self.assertIsNone(self.h._listening_fixture)
        self.assertEqual(len(self.processes),1)
        self.assertEqual(self.app.native_c_prior(),ref)

    def test_sealed_voice_pause_continue_then_end_preserves_open_mic(self):
        from desktop.voice.test_continuous import Driver
        from computer_engine.runtime.c3_voice_control import voice_control_phrase
        for text,expected in (("停。","pause"),("等一下！","pause"),("停止","pause"),("暂停","pause"),
                              ("先停一下","pause"),("停一下","pause"),("先等一下","pause"),("先暂停","pause"),
                              ("暂停一下","pause"),("稍等一下","pause"),("让它先停一下","pause"),
                              ("继续","continue"),("继续吧","continue"),("接着做","continue"),("结束任务","end"),
                              ("请介绍一下停止的含义",None),("等一下帮我打开网页",None),
                              ("不停",None),("停一下然后帮我查论文",None)):
            self.assertEqual(voice_control_phrase(text),expected)
        self.warm();driver=Driver(self,ordered=True)
        goal="synthetic long paper goal";start="合成任务目标"
        self.writer.plans[start]=("C","new",goal);self.writer.plans["继续"]=("C","continue",goal)
        with patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,
                          side_effect=[start,"让它先停一下","继续","结束任务"]):
            src=self.open_voice(driver);activation=self.consent._active
            driver.utterance(3700,voiced=10,quiet=33)
            old=self.eventually(lambda:self.app.native_c_prior())
            self.eventually(lambda:self.app.ingress._active_turn is None)
            self.send_peer(self.writer.state(old.request_id,"running"))
            self.eventually(lambda:self.app._c_observed[9]=="running")
            driver.utterance(3700,voiced=10,quiet=33)
            self.eventually(lambda:self.writer.pauses)
            self.assertEqual(self.writer.pauses[0],dict(self.app.native_c_cancel(old.task_id,old.revision),op="pause"))
            self.assertFalse(any(m["text"]=="让它先停一下" for m in self.writer.model_requests))
            self.assertEqual(self.app._c_observed[9],"running")
            # Fast continue is retained, not prematurely routed on old inputs.
            driver.utterance(3700,voiced=10,quiet=33)
            self.eventually(lambda:self.app._c3_pause_pending and self.app._c3_pause_pending[2] is not None)
            self.assertFalse(any(m["text"]=="继续" for m in self.writer.model_requests))
            self.send_peer(self.writer.state(old.request_id,"goal_paused"))
            new=self.eventually(lambda:(r if (r:=self.app.native_c_prior()) and r.revision==2 else None))
            self.eventually(lambda:self.app.ingress._active_turn is None)
            self.assertEqual((new.task_id,new.native_task_id),(old.task_id,old.native_task_id))
            self.assertEqual(self.latest_header()["targets"][0]["allowed"],[["C","continue"]])
            self.assertEqual(len(self.latest_header()["targets"]),1)
            self.assertEqual(self.app._c_observed[11],goal)
            self.assertIs(self.consent._active,activation)
            self.send_peer(self.writer.state(new.request_id,"running"))
            self.eventually(lambda:self.app._c_observed[9]=="running")
            driver.utterance(3700,voiced=10,quiet=33)
            self.eventually(lambda:self.writer.cancelled)
            self.assertEqual(self.writer.cancelled[-1],self.app.native_c_cancel(new.task_id,new.revision))
            self.assertFalse(any(m["text"]=="结束任务" for m in self.writer.model_requests))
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
            self.native_send("independent question")
            self.eventually(lambda:self.answered("independent question"))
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
        k=self.eventually(lambda:(v if (v:=self.app.ingress.pending_c3_new()) is not None and v.confirmed else None))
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
        self.native_send("A while old still active");self.eventually(lambda:self.answered("A while old still active"))
        self.assertIs(self.app.ingress.pending_c3_new(),k);self.assertEqual(self.app.native_c_prior(),old)
        self.assertEqual([t["alias"] for t in self.latest_header()["targets"]],["t1"])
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

    def test_queue_voice_outer_session_stays_open_after_old_goal_feedback(self):
        from desktop.voice.test_continuous import Driver
        self.warm();old=self.start_goal();driver=Driver(self,ordered=True)
        text="queue new paper";goal="Read paper after current goal"
        self.writer.plans[text]=("C","new",goal,"queue")
        with patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,return_value=text):
            src=self.open_voice(driver);activation=self.consent._active
            driver.utterance(3700,voiced=10,quiet=33)
            k=self.eventually(lambda:(v if (v:=self.app.ingress.pending_c3_new()) is not None and v.confirmed else None))
            self.assertEqual(k.transition,"queue");self.assertIs(k.voice_activation,activation)
            self.assertEqual(self.app.native_c_prior(),old)
            self.native_send("independent A during queue");self.eventually(lambda:self.answered("independent A during queue"))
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

    def test_queued_new_stop_only_cancels_own_retained_nonce_not_old(self):
        self.warm();old=self.start_goal();k=self.pending_new("queue")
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
        text="queue voice goal";self.writer.plans[text]=("C","new","independent goal","queue")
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
        self.warm();old=self.start_goal();k=self.pending_new("queue")
        self.send_peer(self.writer.state(old.request_id,"verified"));self.eventually(lambda:self.app._c_observed[9]=="verified")
        self.writer.plans["another goal"]=("C","new","a different invented goal","queue")
        n=len(self.writer.accepted)
        self.send_peer(self.writer.reobservations["another goal"])
        self.eventually(lambda:any(c["request_id"]==k.request_id for c in self.writer.cancelled))
        self.assertEqual(len(self.writer.accepted),n)
        self.assertEqual(self.app.native_c_prior(),old)
        self.assertTrue(any(r["taskId"]==k.execution_ref.task_id and r["status"]=="computer_update_unverified"
                            for r in self.app.projection.conversation()))

    def test_old_revision_changed_while_new_waits_no_silent_rebinding(self):
        self.warm();old=self.start_goal();k=self.pending_new("queue")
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
        self.assertTrue(any(r["taskId"]==k.execution_ref.task_id and r["status"]=="computer_update_unverified"
                            for r in self.app.projection.conversation()))

    def test_ready_without_exact_old_release_refuses_new_input(self):
        self.warm();old=self.start_goal();k=self.pending_new("replace")
        self.send_peer(self.writer.reobservations["another goal"])
        self.eventually(lambda:self.app.ingress.pending_c3_new() is None)
        self.eventually(lambda:any(c["request_id"]==k.request_id for c in self.writer.cancelled))
        self.native_send("A after unverified release");self.eventually(lambda:self.answered("A after unverified release"))
        self.assertEqual(len([m for m in self.writer.model_requests if m["text"]=="another goal"]),1)
        self.assertEqual(self.app.native_c_prior(),old)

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
        self.eventually(lambda:any(r["status"]=="blocked_owner_input" for r in self.app.projection._items.values()))
        self.eventually(lambda:self.app.ingress._active_turn is None)
        self.assertIsNone(self.app.native_c_prior())
        self.writer.technical_c=False
        self.native_send("another question");self.eventually(lambda:self.answered("another question"))
        self.assertEqual([t["alias"] for t in self.latest_header()["targets"]],["new"])

if __name__=="__main__":unittest.main()
