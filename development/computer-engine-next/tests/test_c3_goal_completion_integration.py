"""Selected C3 original synthetic Brain: generic high score cannot end a partial goal."""
from tests import test_c3_selected_goal as fixture

class GoalUnknown(fixture.SelectedGoal):
    fixture_budget=4
    test_real_selected_c3_goal_exceeds_dormant_ceiling_without_extra_first_request=None
    async def test_generic_high_score_never_completes_an_unknown_whole_goal(self):
        self.goal_unknown=True;self.desired=1
        claim=await self.start_c();await self.finish()
        self.assertEqual(len(self.physical()),4)
        self.assertEqual(self.lanes,["first","verify"]+["continue","verify"]*3)
        self.assertEqual(self.states,["running","goal_paused"])
        self.assertEqual(self.seed()._c3_goal.state,"paused")
        self.assertTrue(self.seed().action_ledger.ready)
        self.assertEqual(self.s.tasks.get(claim["native_ref"]["native_task_id"]).status,"queued")
