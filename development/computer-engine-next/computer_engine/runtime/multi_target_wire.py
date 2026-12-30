"""Explicit v2 multi-target messages on the *same* authenticated first lane.

These helpers authenticate nothing on their own. The existing Host/native
private pipe must have authenticated the peer, generation and exact original
reservation before either side invokes them. No provider call, Session, input
or alternate owner. A verified claim is only local admission, not an effect.

V1 stays unchanged. V2 requires explicit negotiated capability at both ends.
There is no v2 -> v1 retry, downgrade, or reconstructed execution Binding.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, dataclass, field
import json
from threading import Lock

from .first_decision_ipc import (
    BASE,FIELDS,CONTEXT_BYTES,digest,exact,hex64,strict_pairs,text_hash,
    valid_header as v1_header,valid_request_wire as v1_request,
    valid_reply_wire as v1_reply,valid_direct_accept,valid_native_c_ref,DIRECT_RANGES,valid_direct_grant,
)
from .multi_target_route import (
    ExecutionTarget,ExecutionRef,TargetSet,TargetClaim,TargetProposal,MAX_TARGETS,
    _digest,
)
from .unified_route import Binding,ClaimedDecision,_line,_uint,_nonfinite

# The original authenticated native event lane is unchanged. Version 2 is
# explicitly negotiated at that lane, not accepted by a v1-only executable.
VERSION=2
V2_BASE=BASE|{"target_set_hash"}
V2_HEADER_KEYS={"targets","target_set_hash"}
TARGET_FIELDS={"alias","task_id","revision","allowed","prior_revision",
               "native_task_id","dsh_session_ref","context_hash","context_allowed"}
EXECUTION_FIELDS={"profile_ref","project_ref","task_id","revision","owner_generation",
                  "request_id","prior_revision","native_task_id","dsh_session_ref"}


def model_context(envelope:TargetSet):
    if type(envelope) is not TargetSet:raise ValueError("exact target set required")
    return json.dumps(envelope.model_context(),ensure_ascii=False,separators=(",",":"),allow_nan=False)


def _manifest_digest(header):
    h=header
    # Same canonical material as TargetSet.target_set_hash, available before
    # plaintext input. Frame provenance is separately bound by reserved hash.
    return _digest(dict(v=2,profile_ref=h["profile_ref"],project_ref=h["project_ref"],
        request_id=h["request_id"],utterance_id=h["utterance_id"],utterance_revision=h["utterance_revision"],
        source_epoch=h["source_epoch"],authority_epoch=h["authority_epoch"],owner_generation=h["owner_generation"],
        source=h["source"],provider_name=h["provider_name"],deadline_ns=h["deadline_ns"],
        candidate_task_id=h["task_id"],candidate_revision=h["revision"],text_hash=h["text_hash"],
        targets=h["targets"]))


def _target_from_manifest(row,context=None):
    if (not exact(row,TARGET_FIELDS) or not hex64(row["context_hash"])
            or type(row["context_allowed"]) is not bool or type(row["allowed"]) is not list
            or not row["allowed"] or len(row["allowed"])>4
            or any(type(p) is not list or len(p)!=2 or any(type(x) is not str for x in p) for p in row["allowed"])):
        raise ValueError("invalid manifest row")
    allowed=frozenset(tuple(p) for p in row["allowed"])
    if row["allowed"]!=sorted([list(x) for x in allowed]):
        raise ValueError("noncanonical or duplicate target relation")
    if (not row["context_allowed"] or row["alias"]=="new") and row["context_hash"]!=text_hash(""):
        raise ValueError("context not permitted for target")
    if context is not None and text_hash(context,CONTEXT_BYTES)!=row["context_hash"]:
        raise ValueError("target context changed")
    return ExecutionTarget(row["alias"],row["task_id"],row["revision"],allowed,
        row["prior_revision"],row["native_task_id"],row["dsh_session_ref"],
        "" if context is None else context,row["context_allowed"])


def _legacy_header(h):
    # Reuse all original scope/identity/TTL bounds structurally. A v2 prior
    # C ref may belong to a selected OLD target, not the fresh base Binding.
    # Validate that separately, never reinterpret base as old task.
    return {**{k:v for k,v in h.items() if k not in V2_HEADER_KEYS|{"direct_grant"}},"v":1}


def _legacy_message(m):
    removed={"target_set_hash","target_alias","execution_ref","transition","retained_goal_deadline_ns","overlay_count","overlay_presented"}
    if m.get("op") in ("claimed","deferred","computer_state","reobserve"):removed.add("receipt_hash")
    if m.get("op")=="computer_state":removed.add("goal_feedback")
    legacy={**{k:v for k,v in m.items() if k not in removed},"v":1}
    a=legacy.get("direct_accept")
    if type(a) is dict and "transition" in a:
        legacy["direct_accept"]={k:v for k,v in a.items() if k not in
                                 {"transition","retained_final","retained_goal_deadline_ns"}}
    return legacy


def _allowed(targets):
    return {("A",None)}|{pair for t in targets for pair in t.allowed}


def valid_header(value):
    try:
        if (type(value) is not dict or type(value.get("v")) is not int or value["v"]!=VERSION
                or value.get("context_allowed") is not True or not hex64(value.get("target_set_hash"))
                or type(value.get("targets")) is not list or len(value["targets"])>MAX_TARGETS
                or type(value.get("direct_grant")) is not dict or not v1_header(_legacy_header(value))
                or value["revision"]!=1 or value["dsh_session_ref"] is not None):return False
        targets=tuple(_target_from_manifest(r) for r in value["targets"])
        base=Binding(**{k:value[k] for k in FIELDS},final_text="validate")
        TargetSet(base,targets)  # uniqueness, exact candidate, one old C owner
        g=value["direct_grant"]
        grant_keys={"configuration","dsh_configuration","screen","input","allowed"}
        if (not valid_direct_grant(g) or not grant_keys<=set(g) or not set(g)<=grant_keys|{"prior_c","target_signature","c3_new_goal","c3_reobserve_new","c3_resume_suspended","c3_voice_generation","c3_intent_plan","c3_intent_generation","c3_previous_context"}
                or "target_signature" in g and (g["screen"]!="selected-display" or not hex64(g["target_signature"]))
                or not hex64(g["configuration"])
                or g["dsh_configuration"] is not None and not hex64(g["dsh_configuration"])
                or g["screen"] not in DIRECT_RANGES or g["input"] not in DIRECT_RANGES
                or DIRECT_RANGES.index(g["input"])>DIRECT_RANGES.index(g["screen"])
                or value["want_frame"]!=(g["screen"]!="none")
                or base.provider_name!="deepseek:deepseek-flash"
                or "c3_voice_generation" in g and base.source!="voice"
                or type(g["allowed"]) is not list
                or any(type(x) is not list or len(x)!=2 for x in g["allowed"])
                or len(g["allowed"])!=len(_allowed(targets))
                or {tuple(x) for x in g["allowed"]}!=_allowed(targets)
                or g["input"]=="none" and any(r=="C" for r,_ in _allowed(targets))
                or g["dsh_configuration"] is None and any(r=="D" for r,_ in _allowed(targets))):
            return False
        prior=[t for t in targets if t.native_task_id is not None]
        if "prior_c" in g:
            r=g["prior_c"]
            if not valid_native_c_ref(r) or r["request_id"]==base.request_id:return False
            if "c3_reobserve_new" in g:
                if (prior or len(targets)!=1 or targets[0].alias!="new" or r["task_id"]==base.task_id
                        or (r["profile_ref"],r["project_ref"],r["owner_generation"])!=(
                            base.profile_ref,base.project_ref,base.owner_generation)):return False
            else:
                if len(prior)!=1:return False
                t=prior[0]
                if (r["task_id"],r["revision"],r["native_task_id"],r["profile_ref"],r["project_ref"],r["owner_generation"])!=(
                    t.task_id,t.prior_revision,t.native_task_id,base.profile_ref,base.project_ref,base.owner_generation):
                    return False
                if "c3_new_goal" in g and {t.alias for t in targets}!={"new","t1"}:return False
                if "c3_resume_suspended" in g and (base.source!="voice" or len(targets)!=1
                        or t.alias!="t1" or t.allowed!=frozenset({("C","continue")})):return False
        elif prior:return False  # no old native target from bare ID
        return value["target_set_hash"]==_manifest_digest(value)
    except (ValueError,TypeError,UnicodeError,KeyError,AttributeError,RecursionError):return False


def reserve_message(envelope:TargetSet,*,request_seq,clock_ref,direct):
    if type(envelope) is not TargetSet or envelope.request.frame_identity is not None:
        raise ValueError("Host prebound v2 target set, not fabricated native frame")
    b=envelope.request
    context=model_context(envelope)
    r={"v":VERSION,"op":"reserve",**{k:getattr(b,k) for k in FIELDS},
       "text_hash":text_hash(b.final_text),"context_hash":text_hash(context,CONTEXT_BYTES),
       "context_allowed":True,"want_frame":direct["screen"]!="none","clock_ref":clock_ref,
       "request_seq":request_seq,"direct_grant":deepcopy(direct),
       "targets":[t.manifest() for t in envelope.targets],"target_set_hash":envelope.target_set_hash}
    if not valid_header(r):raise ValueError("invalid prebound v2 reserve")
    return r


def bind_targets(header,binding,context):
    """Reconstruct the manifest with the actual *original* owner Binding.

    Before any model send, compare exact plaintext to signed digest. The
    trusted owner constructs the Binding with its actual reserved frame.
    This function preserves that precise object. Context sent to model
    contains only provided aliases, allowed pairs and approved text.
    """
    if (not valid_header(header) or type(binding) is not Binding
            or any(getattr(binding,k)!=header[k] for k in FIELDS)
            or text_hash(binding.final_text)!=header["text_hash"]
            or text_hash(context,CONTEXT_BYTES)!=header["context_hash"]
            or binding.frame_identity is not None and not header["want_frame"]):
        raise ValueError("changed v2 input")
    obj=json.loads(context,object_pairs_hook=strict_pairs,parse_constant=_nonfinite)
    if (not exact(obj,{"targets"}) or type(obj["targets"]) is not list
            or len(obj["targets"])!=len(header["targets"])):
        raise ValueError("context manifest mismatch")
    targets=[]
    for row,shown in zip(header["targets"],obj["targets"]):
        if (not (exact(shown,{"alias","allowed"}) or exact(shown,{"alias","allowed","context"}))
                or shown["alias"]!=row["alias"] or shown["allowed"]!=row["allowed"]
                or "context" in shown and (type(shown["context"]) is not str or not shown["context"])):
            raise ValueError("context exposes unreserved target")
        targets.append(_target_from_manifest(row,shown.get("context","")))
    result=TargetSet(binding,tuple(targets))
    if (result.target_set_hash!=header["target_set_hash"] or model_context(result)!=context):
        raise ValueError("noncanonical or changed target set")
    return result


def valid_v2_direct_accept(a):
    if valid_direct_accept(a):return True
    try:
        fields={"transition","retained_final","retained_goal_deadline_ns"}
        return (type(a) is dict and fields<=set(a) and a["route"]=="C" and a["relation"]=="new"
                and type(a["transition"]) is str and a["transition"] in ("replace","queue","suspend")
                and hex64(a["retained_final"]) and _uint(a["retained_goal_deadline_ns"],1)
                and valid_direct_accept({k:v for k,v in a.items() if k not in fields}))
    except (TypeError,ValueError,KeyError):return False

def valid_request_wire(value):
    try:
        if type(value) is not dict or type(value.get("v")) is not int or value["v"]!=VERSION:return False
        op=value.get("op")
        if op=="reserve":return valid_header(value)
        if not hex64(value.get("target_set_hash")):return False
        if op=="accept":
            fields=V2_BASE|{"receipt_hash","direct_accept"}
            a=value.get("direct_accept")
            if not valid_v2_direct_accept(a):return False
            if "transition" in a:
                if value.get("target_alias")!="new":return False
            elif "retained_final" in a and (a["route"]!="C" or a["relation"] not in ("continue","revise")
                    or value.get("target_alias")=="new"):return False
            if a["route"]=="A":return exact(value,fields) and v1_request(_legacy_message(value))
            return (exact(value,fields|{"target_alias"}) and _alias(value["target_alias"])
                    and v1_request(_legacy_message(value)))
        if op=="pause":
            return exact(value,V2_BASE) and v1_request(_legacy_message(dict(value,op="cancel")))
        fields=V2_BASE|({"text","context"} if op=="request" else set())
        return op in ("request","cancel") and exact(value,fields) and v1_request(_legacy_message(value))
    except (ValueError,TypeError,KeyError,UnicodeError):return False


def _alias(value):
    # Use the same syntax as ExecutionTarget; do not allow arbitrary refs.
    return type(value) is str and (value=="new" or
           value.startswith("t") and len(value) in (2,3) and value[1:].isascii()
           and value[1:].isdigit() and value[1]!="0")


def _ref_valid(value,route,request_id):
    if not exact(value,EXECUTION_FIELDS):return False
    r=value
    if (not all(_line(r[k],512,token=True) for k in ("profile_ref","task_id","request_id"))
            or r["request_id"]!=request_id or not _uint(r["revision"],1)
            or not _uint(r["owner_generation"]) or
            r["project_ref"] is not None and not _line(r["project_ref"],512,token=True)):
        return False
    prior=r["prior_revision"]
    if prior is None:
        return r["revision"]==1 and r["native_task_id"] is None and r["dsh_session_ref"] is None
    if not _uint(prior,1) or r["revision"]!=prior+1:return False
    if route=="C":return _uint(r["native_task_id"],1) and r["dsh_session_ref"] is None
    s=r["dsh_session_ref"]
    return r["native_task_id"] is None and type(s) is str and s.startswith("session-") and len(s)==40 and all(c in "0123456789abcdef" for c in s[8:])


def valid_reply_wire(value):
    try:
        if (type(value) is not dict or type(value.get("v")) is not int or value["v"]!=VERSION
                or not hex64(value.get("target_set_hash"))):return False
        op=value.get("op");route=value.get("route")
        if "goal_feedback" in value:
            import unicodedata
            f=value["goal_feedback"]
            if (op!="computer_state" or route!="C" or value.get("status")!="verified" or type(f) is not str
                    or not 0<len(f)<=512 or f!=f.strip() or len(f.encode("utf-8"))>2048
                    or any(unicodedata.category(c)[0]=="C" or c in "\u2028\u2029" for c in f)):return False
        transition=value.get("transition")
        # A strictly returned C goal whose visual action failed local
        # validation is semantic-only. It cannot produce accept_message or
        # a native action claim, and preserves the actual blocked status.
        if op=="receipt" and value.get("status")=="blocked_visual" and route=="C":
            fields=V2_BASE|{"status","model_terminal","route","relation","goal","target_alias"}
            if "transition" in value:fields=fields|{"transition"}
            plain={k:v for k,v in value.items() if k not in ("route","relation","goal","target_alias","transition")}
            return (exact(value,fields) and value.get("model_terminal") is True and _alias(value.get("target_alias"))
                    and value.get("relation") in ("new","continue","revise")
                    and (value["target_alias"]=="new")==(value["relation"]=="new")
                    and _line(value.get("goal"),4096)
                    and ("transition" not in value or transition=="replace" and value["target_alias"]=="new")
                    and v1_reply(_legacy_message(plain)))
        if "transition" in value and (type(transition) is not str or transition not in ("replace","queue","suspend")
                or route!="C" or value.get("target_alias")!="new"
                or op not in ("receipt","deferred","reobserve")
                or op=="receipt" and (value.get("status")!="completed" or value.get("relation")!="new")):
            return False
        if ("retained_goal_deadline_ns" in value)!=(transition is not None and op in ("deferred","reobserve")):
            return False
        if "retained_goal_deadline_ns" in value and not _uint(value["retained_goal_deadline_ns"],1):return False
        if "overlay_count" in value:
            from .answer_overlay import MAX_LINES
            if (op!="receipt" or route!="A" or value.get("status")!="completed"
                    or value.get("disposition")!="ready"
                    or type(value["overlay_count"]) is not int or not 1<=value["overlay_count"]<=MAX_LINES):
                return False
        if "overlay_presented" in value:
            if (op!="claimed" or route!="A"
                    or type(value["overlay_presented"]) is not bool):return False
        extra={"target_alias","execution_ref"} & set(value)
        if op in ("claimed","deferred","computer_state","reobserve") and not hex64(value.get("receipt_hash")):return False
        if op not in ("claimed","deferred","computer_state","reobserve") and "receipt_hash" in value:return False
        if op=="receipt" and value.get("status")=="completed" and route in ("C","D"):
            if extra!={"target_alias"} or not _alias(value["target_alias"]):return False
        elif op in ("claimed","deferred","computer_state","reobserve") and route in ("C","D"):
            if (extra!={"target_alias","execution_ref"} or not _alias(value["target_alias"])
                    or not _ref_valid(value["execution_ref"],route,value.get("request_id"))
                    or (value["target_alias"]=="new")!=(value["execution_ref"]["prior_revision"] is None)):
                return False
            r=value["execution_ref"]
            if op in ("deferred","reobserve") and (route!="C" or
                    (r["prior_revision"] is None)!=(transition is not None)):return False
            if op in ("claimed","computer_state"):
                if op=="computer_state" and route!="C":return False
                if route=="D" and value.get("dsh_session_ref")!=r["dsh_session_ref"]:return False
                if route=="C":
                    n=value.get("native_ref")
                    if not valid_native_c_ref(n) or any(n[k]!=r[k] for k in (
                        "task_id","revision","profile_ref","project_ref","owner_generation","request_id")):
                        return False
                    if r["native_task_id"] is not None and n["native_task_id"]!=r["native_task_id"]:return False
        elif extra or op in ("computer_state","reobserve"):return False
        legacy=_legacy_message(value)
        if op=="receipt" and route=="A" and value.get("status")=="completed" and value.get("disposition") in ("pause","end"):
            legacy["disposition"]="ready"
        # Only this v2 new C terminal wire may express clean retirement
        # without independent visual outcome. The v1 enum remains unchanged.
        if op=="computer_state" and value.get("status") in ("goal_paused","interrupted"):
            # C3 logical goal is paused, NOT visually complete or input-ready.
            # Keep all original v2 C execution/receipt bindings; Host checks
            # exact C3 selected capability. Legacy v1 enum unchanged.
            if route!="C":return False
            legacy["status"]="unknown"
        if op=="computer_state" and value.get("status")=="retired_unknown":
            if route!="C" or value["target_alias"]!="new" or value["execution_ref"]["prior_revision"] is not None:return False
            legacy["status"]="unknown"
        return v1_reply(legacy)
    except (ValueError,TypeError,KeyError,UnicodeError):return False


def _base(header,reserved,op):
    if (not valid_header(header) or not valid_reply_wire(reserved)
            or reserved["op"]!="reserved" or reserved["request_id"]!=header["request_id"]
            or reserved["target_set_hash"]!=header["target_set_hash"]
            or reserved["header_hash"]!=digest(header)
            or reserved["frame_hash"] is not None and not header["want_frame"]):
        raise ValueError("unbound reserve receipt")
    return {**{k:reserved[k] for k in V2_BASE},"op":op}


def request_message(header,reserved,binding,context):
    bind_targets(header,binding,context)
    return {**_base(header,reserved,"request"),"text":binding.final_text,"context":context}


def cancel_message(header,reserved):
    return _base(header,reserved,"cancel")

def pause_message(header,reserved):
    return _base(header,reserved,"pause")


def owner_reserved(header,*,nonce,frame_hash,max_tokens):
    if not valid_header(header):raise ValueError("invalid v2 reserve")
    r={"v":VERSION,"op":"reserved","request_id":header["request_id"],"nonce":nonce,
        "header_hash":digest(header),"target_set_hash":header["target_set_hash"],
        "frame_hash":frame_hash,"max_tokens":max_tokens}
    _base(header,r,"reserved")
    return r


def owner_reply(header,reserved,op,**data):
    r={**_base(header,reserved,op),**data}
    if not valid_reply_wire(r) or any(r[k]!=v for k,v in _base(header,reserved,op).items()):
        raise ValueError("invalid bound v2 reply")
    return r


def execution_ref(envelope,alias):
    t=envelope.target(alias);b=envelope.request
    if t is None:raise ValueError("unreserved alias")
    return ExecutionRef(b.profile_ref,b.project_ref,t.task_id,t.revision,b.owner_generation,
        b.request_id,t.prior_revision,t.native_task_id,t.dsh_session_ref)


def _target_row(header,receipt):
    route,rel=receipt["route"],receipt.get("relation")
    if route=="A":return None
    row=next((x for x in header["targets"] if x["alias"]==receipt["target_alias"]),None)
    if row is None or [route,rel] not in row["allowed"]:raise ValueError("unreserved selected target/relation")
    return row


def accept_message(header,reserved,receipt,*,retained_final=None,retained_goal_deadline_ns=None):
    base=_base(header,reserved,"accept")
    if (not valid_reply_wire(receipt) or any(receipt.get(k)!=v for k,v in
            {**base,"op":"receipt"}.items()) or receipt["status"]!="completed"):
        raise ValueError("unbound completed result")
    row=_target_row(header,receipt);g=header["direct_grant"]
    route,rel=receipt["route"],receipt.get("relation")
    if route=="A" and receipt.get("disposition") in ("pause","end"):
        # Bind semantic control to the authenticated exact prior manifest,
        # never to model-supplied native IDs or a generic A grant.
        prior=next((t for t in header["targets"] if t["alias"]=="t1"),None)
        c3_control=(header["source"]=="voice" and "c3_voice_generation" in g
                    or header["source"]=="text" and g.get("c3_new_goal") is True)
        if (not c3_control or not valid_native_c_ref(g.get("prior_c")) or prior is None
                or prior["native_task_id"]!=g["prior_c"]["native_task_id"]
                or reserved["frame_hash"] is None or g["input"]!="selected-display"):
            raise ValueError("exact C3 voice goal control authority required")
    if "overlay_count" in receipt and (reserved["frame_hash"] is None or g["screen"]!="selected-display"
            or g["input"]!="selected-display"):raise ValueError("answer overlay requires exact selected display")
    if [route,rel] not in g["allowed"] or route=="C" and reserved["frame_hash"] is None:
        raise ValueError("route not granted")
    direct={"route":route,"relation":rel,"task_id":header["task_id"] if row is None else row["task_id"],
        "revision":header["revision"] if row is None else row["revision"],
        "authority_epoch":header["authority_epoch"],"frame_hash":reserved["frame_hash"],
        "configuration":g["configuration"],"dsh_configuration":g["dsh_configuration"]}
    transition=receipt.get("transition")
    marked=(g.get("c3_new_goal") is True and route=="C" and rel=="new" and row is not None and row["alias"]=="new")
    if marked!=(transition is not None):raise ValueError("exact reviewed C3 new goal transition required")
    if marked:
        if (not hex64(retained_final) or not _uint(retained_goal_deadline_ns,1)
                or not valid_native_c_ref(g.get("prior_c"))):
            raise ValueError("C3 new goal requires actual retained final and deadline")
        direct.update(transition=transition,retained_final=retained_final,retained_goal_deadline_ns=retained_goal_deadline_ns)
    elif retained_goal_deadline_ns is not None:raise ValueError("unexpected C3 retention")
    elif retained_final is not None:
        if (route!="C" or rel not in ("continue","revise") or row is None or row["native_task_id"] is None
                or not hex64(retained_final) or not valid_native_c_ref(g.get("prior_c"))):
            raise ValueError("retention requires exact old C target")
        direct["retained_final"]=retained_final
    if not valid_v2_direct_accept(direct):raise ValueError("invalid exact selected grant")
    r={**base,"receipt_hash":digest(receipt),"direct_accept":direct}
    if row is not None:r["target_alias"]=row["alias"]
    if not valid_request_wire(r):raise ValueError("invalid direct accept")
    return r


def blocked_visual_goal_receipt(header,reserved,proposal):
    if type(proposal) is not TargetProposal or proposal.route!="C" or proposal.envelope.target_set_hash!=header["target_set_hash"]:
        raise ValueError("unbound blocked C goal")
    d=proposal.decision
    if d.binding is not proposal.envelope.request or d.binding.frame_identity is None:
        raise ValueError("wrong blocked goal source")
    bind_targets(header,d.binding,model_context(proposal.envelope))
    if reserved["frame_hash"]!=digest(asdict(d.binding.frame_identity)):
        raise ValueError("wrong blocked goal frame")
    attrs=dict(status="blocked_visual",model_terminal=True,route="C",relation=d.relation,goal=d.goal,target_alias=proposal.alias)
    if proposal.transition is not None:attrs["transition"]=proposal.transition
    result=owner_reply(header,reserved,"receipt",**attrs)
    row=_target_row(header,result);g=header["direct_grant"]
    if (row is None or ["C",d.relation] not in g["allowed"] or bool(proposal.transition)!=bool(g.get("c3_new_goal") is True and proposal.alias=="new")):
        raise ValueError("blocked semantic target not in current grant")
    return result


def proposal_receipt(header,reserved,proposal):
    """Owner's same strict completed model proposal; no raw C action on wire."""
    if type(proposal) is not TargetProposal or proposal.envelope.target_set_hash!=header["target_set_hash"]:
        raise ValueError("unbound model proposal")
    d=proposal.decision
    if d.binding is not proposal.envelope.request:raise ValueError("wrong original Binding")
    # Verify exact reserve/text/context hashes, including real owner frame.
    bind_targets(header,d.binding,model_context(proposal.envelope))
    if reserved["frame_hash"]!=(None if d.binding.frame_identity is None else digest(asdict(d.binding.frame_identity))):
        raise ValueError("model proposal not from exact reserved frame")
    attrs=dict(status="completed",model_terminal=True,route=d.route)
    if d.route=="A":
        attrs.update(disposition=d.disposition,answer=d.answer)
        if proposal.answer_overlay:attrs["overlay_count"]=len(proposal.answer_overlay)
    elif d.route in ("C","D"):
        attrs.update(relation=d.relation,goal=d.goal,target_alias=proposal.alias)
        if d.route=="C":
            attrs["proposal_hash"]=text_hash(d.proposal,2048)
            if proposal.transition is not None:attrs["transition"]=proposal.transition
    else:raise ValueError("unknown route")
    r=owner_reply(header,reserved,"receipt",**attrs)
    if proposal.transition is not None:
        # Owner receipt is not yet user retention. Check exact target/route
        # now; actual accept must carry independently retained final+deadline.
        row=_target_row(header,r);g=header["direct_grant"]
        if (g.get("c3_new_goal") is not True or row is None or row["alias"]!="new"
                or d.relation!="new" or d.route!="C" or ["C","new"] not in g["allowed"]
                or reserved["frame_hash"] is None or not valid_reply_wire(r)):
            raise ValueError("unbound C3 new transition proposal")
    else:accept_message(header,reserved,r) # reject absent actual C frame, wrong alias
    return r


def owner_claimed(header,reserved,receipt,claim,*,native_ref=None,deferred=False,retained_goal_deadline_ns=None,overlay_presented=None):
    """Only after same native parser's real one-use TargetClaim/actual C schedule."""
    if type(claim) is not TargetClaim or claim.proposal.envelope.target_set_hash!=header["target_set_hash"]:
        raise ValueError("actual local target claim required")
    if proposal_receipt(header,reserved,claim.proposal)!=receipt:
        raise ValueError("changed claimed proposal")
    route=claim.proposal.route
    attrs={"route":route,"local_only":True,"receipt_hash":digest(receipt)}
    if route=="A":
        if claim.target is not None or native_ref is not None or deferred:raise ValueError("A has no target")
        if "overlay_count" in receipt:
            if type(overlay_presented) is not bool:raise ValueError("actual presentation result required")
            attrs["overlay_presented"]=overlay_presented
        elif overlay_presented is not None:raise ValueError("unexpected presentation result")
        return owner_reply(header,reserved,"claimed",dsh_session_ref=None,**attrs)
    if claim.target is not claim.proposal.envelope.target(claim.proposal.alias) or claim.execution is None:
        raise ValueError("wrong actual target")
    attrs.update(target_alias=claim.target.alias,execution_ref=asdict(claim.execution))
    if deferred:
        if route!="C" or native_ref is not None:raise ValueError("only actual C deferred")
        if claim.proposal.transition is not None:
            if not _uint(retained_goal_deadline_ns,1):raise ValueError("retained new goal deadline required")
            attrs.update(transition=claim.proposal.transition,retained_goal_deadline_ns=retained_goal_deadline_ns)
        elif retained_goal_deadline_ns is not None:raise ValueError("unexpected retained goal deadline")
        return owner_reply(header,reserved,"deferred",**attrs)
    attrs["dsh_session_ref"]=claim.execution.dsh_session_ref
    if route=="C":attrs["native_ref"]=native_ref
    elif native_ref is not None:raise ValueError("D no native task")
    return owner_reply(header,reserved,"claimed",**attrs)


def fresh_c_claim(result,claim):
    """Lossless legacy C/new adapter. Never relabel an old execution Binding."""
    if (type(claim) is not TargetClaim or claim.proposal.route!="C" or claim.proposal.relation!="new"
            or claim.target is None or claim.target.alias!="new" or claim.execution is None
            or claim.proposal.decision is not result.decision
            or claim.request_binding is not result.decision.binding
            or (claim.execution.task_id,claim.execution.revision)!=(claim.request_binding.task_id,claim.request_binding.revision)
            or any(getattr(claim.execution,k) is not None for k in ("prior_revision","native_task_id","dsh_session_ref"))):
        return None
    return ClaimedDecision(claim.proposal.decision)


@dataclass(frozen=True,slots=True,init=False,repr=False)
class VerifiedTargetReceipt:
    """One trusted Host lane's local claim fact, not a new model result."""
    request_binding:Binding=field(repr=False)
    envelope:TargetSet=field(repr=False)
    target:ExecutionTarget|None
    execution:ExecutionRef|None
    route:str
    relation:str|None
    goal:str|None=field(repr=False)
    answer:str|None=field(repr=False)
    disposition:str|None
    frame_hash:str|None
    receipt_hash:str
    native_ref:tuple|None
    deferred:bool
    retained_final:str|None=field(repr=False)
    retained_goal_deadline_ns:int|None=None
    transition:str|None=None
    overlay_presented:bool=False


class HostTargetTransaction:
    """State for one *existing* admitted HostFirstTicket, not a task registry.

    Parent ingress retains its real FIFO/current authority/nonce/highwater.
    This adapter may see only authenticated messages for that exact ticket.
    It sends no messages on its own, supplies no grants, and never creates a
    new target after model output. A callback must check current authority
    before acceptance AND before consumption of a claimed receipt.
    """
    def __init__(self,envelope,header):
        if (type(envelope) is not TargetSet or envelope.request.frame_identity is not None
                or not valid_header(header)):
            raise ValueError("exact original Host envelope required")
        rebuilt=bind_targets(header,envelope.request,model_context(envelope))
        if rebuilt!=envelope:raise ValueError("changed target set")
        self.envelope=envelope;self._header=deepcopy(header)
        self._reserved=self._receipt=self._accepted=None
        self._state="new";self._lock=Lock();self._frame_renewed=False

    def request(self,reserved):
        with self._lock:
            if self._state!="new":raise ValueError("reserve already spent")
            self._state="spent"
            reserved=deepcopy(reserved)
            r=request_message(self._header,reserved,self.envelope.request,model_context(self.envelope))
            self._reserved=deepcopy(reserved);self._state="requested"
            return r

    def renew_unsent_frame(self,reserved):
        """One authenticated owner re-reserve, before route or stream data.
        Neither request text, targets, deadline nor permissions can change.
        """
        with self._lock:
            old=self._reserved
            if (self._state!="requested" or self._frame_renewed or old is None
                    or not self._header["want_frame"] or old["frame_hash"] is None
                    or reserved.get("frame_hash") in (None,old["frame_hash"])
                    or reserved.get("nonce")==old["nonce"] or reserved.get("max_tokens")!=old["max_tokens"]):
                raise ValueError("unexpected pre-stream frame renewal")
            reserved=deepcopy(reserved)
            r=request_message(self._header,reserved,self.envelope.request,model_context(self.envelope))
            self._reserved=reserved;self._frame_renewed=True
            return r

    def blocked_goal(self,receipt,*,now_ns,current):
        # Consume an authenticated strict C semantic result, never create
        # an accept message, native reference, physical claim or re-run of
        # the original user final.
        with self._lock:
            if self._state!="requested":return None
            self._state="checking"
        try:
            if (not valid_reply_wire(receipt) or receipt.get("status")!="blocked_visual" or receipt.get("route")!="C"
                    or any(receipt.get(k)!=v for k,v in _base(self._header,self._reserved,"receipt").items())
                    or self._reserved["frame_hash"] is None or not _uint(now_ns) or now_ns>=self.envelope.request.deadline_ns
                    or not callable(current)):return None
            row=_target_row(self._header,receipt);g=self._header["direct_grant"]
            relation=receipt["relation"];alias=receipt["target_alias"];target=self.envelope.target(alias)
            if (target is None or row is None or ["C",relation] not in g["allowed"]
                    or bool(receipt.get("transition"))!=bool(g.get("c3_new_goal") is True and alias=="new")
                    or current(self.envelope,target,"C",relation) is not True):return None
            return target,relation,receipt["goal"]
        except Exception:return None
        finally:self.retire()

    def accept(self,receipt,*,now_ns,current,retain=None,retained_final=None,retained_goal_deadline_ns=None):
        with self._lock:
            if self._state!="requested":return None
            self._state="checking"
        try:
            receipt=deepcopy(receipt)
            if retain is not None and retained_final is not None:
                self.retire();return None
            transition=receipt.get("transition")
            if transition is not None:
                # Validate authenticated receipt identity before caller is
                # asked to retain new independent goal. No fake old native id.
                if (not valid_reply_wire(receipt) or any(receipt.get(k)!=v
                        for k,v in _base(self._header,self._reserved,"receipt").items())
                        or receipt.get("status")!="completed"
                        or self._header["direct_grant"].get("c3_new_goal") is not True):
                    self.retire();return None
                _target_row(self._header,receipt)
            else:a=accept_message(self._header,self._reserved,receipt,retained_final=retained_final,
                                  retained_goal_deadline_ns=retained_goal_deadline_ns)
            t=None if receipt["route"]=="A" else self.envelope.target(receipt["target_alias"])
            if (not _uint(now_ns) or now_ns>=self.envelope.request.deadline_ns or not callable(current)
                    or current(self.envelope,t,receipt["route"],receipt.get("relation")) is not True):
                self.retire();return None
            if transition is not None:
                if retain is not None:
                    kept=retain(self.envelope,t,receipt["route"],receipt["relation"],transition)
                    if type(kept) is not tuple or len(kept)!=2:self.retire();return None
                    retained_final,retained_goal_deadline_ns=kept
                if (not _uint(retained_goal_deadline_ns,1) or now_ns>=retained_goal_deadline_ns):
                    self.retire();return None
                a=accept_message(self._header,self._reserved,receipt,retained_final=retained_final,
                                 retained_goal_deadline_ns=retained_goal_deadline_ns)
            elif retain is not None and receipt["route"]=="C" and t is not None and t.native_task_id is not None:
                token=retain(self.envelope,t,receipt["route"],receipt["relation"])
                if not hex64(token):self.retire();return None
                a=accept_message(self._header,self._reserved,receipt,retained_final=token)
            with self._lock:
                if self._state!="checking":return None
                self._receipt=deepcopy(receipt);self._accepted=deepcopy(a);self._state="accepted"
            return a
        except (ValueError,TypeError,KeyError):
            self.retire();return None
        except Exception:
            self.retire();return None

    def claim(self,reply,*,now_ns,current):
        with self._lock:
            if self._state!="accepted":return None
            self._state="claiming";r=self._receipt
        try:
            reply=deepcopy(reply)
            op=reply.get("op")
            if (op not in ("claimed","deferred") or not valid_reply_wire(reply)
                    or any(reply.get(k)!=v for k,v in _base(self._header,self._reserved,op).items())
                    or reply["route"]!=r["route"] or reply.get("target_alias")!=r.get("target_alias")
                    or ("overlay_presented" in reply)!=("overlay_count" in r)
                    or reply.get("transition")!=r.get("transition")
                    or reply.get("retained_goal_deadline_ns")!=self._accepted["direct_accept"].get("retained_goal_deadline_ns")
                    or r.get("transition") is not None and op!="deferred"
                    or reply.get("receipt_hash")!=self._accepted["receipt_hash"]
                    or op=="deferred" and not hex64(self._accepted["direct_accept"].get("retained_final"))
                    or not _uint(now_ns) or now_ns>=self.envelope.request.deadline_ns or not callable(current)):
                return None
            t=None if r["route"]=="A" else self.envelope.target(r["target_alias"])
            ref=None if t is None else execution_ref(self.envelope,t.alias)
            if (reply.get("execution_ref")!=(None if ref is None else asdict(ref))
                    or current(self.envelope,t,r["route"],r.get("relation")) is not True):
                return None
            n=reply.get("native_ref")
            fields=dict(request_binding=self.envelope.request,envelope=self.envelope,target=t,execution=ref,
                route=r["route"],relation=r.get("relation"),goal=r.get("goal"),answer=r.get("answer"),
                disposition=r.get("disposition"),frame_hash=self._reserved["frame_hash"],
                receipt_hash=self._accepted["receipt_hash"],
                native_ref=None if n is None else tuple(sorted(n.items())),deferred=op=="deferred",
                retained_final=self._accepted["direct_accept"].get("retained_final"),
                retained_goal_deadline_ns=self._accepted["direct_accept"].get("retained_goal_deadline_ns"),
                transition=r.get("transition"),overlay_presented=reply.get("overlay_presented",False))
            with self._lock:
                if self._state!="claiming":return None
                self._state="spent"
                out=object.__new__(VerifiedTargetReceipt)
                for k,v in fields.items():object.__setattr__(out,k,v)
                return out
        except Exception:return None
        finally:self.retire()

    def retire(self):
        with self._lock:self._state="spent"
