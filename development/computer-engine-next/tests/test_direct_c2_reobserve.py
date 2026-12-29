"""Actual staged C2 Brain/owner one new after-frame, synthetic HTTP/OS only."""
import asyncio,json
from collections import Counter
import unittest
from unittest.mock import patch

import httpx
from freefall.providers import _http
from computer_engine.runtime.direct_first_provider import BASE_URL
from computer_engine.runtime.direct_action_effect import EFFECT_NAME,UNKNOWN,VERIFIED
from tests.test_direct_c_original_scheduler import sse
from tests import test_direct_c_multiaction_c2_trial as fixture


class C2Reobserve(unittest.IsolatedAsyncioTestCase):
    # Reuse only the genuine original C2 owner/IPC/geometry fixture, not
    # its test methods or its simpler one-verifier-per-action HTTP mock.
    fixture_witness_signature=fixture.C2Trial.fixture_witness_signature
    fixture_trial=fixture.C2Trial.fixture_trial
    fixture_c2_state=fixture.C2Trial.fixture_c2_state # actual post-command state before ACK
    header=fixture.C2Trial.header;event=fixture.C2Trial.event;send=fixture.C2Trial.send
    transaction=fixture.C2Trial.transaction;submit=fixture.C2Trial.submit;accept=fixture.C2Trial.accept
    physical=fixture.C2Trial.physical;start_c=fixture.C2Trial.start_c;seed=fixture.C2Trial.seed
    finish=fixture.C2Trial.finish
    native_state=fixture.C2Trial.native_state # same authenticated native state fixture

    async def asyncSetUp(self):
        await fixture.C2Trial.asyncSetUp(self)
        self.mode="recover";self.attempts=Counter();self.reobserving=asyncio.Event();self.release=asyncio.Event()
        async def http(req):
            self.assertEqual(str(req.url),BASE_URL+"/chat/completions")
            body=json.loads(await req.aread());self.posts.append(body)
            content=body["messages"][-1]["content"]
            payload=next(x["text"] for x in content if x["type"]=="text")
            pics=[x for x in content if x["type"]=="image_url"]
            try:data=json.loads(payload)
            except ValueError:data=None
            if isinstance(data,dict) and "utterance" in data:
                self.lanes.append("first");self.assertEqual(len(pics),1)
                text=json.dumps(dict(v=2,route="C",target="new",relation="new",goal=data["utterance"],proposal=self.proposal))
            elif isinstance(data,dict) and "questions" in data:
                self.lanes.append("verify");self.assertEqual(len(pics),2)
                n=len(self.physical());self.attempts[n]+=1;attempt=self.attempts[n]
                self.assertLessEqual(attempt,2)
                no_effect=n==2 and (attempt==1 or self.mode in ("unknown","stop"))
                if n==2 and attempt==1:
                    # Actual new authenticated metadata/JPEG, same selected
                    # screen/clock. Old before-frame stays exactly pinned.
                    await self.frame("orange",self.at+.18)
                if n==2 and attempt==2:
                    # The verifier spends its one new after-frame even if
                    # another frame arrives. Unknown must NOT permit 3rd.
                    self.reobserving.set()
                    if self.mode=="stop":await self.release.wait()
                    if self.mode=="unknown":await self.frame("purple",self.at+.18)
                rows=[]
                for q in data["questions"]:
                    row=dict(name=q["name"],type=q["type"])
                    if q["name"]==EFFECT_NAME:row["choice"]=UNKNOWN if no_effect else VERIFIED
                    else:
                        # Deliberately give first unknown whole-task p=.99:
                        # it may never substitute for independent effect.
                        row["probability"]=(.99 if n>=3 or no_effect else .05) if q["name"]=="step_done" else 0.
                    rows.append(row)
                text=json.dumps({"answers":rows})
            else:
                self.lanes.append("continue");self.assertEqual(len(pics),1)
                self.assertIn("synthetic continuous operation",payload)
                self.assertEqual(len(self.physical()),self.plan_count+1)
                text=self.plans[self.plan_count];self.plan_count+=1
            return httpx.Response(200,headers={"content-type":"text/event-stream"},content=sse(text))
        client=httpx.AsyncClient(transport=httpx.MockTransport(http));self.addAsyncCleanup(client.aclose)
        self.enterContext(patch.object(_http,"client",return_value=client))

    async def test_second_after_frame_establishes_effect_and_continues_same_task_without_repost(self):
        ref=await self.start_c("voice");await self.finish()
        self.assertEqual(self.states,["running","verified"])
        self.assertEqual([r["line"] for r in self.physical()],
                         ["click 160 90 left","scroll 240 90 0 120","click 240 90 left"])
        self.assertEqual(self.lanes,["first","verify","continue","verify","verify","continue","verify"])
        self.assertEqual(self.attempts,{1:1,2:2,3:1})
        seed=self.seed();self.assertTrue(seed.action_ledger.ready)
        self.assertEqual(seed._native_id,ref["native_ref"]["native_task_id"])
        actions=seed.action_ledger.actions
        self.assertEqual(len(actions),3);self.assertTrue(all(a.effect is not None for a in actions))
        self.assertEqual(len({a.cmd_id for a in actions}),3)
        self.assertEqual(len(seed._c2_reobserve_attempts),1)

    async def test_second_unknown_even_with_more_frames_pauses_without_third_input_or_verification(self):
        self.mode="unknown"
        await self.start_c("text");await self.finish()
        self.assertEqual(len(self.physical()),2)
        self.assertEqual(self.lanes,["first","verify","continue","verify","verify"])
        self.assertEqual(self.attempts,{1:1,2:2})
        self.assertEqual(self.states,["running","retired_unknown"])
        self.assertFalse(self.seed().action_ledger.ready)
        self.assertIsNone(self.seed().action_ledger.actions[-1].effect)

    async def test_stop_during_fresh_verifier_stops_same_exact_task_without_next_input(self):
        self.mode="stop"
        ref=await self.start_c("voice")
        try:
            await asyncio.wait_for(self.reobserving.wait(),4)
            old=self.s.job
            await self.s.receive(json.dumps(dict(type="kouwen.speech.cancel",
                data=dict(scope="task",id=str(ref["native_ref"]["native_task_id"])))))
            self.assertTrue(old.done())
            self.assertEqual(len(self.physical()),2)
            self.assertNotIn("verified",self.states)
            self.assertNotIn("continue",self.lanes[self.lanes.index("verify",2)+1:])
        finally:self.release.set()

    async def test_no_exact_native_clock_does_not_enter_reobservation(self):
        self.omit_clock=True
        await self.start_c();await self.finish()
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.lanes,["first"])
        self.assertFalse(getattr(self.seed(),"_c2_reobserve_attempts",set()))
        self.assertEqual(self.states,["running","unknown"])
