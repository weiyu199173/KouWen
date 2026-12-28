"""Single genuine v2 C request and continuing original SessionBrain.

Hardware/HTTP are fictional. The original pinned planner, gate, acting lock,
WireSink, native ACK/frame identities and verifier are real software paths.
"""
import asyncio,json,time
from dataclasses import replace
from unittest.mock import patch
import httpx
from freefall.providers import _http
from tests import test_direct_owner_bootstrap_regression as fixture
from tests.test_direct_c_original_scheduler import sse
from computer_engine.runtime.multi_target_route import ExecutionTarget,TargetSet
from computer_engine.runtime.multi_target_wire import reserve_message,HostTargetTransaction
from computer_engine.runtime.direct_first_provider import BASE_URL,KEY_SLOT
from computer_engine.runtime.direct_action_effect import EFFECT_NAME,VERIFIED,UNKNOWN
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.verified_readback import COMMAND_CLOCK_CAPABILITY,COMMAND_CLOCK_FIELD

class MultiStepC(fixture.ActualDirectC):
    async def asyncSetUp(self):
        create=ComputerSession.create
        async def actual_create(owner,data):
            return await create(owner,dict(data,capabilities=[*data.get("capabilities",[]),COMMAND_CLOCK_CAPABILITY]))
        with patch.object(ComputerSession,"create",actual_create):
            await super().asyncSetUp()
        self.config.max_turns=4;self.config.replan_check=True
        self.lanes=[];self.stamps={};self.plans=0;self.action_frames=[];self.states=[]
        self.question_counts=[];self.refuse_effect_at=None;self.block_verify_at=None
        self.extra_line=False;self.two_scrolls=False;self.truncate_continuation=False;self.block_answer=False;self.answer_started=asyncio.Event();self.answer_release=asyncio.Event()
        self.verify_started=asyncio.Event();self.release_verify=asyncio.Event()
        receive=self.s.receive;original_send=self.ws.send
        async def stamped(msg):
            if not isinstance(msg,bytes):
                e=json.loads(msg)
                if e.get("type")=="computer.command.results":
                    for r in e["data"]["results"]:
                        n=time.monotonic_ns();self.stamps[r["cmd_id"]]=n
                        r[COMMAND_CLOCK_FIELD]=dict(clock_ref=fixture.CLOCK,mono_ns=n)
                    msg=json.dumps(e)
            return await receive(msg)
        self.s.receive=stamped
        async def native_send(raw):
            m=json.loads(raw);d=m["data"]
            if m["type"]=="computer.commands":
                commands=d["cmds"]
                if any(c["line"].startswith("click") for c in commands):self.frame_color="red" if not self.commands else "green"
                await original_send(raw)
                if any(c["line"].startswith("scroll") for c in commands):await self.frame("yellow" if len(self.commands)==2 else "magenta",self.at+.10)
            else:await original_send(raw)
            if d.get("op")=="computer_state":self.states.append(d)
        self.ws.send=native_send
        async def http(req):
            self.assertEqual(str(req.url),BASE_URL+"/chat/completions")
            body=json.loads(await req.aread());self.posts.append(body)
            content=body["messages"][-1]["content"];payload=next(x["text"] for x in content if x["type"]=="text")
            pics=[x for x in content if x["type"]=="image_url"]
            try:data=json.loads(payload)
            except ValueError:data=None
            if isinstance(data,dict) and "utterance" in data:
                self.lanes.append("first")
                self.assertEqual(len(pics),1)
                if data["utterance"]=="synthetic unrelated question":
                    if self.block_answer:self.answer_started.set();await self.answer_release.wait()
                    text='{"v":2,"route":"A","disposition":"ready"}\nsynthetic separate answer'
                else:text=json.dumps(dict(v=2,route="C",target="new",relation="new",goal=data["utterance"],proposal="click 500 500"))+"\n"
            elif isinstance(data,dict) and "questions" in data:
                self.lanes.append("verify")
                actions=len([c for c in self.commands if c["line"].startswith(("click","scroll"))])
                self.question_counts.append((actions,[q["name"] for q in data["questions"]],len(pics)))
                if self.block_verify_at==actions:
                    self.verify_started.set();await self.release_verify.wait()
                rows=[]
                for q in data["questions"]:
                    row=dict(name=q["name"],type=q["type"])
                    if q["name"]==EFFECT_NAME:row["choice"]=UNKNOWN if self.refuse_effect_at==actions else VERIFIED
                    else:row["probability"]=(.99 if actions>=3 or self.refuse_effect_at==actions else .05) if q["name"]=="step_done" else 0.
                    rows.append(row)
                text=json.dumps({"answers":rows})
            else:
                self.lanes.append("continue");self.plans+=1
                self.assertIn("synthetic multi-step",payload)
                text=("scroll 750 500 0 200\n" if self.plans==1 or self.two_scrolls else "click 750 500\ndone \"synthetic complete\"\n")
                if self.extra_line and self.plans==1:text+="click 100 100\n"
            output=sse(text)
            if self.truncate_continuation and self.lanes[-1]=="continue":
                output=output.replace("data: [DONE]\n\n","")
            return httpx.Response(200,headers={"content-type":"text/event-stream"},content=output)
        client=httpx.AsyncClient(transport=httpx.MockTransport(http));self.addAsyncCleanup(client.aclose)
        self.enterContext(patch.object(_http,"client",return_value=client))
    async def start_c(self):
        b,base=self.header(1,{("A",None),("C","new")},scope="selected-display",input_scope="selected-display")
        b=replace(b,final_text="synthetic multi-step generic observation task")
        env=TargetSet(b,(ExecutionTarget("new",b.task_id,1,frozenset({("C","new")})),))
        h=reserve_message(env,request_seq=1,clock_ref=fixture.CLOCK,direct=base["direct_grant"])
        tx=HostTargetTransaction(env,h);await self.send(h);r=await self.event("reserved")
        await self.send(tx.request(r));await self.event("submitted")
        answer=await self.event("receipt");self.assertEqual(answer["route"],"C")
        await self.send(tx.accept(answer,now_ns=0,current=lambda *_:True))
        current=await self.event("claimed")
        self.assertIsNotNone(tx.claim(current,now_ns=0,current=lambda *_:True))
        return current["native_ref"]

    async def test_one_user_final_three_actual_actions_and_each_effect(self):
        ref=await self.start_c()
        await asyncio.wait_for(self.s.job,5)
        seed=self.s.last_planned[1]._kouwen_session_seed
        clicks=[c["line"] for c in self.commands if c["line"].startswith(("click","scroll"))]
        self.assertEqual(len(clicks),3,(clicks,self.lanes,self.question_counts))
        self.assertTrue(seed.action_ledger.ready,(self.lanes,self.question_counts,seed.action_ledger.unresolved))
        self.assertEqual(self.lanes,["first","verify","continue","verify","continue","verify"])
        self.assertEqual(self.question_counts,[(n,["step_done","page_loading","sheet_opening","agent_acting",EFFECT_NAME],2)
                                                for n in (1,2,3)])
        async with asyncio.timeout(1):
            while not any(r["status"]=="verified" for r in self.states):await asyncio.sleep(.001)
        self.assertEqual([r["status"] for r in self.states],["running","verified"])
        metric=self.s._direct_owner_runtime.metrics.snapshot()["lanes"]
        self.assertEqual([metric[k]["counts"]["postAttempt"] for k in ("first","continuation","verify")],[1,2,3])
        self.assertEqual(metric["native"]["counts"]["independentEffect"],3)
        self.assertEqual(seed._proof.ack_clock.mono_ns,self.stamps[self.commands[-1]["cmd_id"]])
        self.assertTrue(all(a.effect is not None for a in seed.action_ledger.actions))
        for action in seed.action_ledger.actions:
            self.assertGreater(action.effect.frame_seq,action.source.frame_seq)
            self.assertEqual(action.effect.clock_ref,action.native_clock.clock_ref)
            self.assertGreaterEqual(action.effect.captured_ns,action.native_clock.mono_ns)
        self.assertEqual(seed._proof.source_identity,seed.action_ledger.actions[-1].source)


    async def test_second_action_unknown_stops_before_third_even_if_model_says_whole_task_done(self):
        self.refuse_effect_at=2
        await self.start_c();await asyncio.wait_for(self.s.job,5)
        seed=self.s.last_planned[1]._kouwen_session_seed
        self.assertEqual(self.lanes,["first","verify","continue","verify"])
        self.assertEqual(len(self.commands),2)
        self.assertEqual([a.effect is not None for a in seed.action_ledger.actions],[True,False])
        self.assertFalse(seed.action_ledger.ready)
        async with asyncio.timeout(1):
            while not any(r["status"]=="unknown" for r in self.states):await asyncio.sleep(.001)
        self.assertNotIn("verified",[r["status"] for r in self.states])

    async def test_two_streamed_inputs_on_one_observation_do_not_post_second_without_readback(self):
        self.extra_line=True
        await self.test_one_user_final_three_actual_actions_and_each_effect()
        self.assertEqual([r["line"] for r in self.commands if r["line"].startswith("click")],
                         ["click 160 90 left","click 240 90 left"])

    async def test_exact_Stop_between_second_ACK_and_effect_keeps_independent_A_in_flight(self):
        self.block_verify_at=2;self.block_answer=True
        ref=await self.start_c();await asyncio.wait_for(self.verify_started.wait(),2)
        old=self.s.job;seed=self.s._kouwen_active_c_seed
        self.assertEqual(len(self.commands),2);self.assertFalse(seed.action_ledger.ready)
        b,base=self.header(2,{("A",None)},scope="selected-display",input_scope="selected-display")
        b=replace(b,final_text="synthetic unrelated question")
        env=TargetSet(b,())
        h=reserve_message(env,request_seq=2,clock_ref=fixture.CLOCK,direct=base["direct_grant"])
        tx=HostTargetTransaction(env,h);await self.send(h);r=await self.event("reserved")
        await self.send(tx.request(r));await self.event("submitted")
        await asyncio.wait_for(self.answer_started.wait(),1)
        async def stop(n):
            await self.s.receive(json.dumps(dict(type="kouwen.speech.cancel",
                data=dict(scope="task",id=str(n)))))
        await stop(ref["native_task_id"]+1) # wrong target must not cancel
        self.assertIs(self.s.job,old);self.assertFalse(old.done())
        await stop(ref["native_task_id"])
        self.assertTrue(old.done());self.assertIsNone(self.s._direct_owner_runtime.executing)
        self.answer_release.set()
        answer=await self.event("receipt")
        self.assertEqual((answer["route"],answer["answer"]),("A","synthetic separate answer"))
        await self.send(tx.accept(answer,now_ns=0,current=lambda *_:True))
        claimed=await self.event("claimed")
        self.assertEqual(claimed["route"],"A")
        self.assertIsNotNone(tx.claim(claimed,now_ns=0,current=lambda *_:True))
        self.assertEqual(len(self.commands),2)
        self.assertEqual(self.lanes,["first","verify","continue","verify","first"])
        self.assertFalse(seed.action_ledger.ready)
        self.assertFalse(any(r["status"]=="verified" for r in self.states))


    async def test_two_successive_page_turns_have_distinct_native_observations_and_receipts(self):
        self.two_scrolls=True
        await self.test_one_user_final_three_actual_actions_and_each_effect()
        seed=self.s.last_planned[1]._kouwen_session_seed
        a,b=seed.action_ledger.actions[-2:]
        self.assertEqual((a.verb,b.verb),("scroll","scroll"))
        self.assertNotEqual(a.cmd_id,b.cmd_id)
        self.assertNotEqual(a.source.frame_seq,b.source.frame_seq)
        self.assertNotEqual(a.effect.content_sha256,b.effect.content_sha256)

    async def test_truncated_continuation_never_retries_unknown_physical_input(self):
        self.truncate_continuation=True
        await self.start_c();await asyncio.wait_for(self.s.job,5)
        self.assertEqual(self.plans,1)
        self.assertLessEqual(len(self.commands),2)
        self.assertFalse(any(r["status"]=="verified" for r in self.states))


    async def test_table_shortcut_cannot_cancel_required_direct_action_visual_proof(self):
        from freefall.brain import table_proof
        native_race=table_proof.race
        # In the original generic race a ready table may cancel a slower
        # decision. This fixture supplies a paired immediately available
        # successful table result and a genuinely pending visual response.
        async def table_ready():return object()
        async def slow_decide():await asyncio.sleep(.01);return []
        with patch.object(table_proof,"SHADOW",False):
            won,answer=await native_race(slow_decide,table_ready,lambda _:None,lambda **_:None)
        self.assertTrue(won);self.assertIsNone(answer)
        racing=[]
        async def table_always_first(decide,table,check,log):
            racing.append(True)
            async def delayed_visual():
                await asyncio.sleep(.01)
                return await decide()
            return await native_race(delayed_visual,table_ready,lambda _:None,log)
        with patch.object(table_proof,"SHADOW",False),patch.object(table_proof,"race",side_effect=table_always_first):
            await self.test_one_user_final_three_actual_actions_and_each_effect()
        self.assertEqual(racing,[]) # direct visual cannot be cancelled by alternate table proof
        self.assertEqual(len(self.question_counts),3)

for _name in dir(fixture.ActualDirectC):
    if _name.startswith("test_"):setattr(MultiStepC,_name,None)
