"""C3 independent-goal transition wire; software only, actual strict parser."""
import json,unittest
from dataclasses import asdict,replace
from computer_engine.runtime import first_decision_ipc as v1,multi_target_wire as w
from computer_engine.runtime.multi_target_route import (
    ExecutionTarget,TargetSet,MultiTargetDecisionTurn,TargetAuthority,TargetGrant)
from computer_engine.runtime.chained_trial import C3_TRIAL
from tests.test_multi_target_wire_regression import SyntheticProvider,env,frame

def fixture():
    b=env(True,True).request
    tn=ExecutionTarget("new",b.task_id,1,frozenset({("C","new")}))
    old=ExecutionTarget("t1","e"*32,9,frozenset({("C","continue"),("C","revise")}),8,
                        native_task_id=41,context="old goal",context_allowed=True)
    e=TargetSet(b,(tn,old))
    prior=dict(profile_ref=b.profile_ref,project_ref=b.project_ref,task_id=old.task_id,
               revision=8,owner_generation=b.owner_generation,native_task_id=41,
               request_id="f"*32,phase="scheduled")
    g=v1.direct_grant("1"*64,None,"selected-display","selected-display",
        {("A",None),("C","new"),("C","continue"),("C","revise")},prior_c=prior,
        target_signature="c"*64,c3_new_goal=True)
    h=w.reserve_message(e,request_seq=1,clock_ref="local",direct=g)
    f=frame();res=w.owner_reserved(h,nonce="9"*64,frame_hash=v1.digest(asdict(f)),max_tokens=100)
    tx=w.HostTargetTransaction(e,h);req=tx.request(res)
    bound=replace(b,frame_identity=f)
    return e,h,res,tx,w.bind_targets(h,bound,req["context"])

def parse(o,obj,*,enabled=True):
    t=MultiTargetDecisionTurn(o,allow_c_object_end=True,scroll_trial=C3_TRIAL,
                              allow_new_transition=enabled)
    p=SyntheticProvider()
    text=json.dumps(obj)
    for c in text:t.feed(p,c)
    p.terminal()
    return t,t.finish(p,exhausted=True)

def result(**changes):
    obj=dict(v=2,route="C",target="new",relation="new",goal="different complete goal",
             proposal="click 500 500 left",transition="replace")
    obj.update(changes);return obj

class C3TransitionWire(unittest.TestCase):
    def test_explicit_new_transition_bound_receipt_and_retention_only(self):
        for policy in ("replace","queue"):
            e,h,res,tx,o=fixture()
            turn,p=parse(o,result(transition=policy))
            self.assertIsNotNone(p);self.assertEqual(p.transition,policy)
            rec=w.proposal_receipt(h,res,p)
            self.assertEqual(rec["transition"],policy)
            calls=[]
            def retain(*args):calls.append(args);return ("a"*64,5000)
            a=tx.accept(rec,now_ns=20,current=lambda *_:True,retain=retain)
            self.assertEqual(a["direct_accept"]["transition"],policy)
            self.assertEqual(a["direct_accept"]["retained_goal_deadline_ns"],5000)
            self.assertEqual(calls[0][-1],policy)
            self.assertFalse(v1.valid_request_wire(w._legacy_message(a)|{"direct_accept":a["direct_accept"]}))
            g=TargetGrant(o.target("new"),"C","new",computer_allowed=True,input_allowed=True)
            claim=turn.claim(TargetAuthority(o,True,True,(g,)),now_ns=20,
                            target_current=lambda *_:True,frame_current=lambda *_:True)
            self.assertIsNotNone(claim)
            deferred=w.owner_claimed(h,res,rec,claim,deferred=True,retained_goal_deadline_ns=5000)
            self.assertTrue(w.valid_reply_wire(deferred))
            self.assertEqual(deferred["transition"],policy)
            self.assertEqual(deferred["execution_ref"]["task_id"],e.request.task_id)
            self.assertIsNone(deferred["execution_ref"]["native_task_id"])
            verified=tx.claim(deferred,now_ns=20,current=lambda *_:True)
            self.assertTrue(verified.deferred);self.assertEqual(verified.transition,policy)
            self.assertEqual(verified.retained_goal_deadline_ns,5000)

    def test_unreviewed_transition_no_silent_fallback_or_missing_token(self):
        for raw in (result(transition="continue"),result(transition=True),
                    result(target="t1",relation="revise"),
                    {k:v for k,v in result().items() if k!="transition"}):
            _,_,_,_,o=fixture();_,p=parse(o,raw);self.assertIsNone(p)
        e,h,res,tx,o=fixture();_,p=parse(o,result(),enabled=False);self.assertIsNone(p)
        _,p=parse(o,result());rec=w.proposal_receipt(h,res,p)
        self.assertIsNone(tx.accept(rec,now_ns=20,current=lambda *_:True))
        e,h,res,tx,o=fixture();_,p=parse(o,result());rec=w.proposal_receipt(h,res,p)
        self.assertIsNone(tx.accept(rec,now_ns=20,current=lambda *_:True,retain=lambda *_:("a"*64,19)))

    def test_fresh_new_goal_keeps_distinct_task_and_exact_old_ref(self):
        e,h,_,_,_=fixture();b=replace(e.request,request_id="2"*32,deadline_ns=10000)
        new=TargetSet(b,(replace(e.target("new")),))
        prior=h["direct_grant"]["prior_c"]
        g=v1.direct_grant("1"*64,None,"selected-display","selected-display",{("A",None),("C","new")},
                          prior_c=prior,target_signature="c"*64,c3_reobserve_new="a"*64)
        reserve=w.reserve_message(new,request_seq=2,clock_ref="local",direct=g)
        self.assertTrue(w.valid_header(reserve))
        self.assertEqual(reserve["task_id"],e.request.task_id)
        self.assertEqual(reserve["revision"],1)
        self.assertIsNone(new.target("new").native_task_id)
        self.assertFalse(w.valid_header(dict(reserve,direct_grant=dict(g,c3_new_goal=True))))

if __name__=="__main__":unittest.main()
