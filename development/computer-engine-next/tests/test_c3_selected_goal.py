"""Selected C3 source test. Actual original owner/Brain; synthetic local native/HTTP."""
import asyncio,os,unittest
from unittest.mock import patch
from tests import test_direct_c_multiaction_c2_trial as fixture
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.chained_trial import C3_TRIAL,C2_TRIAL
from computer_engine.runtime.direct_owner_bootstrap import (DirectOwnerSelection,C3_ACTION_SLOT,C3_SECONDS_SLOT)

class SelectedGoal(unittest.IsolatedAsyncioTestCase):
    fixture_trial=C3_TRIAL
    fixture_witness_signature=fixture.C2Trial.fixture_witness_signature
    fixture_c2_state=True
    fixture_budget=20
    header=fixture.C2Trial.header;event=fixture.C2Trial.event;send=fixture.C2Trial.send
    transaction=fixture.C2Trial.transaction;submit=fixture.C2Trial.submit;accept=fixture.C2Trial.accept
    native_state=fixture.C2Trial.native_state;physical=fixture.C2Trial.physical
    start_c=fixture.C2Trial.start_c;seed=fixture.C2Trial.seed
    async def asyncSetUp(self):
        create=ComputerSession.create
        async def selected_create(owner,data):
            with patch.dict(os.environ,{C3_ACTION_SLOT:str(self.fixture_budget),C3_SECONDS_SLOT:"30"}):
                return await create(owner,data)
        with patch.object(ComputerSession,"create",selected_create):
            await fixture.C2Trial.asyncSetUp(self)
        self.proposal="click 500 500"
        self.plans=["scroll 750 500 0 120" if n%2==0 else "click 750 500" for n in range(self.fixture_budget)]
        self.desired=17
    async def finish(self):
        await asyncio.wait_for(self.s.job,15)
        async with asyncio.timeout(1):
            while self.states[-1] not in ("verified","unknown","retired_unknown","goal_paused","stopped"):
                await asyncio.sleep(.001)
    async def test_real_selected_c3_goal_exceeds_dormant_ceiling_without_extra_first_request(self):
        claim=await self.start_c();await self.finish()
        self.assertEqual(len(self.physical()),17)
        self.assertEqual(self.lanes,["first","verify"]+["continue","verify"]*16)
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual(len(self.s.tasks.list()),1)
        seed=self.seed()
        self.assertEqual(seed._native_id,claim["native_ref"]["native_task_id"])
        self.assertIs(seed._c3_goal.selection,self.s._direct_owner_runtime.selection)
        self.assertEqual(seed._c3_goal.max_actions,self.fixture_budget)
        self.assertEqual(seed._c3_goal.max_seconds,30)
        self.assertEqual(seed._c3_goal.state,"completed")
        self.assertEqual(seed.action_ledger.input_count,17)
        self.assertLessEqual(len(seed.action_ledger.actions),5);self.assertTrue(seed.action_ledger.ready)
        self.assertEqual(self.s.tasks.get(seed._native_id).status,"done")
        self.assertEqual(self.config.max_turns,4)
        self.assertNotIn("最多4动作",self.posts[0]["messages"][0]["content"])

class SelectedPause(SelectedGoal):
    fixture_budget=8
    test_real_selected_c3_goal_exceeds_dormant_ceiling_without_extra_first_request=None
    async def test_reviewed_budget_is_real_pause_not_goal_completion(self):
        self.desired=9
        claim=await self.start_c();await self.finish()
        seed=self.seed()
        self.assertEqual(len(self.physical()),8)
        self.assertEqual(self.states,["running","goal_paused"])
        self.assertEqual(seed._c3_goal.state,"paused")
        self.assertEqual(seed._c3_goal.reason,"resource_action_budget")
        self.assertEqual(self.s.tasks.get(claim["native_ref"]["native_task_id"]).status,"queued")
        self.assertTrue(seed.action_ledger.ready)
        self.assertIsNone(self.s._direct_owner_runtime.executing)
        self.assertEqual(seed.action_ledger.input_count,8)

class SelectionContract(unittest.TestCase):
    def test_only_exact_c3_reviewed_resources(self):
        from tests.test_direct_owner_bootstrap_regression import CLOCK
        with patch("computer_engine.runtime.direct_owner_bootstrap.local_clock_ref",return_value=CLOCK):
            selected=DirectOwnerSelection(4,CLOCK,512,C3_TRIAL,1024,7200)
            self.assertEqual(selected.c3_max_actions,1024)
            for args in ((C3_TRIAL,None,None),(C3_TRIAL,3,30),(C3_TRIAL,4,29),(C3_TRIAL,1025,30),(C3_TRIAL,4,7201),
                         (C2_TRIAL,4,30),(None,4,30),(C3_TRIAL,True,30)):
                with self.assertRaises(ValueError):
                    DirectOwnerSelection(4,CLOCK,512,*args)
