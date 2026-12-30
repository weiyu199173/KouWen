"""Selected C3 actual original scheduler; no real desktop, API or microphone."""
import asyncio
from tests.test_c3_selected_goal import SelectedGoal

class Recovery(SelectedGoal):
    test_real_selected_c3_goal_exceeds_dormant_ceiling_without_extra_first_request=None
    test_c3_native_pointer_profile_multiple_primitives=None
    test_c3_feedback_only_after_whole_goal_proof=None
    test_c3_missing_native_pointer_receipt_never_verifies=None
    test_c3_observe_wait_real_fresh_frame_then_action_progress=None
    test_c3_observe_no_fresh_frame_pauses_not_success=None

    async def test_original_exact_plain_continuation_action(self):
        self.desired=2
        self.plans=[("raw","click 750 500")]
        await self.start_c();await self.finish()
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual(len(self.physical()),2)
        self.assertEqual(self.lanes,["first","continue","continue","goal_check"])

    async def test_rejected_format_observes_then_controls_without_replaying(self):
        self.desired=2
        self.plans=[("raw","click 750 500\nclick 750 500"),"click 750 500"]
        await self.start_c();await self.finish()
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual(len(self.physical()),2)
        self.assertEqual(self.lanes,["first","continue","continue","continue","goal_check"])
        self.assertEqual(self.seed()._c3_noninput_turn_count,2)
        self.assertEqual(self.verify_count,0)

    async def test_repeated_invalid_replies_no_more_physical_input(self):
        self.desired=2
        self.plans=[("raw","not an authorized native action")]*4
        await self.start_c();await self.finish()
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.states,["running","goal_paused"])
        self.assertEqual(self.seed()._c3_noninput_turn_count,3)
        self.assertTrue(self.seed().action_ledger.ready)
        self.assertEqual(self.goal_check_count,0)


    async def test_stale_model_frame_is_reobserved_before_any_new_input(self):
        self.desired=2
        self.plans=[("raw","click 700 400"),"click 750 500"]
        original=None
        async def scene_changed():
            nonlocal original
            seed=self.s._kouwen_active_c_seed
            if original is None:
                original=seed.lease._age
                seed.lease._age=400_000_000
                await asyncio.sleep(.55)
                await self.frame("yellow",self.at+.15)
            else:seed.lease._age=original
        self.before_continuation=scene_changed
        await self.start_c();await self.finish()
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual(len(self.physical()),2)
        self.assertEqual(self.lanes,["first","continue","continue","continue","goal_check"])
        self.assertEqual(self.seed()._c3_noninput_turn_count,2)


    async def test_dynamic_display_first_and_continuation_scroll_same_mapping(self):
        self.proposal="scroll 500 500 0 120";self.desired=3
        self.dynamic_first_scene=True
        self.plans=["scroll 750 500 0 120","click 750 500"]
        async def animate():
            await self.frame("purple" if self.plan_count%2 else "orange",self.at+.15)
        self.before_continuation=animate
        await self.start_c();await self.finish()
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual([c["line"].split(" ")[0] for c in self.physical()],["scroll","scroll","click"])
        self.assertEqual(self.lanes,["first","continue","continue","continue","goal_check"])
        self.assertEqual(self.verify_count,0)
