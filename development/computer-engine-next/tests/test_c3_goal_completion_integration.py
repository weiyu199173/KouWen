"""Selected C3 original synthetic Brain: only actual whole-goal evidence ends the goal."""
from tests import test_c3_selected_goal as fixture

class GoalUnknown(fixture.SelectedGoal):
    fixture_budget=4
    test_real_selected_c3_goal_exceeds_dormant_ceiling_without_extra_first_request=None
    test_c3_native_pointer_profile_multiple_primitives=None

    async def test_unknown_whole_goal_observes_without_replaying_prior_input(self):
        self.goal_unknown=True;self.desired=1
        claim=await self.start_c();await self.finish()
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.verify_count,0)
        self.assertGreater(self.goal_check_count,1)
        self.assertEqual(self.lanes,["first"]+["continue","goal_check"]*self.goal_check_count+["continue"])
        self.assertEqual(self.states,["running","goal_paused"])
        self.assertEqual(self.seed()._c3_goal.state,"paused")
        self.assertTrue(self.seed().action_ledger.ready)
        self.assertEqual(self.s.tasks.get(claim["native_ref"]["native_task_id"]).status,"queued")

    async def test_unknown_whole_goal_replans_then_completes(self):
        self.goal_unknown=True;self.desired=1
        async def replan():
            if self.goal_check_count:
                self.desired=2;self.goal_unknown=False
        self.before_continuation=replan
        await self.start_c();await self.finish()
        self.assertEqual(len(self.physical()),2)
        self.assertEqual(self.goal_check_count,2)
        self.assertEqual(self.verify_count,0)
        self.assertEqual(self.states,["running","verified"])
