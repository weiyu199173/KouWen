"""Selected C3 source test. Actual original owner/Brain; synthetic local native/HTTP."""
import asyncio,os,unittest,json,time
from dataclasses import replace
from unittest.mock import patch
from tests import test_direct_c_multiaction_c2_trial as fixture
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.chained_trial import C3_TRIAL,C2_TRIAL,C3_POINTER_CAPABILITY,C3_WIRE_CAPABILITY,C3_POINTER_VERBS
from computer_engine.runtime.direct_owner_bootstrap import (DirectOwnerSelection,C3_ACTION_SLOT,C3_SECONDS_SLOT)

class SelectedGoal(unittest.IsolatedAsyncioTestCase):
    fixture_trial=C3_TRIAL
    fixture_witness_signature=fixture.C2Trial.fixture_witness_signature
    fixture_c2_state=True
    fixture_budget=20
    header=fixture.C2Trial.header;event=fixture.C2Trial.event;send=fixture.C2Trial.send
    transaction=fixture.C2Trial.transaction;submit=fixture.C2Trial.submit;accept=fixture.C2Trial.accept
    native_state=fixture.C2Trial.native_state
    def physical(self):
        return [c for c in self.commands if c["line"].split(" ",1)[0] in C3_POINTER_VERBS|{"type","press"}]
    start_c=fixture.C2Trial.start_c;seed=fixture.C2Trial.seed
    async def asyncSetUp(self):
        create=ComputerSession.create
        async def selected_create(owner,data):
            with patch.dict(os.environ,{C3_ACTION_SLOT:str(self.fixture_budget),C3_SECONDS_SLOT:"30"}):
                caps=list(data.get("capabilities",[]))
                if getattr(self,"fixture_pointer_capability",True):caps.append(C3_POINTER_CAPABILITY)
                if getattr(self,"fixture_wire_capability",True):caps.append(C3_WIRE_CAPABILITY)
                from computer_engine.runtime.c3_voice_control import C3_PAUSE_CAPABILITY
                if getattr(self,"fixture_pause_capability",True):caps.append(C3_PAUSE_CAPABILITY)
                from computer_engine.runtime.c3_suspended_goals import C3_SUSPEND_CAPABILITY
                if getattr(self,"fixture_suspend_capability",True):caps.append(C3_SUSPEND_CAPABILITY)
                from computer_engine.runtime.c3_voice_generation import C3_VOICE_GENERATION_CAPABILITY
                if getattr(self,"fixture_voice_generation_capability",True):caps.append(C3_VOICE_GENERATION_CAPABILITY)
                return await create(owner,dict(data,capabilities=caps))
        with patch.object(ComputerSession,"create",selected_create):
            await fixture.C2Trial.asyncSetUp(self)
        # Synthetic original native peer: explicitly attach checked pointer
        # evidence to its existing exact ACK, never production hardware.
        self.omit_pointer_receipt=False
        receive=self.s.receive;send=self.ws.send
        async def point_receipt(msg):
            if not isinstance(msg,bytes):
                m=json.loads(msg)
                if m.get("type")=="computer.command.results":
                    from freefall.commands import LineParser
                    for row in m["data"]["results"]:
                        wire=next((c for c in self.commands if c["cmd_id"]==row["cmd_id"]),None)
                        if wire and row.get("ok") is True and not self.omit_pointer_receipt:
                            p=LineParser(width=320,height=180,space="pixels")
                            parts=p.feed(wire["line"]+"\n")
                            if parts and parts[0].verb in C3_POINTER_VERBS:
                                cmd=parts[0];kind=cmd.verb;a=cmd.args
                                buttons=2 if kind=="double" else a["count"] if kind=="click" else 1 if kind=="drag" else 0
                                wheel=(abs(a["dx"])+abs(a["dy"]))//120 if kind=="scroll" else 0
                                row["observed"]={"kouwen_c3_pointer":dict(v=1,kind="double" if kind=="click" and buttons==2 else kind,
                                    motion_count=2 if kind=="drag" else 1,button_pairs=buttons,wheel_pairs=wheel,
                                    pointer_reached=True,release_known=True)}
                    msg=json.dumps(m)
            return await receive(msg)
        async def pointer_frame(raw):
            m=json.loads(raw)
            await send(raw)
            if m["type"]=="computer.commands":
                for cmd in m["data"]["cmds"]:
                    if cmd["line"].split(" ",1)[0] in ("move","double","drag"):
                        await self.frame("purple" if len(self.physical())%2 else "orange",self.at+.15)
        self.s.receive=point_receipt;self.ws.send=pointer_frame
        self.proposal="click 500 500"
        self.plans=["scroll 750 500 0 120" if n%2==0 else "click 750 500" for n in range(self.fixture_budget)]
        self.desired=17
    async def finish(self):
        await asyncio.wait_for(self.s.job,15)
        async with asyncio.timeout(1):
            while not self.states or self.states[-1] not in ("verified","unknown","retired_unknown","goal_paused","stopped"):
                await asyncio.sleep(.001)
    async def test_real_selected_c3_goal_exceeds_dormant_ceiling_without_extra_first_request(self):
        claim=await self.start_c();await self.finish()
        self.assertEqual(len(self.physical()),17)
        self.assertEqual(self.lanes,["first"]+["continue"]*17+["goal_check"])
        self.assertEqual(self.goal_check_count,1);self.assertEqual(self.verify_count,0)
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
        self.assertEqual(seed.action_ledger.verified_effect_count,0)
        self.assertTrue(all(a.observed_state is not None and a.effect is None for a in seed.action_ledger.actions))
        self.assertEqual(self.s.tasks.get(seed._native_id).status,"done")
        self.assertEqual(self.config.max_turns,4)
        self.assertNotIn("最多4动作",self.posts[0]["messages"][0]["content"])

    async def test_c3_native_pointer_profile_multiple_primitives(self):
        self.proposal="click 500 500 right"
        self.plans=["double 750 500","drag 200 350 700 650","scroll 750 500 120 240","move 650 450"]
        self.desired=5
        await self.start_c();await self.finish()
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual([c["line"].split()[0] for c in self.physical()],["click","double","drag","scroll","move"])
        self.assertEqual(len(self.physical()),5)
        self.assertEqual(self.lanes,["first"]+["continue"]*5+["goal_check"])
        self.assertEqual(self.goal_check_count,1);self.assertEqual(self.verify_count,0)
        self.assertTrue(self.seed().action_ledger.ready)

    async def test_c3_feedback_only_after_whole_goal_proof(self):
        self.desired=1;self.goal_feedback_candidate="synthetic exact result 96"
        receipts=[];original=self.ws.send
        async def collect(raw):
            event=json.loads(raw)
            if event["data"].get("op")=="computer_state":receipts.append(event["data"])
            return await original(raw)
        self.ws.send=collect
        await self.start_c();await self.finish()
        self.assertEqual(self.states,["running","verified"])
        self.assertNotIn("goal_feedback",receipts[0])
        self.assertEqual(receipts[-1]["goal_feedback"],self.goal_feedback_candidate)
        from computer_engine.runtime.multi_target_wire import valid_reply_wire
        self.assertTrue(valid_reply_wire(receipts[-1]))
        self.assertFalse(valid_reply_wire(dict(receipts[-1],status="unknown")))
        self.assertFalse(valid_reply_wire(dict(receipts[-1],goal_feedback="x"*513)))

    async def test_c3_missing_native_pointer_receipt_never_verifies(self):
        self.desired=1;self.omit_pointer_receipt=True
        await self.start_c();await self.finish()
        self.assertEqual(len(self.physical()),1)
        self.assertNotIn("verified",self.states)
        self.assertEqual(self.lanes,["first"])
        self.assertFalse(self.seed().action_ledger.ready)

    async def test_c3_observe_wait_real_fresh_frame_then_action_progress(self):
        self.desired=2
        progress=dict(source_cursor="source page one",destination_cursor="destination paragraph one",
                      verified_progress="first abstract extent observed")
        self.plans=[dict(v=1,kind="observe",progress=progress),dict(v=1,kind="wait",wait_ms=100),
                    "click 750 500"]
        frames=[]
        async def after_turn_frame():
            if self.plan_count>=2:return
            async def incoming():
                await asyncio.sleep(.18)
                await self.frame("blue" if self.plan_count==1 else "yellow",self.at+.15)
            frames.append(asyncio.create_task(incoming()))
        self.before_continuation=after_turn_frame
        await self.start_c();await self.finish()
        await asyncio.gather(*frames)
        self.assertEqual(len(self.physical()),2)
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual(self.lanes,["first","continue","continue","continue","continue","goal_check"])
        seed=self.seed()
        self.assertEqual(seed._c3_noninput_turn_count,3) # observe, wait, independent goal_check
        self.assertEqual(seed.action_ledger.input_count,2)
        self.assertEqual(seed._brain.cfg.max_turns,7)
        self.assertIn("destination paragraph one",self.posts[2]["messages"][0]["content"])

    async def test_c3_observe_no_fresh_frame_pauses_not_success(self):
        self.desired=2;self.plans=[dict(v=1,kind="observe"),"click 750 500"]
        await self.start_c();await self.finish()
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.states,["running","goal_paused"])
        self.assertEqual(self.lanes,["first","continue"])

class SelectedPause(SelectedGoal):
    fixture_budget=8
    test_real_selected_c3_goal_exceeds_dormant_ceiling_without_extra_first_request=None
    test_c3_native_pointer_profile_multiple_primitives=None
    test_c3_missing_native_pointer_receipt_never_verifies=None
    test_c3_observe_wait_real_fresh_frame_then_action_progress=None
    test_c3_observe_no_fresh_frame_pauses_not_success=None
    async def test_last_physical_credit_keeps_independent_read_only_goal_check(self):
        self.desired=self.fixture_budget
        claim=await self.start_c();await self.finish()
        seed=self.seed()
        self.assertEqual(len(self.physical()),self.fixture_budget)
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual(self.goal_check_count,1);self.assertEqual(self.verify_count,0)
        self.assertEqual(seed._c3_goal.final_reads,1)
        self.assertEqual(seed.action_ledger.input_count,self.fixture_budget)
        self.assertTrue(seed.action_ledger.ready)
        self.assertEqual(self.s.tasks.get(claim["native_ref"]["native_task_id"]).status,"done")

    async def test_final_read_only_unknown_three_times_pauses_without_extra_input(self):
        self.desired=self.fixture_budget;self.goal_unknown=True
        await self.start_c();await self.finish()
        seed=self.seed()
        self.assertEqual(len(self.physical()),self.fixture_budget)
        self.assertEqual(self.states,["running","goal_paused"])
        self.assertEqual(self.goal_check_count,3);self.assertEqual(self.verify_count,0)
        self.assertEqual(seed._c3_goal.final_reads,3)
        self.assertEqual(seed._c3_goal.reason,"resource_action_budget")
        self.assertTrue(seed.action_ledger.ready)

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
                       prior_c=prior,target_signature=self.fixture_witness_signature,
                       c3_voice_generation=getattr(self,"fixture_voice_generation",1) if source=="voice" else None)
        h=reserve_message(env,request_seq=seq,clock_ref=CLOCK,direct=g)
        old=self.s._direct_owner_runtime._c2_last_transfer
        goal=old[3]._c3_goal.goal_text if relation=="continue" and old is not None else final
        self.first_wire_override=json.dumps(dict(v=2,route="C",target="t1",relation=relation,goal=goal,proposal=self.proposal))
        return h,HostTargetTransaction(env,h)

    async def test_model_pause_disposition_has_no_native_execution_grant(self):
        self.desired=3;self.release_continuation=asyncio.Event()
        initial=await self.start_c()
        await asyncio.wait_for(self.continuation_started.wait(),2)
        prior=initial["native_ref"]
        h,tx=self.followup(prior,final="合成自然语气，不是固定口令")
        self.first_wire_override='{"v":2,"route":"A","disposition":"pause"}\n收到'
        _,r=await self.submit(h,tx)
        self.assertEqual((r["route"],r["disposition"]),("A","pause"))
        self.assertNotIn("target_alias",r)
        msg=tx.accept(r,now_ns=0,current=lambda *_:True)
        self.assertIsNotNone(msg)
        self.assertIsNone(msg["direct_accept"]["relation"])
        await self.send(msg)
        claimed=await self.event("claimed")
        fact=tx.claim(claimed,now_ns=0,current=lambda *_:True)
        self.assertEqual(fact.disposition,"pause")
        self.assertIsNone(fact.execution)
        # A model proposal alone cannot stop/launch a physical task.
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.s._kouwen_active_c_seed._c3_goal.state,"running")
        self.release_continuation.set()
        await self.finish()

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
        # A stale logical target can reach the cloud, but an explicitly
        # stopped original native revision cannot be physically resurrected.
        h,tx=self.followup(prior)
        _,r=await self.submit(h,tx)
        self.assertEqual(r["route"],"C")
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True,retained_final="a"*64))
        self.assertTrue((await self.event("retired"))["local_only"])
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
        self.assertEqual(new._c3_goal.earlier_verified,0) # no per-action semantic success claims
        self.assertEqual(new._c3_goal.prior_context,"previous authorized synthetic goal")
        self.assertEqual(len(self.s.tasks.list()),1)
        self.assertEqual(self.lanes.count("first"),2)
        self.assertEqual(self.lanes.count("verify"),0)
        self.assertEqual(self.lanes.count("goal_check"),1)

    async def test_active_revision_requires_real_release_fresh_same_final_and_no_replay(self):
        from computer_engine.runtime.native_handoff_wire import KIND
        from computer_engine.runtime.active_c_handoff import handoffs
        self.s.capabilities.add(KIND) # legacy native freeze available, but selected C3 never uses it
        self.desired=3;self.release_continuation=asyncio.Event()
        native_freezes=[];send=self.ws.send
        async def peer(raw):
            m=json.loads(raw)
            if m["type"]==KIND:native_freezes.append(m["data"])
            return await send(raw)
        self.ws.send=peer
        claim=await self.start_c();prior=claim["native_ref"]
        await asyncio.wait_for(self.continuation_started.wait(),2)
        old=self.s._kouwen_active_c_seed;old_job=self.s.job
        h,tx=self.followup(prior,relation="revise",final="synthetic revised goal")
        _,r=await self.submit(h,tx)
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True,retained_final="a"*64))
        deferred=await self.event("deferred");self.assertTrue(deferred["local_only"])
        await asyncio.gather(old_job,return_exceptions=True)
        self.assertTrue(old_job.done());self.assertEqual(len(self.physical()),1)
        self.assertNotIn("goal_paused",self.states)
        self.assertFalse(native_freezes)
        await asyncio.sleep(.08);await self.frame("yellow",self.at+.15);await self.native_state()
        ready=await self.event("reobserve");self.assertEqual(ready["status"],"ready")
        self.assertEqual(old._c3_goal.state,"paused")
        self.assertEqual(self.s.tasks.get(prior["native_task_id"]).status,"queued")
        self.assertEqual(len(self.physical()),1)
        self.states.clear();self.desired=2;self.release_continuation=None;self.proposal="click 750 500"
        fresh,tx=self.followup(prior,seq=3,relation="revise",final="synthetic revised goal",utterance_id=h["utterance_id"])
        _,r=await self.submit(fresh,tx)
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True,retained_final="b"*64))
        actual=await self.event("claimed");self.assertIsNotNone(tx.claim(actual,now_ns=0,current=lambda *_:True))
        await self.finish()
        self.assertEqual(actual["native_ref"]["revision"],2)
        self.assertEqual(actual["native_ref"]["native_task_id"],prior["native_task_id"])
        self.assertFalse(native_freezes)
        self.assertEqual([c["line"] for c in self.physical()],["click 160 90 left","click 240 90 left"])
        self.assertEqual(self.states,["running","verified"]);self.assertFalse(handoffs(self.s))

    async def test_fast_two_revisions_one_actual_park_and_A_remains_independent(self):
        from computer_engine.runtime.active_c_handoff import handoffs
        from computer_engine.runtime.multi_target_wire import cancel_message
        self.desired=3;self.release_continuation=asyncio.Event()
        old=await self.start_c();prior=old["native_ref"]
        await asyncio.wait_for(self.continuation_started.wait(),2)
        seed=self.s._kouwen_active_c_seed
        h1,tx=self.followup(prior,relation="revise",final="synthetic first revision")
        res1,r=await self.submit(h1,tx)
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True,retained_final="a"*64))
        await self.event("deferred")
        key=(prior["profile_ref"],prior["task_id"]);park=handoffs(self.s)[key];worker=park.freeze_worker
        self.assertEqual(seed._c3_goal.state,"pause_pending")
        # Ordinary A with the exact old native t1 *still advertised* while
        # physical park has no fresh release state must not be rejected.
        q,tx=self.followup(prior,seq=3,relation="continue",final="synthetic ordinary question")
        self.first_wire_override='{"v":2,"route":"A","disposition":"ready"}\nsynthetic answer'
        _,r=await self.submit(q,tx);self.assertEqual(r["route"],"A")
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True))
        self.assertEqual((await self.event("claimed"))["route"],"A")
        self.assertEqual(len(self.physical()),1);self.assertIs(handoffs(self.s)[key].freeze_worker,worker)
        h2,tx=self.followup(prior,seq=4,relation="revise",final="synthetic latest final")
        _,r=await self.submit(h2,tx)
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True,retained_final="b"*64))
        await self.event("deferred")
        self.assertIs(handoffs(self.s)[key],park);self.assertIs(park.freeze_worker,worker)
        self.assertEqual(park.latest_request_id,h2["request_id"])
        await self.send(cancel_message(h1,res1));self.assertIs(handoffs(self.s)[key],park)
        self.assertNotIn("goal_paused",self.states)
        await asyncio.sleep(.08);await self.frame("yellow",self.at+.15);await self.native_state()
        while True:
            ready=await self.event("reobserve")
            if ready["request_id"]==h2["request_id"]:break
            self.assertEqual(ready["status"],"unverified")
        self.assertEqual(ready["status"],"ready")
        self.assertEqual(len(self.physical()),1)
        self.states.clear();self.desired=2;self.release_continuation=None
        await self.frame("cyan",self.at+.15);await self.native_state()
        h3,tx=self.followup(prior,seq=5,relation="revise",final="synthetic latest final",utterance_id=h2["utterance_id"])
        _,r=await self.submit(h3,tx)
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True,retained_final="b"*64))
        actual=await self.event("claimed");self.assertIsNotNone(tx.claim(actual,now_ns=0,current=lambda *_:True))
        await self.finish()
        self.assertEqual(actual["native_ref"]["native_task_id"],prior["native_task_id"])
        self.assertEqual(actual["native_ref"]["revision"],2)
        self.assertEqual(self.seed()._c3_goal.goal_text,"synthetic latest final")
        self.assertFalse(handoffs(self.s));self.assertEqual(len(self.physical()),2)
        self.assertEqual(self.states,["running","verified"])

    async def test_pending_revision_cancel_mute_then_reopen_fresh_same_scope(self):
        from computer_engine.runtime.active_c_handoff import handoffs
        from computer_engine.runtime.multi_target_wire import cancel_message
        self.desired=3;self.release_continuation=asyncio.Event()
        old=await self.start_c();prior=old["native_ref"]
        await asyncio.wait_for(self.continuation_started.wait(),2)
        seed=self.s._kouwen_active_c_seed
        h,tx=self.followup(prior,relation="revise",final="synthetic revised goal")
        reserved,r=await self.submit(h,tx)
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True,retained_final="a"*64))
        await self.event("deferred")
        # Actual Host mute sends BOTH exact retained correction and old
        # foreground cancellation. No native freeze is kept.
        await self.send(cancel_message(h,reserved))
        await self.send(dict(seed._kouwen_exact_cancel[0]))
        async with asyncio.timeout(2):
            while self.states[-1]!="stopped":await asyncio.sleep(.01)
        self.assertFalse(handoffs(self.s));self.assertEqual(self.s.tasks.get(prior["native_task_id"]).status,"done")
        self.fixture_voice_generation=2;self.states.clear();self.desired=2;self.release_continuation=None;self.first_wire_override=None
        await self.frame("cyan",self.at+.15);await self.native_state()
        h,tx=self.transaction(3,source="voice",final="synthetic new goal after mic reopen")
        _,r=await self.submit(h,tx);fresh=await self.accept(h,tx,r);await self.finish()
        self.assertNotEqual(fresh["native_ref"]["task_id"],prior["task_id"])
        self.assertEqual(len(self.physical()),2);self.assertEqual(self.states,["running","verified"])
        # Stale old-generation request cannot use the same durable scope.
        self.fixture_voice_generation=1
        old_wire,_=self.transaction(4,source="voice")
        count=len(self.posts);await self.send(old_wire);await self.event("unavailable")
        self.assertEqual(len(self.posts),count)

    async def test_new_voice_generation_fences_old_retained_revision_even_without_late_host_cancel(self):
        from computer_engine.runtime.active_c_handoff import handoffs
        self.desired=3;self.release_continuation=asyncio.Event()
        old=await self.start_c();prior=old["native_ref"]
        await asyncio.wait_for(self.continuation_started.wait(),2)
        h,tx=self.followup(prior,relation="revise",final="synthetic stale revision")
        _,r=await self.submit(h,tx)
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True,retained_final="a"*64))
        await self.event("deferred")
        self.assertTrue(handoffs(self.s))
        # Host old cancel intentionally delayed. A-only actual first grant
        # of a different verified mic activation advances native fence.
        self.fixture_voice_generation=2;self.first_wire_override=None
        await self.frame("yellow",self.at+.15);await self.native_state()
        a,tx=self.transaction(3,source="voice",allowed=frozenset(),final="synthetic ordinary question")
        _,r=await self.submit(a,tx);self.assertEqual(r["route"],"A")
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True))
        answer=await self.event("claimed");self.assertEqual(answer["route"],"A")
        async with asyncio.timeout(2):
            while self.states[-1]!="stopped":await asyncio.sleep(.01)
        self.assertFalse(handoffs(self.s));self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.s.tasks.get(prior["native_task_id"]).status,"done")
        self.fixture_voice_generation=1
        stale,_=self.followup(prior,seq=4,relation="revise",final="synthetic stale revision",utterance_id=h["utterance_id"])
        count=len(self.posts);await self.send(stale);await self.event("unavailable");self.assertEqual(len(self.posts),count)
        self.fixture_voice_generation=2;self.states.clear();self.desired=2;self.release_continuation=None;self.first_wire_override=None
        await self.frame("cyan",self.at+.15);await self.native_state()
        fresh,tx=self.transaction(5,source="voice",final="synthetic fresh independent task")
        _,r=await self.submit(fresh,tx);actual=await self.accept(fresh,tx,r);await self.finish()
        self.assertNotEqual(actual["native_ref"]["task_id"],prior["task_id"])
        self.assertEqual(self.states,["running","verified"]);self.assertEqual(len(self.physical()),2)

    async def test_speech_hint_is_exact_temporary_fence_for_current_voice_goal_only(self):
        self.desired=3;self.release_continuation=asyncio.Event()
        await self.start_c();await asyncio.wait_for(self.continuation_started.wait(),2)
        rt=self.s._direct_owner_runtime;seed=self.s._kouwen_active_c_seed
        d=dict(owner_generation=rt.selection.generation,scope_revision=rt.scope_epoch,generation=1,ordinal=23,active=True)
        self.assertTrue(rt.connection_hint(d));self.assertTrue(rt.speech_hold_active(seed))
        self.assertFalse(rt.connection_hint(dict(d,ordinal=22,active=False)))
        self.assertTrue(rt.speech_hold_active(seed))
        waiter=asyncio.create_task(rt.wait_speech_release(seed))
        await asyncio.sleep(.02);self.assertFalse(waiter.done())
        self.assertTrue(rt.connection_hint(dict(d,active=False)))
        self.assertTrue(await asyncio.wait_for(waiter,1));self.assertFalse(rt.speech_hold_active(seed))
        self.assertEqual(seed._c3_goal.state,"running");self.assertEqual(len(self.physical()),1)
        self.release_continuation.set();self.desired=1
        await self.finish();self.assertEqual(self.states,["running","verified"])

    async def test_user_voice_pause_real_job_then_continue_same_task(self):
        self.desired=3;self.release_continuation=asyncio.Event()
        old=await self.start_c()
        await asyncio.wait_for(self.continuation_started.wait(),2)
        seed=self.s._kouwen_active_c_seed;task=old["native_ref"]
        exact=dict(seed._kouwen_exact_cancel[0],op="pause")
        # Wrong nonce cannot park or touch this actual original job.
        await self.send(dict(exact,nonce="b"*64))
        self.assertEqual(seed._c3_goal.state,"running")
        await self.send(exact)
        self.assertEqual(seed._c3_goal.state,"pause_pending")
        await asyncio.gather(self.s.job,return_exceptions=True)
        # Positive real simulated native state and a new retained frame,
        # not merely job.done, prove the park.
        self.assertNotIn("goal_paused",self.states)
        await asyncio.sleep(.08)
        await self.frame("yellow",self.at+.15);await self.native_state()
        async with asyncio.timeout(2):
            while self.states[-1]!="goal_paused":await asyncio.sleep(.01)
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.s.tasks.get(task["native_task_id"]).status,"queued")
        self.assertTrue(seed.action_ledger.ready)
        self.assertEqual(seed._c3_goal.state,"paused")
        self.release_continuation=None;self.states.clear();self.desired=2
        await self.frame("cyan",self.at+.15);await self.native_state()
        h,tx=self.followup(task,final="继续")
        self.first_wire_override=json.dumps(dict(v=2,route="C",target="t1",relation="continue",goal=seed._c3_goal.goal_text,proposal="click 750 500"))
        _,r=await self.submit(h,tx);self.assertEqual(r["route"],"C")
        new=await self.accept(h,tx,r);await self.finish()
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual(len(self.physical()),2)
        self.assertEqual(new["native_ref"]["native_task_id"],task["native_task_id"])
        self.assertEqual(new["native_ref"]["task_id"],task["task_id"])
        self.assertEqual(new["native_ref"]["revision"],2)
        self.assertEqual(self.seed()._c3_goal.earlier_observed,1)
        self.assertEqual(self.seed()._c3_goal.earlier_verified,0)

    async def test_user_pause_during_an_inflight_command_requires_exact_late_ack(self):
        receive=self.s.receive;held=[];posted=asyncio.Event()
        async def retain_first_actual_reply(msg):
            if not isinstance(msg,bytes):
                m=json.loads(msg)
                if m.get("type")=="computer.command.results" and not held:
                    held.append(msg);posted.set();return
            return await receive(msg)
        self.s.receive=retain_first_actual_reply
        self.desired=3
        old=await self.start_c()
        await asyncio.wait_for(posted.wait(),2)
        seed=self.s._kouwen_active_c_seed
        self.assertFalse(seed.action_ledger.ready)
        await self.send(dict(seed._kouwen_exact_cancel[0],op="pause"))
        await asyncio.gather(self.s.job,return_exceptions=True)
        await asyncio.sleep(.08)
        await self.frame("yellow",self.at+.15);await self.native_state()
        self.assertNotIn("goal_paused",self.states)
        # Original correlated command result arriving after the cancelled
        # await must still reach the same old exact command ledger.
        await receive(held[0])
        await self.frame("cyan",self.at+.15);await self.native_state()
        async with asyncio.timeout(2):
            while self.states[-1]!="goal_paused":await asyncio.sleep(.01)
        self.assertEqual(len(self.physical()),1)
        self.assertTrue(seed.action_ledger.ready)
        self.assertEqual(seed.action_ledger.verified_effect_count,0)
        self.assertEqual(seed.action_ledger.actions[0].observed_state.frame_seq,self.seq)
        self.assertEqual(self.s.tasks.get(old["native_ref"]["native_task_id"]).status,"queued")

    async def test_user_voice_pause_requires_actual_new_state_then_end(self):
        self.desired=3;self.release_continuation=asyncio.Event()
        old=await self.start_c();await asyncio.wait_for(self.continuation_started.wait(),2)
        seed=self.s._kouwen_active_c_seed
        await self.send(dict(seed._kouwen_exact_cancel[0],op="pause"))
        await asyncio.gather(self.s.job,return_exceptions=True)
        await asyncio.sleep(.08)
        await self.frame("yellow",self.at+.15) # deliberately no fresh native held report
        self.assertNotIn("goal_paused",self.states)
        await self.send(dict(seed._kouwen_exact_cancel[0]))
        async with asyncio.timeout(2):
            while self.states[-1]!="stopped":await asyncio.sleep(.01)
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.s.tasks.get(old["native_ref"]["native_task_id"]).status,"done")
        self.assertEqual(seed._c3_goal.state,"stopped")

class MissingPointerCapability(SelectedGoal):
    test_c3_feedback_only_after_whole_goal_proof=None
    fixture_pointer_capability=False
    test_real_selected_c3_goal_exceeds_dormant_ceiling_without_extra_first_request=None
    test_c3_native_pointer_profile_multiple_primitives=None
    test_c3_missing_native_pointer_receipt_never_verifies=None
    test_c3_observe_wait_real_fresh_frame_then_action_progress=None
    test_c3_observe_no_fresh_frame_pauses_not_success=None
    async def test_c3_without_pointer_capability_never_enters_C_route(self):
        h,_=self.transaction()
        await self.send(h);await self.event("unavailable")
        self.assertFalse(self.physical());self.assertEqual(self.lanes,[])

class MissingWireCapability(MissingPointerCapability):
    fixture_pointer_capability=True
    fixture_wire_capability=False
    test_c3_without_pointer_capability_never_enters_C_route=None
    async def test_old_native_wire_is_rejected_before_any_first_model_or_input(self):
        self.assertIn(C3_POINTER_CAPABILITY,self.s.capabilities)
        self.assertNotIn(C3_WIRE_CAPABILITY,self.s.capabilities)
        self.assertTrue(self.s._direct_owner_runtime.live())
        h,_=self.transaction()
        await self.send(h);await self.event("unavailable")
        self.assertFalse(self.physical());self.assertEqual(self.lanes,[])

class MissingSuspendCapability(MissingPointerCapability):
    fixture_pointer_capability=True
    fixture_suspend_capability=False
    test_c3_without_pointer_capability_never_enters_C_route=None

    async def test_old_native_without_suspend_capability_fails_before_model_and_input(self):
        h,_=self.transaction()
        await self.send(h);await self.event("unavailable")
        self.assertFalse(self.posts)
        self.assertFalse(self.physical())
        self.assertFalse(self.s.tasks.list())

class PointerContract(unittest.TestCase):
    def test_parser_exact_bounds_and_receipt_not_old_profile(self):
        from freefall.types import Frame
        from computer_engine.runtime.chained_trial import parse_c3_line,parse_c2_line,c3_pointer_receipt_matches
        from freefall.commands import LineParser
        # Parser only needs actual frame width/height; no image/media is read.
        from types import SimpleNamespace
        frame=SimpleNamespace(width=320,height=180)
        for line in ("move 500 500","click 500 500 right","click 500 500 middle","click 500 500 left x2",
                     "double 500 500","drag 200 300 800 700","scroll 500 500 -120 360"):
            with self.subTest(line=line):
                self.assertIsNotNone(parse_c3_line(line,frame,"norm1000",first=True))
                self.assertIsNone(parse_c2_line(line,frame,"norm1000",first=True))
        for line in ("click 500 500 right x2","click 500 500 left x3","drag 200 300 200 300",
                     "scroll 500 500 0 0","scroll 500 500 120 480","scroll 500 500 60 120",
                     "hold mouse left","press ctrl+l","open Browser","click 500 500\nmove 500 500"):
            with self.subTest(line=line):self.assertIsNone(parse_c3_line(line,frame,"norm1000"))
        cmd=parse_c3_line("click 500 500 left x2",frame,"norm1000")
        row=dict(v=1,kind="double",motion_count=1,button_pairs=2,wheel_pairs=0,pointer_reached=True,release_known=True)
        self.assertTrue(c3_pointer_receipt_matches(cmd,{"observed":{"kouwen_c3_pointer":row}}))
        for wrong in (dict(row,kind="click"),dict(row,button_pairs=1),dict(row,motion_count=True),
                      dict(row,pointer_reached=False),dict(row,release_known=False)):
            self.assertFalse(c3_pointer_receipt_matches(cmd,{"observed":{"kouwen_c3_pointer":wrong}}))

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

