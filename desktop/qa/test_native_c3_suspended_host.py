"""Original C3 Host, sealed speech finals and authenticated synthetic peer.

No actual microphone, display, input, cloud provider or DSH. The peer
explicitly supplies software receipt/settlement witnesses; the independently
tested original native owner must also really park/release/restore tasks.
"""
from dataclasses import asdict
import unittest
import sys
import time
from unittest.mock import patch

from desktop.assistant.direct_listening_asr import DirectListeningAsrAccess
from desktop.assistant.native_c_trial import C_TRIAL_GOAL_CONTINUOUS
from desktop.qa import test_native_c3_goal_host as goal
from desktop.qa import test_native_direct_asr_p0 as base
from desktop.voice.test_continuous import Driver


class SuspendedGoalHost(unittest.TestCase):
    c_trial=C_TRIAL_GOAL_CONTINUOUS
    capture_with_driver=True
    native_send=base.StandaloneIntegration.native_send
    guide_review=base.StandaloneIntegration.guide_review
    answered=base.StandaloneIntegration.answered
    warm=goal.GoalHost.warm
    send_peer=goal.GoalHost.send_peer
    latest_header=goal.GoalHost.latest_header
    open_voice=goal.GoalHost.open_voice

    def eventually(self,check,timeout=6):
        # The real microphone continuously delivers quiet frames between
        # utterances. Keep the synthetic ordered driver equally active
        # during CPU/Host waiting; never suppress the real frame-stall veto
        # or re-claim an earlier final in a slow suite.
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            result=check()
            if result:return result
            d=getattr(self,"driver",None);src=getattr(self,"src",None)
            if d is not None and src is not None and not getattr(self,"_intentional_mute",False):
                if src.reason is not None:self.fail("synthetic ordered source retired: "+str(src.reason))
                if d.q.qsize()<2:d.push(d.frame(0))
            time.sleep(.025)
        self.fail("fixture condition not reached")

    def setUp(self):
        self.enterContext(patch.object(base,"AOnlyWriter",goal.GoalPeer))
        base.StandaloneIntegration.setUp(self)
        self.h._measure_native_first=True
        self.warm()
        self.asr_text=[None]
        self.enterContext(patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,
                                      side_effect=lambda *_a,**_k:self.asr_text[0]))
        self.driver=Driver(self,ordered=True)
        self.src=self.open_voice(self.driver)
        self.activation=self.consent._active

    def say(self,text):
        old=self.app.ingress._last_audio
        self.asr_text[0]=text;self.driver.utterance(3700,voiced=10,quiet=33)
        self.eventually(lambda:self.app.ingress._last_audio is not old)
        self.assertIs(self.consent._active,self.activation)

    def start_voice(self,text,full_goal):
        prior=self.app.native_c_prior()
        self.writer.plans[text]=("C","new",full_goal);self.say(text)
        r=self.eventually(lambda:v if (v:=self.app.native_c_prior()) and v!=prior else None)
        self.eventually(lambda:self.app.ingress._active_turn is None)
        self.assertEqual(self.app._c_observed_goal,full_goal)
        self.assertIs(self.app._c_observed_voice_activation,self.activation)
        return r

    def state(self,ref,status):
        self.send_peer(self.writer.state(ref.request_id,status))
        self.eventually(lambda:self.app.native_c_prior()==ref and self.app._c_observed[9]==status)

    def pause(self,ref):
        n=len(self.writer.pauses)
        self.say("先停一下");self.eventually(lambda:len(self.writer.pauses)>n)
        self.assertEqual(self.writer.pauses[-1],dict(self.app.native_c_cancel(ref.task_id,ref.revision),op="pause"))
        self.state(ref,"goal_paused")
        self.assertEqual(self.app._c3_user_paused,ref)

    def suspend_request(self,old,text,new_goal):
        self.writer.plans[text]=("C","new",new_goal,"suspend")
        self.say(text)
        kept=self.eventually(lambda:k if (k:=self.app.ingress.pending_c3_new()) is not None and k.confirmed else None)
        self.eventually(lambda:self.app.ingress._active_turn is None)
        self.assertEqual(kept.prior,old);self.assertEqual(kept.transition,"suspend")
        self.assertIs(kept.voice_activation,self.activation)
        self.assertEqual(self.writer.accepted[-1]["direct_accept"]["transition"],"suspend")
        self.assertEqual(self.app.native_c_prior(),old)
        return kept

    def finish_suspend(self,old,kept,text):
        if self.app._c_observed[9]!="goal_paused":self.state(old,"goal_paused")
        count=len(self.app._c3_suspended)
        self.send_peer(self.writer.reobservations[text])
        now=self.eventually(lambda:r if (r:=self.app.native_c_prior()) and r.task_id==kept.execution_ref.task_id else None)
        self.eventually(lambda:self.app.ingress._active_turn is None)
        self.assertEqual(len(self.app._c3_suspended),count+1)
        parked=self.app._c3_suspended[-1]
        self.assertEqual(parked.ref,old);self.assertEqual(parked.token,kept.token)
        self.assertIs(parked.activation,self.activation)
        self.assertEqual(self.writer.headers[now.request_id]["direct_grant"]["c3_reobserve_new"],kept.token)
        self.assertNotEqual(now.native_task_id,old.native_task_id)
        return now,parked

    def restore(self,parked,foreground):
        count=len(self.app._c3_suspended)
        before=len(self.writer.model_requests)
        self.writer.plans["继续"]=("C","continue",parked.goal);self.say("继续")
        new=self.eventually(lambda:r if (r:=self.app.native_c_prior()) and r.task_id==parked.ref.task_id and r.revision==parked.ref.revision+1 else None)
        self.eventually(lambda:self.app.ingress._active_turn is None)
        self.assertEqual(new.native_task_id,parked.ref.native_task_id)
        self.assertNotEqual(new.request_id,parked.ref.request_id)
        self.assertNotEqual(new,foreground)
        self.assertEqual(len(self.app._c3_suspended),count-1)
        header=self.writer.headers[new.request_id]
        grant=header["direct_grant"]
        self.assertEqual(grant["c3_resume_suspended"],parked.token)
        self.assertEqual(grant["prior_c"],asdict(parked.ref))
        self.assertEqual(grant["allowed"],[["A",None],["C","continue"]])
        self.assertNotIn("c3_new_goal",grant);self.assertNotIn("c3_reobserve_new",grant)
        self.assertEqual(len(header["targets"]),1)
        t=header["targets"][0]
        self.assertEqual((t["alias"],t["task_id"],t["revision"],t["native_task_id"]),("t1",new.task_id,new.revision,new.native_task_id))
        accept=next(a["direct_accept"] for a in self.writer.accepted if a["request_id"]==new.request_id)
        self.assertNotIn("retained_final",accept);self.assertNotIn("transition",accept)
        self.assertEqual(len(self.writer.model_requests),before+1)
        self.assertEqual(self.app._c_observed_goal,parked.goal)
        self.assertEqual(self.app._c_observed_voice_generation,self.activation.generation)
        return new

    def test_temporary_goals_stack_and_explicit_only_lifo_restore(self):
        long_goal="Original long synthetic research goal "+"publication information "*25
        old=self.start_voice("长期研究目标",long_goal)
        self.state(old,"running");self.pause(old)
        self.native_send("普通 A after pause");self.eventually(lambda:self.answered("普通 A after pause"))
        first=self.suspend_request(old,"帮我先回微信","independent message task")
        self.assertIn("用户明确暂停旧目标",str(self.writer.model_requests[-1]["context"]))
        self.assertEqual(self.app._c3_suspended,[])
        temporary,a=self.finish_suspend(old,first,"帮我先回微信")
        self.assertEqual(a.goal,long_goal)
        old_cancel=self.app.native_c_cancel(old.task_id,old.revision)
        self.assertEqual(old_cancel["request_id"],old.request_id)
        self.assertIsNone(self.app.native_c_cancel(old.task_id,old.revision+1))
        # Late old claimed progress or fabricated success never replaces
        # the temporary foreground or removes the parked real TaskID.
        self.send_peer(self.writer.state(old.request_id,"verified"))
        self.send_peer(self.writer.state(old.request_id,"running"))
        self.native_send("independent A while temporary")
        self.eventually(lambda:self.answered("independent A while temporary"))
        self.assertEqual(self.app.native_c_prior(),temporary)
        self.assertEqual(self.app._c3_suspended,[a])
        self.assertTrue(any(r["taskId"]==old.task_id and r["status"]=="computer_goal_paused" for r in self.app.projection.conversation()))
        # Second temporary task while the first one is still operating.
        self.state(temporary,"running")
        second=self.suspend_request(temporary,"另外先打开文档","another independent task")
        self.assertEqual(self.app._c3_suspended,[a])
        third,b=self.finish_suspend(temporary,second,"另外先打开文档")
        self.assertEqual(self.app._c3_suspended,[a,b])
        # Exact continue while temp is still running cannot leap to an
        # archived old task. No first model or input is emitted for it.
        self.state(third,"running");n=len(self.writer.model_requests)
        self.say("继续")
        self.assertEqual(len(self.writer.model_requests),n)
        self.assertEqual(self.app.native_c_prior(),third)
        self.assertEqual(self.app._c3_suspended,[a,b])
        # Once actually verified, no auto-resume: unrelated A is still
        # independent and exact voice activation remains open.
        # A paused *current* temporary task resumes itself rather than
        # popping the older stack, with the original normal t1 contract.
        self.state(third,"goal_paused")
        self.writer.plans["继续"]=("C","continue","another independent task")
        self.say("继续")
        third_revision=self.eventually(lambda:r if (r:=self.app.native_c_prior()) and r.task_id==third.task_id and r.revision==2 else None)
        self.eventually(lambda:self.app.ingress._active_turn is None)
        self.assertEqual(third_revision.native_task_id,third.native_task_id)
        self.assertEqual(self.app._c3_suspended,[a,b])
        hdr=self.writer.headers[third_revision.request_id]
        self.assertNotIn("c3_resume_suspended",hdr["direct_grant"])
        self.assertEqual(hdr["direct_grant"]["prior_c"],asdict(third))
        third=third_revision
        self.state(third,"verified")
        self.native_send("ordinary A after temporary")
        self.eventually(lambda:self.answered("ordinary A after temporary"))
        self.assertEqual(self.app.native_c_prior(),third);self.assertEqual(self.app._c3_suspended,[a,b])
        self.assertTrue(self.h.snapshot(native=True)["voice"]["active"])
        resumed_b=self.restore(b,third)
        self.assertEqual(self.app._c3_suspended,[a])
        self.state(resumed_b,"verified")
        resumed_a=self.restore(a,resumed_b)
        self.assertEqual(self.app._c3_suspended,[])
        self.send_peer(self.writer.state(old.request_id,"stopped"))
        self.native_send("ordinary A after restored original")
        self.eventually(lambda:self.answered("ordinary A after restored original"))
        self.assertEqual(self.app.native_c_prior(),resumed_a)
        self.assertEqual(self.app._c_observed[9],"scheduled")
        self.assertIs(self.consent._active,self.activation)

    def test_suspended_new_refusal_and_restore_refusal_do_not_orphan_or_pop_old(self):
        old=self.start_voice("primary goal","original goal")
        self.state(old,"running");self.pause(old)
        k=self.suspend_request(old,"temporary request","temporary goal")
        self.writer.technical_c=True;self.send_peer(self.writer.reobservations["temporary request"])
        self.eventually(lambda:self.app.ingress.pending_c3_new() is None)
        self.eventually(lambda:len([m for m in self.writer.model_requests if m["text"]=="temporary request"])==2)
        self.eventually(lambda:self.app.ingress._active_turn is None)
        self.assertEqual(self.app.native_c_prior(),old);self.assertEqual(self.app._c_observed[9],"goal_paused")
        self.assertEqual(self.app._c3_suspended,[])
        self.assertEqual(self.app._c_trial_claim,old.request_id)
        self.writer.technical_c=False
        k2=self.suspend_request(old,"another temporary","second temporary goal")
        temp,parked=self.finish_suspend(old,k2,"another temporary")
        self.state(temp,"verified")
        # A model changing the archived goal is not an accepted revision,
        # and must not consume/pop the old parked proof.
        self.writer.plans["继续"]=("C","continue","forged changed goal")
        before=len(self.writer.accepted)
        self.say("继续");self.eventually(lambda:len([m for m in self.writer.model_requests if m["text"]=="继续"])==1)
        self.eventually(lambda:self.app.ingress._active_turn is None)
        self.assertEqual(len(self.writer.accepted),before)
        self.assertEqual(self.app.native_c_prior(),temp);self.assertEqual(self.app._c3_suspended,[parked])
        self.writer.plans["继续"]=("C","continue",parked.goal)
        self.writer.technical_c=True;self.say("继续")
        self.eventually(lambda:len([m for m in self.writer.model_requests if m["text"]=="继续"])==2)
        self.eventually(lambda:self.app.ingress._active_turn is None)
        self.assertEqual(self.app._c3_suspended,[parked]);self.assertEqual(self.app.native_c_prior(),temp)
        self.assertEqual(self.app._c_trial_claim,temp.request_id)
        self.writer.technical_c=False
        self.restore(parked,temp)

    def test_mic_close_exact_parked_cancels_but_preserves_current_keyboard(self):
        old=self.start_voice("long voice goal","original voice goal")
        self.state(old,"running")
        k=self.suspend_request(old,"temporary voice goal","temporary full goal")
        temp,a=self.finish_suspend(old,k,"temporary voice goal")
        self.state(temp,"running")
        k2=self.suspend_request(temp,"second temporary","third full goal")
        third,b=self.finish_suspend(temp,k2,"second temporary")
        self.state(third,"verified")
        self.writer.plans["independent keyboard operation"]=("C","new","independent keyboard goal")
        self.native_send("independent keyboard operation")
        keyboard=self.eventually(lambda:r if (r:=self.app.native_c_prior()) and r!=third else None)
        self.eventually(lambda:self.app.ingress._active_turn is None)
        self.assertIsNone(self.app._c_observed_voice_activation)
        self.assertEqual(self.app._c3_suspended,[a,b])
        first_cancel=self.app.native_c_cancel(old.task_id,old.revision)
        second_cancel=self.app.native_c_cancel(temp.task_id,temp.revision)
        before=len(self.writer.cancelled)
        self._intentional_mute=True
        self.assertTrue(self.consent.mute(self.owner));self.assertTrue(self.src.join(2))
        self.eventually(lambda:first_cancel in self.writer.cancelled[before:] and second_cancel in self.writer.cancelled[before:])
        self.assertFalse(any(c["request_id"]==keyboard.request_id for c in self.writer.cancelled[before:]))
        self.assertTrue(a.veto and b.veto)
        self.assertEqual(self.app.native_c_prior(),keyboard)
        self.send_peer(self.writer.state(old.request_id,"stopped"))
        self.send_peer(self.writer.state(temp.request_id,"stopped"))
        self.eventually(lambda:not self.app._c3_suspended)
        self.native_send("ordinary A remains");self.eventually(lambda:self.answered("ordinary A remains"))
        self.assertEqual(self.app.native_c_prior(),keyboard)
        rows=self.app.projection.conversation()
        self.assertTrue(any(r["taskId"]==old.task_id and r["status"]=="computer_stopped" for r in rows))
        self.assertTrue(any(r["taskId"]==temp.task_id and r["status"]=="computer_stopped" for r in rows))
        self.assertEqual(self.app._c_observed[9],"scheduled")

    def test_suspend_ready_without_actual_old_pause_cannot_transfer_and_explicit_replace_stays_replace(self):
        old=self.start_voice("primary long goal","exact original goal")
        self.state(old,"running")
        k=self.suspend_request(old,"temporary asks","independent temporary goal")
        # Forged-order ready is authenticated only as the retained message,
        # not evidence of actual old pause. Never admit a fresh input.
        self.send_peer(self.writer.reobservations["temporary asks"])
        self.eventually(lambda:self.app.ingress.pending_c3_new() is None)
        self.eventually(lambda:any(c["request_id"]==k.request_id for c in self.writer.cancelled))
        self.assertEqual(len([m for m in self.writer.model_requests if m["text"]=="temporary asks"]),1)
        self.assertEqual(self.app.native_c_prior(),old);self.assertEqual(self.app._c3_suspended,[])
        self.pause(old)
        text="放弃旧目标并明确替换"
        self.writer.plans[text]=("C","new","explicit replacement","replace")
        self.say(text)
        changed=self.eventually(lambda:k if (k:=self.app.ingress.pending_c3_new()) is not None and k.confirmed else None)
        self.assertEqual(changed.transition,"replace")
        self.state(old,"interrupted")
        self.send_peer(self.writer.reobservations[text])
        new=self.eventually(lambda:r if (r:=self.app.native_c_prior()) and r.task_id==changed.execution_ref.task_id else None)
        self.eventually(lambda:self.app.ingress._active_turn is None)
        self.assertNotEqual(new.task_id,old.task_id)
        self.assertEqual(self.app._c3_suspended,[])
        self.assertTrue(any(r["taskId"]==old.task_id and r["status"]=="computer_interrupted" for r in self.app.projection.conversation()))

    def test_keyboard_suspend_denied_and_real_stack_bound_does_not_evict(self):
        old=self.start_voice("primary","old goal")
        self.state(old,"goal_paused")
        self.writer.plans["keyboard asks temporary"]=("C","new","keyboard temporary","suspend")
        n=len(self.writer.accepted);self.native_send("keyboard asks temporary")
        self.eventually(lambda:any(m["text"]=="keyboard asks temporary" for m in self.writer.model_requests))
        self.eventually(lambda:self.app.ingress._active_turn is None)
        self.assertEqual(len(self.writer.accepted),n);self.assertEqual(self.app.native_c_prior(),old)
        self.assertEqual(self.app._c3_suspended,[])
        # Driver replaces importlib resolution for the PortAudio fixture;
        # patch the already loaded real Host module directly.
        with patch.object(sys.modules["desktop.assistant.native_first_application"],"_C3_MAX_SUSPENDED",1):
            k=self.suspend_request(old,"one temporary","first new goal")
            temp,a=self.finish_suspend(old,k,"one temporary")
            self.state(temp,"goal_paused")
            self.writer.plans["too many temporary"]=("C","new","new target beyond capacity","suspend")
            n=len(self.writer.accepted);self.say("too many temporary")
            self.eventually(lambda:any(m["text"]=="too many temporary" for m in self.writer.model_requests))
            self.eventually(lambda:self.app.ingress._active_turn is None)
            self.assertEqual(len(self.writer.accepted),n)
            self.assertEqual(self.app.native_c_prior(),temp);self.assertEqual(self.app._c3_suspended,[a])


if __name__=="__main__":unittest.main()
