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

    def test_unsent_fifo_rebinds_only_before_first_model_reservation(self):
        self.warm()
        first="first computer goal";second="queued ordinary question"
        self.writer.plans[first]=("C","new","first goal")
        self.writer.held_text.add(first);self.native_send(first)
        self.eventually(lambda:self.writer.pending)
        self.native_send(second)
        q=self.eventually(lambda:next((t for t in self.app.ingress._turns.values()
                            if t.ticket.input.text==second),None))
        original=q.ticket.input
        self.assertTrue(q.queued)
        self.assertFalse(any(t["alias"]=="t1" for t in q.header["targets"]))
        self.send_peer(self.writer.pending)
        self.eventually(lambda:self.answered(second))
        old=self.app.native_c_prior();self.assertIsNotNone(old)
        h=self.writer.headers[original.request_id]
        self.assertEqual(h["request_seq"],original.request_seq)
        self.assertEqual(h["utterance_id"],original.utterance_id)
        self.assertEqual(h["deadline_ns"],original.deadline_ns)
        self.assertEqual(h["direct_grant"]["prior_c"],asdict(old))
        self.assertIs(self.writer.observed_inputs[original.request_id],original)
        self.assertEqual(sum(m["text"]==second for m in self.writer.model_requests),1)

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
        self.assertTrue(any(m["text"]==command for m in self.writer.model_requests))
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
