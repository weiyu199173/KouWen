"""Original Brain/owner C3 internal prototype, offline synthetic model/native only.

No new launcher, no real credentials/screen/keyboard/network, no new Brain.
The fixture explicitly installs a process-local capability on the already
claimed actual C2 seed. All ordinary C2 gate and native wire logic stays live.
"""
import asyncio,json,unittest
from unittest.mock import patch
from tests import test_direct_c_multiaction_c2_trial as fixture
from computer_engine.runtime.session_seed import SessionSeed
from computer_engine.runtime.chained_trial import C2_TRIAL
from computer_engine.runtime.c3_goal_slices import (C3_PROTOTYPE_CAPABILITY,
    install_goal_slice_prototype,C3_PROTOTYPE_MAX_ACTIONS)
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.verified_readback import COMMAND_CLOCK_FIELD

class DormantGoalSlices(unittest.IsolatedAsyncioTestCase):
    fixture_trial=C2_TRIAL
    fixture_witness_signature=fixture.C2Trial.fixture_witness_signature
    fixture_c2_state=True
    header=fixture.C2Trial.header;event=fixture.C2Trial.event;send=fixture.C2Trial.send
    transaction=fixture.C2Trial.transaction;submit=fixture.C2Trial.submit;accept=fixture.C2Trial.accept
    native_state=fixture.C2Trial.native_state;physical=fixture.C2Trial.physical
    start_c=fixture.C2Trial.start_c;seed=fixture.C2Trial.seed

    async def asyncSetUp(self):
        await fixture.C2Trial.asyncSetUp(self)
        install=SessionSeed.install
        installed=[];self.installed=installed
        def dormant(seed,brain,owner,native_id):
            install(seed,brain,owner,native_id)
            self.assertFalse(install_goal_slice_prototype(seed,brain,object()))
            self.assertTrue(install_goal_slice_prototype(seed,brain,C3_PROTOTYPE_CAPABILITY))
            installed.append((seed,brain,native_id))
        self.enterContext(patch.object(SessionSeed,"install",dormant))
        self.proposal="click 500 500"
        self.plans=["scroll 750 500 0 120" if n%2==0 else "click 750 500" for n in range(20)]
        self.desired=13

    async def finish(self):
        await asyncio.wait_for(self.s.job,12)
        async with asyncio.timeout(1):
            while self.states[-1] not in ("verified","unknown","retired_unknown","stopped"):await asyncio.sleep(.001)

    async def test_one_existing_goal_thirteen_actions_four_native_slices(self):
        claim=await self.start_c();await self.finish()
        self.assertEqual(len(self.physical()),13)
        self.assertEqual(self.lanes,["first","verify"]+["continue","verify"]*12)
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual(len(self.installed),1)
        seed,brain,tid=self.installed[0]
        self.assertEqual(tid,claim["native_ref"]["native_task_id"])
        self.assertIs(seed,self.seed());self.assertIs(seed._brain,brain)
        goal=seed._c3_goal;ledger=seed.action_ledger
        self.assertEqual(goal.state,"completed")
        self.assertEqual([(x.slice_ordinal,x.independently_verified_actions,x.next_action_credit)
                          for x in goal.checkpoints],[(1,4,4),(2,8,4),(3,12,4)])
        self.assertEqual(ledger.input_count,13);self.assertEqual(ledger.checkpointed_count,11)
        self.assertEqual(len(ledger.actions),2);self.assertTrue(ledger.ready)
        self.assertTrue(all(a.effect is not None for a in ledger.actions))
        self.assertEqual(len(self.s.tasks.list()),1);self.assertEqual(self.s.tasks.get(tid).status,"done")
        self.assertEqual(self.config.max_turns,4,"owner config must not be expanded")
        self.assertIsNone(seed._effect_pin)
        counts=self.s._direct_owner_runtime.metrics.snapshot()["lanes"]
        self.assertEqual([counts[k]["counts"]["postAttempt"] for k in ("first","continuation","verify")],[1,12,13])

    async def test_resource_ceiling_retains_original_unfinished_task_no_extra_action(self):
        self.desired=C3_PROTOTYPE_MAX_ACTIONS+1
        claim=await self.start_c();await self.finish()
        self.assertEqual(len(self.physical()),C3_PROTOTYPE_MAX_ACTIONS)
        self.assertEqual(len(self.installed),1)
        seed,brain,tid=self.installed[0];goal=seed._c3_goal
        self.assertEqual(tid,claim["native_ref"]["native_task_id"])
        self.assertEqual(goal.state,"paused");self.assertEqual(goal.reason,"prototype_resource_budget")
        self.assertEqual(self.s.tasks.get(tid).status,"queued")
        self.assertEqual(goal.checkpoints[-1].next_action_credit,0)
        self.assertTrue(seed.action_ledger.ready)
        self.assertNotIn("verified",self.states)
        self.assertIsNone(self.s.current);self.assertIsNone(self.s._direct_owner_runtime.executing)

    async def test_conflicting_late_checkpoint_ack_blocks_later_one_original_goal(self):
        self.wait_at=5;self.wait_verify=asyncio.Event()
        claim=await self.start_c()
        async with asyncio.timeout(5):
            while self.verify_count<5:await asyncio.sleep(.001)
        seed=self.s._kouwen_active_c_seed;old=next(iter(seed.action_ledger._goal_checkpointed.values()))
        async def late(stamp):
            await ComputerSession.receive(self.s,json.dumps(dict(type="computer.command.results",id="fixture",
                session=self.s.id,ts=self.at,data={"results":[{
                    "cmd_id":old.cmd_id,"ok":True,"at":old.native_at,COMMAND_CLOCK_FIELD:{
                        "clock_ref":old.native_clock.clock_ref,"mono_ns":stamp
                    }}]})))
        await late(old.native_clock.mono_ns)
        self.assertFalse(seed.action_ledger.incomplete)
        await late(old.native_clock.mono_ns+1)
        self.assertTrue(seed.action_ledger.incomplete)
        self.wait_verify.set();await self.finish()
        self.assertEqual(len(self.physical()),5)
        self.assertEqual(seed._c3_goal.state,"paused")
        self.assertEqual(self.s.tasks.get(claim["native_ref"]["native_task_id"]).status,"queued")
        self.assertNotIn("verified",self.states)

    async def test_stop_on_second_slice_no_sixth_input_no_resume(self):
        self.wait_at=5;self.wait_verify=asyncio.Event()
        claim=await self.start_c()
        async with asyncio.timeout(5):
            while self.verify_count<5:await asyncio.sleep(.001)
        seed=self.s._kouwen_active_c_seed
        job=self.s.job
        await self.s.receive(json.dumps(dict(type="kouwen.speech.cancel",
            data=dict(scope="task",id=str(claim["native_ref"]["native_task_id"])))))
        self.assertTrue(job.done());self.assertEqual(len(self.physical()),5)
        self.assertEqual(seed._c3_goal.state,"stopped")
        self.assertNotIn("verified",self.states)
        self.assertIsNone(self.s._direct_owner_runtime.executing)
