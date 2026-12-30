"""Original native owner parses and verifies the fresh retained-goal plan.

MockTransport and original selected C3 synthetic native fixture only.
"""
import json,unittest
from . import test_c3_selected_goal as fixture
from computer_engine.runtime.multi_target_wire import reserve_message,HostTargetTransaction

class IntentVisualPlan(fixture.SelectedGoal):
    def intent_transaction(self,seq=1):
        h,tx=self.transaction(seq,source="voice",final="retained independent goal")
        grant=dict(h["direct_grant"],c3_intent_plan="new")
        h=reserve_message(tx.envelope,request_seq=seq,clock_ref=h["clock_ref"],direct=grant)
        return h,HostTargetTransaction(tx.envelope,h)
    async def test_fresh_visual_plan_exact_goal_and_actual_native_readback(self):
        self.desired=1;h,tx=self.intent_transaction()
        _,r=await self.submit(h,tx)
        self.assertEqual((r["route"],r["relation"],r["goal"]),("C","new","retained independent goal"))
        self.assertEqual(len(self.posts),1);self.assertFalse(self.physical())
        self.assertIn("云端此前已在临时无画面时",self.posts[0]["messages"][0]["content"])
        await self.accept(h,tx,r);await self.finish()
        self.assertEqual(len(self.physical()),1);self.assertEqual(self.states,["running","verified"])
    async def test_fresh_visual_plan_reject_changed_goal_before_physical_claim(self):
        self.first_wire_override=json.dumps(dict(v=2,route="C",target="new",relation="new",goal="changed goal",proposal="click 500 500"))
        h,tx=self.intent_transaction();_,r=await self.submit(h,tx)
        self.assertNotEqual(r["status"],"completed");self.assertFalse(self.physical());self.assertEqual(len(self.posts),1)

    async def test_initial_missing_native_state_recovers_same_goal_after_real_report(self):
        from dataclasses import replace
        from computer_engine.runtime.multi_target_route import TargetSet
        # Real original owner, complete first C received, but no positive
        # held observation yet (the affected native startup regression).
        self.s.state={};self.s.state_t=0.;self.desired=1
        h,tx=self.transaction(1,source="voice",final="retained independent goal")
        _,r=await self.submit(h,tx);self.assertEqual(r["route"],"C")
        await self.send(tx.accept(r,now_ns=0,current=lambda *_:True))
        self.assertTrue((await self.event("retired"))["local_only"])
        self.assertEqual(len(self.posts),1);self.assertFalse(self.physical())
        self.assertIsNone(self.s._direct_owner_runtime._c2_last_transfer)
        # Same sealed goal/utterance/task; each fresh planning reservation
        # has new request identity, never replay the original POST.
        def retained(seq):
            h2,tx2=self.intent_transaction(seq)
            b=replace(tx.envelope.request,request_id=tx2.envelope.request.request_id,
                      deadline_ns=tx2.envelope.request.deadline_ns)
            env=TargetSet(b,tx.envelope.targets)
            h2=reserve_message(env,request_seq=seq,clock_ref=h2["clock_ref"],direct=h2["direct_grant"])
            return h2,HostTargetTransaction(env,h2)
        p,_=retained(2);await self.send(p);await self.event("unavailable")
        self.assertEqual(len(self.posts),1);self.assertFalse(self.physical())
        # Original actual native protocol producer publishes positive held
        # (synthetic endpoint in this test, not an app-side fabricated state).
        await self.native_state()
        p,ptx=retained(3);_,r=await self.submit(p,ptx)
        self.assertEqual((r["route"],r["relation"],r["goal"]),("C","new","retained independent goal"))
        self.assertEqual(len(self.posts),2);self.assertFalse(self.physical())
        await self.accept(p,ptx,r);await self.finish()
        self.assertEqual(len(self.physical()),1);self.assertEqual(self.states,["running","verified"])
