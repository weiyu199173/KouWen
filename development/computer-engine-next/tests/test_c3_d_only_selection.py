"""Original selected C3 owner + strict SSE + D-only reviewed scope, offline.

Synthetic native geometry and HTTP. A D claim is only the original local
receipt: no DSH Session, workbench or credential is invoked by the Brain.
"""
import json,time,unittest
from dataclasses import replace
from unittest.mock import patch
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.chained_trial import C3_TRIAL
from computer_engine.runtime.direct_owner_bootstrap import C3_D_SCOPE_SLOT,C3_D_CONFIG_SLOT,DirectOwnerSelection
from computer_engine.runtime.direct_first_provider import CONFIGURATION
from computer_engine.runtime.first_decision_ipc import direct_grant
from computer_engine.runtime.multi_target_route import ExecutionTarget,TargetSet
from computer_engine.runtime import multi_target_wire as w
from tests import test_c3_selected_goal as fixture
from tests.test_direct_owner_bootstrap_regression import CLOCK

SCOPE="a"*64
D_CONFIG="b"*64

class SelectedDOnly(unittest.IsolatedAsyncioTestCase):
    fixture_trial=C3_TRIAL
    fixture_witness_signature=fixture.SelectedGoal.fixture_witness_signature
    fixture_c2_state=True
    fixture_budget=20
    header=fixture.SelectedGoal.header;event=fixture.SelectedGoal.event;send=fixture.SelectedGoal.send
    submit=fixture.SelectedGoal.submit;native_state=fixture.SelectedGoal.native_state
    physical=fixture.SelectedGoal.physical
    async def asyncSetUp(self):
        import os
        create=ComputerSession.create
        async def selected(owner,data):
            with patch.dict(os.environ,{C3_D_SCOPE_SLOT:SCOPE,C3_D_CONFIG_SLOT:D_CONFIG}):
                return await create(owner,data)
        with patch.object(ComputerSession,"create",selected):await fixture.SelectedGoal.asyncSetUp(self)

    def manifest(self,seq,*,scope=SCOPE,config=D_CONFIG,source="text",include_d=True):
        b,_=self.header(seq,{("A",None)},scope="selected-display",input_scope="selected-display",target_signature=self.fixture_witness_signature)
        b=replace(b,source=source,deadline_ns=time.monotonic_ns()+10_000_000_000)
        new=frozenset({("C","new"),("D","new")}) if include_d else frozenset({("C","new")})
        targets=[ExecutionTarget("new",b.task_id,1,new)]
        if include_d:targets.append(ExecutionTarget("t1","independent-dsh-task",2,
            frozenset({("D","continue"),("D","revise")}),1,dsh_session_ref="session-"+"9"*32))
        e=TargetSet(b,tuple(targets))
        g=direct_grant(CONFIGURATION,config,"selected-display","selected-display",
            {("A",None)}|{x for t in e.targets for x in t.allowed},
            target_signature=self.fixture_witness_signature,dsh_scope_sha256=scope)
        h=w.reserve_message(e,request_seq=seq,clock_ref=CLOCK,direct=g)
        return h,w.HostTargetTransaction(e,h)

    async def test_exact_selected_d_receipt_without_native_claim_or_second_brain(self):
        for i,relation,alias in ((1,"new","new"),(2,"revise","t1")):
            h,tx=self.manifest(i,source="voice" if i==1 else "text")
            self.first_wire_override=json.dumps(dict(v=2,route="D",target=alias,relation=relation,goal="actual synthetic professional goal"))+"\n"
            with patch.object(self.s,"brain",side_effect=AssertionError("no competing Brain for D")):
                _,r=await self.submit(h,tx)
                self.assertEqual(r["route"],"D")
                a=tx.accept(r,now_ns=time.monotonic_ns(),current=lambda *_:True)
                await self.send(a);claim=await self.event("claimed")
                fact=tx.claim(claim,now_ns=time.monotonic_ns(),current=lambda *_:True)
                self.assertIsNotNone(fact);self.assertEqual(fact.route,"D")
                self.assertIsNone(fact.native_ref)
                self.assertEqual(fact.execution.dsh_session_ref,None if i==1 else "session-"+"9"*32)
            self.assertFalse(self.physical());self.assertIsNone(self.s._direct_owner_runtime.pending)
            await self.frame("red",self.at+.15)
        self.assertEqual(self.lanes,["first","first"])
        self.assertEqual(len(self.posts),2)

    async def test_scope_mismatch_refuses_before_provider_even_for_a_or_d(self):
        for i,scope,config in ((1,"c"*64,D_CONFIG),(2,SCOPE,"c"*64),(3,None,D_CONFIG)):
            h,_=self.manifest(i,scope=scope,config=config)
            await self.send(h)
            self.assertEqual((await self.event("unavailable"))["op"],"unavailable")
        self.assertEqual(self.posts,[]);self.assertFalse(self.physical())

    async def test_only_c_has_no_newline_exception_in_mixed_candidate(self):
        self.first_wire_override=json.dumps(dict(v=2,route="D",target="new",relation="new",goal="synthetic goal"))
        h,tx=self.manifest(1)
        _,r=await self.submit(h,tx)
        self.assertNotEqual(r.get("status"),"completed")
        self.assertIsNone(r.get("route"));self.assertFalse(self.physical())
        await self.frame("red",self.at+.15)
        self.first_wire_override=json.dumps(dict(v=2,route="C",target="new",relation="new",goal="synthetic C",proposal="click 500 500"))
        h,tx=self.manifest(2)
        _,r=await self.submit(h,tx)
        self.assertEqual(r["route"],"C");self.assertEqual(r["status"],"completed")
        self.assertFalse(self.physical())

if __name__=="__main__":unittest.main()
