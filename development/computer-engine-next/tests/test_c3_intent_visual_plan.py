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
