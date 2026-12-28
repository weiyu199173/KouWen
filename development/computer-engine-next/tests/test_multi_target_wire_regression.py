"""V2 two-end authenticated-lane transcript checks (synthetic, no IO/provider)."""
from copy import deepcopy
from dataclasses import asdict,replace
from types import SimpleNamespace
import json,unittest

from freefall.providers.base import StreamTiming
from computer_engine.runtime import first_decision_ipc as v1,multi_target_wire as w
from computer_engine.runtime.frame_contract import FrameIdentity,FrameMapping
from computer_engine.runtime.multi_target_route import (
    ExecutionTarget,TargetSet,MultiTargetDecisionTurn,TargetAuthority,TargetGrant)
from computer_engine.runtime.unified_route import Binding

def frame():
    return FrameIdentity(owner_generation=3,capture_epoch=5,scope_ref="display",
        source_ref="capture",clock_ref="local",frame_seq=11,captured_ns=10,
        mapping=FrameMapping("display",1,1920,1080,960,540,(0.,0.,1920.,1080.)),
        content_sha256="a"*64)

def env(c=False,oldc=False):
    b=Binding("profile","a"*32,1,"utterance",1,7,2,3,"b"*32,
              "deepseek:deepseek-flash",1000,"实际终稿",project_ref="project")
    new={("D","new")}
    if c:new.add(("C","new"))
    targets=[ExecutionTarget("new",b.task_id,1,frozenset(new)),
        ExecutionTarget("t1","c"*32,5,frozenset({("D","continue"),("D","revise")}),4,
            dsh_session_ref="session-"+"1"*32,context="目标甲",context_allowed=True),
        ExecutionTarget("t2","d"*32,2,frozenset({("D","continue"),("D","revise")}),1,
            dsh_session_ref="session-"+"2"*32,context="目标乙",context_allowed=True)]
    if oldc:
        targets.append(ExecutionTarget("t3","e"*32,9,frozenset({("C","continue"),("C","revise")}),8,
            native_task_id=41,context="原屏幕工作",context_allowed=True))
    return TargetSet(b,tuple(targets))

def grant(e):
    pairs={("A",None)}|{p for t in e.targets for p in t.allowed}
    g={"configuration":"1"*64,"dsh_configuration":"2"*64,
       "screen":"selected-display" if any(r=="C" for r,_ in pairs) else "none",
       "input":"selected-display" if any(r=="C" for r,_ in pairs) else "none",
       "allowed":[list(x) for x in sorted(pairs)]}
    old=next((t for t in e.targets if t.native_task_id is not None),None)
    if old:
        g["prior_c"]=dict(profile_ref=e.request.profile_ref,project_ref=e.request.project_ref,
            task_id=old.task_id,revision=old.prior_revision,owner_generation=e.request.owner_generation,
            native_task_id=old.native_task_id,request_id="f"*32,phase="scheduled")
    return g

class SyntheticProvider:
    name="deepseek:deepseek-flash"
    strict_action_stream=True
    def __init__(self):self.timing=StreamTiming(request_start=1,headers_at=2,first_token_at=3)
    def terminal(self,yes=True):
        self.timing.done_at=4;self.timing.terminal_event=True
        self.timing.complete_body=yes;self.timing.full_completion_verified=yes

def fixture(route="D",alias="t2",relation="continue",oldc=False,valid=True):
    henv=env(c=route=="C",oldc=oldc)
    header=w.reserve_message(henv,request_seq=1,clock_ref="local",direct=grant(henv))
    f=frame() if route=="C" else None
    reserved=w.owner_reserved(header,nonce="9"*64,frame_hash=v1.digest(asdict(f)) if f else None,max_tokens=100)
    hx=w.HostTargetTransaction(henv,header)
    req=hx.request(reserved)
    b=Binding(**{k:header[k] for k in v1.FIELDS},final_text=req["text"],frame_identity=f)
    oe=w.bind_targets(header,b,req["context"])
    turn=MultiTargetDecisionTurn(oe);p=SyntheticProvider()
    obj={"v":2,"route":route}
    if route=="A":obj["disposition"]="ready"
    else:
        obj.update(target=alias,relation=relation,goal="真实委托")
        if route=="C":obj["proposal"]="click 100 200"
    raw=json.dumps(obj,ensure_ascii=False,separators=(",",":"))+"\n"+("同次直答" if route=="A" else "")
    turn.feed(p,raw[:9]);turn.feed(p,raw[9:]);p.terminal(valid)
    proposal=turn.finish(p,exhausted=True)
    return SimpleNamespace(henv=henv,header=header,reserved=reserved,req=req,hx=hx,owner=oe,
        binding=b,turn=turn,proposal=proposal,route=route,alias=alias,relation=relation)

def grant_for_old_c(f):
    return TargetAuthority(f.owner,True,True,(TargetGrant(f.owner.target(f.alias),"C",f.relation,computer_allowed=True,input_allowed=True),))

def claim(f):
    receipt=w.proposal_receipt(f.header,f.reserved,f.proposal)
    accept=f.hx.accept(receipt,now_ns=20,current=lambda *args:True,
                       retain=lambda *_:"a"*64 if f.route=="C" and f.relation!="new" else None)
    gs=() if f.route=="A" else (TargetGrant(f.owner.target(f.alias),f.route,f.relation,
        computer_allowed=f.route=="C",input_allowed=f.route=="C",
        dsh_allowed=f.route=="D",dsh_create_allowed=f.route=="D" and f.relation=="new"),)
    c=f.turn.claim(TargetAuthority(f.owner,True,True,gs),now_ns=21,
                   target_current=lambda *_:True,frame_current=lambda *_:True)
    return receipt,accept,c

class V2Wire(unittest.TestCase):
    def test_two_independent_actual_targets_same_one_original_binding(self):
        for alias,rel,wanted in (("new","new","a"),("t1","revise","c"),("t2","continue","d")):
            f=fixture(alias=alias,relation=rel)
            r,a,c=claim(f)
            self.assertTrue(w.valid_request_wire(a))
            self.assertEqual(a["direct_accept"]["task_id"],wanted*32)
            self.assertEqual(f.header["task_id"],"a"*32)
            self.assertIs(c.request_binding,f.binding)
            msg=w.owner_claimed(f.header,f.reserved,r,c)
            h=f.hx.claim(msg,now_ns=22,current=lambda *_:True)
            self.assertIs(h.request_binding,f.henv.request);self.assertEqual(h.execution.task_id,wanted*32)
            self.assertEqual(h.execution.dsh_session_ref,f.henv.target(alias).dsh_session_ref)
            self.assertEqual(msg["receipt_hash"],a["receipt_hash"])
            self.assertIsNone(f.hx.claim(msg,now_ns=23,current=lambda *_:True))
            self.assertFalse(v1.valid_request_wire(a));self.assertFalse(v1.valid_reply_wire(msg))

    def test_A_answer_has_no_execution(self):
        f=fixture("A");r,a,c=claim(f)
        self.assertNotIn("target_alias",a);self.assertIsNone(a["direct_accept"]["relation"])
        msg=w.owner_claimed(f.header,f.reserved,r,c)
        h=f.hx.claim(msg,now_ns=22,current=lambda *_:True)
        self.assertEqual(h.answer,"同次直答");self.assertIsNone(h.target);self.assertIsNone(h.execution)

    def test_fresh_C_exact_same_frame_and_native_ref(self):
        f=fixture("C","new","new");r,a,c=claim(f)
        self.assertIsNotNone(w.fresh_c_claim(SimpleNamespace(decision=f.proposal.decision),c))
        n=dict(profile_ref=f.binding.profile_ref,project_ref=f.binding.project_ref,task_id=f.binding.task_id,
            revision=1,owner_generation=f.binding.owner_generation,request_id=f.binding.request_id,
            native_task_id=41,phase="scheduled")
        msg=w.owner_claimed(f.header,f.reserved,r,c,native_ref=n)
        h=f.hx.claim(msg,now_ns=22,current=lambda *_:True)
        self.assertEqual(dict(h.native_ref),n);self.assertEqual(h.frame_hash,f.reserved["frame_hash"])
        bad=deepcopy(f.reserved);bad["frame_hash"]="0"*64
        with self.assertRaises(ValueError):w.proposal_receipt(f.header,bad,f.proposal)

    def test_old_C_exact_prior_requires_real_next_owner_not_relabel(self):
        f=fixture("C","t3","revise",oldc=True);r,a,c=claim(f)
        self.assertIsNone(w.fresh_c_claim(SimpleNamespace(decision=f.proposal.decision),c))
        self.assertEqual(a["direct_accept"]["task_id"],"e"*32)
        self.assertEqual(c.execution.native_task_id,41)
        bad=deepcopy(f.header);bad["direct_grant"]["prior_c"]["revision"]=7
        self.assertFalse(w.valid_header(bad))
        # Deferred is never claimed or a native input receipt.
        msg=w.owner_claimed(f.header,f.reserved,r,c,deferred=True)
        h=f.hx.claim(msg,now_ns=22,current=lambda *_:True)
        self.assertTrue(h.deferred);self.assertIsNone(h.native_ref)

    def test_changed_manifest_scope_and_context_fail_before_provider(self):
        f=fixture()
        for mutate in (
            lambda h:h["targets"][1].update(dsh_session_ref="session-"+"3"*32),
            lambda h:h["targets"][1].update(revision=9),
            lambda h:h["targets"][1].update(allowed=[["D","continue"],["D","continue"]]),
            lambda h:h["targets"][1].update(alias="new"),
            lambda h:h["direct_grant"].update(dsh_configuration=None),
            lambda h:h["direct_grant"].update(allowed=[["A",None]]),
            lambda h:h.update(v=True),lambda h:h.update(task_id="z"*32),
            lambda h:h.update(authority_epoch=8),lambda h:h.update(target_set_hash="0"*64)):
            bad=deepcopy(f.header);mutate(bad);self.assertFalse(w.valid_header(bad))
        for raw in (f.req["context"].replace("目标乙","其他"),f.req["context"]+" ",
                    '{"targets":[]}',f.req["context"].replace('"alias":"t1"','"alias":"t2"')):
            with self.assertRaises(ValueError):w.bind_targets(f.header,f.binding,raw)
        self.assertFalse(w.valid_request_wire({**f.req,"v":1}))

    def test_no_model_terminal_no_receipt_and_a_or_d_has_no_input(self):
        f=fixture(valid=False);self.assertIsNone(f.proposal)
        with self.assertRaises(ValueError):w.proposal_receipt(f.header,f.reserved,None)
        f=fixture("A");r,a,c=claim(f)
        with self.assertRaises(ValueError):w.owner_claimed(f.header,f.reserved,r,c,native_ref={})

    def test_tampered_terminal_or_accept_or_claim_never_dispatches(self):
        for mutate in (
            lambda m:m.update(target_alias="t2"),lambda m:m.update(receipt_hash="0"*64),
            lambda m:m.update(target_set_hash="0"*64),lambda m:m.update(nonce="0"*64),
            lambda m:m["execution_ref"].update(task_id="e"*32),
            lambda m:m["execution_ref"].update(revision=7),
            lambda m:m["execution_ref"].update(dsh_session_ref="session-"+"2"*32),
            lambda m:m.update(dsh_session_ref="session-"+"2"*32)):
            f=fixture(alias="t1");r,a,c=claim(f)
            reply=w.owner_claimed(f.header,f.reserved,r,c)
            mutate(reply);self.assertIsNone(f.hx.claim(reply,now_ns=22,current=lambda *_:True))
        f=fixture(alias="t1");r=w.proposal_receipt(f.header,f.reserved,f.proposal)
        r["target_alias"]="new"
        self.assertIsNone(f.hx.accept(r,now_ns=20,current=lambda *_:True))

    def test_authority_changes_stale_deadline_and_no_repeat(self):
        f=fixture();r=w.proposal_receipt(f.header,f.reserved,f.proposal)
        self.assertIsNone(f.hx.accept(r,now_ns=20,current=lambda *_:False))
        self.assertIsNone(f.hx.accept(r,now_ns=20,current=lambda *_:True))
        f=fixture();r,a,c=claim(f);reply=w.owner_claimed(f.header,f.reserved,r,c)
        self.assertIsNone(f.hx.claim(reply,now_ns=1000,current=lambda *_:True))
        f=fixture();r,a,c=claim(f);reply=w.owner_claimed(f.header,f.reserved,r,c)
        self.assertIsNone(f.hx.claim(reply,now_ns=22,current=lambda *_:False))
        self.assertIsNone(f.hx.claim(reply,now_ns=23,current=lambda *_:True))

    def test_v2_signature_exact_and_old_c_retention_fields_are_bound(self):
        e=env(c=True);g=grant(e);g["target_signature"]="b"*64
        h=w.reserve_message(e,request_seq=1,clock_ref="local",direct=g)
        self.assertTrue(w.valid_header(h))
        for bad in (None,"B"*64,"",True):
            x=deepcopy(h);x["direct_grant"]["target_signature"]=bad
            self.assertFalse(w.valid_header(x))
        x=deepcopy(h);x["direct_grant"]["screen"]="selected-window";self.assertFalse(w.valid_header(x))
        f=fixture("C","t3","continue",oldc=True);r,a,c=claim(f)
        self.assertTrue(w.valid_request_wire(a));self.assertEqual(a["direct_accept"]["retained_final"],"a"*64)
        bad=deepcopy(a);bad["direct_accept"]["retained_final"]="bad"
        self.assertFalse(w.valid_request_wire(bad))
        bad=deepcopy(a);bad["target_alias"]="new";self.assertFalse(w.valid_request_wire(bad))
        deferred=w.owner_claimed(f.header,f.reserved,r,c,deferred=True)
        reobserve={k:v for k,v in deferred.items() if k!="local_only"}
        reobserve.update(op="reobserve",status="ready",retained_final="a"*64,frame_hash="c"*64)
        self.assertTrue(w.valid_reply_wire(reobserve));self.assertFalse(v1.valid_reply_wire(reobserve))
        for field in ("target_alias","execution_ref","receipt_hash","target_set_hash"):
            bad=deepcopy(reobserve);bad.pop(field);self.assertFalse(w.valid_reply_wire(bad))
        f=fixture("C","new","new");r,a,c=claim(f);bad=deepcopy(a);bad["direct_accept"]["retained_final"]="a"*64
        self.assertFalse(w.valid_request_wire(bad))
        f=fixture("A");r,a,c=claim(f);bad=deepcopy(a);bad["direct_accept"]["retained_final"]="a"*64
        self.assertFalse(w.valid_request_wire(bad))
        f=fixture("C","t3","continue",oldc=True)
        r=w.proposal_receipt(f.header,f.reserved,f.proposal)
        plain=f.hx.accept(r,now_ns=20,current=lambda *_:True)
        local=f.turn.claim(grant_for_old_c(f),now_ns=21,target_current=lambda *_:True,frame_current=lambda *_:True)
        no_token=w.owner_claimed(f.header,f.reserved,r,local,deferred=True)
        self.assertIsNone(f.hx.claim(no_token,now_ns=22,current=lambda *_:True))

    def test_v2_computer_state_exact_claim_metadata_not_unsolicited_v1(self):
        f=fixture("C","new","new");r,a,c=claim(f)
        n=dict(profile_ref=f.binding.profile_ref,project_ref=f.binding.project_ref,task_id=f.binding.task_id,
            revision=1,owner_generation=f.binding.owner_generation,request_id=f.binding.request_id,
            native_task_id=41,phase="scheduled")
        claimed=w.owner_claimed(f.header,f.reserved,r,c,native_ref=n)
        state={k:v for k,v in claimed.items() if k not in ("local_only","dsh_session_ref")}
        state.update(op="computer_state",status="verified")
        self.assertTrue(w.valid_reply_wire(state));self.assertFalse(v1.valid_reply_wire(state))
        for field in ("target_set_hash","target_alias","execution_ref","receipt_hash"):
            bad=deepcopy(state);bad.pop(field);self.assertFalse(w.valid_reply_wire(bad))
        bad=deepcopy(state);bad["native_ref"]["task_id"]="other";self.assertFalse(w.valid_reply_wire(bad))

    def test_no_wrong_frame_or_revision_fabrication(self):
        f=fixture("C","t3","continue",oldc=True);r,a,c=claim(f)
        n=dict(profile_ref=f.binding.profile_ref,project_ref=f.binding.project_ref,
            task_id=c.execution.task_id,revision=c.execution.revision,
            owner_generation=f.binding.owner_generation,request_id=f.binding.request_id,
            native_task_id=42,phase="scheduled")
        with self.assertRaises(ValueError):w.owner_claimed(f.header,f.reserved,r,c,native_ref=n)
        n["native_task_id"]=41
        msg=w.owner_claimed(f.header,f.reserved,r,c,native_ref=n)
        self.assertIsNotNone(f.hx.claim(msg,now_ns=22,current=lambda *_:True))

if __name__=="__main__":unittest.main()
