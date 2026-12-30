"""Actual original C3 dispatcher: VAD onset is a temporary input veto."""
import asyncio,unittest
from tests.test_c3_selected_goal import SelectedGoal

class SpeechFence(SelectedGoal):
    async def test_original_continuation_proposal_dropped_after_speech_onset(self):
        self.desired=2
        self.release_continuation=asyncio.Event()
        old=await self.start_c()
        await asyncio.wait_for(self.continuation_started.wait(),2)
        seed=self.s._kouwen_active_c_seed
        rt=self.s._direct_owner_runtime
        gen=rt.executing.grant["c3_voice_generation"]
        hint=dict(owner_generation=rt.selection.generation,scope_revision=rt.scope_epoch,
                  generation=gen,ordinal=501,active=True)
        rt.connection_hint(hint)
        self.assertTrue(rt.speech_hold_active(seed))
        self.assertEqual(len(self.physical()),1)
        # Network/decision timeout does not silently resume an earlier
        # physical plan. Only the exact matching decision edge will clear.
        rt._speech_hold=(gen,501,0)
        self.assertTrue(rt.speech_hold_active(seed))
        self.release_continuation.set()
        async with asyncio.timeout(2):
            while getattr(seed,"_kouwen_c3_speech_veto",None) is None:await asyncio.sleep(.01)
        self.assertEqual(len(self.physical()),1)
        self.assertTrue(seed.action_ledger.ready)
        # An old unmatched inactive cue cannot resume the physical input.
        rt.connection_hint(dict(hint,ordinal=500,active=False))
        self.assertTrue(rt.speech_hold_active(seed))
        await self.frame("yellow",self.at+.15);await self.native_state()
        self.assertEqual(len(self.physical()),1)
        rt.connection_hint(dict(hint,active=False))
        self.assertFalse(rt.speech_hold_active(seed))
        await self.frame("cyan",self.at+.15);await self.native_state()
        await self.finish()
        self.assertEqual(self.states,["running","verified"],(getattr(seed,"_kouwen_plan_outcome",None),seed._c3_goal.state,seed._c3_goal.reason,seed._brain.killswitch.stopped,seed._brain.killswitch.reason,seed.action_ledger.ready,seed._c2_plan is None,seed._proof is not None,len(self.physical()),self.plan_count))
        self.assertEqual(len(self.physical()),2)
        self.assertEqual(self.physical()[1]["line"],"click 240 90 left") # not discarded scroll
        self.assertEqual(self.s._kouwen_c_native[(old["native_ref"]["profile_ref"],old["native_ref"]["task_id"])].native_task_id,old["native_ref"]["native_task_id"])
        self.assertGreaterEqual(self.plan_count,2)

    async def test_actual_pause_wins_while_physical_proposal_fenced(self):
        self.desired=3;self.release_continuation=asyncio.Event()
        old=await self.start_c()
        await asyncio.wait_for(self.continuation_started.wait(),2)
        seed=self.s._kouwen_active_c_seed;rt=self.s._direct_owner_runtime
        gen=rt.executing.grant["c3_voice_generation"]
        hint=dict(owner_generation=rt.selection.generation,scope_revision=rt.scope_epoch,
                  generation=gen,ordinal=502,active=True)
        rt.connection_hint(hint);self.assertTrue(rt.speech_hold_active(seed))
        self.release_continuation.set()
        async with asyncio.timeout(2):
            while getattr(seed,"_kouwen_c3_speech_veto",None) is None:await asyncio.sleep(.01)
        self.assertEqual(len(self.physical()),1)
        # Genuine sealed user Pause sends exact original request cancellation
        # while the discarded plan is still fenced, not after another action.
        await self.send(dict(seed._kouwen_exact_cancel[0],op="pause"))
        rt.connection_hint(dict(hint,active=False))
        await asyncio.gather(self.s.job,return_exceptions=True)
        await asyncio.sleep(.08)
        await self.frame("yellow",self.at+.15);await self.native_state()
        async with asyncio.timeout(2):
            while self.states[-1]!="goal_paused":await asyncio.sleep(.01)
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.s.tasks.get(old["native_ref"]["native_task_id"]).status,"queued")
        self.assertTrue(seed.action_ledger.ready)

    async def test_late_pre_speech_plan_discarded_even_after_cloud_hold_is_released(self):
        self.desired=2;self.release_continuation=asyncio.Event()
        await self.start_c()
        await asyncio.wait_for(self.continuation_started.wait(),2)
        seed=self.s._kouwen_active_c_seed;rt=self.s._direct_owner_runtime
        gen=rt.executing.grant["c3_voice_generation"]
        hint=dict(owner_generation=rt.selection.generation,scope_revision=rt.scope_epoch,
                  generation=gen,ordinal=503,active=True)
        rt.connection_hint(hint)
        rt.connection_hint(dict(hint,active=False))  # ordinary answer already decided
        self.assertFalse(rt.speech_hold_active(seed))
        # The real reobserver consumes and clears the veto synchronously.
        # Observe that edge, not a flag that may live for less than one poll.
        from unittest.mock import patch
        from computer_engine.runtime import c3_speech_fence as fence
        original=fence.reobserve_unposted
        discarded=asyncio.Event()
        async def observe(actual,brain):
            self.assertIs(actual,seed)
            self.assertIsInstance(actual._kouwen_c3_speech_veto,fence.SpeechVeto)
            discarded.set()
            return await original(actual,brain)
        with patch.object(fence,"reobserve_unposted",observe):
            self.release_continuation.set()
            await asyncio.wait_for(discarded.wait(),2)
        self.assertTrue(self.plan_count)
        self.assertEqual(len(self.physical()),1)
        await self.frame("cyan",self.at+.15);await self.native_state()
        await self.finish()
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual(len(self.physical()),2)
        self.assertEqual(self.physical()[1]["line"],"click 240 90 left")

    async def test_voice_onset_and_explicit_pause_can_fence_keyboard_origin_goal(self):
        self.desired=3;self.release_continuation=asyncio.Event()
        old=await self.start_c(source="text")
        await asyncio.wait_for(self.continuation_started.wait(),2)
        seed=self.s._kouwen_active_c_seed;rt=self.s._direct_owner_runtime
        hint=dict(owner_generation=rt.selection.generation,scope_revision=rt.scope_epoch,
                  generation=1,ordinal=504,active=True)
        self.assertTrue(rt.connection_hint(hint))
        self.assertTrue(rt.speech_hold_active(seed))
        self.release_continuation.set()
        async with asyncio.timeout(2):
            while getattr(seed,"_kouwen_c3_speech_veto",None) is None:await asyncio.sleep(.01)
        self.assertEqual(len(self.physical()),1)
        await self.send(dict(seed._kouwen_exact_cancel[0],op="pause"))
        await asyncio.gather(self.s.job,return_exceptions=True)
        await asyncio.sleep(.08);await self.frame("yellow",self.at+.15);await self.native_state()
        async with asyncio.timeout(2):
            while self.states[-1]!="goal_paused":await asyncio.sleep(.01)
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.s.tasks.get(old["native_ref"]["native_task_id"]).status,"queued")
