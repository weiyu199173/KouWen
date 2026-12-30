"""Actual original standalone Host/A-C-D target lane with synthetic peers.

No real AppImage/official user profile/API/mic/display/input. The D peer is
an explicitly synthetic same-process-group local Unix signed fixture; C/A
peer is the original private NativePipeOwner synthetic fixture. The true
official D-only bridge/RC1 SDK tests separately exercise actual SDK objects.
"""
from dataclasses import asdict
import json
from pathlib import Path
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from computer_engine.runtime import multi_target_wire as wire
from desktop.assistant.direct_dsh_lazy import DOnlyLaunchSelection,DOnlyPairLauncher
from desktop.assistant.direct_listening_asr import DirectListeningAsrAccess
from desktop.assistant.native_c_trial import C_TRIAL_GOAL_CONTINUOUS
from desktop.assistant.persistent_interaction_consent import InteractionScope
from desktop.qa import test_native_direct_asr_p0 as base
from desktop.qa import test_native_c3_goal_host as c3
from desktop.qa.test_direct_native_launcher import Writer
from desktop.qa.test_direct_dsh_lazy import CANDIDATE,peer,events,payload_ops


class JointPeer(c3.GoalPeer):
    def write(self,raw):
        ctl=json.loads(raw)
        if ctl["kind"]=="input" and ctl["event"]["type"]=="first_decision":
            d=ctl["event"]["request"];op=d["op"];rid=d["request_id"]
            if op=="request":
                plan=self.plans.get(d["text"])
                if plan is not None and plan[0]=="D":
                    Writer.write(self,raw)
                    self.model_requests.append(d);h=self.headers[rid];r=self.reservations[rid]
                    self._reply(wire.owner_reply(h,r,"submitted",local_only=True))
                    attrs=dict(route="D",relation=plan[1],goal=plan[2],target_alias=plan[3])
                    rec=wire.owner_reply(h,r,"receipt",status="completed",model_terminal=True,**attrs)
                    self.receipts[rid]=rec
                    if d["text"] in self.held_text:self.pending=rec
                    else:self._reply(rec)
                    return
            elif op=="accept":
                rec=self.receipts.get(rid)
                if rec is not None and rec["route"]=="D":
                    Writer.write(self,raw);self.accepted.append(d)
                    h,r=self.headers[rid],self.reservations[rid]
                    tx=self.app.ingress._turns[rid].target_tx
                    x=wire.execution_ref(tx.envelope,rec["target_alias"])
                    self._reply(wire.owner_reply(h,r,"claimed",route="D",local_only=True,
                        receipt_hash=d["receipt_hash"],target_alias=rec["target_alias"],execution_ref=asdict(x),
                        dsh_session_ref=x.dsh_session_ref));return
        super().write(raw)


class C3DOnlyHost(unittest.TestCase):
    c_trial=C_TRIAL_GOAL_CONTINUOUS
    capture_with_driver=True
    d_only_candidate=CANDIDATE
    def eventually(self,check,timeout=12):
        # Real creator heartbeat shares original Host lock; use faster
        # than actual UI polling but give its normal thread CPU opportunity.
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            value=check()
            if value:return value
            time.sleep(.075)
        self.fail("fixture condition not reached")
    native_send=base.StandaloneIntegration.native_send
    answered=base.StandaloneIntegration.answered
    warm=c3.GoalHost.warm
    start_goal=c3.GoalHost.start_goal
    send_peer=c3.GoalHost.send_peer
    latest_header=c3.GoalHost.latest_header
    open_voice=c3.GoalHost.open_voice

    def d_only_launcher(self,root):
        l=DOnlyPairLauncher(DOnlyLaunchSelection(root/"synthetic.AppImage",root,root,"x11"),normal_exit_current=lambda:False)
        def launch(digest,current):
            self.assertEqual(digest,CANDIDATE.digest);self.assertTrue(current())
            self.d_enter.set();self.assertTrue(self.d_release.wait(30))
            # Simulated already-crossed launch boundary, no actual app.
            link=peer(self,digest);self.d_processes.append(link);return link
        self.enterContext(patch.object(l,"launch",side_effect=launch))
        return l

    def guide_review(self):
        from desktop.qa.native_startup_guide import Display,_NativeGuideReview,guide_scope_text
        d=Display(2,"Synthetic selected display",1440,900,1.,"c"*64)
        guide=_NativeGuideReview(SimpleNamespace(profile=self.h.assistant.path,audio_transport="direct",
                                c_trial=self.c_trial,d_only_candidate=CANDIDATE),d)
        self.assertIn(CANDIDATE.config.workspace_path,guide_scope_text(guide.scope))
        self.assertIn(CANDIDATE.config.agent_preset,guide_scope_text(guide.scope))
        self.assertTrue(guide.commit(d,confirmed=True));self.assertEqual(guide.scope,self.launcher.selected())

    def setUp(self):
        self.d_enter=threading.Event();self.d_release=threading.Event();self.d_processes=[]
        self.addCleanup(self.d_release.set)
        self.enterContext(patch.object(base,"AOnlyWriter",JointPeer))
        base.StandaloneIntegration.setUp(self)
        self.h._measure_native_first=True

    def test_schema9_guide_distinct_and_dormant_ordinary_a_c_no_d_queries(self):
        old=base.direct_voice_scope("selected-display","c"*64,"Synthetic selected display",c_trial=self.c_trial)
        new=self.launcher.selected()
        self.assertNotEqual(old,new);self.assertEqual(json.loads(new.canonical())["schema"],9)
        self.assertEqual(InteractionScope.parse(new.canonical()),new)
        from desktop.qa.native_startup_guide import Display,_NativeGuideReview
        display=Display(2,"Synthetic selected display",1440,900,1.,"c"*64)
        old_review=_NativeGuideReview(SimpleNamespace(profile=self.h.assistant.path,audio_transport="direct",c_trial=self.c_trial),display)
        self.assertTrue(old_review.commit(display,confirmed=True))
        self.assertFalse(self.consent.store.matches(self.consent.store.observe(),new))
        self.warm()
        self.assertFalse(self.d_enter.is_set());self.assertEqual(self.d_processes,[])
        self.assertEqual(self.reviews,[])
        self.assertIsNone(self.h.dsh);self.assertIsNone(self.app.dsh.configuration())
        header=self.latest_header()
        self.assertEqual(header["direct_grant"]["dsh_scope_sha256"],CANDIDATE.digest)
        self.assertEqual(header["direct_grant"]["dsh_configuration"],CANDIDATE.config.configuration)
        self.assertEqual(header["targets"][0]["allowed"],[["C","new"],["D","new"]])
        old=self.start_goal()
        self.native_send("ordinary A during C")
        self.eventually(lambda:self.answered("ordinary A during C"))
        self.assertEqual(self.app.native_c_prior(),old)
        self.assertFalse(self.d_enter.is_set());self.assertEqual(self.d_processes,[])

    def test_cold_d_voice_claim_releases_first_model_fifo_and_outer_mic_independent(self):
        from desktop.voice.test_continuous import Driver
        self.warm();driver=Driver(self,ordered=True)
        text="professional D task";self.writer.plans[text]=("D","new","use original official professional task","new")
        with patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,return_value=text):
            src=self.open_voice(driver);activation=self.consent._active
            driver.utterance(3700,voiced=10,quiet=33)
            self.assertTrue(self.d_enter.wait(12))
            pending=self.eventually(lambda:self.app.pending_d_targets())
            self.assertEqual(len(pending),1);task_id,rev=pending[0]
            self.assertEqual(rev,1);self.assertIsNone(self.app.dsh.configuration())
            self.eventually(lambda:self.app.ingress._active_turn is None)
            # Actual new Host A/C turns run even while cold professional D
            # launch is deliberately stalled, not queued behind D startup.
            self.native_send("ordinary A during cold D")
            self.eventually(lambda:self.answered("ordinary A during cold D"))
            c=self.start_goal("calculator","calculator goal")
            self.assertEqual(self.app.native_c_prior(),c)
            self.eventually(lambda:self.h.snapshot(native=True)["voice"]["active"])
            self.assertIs(self.consent._active,activation)
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(src.join(2))
            self.assertIn((task_id,1),self.app.pending_d_targets())
            self.assertFalse(self.d_release.is_set())
            self.d_release.set()
            prior=self.eventually(lambda:self.app.dsh.prior_task(task_id))
            self.assertEqual(prior.task.revision,1)
            self.assertEqual(self.app.native_c_prior(),c)
            self.assertEqual(len(self.d_processes),1);self.assertEqual(payload_ops(self.d_processes[0])[:3],["status","describe-d","d"])
            self.assertEqual(len(self.processes),1);self.assertIsNone(self.h.dsh)
            self.native_send("ordinary A after D")
            self.eventually(lambda:self.answered("ordinary A after D"))
            self.assertEqual(self.app.native_c_prior(),c)

    def test_exact_stop_of_cold_queued_d_does_not_cancel_c_or_dispatch(self):
        self.warm();c=self.start_goal()
        self.writer.plans["cold D"]=("D","new","explicit professional task","new")
        self.native_send("cold D");self.assertTrue(self.d_enter.wait(12))
        pending=self.eventually(lambda:self.app.pending_d_targets());task_id,rev=pending[0]
        self.assertEqual(rev,1)
        self.assertEqual(self.app.stop_d_target(task_id,rev),"local_requested")
        self.assertFalse(self.app.stoppable_d_target(task_id,rev))
        self.assertEqual(self.app.native_c_prior(),c)
        self.native_send("A during cancelled D startup")
        self.eventually(lambda:self.answered("A during cancelled D startup"))
        self.d_release.set()
        self.eventually(lambda:len(self.d_processes)==1)
        self.eventually(lambda:not self.app.ingress._accepted_d)
        self.assertNotIn("d",payload_ops(self.d_processes[0]))
        self.assertIsNone(self.app.dsh.prior_task(task_id))
        self.assertEqual(self.app.native_c_prior(),c)
        self.writer.plans["later explicit D"]=("D","new","other professional task","new")
        self.native_send("later explicit D")
        req=self.eventually(lambda: next((d for d in self.writer.model_requests if d["text"]=="later explicit D"),None))
        prior_id=self.writer.headers[req["request_id"]]["task_id"]
        self.eventually(lambda:self.app.dsh.prior_task(prior_id))
        self.assertEqual(len(self.d_processes),1)
        self.assertEqual(payload_ops(self.d_processes[0]).count("d"),1)
        # D revise same TaskID, Session, next revision: no eviction of C.
        first=self.app.dsh.prior_task(prior_id);self.assertIsNotNone(first)
        self.eventually(lambda:not self.app.ingress._accepted_d)
        self.writer.plans["same professional goal correction"]=("D","revise","adjust same goal","t2")
        self.native_send("same professional goal correction")
        next_prior=self.eventually(lambda:p if (p:=self.app.dsh.prior_task(prior_id)) is not None and p.task.revision==2 else None)
        self.assertEqual(first.session_ref,next_prior.session_ref)
        self.assertEqual(self.app.native_c_prior(),c);self.assertEqual(len(self.d_processes),1)
        self.assertEqual(payload_ops(self.d_processes[0]).count("d"),2)

    def test_mute_after_complete_unclassified_d_does_not_veto_shared_alias(self):
        from desktop.voice.test_continuous import Driver
        self.warm();driver=Driver(self,ordered=True)
        text="explicit professional final before mute"
        self.writer.plans[text]=("D","new","professional task","new")
        self.writer.held_text.add(text)
        with patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,return_value=text):
            src=self.open_voice(driver)
            driver.utterance(3700,voiced=10,quiet=33)
            rec=self.eventually(lambda:self.writer.pending)
            self.assertEqual(rec["route"],"D")
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(src.join(2))
            self.send_peer(rec)
            self.assertTrue(self.d_enter.wait(12))
            task_id,rev=self.eventually(lambda:self.app.pending_d_targets())[0]
            self.assertEqual(rev,1)
            self.d_release.set()
            self.eventually(lambda:self.app.dsh.prior_task(task_id))
            self.assertFalse(self.h.snapshot(native=True)["voice"]["active"])
            self.assertIsNone(self.app.native_c_prior())


if __name__=="__main__":unittest.main()
