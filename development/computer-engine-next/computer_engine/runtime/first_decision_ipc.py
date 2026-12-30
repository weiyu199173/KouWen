"""One first-decision transaction on the original authenticated owner IPC.

The existing native owner/paired Host authenticates the pipe. Nonces and
hashes below bind a request, not an alternative authentication mechanism.
No socket, credential access, provider selection, DSH Session, Brain launch
during routing, image transfer to Host, or input. An absent actual keyless
provider reservation rejects; this module cannot create one.
"""
from __future__ import annotations

import asyncio
from copy import deepcopy
import inspect
from dataclasses import asdict, dataclass, field
from hashlib import sha256
import json
import re
import secrets

from freefall.providers.openai_compatible import OpenAICompatibleProvider
from .first_decision import FirstDecisionAttempt, FirstDecisionResult, CONTEXT_BYTES
from .frame_contract import FrameIdentity
from .unified_route import Authority, Binding

EVENT = "kouwen.first.v1"
MAX_ACTIVE = 8
MAX_TTL_NS = 60_000_000_000
FIELDS = ("profile_ref","task_id","revision","utterance_id","utterance_revision",
          "source_epoch","authority_epoch","owner_generation","request_id","provider_name",
          "deadline_ns","source","project_ref","dsh_session_ref")
BASE = {"v","op","request_id","nonce","header_hash"}


def digest(value):
    return sha256(json.dumps(value,ensure_ascii=False,allow_nan=False,sort_keys=True,
                             separators=(",",":")).encode()).hexdigest()


TEXT_BYTES=16384


def text_hash(value, cap=TEXT_BYTES):
    if type(value) is not str or len(value.encode()) > cap or "\x00" in value:
        raise ValueError("invalid bounded input")
    return sha256(value.encode()).hexdigest()


class FirstReplyQueue(asyncio.Queue):
    """Bounded single-loop FirstReply FIFO, lossless adjacent A deltas.

    Real short token fragments may reach the local owner in a burst after
    an otherwise fully verified SSE response. Queue capacity should bound
    actual pending payload/control records, not token fragmentation. Merge
    only an adjacent provisional *text* delta for the exact same envelope;
    never reorder, replace or merge route hints, terminals, Stop/claim or
    any request/nonce/target change. No timer, extra model call or dropped
    character. The original full stream/body and terminal hash validators
    remain authoritative on both ends.
    """
    MERGE_BYTES=4096

    @staticmethod
    def _delta(value):
        if type(value) is not dict or value.get("op")!="provisional" or type(value.get("delta")) is not str:return False
        # Restrict to the existing v1/v2 typed response, not arbitrary dicts.
        version=value.get("v")
        if type(version) is not int:return False
        fields=BASE|{"delta"} if version==1 else BASE|{"delta","target_set_hash"} if version==2 else None
        return fields is not None and set(value)==fields and bool(value["delta"])

    def put_nowait(self,item):
        # asyncio.Queue owns the same single-loop FIFO. Replacing an already
        # queued last item does not create a new queue slot or wakeup; the
        # outstanding get notification/accounting for that slot is retained.
        if self._delta(item) and self.qsize():
            previous=self._queue[-1]
            if self._delta(previous) and set(previous)==set(item) and all(previous[k]==v for k,v in item.items() if k!="delta"):
                try:
                    left,right=previous["delta"],item["delta"]
                    if (len(left.encode("utf-8"))+len(right.encode("utf-8"))<=self.MERGE_BYTES
                            and "\x00" not in left and "\x00" not in right):
                        self._queue[-1]=dict(previous,delta=left+right)
                        return True
                except (KeyError,UnicodeError):pass
        super().put_nowait(item)
        return False


def exact(value, fields):
    return type(value) is dict and set(value) == set(fields)


def hex64(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}",value) is not None


def strict_pairs(pairs):
    result={}
    for k,v in pairs:
        if k in result:raise ValueError("duplicate first request field")
        result[k]=v
    return result


DIRECT_RANGES=("none","selected-window","selected-display")
DIRECT_ROUTES=frozenset({("A",None),*((r,rel) for r in ("C","D") for rel in ("new","continue","revise"))})
GRANT_FIELDS={"configuration","dsh_configuration","screen","input","allowed"}
ACCEPT_FIELDS={"route","relation","task_id","revision","authority_epoch","frame_hash","configuration","dsh_configuration"}

def direct_grant(configuration,dsh_configuration,screen,input_scope,allowed,*,prior_c=None,target_signature=None,
                 c3_new_goal=False,c3_reobserve_new=None,c3_resume_suspended=None,c3_voice_generation=None,c3_intent_plan=None,c3_intent_generation=None,c3_previous_context=None):
    g=dict(configuration=configuration,dsh_configuration=dsh_configuration,screen=screen,input=input_scope,
           allowed=[[r,rel] for r,rel in sorted(allowed,key=lambda x:(x[0],x[1] or ""))])
    if prior_c is not None:g["prior_c"]=dict(prior_c)
    if target_signature is not None:g["target_signature"]=target_signature
    if type(c3_new_goal) is not bool:raise ValueError("typed C3 new goal flag required")
    if c3_new_goal:g["c3_new_goal"]=True
    if c3_reobserve_new is not None:g["c3_reobserve_new"]=c3_reobserve_new
    if c3_resume_suspended is not None:g["c3_resume_suspended"]=c3_resume_suspended
    if c3_voice_generation is not None:g["c3_voice_generation"]=c3_voice_generation
    if c3_intent_plan is not None:g["c3_intent_plan"]=c3_intent_plan
    if c3_intent_generation is not None:g["c3_intent_generation"]=c3_intent_generation
    if c3_previous_context is not None:g["c3_previous_context"]=c3_previous_context
    if not valid_direct_grant(g):raise ValueError("exact direct scope required")
    return g

def valid_direct_grant(g):
    try:
        if (type(g) is not dict or not GRANT_FIELDS<=set(g) or not set(g)<=GRANT_FIELDS|{"prior_c","target_signature","c3_new_goal","c3_reobserve_new","c3_resume_suspended","c3_voice_generation","c3_intent_plan","c3_intent_generation","c3_previous_context"}
                or "c3_new_goal" in g and (g["c3_new_goal"] is not True or "c3_reobserve_new" in g or "c3_resume_suspended" in g
                                           or "prior_c" not in g or g["screen"]!="selected-display"
                                           or g["input"]!="selected-display")
                or "c3_reobserve_new" in g and (not hex64(g["c3_reobserve_new"]) or "prior_c" not in g or "c3_resume_suspended" in g
                                                or g["screen"]!="selected-display" or g["input"]!="selected-display")
                or "c3_resume_suspended" in g and (not hex64(g["c3_resume_suspended"]) or "prior_c" not in g
                    or g["screen"]!="selected-display" or g["input"]!="selected-display"
                    or not hex64(g.get("target_signature")) or g["dsh_configuration"] is not None)
                or "c3_voice_generation" in g and (type(g["c3_voice_generation"]) is not int or not 1<=g["c3_voice_generation"]<2**63
                    or g["screen"]!="selected-display" or g["input"]!="selected-display"
                    or not hex64(g.get("target_signature")) or g["dsh_configuration"] is not None)
                or "c3_intent_plan" in g and (type(g["c3_intent_plan"]) is not str
                    or g["c3_intent_plan"] not in ("new","continue","revise") or "c3_reobserve_new" in g or "c3_resume_suspended" in g
                    or g["screen"]!="selected-display" or g["input"]!="selected-display" or not hex64(g.get("target_signature"))
                    or g["dsh_configuration"] is not None)
                or "c3_intent_generation" in g and (type(g["c3_intent_generation"]) is not int or not 0<g["c3_intent_generation"]<2**63
                    or g["screen"]!="selected-display" or g["input"]!="selected-display" or g["dsh_configuration"] is not None or not hex64(g.get("target_signature")))
                or "c3_previous_context" in g and ("c3_intent_generation" not in g or type(g["c3_previous_context"]) is not str
                    or not 0<len(g["c3_previous_context"].encode())<=CONTEXT_BYTES or "\x00" in g["c3_previous_context"])
                or "prior_c" in g and not valid_native_c_ref(g["prior_c"])
                or "target_signature" in g and (g["screen"]!="selected-display" or not hex64(g["target_signature"]))
                or not hex64(g["configuration"])
                or g["dsh_configuration"] is not None and not hex64(g["dsh_configuration"])
                or g["screen"] not in DIRECT_RANGES or g["input"] not in DIRECT_RANGES
                or DIRECT_RANGES.index(g["input"])>DIRECT_RANGES.index(g["screen"])
                or type(g["allowed"]) is not list or not 1<=len(g["allowed"])<=7):return False
        pairs=[]
        for row in g["allowed"]:
            if type(row) is not list or len(row)!=2 or tuple(row) not in DIRECT_ROUTES:return False
            pairs.append(tuple(row))
        return (len(set(pairs))==len(pairs) and ("A",None) in pairs
                and ("c3_intent_plan" not in g or ("C",g["c3_intent_plan"]) in pairs and not any(r=="D" for r,_ in pairs))
                and ("c3_new_goal" not in g or ("C","new") in pairs and ("C","continue") in pairs and ("C","revise") in pairs
                     and not any(r=="D" for r,_ in pairs))
                and ("c3_reobserve_new" not in g or set(pairs)=={("A",None),("C","new")})
                and ("c3_resume_suspended" not in g or set(pairs)=={("A",None),("C","continue")})
                and (g["input"]!="none" or not any(r=="C" for r,_ in pairs))
                and (g["dsh_configuration"] is not None or not any(r=="D" for r,_ in pairs)))
    except (ValueError,TypeError):return False

def valid_direct_accept(a):
    try:
        return ((exact(a,ACCEPT_FIELDS) or exact(a,ACCEPT_FIELDS|{"retained_final"}) and hex64(a["retained_final"])
                    and a["route"]=="C" and a["relation"] in ("continue","revise")) and (a["route"],a["relation"]) in DIRECT_ROUTES
                and type(a["task_id"]) is str and 0<len(a["task_id"].encode())<=512
                and not any(c.isspace() or ord(c)<32 for c in a["task_id"])
                and type(a["revision"]) is int and 1<=a["revision"]<2**63
                and type(a["authority_epoch"]) is int and 0<=a["authority_epoch"]<2**63
                and (a["frame_hash"] is None or hex64(a["frame_hash"]))
                and hex64(a["configuration"])
                and (a["dsh_configuration"] is None or hex64(a["dsh_configuration"])))
    except (ValueError,TypeError,UnicodeError):return False

def direct_accept_payload(header,reserved,receipt,*,retained_final=None):
    g=header.get("direct_grant")
    if not valid_direct_grant(g):raise ValueError("direct authority unavailable")
    route,rev=receipt["route"],receipt.get("relation")
    if [route,rev] not in g["allowed"]:raise ValueError("unapproved route")
    a=dict(route=route,relation=rev,task_id=header["task_id"],revision=header["revision"],
        authority_epoch=header["authority_epoch"],frame_hash=reserved["frame_hash"],
        configuration=g["configuration"],dsh_configuration=g["dsh_configuration"])
    if retained_final is not None:
        if not valid_native_c_ref(g.get("prior_c")):raise ValueError("retained final lacks exact prior C")
        a["retained_final"]=retained_final
    if not valid_direct_accept(a):raise ValueError("direct accept unavailable")
    return a

def valid_header(value):
    base={"v","op",*FIELDS,"text_hash","context_hash","context_allowed","want_frame","clock_ref","request_seq"}
    if (not (exact(value,base) or exact(value,base|{"direct_grant"}))
            or type(value["v"]) is not int or value["v"]!=1 or value["op"]!="reserve"
            or type(value["request_seq"]) is not int or not 1<=value["request_seq"]<2**63
            or type(value["request_id"]) is not str
            or not re.fullmatch("[0-9a-f]{24,64}",value["request_id"])
            or not hex64(value["text_hash"]) or not hex64(value["context_hash"])
            or type(value["context_allowed"]) is not bool or type(value["want_frame"]) is not bool
            or type(value["clock_ref"]) is not str or not re.fullmatch("[A-Za-z0-9._:-]{1,128}",value["clock_ref"])
            or not value["context_allowed"] and value["context_hash"]!=text_hash("")):
        return False
    if "direct_grant" in value:
        g=value["direct_grant"]
        prior=g.get("prior_c") if type(g) is dict else None
        if prior is not None and (not valid_native_c_ref(prior) or any(prior[k]!=value[k] for k in ("profile_ref","task_id","project_ref","owner_generation"))
                or prior["revision"]+1!=value["revision"] or prior["request_id"]==value["request_id"]):return False
        if (not valid_direct_grant(g) or {"c3_new_goal","c3_reobserve_new","c3_resume_suspended","c3_voice_generation","c3_intent_plan","c3_intent_generation","c3_previous_context"}&set(g)
                or value["provider_name"]!="deepseek:deepseek-flash"
                or value["want_frame"]!=(g["screen"]!="none")):return False
    try:
        Binding(**{k:value[k] for k in FIELDS},final_text="validation")
        return True
    except (ValueError,TypeError,UnicodeError):
        return False


def valid_request_wire(value):
    """Structural check at the existing private App pipe; owner checks grant."""
    try:
        if type(value) is not dict or type(value.get("v")) is not int or value["v"]!=1:return False
        op=value.get("op")
        if op=="reserve":return valid_header(value)
        if (not BASE <= set(value) or type(value.get("request_id")) is not str
                or not re.fullmatch("[0-9a-f]{24,64}",value["request_id"])
                or not hex64(value["nonce"]) or not hex64(value["header_hash"])):return False
        if op=="request" and exact(value,BASE|{"text","context"}):
            text_hash(value["text"]);text_hash(value["context"],CONTEXT_BYTES)
            return bool(value["text"].strip())
        if op=="accept":
            fields=BASE|{"receipt_hash"}
            return ((exact(value,fields) or exact(value,fields|{"direct_accept"}) and valid_direct_accept(value["direct_accept"]))
                    and hex64(value["receipt_hash"]))
        return op=="cancel" and exact(value,BASE)
    except (ValueError,TypeError,UnicodeError):return False


NATIVE_C_REF_FIELDS={"profile_ref","task_id","project_ref","revision","owner_generation","native_task_id","request_id","phase"}
def valid_native_c_ref(value):
    try:
        return exact(value,NATIVE_C_REF_FIELDS) and value["phase"]=="scheduled" and type(value["native_task_id"]) is int and 0<value["native_task_id"]<2**63 and type(value["revision"]) is int and 0<value["revision"]<2**63 and type(value["owner_generation"]) is int and 0<value["owner_generation"]<2**63 and all(type(value[k]) is str and 0<len(value[k].encode())<=512 and not any(c.isspace() or ord(c)<32 for c in value[k]) for k in ("profile_ref","task_id","request_id")) and (value["project_ref"] is None or type(value["project_ref"]) is str and 0<len(value["project_ref"].encode())<=512 and not any(c.isspace() or ord(c)<32 for c in value["project_ref"]))
    except (TypeError,ValueError,UnicodeError):return False

def valid_reply_wire(value):
    """Typed private reply envelope, not authority or an effect receipt."""
    try:
        if (type(value) is not dict or type(value.get("v")) is not int or value["v"]!=1
                or type(value.get("request_id")) is not str
                or not re.fullmatch("[0-9a-f]{24,64}",value["request_id"])
                or not hex64(value.get("header_hash"))):return False
        op=value.get("op")
        if op=="unavailable":return exact(value,BASE-{"nonce"})
        if not BASE<=set(value) or not hex64(value.get("nonce")):return False
        if op=="computer_state":
            return (exact(value,BASE|{"route","status","native_ref"}) and value["route"]=="C"
                    and value["status"] in ("running","verified","unknown","stopped","handoff")
                    and valid_native_c_ref(value["native_ref"])
                    and value["native_ref"]["request_id"]==value["request_id"])
        if op=="reobserve":
            return (exact(value,BASE|{"route","status","retained_final","frame_hash"}) and value["route"]=="C"
                    and hex64(value["retained_final"]) and (value["status"]=="ready" and hex64(value["frame_hash"])
                         or value["status"]=="unverified" and value["frame_hash"] is None))
        if op=="reserved":
            return (exact(value,BASE|{"frame_hash","max_tokens"})
                    and (value["frame_hash"] is None or hex64(value["frame_hash"]))
                    and type(value["max_tokens"]) is int and 1<=value["max_tokens"]<=16384)
        if op in ("submitted","retired"):
            return exact(value,BASE|{"local_only"}) and value["local_only"] is True
        if op=="provisional":
            if exact(value,BASE|{"route"}):return value["route"] in ("A","C","D")
            if not exact(value,BASE|{"delta"}):return False
            text_hash(value["delta"])
            return bool(value["delta"])
        if op=="deferred":
            return exact(value,BASE|{"route","local_only"}) and value["route"]=="C" and value["local_only"] is True
        if op=="claimed":
            fields=BASE|{"route","dsh_session_ref","local_only"}
            return ((exact(value,fields) or exact(value,fields|{"native_ref"}) and value["route"]=="C" and valid_native_c_ref(value["native_ref"]))
                    and value["route"] in ("A","C","D") and value["local_only"] is True
                    and (value["dsh_session_ref"] is None or value["route"]=="D"
                         and type(value["dsh_session_ref"]) is str and 0<len(value["dsh_session_ref"])<=512
                         and not any(c.isspace() or ord(c)<32 for c in value["dsh_session_ref"])))
        if op!="receipt" or type(value.get("model_terminal")) is not bool:return False
        common=BASE|{"status","model_terminal"}
        if value.get("status")!="completed":
            return (exact(value,common) and value["status"] in ("unknown","not_admitted","blocked_visual")
                    and (not value["model_terminal"] or value["status"]=="blocked_visual"))
        if value["model_terminal"] is not True:return False
        r=value.get("route")
        if r=="A":
            if not exact(value,common|{"route","disposition","answer"}) or value["disposition"] not in ("ready","clarify"):return False
            text_hash(value["answer"])
            return bool(value["answer"].strip())
        if r not in ("C","D"):return False
        fields=common|{"route","relation","goal"}|({"proposal_hash"} if r=="C" else set())
        if not exact(value,fields) or value["relation"] not in ("new","continue","revise"):return False
        text_hash(value["goal"],4096)
        return bool(value["goal"].strip()) and (r!="C" or hex64(value["proposal_hash"]))
    except (ValueError,TypeError,UnicodeError):return False


def reserve_message(binding: Binding, context="", *, request_seq, clock_ref, context_allowed=False, want_frame=False, direct=None):
    """Host sends only identity and digests at reserve. Frame stays owner-side."""
    if type(binding) is not Binding:
        raise ValueError("exact Host binding required")
    r={"v":1,"op":"reserve",**{k:getattr(binding,k) for k in FIELDS},
       "text_hash":text_hash(binding.final_text),"context_hash":text_hash(context,CONTEXT_BYTES),
       "context_allowed":context_allowed,"want_frame":want_frame,"clock_ref":clock_ref,"request_seq":request_seq}
    if direct is not None:r["direct_grant"]=direct
    if not valid_header(r):
        raise ValueError("invalid first reserve")
    return r


def _base(header,reserved,op):
    if (not valid_header(header)
            or not exact(reserved,BASE|{"frame_hash","max_tokens"})
            or type(reserved["v"]) is not int or reserved["v"]!=1 or reserved["op"]!="reserved"
            or reserved["request_id"]!=header["request_id"] or not hex64(reserved["nonce"])
            or reserved["header_hash"]!=digest(header)
            or type(reserved["max_tokens"]) is not int or not 1<=reserved["max_tokens"]<=16384
            or reserved["frame_hash"] is not None and
               (not header["want_frame"] or not hex64(reserved["frame_hash"]))):
        raise ValueError("unbound first reserve receipt")
    return {"v":1,"op":op,"request_id":reserved["request_id"],
            "nonce":reserved["nonce"],"header_hash":reserved["header_hash"]}


def request_message(header,reserved,text,context=""):
    r=_base(header,reserved,"request")
    if text_hash(text)!=header["text_hash"] or text_hash(context,CONTEXT_BYTES)!=header["context_hash"]:
        raise ValueError("input changed after reserve")
    return {**r,"text":text,"context":context}


def accept_message(header,reserved,receipt,*,retained_final=None):
    """Only a currently authoritative Host may send this acknowledgement.

    Completion is a model proposal, not a DSH session or verified input.
    """
    base=_base(header,reserved,"accept")
    expected={**base,"op":"receipt"}
    if (type(receipt) is not dict or any(receipt.get(k)!=v for k,v in expected.items())
            or receipt.get("status")!="completed" or receipt.get("model_terminal") is not True):
        raise ValueError("unbound first result")
    r=receipt.get("route")
    fields=BASE|{"status","model_terminal","route"}
    if r=="A":
        fields|={"disposition","answer"}
        answer=receipt.get("answer")
        if receipt.get("disposition") not in ("ready","clarify") or type(answer) is not str or not answer.strip():
            raise ValueError("invalid A proposal")
        text_hash(answer)
    elif r in ("C","D"):
        fields|={"goal","relation"}
        goal=receipt.get("goal")
        if receipt.get("relation") not in ("new","continue","revise") or type(goal) is not str or not goal.strip():
            raise ValueError("invalid task proposal")
        text_hash(goal,4096)
        if r=="C":
            fields|={"proposal_hash"}
            if reserved["frame_hash"] is None or not hex64(receipt.get("proposal_hash")):
                raise ValueError("no bound C image")
    else:
        raise ValueError("invalid route")
    if not exact(receipt,fields):
        raise ValueError("unexpected first receipt fields")
    result={**base,"receipt_hash":digest(receipt)}
    if "direct_grant" in header:result["direct_accept"]=direct_accept_payload(header,reserved,receipt,retained_final=retained_final)
    return result


def cancel_message(header,reserved):
    return _base(header,reserved,"cancel")


@dataclass(frozen=True,slots=True)
class OwnerReservation:
    """Actual existing configured provider/owner objects, never made by IPC.

    current(header,binding_or_none) rechecks actual pair/provider/lease/profile/
    task scope and reservation. authority(binding) returns live Host grant.
    make_attempt(binding,context,stop,consume_model,on_route,on_text) must
    construct the reviewed FirstDecisionAttempt on that very provider and
    existing owner. finish(kind) retires only this reservation, or transfers
    it to the actual C Brain. No fallback, copied API key or broad pair reset.
    """
    provider: OpenAICompatibleProvider = field(repr=False)
    session: object | None = field(repr=False)
    frame: FrameIdentity | None = field(repr=False)
    max_tokens: int
    context_allowed: bool
    current: object = field(repr=False)
    authority: object = field(repr=False)
    make_attempt: object = field(repr=False)
    finish: object = field(repr=False)
    accept_authority: object | None = field(default=None,repr=False)
    bind_transfer: object | None = field(default=None,repr=False)


@dataclass(slots=True)
class _Entry:
    header: dict
    reservation: OwnerReservation
    reserved: dict
    stop: asyncio.Event
    timer: object = None
    task: asyncio.Task | None = None
    binding: Binding | None = None
    attempt: FirstDecisionAttempt | None = None
    result: FirstDecisionResult | None = None
    receipt: dict | None = None
    state: str = "reserved"
    consumed: bool = False
    execution_barrier: object = None
    previous_nonce: str | None = None # accepts only exact Stop, never an old request/claim


class FirstOwnerIPC:
    """Serialized original owner event lane. emit queues existing IPC events.

    prepare(header) verifies the immutable Host request_id/sequence/deadline
    reservation (never renew an old ID); it is the trusted *existing* official/provider lease
    reservation, not a new model or credential lookup. It may return None.
    accept_c(result,claim,execution_barrier) installs the original SessionSeed on the sole
    native Brain through the original task lifecycle; it may not run the
    model again. A/D claims leave DSH Session creation to the original Host.
    """

    def __init__(self,*,session,generation,clock_ref,now_ns,channel_current,prepare,emit,accept_c,multi_target=False,cancel_transferred=None,pending_frame_wait=None,supersede_unsent=None,fence_new_intent=None):
        if (type(generation) is not int or generation<0 or type(clock_ref) is not str
                or not re.fullmatch("[A-Za-z0-9._:-]{1,128}",clock_ref) or
                type(multi_target) is not bool or cancel_transferred is not None and not callable(cancel_transferred)
                or fence_new_intent is not None and not callable(fence_new_intent)
                or not all(callable(f) for f in (now_ns,channel_current,prepare,emit,accept_c))):
            raise ValueError("authenticated owner generation required")
        self.session,self.generation,self.clock_ref=session,generation,clock_ref
        self._now,self._channel,self._prepare=now_ns,channel_current,prepare
        self._emit,self._accept_c=emit,accept_c
        self._multi_target=multi_target
        self._cancel_transferred=cancel_transferred
        self._pending_frame_wait=pending_frame_wait
        self._supersede_unsent=supersede_unsent
        self._fence_new_intent=fence_new_intent
        self._transfer_stops=set()
        self._c3_claim_jobs={}
        self._c3_claim_lock=asyncio.Lock()
        self._active={}
        self._seen={}
        self._observing=set()
        self._highwater=0  # trusted Host sequence for this owner generation
        self._closed=False

    def _live(self,e):
        try:
            now=self._now()
            return (not self._closed and not e.stop.is_set()
                    and self._active.get(e.header["request_id"]) is e
                    and self._channel() is True and type(now) is int
                    and 0<=now<e.header["deadline_ns"]
                    and e.reservation.current(dict(e.header),e.binding) is True)
        except Exception:
            return False

    def keyless_provider_ticket(self,provider,request_id):
        # Only the sole exact already consumed current model attempt may
        # ask the original authenticated provider relay. No new reservation.
        e=self._active.get(request_id)
        if (e is None or e.state!="running" or not e.consumed or not self._live(e)
                or e.binding is None or e.reservation.provider is not provider
                or e.header["v"]!=1 or e.header["want_frame"] is not False or e.binding.frame_identity is not None
                or e.reserved["frame_hash"] is not None):
            return None
        return dict(e.header),dict(e.reserved)

    def _retire(self,e,transfer=False):
        rid=e.header["request_id"]
        if self._active.get(rid) is not e:return False
        self._active.pop(rid)
        if e.timer is not None:e.timer.cancel()
        # Transfer must be attested by the actual reserved provider owner.
        # A failed/unknown transfer vetoes the installed seed locally; never
        # report C admitted or issue a second transfer/retirement.
        transferred=False
        if transfer:
            try:transferred=e.reservation.finish("transferred") is True
            except Exception:pass
        if transferred:
            # The old provider owner has really transferred its reservation.
            # Only now may the original scheduled Brain begin its first input.
            transferred=e.execution_barrier is not None and e.execution_barrier.release()
        if not transferred:
            e.stop.set()
            if e.result is not None and e.result.lease is not None:e.result.lease.cancel()
            if e.attempt is not None and e.attempt._lease is not None:e.attempt._lease.cancel()
            if e.execution_barrier is not None:
                try:e.execution_barrier.cancel()
                except Exception:pass
            if not transfer:
                try:e.reservation.finish("retired")
                except Exception:pass
        return transferred

    def _cancel(self,e):
        e.stop.set()
        # Retire a not-yet-entered claim worker rather than allowing a
        # canceled queued native claim to accumulate behind the allocator.
        claim=self._c3_claim_jobs.get(e.header["request_id"])
        if claim is not None and claim is not asyncio.current_task() and e.state=="await_claim":
            claim.cancel()
        # In-flight iterator observes Stop before any completion. Its actual
        # close path retains the lease until local retirement; no broad reset.
        if e.state!="running":self._retire(e)

    def _reply(self,e,op,**data):
        if e.header["v"]==2:
            from .multi_target_wire import owner_reply
            return owner_reply(e.header,e.reserved,op,**data)
        return {"v":1,"op":op,"request_id":e.reserved["request_id"],
                "nonce":e.reserved["nonce"],"header_hash":e.reserved["header_hash"],**data}

    def _c3_preallocation_retired(self,e,m):
        """Actual completed C decision, exact authenticated accept, no C
        scheduler invocation/transfer yet. This receipt does not attest old
        input release, goal effect, or any new allocation. It prevents a
        physical-frame/claim failure from occupying the Host model FIFO.
        """
        try:
            from .chained_trial import is_c3_trial
            rt=getattr(self.session,"_direct_owner_runtime",None)
            if (e.header.get("v")!=2 or not is_c3_trial(getattr(getattr(rt,"selection",None),"c_trial",None))
                    or e.state not in ("await_claim","claiming") or e.execution_barrier is not None
                    or e.receipt is None or e.receipt.get("route")!="C" or m.get("receipt_hash")!=digest(e.receipt)
                    or self._active.get(e.header["request_id"]) is not e or self._closed or self._channel() is not True):
                return None
            return self._reply(e,"retired",local_only=True)
        except Exception:return None

    def dispatch_c3_claim(self,value):
        # The existing authenticated session reader must not await a C
        # physical scheduler after the model's terminal receipt. Preserve
        # the original wire, exact entry and one native claim worker per
        # request. Actual physical scheduler remains serialized and must
        # independently verify every grant/lease/barrier before allocation.
        from .chained_trial import is_c3_trial
        from .multi_target_wire import valid_request_wire
        rt=getattr(self.session,"_direct_owner_runtime",None)
        if (self._closed or type(value) is not dict or value.get("v")!=2
                or value.get("op")!="accept" or not self._multi_target
                or not is_c3_trial(getattr(getattr(rt,"selection",None),"c_trial",None))
                or not valid_request_wire(value)):return False
        rid=value["request_id"];e=self._active.get(rid)
        if (e is None or e.receipt is None or not (e.receipt.get("route")=="C" or "overlay_count" in e.receipt)
                or value["receipt_hash"]!=digest(e.receipt)
                or any(value.get(k)!=e.reserved.get(k) for k in ("nonce","header_hash","target_set_hash"))):return False
        if rid in self._c3_claim_jobs:return True
        if e.state!="await_claim":return False
        # The original bounded _active ledger limits simultaneous workers.
        # A newer model can classify independently; only C allocation work
        # waits this lock. No extra provider POST or alternate execution.
        exact_request=deepcopy(value)
        async def run():
            try:
                if "overlay_count" in e.receipt:
                    # Display-only A never waits for the old physical scheduler.
                    reply=await self.receive(exact_request)
                    if reply is not None:self.publish_ack(reply)
                else:
                    async with self._c3_claim_lock:
                        reply=await self.receive(exact_request)
                        if reply is not None:self.publish_ack(reply)
            except asyncio.CancelledError:raise
            except Exception:
                # Existing exact retire/cancel semantics prove no success.
                # Do not manufacture local-only retirement after allocation.
                if self._active.get(rid) is e:self._cancel(e)
        job=asyncio.create_task(run())
        self._c3_claim_jobs[rid]=job
        def done(t):
            if self._c3_claim_jobs.get(rid) is t:self._c3_claim_jobs.pop(rid,None)
        job.add_done_callback(done)
        return True

    async def receive(self,value):
        if (type(value) is not dict or type(value.get("v")) is not int
                or value["v"] not in (1,2) or value["v"]==2 and not self._multi_target):
            raise ValueError("invalid or unnegotiated first IPC version")
        if value["v"]==2:
            from .multi_target_wire import valid_request_wire as validate,V2_BASE as base
            if not validate(value):raise ValueError("invalid exact v2 request")
        else:validate,base=valid_request_wire,BASE
        if value.get("op")=="reserve":
            return self._reserve(value)
        if not base <= set(value):
            raise ValueError("missing first IPC binding")
        rid=value["request_id"]
        if type(rid) is not str:return None
        e=self._active.get(rid)
        if e is None:
            # A real C can transfer immediately before its Host claim
            # arrives. The exact original cancel may follow that transfer.
            # Ask only the sole existing direct permit; a stale/replayed
            # or unrelated A/D request cannot touch another execution.
            if value.get("op")=="pause" and value["v"]==2 and exact(value,base):
                self._stop_transferred(value) # goal_paused only after actual owner observation
                return None
            if value.get("op")=="cancel" and exact(value,base) and self._stop_transferred(value):
                return {**value,"op":"retired","local_only":True}
            return None
        # Host Stop may cross the single local pre-POST frame renewal.
        # Both nonces name this exact input; the old nonce accepts only cancel.
        if (value.get("op")=="cancel" and exact(value,base) and e.previous_nonce is not None
                and value["nonce"]==e.previous_nonce and value["v"]==e.header["v"]
                and value["header_hash"]==e.reserved["header_hash"]
                and value.get("target_set_hash")==e.header.get("target_set_hash")):
            self._cancel(e)
            return self._reply(e,"retired",local_only=True)
        if (value["v"]!=e.header["v"] or value["nonce"]!=e.reserved["nonce"]
                or value["header_hash"]!=e.reserved["header_hash"]
                or value.get("target_set_hash")!=e.header.get("target_set_hash")):
            return None
        op=value["op"]
        if op=="cancel" and exact(value,base):
            self._cancel(e)
            return self._reply(e,"retired",local_only=True)
        if not self._live(e):
            reply=self._c3_preallocation_retired(e,value) if op=="accept" else None
            self._cancel(e)
            return reply
        if op=="request" and exact(value,base|{"text","context"}):
            return self._request(e,value)
        if op=="accept" and validate(value):
            return await (self._accept_multi(e,value) if value["v"]==2 else self._accept(e,value))
        return None

    def _wait_for_pending_frame(self,h):
        try:return self._pending_frame_wait(h) if self._pending_frame_wait is not None else None
        except Exception:return None

    def _enqueue_frame_wait(self,work):
        task=asyncio.create_task(work)
        self._observing.add(task);task.add_done_callback(self._observing.discard)

    def _reserve(self,h):
        is_multi=h.get("v")==2
        if is_multi:
            from .multi_target_wire import valid_header as validate
            if not self._multi_target or not validate(h):raise ValueError("unnegotiated v2 reserve")
        elif not valid_header(h):raise ValueError("invalid first reserve")
        h=deepcopy(h) if is_multi else dict(h)
        rid=h["request_id"]
        now=self._now()
        if (self._closed or self._channel() is not True or h["owner_generation"]!=self.generation
                or h["clock_ref"]!=self.clock_ref or type(now) is not int or not 0<h["deadline_ns"]-now<=MAX_TTL_NS
                or h["request_seq"]<=self._highwater):
            return None
        # Do not evict a still-current ID. An older sequence remains
        # rejected after expiry; the trusted Host also rejects repackaging
        # an old ID with a fresh sequence or deadline.
        for old in list(self._seen):
            if self._seen[old]<=now and old not in self._active:self._seen.pop(old)
        if rid in self._seen or rid in self._active:return None
        # A late reserve acknowledgement may arrive after its original
        # Host turn was withdrawn before it had a nonce to cancel. The
        # serial authenticated C3 Host is now offering a newer exact turn.
        # Only obsolete pre-model entries can be retired here; submitted,
        # claiming, transferred or physical work is never superseded by this.
        if self._supersede_unsent is not None:
            for previous in tuple(self._active.values()):
                try:
                    if (previous.header["request_seq"]<h["request_seq"]
                            and previous.state in ("reserved","request_wait_frame")
                            and not previous.consumed and previous.attempt is None
                            and previous.task is None and previous.result is None
                            and previous.receipt is None and previous.execution_barrier is None
                            and self._supersede_unsent(previous.header,h) is True):
                        self._retire(previous)
                except Exception:pass
        self._highwater=h["request_seq"]
        self._seen[rid]=h["deadline_ns"]
        if self._fence_new_intent is not None and "c3_intent_generation" in h.get("direct_grant",{}):
            try:current=self._fence_new_intent(h) is True
            except Exception:current=False
            if not current:
                # Exact authenticated PRE-REQUEST technical refusal. Never
                # an ambiguous POST or forged native action authorization.
                return {"v":2,"op":"unavailable","request_id":rid,"header_hash":digest(h),"target_set_hash":h["target_set_hash"]}
            # A stuck first HTTP stream must not retain the only pending
            # provider slot. A transferred job is outside this table. Leave
            # allocating claim workers to their own barrier and release path.
            for old in tuple(self._active.values()):
                prior=old.header.get("direct_grant",{}).get("c3_intent_generation")
                if (prior is not None and prior<h["direct_grant"]["c3_intent_generation"]
                        and old.state in ("running","await_claim") and old.execution_barrier is None):
                    if old.state=="await_claim":
                        self._cancel(old)  # queued, has not entered the allocator
                    else:
                        self._retire(old)
                        if old.task is not None:old.task.cancel()
        wait=self._wait_for_pending_frame(h)
        if callable(wait):
            # Keep reader free for the metadata message on this very
            # socket. The exact highwater identity was consumed once above.
            async def deferred():
                try:await wait()
                except Exception:pass
                if (not self._closed and self._channel() is True
                        and self._highwater==h["request_seq"] and self._now()<h["deadline_ns"]):
                    reply=self._open_entry(h)
                    if reply is not None:self.publish_ack(reply)
            self._enqueue_frame_wait(deferred())
            return None
        return self._open_entry(h)

    def _open_entry(self,h,*,previous=None):
        # Internal only. A second public reserve can never bypass highwater.
        # Renewal is available only on a proved unsent original v2 frame miss.
        rid=h["request_id"];is_multi=h.get("v")==2
        def unavailable():
            r={"v":h["v"],"op":"unavailable","request_id":rid,"header_hash":digest(h)}
            if is_multi:r["target_set_hash"]=h["target_set_hash"]
            return r
        if rid in self._active or len(self._active)>=MAX_ACTIVE:return unavailable()
        p=None
        try:
            p=self._prepare(dict(h))
            if (type(p) is not OwnerReservation or not isinstance(p.provider,OpenAICompatibleProvider)
                    or p.provider.name!=h["provider_name"] or p.provider.strict_action_stream is not True
                    or any(other.reservation.provider is p.provider for other in self._active.values())
                    or p.session is not self.session or type(p.max_tokens) is not int or not 1<=p.max_tokens<=16384
                    or type(p.context_allowed) is not bool or h["context_allowed"] and not p.context_allowed
                    or not all(callable(f) for f in (p.current,p.authority,p.make_attempt,p.finish))
                    or p.frame is not None and (not h["want_frame"] or type(p.frame) is not FrameIdentity
                       or p.frame.owner_generation!=self.generation or p.frame.clock_ref!=self.clock_ref or self.session is None
                       or p.provider.supports_images is not True)
                    or p.current(dict(h),None) is not True or self._closed or self._channel() is not True):
                raise ValueError("actual provider reservation unavailable")
            if "direct_grant" in h and not callable(p.accept_authority):raise ValueError("missing direct authority receiver")
            if is_multi:
                from .multi_target_wire import owner_reserved
                r=owner_reserved(h,nonce=secrets.token_hex(32),frame_hash=digest(asdict(p.frame)) if p.frame is not None else None,
                                 max_tokens=p.max_tokens)
            else:
                r={"v":1,"op":"reserved","request_id":rid,"nonce":secrets.token_hex(32),
                   "header_hash":digest(h),"frame_hash":digest(asdict(p.frame)) if p.frame is not None else None,
                   "max_tokens":p.max_tokens}
            if previous is not None:
                old=previous.reservation.frame
                if (previous.header!=h or not is_multi or previous.previous_nonce is not None
                        or type(old) is not FrameIdentity or type(p.frame) is not FrameIdentity
                        or p.frame.epoch!=old.epoch or p.frame.mapping!=old.mapping
                        or p.frame.frame_seq<=old.frame_seq or p.frame.captured_ns<=old.captured_ns
                        or p.max_tokens!=previous.reservation.max_tokens):
                    raise ValueError("no fresh same-scope frame for unsent turn")
            e=_Entry(h,p,r,asyncio.Event(),previous_nonce=previous.reserved["nonce"] if previous else None)
            self._active[rid]=e
            e.timer=asyncio.get_running_loop().call_later(max(0,h["deadline_ns"]-self._now())/1e9,self._cancel,e)
            return dict(r)
        except Exception:
            if type(p) is OwnerReservation and callable(p.finish):
                try:p.finish("retired")
                except Exception:pass
            if self._channel() is True:
                return unavailable()
            return None

    def _request(self,e,m,*,waited=False):
        if e.state!="reserved":return None
        # Header, nonce and exact final remain sealed during this short
        # transport wait. Never block the reader or replay a model request.
        if not waited:
            h=e.header
            try:
                exact_final=(text_hash(m["text"])==h["text_hash"] and text_hash(m["context"],CONTEXT_BYTES)==h["context_hash"])
            except Exception:exact_final=False
            wait=self._wait_for_pending_frame(h) if exact_final else None
            if callable(wait):
                e.state="request_wait_frame"
                message=dict(m)
                async def deferred():
                    try:await wait()
                    except Exception:pass
                    if self._active.get(e.header["request_id"]) is e and e.state=="request_wait_frame":
                        if self._live(e):
                            e.state="reserved"
                            reply=self._request(e,message,waited=True)
                            if reply is not None:self.publish_ack(reply)
                        else:
                            reply=self._reply(e,"receipt",status="not_admitted",model_terminal=False)
                            self._retire(e)
                            if not self._closed and self._channel() is True:self.publish_ack(reply)
                self._enqueue_frame_wait(deferred())
                return None
        exact_input=False
        try:
            h,p=e.header,e.reservation
            if text_hash(m["text"])!=h["text_hash"] or text_hash(m["context"],CONTEXT_BYTES)!=h["context_hash"]:
                raise ValueError("input changed")
            exact_input=True
            b=Binding(**{k:h[k] for k in FIELDS},final_text=m["text"],frame_identity=p.frame)
            e.binding=b
            targets=None
            if h["v"]==2:
                from .multi_target_wire import bind_targets
                targets=bind_targets(h,b,m["context"])
            if not self._live(e):raise ValueError("retired")
            def consume_model(bound,provider):
                if e.state!="running" or e.consumed or bound!=b or provider is not p.provider or not self._live(e):
                    return False
                e.consumed=True
                return True
            def progress(**kw):
                if e.state!="running" or not self._live(e):
                    e.stop.set();return
                try:self._emit(self._reply(e,"provisional",**kw))
                except Exception:e.stop.set()
            a=p.make_attempt(b,m["context"],e.stop,consume_model,
                             lambda value:progress(route=value),lambda value:progress(delta=value))
            if type(a) is FirstDecisionAttempt:e.attempt=a
            if (type(a) is not FirstDecisionAttempt or a.binding!=b or a.provider is not p.provider
                    or a.session is not p.session or a._stop is not e.stop or a._reserve is not consume_model
                    or a._cap!=p.max_tokens or a.target_set!=targets
                    or targets is not None and a.target_set.request is not b or not self._live(e)):
                raise ValueError("wrong actual attempt")
            e.state="running"
            e.task=asyncio.create_task(self._run(e,a))
            return self._reply(e,"submitted",local_only=True)
        except Exception:
            self._retire(e)
            # Exact authenticated final was received, but no model task
            # was launched. Distinguish a local denial from a timeout or
            # unknown remote execution; malformed input remains silent.
            try:
                if exact_input and e.task is None and self._channel() is True:
                    return self._reply(e,"receipt",status="not_admitted",model_terminal=False)
            except Exception:pass
            return None

    async def _run(self,e,attempt):
        keep=False
        metrics=getattr(e.reservation.provider,"_kouwen_timing",None)
        def receipt_count(name):
            if metrics is not None:metrics.count("native",name)
        try:
            result=await attempt.run()
            if type(result) is not FirstDecisionResult:
                raise ValueError("invalid actual attempt result")
            e.result=result
            if (result.status=="not_admitted" and result.preflight_frame_miss is True
                    and e.header["v"]==2 and e.header.get("direct_grant") and e.previous_nonce is None
                    and e.header["want_frame"] and e.reservation.frame is not None and self._live(e)):
                # The attempt returned *before* entering provider.stream. Retire
                # the stale lease, keep the original request, deadline, user/target
                # hashes and grants. The Host must acknowledge the new frame and
                # nonce before any provider can receive anything.
                self._retire(e)
                wait=self._wait_for_pending_frame(e.header)
                if callable(wait):await wait()
                renewed=(self._open_entry(e.header,previous=e) if not self._closed
                         and self._highwater==e.header["request_seq"] and self._now()<e.header["deadline_ns"] else None)
                if renewed is not None and renewed.get("op")=="reserved":
                    metrics=getattr(e.reservation.provider,"_kouwen_timing",None)
                    if metrics is not None:metrics.count("native","prePostFrameRenewed")
                    try:self._emit(renewed)
                    except Exception:
                        fresh=self._active.get(e.header["request_id"])
                        if fresh is not None and fresh.reserved==renewed:self._retire(fresh)
                        raise
                elif self._channel() is True:
                    self._emit(self._reply(e,"receipt",status="not_admitted",model_terminal=False))
                return
            if not self._live(e):
                # No stale answer/proposal leaves the retired grant. A small
                # local status may still reach the original current pair.
                if not self._closed and self._channel() is True:
                    self._emit(self._reply(e,"receipt",status="unknown",model_terminal=False))
                    receipt_count("firstAuthorityLost")
                    receipt_count("firstNonterminalQueued")
                return
            if (result.status=="blocked_visual" and result.target_proposal is not None and result.turn is not None
                    and result.decision is not None and result.lease is None and e.header["v"]==2
                    and result.decision.route=="C"):
                from .chained_trial import is_c3_trial
                from .multi_target_wire import blocked_visual_goal_receipt
                rt=getattr(self.session,"_direct_owner_runtime",None)
                if (not is_c3_trial(getattr(getattr(rt,"selection",None),"c_trial",None))
                        or not e.consumed or result.decision.binding!=e.binding or result.turn.binding!=e.binding
                        or e.reservation.provider.timing.full_completion_verified is not True):raise ValueError("wrong blocked C goal")
                self._emit(blocked_visual_goal_receipt(e.header,e.reserved,result.target_proposal))
                receipt_count("firstTerminalQueued")
                return  # finally retires exact reservation, no accept/dispatch
            if result.status=="completed" and result.turn is not None and result.decision is not None:
                d=result.decision
                if (not e.consumed or d.binding!=e.binding or result.turn.binding!=e.binding
                        or e.reservation.provider.timing.full_completion_verified is not True):
                    raise ValueError("wrong actual model terminal")
                if e.header["v"]==2:
                    from .multi_target_wire import proposal_receipt
                    p=result.target_proposal
                    if p is None or p.envelope is not attempt.target_set or p.decision is not d:
                        raise ValueError("wrong actual v2 proposal")
                    r=proposal_receipt(e.header,e.reserved,p)
                else:
                    if result.target_proposal is not None:raise ValueError("unexpected v2 proposal")
                    r=self._reply(e,"receipt",status="completed",model_terminal=True,route=d.route)
                    if d.route=="A":r.update(disposition=d.disposition,answer=d.answer)
                    elif d.route=="D":r.update(relation=d.relation,goal=d.goal)
                    elif d.route=="C" and result.lease is not None:
                        r.update(relation=d.relation,goal=d.goal,proposal_hash=text_hash(d.proposal,2048))
                    else:raise ValueError("invalid model proposal")
                # The original model action line and frame stay with this owner.
                e.receipt=r
                e.state="await_claim"
                self._emit(dict(r))
                receipt_count("firstTerminalQueued")
                keep=True
            else:
                status=result.status if result.status in ("not_admitted","unknown","blocked_visual") else "unknown"
                self._emit(self._reply(e,"receipt",status=status,model_terminal=(status=="blocked_visual" and e.reservation.provider.timing.full_completion_verified is True)))
                receipt_count("firstNonterminalQueued")
        except asyncio.CancelledError:
            raise
        except Exception:
            receipt_count("firstReceiptError")
            if self._live(e):
                try:
                    self._emit(self._reply(e,"receipt",status="unknown",model_terminal=False))
                    receipt_count("firstNonterminalQueued")
                except Exception:pass
        finally:
            if not keep:self._retire(e)

    async def _accept(self,e,m):
        if e.state!="await_claim" or e.receipt is None or m["receipt_hash"]!=digest(e.receipt):
            return None
        # Atomically spend claim before any trusted async scheduler callback.
        # A concurrent cancel/revoke can still retire it, never re-accept it.
        e.state="claiming"
        try:
            r=e.result
            if "direct_grant" in e.header:
                expected=direct_accept_payload(e.header,e.reserved,e.receipt,retained_final=m.get("direct_accept",{}).get("retained_final"))
                if (m.get("direct_accept")!=expected or not valid_direct_accept(m.get("direct_accept"))
                        or not callable(e.reservation.accept_authority)
                        or e.reservation.accept_authority(dict(expected),r) is not True):return None
            elif "direct_accept" in m:return None
            a=e.reservation.authority(e.binding)
            check=lambda identity:r.lease is not None and e.binding.frame_identity==identity and r.lease.original_for_owner() is not None
            if type(a) is not Authority or not self._live(e):return None
            # Relation/session/input scope comes from the current actual Host
            # Authority, never the model or an accept message.
            claim=r.turn.claim(a,now_ns=self._now(),frame_current=check)
            if claim is None or not self._live(e):return None
            native_ref=None
            if claim.decision.route=="C":
                from .c_scheduler import CDispatchReceipt,CExecutionBarrier,NativeCTaskRef
                barrier=e.execution_barrier=CExecutionBarrier()
                if "retained_final" in m.get("direct_accept",{}) and len(self._observing)>=MAX_ACTIVE:return None
                accepted=self._accept_c(r,claim,barrier)
                if inspect.isawaitable(accepted):accepted=await accepted
                if type(accepted) is CDispatchReceipt and accepted.status=="deferred":
                    if not self._live(e) or barrier.bound:return None
                    if "direct_grant" in e.header:
                        token=m["direct_accept"].get("retained_final")
                        if not hex64(token):return None
                        from .direct_c_handoff import observe_deferred
                        job=asyncio.create_task(observe_deferred(self.session,e.header,
                            self._reply(e,"reobserve",route="C",retained_final=token),self._emit))
                        self._observing.add(job);job.add_done_callback(self._observing.discard)
                    self._retire(e)  # old proposal retired; never transfer the execution reservation
                    return self._reply(e,"deferred",route="C",local_only=True)
                if type(accepted) is CDispatchReceipt and accepted.status=="scheduled":
                    ref=accepted.native_ref
                    if (type(ref) is not NativeCTaskRef or not ref.matches(e.binding,ref.native_task_id)
                            or ref.phase!="scheduled" or accepted.job is not self.session.job
                            or self.session.current!=ref.native_task_id):return None
                    native_ref=asdict(ref)
                    if not valid_native_c_ref(native_ref):return None
                    if "direct_grant" in e.header:
                        from .direct_c_progress import watch_c
                        if not watch_c(self,e,accepted):return None
                        if self._cancel_transferred is not None and (
                                not callable(e.reservation.bind_transfer)
                                or e.reservation.bind_transfer(e.header,e.reserved,ref,accepted.job) is not True):
                            return None
                    accepted=True
                if ("direct_grant" in e.header and native_ref is None or accepted is not True
                        or not self._live(e) or not barrier.pending or not barrier.bound):
                    return None
                if self._retire(e,transfer=True) is not True:return None
            reply=self._reply(e,"claimed",route=claim.decision.route,local_only=True,
                               dsh_session_ref=claim.dsh_session_ref)
            if native_ref is not None and "direct_grant" in e.header:reply["native_ref"]=native_ref
            return reply
        finally:
            self._retire(e)

    async def _accept_multi(self,e,m):
        # Same native lane, original provider and current Host authority.
        # The separate v2 execution identity is never substituted into
        # the original request Binding, especially for old D sessions.
        from .multi_target_wire import accept_message,owner_claimed,valid_reply_wire as valid_v2_reply
        from .multi_target_route import TargetAuthority,TargetGrant
        if e.state!="await_claim" or e.receipt is None or m["receipt_hash"]!=digest(e.receipt):return None
        e.state="claiming"
        try:
            r=e.result;p=r.target_proposal;env=p.envelope
            token=m.get("direct_accept",{}).get("retained_final")
            exact_accept=accept_message(e.header,e.reserved,e.receipt,retained_final=token,
                retained_goal_deadline_ns=m.get("direct_accept",{}).get("retained_goal_deadline_ns"))
            if (m!=exact_accept or not callable(e.reservation.accept_authority)
                    or e.reservation.accept_authority(deepcopy(exact_accept["direct_accept"]),r) is not True):return self._c3_preallocation_retired(e,m)
            a=e.reservation.authority(e.binding)
            if type(a) is not Authority or a.binding!=e.binding or not self._live(e):return self._c3_preallocation_retired(e,m)
            grants=()
            target=env.target(p.alias)
            if p.route!="A":
                if target is None or p.relation!=a.accepted_relation:return self._c3_preallocation_retired(e,m)
                grants=(TargetGrant(target,p.route,p.relation,computer_allowed=a.computer_allowed,
                       input_allowed=a.input_allowed,dsh_allowed=a.dsh_allowed,dsh_create_allowed=a.dsh_create_allowed),)
            def target_current(bound,selected,relation):
                # Actual Host already checked the exact selected target at
                # accept. Native owns the current reservation, not D's store.
                # D must recheck its live Session in original Host executor.
                direct=exact_accept["direct_accept"]
                return (bound is env and selected is target and relation==p.relation
                        and (selected.task_id,selected.revision)==(direct["task_id"],direct["revision"])
                        and self._live(e))
            def frame_current(identity):
                return r.lease is not None and e.binding.frame_identity==identity and r.lease.original_for_owner() is not None
            claim=r.turn.claim(TargetAuthority(env,a.model_allowed,a.image_allowed,grants),
                     now_ns=self._now(),target_current=target_current,frame_current=frame_current)
            if claim is None or not self._live(e):return self._c3_preallocation_retired(e,m)
            native_ref=None
            if p.route=="C":
                # Same real C scheduler receives exact selected ExecutionRef
                # alongside original request Binding/frame, not rewritten b.
                from .c_scheduler import CDispatchReceipt,CExecutionBarrier,NativeCTaskRef
                if token is not None and len(self._observing)>=MAX_ACTIVE:return self._c3_preallocation_retired(e,m)
                barrier=e.execution_barrier=CExecutionBarrier()
                accepted=self._accept_c(r,claim,barrier)
                if inspect.isawaitable(accepted):accepted=await accepted
                if type(accepted) is not CDispatchReceipt:return None
                if accepted.status not in ("deferred","scheduled"):
                    # Model understanding succeeded, but the physical native
                    # execution was NOT admitted. The exact local retirement
                    # must not stall the next user final until its timeout.
                    from .chained_trial import is_chain_trial,is_c3_trial
                    rt=getattr(self.session,"_direct_owner_runtime",None)
                    trial=getattr(getattr(rt,"selection",None),"c_trial",None)
                    c3=is_c3_trial(trial)
                    c2=(accepted.status=="owner_input_unavailable" and p.alias=="new"
                        and p.relation=="new" and token is None and is_chain_trial(trial))
                    if ((c3 or c2) and accepted.native_ref is None and accepted.job is None
                            and barrier.pending and not barrier.bound and self._active.get(e.header["request_id"]) is e
                            and not self._closed and self._channel() is True):
                        return self._reply(e,"retired",local_only=True)
                    return None
                if accepted.status=="deferred":
                    if not self._live(e) or barrier.bound or not hex64(token):return None
                    reply=owner_claimed(e.header,e.reserved,e.receipt,claim,deferred=True,
                        retained_goal_deadline_ns=exact_accept["direct_accept"].get("retained_goal_deadline_ns"))
                    base={k:v for k,v in reply.items() if k!="local_only"}
                    base.update(op="reobserve",retained_final=token)
                    if p.transition is not None:
                        from .c3_new_goal import observe_new_goal as observe_deferred
                        rt=self.session._direct_owner_runtime;slot=rt._c3_new_goal
                        if slot is None or not slot.bind_cancel(e.header,e.reserved):
                            if slot is not None:slot.cancel()
                            return None
                    else:
                        from .direct_c_handoff import observe_deferred
                        from .chained_trial import is_c3_trial
                        rt=getattr(self.session,"_direct_owner_runtime",None)
                        if is_c3_trial(getattr(getattr(rt,"selection",None),"c_trial",None)):
                            from .active_c_handoff import bind_cooperative_cancel
                            if not bind_cooperative_cancel(self.session,e.header,e.reserved):return None
                    def emit(value):
                        if valid_v2_reply(value):self._emit(value)
                    job=asyncio.create_task(observe_deferred(self.session,e.header,base,emit))
                    self._observing.add(job);job.add_done_callback(self._observing.discard)
                    self._retire(e)
                    return reply
                if accepted.status!="scheduled":return None
                ref=accepted.native_ref
                if (type(ref) is not NativeCTaskRef or not ref.matches(claim.execution,ref.native_task_id)
                        or ref.phase!="scheduled" or accepted.job is not self.session.job
                        or self.session.current!=ref.native_task_id or not self._live(e)
                        or not barrier.pending or not barrier.bound):return None
                native_ref=asdict(ref)
                # Validate entire actual v2 reply before release/transfer.
                reply=owner_claimed(e.header,e.reserved,e.receipt,claim,native_ref=native_ref)
                from .direct_c_progress import watch_c
                if not watch_c(self,e,accepted,claim_reply=reply):return None
                if self._cancel_transferred is not None and (
                        not callable(e.reservation.bind_transfer)
                        or e.reservation.bind_transfer(e.header,e.reserved,ref,accepted.job) is not True):
                    return None
                if self._retire(e,transfer=True) is not True:return None
                return reply
            if p.route=="A" and p.answer_overlay:
                from .answer_overlay import present
                ok=await present(self.session,r,lambda:self._live(e))
                metrics=getattr(r.provider,"_kouwen_timing",None)
                if metrics is not None:metrics.count("native","aInkMapped" if ok else "aInkFallback")
                if not self._live(e):return None
                return owner_claimed(e.header,e.reserved,e.receipt,claim,overlay_presented=ok)
            return owner_claimed(e.header,e.reserved,e.receipt,claim)
        except (ValueError,TypeError,AttributeError):return self._c3_preallocation_retired(e,m)
        finally:self._retire(e)

    def bind_output(self,emit):
        # Trusted owner bootstrap may attach the original native event queue.
        # Never replace it while any reservation has existed.
        if self._closed or self._active or self._seen or self._highwater or not callable(emit):return False
        self._emit=emit
        return True

    def _stop_transferred(self,value):
        # The original direct owner callback synchronously vetoes its
        # exact matching current execution, then returns its actual local
        # targeted release coroutine. Never delay the unrelated first lane.
        if self._closed or self._cancel_transferred is None:return False
        try:
            if value.get("v")==2:
                from .multi_target_wire import valid_request_wire as validate
            else:validate=valid_request_wire
            if value.get("op") not in ("cancel","pause") or not validate(value):return False
            stop=self._cancel_transferred(deepcopy(value))
            if not inspect.isawaitable(stop):return False
            async def finish():
                try:await stop
                except Exception:pass  # local veto survives unconfirmed release
            task=asyncio.create_task(finish())
            self._transfer_stops.add(task);task.add_done_callback(self._transfer_stops.discard)
            return True
        except Exception:return False

    def output_failed(self,reply):
        # Even after provider transfer, losing the actual owner receipt
        # must not leave its hidden C run executing. Match only this exact
        # packet's original request nonce/header (and v2 manifest).
        if type(reply) is not dict:return
        try:
            fields=BASE
            if reply.get("v")==2:
                from .multi_target_wire import V2_BASE
                fields=V2_BASE
            if fields<=set(reply):
                cancel={k:reply[k] for k in fields};cancel["op"]="cancel"
                self._stop_transferred(cancel)
        except Exception:pass
        e=self._active.get(reply.get("request_id"))
        if e is not None:self._cancel(e)

    def publish_ack(self,reply):
        # Only the original trusted owner output queue, never the UI or
        # a new transport. If the local acknowledgement cannot be queued,
        # revoke that exact request/transfer; no automatic resend.
        try:self._emit(dict(reply));return True
        except Exception:
            self.output_failed(reply)
            return False

    def retire(self):
        self._closed=True
        for job in tuple(self._observing):job.cancel()
        for job in tuple(self._c3_claim_jobs.values()):job.cancel()
        for e in list(self._active.values()):self._cancel(e)

    async def close(self):
        tasks=[e.task for e in self._active.values() if e.task is not None and not e.task.done()]
        tasks.extend(self._observing)
        tasks.extend(self._transfer_stops)
        tasks.extend(self._c3_claim_jobs.values())
        self.retire()
        if tasks:await asyncio.gather(*tasks,return_exceptions=True)
        for e in list(self._active.values()):self._retire(e)
