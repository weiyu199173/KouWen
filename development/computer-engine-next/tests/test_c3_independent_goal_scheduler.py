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

    def new_goal(self,prior,seq=2,transition="replace",base=None,token="a"*64,goal="preserved strict independent goal"):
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
                       prior_c=prior,target_signature=self.fixture_witness_signature,c3_voice_generation=getattr(self,"fixture_voice_generation",1),
                       **({"c3_new_goal":True} if initial else {"c3_reobserve_new":token}))
        h=reserve_message(e,request_seq=seq,clock_ref=CLOCK,direct=g)
        p=dict(v=2,route="C",target="new",relation="new",goal=goal,proposal="click 750 500")
        if initial:p["transition"]=transition
        self.first_wire_override=json.dumps(p)
        return h,HostTargetTransaction(e,h)

    async def retain(self,prior,transition,*,seq=2,token="a"*64,goal="preserved strict independent goal"):
        h,tx=self.new_goal(prior,seq=seq,transition=transition,token=token,goal=goal)
        _,r=await self.submit(h,tx)
        self.assertEqual(r["transition"],transition)
        deadline=time.monotonic_ns()+20_000_000_000
        a=tx.accept(r,now_ns=time.monotonic_ns(),current=lambda *_:True,retained_final=token,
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

    async def test_replace_uses_actual_old_park_stop_and_fresh_new_activation(self):
        self.s.capabilities.update((KIND,C3_NEW_HANDOFF_CAPABILITY))
        self.desired=3;self.release_continuation=asyncio.Event()
        native_freezes=[];send=self.ws.send
        async def peer(raw):
            m=json.loads(raw)
            if m["type"]==KIND:native_freezes.append(m["data"])
            return await send(raw)
        self.ws.send=peer
        old=await self.start_c();prior=old["native_ref"]
        await asyncio.wait_for(self.continuation_started.wait(),2)
        old_job=self.s.job
        h=await self.retain(prior,"replace")
        await asyncio.gather(old_job,return_exceptions=True)
        self.assertEqual(len(self.physical()),1);self.assertFalse(native_freezes)
        await asyncio.sleep(.08);await self.frame("yellow",self.at+.15);await self.native_state()
        async with asyncio.timeout(2):
            while self.states[-1]!="stopped":await asyncio.sleep(.01)
        self.assertEqual(self.states,["running","goal_paused","stopped"])
        await asyncio.sleep(.04);await self.frame("cyan",self.at+.15);await self.native_state()
        ready=await self.event("reobserve")
        self.desired=2;self.release_continuation=None
        await self.fresh(prior,h,ready)
        self.assertEqual(len(self.physical()),2)
        self.assertFalse(native_freezes)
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
        if transition=="queue":
            ready=await self.event("reobserve")
            self.assertEqual(ready["status"],"unverified")
            self.assertEqual(self.states,["running","goal_paused"])
            self.assertEqual(self.s.tasks.get(prior["native_task_id"]).status,"queued")
            self.assertFalse(self.s._direct_owner_runtime._c3_suspended)
            self.assertEqual(len(self.physical()),9)
            return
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

    async def test_explicit_later_queue_after_long_pause_never_ends_or_resumes_old(self):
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

    def suspended_continue(self,prior,goal,token,seq=4):
        b,_=self.header(seq,{("A",None),("C","continue")},scope="selected-display",input_scope="selected-display",
                        target_signature=self.fixture_witness_signature)
        b=replace(b,source="voice",final_text="继续",deadline_ns=time.monotonic_ns()+10_000_000_000)
        target=ExecutionTarget("t1",prior["task_id"],prior["revision"]+1,
            frozenset({("C","continue")}),prior_revision=prior["revision"],
            native_task_id=prior["native_task_id"],context=goal,context_allowed=True)
        e=TargetSet(b,(target,))
        g=direct_grant(CONFIGURATION,None,"selected-display","selected-display",{("A",None),("C","continue")},
                       prior_c=prior,target_signature=self.fixture_witness_signature,c3_resume_suspended=token,
                       c3_voice_generation=getattr(self,"fixture_voice_generation",1))
        h=reserve_message(e,request_seq=seq,clock_ref=CLOCK,direct=g)
        self.first_wire_override=json.dumps(dict(v=2,route="C",target="t1",relation="continue",goal=goal,proposal="click 750 500"))
        return h,HostTargetTransaction(e,h)

    async def _long_temporary_goal(self):
        before=asyncio.Event();block=asyncio.Event()
        self.desired=14
        async def hold_after_nine():
            if len(self.physical())==9:
                before.set();await block.wait()
        self.before_continuation=hold_after_nine
        old=await self.start_c();prior=old["native_ref"]
        await asyncio.wait_for(before.wait(),4)
        seed=self.s._kouwen_active_c_seed;rt=self.s._direct_owner_runtime
        # A *single* explicit independent temporary goal while old running:
        # the exact retained suspend transaction parks old before fresh new.
        h=await self.retain(prior,"suspend")
        await asyncio.gather(self.s.job,return_exceptions=True)
        await asyncio.sleep(.08)
        await self.frame("yellow",self.at+.15);await self.native_state()
        async with asyncio.timeout(2):
            while self.states[-1]!="goal_paused":await asyncio.sleep(.01)
        self.assertEqual(seed._c3_goal.state,"paused")
        self.assertEqual(self.s.tasks.get(prior["native_task_id"]).status,"queued")
        self.assertEqual(len(self.physical()),9)
        self.assertFalse(rt._c3_suspended) # no actual new claim yet
        await asyncio.sleep(.05)
        await self.frame("cyan",self.at+.15);await self.native_state()
        ready=await self.event("reobserve")
        self.before_continuation=None;self.desired=10
        new=await self.fresh(prior,h,ready)
        self.assertEqual(len(self.physical()),10)
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual(len(rt._c3_suspended),1)
        entry=rt._c3_suspended[-1]
        self.assertEqual(entry.ref.native_task_id,prior["native_task_id"])
        self.assertEqual(entry.ref.task_id,prior["task_id"])
        self.assertEqual(self.s.tasks.get(prior["native_task_id"]).status,"queued")
        self.assertIs(entry.seed,seed)
        return prior,new,entry

    async def test_long_temporary_goal_finish_then_explicit_resume_original(self):
        prior,new,entry=await self._long_temporary_goal()
        goal=entry.seed._c3_goal.goal_text
        # A wrong non-top token cannot reserve model or touch either task.
        await self.frame("orange",self.at+.15);await self.native_state()
        count=len(self.posts)
        bad,_=self.suspended_continue(prior,goal,"b"*64,seq=4)
        await self.send(bad);await self.event("unavailable")
        self.assertEqual(len(self.posts),count)
        self.assertEqual(len(self.physical()),10)
        self.assertEqual(self.s.tasks.get(prior["native_task_id"]).status,"queued")
        # Actual explicit resume uses the original old task id, not temporary
        # physical predecessor and not the original old action or coordinates.
        self.states.clear();self.desired=11
        await self.frame("magenta",self.at+.15);await self.native_state()
        h,tx=self.suspended_continue(prior,goal,entry.token,seq=5)
        _,r=await self.submit(h,tx);self.assertEqual(r["route"],"C")
        resumed=await self.accept(h,tx,r);await self.finish()
        self.assertEqual(resumed["native_ref"]["task_id"],prior["task_id"])
        self.assertEqual(resumed["native_ref"]["native_task_id"],prior["native_task_id"])
        self.assertEqual(resumed["native_ref"]["revision"],2)
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual(len(self.physical()),11)
        self.assertEqual(self.seed()._c3_goal.earlier_observed,9)
        self.assertFalse(self.s._direct_owner_runtime._c3_suspended)
        self.assertEqual(len(self.s.tasks.list()),2)

    async def test_exact_suspended_old_cancel_does_not_stop_foreground(self):
        prior,new,entry=await self._long_temporary_goal()
        # Stop an archived old exact claim, never the completed temporary
        # native task or a hypothetical fresh request with the old ID.
        await self.send(dict(entry.seed._kouwen_exact_cancel[0],nonce="e"*64))
        self.assertEqual(len(self.s._direct_owner_runtime._c3_suspended),1)
        self.states.clear()
        await self.send(dict(entry.seed._kouwen_exact_cancel[0]))
        async with asyncio.timeout(1):
            while not self.states or self.states[-1]!="stopped":await asyncio.sleep(.005)
        self.assertFalse(self.s._direct_owner_runtime._c3_suspended)
        self.assertEqual(self.s.tasks.get(prior["native_task_id"]).status,"done")
        self.assertEqual(self.s._direct_owner_runtime._c2_last_transfer[1].task_id,new["native_ref"]["task_id"])
        self.assertEqual(len(self.physical()),10)

    async def _ready_parked_temp(self,prior,seq,token,goal):
        self.states.clear()
        h=await self.retain(prior,"suspend",seq=seq,token=token,goal=goal)
        await asyncio.gather(self.s.job,return_exceptions=True)
        await asyncio.sleep(.08)
        await self.frame("yellow",self.at+.15);await self.native_state()
        async with asyncio.timeout(2):
            while not self.states or self.states[-1]!="goal_paused":await asyncio.sleep(.01)
        await asyncio.sleep(.05)
        await self.frame("cyan",self.at+.15);await self.native_state()
        ready=await self.event("reobserve")
        self.assertEqual(ready["status"],"ready");self.assertEqual(ready["retained_final"],token)
        self.states.clear();self.continuation_started.clear()
        await self.frame("red",self.at+.15);await self.native_state()
        h2,tx=self.new_goal(prior,seq=seq+1,base=h,token=token,goal=goal)
        _,r=await self.submit(h2,tx)
        return await self.accept(h2,tx,r)

    async def test_two_nested_temporary_goals_resume_lifo_only(self):
        self.desired=20;self.release_continuation=asyncio.Event()
        old=await self.start_c();prior=old["native_ref"]
        await asyncio.wait_for(self.continuation_started.wait(),2)
        goal0=self.s._kouwen_active_c_seed._c3_goal.goal_text
        temp1=await self._ready_parked_temp(prior,2,"a"*64,"temporary one")
        await asyncio.wait_for(self.continuation_started.wait(),2)
        prior1=temp1["native_ref"]
        rt=self.s._direct_owner_runtime;self.assertEqual(len(rt._c3_suspended),1)
        self.desired=3
        # The old temp1 continuation is deliberately parked while waiting
        # in model. Release only the next temp's mock response after claim.
        temp2=await self._ready_parked_temp(prior1,4,"b"*64,"temporary two")
        self.release_continuation.set();await self.finish()
        self.assertEqual(len(self.physical()),3)
        self.assertEqual([x.ref.task_id for x in rt._c3_suspended],[prior["task_id"],prior1["task_id"]])
        self.assertEqual([self.s.tasks.get(x.ref.native_task_id).status for x in rt._c3_suspended],["queued","queued"])
        # Under-stack token is not a current authorization.
        await self.frame("orange",self.at+.15);await self.native_state()
        count=len(self.posts)
        bad,_=self.suspended_continue(prior,goal0,"a"*64,seq=6);await self.send(bad);await self.event("unavailable")
        self.assertEqual(len(self.posts),count)
        # Only explicit current top can resume, then next older independent one.
        self.release_continuation=None;self.states.clear();self.desired=4
        await self.frame("purple",self.at+.15);await self.native_state()
        h,tx=self.suspended_continue(prior1,"temporary one","b"*64,seq=7)
        _,r=await self.submit(h,tx);resume1=await self.accept(h,tx,r);await self.finish()
        self.assertEqual((resume1["native_ref"]["task_id"],resume1["native_ref"]["revision"]),(prior1["task_id"],2))
        self.assertEqual(len(rt._c3_suspended),1)
        self.states.clear();self.desired=5
        await self.frame("yellow",self.at+.15);await self.native_state()
        h,tx=self.suspended_continue(prior,goal0,"a"*64,seq=8)
        _,r=await self.submit(h,tx);resume0=await self.accept(h,tx,r);await self.finish()
        self.assertEqual((resume0["native_ref"]["task_id"],resume0["native_ref"]["revision"]),(prior["task_id"],2))
        self.assertFalse(rt._c3_suspended)
        self.assertEqual(len(self.physical()),5);self.assertEqual(len(self.s.tasks.list()),3)

    async def test_cancel_retained_temp_leaves_original_parked_not_lost(self):
        self.desired=3;self.release_continuation=asyncio.Event()
        old=await self.start_c();prior=old["native_ref"]
        await asyncio.wait_for(self.continuation_started.wait(),2)
        seed=self.s._kouwen_active_c_seed;rt=self.s._direct_owner_runtime
        h=await self.retain(prior,"suspend")
        slot=rt._c3_new_goal
        self.assertIsNotNone(slot)
        # Cancel the new exact retained candidate, not the older actual goal.
        await self.send(dict(slot.cancel_witness))
        await asyncio.gather(slot.job,return_exceptions=True)
        await asyncio.sleep(.08)
        await self.frame("yellow",self.at+.15);await self.native_state()
        async with asyncio.timeout(2):
            while self.states[-1]!="goal_paused":await asyncio.sleep(.01)
        self.assertIsNone(rt._c3_new_goal);self.assertFalse(rt._c3_suspended)
        self.assertEqual(self.s.tasks.get(prior["native_task_id"]).status,"queued")
        self.assertEqual(seed._c3_goal.state,"paused")
        self.assertEqual(len(self.physical()),1)

    async def test_already_explicitly_paused_can_park_for_temporary_result(self):
        self.desired=3;self.release_continuation=asyncio.Event()
        old=await self.start_c();prior=old["native_ref"]
        await asyncio.wait_for(self.continuation_started.wait(),2)
        seed=self.s._kouwen_active_c_seed
        await self.send(dict(seed._kouwen_exact_cancel[0],op="pause"))
        await asyncio.gather(self.s.job,return_exceptions=True)
        await asyncio.sleep(.08);await self.frame("yellow",self.at+.15);await self.native_state()
        async with asyncio.timeout(2):
            while self.states[-1]!="goal_paused":await asyncio.sleep(.01)
        h=await self.retain(prior,"suspend")
        await asyncio.sleep(.08);await self.frame("cyan",self.at+.15);await self.native_state()
        ready=await self.event("reobserve")
        self.release_continuation.set();self.desired=2
        new=await self.fresh(prior,h,ready)
        self.assertEqual(len(self.physical()),2)
        rt=self.s._direct_owner_runtime;self.assertEqual(len(rt._c3_suspended),1)
        self.assertEqual(self.s.tasks.get(prior["native_task_id"]).status,"queued")
        # The latest physical goal's actual ledger must remain sound to
        # restore older logical work, even if its display had said verified.
        rt._c2_last_transfer[3].action_ledger.incomplete=True
        await self.frame("red",self.at+.15);await self.native_state()
        count=len(self.posts)
        h,_=self.suspended_continue(prior,seed._c3_goal.goal_text,"a"*64,seq=4)
        await self.send(h);await self.event("unavailable")
        self.assertEqual(len(self.posts),count);self.assertEqual(len(self.physical()),2)
        self.assertEqual(len(rt._c3_suspended),1)
        # Actual owner teardown closes exact queued old identities only.
        rt.stop()
        self.assertFalse(rt._c3_suspended)
        self.assertEqual(self.s.tasks.get(prior["native_task_id"]).status,"done")
        self.assertEqual(rt._c2_last_transfer[1].task_id,new["native_ref"]["task_id"])

    async def test_new_voice_generation_retires_old_parked_stack_before_ordinary_A(self):
        prior,new,entry=await self._long_temporary_goal()
        rt=self.s._direct_owner_runtime;goal=entry.seed._c3_goal.goal_text
        # Reopen the same durable scope: ordinary A can immediately work;
        # old parked goal is ended, not silently resumed or replayed.
        self.fixture_voice_generation=2;self.first_wire_override=None
        await self.frame("cyan",self.at+.15);await self.native_state()
        a,tx=self.transaction(4,source="voice",allowed=frozenset(),final="synthetic ordinary question")
        _,r=await self.submit(a,tx);self.assertEqual(r["route"],"A")
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True))
        answer=await self.event("claimed");self.assertEqual(answer["route"],"A")
        self.assertFalse(rt._c3_suspended)
        self.assertEqual(self.s.tasks.get(prior["native_task_id"]).status,"done")
        self.assertEqual(rt._c2_last_transfer[1].task_id,new["native_ref"]["task_id"])
        count=len(self.posts)
        # Even a current-generation request with the retired exact old
        # opaque stack token cannot reanimate the old voice task.
        stale,_=self.suspended_continue(prior,goal,entry.token,seq=5)
        await self.send(stale);await self.event("unavailable")
        self.assertEqual(len(self.posts),count);self.assertEqual(len(self.physical()),10)

    async def test_rapid_new_temporary_supersedes_old_revision_using_same_park(self):
        from tests.test_c3_selected_goal import SelectedPause
        from computer_engine.runtime.active_c_handoff import handoffs
        self.desired=3;self.release_continuation=asyncio.Event()
        old=await self.start_c();prior=old["native_ref"]
        await asyncio.wait_for(self.continuation_started.wait(),2)
        seed=self.s._kouwen_active_c_seed;rt=self.s._direct_owner_runtime
        h1,tx=SelectedPause.followup(self,prior,relation="revise",final="synthetic obsolete revision")
        _,r=await self.submit(h1,tx)
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True,retained_final="a"*64))
        await self.event("deferred")
        key=(prior["profile_ref"],prior["task_id"]);worker=handoffs(self.s)[key].freeze_worker
        self.assertEqual(seed._c3_goal.state,"pause_pending");self.assertEqual(len(self.physical()),1)
        h2=await self.retain(prior,"suspend",seq=3,token="b"*64,goal="synthetic newer temporary goal")
        slot=rt._c3_new_goal
        self.assertIs(slot.prior_park_worker,worker)
        self.assertFalse(handoffs(self.s));self.assertEqual(len(self.physical()),1)
        await asyncio.sleep(.08);await self.frame("yellow",self.at+.15);await self.native_state()
        async with asyncio.timeout(2):
            while self.states[-1]!="goal_paused":await asyncio.sleep(.01)
        self.assertTrue(worker.done());self.assertTrue(seed.action_ledger.ready)
        await asyncio.sleep(.04);await self.frame("cyan",self.at+.15);await self.native_state()
        while True:
            ready=await self.event("reobserve")
            if ready["request_id"]==h2["request_id"]:break
            self.assertEqual(ready["status"],"unverified")
        self.assertEqual(ready["status"],"ready")
        self.assertEqual(len(self.physical()),1)
        self.states.clear();self.release_continuation=None;self.desired=2
        await self.frame("red",self.at+.15);await self.native_state()
        fresh,tx=self.new_goal(prior,seq=4,base=h2,token="b"*64,goal="synthetic newer temporary goal")
        _,r=await self.submit(fresh,tx);actual=await self.accept(fresh,tx,r);await self.finish()
        self.assertNotEqual(actual["native_ref"]["task_id"],prior["task_id"])
        self.assertEqual(len(self.physical()),2);self.assertEqual(len(rt._c3_suspended),1)
        self.assertEqual(self.s.tasks.get(prior["native_task_id"]).status,"queued")
        self.assertIs(rt._c3_suspended[-1].seed,seed)
