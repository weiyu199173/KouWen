"""Exact v2 C/new then selection of old C among other independent targets.

Runs the original ComputerSession, prepared original Brain/acting lock,
one strict SSE MockTransport and original native input/effect fixture.
No actual desktop/HTTP/key or fabricated native execution Binding.
"""
from dataclasses import replace
import asyncio,json
from tests import test_direct_owner_bootstrap_regression as fixture
from computer_engine.runtime.multi_target_route import ExecutionTarget,TargetSet
from computer_engine.runtime.multi_target_wire import reserve_message,HostTargetTransaction
from computer_engine.runtime.first_decision_ipc import direct_grant
from computer_engine.runtime.direct_first_provider import CONFIGURATION

class SelectedC(fixture.ActualDirectC):
    async def run_target(self,e,h,alias,relation,proposal):
        self.route_override=json.dumps(dict(v=2,route="C",target=alias,relation=relation,
            goal="synthetic fixture",proposal=proposal))+"\n"
        tx=HostTargetTransaction(e,h)
        await self.send(h);r=await self.event("reserved")
        await self.send(tx.request(r));await self.event("submitted")
        receipt=await self.event("receipt")
        self.assertEqual((receipt["route"],receipt["target_alias"]),("C",alias))
        a=tx.accept(receipt,now_ns=0,current=lambda *_:True);self.assertIsNotNone(a)
        await self.send(a)
        reply=await self.event("claimed")
        found=tx.claim(reply,now_ns=0,current=lambda *_:True);self.assertIsNotNone(found)
        await asyncio.wait_for(self.s.job,2)
        return reply["native_ref"],self.s.last_planned[1]._kouwen_session_seed

    async def test_old_C_uses_separate_execution_ref_and_same_original_native_task(self):
        b,base=self.header(1,{("A",None),("C","new"),("D","new")},scope="selected-display",input_scope="selected-display",dsh="b"*64)
        e=TargetSet(b,(ExecutionTarget("new",b.task_id,1,frozenset({("C","new"),("D","new")})),))
        h=reserve_message(e,request_seq=1,clock_ref=fixture.CLOCK,direct=base["direct_grant"])
        prior,seed=await self.run_target(e,h,"new","new","click 500 500")
        self.assertEqual(seed.binding.task_id,prior["task_id"])
        self.assertEqual(len(self.posts),2)
        self.proposal="click 750 500";self.frame_color="green"
        b,_=self.header(2,{("A",None)},scope="selected-display",input_scope="selected-display",dsh="b"*64)
        b=replace(b,final_text="synthetic followup")
        old=ExecutionTarget("t1",prior["task_id"],prior["revision"]+1,frozenset({("C","continue"),("C","revise")}),
                            prior_revision=prior["revision"],native_task_id=prior["native_task_id"],
                            context="same C facts",context_allowed=True)
        d=ExecutionTarget("t2","old-D",3,frozenset({("D","revise")}),prior_revision=2,
                          dsh_session_ref="session-"+"f"*32,context="unrelated D facts",context_allowed=True)
        new=ExecutionTarget("new",b.task_id,1,frozenset({("D","new")}))
        e=TargetSet(b,(new,old,d))
        g=direct_grant(CONFIGURATION,"b"*64,"selected-display","selected-display",
                {("A",None),*old.allowed,*d.allowed,*new.allowed},prior_c=prior)
        h=reserve_message(e,request_seq=2,clock_ref=fixture.CLOCK,direct=g)
        current,seed=await self.run_target(e,h,"t1","revise","click 750 500")
        self.assertEqual((current["task_id"],current["revision"],current["native_task_id"]),
                         (prior["task_id"],2,prior["native_task_id"]))
        self.assertEqual((seed.binding.task_id,seed.binding.revision),(b.task_id,1))
        self.assertEqual((seed.execution.task_id,seed.execution.revision),(prior["task_id"],2))
        self.assertIs(seed.binding,seed.lease.binding)
        self.assertEqual(seed.execution.native_task_id,prior["native_task_id"])
        self.assertTrue(seed.action_ledger.ready)
        self.assertEqual([c["line"] for c in self.commands if c["line"].startswith("click")],
                         ["click 160 90 left","click 240 90 left"])
        self.assertEqual(len(self.posts),4)
        self.assertIn("Authorized ongoing task context: same C facts",seed._brain.private_hints)
        self.assertNotIn("unrelated D facts"," ".join(seed._brain.private_hints))


    async def test_active_v2_old_C_reobserve_fresh_candidate_same_actual_execution(self):
        await self.active_v2(after_ack=False)

    async def test_active_v2_unverified_old_input_has_no_reobserve_or_replay(self):
        await self.active_v2(after_ack=True)

    async def active_v2(self,*,after_ack):
        from computer_engine.runtime.native_handoff_wire import KIND
        from computer_engine.runtime.active_c_handoff import handoffs
        self.s.capabilities.add(KIND);started=asyncio.Event();blocked=asyncio.Event()
        release=asyncio.Queue();resumes=[];states=[];send=self.ws.send
        async def native_event(kind,data,at):
            await self.s.receive(json.dumps(dict(type=kind,id="fixture",session=self.s.id,ts=at,data=data)))
        async def peer(raw):
            m=json.loads(raw);d=m["data"]
            if not after_ack and m["type"]=="computer.label.updated" and d.get("label")=="Thinking" and not started.is_set():
                started.set();await blocked.wait()
            if m["type"]==KIND:
                if d["op"]=="release":release.put_nowait(d);return
                if d["op"]=="resume":resumes.append(d);return await native_event(KIND,dict(d,op="resume_receipt"),self.at+.01)
            if d.get("op")=="computer_state":states.append(d)
            await send(raw)
            if after_ack and m["type"]=="computer.commands" and not started.is_set():
                if any(c["line"].startswith("click") for c in d["cmds"]):
                    started.set();await blocked.wait()
        self.ws.send=peer
        async def begin(e,h,alias,rel,proposal,*,token=None,expected="claimed"):
            self.route_override=json.dumps(dict(v=2,route="C",target=alias,relation=rel,goal="synthetic",proposal=proposal))+"\n"
            tx=HostTargetTransaction(e,h)
            await self.send(h);r=await self.event("reserved")
            await self.send(tx.request(r));await self.event("submitted")
            result=await self.event("receipt")
            a=tx.accept(result,now_ns=0,current=lambda *_:True,retained_final=token);self.assertIsNotNone(a)
            await self.send(a);ack=await self.event(expected)
            proof=tx.claim(ack,now_ns=0,current=lambda *_:True);self.assertIsNotNone(proof)
            return ack,proof
        b,base=self.header(1,{("A",None),("C","new"),("D","new")},scope="selected-display",input_scope="selected-display",dsh="b"*64)
        e=TargetSet(b,(ExecutionTarget("new",b.task_id,1,frozenset({("C","new"),("D","new")})),))
        h=reserve_message(e,request_seq=1,clock_ref=fixture.CLOCK,direct=base["direct_grant"])
        first,proof=await begin(e,h,"new","new","click 500 500")
        prior=first["native_ref"];await asyncio.wait_for(started.wait(),1)
        old=ExecutionTarget("t1",prior["task_id"],2,frozenset({("C","revise")}),prior_revision=1,native_task_id=prior["native_task_id"])
        d=ExecutionTarget("t2","independent-D",2,frozenset({("D","continue")}),prior_revision=1,dsh_session_ref="session-"+"b"*32)
        b,_=self.header(2,{("A",None)},scope="selected-display",input_scope="selected-display",dsh="b"*64)
        b=replace(b,final_text="synthetic revise")
        e=TargetSet(b,(old,d))
        g=direct_grant(CONFIGURATION,"b"*64,"selected-display","selected-display",{("A",None),*old.allowed,*d.allowed},prior_c=prior)
        h=reserve_message(e,request_seq=2,clock_ref=fixture.CLOCK,direct=g)
        deferred,proof=await begin(e,h,"t1","revise","click 400 400",token="a"*64,expected="deferred")
        self.assertTrue(proof.deferred);self.assertEqual(proof.execution.task_id,prior["task_id"])
        req=await asyncio.wait_for(release.get(),1);rb=req["binding"];at=self.at+.1
        self.assertEqual(rb["old_revision"],1)
        self.assertEqual(len([c for c in self.commands if c["line"].startswith("click")]),int(after_ack))
        await native_event("computer.input.nack",dict(scope="user-input",released=[],cmd_ids=[],kouwen_handoff=rb),at)
        await native_event(KIND,dict(v=1,op="release_receipt",binding=rb,receipt=dict(session=self.s.id,
            handoff_seq=rb["handoff_seq"],handoff_id=rb["handoff_id"],status="released",
            at=at,frame_floor=self.seq,cancelled_cmd_ids=[],released=[])),at)
        await self.frame("yellow",at+.1)
        ready=await self.event("reobserve")
        self.assertEqual((ready["status"],ready["retained_final"]),("unverified" if after_ack else "ready","a"*64))
        self.assertEqual((ready["execution_ref"],ready["receipt_hash"],ready["target_set_hash"]),
                         (deferred["execution_ref"],deferred["receipt_hash"],deferred["target_set_hash"]))
        self.assertEqual(len(self.posts),2);self.assertFalse(resumes)
        if after_ack:
            self.assertIsNone(ready["frame_hash"])
            self.assertEqual([c["line"] for c in self.commands if c["line"].startswith("click")],["click 160 90 left"])
            return
        self.assertFalse(self.commands)
        b=replace(b,request_id="3"*32,task_id="fresh-candidate-3")
        e=TargetSet(b,(old,));g=direct_grant(CONFIGURATION,"b"*64,"selected-display","selected-display",
                                  {("A",None),*old.allowed},prior_c=prior)
        h=reserve_message(e,request_seq=3,clock_ref=fixture.CLOCK,direct=g)
        self.frame_color="green"
        latest,proof=await begin(e,h,"t1","revise","click 750 500",token="b"*64)
        self.assertEqual((latest["native_ref"]["task_id"],latest["native_ref"]["revision"],latest["native_ref"]["native_task_id"]),
                         (prior["task_id"],2,prior["native_task_id"]))
        await asyncio.wait_for(self.s.job,2)
        self.assertEqual(len(resumes),1);self.assertEqual(resumes[0]["next_revision"],2)
        self.assertEqual([c["line"] for c in self.commands if c["line"].startswith("click")],["click 240 90 left"])
        self.assertEqual(len(self.posts),4);self.assertFalse(handoffs(self.s))
        seed=self.s.last_planned[1]._kouwen_session_seed
        self.assertEqual((seed.binding.task_id,seed.binding.revision),(b.task_id,1))
        self.assertEqual((seed.execution.task_id,seed.execution.revision),(prior["task_id"],2))
        async with asyncio.timeout(1):
            while not any(r["status"]=="verified" and r["native_ref"]["revision"]==2 for r in states):await asyncio.sleep(.001)
        final=next(r for r in states if r["status"]=="verified" and r["native_ref"]["revision"]==2)
        self.assertEqual((final["execution_ref"],final["target_set_hash"],final["receipt_hash"]),
                         (latest["execution_ref"],latest["target_set_hash"],latest["receipt_hash"]))

# Reuse fixture methods, not inherited cases already registered elsewhere.
for _name in dir(fixture.ActualDirectC):
    if _name.startswith("test_"):setattr(SelectedC,_name,None)
