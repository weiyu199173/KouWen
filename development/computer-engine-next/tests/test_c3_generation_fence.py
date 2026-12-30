"""Authenticated Session with synthetic frames, transport and native receipts."""
import asyncio
import unittest
from . import test_c3_selected_goal as fixture
from computer_engine.runtime.multi_target_wire import reserve_message, HostTargetTransaction


class GenerationFence(unittest.IsolatedAsyncioTestCase):
    # Use the selected-owner harness without inheriting its unrelated tests.
    fixture_trial=fixture.SelectedGoal.fixture_trial
    fixture_witness_signature=fixture.SelectedGoal.fixture_witness_signature
    fixture_c2_state=True
    fixture_budget=20
    asyncSetUp=fixture.SelectedGoal.asyncSetUp
    header=fixture.SelectedGoal.header
    event=fixture.SelectedGoal.event
    send=fixture.SelectedGoal.send
    transaction=fixture.SelectedGoal.transaction
    submit=fixture.SelectedGoal.submit
    accept=fixture.SelectedGoal.accept
    physical=fixture.SelectedGoal.physical
    native_state=fixture.SelectedGoal.native_state
    followup=fixture.SelectedPause.followup

    def tagged(self,pair,generation):
        h,tx=pair
        grant=dict(h["direct_grant"],c3_intent_generation=generation)
        h=reserve_message(tx.envelope,request_seq=h["request_seq"],clock_ref=h["clock_ref"],direct=grant)
        return h,HostTargetTransaction(tx.envelope,h)

    async def start(self):
        self.release_continuation=asyncio.Event()
        h,tx=self.tagged(self.transaction(1,source="voice"),7)
        _,r=await self.submit(h,tx)
        ref=(await self.accept(h,tx,r))["native_ref"]
        await asyncio.wait_for(self.continuation_started.wait(),2)
        return ref

    async def test_keyboard_reserve_fences_blocked_voice_planner_before_model_decision(self):
        ref=await self.start()
        old=self.s._direct_owner_runtime.executing
        h,tx=self.tagged(self.transaction(2,source="text"),8)
        await self.send(h)
        await self.event("reserved")
        self.assertFalse(old.execution_current())
        self.assertEqual(len(self.physical()),1)
        self.release_continuation.set()
        await asyncio.gather(self.s.job,return_exceptions=True)
        await asyncio.sleep(.08)
        await self.frame("yellow",self.at+.15)
        await self.native_state()
        async with asyncio.timeout(2):
            while self.states[-1]!="goal_paused":await asyncio.sleep(.01)
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.s.tasks.get(ref["native_task_id"]).status,"queued")
        # Even a higher wire sequence cannot resurrect a stale generation.
        stale,_=self.tagged(self.transaction(3,source="voice"),7)
        await self.send(stale)
        await self.event("unavailable")
        self.assertEqual(len(self.physical()),1)

    async def test_wrong_display_cannot_fence_running_goal(self):
        await self.start()
        old=self.s._direct_owner_runtime.executing
        h,_=self.tagged(self.transaction(2,signature="e"*64),8)
        await self.send(h)
        await self.event("unavailable")
        self.assertTrue(old.execution_current())
        self.assertEqual(len(self.physical()),1)

    async def test_unresponsive_first_http_does_not_own_next_post(self):
        import httpx
        from unittest.mock import patch
        from freefall.providers import _http
        from computer_engine.runtime.direct_first_provider import ENDPOINT
        entered=[asyncio.Event(),asyncio.Event()]
        release=asyncio.Event()
        calls=[]

        async def stall(request):
            self.assertEqual(str(request.url),ENDPOINT)
            index=len(calls)
            calls.append(index)
            entered[index].set()
            try:
                await release.wait()
            except asyncio.CancelledError:
                await release.wait()  # emulate transport ignoring cancellation
            return httpx.Response(503)

        async with httpx.AsyncClient(transport=httpx.MockTransport(stall)) as client:
            with patch.object(_http,"client",return_value=client):
                try:
                    for i,source in enumerate(("text","voice")):
                        h,tx=self.tagged(self.transaction(i+1,source=source),i+1)
                        await self.send(h)
                        await self.send(tx.request(await self.event("reserved")))
                        await self.event("submitted")
                        await asyncio.wait_for(entered[i].wait(),2)
                    self.assertEqual(calls,[0,1])
                    self.assertFalse(self.physical())
                finally:
                    release.set()

    async def test_queued_accept_cannot_block_or_allocate_after_new_final(self):
        lane=self.s._first_ipc
        h,tx=self.tagged(self.transaction(1,source="voice"),1)
        _,receipt=await self.submit(h,tx)
        async with lane._c3_claim_lock:
            await self.send(tx.accept(receipt,now_ns=0,current=lambda *_:True))
            self.assertIn(h["request_id"],lane._c3_claim_jobs)
            fresh,new=self.tagged(self.transaction(2,source="text"),2)
            _,decision=await self.submit(fresh,new)
            self.assertEqual(decision["route"],"C")
            self.assertNotIn(h["request_id"],lane._active)
        await asyncio.sleep(0)
        self.assertFalse(self.physical())
        self.assertIsNone(self.s._direct_owner_runtime.executing)

    async def test_retained_new_after_unobserved_old_claim_and_late_ack(self):
        import json
        from .test_c3_retained_intent_release import RetainedRelease
        receive=self.s.receive
        held=[]
        posted=asyncio.Event()

        async def delay(msg):
            if not isinstance(msg,bytes) and json.loads(msg).get("type")=="computer.command.results" and not held:
                held.append(msg)
                posted.set()
                return
            return await receive(msg)

        self.s.receive=delay
        h,tx=self.tagged(self.transaction(1,source="voice"),1)
        _,receipt=await self.submit(h,tx)
        await self.accept(h,tx,receipt)
        await asyncio.wait_for(posted.wait(),2)
        seed=self.s._kouwen_active_c_seed
        # No prior_c, as when Host has not learned the transferred ref.
        fresh,new=self.tagged(self.transaction(2,source="voice",final="independent synthetic goal"),2)
        _,decision=await self.submit(fresh,new)
        self.assertEqual(decision["route"],"C")
        await self.send(new.accept(decision,now_ns=0,current=lambda *_:True))
        self.assertTrue((await self.event("retired"))["local_only"])
        await asyncio.gather(self.s.job,return_exceptions=True)
        await asyncio.sleep(.08)
        await self.frame("yellow",self.at+.15)
        await self.native_state()

        def probe(seq):
            pair=RetainedRelease.tagged(self,fresh,new,seq,decision["goal"])
            return self.tagged(pair,2)

        before=len(self.posts)
        await self.send(probe(3)[0])
        await self.event("unavailable")
        self.assertFalse(seed.action_ledger.ready)
        self.assertEqual(len(self.posts),before)
        self.assertEqual(len(self.physical()),1)
        await receive(held[0])
        await self.frame("cyan",self.at+.15)
        await self.native_state()
        async with asyncio.timeout(2):
            while self.states[-1]!="goal_paused":await asyncio.sleep(.01)
        self.assertTrue(seed.action_ledger.ready)
        self.assertTrue(seed._c3_user_pause.superseding)
        await self.send(probe(4)[0])
        await self.event("unavailable")
        async with asyncio.timeout(1):
            while self.states[-1]!="stopped":await asyncio.sleep(.01)
        self.assertEqual(len(self.posts),before)
        await self.frame("red",self.at+.15)
        await self.native_state()
        plan,plan_tx=probe(5)
        _,planned=await self.submit(plan,plan_tx)
        self.assertEqual(planned["goal"],decision["goal"])
        self.assertEqual(len(self.posts),before+1)
        self.release_continuation=asyncio.Event()
        claim=await self.accept(plan,plan_tx,planned)
        self.assertEqual(claim["native_ref"]["task_id"],new.envelope.request.task_id)
        await asyncio.wait_for(self.continuation_started.wait(),2)
        self.assertEqual(len(self.physical()),2)
        self.assertNotIn("verified",self.states)

    async def test_delayed_frame_after_park_timeout_allows_released_new_goal(self):
        from .test_c3_retained_intent_release import RetainedRelease
        await self.start()
        fresh,new=self.tagged(self.transaction(2,source="voice",final="independent synthetic goal"),8)
        _,decision=await self.submit(fresh,new)
        await self.send(new.accept(decision,now_ns=0,current=lambda *_:True))
        await self.event("retired")
        async with asyncio.timeout(6):
            while self.states[-1]!="unknown":await asyncio.sleep(.02)
        self.assertEqual(len(self.physical()),1)
        before=len(self.posts)
        await self.frame("yellow",self.at+.15)
        await self.native_state()
        def probe(seq):
            return self.tagged(RetainedRelease.tagged(self,fresh,new,seq,decision["goal"]),8)
        await self.send(probe(3)[0])
        await self.event("unavailable")
        async with asyncio.timeout(2):
            while self.states[-1]!="interrupted":await asyncio.sleep(.01)
        self.assertEqual(len(self.posts),before)
        await self.frame("cyan",self.at+.15)
        await self.native_state()
        await self.send(probe(4)[0])
        await self.event("reserved")
        self.assertNotIn("verified",self.states)
        self.assertEqual(len(self.physical()),1)
