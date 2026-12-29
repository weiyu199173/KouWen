"""Selected C3 source test. Actual original owner/Brain; synthetic local native/HTTP."""
import asyncio,os,unittest,json,time
from dataclasses import replace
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

    def followup(self,prior,seq=2,relation="continue",*,source="voice",final="synthetic continuous operation continue",utterance_id=None):
        from tests.test_direct_owner_bootstrap_regression import CLOCK
        from computer_engine.runtime.direct_first_provider import CONFIGURATION
        from computer_engine.runtime.first_decision_ipc import direct_grant
        from computer_engine.runtime.multi_target_route import ExecutionTarget,TargetSet
        from computer_engine.runtime.multi_target_wire import reserve_message,HostTargetTransaction
        allowed=frozenset({("C","continue"),("C","revise")})
        b,_=self.header(seq,{("A",None)}|set(allowed),scope="selected-display",input_scope="selected-display",
                        target_signature=self.fixture_witness_signature)
        b=replace(b,source=source,final_text=final,deadline_ns=time.monotonic_ns()+10_000_000_000,
                  **({"utterance_id":utterance_id} if utterance_id is not None else {}))
        target=ExecutionTarget("t1",prior["task_id"],prior["revision"]+1,allowed,prior_revision=prior["revision"],
                   native_task_id=prior["native_task_id"],context="previous authorized synthetic goal",context_allowed=True)
        env=TargetSet(b,(target,))
        g=direct_grant(CONFIGURATION,None,"selected-display","selected-display",{("A",None)}|set(allowed),
                       prior_c=prior,target_signature=self.fixture_witness_signature)
        h=reserve_message(env,request_seq=seq,clock_ref=CLOCK,direct=g)
        self.first_wire_override=json.dumps(dict(v=2,route="C",target="t1",relation=relation,goal=final,proposal=self.proposal))
        return h,HostTargetTransaction(env,h)

    async def test_exact_paused_stop_blocks_stale_revision(self):
        self.desired=9
        claim=await self.start_c();await self.finish()
        seed=self.seed();prior=claim["native_ref"]
        cancel=dict(seed._kouwen_exact_cancel[0])
        await self.send(dict(cancel,nonce="b"*64))
        self.assertEqual(seed._c3_goal.state,"paused")
        await self.send(cancel)
        self.assertEqual(seed._c3_goal.state,"stopped")
        self.assertEqual(self.s.tasks.get(prior["native_task_id"]).status,"done")
        async with asyncio.timeout(1):
            while self.states[-1]!="stopped":await asyncio.sleep(.001)
        self.assertEqual(self.states,["running","goal_paused","stopped"])
        await self.frame("cyan",self.at+.15);await self.native_state()
        h,_=self.followup(prior)
        await self.send(h);await self.event("unavailable")
        self.assertEqual(len(self.physical()),8)

    async def test_exact_paused_continue_same_native_task_fresh_frame(self):
        self.desired=9
        claim=await self.start_c();await self.finish()
        old=self.seed();prior=claim["native_ref"]
        self.assertEqual(self.states,["running","goal_paused"])
        self.states.clear()
        await self.frame("cyan",self.at+.15);await self.native_state()
        h,tx=self.followup(prior)
        _,r=await self.submit(h,tx)
        self.assertEqual(r["route"],"C")
        current=await self.accept(h,tx,r);await self.finish()
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual(len(self.physical()),9)
        self.assertEqual(current["native_ref"]["native_task_id"],prior["native_task_id"])
        self.assertEqual(current["native_ref"]["task_id"],prior["task_id"])
        self.assertEqual(current["native_ref"]["revision"],2)
        new=self.seed();self.assertIsNot(new,old)
        self.assertEqual(new._c3_goal.earlier_verified,8)
        self.assertEqual(new._c3_goal.prior_context,"previous authorized synthetic goal")
        self.assertEqual(len(self.s.tasks.list()),1)
        self.assertEqual(self.lanes.count("first"),2)
        self.assertEqual(self.lanes.count("verify"),9)

    async def test_active_revision_requires_real_release_fresh_same_final_and_no_replay(self):
        from computer_engine.runtime.native_handoff_wire import KIND
        from computer_engine.runtime.active_c_handoff import handoffs
        self.s.capabilities.add(KIND)
        self.desired=3;self.release_continuation=asyncio.Event()
        releases=[];resumes=[];send=self.ws.send
        async def native_event(data_kind,data,at):
            await self.s.receive(json.dumps(dict(type=data_kind,id="fixture",session=self.s.id,ts=at,data=data)))
        async def peer(raw):
            m=json.loads(raw)
            if m["type"]==KIND:
                data=m["data"]
                if data["op"]=="release":releases.append(data);return
                if data["op"]=="resume":
                    resumes.append(data)
                    return await native_event(KIND,dict(data,op="resume_receipt"),self.at+.01)
            return await send(raw)
        self.ws.send=peer
        claim=await self.start_c();prior=claim["native_ref"]
        await asyncio.wait_for(self.continuation_started.wait(),2)
        old=self.s._kouwen_active_c_seed;old_job=self.s.job
        self.assertEqual(len(self.physical()),1);self.assertTrue(old.action_ledger.ready)
        h,tx=self.followup(prior,relation="revise",final="synthetic revised goal")
        _,r=await self.submit(h,tx)
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True,retained_final="a"*64))
        deferred=await self.event("deferred");self.assertTrue(deferred["local_only"])
        async with asyncio.timeout(2):
            while not releases:await asyncio.sleep(.001)
        self.assertTrue(old_job.done());self.assertEqual(len(self.physical()),1)
        self.assertEqual(old._c3_goal.state,"handoff")
        rb=releases[0]["binding"];at=self.at+.1
        await native_event("computer.input.nack",dict(scope="user-input",released=[],cmd_ids=[],kouwen_handoff=rb),at)
        await native_event(KIND,dict(v=1,op="release_receipt",binding=rb,receipt=dict(session=self.s.id,
            handoff_seq=rb["handoff_seq"],handoff_id=rb["handoff_id"],status="released",
            at=at,frame_floor=self.seq,cancelled_cmd_ids=[],released=[])),at)
        await self.frame("yellow",at+.1);await self.native_state()
        ready=await self.event("reobserve");self.assertEqual(ready["status"],"ready")
        self.assertEqual(len(self.physical()),1)
        self.states.clear();self.desired=2;self.release_continuation=None;self.proposal="click 750 500"
        fresh,tx=self.followup(prior,seq=3,relation="revise",final="synthetic revised goal",utterance_id=h["utterance_id"])
        _,r=await self.submit(fresh,tx)
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True,retained_final="b"*64))
        actual=await self.event("claimed");self.assertIsNotNone(tx.claim(actual,now_ns=0,current=lambda *_:True))
        await self.finish()
        self.assertEqual(actual["native_ref"]["revision"],2)
        self.assertEqual(actual["native_ref"]["native_task_id"],prior["native_task_id"])
        self.assertEqual(len(resumes),1)
        self.assertEqual([c["line"] for c in self.physical()],["click 160 90 left","click 240 90 left"])
        self.assertEqual(self.states,["running","verified"]);self.assertFalse(handoffs(self.s))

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
