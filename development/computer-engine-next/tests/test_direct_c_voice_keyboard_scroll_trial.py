"""Mixed sources through actual authenticated owner/scheduler with synthetic finalized text.

No raw speech, live model, desktop, pointer or user credentials. This tests
the exact trusted Host final Binding source, not real microphone/ASR quality.
"""
import asyncio,json,unittest
from tests import test_direct_c_keyboard_scroll_trial as fixture
from computer_engine.runtime.scroll_trial import (KEYBOARD_SCROLL_ONCE,VOICE_KEYBOARD_SCROLL_ONCE,
    is_scroll_trial,scroll_trial_source_allowed)
from computer_engine.runtime.multi_target_wire import cancel_message
from computer_engine.runtime.verified_readback import PinnedActionEvidence


class VoiceKeyboardC1Trial(unittest.IsolatedAsyncioTestCase):
    fixture_trial=VOICE_KEYBOARD_SCROLL_ONCE
    fixture_witness_signature=fixture.C1Trial.fixture_witness_signature
    asyncSetUp=fixture.C1Trial.asyncSetUp
    header=fixture.C1Trial.header;send=fixture.C1Trial.send;event=fixture.C1Trial.event
    transaction=fixture.C1Trial.transaction;submit=fixture.C1Trial.submit;accept=fixture.C1Trial.accept
    finish=fixture.C1Trial.finish;physical=fixture.C1Trial.physical

    def payload(self):
        content=self.posts[-1]["messages"][-1]["content"]
        return json.loads(next(x["text"] for x in content if x["type"]=="text"))

    async def test_voice_C_no_LF_pin_after_eviction_and_mixed_context_with_A(self):
        self.wait_verify=asyncio.Event()
        self.first_wire_override=json.dumps(dict(v=2,route="C",target="new",relation="new",
            goal="synthetic finalized voice scroll",proposal="scroll 750 500 0 120")) # exact C object, no LF
        # Other pixels may change during the original request; preserve the
        # same target ROI, never relax the model's original chosen point.
        self.first_update_frame=fixture.C1Trial.unrelated_change((0,0,16,16))
        h,tx=self.transaction(source="voice",final="synthetic finalized voice down")
        _,r=await self.submit(h,tx);self.assertEqual(r["route"],"C")
        self.assertNotIn("prior_verified_scroll",self.payload());self.assertFalse(self.physical())
        await self.accept(h,tx,r);await asyncio.wait_for(self.verify_started.wait(),1)
        seed=self.s._kouwen_active_c_seed;pin=seed._effect_pin
        self.assertEqual(seed.binding.source,"voice");self.assertIs(type(pin),PinnedActionEvidence)
        for _ in range(17):await self.frame("yellow",self.at+.15)
        self.wait_verify.set();await self.finish()
        self.assertEqual(self.states,["running","verified"])
        self.assertIs(seed._proof.historical_pin,pin)
        self.assertEqual(len(self.physical()),1);self.assertIsNone(seed._effect_pin)
        # An ordinary reply from the other input method must create no
        # native action and must not destroy verified same-scope direction.
        self.states.clear();self.wait_verify=None;self.first_wire_override=None;self.first_update_frame=None
        h,tx=self.transaction(2,source="text",final="synthetic ordinary question")
        _,r=await self.submit(h,tx);self.assertEqual(r["route"],"A")
        await self.accept(h,tx,r);self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.states,[])
        self.proposal="scroll 750 500 0 -120"
        h,tx=self.transaction(3,source="text",final="synthetic explicit next request")
        _,r=await self.submit(h,tx);self.assertEqual(r["route"],"C")
        self.assertEqual(self.payload()["prior_verified_scroll"],"down")
        await self.accept(h,tx,r);await self.finish();self.assertEqual(self.states,["running","verified"])
        self.states.clear();self.proposal="scroll 750 500 0 -120"
        h,tx=self.transaction(4,source="voice",final="synthetic explicit continued scroll")
        _,r=await self.submit(h,tx);self.assertEqual(r["route"],"C")
        self.assertEqual(self.payload()["prior_verified_scroll"],"up")
        await self.accept(h,tx,r);await self.finish()
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual([c["line"] for c in self.physical()],
                         ["scroll 240 90 0 120","scroll 240 90 0 -120","scroll 240 90 0 -120"])
        self.assertEqual(self.lanes,["first","verify","first","first","verify","first","verify"])
        counts=self.s._direct_owner_runtime.metrics.snapshot()["lanes"]
        self.assertEqual(counts["first"]["counts"]["firstCObjectNoLF"],1)
        self.assertEqual(counts["verify"]["counts"]["effectHistoricalSourceUsed"],1)
        self.assertEqual(counts["native"]["counts"]["independentEffect"],3)

    async def test_voice_C_bound_action_rejects_non_scroll_bad_delta_and_D(self):
        for seq,proposal in enumerate(("click 500 500","scroll 750 500 120 0","scroll 750 500 0 240","scroll -1 500 0 -120"),1):
            self.proposal=proposal
            h,tx=self.transaction(seq,source="voice");_,r=await self.submit(h,tx)
            self.assertIn(r["status"],("unknown","blocked_visual"))
            self.assertFalse(self.physical())
        h,_=self.transaction(5,source="voice",allowed=frozenset({("D","new")}),dsh="b"*64)
        await self.send(h);await self.event("unavailable")
        h,_=self.transaction(6,source="voice",signature="d"*64)
        await self.send(h);await self.event("unavailable")
        self.assertEqual(self.lanes,["first"]*4);self.assertFalse(self.physical())

    async def test_voice_preclaim_exact_Stop_retires_original_candidate(self):
        h,tx=self.transaction(source="voice");r,decision=await self.submit(h,tx)
        self.assertEqual(decision["route"],"C")
        would_accept=tx.accept(decision,now_ns=0,current=lambda *_:True)
        await self.send(cancel_message(h,r));await self.event("retired")
        await self.send(would_accept)
        self.assertFalse(self.physical());self.assertIsNone(self.s.current)
        self.assertEqual(self.lanes,["first"])

    async def test_voice_exact_Stop_after_input_invalidates_historical_proof(self):
        self.wait_verify=asyncio.Event()
        h,tx=self.transaction(source="voice");_,r=await self.submit(h,tx);c=await self.accept(h,tx,r)
        await asyncio.wait_for(self.verify_started.wait(),1)
        seed=self.s._kouwen_active_c_seed;pin=seed._effect_pin
        self.assertTrue(pin.current(seed));self.assertEqual(seed.binding.source,"voice")
        native_id=c["native_ref"]["native_task_id"]
        await self.s.receive(json.dumps({"type":"kouwen.speech.cancel","data":{"scope":"task","id":str(native_id)}}))
        self.assertFalse(pin.current(seed));self.wait_verify.set()
        if self.s.job is not None:
            try:await asyncio.wait_for(self.s.job,5)
            except asyncio.CancelledError:pass
        self.assertEqual(len(self.physical()),1);self.assertNotIn("verified",self.states)
        self.assertEqual(self.lanes,["first","verify"])


class PrivateTrialSourceContract(unittest.TestCase):
    def test_only_exact_private_new_selection_allows_voice_C(self):
        self.assertTrue(is_scroll_trial(KEYBOARD_SCROLL_ONCE))
        self.assertTrue(is_scroll_trial(VOICE_KEYBOARD_SCROLL_ONCE))
        self.assertTrue(scroll_trial_source_allowed(KEYBOARD_SCROLL_ONCE,"text"))
        self.assertFalse(scroll_trial_source_allowed(KEYBOARD_SCROLL_ONCE,"voice"))
        self.assertTrue(scroll_trial_source_allowed(VOICE_KEYBOARD_SCROLL_ONCE,"voice"))
        self.assertTrue(scroll_trial_source_allowed(VOICE_KEYBOARD_SCROLL_ONCE,"text"))
        for trial in (None,False,"VOICE-KEYBOARD-SCROLL-ONCE","all","",object()):
            self.assertFalse(is_scroll_trial(trial))
            self.assertFalse(scroll_trial_source_allowed(trial,"voice"))
            self.assertFalse(scroll_trial_source_allowed(trial,"text"))
        for src in (None,True,"VOICE","partial","ASR","draft"):
            self.assertFalse(scroll_trial_source_allowed(VOICE_KEYBOARD_SCROLL_ONCE,src))
