"""Exact original C3 deferred owner and fresh selected-goal planning payload.
Synthetic real native/DeepSeek MockTransport only. The original user final
is transmitted exactly once to the first-decision model; later planning uses
only the actual previously selected goal, with original private hashes intact.
"""
import asyncio,json
from dataclasses import replace
from . import test_c3_independent_goal_scheduler as independent
from . import test_c3_selected_goal as selected
from computer_engine.runtime.multi_target_route import TargetSet
from computer_engine.runtime.multi_target_wire import reserve_message,HostTargetTransaction

def first_payloads(obj):
    rows=[]
    for body in obj.posts:
        blocks=body["messages"][-1]["content"]
        if type(blocks) is not list:continue
        text=next((x["text"] for x in blocks if x.get("type")=="text"),"")
        try:v=json.loads(text)
        except ValueError:continue
        if type(v) is dict and "utterance" in v:rows.append(v["utterance"])
    return rows

class RetainedNewPayload(independent.IndependentGoal):
    async def test_new_goal_fresh_observe_sends_exact_selected_goal_not_original_final(self):
        self.desired=2;self.release_continuation=asyncio.Event()
        prior=(await self.start_c())["native_ref"]
        await asyncio.wait_for(self.continuation_started.wait(),2)
        old_job=self.s.job;h=await self.retain(prior,"replace")
        await asyncio.gather(old_job,return_exceptions=True)
        await asyncio.sleep(.08);await self.frame("yellow",self.at+.15);await self.native_state()
        async with asyncio.timeout(2):
            while self.states[-1]!="stopped":await asyncio.sleep(.01)
        await asyncio.sleep(.04);await self.frame("cyan",self.at+.15);await self.native_state()
        ready=await self.event("reobserve");self.desired=2;self.release_continuation=None
        await self.fresh(prior,h,ready)
        payload=first_payloads(self)
        self.assertEqual(payload.count("synthetic independent goal request"),1)
        self.assertEqual(payload.count("preserved strict independent goal"),1)

class RetainedRevisionPayload(selected.SelectedPause):
    def narrow(self,h,tx,relation="revise"):
        e=TargetSet(tx.envelope.request,(replace(tx.envelope.target("t1"),allowed=frozenset({("C",relation)})),))
        g=dict(h["direct_grant"],allowed=[["A",None],["C",relation]])
        h=reserve_message(e,request_seq=h["request_seq"],clock_ref=h["clock_ref"],direct=g)
        return h,HostTargetTransaction(e,h)
    async def test_same_task_revision_observes_exact_goal_no_raw_final_repost(self):
        self.desired=3;self.release_continuation=asyncio.Event()
        prior=(await self.start_c())["native_ref"];await asyncio.wait_for(self.continuation_started.wait(),2)
        old_job=self.s.job;raw="synthetic raw revision request";goal="exact model selected revised goal"
        h,tx=self.followup(prior,relation="revise",final=raw)
        self.first_wire_override=json.dumps(dict(v=2,route="C",target="t1",relation="revise",goal=goal,proposal=self.proposal))
        _,r=await self.submit(h,tx);await self.send(tx.accept(r,now_ns=0,current=lambda *_:True,retained_final="a"*64));await self.event("deferred")
        await asyncio.gather(old_job,return_exceptions=True)
        await asyncio.sleep(.10);await self.frame("yellow",self.at+.15);await self.native_state();self.assertEqual((await self.event("reobserve"))["status"],"ready")
        self.desired=2;self.release_continuation=None
        new,tx=self.followup(prior,seq=3,relation="revise",final=raw,utterance_id=h["utterance_id"]);new,tx=self.narrow(new,tx)
        self.first_wire_override=json.dumps(dict(v=2,route="C",target="t1",relation="revise",goal=goal,proposal=self.proposal))
        _,r=await self.submit(new,tx);await self.send(tx.accept(r,now_ns=0,current=lambda *_:True,retained_final="b"*64));claim=await self.event("claimed");await self.finish()
        self.assertEqual(claim["native_ref"]["task_id"],prior["task_id"]);self.assertEqual(claim["native_ref"]["revision"],prior["revision"]+1)
        self.assertEqual(first_payloads(self).count(raw),1);self.assertEqual(first_payloads(self).count(goal),1)
        self.assertEqual(len(self.physical()),2)

    async def test_retained_revision_cannot_change_preselected_goal_on_fresh_observation(self):
        self.desired=3;self.release_continuation=asyncio.Event()
        prior=(await self.start_c())["native_ref"];await asyncio.wait_for(self.continuation_started.wait(),2)
        old_job=self.s.job;raw="synthetic raw revision request";goal="exact selected goal"
        h,tx=self.followup(prior,relation="revise",final=raw)
        self.first_wire_override=json.dumps(dict(v=2,route="C",target="t1",relation="revise",goal=goal,proposal=self.proposal))
        _,r=await self.submit(h,tx);await self.send(tx.accept(r,now_ns=0,current=lambda *_:True,retained_final="a"*64));await self.event("deferred")
        await asyncio.gather(old_job,return_exceptions=True)
        await asyncio.sleep(.10);await self.frame("yellow",self.at+.15);await self.native_state();self.assertEqual((await self.event("reobserve"))["status"],"ready")
        new,tx=self.followup(prior,seq=3,relation="revise",final=raw,utterance_id=h["utterance_id"]);new,tx=self.narrow(new,tx)
        self.first_wire_override=json.dumps(dict(v=2,route="C",target="t1",relation="revise",goal="invented different goal",proposal=self.proposal))
        _,r=await self.submit(new,tx)
        self.assertNotEqual(r["status"],"completed");self.assertEqual(len(self.physical()),1)
        self.assertEqual(first_payloads(self).count(raw),1);self.assertEqual(first_payloads(self).count(goal),1)
