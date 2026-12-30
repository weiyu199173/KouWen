"""Exact Python-generated parked-goal transition and resume fixture."""
from dataclasses import asdict,replace
from pathlib import Path
import json,unittest
from tests.test_c3_new_goal_wire import fixture,parse,result
from tests.test_multi_target_wire_regression import frame
from computer_engine.runtime import multi_target_wire as w,first_decision_ipc as v1
from computer_engine.runtime.multi_target_route import TargetGrant,TargetAuthority,TargetSet
from computer_engine.runtime.c_scheduler import NativeCTaskRef

def current_cases():
    e,h,res,tx,o=fixture()
    rows={"suspend_reserve":h,"suspend_reserved":res}
    turn,p=parse(o,result(transition="suspend"))
    assert p is not None and p.transition=="suspend"
    rec=w.proposal_receipt(h,res,p);rows["suspend_receipt"]=rec
    rows["suspend_accept"]=tx.accept(rec,now_ns=20,current=lambda *_:True,retain=lambda *_:("a"*64,5000))
    grant=TargetGrant(o.target("new"),"C","new",computer_allowed=True,input_allowed=True)
    claim=turn.claim(TargetAuthority(o,True,True,(grant,)),now_ns=20,target_current=lambda *_:True,frame_current=lambda *_:True)
    rows["suspend_deferred"]=w.owner_claimed(h,res,rec,claim,deferred=True,retained_goal_deadline_ns=5000)
    ref=w.execution_ref(o,"new")
    rows["suspend_reobserve"]=w.owner_reply(h,res,"reobserve",route="C",status="ready",retained_final="a"*64,
        frame_hash="d"*64,receipt_hash=v1.digest(rec),target_alias="new",execution_ref=asdict(ref),
        transition="suspend",retained_goal_deadline_ns=5000)
    b=replace(e.request,request_id="3"*32,deadline_ns=10000,source="voice",final_text="继续")
    old=replace(e.target("t1"),allowed=frozenset({("C","continue")}))
    resumed=TargetSet(b,(old,))
    g=v1.direct_grant("1"*64,None,"selected-display","selected-display",{("A",None),("C","continue")},
        prior_c=h["direct_grant"]["prior_c"],target_signature="c"*64,c3_resume_suspended="a"*64)
    rh=w.reserve_message(resumed,request_seq=3,clock_ref="local",direct=g)
    rows["resume_suspended_reserve"]=rh
    f=frame();rr=w.owner_reserved(rh,nonce="8"*64,frame_hash=v1.digest(asdict(f)),max_tokens=100)
    rows["resume_suspended_reserved"]=rr
    rtx=w.HostTargetTransaction(resumed,rh);req=rtx.request(rr)
    ro=w.bind_targets(rh,replace(b,frame_identity=f),req["context"])
    rt,rp=parse(ro,dict(v=2,route="C",target="t1",relation="continue",goal="old goal",proposal="click 500 500 left"),enabled=False)
    assert rp is not None and rp.transition is None
    rrec=w.proposal_receipt(rh,rr,rp);rows["resume_suspended_receipt"]=rrec
    rows["resume_suspended_accept"]=rtx.accept(rrec,now_ns=20,current=lambda *_:True)
    rg=TargetGrant(ro.target("t1"),"C","continue",computer_allowed=True,input_allowed=True)
    rc=rt.claim(TargetAuthority(ro,True,True,(rg,)),now_ns=20,target_current=lambda *_:True,frame_current=lambda *_:True)
    rrref=replace(NativeCTaskRef.from_binding(w.execution_ref(ro,"t1"),41),phase="scheduled")
    rows["resume_suspended_claimed"]=w.owner_claimed(rh,rr,rrec,rc,native_ref=asdict(rrref))
    return rows

class SuspendWire(unittest.TestCase):
    def test_fixture_exact_production_encoders(self):
        p=Path(__file__).resolve().parents[1]/"computer_engine/native/common/first_wire_c3_suspend_cases.json"
        rows=current_cases()
        self.assertEqual(11,len(rows))
        self.assertEqual(json.loads(p.read_text()),rows)
        for key,value in rows.items():
            self.assertTrue(w.valid_request_wire(value) if key.endswith(("reserve","accept")) else w.valid_reply_wire(value),key)

    def test_resume_grant_rejects_wrong_scope_shape_and_legacy(self):
        r=current_cases()["resume_suspended_reserve"];g=r["direct_grant"]
        for delta in ({"c3_resume_suspended":None},{"c3_resume_suspended":"bad"},{"c3_new_goal":True},
                {"c3_reobserve_new":"b"*64},{"target_signature":None},{"dsh_configuration":"b"*64},
                {"allowed":[["A",None],["C","new"]]},
                {"prior_c":dict(g["prior_c"],native_task_id=999)}):
            self.assertFalse(w.valid_header(dict(r,direct_grant=dict(g,**delta))),delta)
        self.assertFalse(w.valid_header(dict(r,source="text")))
        e,_,_,_,_=fixture(); b=replace(e.request,request_id="3"*32,deadline_ns=10000,source="text",final_text="继续")
        old=replace(e.target("t1"),allowed=frozenset({("C","continue")}))
        with self.assertRaises(ValueError):w.reserve_message(TargetSet(b,(old,)),request_seq=3,clock_ref="local",direct=g)
        self.assertFalse(v1.valid_header(w._legacy_header(r)|{"direct_grant":g}))
        self.assertFalse(w.valid_header(dict(r,targets=[])))
