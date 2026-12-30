"""Original selected native owner. Real strict synthetic ACKs/frames + model.

The original model C is retired without any new input; tagged local planning
probes do not POST until actual release/current-frame proof. The new physical
plan executes the same retained logical target, not the rejected proposal.
"""
import asyncio,json,time
from dataclasses import replace
from . import test_c3_physical_release as fixture
from . import test_c3_selected_goal as selected_fixture
from computer_engine.runtime.multi_target_route import TargetSet,ExecutionTarget
from computer_engine.runtime.multi_target_wire import reserve_message,HostTargetTransaction

class RetainedRelease(fixture.PhysicalRecovery):
    followup=selected_fixture.SelectedPause.followup
    async def retired(self,h,tx,*,token=None):
        _,r=await self.submit(h,tx)
        self.assertEqual(r["route"],"C")
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True,**({"retained_final":token} if token else {})))
        self.assertTrue((await self.event("retired"))["local_only"])
        return r
    def tagged(self,base,tx,seq,goal,relation="new"):
        h,x=self.transaction(seq,source="voice",final=goal)
        old=tx.envelope.request;b=replace(x.envelope.request,task_id=old.task_id if relation=="new" else x.envelope.request.task_id,utterance_id=old.utterance_id)
        if relation=="new":
            env=TargetSet(b,(ExecutionTarget("new",b.task_id,1,frozenset({("C","new")})),));g=dict(h["direct_grant"],c3_intent_plan="new")
        else:
            target=tx.envelope.target("t1")
            env=TargetSet(b,(replace(target,allowed=frozenset({("C",relation)})),));g=dict(base["direct_grant"],allowed=[["A",None],["C",relation]],c3_intent_plan=relation)
        h=reserve_message(env,request_seq=seq,clock_ref=h["clock_ref"],direct=g)
        return h,HostTargetTransaction(env,h)
    async def wait_release(self):
        rt=self.s._direct_owner_runtime;probe=rt._c3_intent_probe
        self.assertIsNotNone(probe);return await asyncio.wait_for(asyncio.shield(probe.physical_release.worker),3)
    async def test_rejected_visual_new_retained_waits_for_actual_fixed_release_no_duplicate_post(self):
        prior,seed=await self._lose_original_ack()
        await self.frame("cyan",self.at+.15);await self.native_state()
        h,tx=self.transaction(2,source="voice",final="first user final")
        self.first_wire_override=json.dumps(dict(v=2,route="C",target="new",relation="new",goal="retained model goal",proposal=self.proposal))
        r=await self.retired(h,tx);before=len(self.posts)
        p1,x1=self.tagged(h,tx,3,r["goal"])
        await self.send(p1);self.assertEqual((await self.event("unavailable"))["op"],"unavailable")
        self.assertEqual(len(self.posts),before);self.assertTrue(await self.wait_release())
        self.assertEqual(len(self.cleanup),1);self.assertEqual(len(self.physical()),1);self.assertIsNone(seed.action_ledger.actions[0].native_ok)
        await self.frame("red",self.at+.15);await self.native_state()
        p2,x2=self.tagged(h,tx,4,r["goal"]);_,new=await self.submit(p2,x2)
        self.desired=2;claim=await self.accept(p2,x2,new);await self.finish()
        self.assertEqual(claim["native_ref"]["task_id"],tx.envelope.request.task_id)
        self.assertNotEqual(claim["native_ref"]["native_task_id"],prior["native_task_id"])
        self.assertEqual(len(self.physical()),2);self.assertIsNone(seed.action_ledger.actions[0].native_ok)
        self.assertEqual(self.states[-1],"verified")
    async def test_release_rejected_waits_without_repeating_post_or_cleanup_and_A_still_runs(self):
        prior,seed=await self._lose_original_ack();self.cleanup_mode="rejected"
        await self.frame("cyan",self.at+.15);await self.native_state()
        h,tx=self.transaction(2,source="voice",final="first user final");r=await self.retired(h,tx)
        before=len(self.posts);p,x=self.tagged(h,tx,3,r["goal"])
        await self.send(p);await self.event("unavailable");self.assertFalse(await self.wait_release())
        for seq in (4,5):
            await self.frame("yellow",self.at+.15);await self.native_state();p,x=self.tagged(h,tx,seq,r["goal"])
            await self.send(p);await self.event("unavailable")
        self.assertEqual(len(self.posts),before);self.assertEqual(len(self.cleanup),1);self.assertEqual(len(self.physical()),1)
        self.first_wire_override='{"v":2,"route":"A","disposition":"ready"}\nordinary answer'
        h,x=self.transaction(6,source="voice",allowed=frozenset(),final="synthetic ordinary question");_,r=await self.submit(h,x)
        self.assertEqual(r["route"],"A");self.assertEqual(len(self.posts),before+1)
        await self.send(x.accept(r,now_ns=0,current=lambda *_:True));self.assertEqual((await self.event("claimed"))["route"],"A")
    async def test_same_logical_continue_after_fixed_actual_release_does_not_forge_lost_ack(self):
        prior,seed=await self._lose_original_ack()
        await self.frame("cyan",self.at+.15);await self.native_state()
        h,tx=self.followup(prior,seq=2,relation="continue");r=await self.retired(h,tx,token="e"*64)
        before=len(self.posts);p,x=self.tagged(h,tx,3,r["goal"],relation="continue")
        await self.send(p);await self.event("unavailable");self.assertEqual(len(self.posts),before)
        self.assertTrue(await self.wait_release());await self.frame("red",self.at+.15);await self.native_state()
        p,x=self.tagged(h,tx,4,r["goal"],relation="continue");_,new=await self.submit(p,x)
        self.desired=2;await self.send(x.accept(new,now_ns=0,current=lambda *_:True,retained_final="f"*64))
        claim=await self.event("claimed");await self.finish()
        self.assertEqual(claim["native_ref"]["task_id"],prior["task_id"])
        self.assertEqual(claim["native_ref"]["native_task_id"],prior["native_task_id"])
        self.assertEqual(claim["native_ref"]["revision"],prior["revision"]+1)
        self.assertEqual(len(self.physical()),2);self.assertEqual(len(self.cleanup),1)
        self.assertEqual(seed._c3_terminal_status,"unknown");self.assertIsNone(seed.action_ledger.actions[0].native_ok)
