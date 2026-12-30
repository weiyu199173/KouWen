"""Real selected native Session, new complete final invalidates old mechanics."""
import asyncio,json
from unittest.mock import patch
from . import test_c3_selected_goal as fixture
from computer_engine.runtime.multi_target_wire import reserve_message,HostTargetTransaction

class LatestPhysicalGeneration(fixture.SelectedPause):
    @staticmethod
    def intent(h,tx,generation):
        g=dict(h["direct_grant"],c3_intent_generation=generation)
        h=reserve_message(tx.envelope,request_seq=h["request_seq"],clock_ref=h["clock_ref"],direct=g)
        return h,HostTargetTransaction(tx.envelope,h)

    async def test_new_complete_a_kills_old_plan_then_fresh_revision_only(self):
        self.desired=3;self.release_continuation=asyncio.Event()
        h,tx=self.intent(*self.transaction(1,source="voice"),1)
        _,r=await self.submit(h,tx);old=await self.accept(h,tx,r)
        await asyncio.wait_for(self.continuation_started.wait(),2)
        rt=self.s._direct_owner_runtime;seed=self.s._kouwen_active_c_seed;permit=rt.executing
        self.assertEqual(rt._c3_intent_generation,1)
        self.assertEqual(len(self.physical()),1);self.assertTrue(permit.execution_current())
        # Original exact new completed final, no old goal effect required,
        # and no Host exact known old ref included in this new A manifest.
        a,atx=self.intent(*self.transaction(2,source="voice",allowed=frozenset(),final="synthetic ordinary question"),2)
        _,ar=await self.submit(a,atx)
        self.assertEqual(ar["route"],"A");self.assertEqual(rt._c3_intent_generation,2)
        self.assertFalse(permit.execution_current());self.assertTrue(seed._cancelled.is_set())
        self.assertTrue(seed._c3_user_pause.superseding)
        await self.accept(a,atx,ar)
        # Ordinary A response and explicit release of temporary VAD cue
        # cannot reactivate the old generation/provider/seed.
        self.release_continuation.set()
        await asyncio.gather(seed._c3_user_pause.job,return_exceptions=True)
        self.assertNotIn("verified",self.states);self.assertEqual(len(self.physical()),1)
        await asyncio.sleep(.08);await self.frame("yellow",self.at+.15);await self.native_state()
        async with asyncio.timeout(2):
            while self.states[-1]!="goal_paused":await asyncio.sleep(.01)
        self.assertEqual(seed._c3_goal.reason,"intent_superseded_released")
        self.assertFalse(permit.execution_current())
        self.assertEqual(self.s.tasks.get(old["native_ref"]["native_task_id"]).status,"queued")
        # Only a later explicit fresh revision can create a new seed.
        self.release_continuation=None;self.states.clear();self.desired=2
        await self.frame("cyan",self.at+.15);await self.native_state()
        f,ftx=self.intent(*self.followup(old["native_ref"],seq=3,final="继续"),3)
        self.first_wire_override=json.dumps(dict(v=2,route="C",target="t1",relation="continue",goal=seed._c3_goal.goal_text,proposal="click 750 500"))
        _,fr=await self.submit(f,ftx);new=await self.accept(f,ftx,fr);await self.finish()
        self.assertEqual(new["native_ref"]["task_id"],old["native_ref"]["task_id"])
        self.assertEqual(new["native_ref"]["revision"],2)
        self.assertIsNot(self.seed(),seed);self.assertFalse(permit.execution_current())
        self.assertEqual(len(self.physical()),2)
        self.assertEqual(self.states,["running","verified"])
        # Authenticated but obsolete generation is not a new user final.
        stale,_=self.intent(*self.transaction(4,source="voice",final="synthetic stale old final"),1)
        posts=len(self.posts);await self.send(stale);await self.event("unavailable")
        self.assertEqual(len(self.posts),posts);self.assertEqual(rt._c3_intent_generation,3)
        duplicate,_=self.intent(*self.transaction(5,source="voice",final="different utterance reuses generation"),3)
        await self.send(duplicate);await self.event("unavailable")
        self.assertEqual(len(self.posts),posts)


    async def test_missing_visual_frame_cannot_keep_old_physical_generation_live(self):
        from computer_engine.runtime.native_frame_factory import native_factory
        self.desired=3;self.release_continuation=asyncio.Event()
        h,tx=self.intent(*self.transaction(1,source="voice"),1)
        _,r=await self.submit(h,tx);await self.accept(h,tx,r)
        await asyncio.wait_for(self.continuation_started.wait(),2)
        rt=self.s._direct_owner_runtime;seed=self.s._kouwen_active_c_seed;old=rt.executing
        posts=len(self.posts);self.assertEqual(len(self.physical()),1)
        newer,_=self.intent(*self.transaction(2,source="voice",allowed=frozenset(),final="synthetic ordinary question"),2)
        with patch.object(native_factory(self.s),"latest_fresh",return_value=None):
            await self.send(newer)
            reply=await self.event("unavailable")
            self.assertEqual(reply["request_id"],newer["request_id"])
            self.assertEqual(rt._c3_intent_generation,2)
            self.assertFalse(old.execution_current());self.assertTrue(seed._cancelled.is_set())
            self.assertEqual(len(self.posts),posts)
        self.release_continuation.set()
        await asyncio.gather(seed._c3_user_pause.job,return_exceptions=True)
        await asyncio.sleep(.08);await self.frame("yellow",self.at+.15);await self.native_state()
        async with asyncio.timeout(2):
            while self.states[-1]!="goal_paused":await asyncio.sleep(.01)
        self.assertEqual(len(self.physical()),1)
        self.assertFalse(old.execution_current())
