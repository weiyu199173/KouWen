"""Actual original owner C3 new-goal scheduler with offline synthetic native."""
import asyncio,json,time
from dataclasses import replace
from tests.test_c3_selected_goal import SelectedGoal
from tests.test_direct_owner_bootstrap_regression import CLOCK
from computer_engine.runtime.direct_first_provider import CONFIGURATION
from computer_engine.runtime.first_decision_ipc import direct_grant
from computer_engine.runtime.multi_target_route import ExecutionTarget,TargetSet
from computer_engine.runtime.multi_target_wire import reserve_message,HostTargetTransaction
from computer_engine.runtime.native_handoff_wire import KIND
from computer_engine.runtime.c3_new_goal import C3_NEW_HANDOFF_CAPABILITY

class IndependentGoal(SelectedGoal):
    test_real_selected_c3_goal_exceeds_dormant_ceiling_without_extra_first_request=None
    test_c3_native_pointer_profile_multiple_primitives=None
    test_c3_missing_native_pointer_receipt_never_verifies=None
    test_c3_observe_wait_real_fresh_frame_then_action_progress=None
    test_c3_observe_no_fresh_frame_pauses_not_success=None

    def new_goal(self,prior,seq=2,transition="replace",base=None):
        initial=base is None
        c={("C","new")}|({("C","continue"),("C","revise")} if initial else set())
        b,_=self.header(seq,{("A",None)}|c,scope="selected-display",input_scope="selected-display",
                        target_signature=self.fixture_witness_signature)
        b=replace(b,source="voice",final_text="synthetic independent goal request",deadline_ns=time.monotonic_ns()+10_000_000_000,
                  **({} if initial else {"task_id":base["task_id"],"utterance_id":base["utterance_id"]}))
        targets=[ExecutionTarget("new",b.task_id,1,frozenset({("C","new")}))]
        if initial:
            targets.append(ExecutionTarget("t1",prior["task_id"],prior["revision"]+1,
                           frozenset({("C","continue"),("C","revise")}),prior_revision=prior["revision"],
                           native_task_id=prior["native_task_id"],context="old authorized goal",context_allowed=True))
        e=TargetSet(b,tuple(targets))
        g=direct_grant(CONFIGURATION,None,"selected-display","selected-display",{("A",None)}|c,
                       prior_c=prior,target_signature=self.fixture_witness_signature,
                       **({"c3_new_goal":True} if initial else {"c3_reobserve_new":"a"*64}))
        h=reserve_message(e,request_seq=seq,clock_ref=CLOCK,direct=g)
        p=dict(v=2,route="C",target="new",relation="new",goal="preserved strict independent goal",proposal="click 750 500")
        if initial:p["transition"]=transition
        self.first_wire_override=json.dumps(p)
        return h,HostTargetTransaction(e,h)

    async def retain(self,prior,transition):
        h,tx=self.new_goal(prior,transition=transition)
        _,r=await self.submit(h,tx)
        self.assertEqual(r["transition"],transition)
        deadline=time.monotonic_ns()+20_000_000_000
        a=tx.accept(r,now_ns=time.monotonic_ns(),current=lambda *_:True,retained_final="a"*64,
                    retained_goal_deadline_ns=deadline)
        self.assertIsNotNone(a)
        await self.send(a);d=await self.event("deferred")
        got=tx.claim(d,now_ns=time.monotonic_ns(),current=lambda *_:True)
        self.assertTrue(got.deferred);self.assertEqual(got.transition,transition);self.assertIsNone(got.native_ref)
        return h

    async def fresh(self,prior,h,ready):
        self.assertEqual(ready["status"],"ready");self.assertEqual(ready["retained_final"],"a"*64)
        self.states.clear()
        await self.frame("cyan",self.at+.15);await self.native_state()
        h2,tx=self.new_goal(prior,seq=3,base=h)
        _,r=await self.submit(h2,tx);actual=await self.accept(h2,tx,r)
        await self.finish()
        self.assertEqual(actual["native_ref"]["revision"],1)
        self.assertNotEqual(actual["native_ref"]["native_task_id"],prior["native_task_id"])
        self.assertEqual(actual["native_ref"]["task_id"],h["task_id"])
        self.assertEqual(len(self.s.tasks.list()),2)
        return actual

    async def test_queue_preserves_old_until_terminal_then_new_task(self):
        self.desired=2;self.release_continuation=asyncio.Event()
        old=await self.start_c();prior=old["native_ref"]
        await asyncio.wait_for(self.continuation_started.wait(),2)
        old_job=self.s.job
        h=await self.retain(prior,"queue")
        self.assertIs(self.s.job,old_job);self.assertFalse(old_job.done())
        self.assertEqual(len(self.physical()),1)
        self.release_continuation.set();await asyncio.wait_for(old_job,5)
        ready=await self.event("reobserve")
        self.assertEqual(self.states,["running","verified"])
        self.desired=3
        await self.fresh(prior,h,ready)
        self.assertEqual(len(self.physical()),3)
        self.assertEqual(self.states,["running","verified"])

    async def test_replace_freezes_old_and_requires_exact_new_activation(self):
        self.s.capabilities.update((KIND,C3_NEW_HANDOFF_CAPABILITY))
        self.desired=3;self.release_continuation=asyncio.Event()
        releases=[];prepares=[];activations=[];send=self.ws.send
        async def native_event(kind,data,at):
            await self.s.receive(json.dumps(dict(type=kind,id="fixture",session=self.s.id,ts=at,data=data)))
        async def peer(raw):
            m=json.loads(raw)
            if m["type"]==KIND:
                data=m["data"]
                if data["op"]=="release":releases.append(data);return
                if data["op"]=="resume_new":
                    prepares.append(data)
                    self.assertEqual(len(self.physical()),1)
                    return await native_event(KIND,dict(data,op="resume_new_prepared"),self.at+.01)
            if m["type"]=="task.updated" and prepares and m["data"].get("state")=="active":
                if m["data"]["task_id"]==prepares[0]["new_native_task_id"] and not activations:
                    self.assertEqual(len(self.physical()),1)
                    activations.append(m["data"]["task_id"])
                    await native_event(KIND,dict(prepares[0],op="resume_new_activated"),self.at+.01)
            return await send(raw)
        self.ws.send=peer
        old=await self.start_c();prior=old["native_ref"]
        await asyncio.wait_for(self.continuation_started.wait(),2)
        h=await self.retain(prior,"replace")
        async with asyncio.timeout(2):
            while not releases:await asyncio.sleep(.001)
        self.assertEqual(len(self.physical()),1)
        rb=releases[0]["binding"];at=self.at+.1
        await native_event("computer.input.nack",dict(scope="user-input",released=[],cmd_ids=[],kouwen_handoff=rb),at)
        await native_event(KIND,dict(v=1,op="release_receipt",binding=rb,receipt=dict(session=self.s.id,
            handoff_seq=rb["handoff_seq"],handoff_id=rb["handoff_id"],status="released",at=at,
            frame_floor=self.seq,cancelled_cmd_ids=[],released=[])),at)
        await self.frame("yellow",at+.1);await self.native_state()
        ready=await self.event("reobserve")
        self.assertEqual(self.states,["running","handoff","interrupted"])
        self.desired=2;self.release_continuation=None
        await self.fresh(prior,h,ready)
        self.assertEqual(len(self.physical()),2)
        self.assertEqual(len(prepares),1);self.assertEqual(len(activations),1)
        self.assertEqual(self.states,["running","verified"])

    async def _pause_long_then_new(self,transition):
        # Actual original Scheduler, provider MockTransport and native
        # fixture, no physical device. Long single goal crosses two slices.
        before=asyncio.Event();block=asyncio.Event()
        self.desired=14
        async def stop_here():
            if len(self.physical())==9:
                before.set();await block.wait()
        self.before_continuation=stop_here
        old=await self.start_c();prior=old["native_ref"]
        await asyncio.wait_for(before.wait(),4)
        seed=self.s._kouwen_active_c_seed
        self.assertEqual(len(self.physical()),9)
        self.assertGreater(seed.action_ledger.checkpointed_count,0)
        await self.send(dict(seed._kouwen_exact_cancel[0],op="pause"))
        await asyncio.gather(self.s.job,return_exceptions=True)
        await asyncio.sleep(.08)
        await self.frame("yellow",self.at+.15);await self.native_state()
        async with asyncio.timeout(2):
            while self.states[-1]!="goal_paused":await asyncio.sleep(.01)
        self.assertEqual(seed._c3_goal.state,"paused")
        self.assertEqual(self.s.tasks.get(prior["native_task_id"]).status,"queued")
        self.assertEqual(seed.action_ledger.input_count,9)
        self.assertTrue(seed.action_ledger.ready)
        # New independent explicit goal, not a same-goal continuation.
        h=await self.retain(prior,transition)
        async with asyncio.timeout(2):
            while self.states[-1]!="stopped":await asyncio.sleep(.01)
        self.assertEqual(self.states,["running","goal_paused","stopped"])
        self.assertEqual(self.s.tasks.get(prior["native_task_id"]).status,"done")
        self.assertEqual(seed._c3_goal.state,"stopped")
        self.assertNotEqual(seed._c3_terminal_status,"verified")
        self.assertEqual(len(self.physical()),9) # no replay or premature new input
        self.assertEqual(self.s._direct_owner_runtime._c3_new_goal.state,"retained")
        await self.frame("cyan",self.at+.15);await self.native_state()
        ready=await self.event("reobserve")
        self.before_continuation=None;self.desired=10
        new=await self.fresh(prior,h,ready)
        self.assertEqual(len(self.physical()),10)
        self.assertNotEqual(new["native_ref"]["task_id"],prior["task_id"])
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual(self.lanes.count("first"),3)
        self.assertEqual(self.lanes.count("goal_check"),1)

    async def test_explicit_replace_after_long_user_pause(self):
        await self._pause_long_then_new("replace")

    async def test_model_queue_after_long_user_pause_starts_independent_goal(self):
        await self._pause_long_then_new("queue")

    async def test_paused_new_with_incomplete_ledger_never_supersedes_or_inputs(self):
        self.desired=3;self.release_continuation=asyncio.Event()
        old=await self.start_c();prior=old["native_ref"]
        await asyncio.wait_for(self.continuation_started.wait(),2)
        seed=self.s._kouwen_active_c_seed
        await self.send(dict(seed._kouwen_exact_cancel[0],op="pause"))
        await asyncio.gather(self.s.job,return_exceptions=True)
        await asyncio.sleep(.08);await self.frame("yellow",self.at+.15);await self.native_state()
        async with asyncio.timeout(2):
            while self.states[-1]!="goal_paused":await asyncio.sleep(.01)
        seed.action_ledger.incomplete=True # explicit injected adverse receipt conflict
        await self.retain(prior,"replace")
        ready=await self.event("reobserve")
        self.assertEqual(ready["status"],"unverified")
        self.assertEqual(self.states,["running","goal_paused"])
        self.assertEqual(seed._c3_goal.state,"paused")
        self.assertEqual(self.s.tasks.get(prior["native_task_id"]).status,"queued")
        self.assertEqual(len(self.physical()),1)
