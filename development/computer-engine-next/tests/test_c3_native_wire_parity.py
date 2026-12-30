"""Python production encoders must reproduce the actual Rust pipe fixtures.

Rust protocol and app_wire tests decode the same checked-in JSON cases. A
Python-only fixture cannot catch a drift in serde deny_unknown_fields.
Only synthetic identity/goal/feedback strings are stored here.
"""
from dataclasses import asdict,replace
from pathlib import Path
import json,unittest
from tests.test_c3_new_goal_wire import fixture,parse,result
from computer_engine.runtime import multi_target_wire as w,first_decision_ipc as v1
from computer_engine.runtime.multi_target_route import TargetGrant,TargetAuthority,TargetSet
from computer_engine.runtime.c_scheduler import NativeCTaskRef

def current_python_cases():
    rows={}
    for t in ("queue","replace"):
        e,h,res,tx,o=fixture()
        rows[t+"_reserve"]=h
        rows[t+"_reserved"]=res
        turn,p=parse(o,result(transition=t))
        rec=w.proposal_receipt(h,res,p)
        rows[t+"_receipt"]=rec
        a=tx.accept(rec,now_ns=20,current=lambda *_:True,retain=lambda *_:("a"*64,5000))
        rows[t+"_accept"]=a
        grant=TargetGrant(o.target("new"),"C","new",computer_allowed=True,input_allowed=True)
        claim=turn.claim(TargetAuthority(o,True,True,(grant,)),now_ns=20,target_current=lambda *_:True,frame_current=lambda *_:True)
        rows[t+"_deferred"]=w.owner_claimed(h,res,rec,claim,deferred=True,retained_goal_deadline_ns=5000)
        e_ref=w.execution_ref(o,"new")
        rows[t+"_reobserve"]=w.owner_reply(h,res,"reobserve",route="C",status="ready",
            retained_final="a"*64,frame_hash="d"*64,receipt_hash=v1.digest(rec),target_alias="new",
            execution_ref=asdict(e_ref),transition=t,retained_goal_deadline_ns=5000)
        if t=="queue":
            n=asdict(replace(NativeCTaskRef.from_binding(e_ref,42),phase="scheduled"))
            for status in ("goal_paused","interrupted","retired_unknown","verified"):
                kw=dict(route="C",status=status,native_ref=n,receipt_hash=v1.digest(rec),
                    target_alias="new",execution_ref=asdict(e_ref))
                if status=="verified":kw["goal_feedback"]="synthetic confirmed value"
                rows["state_"+status]=w.owner_reply(h,res,"computer_state",**kw)
    e,h,_,_,_=fixture()
    b=replace(e.request,request_id="2"*32,deadline_ns=10000)
    new=TargetSet(b,(replace(e.target("new")),))
    g=v1.direct_grant("1"*64,None,"selected-display","selected-display",{("A",None),("C","new")},
        prior_c=h["direct_grant"]["prior_c"],target_signature="c"*64,c3_reobserve_new="a"*64)
    rows["resume_new_reserve"]=w.reserve_message(new,request_seq=2,clock_ref="local",direct=g)
    return rows

class NativeWireParity(unittest.TestCase):
    def test_actual_regenerated_python_protocol_matches_shared_rust_fixture(self):
        p=Path(__file__).resolve().parents[1]/"computer_engine/native/common/first_wire_c3_cases.json"
        objects=json.loads(p.read_text())
        self.assertEqual(len(objects),17)
        self.assertEqual(objects,current_python_cases())

    def test_actual_python_pause_matches_exact_native_fixture(self):
        p=Path(__file__).resolve().parents[1]/"computer_engine/native/common/first_wire_c3_pause_case.json"
        saved=json.loads(p.read_text())
        rows=current_python_cases()
        value=w.pause_message(rows["replace_reserve"],rows["replace_reserved"])
        self.assertEqual(saved,value)
        self.assertTrue(w.valid_request_wire(value))
        self.assertFalse(w.valid_request_wire(dict(value,v=1)))
        self.assertFalse(w.valid_request_wire(dict(value,extra=True)))
