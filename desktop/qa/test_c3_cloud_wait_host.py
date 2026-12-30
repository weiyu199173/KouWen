"""Actual launch/Host/voice fixtures for C3 cloud-controlled interruption.

Synthetic provider/driver and peer only. No microphone, external account,
or real computer action occurs in these tests.
"""
import time
from dataclasses import asdict
from unittest.mock import patch
from desktop.qa import test_native_c3_goal_host as goal
from desktop.assistant.direct_listening_asr import DirectListeningAsrAccess
from desktop.voice.test_continuous import Driver

class CloudWaitHost(goal.GoalHost):
    # Do not rerun the old local-keyword acceptance inherited from the harness.
    for _name in dir(goal.GoalHost):
        if _name.startswith("test_"):locals()[_name]=None

    def hints(self):
        return [m["event"] for m in self.writer.sent if m.get("kind")=="input"
                and m.get("event",{}).get("type")=="capture_hint"]

    def wait_voice(self,check,driver,src,timeout=4):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            v=check()
            if v:return v
            if src.reason is not None:self.fail("synthetic capture retired")
            if driver.q.qsize()<2:driver.push(driver.frame(0))
            time.sleep(.02)
        self.fail("missing expected real Host event")

    def test_new_complete_final_retires_old_model_fifo_without_rebinding_identity(self):
        self.warm()
        first="first computer goal";second="queued ordinary question"
        self.writer.plans[first]=("C","new","first goal")
        self.writer.held_text.add(first)
        self.writer.hold_claim_text.add(first);self.native_send(first)
        self.eventually(lambda:self.writer.pending)
        old_receipt=self.writer.pending
        self.native_send(second)
        self.eventually(lambda:self.answered(second))
        original=next(ad for ad in self.writer.observed_inputs.values() if ad.text==second)
        # Old model POST is history, never repeated or allowed to claim.
        self.send_peer(old_receipt);time.sleep(.08)
        self.assertIsNone(self.app.native_c_prior())
        h=self.writer.headers[original.request_id]
        self.assertEqual(h["request_seq"],original.request_seq)
        self.assertEqual(h["utterance_id"],original.utterance_id)
        self.assertEqual(h["deadline_ns"],original.deadline_ns)
        self.assertNotIn("prior_c",h["direct_grant"])
        self.assertFalse(any(t["alias"]=="t1" for t in h["targets"]))
        self.assertIs(self.writer.observed_inputs[original.request_id],original)
        self.assertEqual(sum(m["text"]==second for m in self.writer.model_requests),1)
        self.assertEqual(sum(m["text"]==first for m in self.writer.model_requests),1)
        self.assertFalse(self.writer.delayed_claims)
        self.assertGreater(h["direct_grant"]["c3_intent_generation"],self.writer.headers[old_receipt["request_id"]]["direct_grant"]["c3_intent_generation"])

    def test_vad_fence_persists_after_asr_until_cloud_ordinary_answer_claim(self):
        self.warm();driver=Driver(self,ordered=True)
        first="synthetic voice goal";question="问一个普通问题"
        self.writer.plans[first]=("C","new","goal")
        self.writer.held_text.add(question)
        with patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,side_effect=[first,question]):
            src=self.open_voice(driver)
            driver.utterance(3700,voiced=10,quiet=33)
            old=self.wait_voice(lambda:self.app.native_c_prior(),driver,src)
            self.wait_voice(lambda:self.app.ingress._active_turn is None and len(self.hints())>=2,driver,src)
            self.send_peer(self.writer.state(old.request_id,"running"))
            self.wait_voice(lambda:self.app._c_observed[9]=="running",driver,src)
            driver.utterance(3700,voiced=10,quiet=33)
            self.wait_voice(lambda:self.writer.pending and self.hints()[-1].get("active") is True,driver,src)
            high=self.hints()[-1]
            self.assertEqual(high["ordinal"],2)
            # ASR and real request completed their local admission; the model
            # terminal is withheld. A cloud decision delay must not release.
            self.assertTrue(any(m["text"]==question for m in self.writer.model_requests))
            for _ in range(10):
                if driver.q.qsize()<2:driver.push(driver.frame(0))
                time.sleep(.03)
            self.assertEqual(self.hints()[-1],high)
            # A newer incomplete VAD segment cannot erase the still-pending
            # sealed request's hold. It is not a new model instruction.
            driver.utterance(3700,voiced=1,quiet=33)
            self.wait_voice(lambda:self.hints()[-1].get("ordinal")==3,driver,src)
            self.assertTrue(self.hints()[-1]["active"])
            self.wait_voice(lambda:src.diagnostic_view()["incompleteReason"]=="short",driver,src)
            self.assertTrue(self.hints()[-1]["active"])
            self.send_peer(self.writer.pending)
            self.wait_voice(lambda:self.answered(question),driver,src)
            self.wait_voice(lambda:self.hints()[-1].get("ordinal")==3 and self.hints()[-1].get("active") is False,driver,src)
            self.assertEqual(self.app.native_c_prior(),old)
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(src.join(2))

    def test_keyboard_model_pause_and_voice_control_same_keyboard_goal(self):
        self.warm();old=self.start_goal()
        self.send_peer(self.writer.state(old.request_id,"running"))
        self.eventually(lambda:self.app._c_observed[9]=="running")
        command="先不要继续这一项"
        self.writer.plans[command]=("A","pause",None)
        self.native_send(command)
        self.eventually(lambda:self.writer.pauses)
        # Mechanical fencing can precede the POST. Require the distinct
        # semantic pause decision before delivering a parked observation.
        self.eventually(lambda:any(m["text"]==command for m in self.writer.model_requests))
        self.eventually(lambda:self.app._c3_pause_pending and self.app._c3_pause_pending[0]==old)
        self.assertEqual(self.writer.pauses[-1],dict(self.app.native_c_cancel(old.task_id,old.revision),op="pause"))
        self.send_peer(self.writer.state(old.request_id,"goal_paused"))
        self.eventually(lambda:self.app._c_observed[9]=="goal_paused")
        # Voice can end an exact keyboard-origin task through the same
        # reviewed display and semantic model route, not a local phrase.
        driver=Driver(self,ordered=True);end="这件事算了吧"
        self.writer.plans[end]=("A","end",None)
        with patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,return_value=end):
            src=self.open_voice(driver)
            driver.utterance(3700,voiced=10,quiet=33)
            self.wait_voice(lambda:self.writer.cancelled,driver,src)
            self.assertTrue(any(m["text"]==end for m in self.writer.model_requests))
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(src.join(2))

    def test_audio_reader_contention_during_exact_c_claim_does_not_revoke_or_block_new_goal(self):
        # Full authentic Host+source fixture. A consumer mutex collision
        # while the native claim is in flight must not end open-mic authority.
        import threading
        self.warm();driver=Driver(self,ordered=True)
        first="synthetic first goal";second="synthetic second new goal"
        self.writer.plans[first]=("C","new","first goal")
        self.writer.plans[second]=("C","new","second goal","replace")
        self.writer.hold_claim_text.add(first)
        with patch.object(DirectListeningAsrAccess,"_exchange",autospec=True,side_effect=[first,second]):
            src=self.open_voice(driver);activation=self.consent._active
            driver.utterance(3700,voiced=10,quiet=33)
            rid=self.wait_voice(lambda:next(iter(self.writer.delayed_claims),None),driver,src)
            # Native claim now lives independently from the cloud FIFO.
            claim=self.app.ingress._turns[rid]
            self.assertTrue(claim.accepted)
            self.assertTrue(self.app.ingress._claim_lane(claim))
            self.assertIsNone(self.app.ingress._active_turn)
            errors=[]
            def feed():
                try:
                    for _ in range(4):driver.device.feed(driver.frame(0))
                except Exception as e:errors.append(type(e).__name__)
            capture=src._capture
            with capture._cond:
                t=threading.Thread(target=feed);t.start();t.join(.25)
                self.assertFalse(t.is_alive());self.assertEqual(errors,[])
                self.assertIsNone(capture.failure_observation())
            self.assertIs(self.consent._active,activation);self.assertTrue(activation.local_current())
            self.send_peer(self.writer.delayed_claims[rid])
            old=self.wait_voice(lambda:self.app.native_c_prior(),driver,src)
            self.wait_voice(lambda:self.app.ingress._active_turn is None,driver,src)
            self.assertEqual(old.request_id,rid)
            self.send_peer(self.writer.state(rid,"running"))
            self.wait_voice(lambda:self.app._c_observed[9]=="running",driver,src)
            driver.utterance(3700,voiced=10,quiet=33)
            k=self.wait_voice(lambda:x if (x:=self.app.ingress.pending_c3_new()) and x.confirmed else None,driver,src)
            self.assertEqual(k.prior,old)
            self.assertEqual({t["alias"] for t in self.writer.headers[k.request_id]["targets"]},{"new","t1"})
            self.assertIs(self.consent._active,activation);self.assertIsNone(src.reason)
            self.assertTrue(self.consent.mute(self.owner));self.assertTrue(src.join(2))
