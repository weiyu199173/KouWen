"""Original Host -> authenticated native first-decision IPC.

The launcher supplies the actual paired owner's configured keyless provider
readiness and original Host task reservation/authority. This adapter never
creates a provider, Brain or DSH Session and never redirects a missing
capability into the old one-shot D preview.
"""
from __future__ import annotations

import asyncio
import json
from collections import OrderedDict
from dataclasses import asdict, dataclass, field, replace
import re
import secrets
import threading
import time

from computer_engine.runtime.first_decision_ipc import (
    EVENT, TEXT_BYTES, MAX_ACTIVE, MAX_TTL_NS, CONTEXT_BYTES, FirstReplyQueue, accept_message, cancel_message,
    digest, request_message, reserve_message, text_hash, valid_reply_wire, direct_grant,
)
from computer_engine.runtime.native_control import NativePipeOwner
from computer_engine.runtime.unified_route import Binding
from .ordinary_audio_consent import ListeningFinal
from .persistent_interaction_consent import InteractionScope, InteractionActivation
from .native_c_trial import C_TRIAL_GOAL_CONTINUOUS

ROUTES=frozenset({("A",None),*((route,rel) for route in ("C","D") for rel in ("new","continue","revise"))})
SESSION_ID=re.compile(r"session-[0-9a-f]{32}\Z")

@dataclass(frozen=True,slots=True,repr=False)
class AdmittedFirstInput:
    """Local identity; source/token objects never cross IPC or the model wire."""
    text:str
    source:str
    source_generation:int
    source_epoch:int
    ordinal:int
    receipt:ListeningFinal | None
    utterance_id:str
    request_id:str
    request_seq:int
    owner_generation:int
    deadline_ns:int
    # Original locally claimed mic activation, never a model/wire field.
    # Retained C3 corrections reuse this exact private identity, not audio.
    voice_activation:InteractionActivation | None=field(default=None,repr=False)
    # Only the existing authenticated retained-final lane can supply this.
    # The independently named new goal keeps its TaskID, not the old task's.
    retained_new:_KeptC | None=field(default=None,repr=False)
    intent_plan:_IntentPlan | None=field(default=None,repr=False)
    offline_intent:bool=False
    intent_generation:int=0  # original complete user final only; internal plans retain it
    historical_context:str=field(default="",repr=False)
    historical_epoch:int|None=None

def voice_activation_current(activation,scope,controller,generation):
    """Positive same-generation local authority, not a durable review."""
    if type(activation) is not InteractionActivation or activation.controller is not controller:return False
    try:
        with controller._lock:
            return (controller._active is activation and activation.scope==scope
                    and not activation.text_only and not activation.preparing
                    and activation.generation==generation and activation.local_current())
    except (TypeError,AttributeError):return False

@dataclass(frozen=True,slots=True)
class HostTaskSelection:
    """Original Host's actual immutable task/selection reservation.

    target is the real local task/original selected execution context, not a
    model-provided ID. allowed contains only relations the actual reserved
    task/revision may accept. A can answer without altering another task.
    """
    target:object=field(repr=False)
    profile_ref:str
    project_ref:str | None
    task_id:str
    revision:int
    authority_epoch:int
    provider_name:str
    dsh_session_ref:str | None
    allowed:frozenset
    max_tokens:int
    context:str=field(default="",repr=False)
    context_allowed:bool=False
    want_frame:bool=False
    targets:tuple|None=None  # exact optional authenticated v2 ExecutionTargets

@dataclass(frozen=True,slots=True,repr=False)
class HostFirstTicket:
    input:AdmittedFirstInput
    selection:HostTaskSelection
    binding:Binding
    scope:InteractionScope
    profile:object
    project:object

@dataclass(frozen=True,slots=True)
class DshDispatchReceipt:
    # A local observation of the actual official adapter's submission, not
    # completed work. Unknown results are not retried.
    status:str
    session_ref:str | None=None

class OfficialDshExecutionAdapter:
    """Trusted adapter of the *existing* official task execution service.

    Only actual installed Session create/continue/revise methods go here;
    OfficialDesktopLink.ask one-shot preview cannot implement this contract.
    The adapter must bind the actual task/revision and recheck current at
    its real enqueue boundary. No fixed task, Session fabrication or fallback.
    """
    def __init__(self,*,new,continue_,revise,current):
        if not all(callable(x) for x in (new,continue_,revise,current)):
            raise ValueError("actual official execution owner required")
        self._routes={"new":new,"continue":continue_,"revise":revise}
        self._current=current

    async def dispatch(self,ticket,goal,relation,session_ref,still_current):
        if (type(ticket) is not HostFirstTicket or relation not in self._routes
                or not callable(still_current) or not still_current()
                or self._current(ticket) is not True):
            return DshDispatchReceipt("not_admitted")
        if relation=="new":
            if session_ref is not None:return DshDispatchReceipt("not_admitted")
        elif (type(session_ref) is not str or SESSION_ID.fullmatch(session_ref) is None
                  or session_ref!=ticket.binding.dsh_session_ref):
            return DshDispatchReceipt("not_admitted")
        def current():
            return still_current() and self._current(ticket) is True
        try:
            # Invocation is the only dispatch. The function belongs to the
            # actual official task adapter and returns its receipt; unknown
            # must not reopen, duplicate or silently select another session.
            if not current():return DshDispatchReceipt("not_admitted")
            result=await self._routes[relation](ticket,goal,session_ref,current)
            if (type(result) is not DshDispatchReceipt or result.status not in
                    ("submitted","unknown","not_admitted")):
                return DshDispatchReceipt("unknown")
            ref=result.session_ref
            if ref is not None and (type(ref) is not str or SESSION_ID.fullmatch(ref) is None):
                return DshDispatchReceipt("unknown")
            if ref is not None and relation!="new" and ref!=session_ref:
                return DshDispatchReceipt("unknown")
            if not current() or result.status=="submitted" and ref is None:
                return DshDispatchReceipt("unknown",ref)
            return result
        except asyncio.CancelledError:
            raise
        except Exception:
            return DshDispatchReceipt("unknown")


@dataclass(slots=True,repr=False)
class _IntentPlan:
    # Sealed original final plus verified NON-executable model intent.
    original:HostFirstTicket
    decision:object
    deadline:int
    goal:str
    latest_ordinal:int
    paused:bool=False
    rejected_plans:int=0
    next_probe_ns:int=0
    reattached:bool=False

    def defer_visual_retry(self,now):
        self.rejected_plans+=1
        self.next_probe_ns=now+(1<<min(3,self.rejected_plans-1))*1_000_000_000

    @property
    def physical_relation(self):return "new" if self.reattached else self.decision.relation
    @property
    def physical_alias(self):return "new" if self.reattached else self.decision.alias
    @property
    def logical_task_id(self):return self.decision.envelope.target(self.decision.alias).task_id


@dataclass(slots=True,repr=False)
class _Turn:
    ticket:HostFirstTicket
    header:dict
    veto:threading.Event=field(default_factory=threading.Event)
    queue:asyncio.Queue | None=None
    reserved:dict | None=None
    task:asyncio.Task | None=None
    cancel_sent:bool=False
    request_sent:bool=False
    terminal_seen:bool=False
    accepted:bool=False
    claim_pending:bool=False  # exact C3 terminal model; independent native claim receipt lane
    c3_declined:bool=False  # exact local-only native retirement before claim
    deferred:bool=False
    stopped_c:bool=False
    target_tx:object|None=None
    target_claim:object|None=None
    target_veto:set=field(default_factory=set)
    accepted_alias:str|None=None
    c_states:list=field(default_factory=list)
    provider_started:bool=False
    provider_admitted:bool=False
    queued:bool=False
    refreshable:bool=False  # original C3 final, never an already-reserved/retained reobservation
    metrics:object=None  # only local monotonic marks, not a receipt
    expiry:asyncio.TimerHandle | None=None
    proven_unsent:bool=False  # exact original owner not_admitted before provider.stream
    intent_started:bool=False
    intent_consumed:bool=False
    superseded:bool=False # old final no longer owns active model or physical action


@dataclass(slots=True,repr=False)
class _KeptC:
    # No original audio/frames, model proposal, provider or executable.
    # Only a bounded live user final until the first admission expires.
    request_id:str
    nonce:str
    header_hash:str
    token:str
    profile:object
    project:object
    scope:InteractionScope
    prior:object
    binding:Binding
    generation:int
    ordinal:int
    relation:str
    deadline:int
    confirmed:bool=False
    observation:str|None=None
    expiry:object=None
    execution_ref:object|None=None
    target_alias:str|None=None
    target_set_hash:str|None=None
    receipt_hash:str|None=None
    voice_activation:InteractionActivation|None=field(default=None,repr=False)
    transition:str|None=None
    goal:str|None=field(default=None,repr=False)
    resume_started:bool=False
    cancelled:bool=False
    intent_generation:int=0

class HostFirstIngress:
    """Trusted private launcher component, using the original Host.lock.

    bind_input(admission, scope) runs under that lock and returns the actual
    HostTaskSelection. It must not create a DSH Session or grant permission.
    current(ticket) checks profile/project/task/revision and durable scope,
    independent of the microphone activation (mute only retires new audio).
    authorize(ticket, receipt, reserved) atomically accepts the real task
    relation/frame reservation in the original owner authority; no model IO.
    provider_ready(scope) verifies the actual configured keyless provider
    and matching original owner lease (not the mere presence of a pipe).
    publish_answer(ticket, answer, disposition) projects the exact A reply;
    it may not replace an unrelated task. report is a task-scoped UI/status
    sink, not an authority or task-completion callback. finish_input releases
    only this immutable input reservation (claimed/deferred/retired/unknown),
    never the actual ongoing C or D task. After a real claim, A/D feedback and
    D dispatch no longer depend on the native capture pipe staying open.
    """

    def __init__(self,host,gateway,*,pipe,loop,owner_generation,clock_ref,ttl_ns,
                 selected,provider_ready,os_permission,bind_input,current,authorize,
                 publish_answer,report,finish_input,dsh_executor=None,now_ns=None,report_retained=None,report_c_state=None,dsh_target_executor=None,intent_provider=None,intent_current=None,intent_control=None,offline_scope=None):
        import time
        if (host.dsh is not gateway or type(pipe) is not NativePipeOwner
                or type(owner_generation) is not int or owner_generation<0
                or type(ttl_ns) is not int or not 0<ttl_ns<=MAX_TTL_NS
                or not isinstance(loop,asyncio.AbstractEventLoop)
                or not all(callable(f) for f in (selected,provider_ready,os_permission,
                    bind_input,current,authorize,publish_answer,report,finish_input))
                or dsh_executor is not None and type(dsh_executor) is not OfficialDshExecutionAdapter
                or dsh_target_executor is not None and not callable(dsh_target_executor)
                or report_retained is not None and not callable(report_retained)
                or report_c_state is not None and not callable(report_c_state)
                or any(x is not None for x in (intent_provider,intent_current,intent_control)) and
                   not all(callable(x) for x in (intent_provider,intent_current,intent_control,offline_scope))):
            raise ValueError("original Host, provider reservation and private native owner required")
        self.host,self.gateway,self.pipe,self.loop=host,gateway,pipe,loop
        self.generation,self.clock_ref,self.ttl=owner_generation,clock_ref,ttl_ns
        self._owner_generations={owner_generation}
        self._selected,self._provider_ready,self._os=selected,provider_ready,os_permission
        self._bind,self._current,self._authorize=bind_input,current,authorize
        self._answer,self._report,self._finish,self._dsh=publish_answer,report,finish_input,dsh_executor
        self._dsh_target=dsh_target_executor
        self._now=now_ns or time.monotonic_ns
        self._seq=0
        self._last_audio=None
        self._report_c_state=report_c_state
        self._report_kept=report_retained
        self._kept_c={}  # actual retained finals, bounded separately so A/D stay runnable
        # Ordered exact already-bound input reservations, not a new task
        # registry. A single original configured first-model lane drains
        # FIFO; no queued input may reserve or send a model request early.
        self._turns={}
        self._active_turn=None
        self._provider_relay=None
        self._intent_provider,self._intent_current,self._intent_control=intent_provider,intent_current,intent_control
        self._intent_wait=None
        self._intent_choice_seq=0 # only original complete authenticated final advances
        self._recent_dialogue=OrderedDict() # bounded same-review dialogue, NEVER an active plan
        self._offline_scope=offline_scope
        self._physical_detached=False
        self._intent_frame_cue=False
        self._closed=False
        self._metrics=None
        if getattr(host,"_measure_native_first",False) is True:
            from .first_turn_metrics import FirstTurnMetrics
            self._metrics=FirstTurnMetrics()

    def _mark(self,t,stage):
        if self._metrics is not None:self._metrics.mark(t.metrics,stage)

    def performance_snapshot(self):
        return None if self._metrics is None else self._metrics.snapshot()

    def selected(self):
        with self.host.lock:
            if self._closed or self.host._closing or self.host.dsh is not self.gateway:return None
            scope=self._selected()
            return scope if type(scope) is InteractionScope else None

    def ready(self,scope):
        with self.host.lock:
            try:
                return (not self._closed and not self.host._closing and self.host.dsh is self.gateway
                        and self.loop.is_running() and not self.loop.is_closed()
                        and self.pipe.ready and not self.pipe.closed and not self.pipe.stopping
                        and type(scope) is InteractionScope and self.selected()==scope
                        and self._provider_ready(scope) is True)
            except Exception:return False

    def os_permission(self,scope):
        try:return self.selected()==scope and self._os(scope) is True
        except Exception:return False

    def native_binding(self):
        # The explicit installed launcher supplies this factory to the
        # existing activated-listening gate; no default QA or browser route.
        from desktop.qa.native_official_companion_text import NativeFirstInputBinding
        return NativeFirstInputBinding(self.selected,self.ready,self.os_permission,self.admit)

    def admit(self,receipt):
        """Called by CompanionHost only after the original ListeningFinal claim."""
        return self._admit(receipt,offline=False)

    def admit_offline(self,receipt):
        # Same one-use final ledger, not a second speech or model queue.
        if not self._physical_detached:return False
        return self._admit(receipt,offline=True)

    def _admit(self,receipt,*,offline):
        if type(receipt) is not ListeningFinal:return False
        with self.host.lock:
            try:
                ids=(receipt.generation,receipt.epoch,receipt.ordinal)
                if (any(type(x) is not int or x<0 for x in ids) or ids[2]<1
                        or receipt.source is None or receipt.token is None):return False
                last=self._last_audio
                if last is not None:
                    if ids<=last[0]:return False
                    if ids[:2]==last[0][:2] and (
                            receipt.source is not last[1] or receipt.token is not last[2]):return False
                # This admission gate is one-use even if the next local
                # preparation fails. It never claims the source a second time.
                self._last_audio=(ids,receipt.source,receipt.token)
                text_hash(receipt.text)
                if not receipt.text.strip():return False
                return self._enqueue_locked(receipt.text,"voice",ids[0],ids[1],ids[2],receipt,offline=offline)
            except Exception:return False

    def admit_text(self,text,*,source_epoch):
        """Original trusted native keyboard only; not a renderer HTTP grant."""
        with self.host.lock:
            try:
                if type(source_epoch) is not int or source_epoch<0 or not text.strip():return False
                text_hash(text)
                return self._enqueue_locked(text,"text",0,source_epoch,self._seq+1,None,offline=self._physical_detached)
            except Exception:return False

    def _c3_external(self,scope):
        return (scope is not None and scope.c_trial==C_TRIAL_GOAL_CONTINUOUS
                and self.gateway is None and self.host._native_direct_only is True)

    @staticmethod
    def _history_clip(text,limit):
        # Bound bytes, not characters; preserve valid Unicode and make
        # truncation explicit. No history is persisted or logged.
        raw=text.encode("utf-8")
        return text if len(raw)<=limit else raw[:limit-3].decode("utf-8","ignore")+"…"

    def _history_key(self,scope,epoch):
        h=self.host
        return (scope,h.assistant,h.dsh_project,getattr(h,"_visual_selection",None),
                getattr(h,"_interaction_consent",None),epoch)

    @staticmethod
    def _same_history_key(a,b):
        return (a[0]==b[0] and a[1] is b[1] and a[2]==b[2] and a[3] is b[3]
                and a[4] is b[4] and a[5]==b[5])

    def _historical_context(self,scope):
        # Recent same-reviewed-session answers and semantic C goals, plus
        # a newer in-flight user utterance if any. They are dialogue data,
        # not active commands / permissions. The eventual bound ticket
        # independently checks the exact authority epoch before forwarding.
        h=self.host;rows={}
        for g,(key,rid,route,user,reply) in tuple(self._recent_dialogue.items()):
            if not self._same_history_key(key,self._history_key(scope,key[5])):
                # A real new selected session entered this ingress; do not
                # leave old private history available on a later switch back.
                self._recent_dialogue.pop(g,None)
                continue
            if route=="A":
                row={"用户":user,"叩问已确认回答":reply}
            else:
                row={"用户":user,"叩问曾确认目标（不等于完成）":reply}
                # Reuse only the original already verified conversation
                # projection, not arbitrary native state or guessed effect.
                app=getattr(h,"_native_first_application",None)
                if app is not None and app.ingress is self and app._display_key==(key[1],key[3],key[2],key[4],key[5]):
                    c=app.projection._conversation.get(rid)
                    if c is not None and c.get("route")=="C":
                        status=c.get("status")
                        if status in ("computer_verified","computer_unknown","computer_stopped","computer_handoff",
                                      "computer_goal_paused","computer_interrupted","computer_running","computer_scheduled",
                                      "computer_deferred","computer_goal_replacing","computer_goal_queued"):
                            row["实际相关任务状态"]=status
                            if status=="computer_verified" and type(c.get("goalFeedback")) is str:
                                row["已验证结果"]=self._history_clip(c["goalFeedback"],512)
            rows[g]=(key,row)
        for t in self._turns.values():
            ticket=t.ticket;g=ticket.input.intent_generation
            if (g>0 and g not in rows and not t.superseded and ticket.input.intent_plan is None
                    and ticket.input.retained_new is None and ticket.scope==scope and ticket.profile is h.assistant
                    and ticket.project==h.dsh_project):
                p=ticket.selection.target
                key=(ticket.scope,ticket.profile,ticket.project,getattr(p,"selection",None),
                     getattr(p,"consent",None),ticket.binding.authority_epoch)
                if self._same_history_key(key,self._history_key(scope,key[5])):
                    rows[g]=(key,{"用户尚未确认的话语":self._history_clip(ticket.input.text,768)})
        if not rows:return "",None
        epoch=rows[max(rows)][0][5];recent=[]
        # Prefer the most recent complete answer, then older scoped turns.
        # Never split a JSON row to satisfy the existing strict IPC cap.
        for g in sorted(rows,reverse=True):
            key,row=rows[g]
            if key[5]!=epoch:continue
            candidate=[row,*recent]
            text=json.dumps(candidate,ensure_ascii=False,separators=(",",":"),allow_nan=False)
            if len(text.encode("utf-8"))<=CONTEXT_BYTES:recent=candidate
            if len(recent)>=4:break
        return (json.dumps(recent,ensure_ascii=False,separators=(",",":"),allow_nan=False),epoch) if recent else ("",None)

    def _remember_dialogue_locked(self,t,route,reply):
        b=t.ticket;a=b.input;g=a.intent_generation
        if (not self._c3_external(b.scope) or g<=0 or g!=self._intent_choice_seq
                or type(reply) is not str or not reply.strip() or t.superseded):return
        p=b.selection.target
        key=(b.scope,b.profile,b.project,getattr(p,"selection",None),getattr(p,"consent",None),b.binding.authority_epoch)
        if not self._same_history_key(key,self._history_key(b.scope,key[5])):return
        # One row per original final. Reobserved visual plans update the
        # original C goal/request projection, retaining the actual user text.
        old=self._recent_dialogue.get(g)
        user=old[3] if old is not None and self._same_history_key(old[0],key) else self._history_clip(a.text,768)
        for n,row in tuple(self._recent_dialogue.items()):
            if not self._same_history_key(row[0],key):self._recent_dialogue.pop(n,None)
        self._recent_dialogue[g]=(key,b.binding.request_id,route,user,self._history_clip(reply,2048))
        while len(self._recent_dialogue)>4:self._recent_dialogue.popitem(last=False)

    def _remember_goal_locked(self,t,goal):
        self._remember_dialogue_locked(t,"C",goal)

    def _remember_answer_locked(self,t,answer):
        # Called only after the existing actual answer projection accepted;
        # includes already mapped screen ink and image-less A answers.
        self._remember_dialogue_locked(t,"A",answer)

    def _latch_latest_locked(self,turn):
        # Only a real validated original finalized voice/text input enters
        # here. The old model may have POSTed; cancellation is not evidence
        # of non-submission, and no old result can regain input authority.
        g=turn.ticket.input.intent_generation
        if g!=self._intent_choice_seq+1:return False
        self._intent_choice_seq=g
        self._intent_wait=None;self._intent_frame_cue=False
        for k in tuple(self._kept_c.values()):
            if k.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS:self._drop_kept(k,"computer_update_stopped")
        for old in tuple(self._turns.values()):
            if old is turn or old.ticket.scope.c_trial!=C_TRIAL_GOAL_CONTINUOUS or old.ticket.input.intent_generation>=g:continue
            old.superseded=True;old.veto.set()
            self._mark(old,"turnSuperseded")
            old.target_veto.update(x.alias for x in old.ticket.selection.targets or () if any(r=="C" for r,_ in x.allowed))
            if old is self._active_turn:self._active_turn=None
            if old.task is None:self._finish_queued_locked(old)
            else:
                # Keep only exact forensic/cancel ledger until its actual
                # worker retires; don't occupy the active model FIFO.
                try:self.loop.call_soon_threadsafe(old.task.cancel)
                except RuntimeError:pass
        app=getattr(self.host,"_native_first_application",None)
        if app is not None and app.ingress is self:
            fence=getattr(app,"fence_latest_final",None)
            if callable(fence):
                try:fence(turn.ticket)
                except Exception:pass # native generation fence independently guards input
        return True

    def _enqueue_locked(self,text,source,generation,epoch,ordinal,receipt,*,kept=None,offline=False):
        scope=self._offline_scope() if offline and self._offline_scope is not None else self.selected()
        if (scope is None or not offline and not self.ready(scope) or not self._c3_external(scope) and sum(not t.claim_pending for t in self._turns.values())>=MAX_ACTIVE
                or self._seq>=2**63-2):return False
        self._seq+=1
        now=self._now()
        if type(now) is not int or now<0:return False
        activation=None
        if scope.c_trial==C_TRIAL_GOAL_CONTINUOUS and source=="voice":
            controller=self.host._interaction_consent
            if kept is not None:
                # A retained final was already claimed once by the original
                # source; never claim it again or use a newly opened mic.
                if type(kept) is not _KeptC or not kept.confirmed or kept.observation!="ready":return False
                activation=kept.voice_activation
                if not voice_activation_current(activation,scope,controller,generation):return False
            elif type(receipt) is ListeningFinal:
                try:
                    witness=receipt.source._listening.approval.activation
                    if voice_activation_current(witness,scope,controller,generation):activation=witness
                except (TypeError,AttributeError):pass
        resume_new=None
        if kept is not None and kept.transition is not None:
            if (scope.c_trial!=C_TRIAL_GOAL_CONTINUOUS or type(kept) is not _KeptC
                    or self._kept_c.get(kept.request_id) is not kept or not kept.confirmed
                    or kept.observation!="ready" or kept.resume_started or now>=kept.deadline
                    or (text,source,generation,epoch,ordinal)!=(kept.binding.final_text,kept.binding.source,
                        kept.generation,kept.binding.source_epoch,kept.ordinal)):return False
            resume_new=kept
        external=self._c3_external(scope) and kept is None
        intent_generation=self._intent_choice_seq+1 if external else kept.intent_generation if kept is not None else 0
        if self._c3_external(scope) and kept is not None and intent_generation!=self._intent_choice_seq:return False
        history,history_epoch=self._historical_context(scope) if external else ("",None)
        a=AdmittedFirstInput(text,source,generation,epoch,ordinal,receipt,
              kept.binding.utterance_id if kept is not None else secrets.token_hex(16),secrets.token_hex(16),self._seq,self.generation,
              min(now+self.ttl,kept.deadline) if kept is not None else now+self.ttl,voice_activation=activation,
              retained_new=resume_new,offline_intent=offline,intent_generation=intent_generation,historical_context=history,historical_epoch=history_epoch)
        sel=self._bind(a,scope)
        keep=False
        try:
            if (type(sel) is not HostTaskSelection or sel.target is None or type(sel.allowed) is not frozenset
                    or not sel.allowed or not sel.allowed<=ROUTES
                    or type(sel.max_tokens) is not int or not 1<=sel.max_tokens<=16384
                    or type(sel.context_allowed) is not bool or type(sel.want_frame) is not bool
                    or sel.want_frame and scope.screen=="none"
                    or any(r=="C" for r,_ in sel.allowed) and (not sel.want_frame or scope.input=="none")):
                return False
            if kept is not None:
                # Reobserve only the same prior execution and original final.
                # A fresh latest frame may warrant A/clarify, never another
                # task, revision, D Session or a replayed old command line.
                if (type(kept) is not _KeptC or now>=kept.deadline or self.host.assistant is not kept.profile
                        or self.host.dsh_project!=kept.project or scope!=kept.scope
                        or kept.prior!=getattr(sel.target,"c_prior",None)
                        or any(getattr(sel,k)!=getattr(kept.binding,k) for k in
                            ("profile_ref","project_ref","authority_epoch","provider_name"))
                        or ("C",kept.relation) not in sel.allowed):return False
                allowed=frozenset({("A",None),("C",kept.relation)})
                if kept.execution_ref is not None:
                    x=kept.execution_ref
                    if (sel.targets is None or sel.revision!=1
                            or sel.task_id!=(x.task_id if resume_new is not None else a.request_id)):return False
                    target=next((t for t in sel.targets if (t.task_id,t.revision,t.prior_revision,t.native_task_id)==
                        (x.task_id,x.revision,x.prior_revision,x.native_task_id) and ("C",kept.relation) in t.allowed),None)
                    if target is None:return False
                    # Re-observation is the same retained old target only.
                    # New request/candidate identity and exact frame are
                    # independent; original utterance and execution stay.
                    target=replace(target,alias=kept.target_alias,allowed=frozenset({("C",kept.relation)}))
                    sel=replace(sel,allowed=allowed,targets=(target,))
                    if resume_new is not None and (target.alias!="new" or kept.relation!="new"
                            or target.prior_revision is not None or target.native_task_id is not None
                            or sel.task_id==kept.prior.task_id):return False
                else:
                    if sel.targets is not None or (sel.task_id,sel.revision)!=(kept.binding.task_id,kept.binding.revision):return False
                    sel=replace(sel,allowed=allowed)
            made=self._build_unsent_ticket(a,scope,sel)
            if not made:return False
            ticket,header,tx=made;b=ticket.binding
            turn=_Turn(ticket,header,target_tx=tx,queued=bool(self._turns),refreshable=kept is None)
            self._turns[b.request_id]=turn
            if external and not self._latch_latest_locked(turn):
                self._turns.pop(b.request_id,None);return False
            try:self.loop.call_soon_threadsafe(self._start,turn)
            except RuntimeError:
                self._turns.pop(b.request_id,None)
                return False
            if self._metrics is not None:
                voice_marks=None
                if source=="voice" and type(receipt) is ListeningFinal:
                    from desktop.voice.continuous import ContinuousSpeechSource
                    if type(receipt.source) is ContinuousSpeechSource:
                        voice_marks=receipt.source._timing_marks_for_claimed_final(receipt)
                turn.metrics=self._metrics.begin(source,voice_marks)
                if external:self._mark(turn,"intentGeneration")
                elif kept is not None:self._mark(turn,"retainedReobserve")
            if resume_new is not None:resume_new.resume_started=True
            keep=True
            # Establish chronological input feedback before the original model
            # can emit progress. A local waiting card is not model submission.
            try:self._status(turn,"queued" if turn.queued else "waiting")
            except Exception:pass # optional local projection cannot un-admit retained input
            return True  # local bound input admission, not a model or D receipt
        finally:
            if not keep and type(sel) is HostTaskSelection:
                self._finish(a,sel,"retired")

    def _build_unsent_ticket(self,a,scope,sel):
        """Bind the current exact target manifest before any provider reservation.

        Rebinding an unsent FIFO entry is not replay: original audio claim,
        utterance/request identity, sequence and expiry remain unchanged.
        """
        if (type(sel) is not HostTaskSelection or sel.target is None or type(sel.allowed) is not frozenset
                or not sel.allowed or not sel.allowed<=ROUTES
                or type(sel.max_tokens) is not int or not 1<=sel.max_tokens<=16384
                or type(sel.context_allowed) is not bool or type(sel.want_frame) is not bool
                or sel.want_frame and scope.screen=="none"
                or any(r=="C" for r,_ in sel.allowed) and (not sel.want_frame or scope.input=="none")):
            return None
        resume_new=a.retained_new
        if self._c3_external(scope):
            # Actual bound durable review, not a timing/sample failure.
            for g,row in tuple(self._recent_dialogue.items()):
                if row[0][5]!=sel.authority_epoch:self._recent_dialogue.pop(g,None)
        b=Binding(sel.profile_ref,sel.task_id,sel.revision,a.utterance_id,1,a.source_epoch,
                  sel.authority_epoch,a.owner_generation,a.request_id,sel.provider_name,a.deadline_ns,
                  a.text,source=a.source,project_ref=sel.project_ref,dsh_session_ref=sel.dsh_session_ref)
        ticket=HostFirstTicket(a,sel,b,scope,self.host.assistant,self.host.dsh_project)
        direct=None
        if scope.model_receiver.provider=="deepseek-direct":
            dsh_receiver=getattr(scope,"dsh_receiver",None)
            prior=getattr(sel.target,"c_prior",None)
            from computer_engine.runtime.c_scheduler import NativeCTaskRef
            transition=(getattr(sel.target,"allow_new_transition",False) is True
                        and {("C","new"),("C","continue"),("C","revise")}<=sel.allowed)
            direct=direct_grant(scope.model_receiver.configuration,
                dsh_receiver.configuration if dsh_receiver is not None else None,scope.screen,scope.input,sel.allowed,
                prior_c=asdict(prior) if type(prior) is NativeCTaskRef and (resume_new is not None or any(
                    r=="C" and rel in ("continue","revise") for r,rel in sel.allowed)) else None,
                target_signature=getattr(scope,"target_signature",None),
                **({"c3_voice_generation":a.source_generation} if scope.c_trial==C_TRIAL_GOAL_CONTINUOUS and a.source=="voice" else {}),
                **({"c3_new_goal":True} if transition and resume_new is None else {}),
                **({"c3_intent_plan":a.intent_plan.physical_relation} if a.intent_plan is not None else {}),
                **({"c3_intent_generation":a.intent_generation} if self._c3_external(scope) and a.intent_generation else {}),
                **({"c3_previous_context":a.historical_context} if self._c3_external(scope) and a.historical_epoch==sel.authority_epoch and a.historical_context else {}),
                **({"c3_reobserve_new":resume_new.token} if resume_new is not None else {}),
                **({"c3_resume_suspended":sel.target.suspended_resume.token}
                   if getattr(sel.target,"suspended_resume",None) is not None else {}))
        tx=None
        if sel.targets is not None:
            from computer_engine.runtime.multi_target_route import TargetSet
            from computer_engine.runtime.multi_target_wire import reserve_message as reserve_v2,HostTargetTransaction
            if direct is None or not sel.context_allowed or sel.context:return False
            envelope=TargetSet(b,sel.targets)
            if sel.allowed!={("A",None)}|{pair for target in envelope.targets for pair in target.allowed}:return False
            header=reserve_v2(envelope,request_seq=a.request_seq,clock_ref=self.clock_ref,direct=direct)
            tx=HostTargetTransaction(envelope,header)
        else:
            header=reserve_message(b,sel.context,request_seq=a.request_seq,clock_ref=self.clock_ref,
                                   context_allowed=sel.context_allowed,want_frame=sel.want_frame,direct=direct)
        return (ticket,header,tx) if self._ticket_current_locked(ticket) else None

    def _refresh_queued_c3_locked(self,t):
        # Never rebind a provider reservation, claimed/reobserved final or a
        # different profile/review. Only the local unsent FIFO manifest ages.
        old=t.ticket;a=old.input
        if (not t.refreshable or not t.queued or old.scope.c_trial!=C_TRIAL_GOAL_CONTINUOUS):
            return True
        if (self._closed or t.veto.is_set() or t.task is not None or t.reserved is not None
                or t.request_sent or self._now()>=a.deadline_ns or self.selected()!=old.scope
                or self.host.assistant is not old.profile or self.host.dsh_project!=old.project
                or not self.ready(old.scope)):
            return False
        sel=None;keep=False
        try:
            sel=self._bind(a,old.scope)
            if (type(sel) is not HostTaskSelection or any(getattr(sel,k)!=getattr(old.selection,k)
                    for k in ("profile_ref","project_ref","authority_epoch","provider_name"))):
                return False
            made=self._build_unsent_ticket(a,old.scope,sel)
            if not made:return False
            t.ticket,t.header,t.target_tx=made
            t.refreshable=False;keep=True
            self._finish(a,old.selection,"rebound")
            return True
        except Exception:return False
        finally:
            if not keep and type(sel) is HostTaskSelection:
                self._finish(a,sel,"rebound")

    def _ticket_current_locked(self,ticket):
        try:return (not self._closed and not self.host._closing and self.host.dsh is self.gateway
                    and self.host.assistant is ticket.profile and self.host.dsh_project==ticket.project
                    and self._now()<ticket.binding.deadline_ns and self._current(ticket) is True)
        except Exception:return False

    def _task_live(self,t):
        with self.host.lock:
            return (self._turns.get(t.ticket.binding.request_id) is t and not t.veto.is_set() and not t.superseded
                    and (not self._c3_external(t.ticket.scope) or t.ticket.input.intent_generation==self._intent_choice_seq)
                    and self._ticket_current_locked(t.ticket))

    def _live(self,t):
        return not self._physical_detached and not t.ticket.input.offline_intent and self._task_live(t) and self.pipe.ready and not self.pipe.closed and not self.pipe.stopping

    def authoritative_reservation(self,header):
        """Exact Host ledger check for the private provider/owner reservation."""
        with self.host.lock:
            t=self._turns.get(header.get("request_id")) if type(header) is dict else None
            return t is not None and t is self._active_turn and t.header==header and self._live(t)

    def _claim_lane(self,t):
        # Original authenticated turn remains in the exact ledger. This
        # fact only changes reply demux/scheduling, never grants input.
        return (t.claim_pending and t.accepted and t.terminal_seen
                and t.ticket.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS
                and self._turns.get(t.ticket.binding.request_id) is t)

    def _begin_claim_lane_locked(self,t):
        if (t is not self._active_turn or not t.accepted or not t.terminal_seen
                or t.ticket.scope.c_trial!=C_TRIAL_GOAL_CONTINUOUS or self.gateway is not None
                or not self.host._native_direct_only):return False
        t.claim_pending=True
        self._active_turn=None
        self._mark(t,"claimPending")
        self._advance_locked()
        return True

    def _finish_queued_locked(self,t,status="queue_retired"):
        rid=t.ticket.binding.request_id
        if self._turns.get(rid) is not t or t is self._active_turn or self._claim_lane(t):return
        if t.ticket.input.retained_new is not None:
            self._finish_resume_new(t.ticket.input.retained_new,"computer_update_unverified")
        if t.expiry is not None:t.expiry.cancel();t.expiry=None
        self._mark(t,"queuedRetired")
        # This exact already-bound final never reached the original model.
        # Do not reinterpret it against a later task/revision or auto-retry.
        try:self._status(t,status,allow_retired=True)
        finally:
            self._turns.pop(rid,None)
            self._finish(t.ticket.input,t.ticket.selection,"retired")

    def _expire_queued(self,t):
        with self.host.lock:
            if t is not self._active_turn and not self._claim_lane(t) and self._turns.get(t.ticket.binding.request_id) is t:
                if self._now()>=t.ticket.binding.deadline_ns or t.veto.is_set():
                    try:self._finish_queued_locked(t)
                    finally:self._advance_locked()

    def _advance_locked(self):
        if self._closed or self._active_turn is not None:return
        for t in tuple(self._turns.values()):
            if t.superseded or self._claim_lane(t):continue
            offline=((self._physical_detached or t.ticket.input.offline_intent or t.ticket.binding.owner_generation!=self.generation) and not t.request_sent and t.ticket.input.intent_plan is None
                     and t.ticket.input.retained_new is None and self._intent_live(t.ticket) and not t.veto.is_set())
            if not offline and (not self._refresh_queued_c3_locked(t) or not self._live(t)):
                try:self._finish_queued_locked(t)
                except Exception:pass  # failed trusted projection cannot wedge queue
                continue
            if t.expiry is not None:t.expiry.cancel();t.expiry=None
            self._active_turn=t
            t.queue=FirstReplyQueue(maxsize=128)
            if t.queued:
                try:self._status(t,"waiting")
                except Exception:pass
            t.task=asyncio.create_task(self._drive(t))
            return
        self._maybe_plan_intent_locked()

    def detach_physical(self):
        with self.host.lock:
            if self._closed or self._offline_scope is None or self._offline_scope() is None:return False
            self._physical_detached=True
            for t in tuple(self._turns.values()):
                if t.intent_started and t.proven_unsent:continue # same existing pinned model, no replay
                if t.request_sent or t.accepted or t.ticket.input.intent_plan is not None or t.ticket.input.retained_new is not None:
                    # A possibly submitted model or physical command is not
                    # replayable and cannot inherit any new owner generation.
                    t.veto.set()
            for k in tuple(self._kept_c.values()):self._drop_kept(k,"computer_update_unverified")
            self._advance_locked();return True

    def reattach_physical(self,pipe,owner_generation,clock_ref):
        # Sole existing logical ingress, now attached to an authenticated
        # positively released replacement physical generation. No old
        # reservation, nonce, frame, transfer or input identity is migrated.
        with self.host.lock:
            evidence=pipe.direct_evidence if type(pipe) is NativePipeOwner else None
            if (self._closed or self.host._closing or not self._physical_detached
                    or self._offline_scope is None or self._offline_scope() is None
                    or type(owner_generation) is not int or owner_generation<=0
                    or owner_generation in self._owner_generations or type(clock_ref) is not str
                    or not pipe.ready or pipe.closed or pipe.stopping or type(evidence) is not dict
                    or evidence.get("review",{}).get("receiver",{}).get("owner_generation")!=owner_generation):return False
            # Existing consumed physical proposals remain fenced forever.
            # Already sealed no-POST offline work finishes under its exact
            # original logical envelope, even after this generation switch.
            for t in self._turns.values():
                if t.intent_started and t.proven_unsent:continue
                if t.request_sent or t.accepted:t.veto.set()
            self.pipe=pipe;self.generation=owner_generation;self.clock_ref=clock_ref
            self._owner_generations.add(owner_generation)
            self._physical_detached=False;self._intent_frame_cue=False
            self._advance_locked()
            return True

    def _intent_live(self,ticket):
        try:
            return (not self._closed and self._intent_current is not None
                    and ticket.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS and self.gateway is None
                    and self.host._native_direct_only is True and self._intent_current(ticket) is True)
        except Exception:return False

    def _choice_seq(self,t):
        # A fresh visual plan is not a newer user goal. Late retirement
        # of an old side-lane claim may never resurrect superseded intent.
        plan=t.ticket.input.intent_plan
        return plan.original.input.intent_generation if plan is not None else t.ticket.input.intent_generation

    def _mark_decision(self,t,relation):
        event={"pause":"decisionPause","end":"decisionEnd","new":"decisionNew",
               "continue":"decisionContinue","revise":"decisionRevise"}.get(relation)
        if event is not None:self._mark(t,event)

    def _select_intent_locked(self,t,*,control=None):
        seq=self._choice_seq(t)
        if seq!=self._intent_choice_seq or t.superseded:return False
        if control=="pause" and self._intent_wait is not None:
            self._intent_wait.paused=True
        else:self._intent_wait=None
        return True

    def _keep_declined_intent_locked(self,t,receipt):
        from computer_engine.runtime.c3_intent_only import IntentOnlyDecision
        if (self._choice_seq(t)!=self._intent_choice_seq or not self._intent_live(t.ticket)
                or not t.accepted or not t.c3_declined or t.veto.is_set()
                or receipt.get("target_alias") in t.target_veto):return None
        old=t.ticket.input.intent_plan
        if old is None:
            env=t.target_tx.envelope;alias=receipt.get("target_alias");relation=receipt.get("relation")
            target=env.target(alias)
            if (target is None or ("C",relation) not in target.allowed or type(receipt.get("goal")) is not str):return None
            # Exact already completed/accepted visual model terminal, not
            # a fabricated native claim. Discard action/coords entirely.
            decision=IntentOnlyDecision(env,"C",alias=alias,relation=relation,goal=receipt["goal"])
            old=_IntentPlan(t.ticket,decision,self._now()+t.ticket.scope.c3_max_seconds*1_000_000_000,decision.goal,t.ticket.input.ordinal)
        if t.ticket.input.intent_plan is not None:
            old.defer_visual_retry(self._now())
        self._intent_wait=old;t.intent_consumed=True
        self._intent_frame_cue=True  # only a LOCAL probe; cannot POST without native current proof
        return old.decision

    async def _retain_blocked_visual_goal(self,t,receipt):
        from computer_engine.runtime.c3_intent_only import IntentOnlyDecision
        with self.host.lock:
            if (not self._intent_live(t.ticket) or t.veto.is_set() or t.target_tx is None
                    or self._choice_seq(t)!=self._intent_choice_seq or t.superseded):return False
            old=t.ticket.input.intent_plan
            if old is not None and (self._intent_wait is not old or receipt.get("goal")!=old.goal
                    or receipt.get("relation")!=old.physical_relation or receipt.get("target_alias")!=old.physical_alias):return False
            def current(env,target,route,relation):
                return (env is t.target_tx.envelope and route=="C" and (route,relation) in t.ticket.selection.allowed
                        and target.alias not in t.target_veto and self._intent_live(t.ticket))
            fact=t.target_tx.blocked_goal(receipt,now_ns=self._now(),current=current)
            if fact is None:return False
            target,relation,goal=fact
            if old is None:
                if not self._select_intent_locked(t):return False
                decision=IntentOnlyDecision(t.target_tx.envelope,"C",alias=target.alias,relation=relation,goal=goal)
                old=_IntentPlan(t.ticket,decision,self._now()+t.ticket.scope.c3_max_seconds*1_000_000_000,goal,t.ticket.input.ordinal)
            else:old.defer_visual_retry(self._now())
            self._intent_wait=old;t.intent_consumed=True;self._intent_frame_cue=True
            self._remember_goal_locked(t,goal);self._mark_decision(t,relation)
            self._status(t,"computer_deferred")
        if self._intent_control is not None:
            try:await self._intent_control(t.ticket,old.decision)
            except Exception:pass
        return True

    async def _prepost_intent(self,t):
        t.proven_unsent=True
        if t.ticket.input.intent_plan is not None:
            # The same goal is still pending unless explicitly withdrawn.
            # Never restore it from an older request after Stop or mute.
            return True
        return await self._drive_intent_only(t)

    async def _drive_intent_only(self,t):
        # Authenticated unavailable is PRE-REQUEST. Never redirect a turn
        # after sending its original request, even on a pipe disconnect.
        from computer_engine.runtime.c3_intent_only import IntentOnlyAttempt,IntentOnlyDecision
        if (self._intent_provider is None or (t.request_sent or t.reserved is not None) and not t.proven_unsent or t.intent_started
                or t.ticket.input.intent_plan is not None or t.ticket.input.retained_new is not None
                or t.target_tx is None or not self._intent_live(t.ticket)):
            return False
        t.intent_started=True
        def current():
            with self.host.lock:
                return (self._turns.get(t.ticket.binding.request_id) is t and not t.veto.is_set()
                    and self._now()<t.ticket.binding.deadline_ns and self._intent_live(t.ticket))
        try:
            provider=self._intent_provider(t.ticket,current)
            if provider is None:return False
            a=t.ticket.input
            history=a.historical_context if a.historical_epoch==t.ticket.binding.authority_epoch else ""
            self._mark(t,"textOnlyAttempt")
            decision=await IntentOnlyAttempt(t.target_tx.envelope,provider,current=current,max_tokens=t.ticket.selection.max_tokens,now_ns=self._now,historical_context=history).run()
            if type(decision) is not IntentOnlyDecision or decision.envelope is not t.target_tx.envelope or not current():return False
            self._mark(t,"textOnly"+decision.route)
            self._mark_decision(t,decision.relation if decision.route=="C" else decision.disposition)
            if decision.route=="A" and decision.disposition in ("ready","clarify"):
                with self.host.lock:
                    if not current() or self._answer(t.ticket,decision.answer,decision.disposition) is not True:return False
                    self._remember_answer_locked(t,decision.answer)
                    self._mark(t,"publishedA");t.intent_consumed=True
                    k=self._intent_wait
                    if k is not None and k.original.input.voice_activation is t.ticket.input.voice_activation and t.ticket.input.source=="voice":
                        k.latest_ordinal=max(k.latest_ordinal,t.ticket.input.ordinal)
                    return True
            # Control requires exact old identity, not an invented claim.
            if await self._intent_control(t.ticket,decision) is not True or not current():return False
            with self.host.lock:
                if not current():return False
                if not self._select_intent_locked(t,control=decision.disposition if decision.route=="A" else None):return False
                if decision.route=="C":
                    if decision.alias in t.target_veto:return False
                    goal=decision.goal
                    if decision.relation=="continue":
                        app=getattr(self.host,"_native_first_application",None)
                        exact=getattr(t.ticket.selection.target,"c_prior",None)
                        if app is not None and app.ingress is self and app.native_c_prior()==exact:
                            goal=getattr(app,"_c_observed_goal",None) or goal
                    self._remember_goal_locked(t,goal)
                    self._intent_wait=_IntentPlan(t.ticket,decision,self._now()+t.ticket.scope.c3_max_seconds*1_000_000_000,goal,t.ticket.input.ordinal)
                    self._status(t,"computer_deferred",after_claim=self._physical_detached);t.intent_consumed=True
                return True
        except asyncio.CancelledError:raise
        except Exception:return False

    def _maybe_plan_intent_locked(self):
        # Only a fresh native reserve can make this sealed intent executable.
        # Frame event is a wakeup hint, not visual or physical authority.
        k=self._intent_wait
        if self._physical_detached or k is None or k.paused or self._active_turn is not None or any(not t.superseded and not self._claim_lane(t) for t in self._turns.values()) or not self._intent_frame_cue:return
        if self._now()<k.next_probe_ns:return
        self._intent_frame_cue=False
        if self._now()>=k.deadline or k.original.input.intent_generation!=self._intent_choice_seq or not self._intent_live(k.original):
            self._intent_wait=None;return
        old=k.original.input;scope=k.original.scope
        # Only the trusted, positively released reattach changes this native
        # incarnation. A retained logical continue/revise becomes fresh
        # physical planning on that owner, with the same logical TaskID,
        # never an invented old native ref or stale frame.
        if self.generation!=k.original.binding.owner_generation:k.reattached=True
        if not self.ready(scope) or self._seq>=2**63-2:return
        self._seq+=1
        a=AdmittedFirstInput(k.goal,old.source,old.source_generation,old.source_epoch,old.ordinal,None,
            old.utterance_id,secrets.token_hex(16),self._seq,self.generation,min(k.deadline,self._now()+self.ttl),
            voice_activation=old.voice_activation,intent_plan=k,intent_generation=old.intent_generation)
        sel=None;keep=False
        try:
            sel=self._bind(a,scope)
            if (type(sel) is not HostTaskSelection or any(getattr(sel,q)!=getattr(k.original.selection,q) for q in
                    ("profile_ref","project_ref","authority_epoch","provider_name"))):return
            wanted=k.decision.envelope.target(k.decision.alias)
            target=next((x for x in sel.targets or () if x.alias==k.physical_alias and ("C",k.physical_relation) in x.allowed),None)
            if target is None:return
            if k.physical_alias=="t1" and (target.task_id,target.prior_revision,target.native_task_id)!=(wanted.task_id,wanted.prior_revision,wanted.native_task_id):
                return # retained logical goal stays; wrong old physical ref never resumes
            made=self._build_unsent_ticket(a,scope,sel)
            if not made:return
            ticket,header,tx=made
            t=_Turn(ticket,header,target_tx=tx)
            if self._metrics is not None:t.metrics=self._metrics.begin_visual_plan(a.source)
            self._turns[a.request_id]=t;keep=True
            self._advance_locked()
        finally:
            if not keep and type(sel) is HostTaskSelection:self._finish(a,sel,"retired")

    def _start(self,t):
        with self.host.lock:
            if self._closed or self._turns.get(t.ticket.binding.request_id) is not t:return
            if t is not self._active_turn and t.task is None and t.expiry is None:
                left=max(0.,(t.ticket.binding.deadline_ns-self._now())/1e9)
                t.expiry=self.loop.call_later(left,self._expire_queued,t)
            self._advance_locked()

    def bind_official_first_provider(self,access):
        # Trusted actual paired launcher only. Never a renderer/IPC choice.
        from .official_first_provider_relay import OfficialFirstProviderRelay
        with self.host.lock:
            if self._closed or self._turns or self._provider_relay is not None:return False
            self._provider_relay=OfficialFirstProviderRelay(self,access)
            return True

    def on_native_event(self,generation,event):
        """Trusted NativePipeOwner on_event; return False for all old events."""
        if self._physical_detached:return False
        if (generation==self.generation and type(event) is dict and event.get("type")=="frame"
                and event.get("sent") is True and type(event.get("frame_seq")) is int):
            def cue():
                with self.host.lock:
                    self._intent_frame_cue=True
                    if self._intent_wait is not None:self._maybe_plan_intent_locked()
            try:self.loop.call_soon_threadsafe(cue)
            except RuntimeError:pass
            return False
        if type(event) is dict and event.get("type")=="first_provider":
            return True if self._provider_relay is None else self._provider_relay.on_event(generation,event)
        if type(event) is not dict or event.get("type")!="first_decision":return False
        if generation!=self.generation or set(event)!={"type","data"} or type(event["data"]) is not dict:return True
        r=dict(event["data"])
        if type(r.get("v")) is int and r["v"]==2:
            from computer_engine.runtime.multi_target_wire import valid_reply_wire as validate
        else:validate=valid_reply_wire
        if not validate(r):
            with self.host.lock:
                active=self._active_turn
                if active is not None and r.get("request_id")==active.ticket.binding.request_id:
                    self._mark(active,"replyWireRejected")
            return True
        if r["op"]=="computer_state":
            with self.host.lock:
                if self._report_c_state is None:return True
                if self._report_c_state(r):return True
                t=self._turns.get(r["request_id"])
                # The ordered native claim may be queued but the Host has
                # not resumed its await yet. Keep only bounded metadata,
                # never allow a progress receipt to create a claimed target.
                if (t is not None and (t is self._active_turn or self._claim_lane(t)) and t.accepted
                        and t.reserved is not None and r["nonce"]==t.reserved["nonce"]
                        and r["header_hash"]==digest(t.header) and r["v"]==t.header["v"]
                        and r.get("target_set_hash")==t.header.get("target_set_hash")
                        and len(t.c_states)<2):
                    t.c_states.append(r)
            return True
        if r["op"]=="reobserve":
            with self.host.lock:
                kept=self._kept_c.get(r["request_id"])
                if (kept is None or r["nonce"]!=kept.nonce or r["header_hash"]!=kept.header_hash
                        or r["retained_final"]!=kept.token or kept.observation is not None):return True
                if kept.execution_ref is None:
                    if r.get("v")!=1:return True
                elif (r.get("v")!=2 or (r.get("target_set_hash"),r.get("receipt_hash"),r.get("target_alias"),r.get("execution_ref"))!=
                        (kept.target_set_hash,kept.receipt_hash,kept.target_alias,asdict(kept.execution_ref))):return True
                if (r.get("transition")!=kept.transition or
                        r.get("retained_goal_deadline_ns")!=(kept.deadline if kept.transition is not None else None)):return True
                kept.observation=r["status"]
                if kept.confirmed:self.loop.call_soon_threadsafe(self._observe_kept,kept)
            return True
        with self.host.lock:
            t=self._turns.get(r["request_id"])
            if (t is None or (t is not self._active_turn and not self._claim_lane(t)) or r["v"]!=t.header["v"]
                    or r.get("target_set_hash")!=t.header.get("target_set_hash")
                    or r["header_hash"]!=digest(t.header) or
                    t.reserved is not None and r.get("nonce")!=t.reserved["nonce"] and not (
                        t.request_sent and t.target_tx is not None and r["op"]=="reserved")):
                return True
        try:self.loop.call_soon_threadsafe(self._deliver,t,r)
        except RuntimeError:t.veto.set()
        return True

    def _deliver(self,t,r):
        if t.queue is None or t.veto.is_set():return
        try:
            if t.queue.put_nowait(r):self._mark(t,"replyDeltaCoalesced")
        except asyncio.QueueFull:
            self._mark(t,"replyQueueFull")
            t.veto.set()

    async def _send(self,t,message):
        if not self._live(t):raise RuntimeError("retired first request")
        await self.pipe.send(EVENT,message)

    async def _next(self,t):
        # Waiting is not sending data or claiming input. The isolated C3
        # model path need not reread SQLite and all selected/OS capabilities
        # forty times per second merely because no packet has arrived. Keep
        # 25ms local veto/deadline/peer checks; independently recheck actual
        # durable authority periodically and before accepting EVERY packet.
        c3=(t.ticket.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS
            and self.gateway is None and self.host._native_direct_only is True)
        next_scope_check=0.
        while True:
            now=time.monotonic()
            if not c3 or now>=next_scope_check:
                if not self._live(t):break
                next_scope_check=now+.15
            else:
                # No cached positive scope is returned to a caller or sent
                # to native here. Immediate user/owner retire remains local.
                with self.host.lock:
                    ticket=t.ticket;h=self.host;p=ticket.selection.target
                    local=(self._turns.get(ticket.binding.request_id) is t and not t.veto.is_set()
                           and not self._closed and not h._closing and h.dsh is self.gateway
                           and h.assistant is ticket.profile and h.dsh_project==ticket.project
                           and self.pipe.ready and not self.pipe.closed and not self.pipe.stopping)
                    if local and getattr(p,"route",None)=="C" and ticket.input.source=="voice":
                        local=voice_activation_current(ticket.input.voice_activation,ticket.scope,
                            h._interaction_consent,ticket.input.source_generation)
                    if not local:break
            left=(t.ticket.binding.deadline_ns-self._now())/1e9
            if left<=0:break
            try:r=await asyncio.wait_for(t.queue.get(),min(.025,left))
            except asyncio.TimeoutError:continue
            if c3 and not self._live(t):break
            return r
        if not t.terminal_seen:self._mark(t,"replyBeforeTerminalRetired")
        self._mark(t,"replyWaitRetired" if t.veto.is_set() else
                   "replyWaitDeadline" if self._now()>=t.ticket.binding.deadline_ns else "replyWaitAuthorityLost")
        raise RuntimeError("first request retired or expired")

    def _status(self,t,status,value=None,*,allow_retired=False,after_claim=False):
        with self.host.lock:
            if (t.superseded or self.host._closing or self.host.assistant is not t.ticket.profile
                    or self.host.dsh_project!=t.ticket.project):return
            if not allow_retired and not (self._task_live(t) if after_claim else self._live(t)):return
            self._report(t.ticket,status,value)

    async def _cancel(self,t):
        with self.host.lock:
            if t.reserved is None or t.cancel_sent or t.ticket.binding.owner_generation!=self.generation:return
            t.cancel_sent=True;pipe=self.pipe
            if t.target_tx is not None:
                from computer_engine.runtime.multi_target_wire import cancel_message as cancel_v2
                t.target_tx.retire();message=cancel_v2(t.header,t.reserved)
            else:message=cancel_message(t.header,t.reserved)
        try:await pipe.send(EVENT,message)
        except Exception:pass  # local veto survives missing receipt; no retry

    def _drop_kept(self,kept,reason=None):
        # Caller owns original Host lock, or the timeout obtains it here.
        with self.host.lock:
            if self._kept_c.get(kept.request_id) is not kept:return False
            self._kept_c.pop(kept.request_id)
            if kept.expiry is not None:kept.expiry.cancel()
            if reason and (kept.transition is not None or kept.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS and kept.target_set_hash is not None):
                self._cancel_retained_new(kept)
            if reason and kept.confirmed and self._report_kept is not None:
                try:self._report_kept(kept,reason)
                except Exception:pass
            return True

    def _cancel_retained_new(self,k):
        # A retained candidate owns no new physical input yet. Cancel its
        # exact generation/reservation, not the original parked task. C3
        # same-goal reobservation also needs cleanup on expiry/mic retirement.
        same=(k.transition is None and k.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS
              and k.relation in ("continue","revise") and k.target_set_hash is not None)
        if (not same and k.transition not in ("replace","queue","suspend")) or k.cancelled:return False
        k.cancelled=True
        message=dict(v=2,op="cancel",request_id=k.request_id,nonce=k.nonce,
                     header_hash=k.header_hash,target_set_hash=k.target_set_hash)
        from computer_engine.runtime.multi_target_wire import valid_request_wire
        if not valid_request_wire(message):return False
        async def send():
            if self.pipe.ready and not self.pipe.closed and not self.pipe.stopping:
                try:await self.pipe.send(EVENT,message)
                except Exception:pass
        try:self.loop.call_soon_threadsafe(lambda:asyncio.create_task(send()))
        except RuntimeError:pass
        return True

    def _finish_resume_new(self,k,reason):
        cancelled=self._cancel_retained_new(k)
        if cancelled and self._report_kept is not None:
            try:self._report_kept(k,reason)
            except Exception:pass

    def pending_c3_new(self):
        # One bounded independent goal transition per original physical
        # owner in this milestone. Other A and exact old corrections remain.
        with self.host.lock:
            rows=tuple(k for k in self._kept_c.values() if k.transition is not None)
            if len(rows)>1:raise RuntimeError("multiple retained C3 new goals")
            return rows[0] if rows else None

    def _retain_c(self,t,proposal):
        # Called under original Host lock after actual task relation
        # authorization, *before* any C accept message goes on the pipe.
        prior=t.ticket.selection.target.c_prior;b=t.ticket.binding
        if (len(self._kept_c)>=MAX_ACTIVE or self._now()>=b.deadline_ns or t.veto.is_set()
                or t.header["direct_grant"].get("prior_c")!=asdict(prior)):return None
        k=_KeptC(b.request_id,t.reserved["nonce"],digest(t.header),secrets.token_hex(32),t.ticket.profile,
            t.ticket.project,t.ticket.scope,prior,b,t.ticket.input.source_generation,t.ticket.input.ordinal,
            proposal["relation"],b.deadline_ns,intent_generation=t.ticket.input.intent_generation)
        self._kept_c[k.request_id]=k
        k.expiry=self.loop.call_later(max(0.,(k.deadline-self._now())/1e9),self._drop_kept,k,"computer_update_expired")
        return k

    def _retain_c_multi(self,t,receipt,envelope,target):
        from computer_engine.runtime.multi_target_wire import execution_ref
        prior=t.ticket.selection.target.c_prior;b=t.ticket.binding;x=execution_ref(envelope,target.alias)
        now=self._now();transition=receipt.get("transition");superseded=None
        if (len(self._kept_c)>=MAX_ACTIVE or now>=b.deadline_ns or t.veto.is_set()
                or envelope is not t.target_tx.envelope or target.alias in t.target_veto
                or prior is None or t.header["direct_grant"].get("prior_c")!=asdict(prior)):return None
        if transition is not None:
            # The first decision has only selected a *new* logical TaskID,
            # and explicitly requested replacement or queue. It may wait
            # beyond that first model TTL, bounded by reviewed C3 scope.
            if (transition not in ("replace","queue","suspend") or t.ticket.scope.c_trial!=C_TRIAL_GOAL_CONTINUOUS
                    or receipt["relation"]!="new" or target.alias!="new"
                    or t.header["direct_grant"].get("c3_new_goal") is not True
                    or (x.task_id,x.revision,x.prior_revision,x.native_task_id)!=(b.task_id,1,None,None)
                    or x.task_id==prior.task_id or type(receipt.get("goal")) is not str
                    or not receipt["goal"].strip()):return None
            superseded=self.pending_c3_new()
            if superseded is not None:
                # A newer model-identified replacement supersedes the
                # exact older retained candidate, never a different owner
                # or activation. Do not cancel the original park before
                # the native owner sees the newer exact replacement.
                if (transition!="replace" or superseded.prior!=prior or superseded.scope!=t.ticket.scope
                        or superseded.profile is not t.ticket.profile or superseded.project!=t.ticket.project
                        or superseded.voice_activation is not t.ticket.input.voice_activation
                        or superseded.generation!=t.ticket.input.source_generation):return None
            deadline=now+t.ticket.scope.c3_max_seconds*1_000_000_000
        else:
            if (x.task_id,x.prior_revision,x.native_task_id)!=(prior.task_id,prior.revision,prior.native_task_id) or x.revision!=prior.revision+1:return None
            deadline=b.deadline_ns
        k=_KeptC(b.request_id,t.reserved["nonce"],digest(t.header),secrets.token_hex(32),t.ticket.profile,
            t.ticket.project,t.ticket.scope,prior,b,t.ticket.input.source_generation,t.ticket.input.ordinal,
            receipt["relation"],deadline,execution_ref=x,target_alias=target.alias,
            target_set_hash=envelope.target_set_hash,receipt_hash=digest(receipt),
            voice_activation=t.ticket.input.voice_activation,transition=transition,
            goal=receipt.get("goal") if transition is not None else None,intent_generation=t.ticket.input.intent_generation)
        if (k.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS and b.source=="voice"
                and not voice_activation_current(k.voice_activation,k.scope,self.host._interaction_consent,k.generation)):
            return None
        if superseded is not None:
            self._drop_kept(superseded) # no stale ready -> no later old allocation
        self._kept_c[k.request_id]=k
        k.expiry=self.loop.call_later(max(0.,(k.deadline-self._now())/1e9),self._drop_kept,k,"computer_update_expired")
        return k

    def _observe_kept(self,k):
        with self.host.lock:
            if self._kept_c.get(k.request_id) is not k or not k.confirmed or k.observation is None or self._c3_external(k.scope) and k.intent_generation!=self._intent_choice_seq:return
            # No automatic retry on unknown effect or deadline. The raw old
            # proposal was never retained. Fresh input goes to the existing FIFO.
            if k.transition is None:self._drop_kept(k)
            accepted=False
            if (not self._closed and k.observation=="ready" and self._now()<k.deadline
                    and self.host.assistant is k.profile and self.host.dsh_project==k.project
                    and self.selected()==k.scope and self.os_permission(k.scope)
                    and (k.scope.c_trial!=C_TRIAL_GOAL_CONTINUOUS or k.binding.source!="voice"
                         or voice_activation_current(k.voice_activation,k.scope,self.host._interaction_consent,k.generation))):
                b=k.binding
                accepted=self._enqueue_locked(b.final_text,b.source,k.generation,b.source_epoch,k.ordinal,None,kept=k)
            if k.transition is not None:
                self._drop_kept(k)
                if not accepted:self._cancel_retained_new(k)
            elif not accepted and k.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS:
                self._cancel_retained_new(k)
            if self._report_kept is not None:
                try:self._report_kept(k,"computer_reobserved" if accepted else "computer_update_unverified")
                except Exception:pass

    def retire_c3_voice(self,activation):
        # Exact local voice-control retirement. Never match only a task ID:
        # a keyboard correction of that very task may be queued as well.
        with self.host.lock:
            if (type(activation) is not InteractionActivation
                    or activation.controller is not self.host._interaction_consent
                    or activation.scope.c_trial!=C_TRIAL_GOAL_CONTINUOUS
                    or activation.text_only or activation.local_current()):return False
            if self._intent_wait is not None and self._intent_wait.original.input.voice_activation is activation:self._intent_wait=None
            for k in tuple(self._kept_c.values()):
                if k.voice_activation is activation:
                    self._drop_kept(k,"computer_update_stopped")
            for t in tuple(self._turns.values()):
                ad=t.ticket.input;p=t.ticket.selection.target
                if ad.voice_activation is not activation or t.ticket.scope!=activation.scope:continue
                if getattr(p,"route",None) not in (None,"C"):continue
                aliases={x.alias for x in (t.ticket.selection.targets or ())
                         if any(r=="C" for r,_ in x.allowed)}
                t.target_veto.update(aliases)
                if ad.intent_plan is not None:t.veto.set()
                if ad.retained_new is not None:
                    # This is already a retained C goal, not an ordinary
                    # unclassified utterance eligible for a new A answer.
                    self._finish_resume_new(ad.retained_new,"computer_update_stopped")
                if getattr(p,"route",None)=="C" or ad.retained_new is not None:
                    # This one already-selected C may have crossed accept.
                    # Cancel its exact nonce; no unrelated turn retirement.
                    t.veto.set()
                    try:
                        if t is self._active_turn or self._claim_lane(t):
                            self.loop.call_soon_threadsafe(lambda turn=t:asyncio.create_task(self._cancel(turn)))
                        else:self.loop.call_soon_threadsafe(self._expire_queued,t)
                    except RuntimeError:pass
            return True

    def retained_prior_for_stop(self,task_id,revision):
        with self.host.lock:
            matches={k.prior for k in self._kept_c.values() if k.confirmed and k.transition is None
                and self.host.assistant is k.profile and self.host.dsh_project==k.project
                and (k.execution_ref or k.binding).task_id==task_id and (k.execution_ref or k.binding).revision==revision}
            return next(iter(matches)) if len(matches)==1 else None

    def pending_claim_target(self,t,*,verify=False):
        # Only a selected and accepted C3 terminal whose native claim is
        # genuinely still pending. Neither a model hint nor an eventual
        # native task number can mint a Stop target. This includes the
        # separate exact claim lane, not just the model FIFO foreground.
        with self.host.lock:
            if (type(t) is not _Turn or self._closed or self._physical_detached
                    or self._turns.get(t.ticket.binding.request_id) is not t
                    or not (t is self._active_turn or self._claim_lane(t))
                    or t.superseded or t.veto.is_set() or not t.accepted or not t.terminal_seen
                    or t.target_claim is not None or t.target_tx is None or t.reserved is None
                    or t.ticket.scope.c_trial!=C_TRIAL_GOAL_CONTINUOUS or t.header.get("v")!=2
                    or t.ticket.binding.owner_generation!=self.generation
                    or t.ticket.input.intent_generation!=self._intent_choice_seq):return None
            p=t.ticket.selection.target;target=t.target_tx.envelope.target(t.accepted_alias)
            if (target is None or getattr(p,"route",None)!="C" or getattr(p,"selected_target",None) is not target
                    or target.alias in t.target_veto):return None
            app=getattr(self.host,"_native_first_application",None)
            if verify and (app is None or app.ingress is not self or app.grant_current(t.ticket) is not True):return None
            return target

    def stop_pending_claim(self,request_id,task_id,revision):
        # Exact menu gesture: match the selected original reservation by
        # request id AND logical target. Do not call broad task/revision
        # cancellation which could match a newer correction of that goal.
        if type(request_id) is not str or type(task_id) is not str or type(revision) is not int:return False
        with self.host.lock:
            t=self._turns.get(request_id)
            target=self.pending_claim_target(t,verify=True)
            if target is None or (target.task_id,target.revision)!=(task_id,revision):return False
            t.veto.set();t.target_veto.add(target.alias)
            # If the exact current retained attempt was still present, its
            # user-selected logical goal is also withdrawn, never restored.
            if t.ticket.input.intent_plan is not None and self._intent_wait is t.ticket.input.intent_plan:
                self._intent_wait=None;self._intent_frame_cue=False
            # A native claim might already have crossed the wire. Report
            # only the local withdrawal/result uncertainty; actual physical
            # release is separately established by the original native owner.
            try:self._status(t,"withdrawn_unknown",allow_retired=True)
            except Exception:pass
            try:self.loop.call_soon_threadsafe(lambda:asyncio.create_task(self._cancel(t)))
            except RuntimeError:pass # local veto still applies, no fiction of release
            return True

    def stop(self,task_id,revision,*,c_prior=None):
        """Host exact TaskID/revision Stop, separate from mute and other turns."""
        with self.host.lock:
            cancelled=False
            # A sealed no-frame goal exists even when there is no live
            # request, allocated native ref or retained handoff to cancel.
            plan=self._intent_wait
            if plan is not None and type(revision) is int and revision>0:
                target=plan.decision.envelope.target(plan.decision.alias)
                b=plan.original.binding
                if ((task_id,revision)==(b.task_id,b.revision) or
                        task_id==target.task_id and revision in (target.revision,target.prior_revision)):
                    self._intent_wait=None
                    self._intent_frame_cue=False
                    cancelled=True
                    if self._report_kept is not None:
                        try:self._report_kept(plan.original,"computer_update_stopped")
                        except Exception:pass
            for k in tuple(self._kept_c.values()):
                ref=k.execution_ref or k.binding
                if (task_id==ref.task_id and
                        (revision==ref.revision if k.transition is not None else revision in (k.prior.revision,ref.revision))):
                    cancelled=self._drop_kept(k,"computer_update_stopped") or cancelled
            matches=[]
            for t in self._turns.values():
                b=t.ticket.binding;p=t.ticket.selection.target
                exact=(b.task_id,b.revision)==(task_id,revision)
                if t.target_tx is not None:
                    # Stopping a pre-bound *old* target must not cancel an
                    # unclassified A or unrelated D. Veto that target now;
                    # cancel only the exact already selected execution.
                    selected=t.accepted_alias
                    target=next((x for x in t.target_tx.envelope.targets if x.task_id==task_id
                                 and revision in (x.revision,x.prior_revision)),None)
                    if target is not None:
                        t.target_veto.add(target.alias);cancelled=True
                        if (selected==target.alias or target.alias=="new" and exact and not t.accepted
                                or t.ticket.input.intent_plan is not None and t.ticket.input.intent_plan.physical_alias==target.alias):
                            matches.append(t)
                    elif exact and not t.accepted:matches.append(t)
                    continue
                if c_prior is None:
                    if exact:matches.append(t)
                    continue
                # V1 binds a candidate revision before the model chooses
                # the route. Holding that binding does NOT turn A into C.
                same=(getattr(p,"c_prior",None)==c_prior and b.task_id==c_prior.task_id
                      and b.revision==c_prior.revision+1)
                if not (same or exact):continue
                route=getattr(p,"route",None)
                if route=="C":matches.append(t)
                elif route is None and same:
                    # For an unclassified utterance, retain its model
                    # request, but atomically prevent any later C accept.
                    t.stopped_c=True;cancelled=True
            for t in matches:
                t.veto.set()
                if t.ticket.input.retained_new is not None:
                    self._finish_resume_new(t.ticket.input.retained_new,"computer_update_stopped")
                try:
                    if t is self._active_turn or self._claim_lane(t):
                        self.loop.call_soon_threadsafe(lambda turn=t:asyncio.create_task(self._cancel(turn)))
                    else:self.loop.call_soon_threadsafe(self._expire_queued,t)
                except RuntimeError:pass
            return bool(matches) or cancelled

    async def _drive(self,t):
        final=False;kept=None
        wire_before=getattr(self.pipe,"first_reply_wire_rejected",0)
        self._mark(t,"drive")
        try:
            b,sel=t.ticket.binding,t.ticket.selection
            if (self._physical_detached or t.ticket.input.offline_intent or t.ticket.binding.owner_generation!=self.generation) and not t.request_sent and t.ticket.input.intent_plan is None:
                t.proven_unsent=True
                if await self._drive_intent_only(t):final=True;return
                self._status(t,"unknown" if t.intent_started else "provider_unavailable",allow_retired=True);final=True;return
            self._intent_frame_cue=False
            await self._send(t,t.header)
            a=await self._next(t)
            if a["op"]=="unavailable":
                self._mark(t,"unavailable")
                if t.ticket.input.intent_plan is not None:
                    # No model POST. Keep goal for the next native frame.
                    final=True;return
                if await self._drive_intent_only(t):final=True;return
                self._status(t,"unknown" if t.intent_started else "provider_unavailable");final=True;return
            if a["op"]!="reserved" or a["max_tokens"]!=sel.max_tokens:
                raise RuntimeError("wrong provider reserve receipt")
            t.reserved=a
            self._mark(t,"reserved")
            if t.veto.is_set() or not self._live(t):raise RuntimeError("retired")
            request=t.target_tx.request(a) if t.target_tx is not None else request_message(t.header,a,b.final_text,sel.context)
            t.request_sent=True
            # The active turn serializes visual planning. A request write
            # consumes no logical goal and grants no physical input.
            self._mark(t,"requestWriteStart")
            await self._send(t,request)
            self._mark(t,"requestWritten")
            submitted=await self._next(t)
            if submitted["op"]=="receipt" and submitted.get("status")=="not_admitted" and submitted.get("model_terminal") is False:
                self._mark(t,"rejected")
                if not await self._prepost_intent(t):self._status(t,"unknown" if t.intent_started else "not_admitted")
                final=True;return
            if submitted["op"]!="submitted":raise RuntimeError("first local submit unconfirmed")
            self._mark(t,"submitted")
            hint=None;provisional=[];answer_bytes=0
            while True:
                r=await self._next(t)
                # Transport delivery may have queued an old nonce before the
                # Host acknowledged the replacement. Never project stale deltas.
                if r["op"]!="reserved" and r.get("nonce")!=a["nonce"]:continue
                if r["op"]=="reserved" and t.target_tx is not None and hint is None and not provisional:
                    # This authenticated owner can re-reserve only after a local
                    # pre-stream frame miss. Never replay a POST or fresh user
                    # admission. The target transaction enforces exactly once.
                    request=t.target_tx.renew_unsent_frame(r)
                    a=t.reserved=r
                    await self._send(t,request)
                    submitted=await self._next(t)
                    if submitted.get("nonce")!=a["nonce"]:raise RuntimeError("stale renewed local receipt")
                    if submitted["op"]=="receipt" and submitted.get("status")=="not_admitted" and submitted.get("model_terminal") is False:
                        self._mark(t,"rejected")
                        if not await self._prepost_intent(t):self._status(t,"unknown" if t.intent_started else "not_admitted")
                        final=True;return
                    if submitted["op"]!="submitted":raise RuntimeError("renewed local submit unconfirmed")
                    continue
                if r["op"]=="provisional":
                    if "route" in r:
                        if hint is not None:raise RuntimeError("repeated route")
                        hint=r["route"]
                        self._mark(t,"routeHint")
                        self._status(t,"route_hint",hint)
                    else:
                        if hint!="A":raise RuntimeError("unexpected provisional text")
                        # Each delta passed valid_reply_wire. Bound the whole
                        # answer without hashing its growing prefix per token.
                        answer_bytes+=len(r["delta"].encode())
                        if answer_bytes>TEXT_BYTES:raise ValueError("oversized answer")
                        provisional.append(r["delta"])
                        self._status(t,"answer_delta",r["delta"])
                    continue
                if r["op"]!="receipt":raise RuntimeError("unexpected owner receipt")
                t.terminal_seen=True
                break
            if r["status"]!="completed":
                self._mark(t,"nonterminal")
                if (r["status"]=="blocked_visual" and r.get("route")=="C" and r.get("model_terminal") is True
                        and (hint is None or hint=="C") and not provisional
                        and await self._retain_blocked_visual_goal(t,r)):
                    final=True;return
                if r["status"]=="not_admitted" and r.get("model_terminal") is False and hint is None and not provisional:
                    if await self._prepost_intent(t):final=True;return
                self._status(t,"unknown" if t.intent_started else r["status"]);final=True;return
            route=r["route"];rel=r.get("relation")
            self._mark(t,"terminal"+route)
            if hint is not None and hint!=route or provisional and (route!="A" or "".join(provisional)!=r["answer"]):
                self._mark(t,"replyStreamMismatch")
                raise RuntimeError("different final stream")
            if t.target_tx is not None:
                if self._c3_external(t.ticket.scope) and route in ("A","C"):
                    self._mark_decision(t,rel if route=="C" else r.get("disposition"))
                final=await self._complete_multi(t,a,r)
                return
            if ((route,rel) not in sel.allowed or route=="D" and
                    (self._dsh is None or rel!="new" and b.dsh_session_ref is None)):
                self._mark(t,"rejected")
                self._status(t,"route_not_authorized");return
            m=accept_message(t.header,a,r)
            # No external work in this Host transaction. Its actual task
            # owner changes relation/authority once, not the model or UI.
            with self.host.lock:
                if route=="C" and t.stopped_c:
                    self._mark(t,"rejected")
                    self._status(t,"route_not_authorized");return
                if not self._live(t) or self._authorize(t.ticket,r,a) is not True:
                    self._mark(t,"rejected");return
                if route=="C" and rel in ("continue","revise") and t.header.get("direct_grant",{}).get("prior_c") is not None:
                    kept=self._retain_c(t,r)
                    if kept is None:
                        self._mark(t,"rejected");return
                    m=accept_message(t.header,a,r,retained_final=kept.token)
            t.accepted=True
            await self._send(t,m)
            claimed=await self._next(t)
            if claimed["op"]=="deferred" and route=="C" and claimed["route"]=="C":
                # The original active task owner retains this accepted final
                # for its real observation/readback handoff. No provider
                # transfer, second model, or scheduled/complete claim.
                t.deferred=True
                if "direct_grant" in t.header:
                    if kept is None or self._kept_c.get(b.request_id) is not kept:raise RuntimeError("retained final expired")
                    kept.confirmed=True
                self._mark(t,"deferredC")
                self._status(t,"computer_deferred",after_claim=True)
                final=True
                return
            if claimed["op"]!="claimed" or claimed["route"]!=route:
                raise RuntimeError("unconfirmed proposal claim")
            self._mark(t,"claimed"+route)
            ref=claimed["dsh_session_ref"]
            if route=="A":
                if ref is not None:raise RuntimeError("A created a Session")
                with self.host.lock:
                    if not self._task_live(t) or self._answer(t.ticket,r["answer"],r["disposition"]) is not True:
                        raise RuntimeError("answer withheld")
                    self._remember_answer_locked(t,r["answer"])
                self._mark(t,"publishedA")
                final=True
            elif route=="C":
                if ref is not None:raise RuntimeError("C created a DSH Session")
                native_ref=None
                if "direct_grant" in t.header:
                    from computer_engine.runtime.c_scheduler import NativeCTaskRef
                    from computer_engine.runtime.first_decision_ipc import valid_native_c_ref
                    raw=claimed.get("native_ref")
                    if not valid_native_c_ref(raw):raise RuntimeError("unconfirmed exact native task")
                    native_ref=NativeCTaskRef(**raw)
                    if not native_ref.matches(b,native_ref.native_task_id):raise RuntimeError("wrong exact native task")
                with self.host.lock:
                    self._mark(t,"scheduledC")
                    self._status(t,"computer_scheduled",native_ref,after_claim=True)
                    if self._report_c_state is not None:
                        for state in t.c_states:self._report_c_state(state)
                    t.c_states.clear()
                final=True  # actual input/readback arrives on original native task
            else:
                expected=None if rel=="new" else b.dsh_session_ref
                if ref!=expected:raise RuntimeError("wrong official Session relation")
                # This is a real official adapter seam, not the old preview.
                result=await self._dsh.dispatch(t.ticket,r["goal"],rel,ref,lambda:self._task_live(t))
                self._mark(t,{"submitted":"submittedD","unknown":"unknownD","not_admitted":"deniedD"}[result.status])
                self._status(t,"dsh_"+result.status,result.session_ref,
                             allow_retired=result.status=="unknown",after_claim=True)
                final=True  # no automatic resubmission, no completed effect claim
        except asyncio.CancelledError:
            self._mark(t,"cancelled")
            raise
        except Exception:
            if not t.request_sent and not t.intent_started and t.ticket.input.intent_plan is None and not t.veto.is_set():
                # A reserve can never POST model work. If the pipe failed
                # before the original request write, the exact sealed final
                # may use the same pinned text-only provider. No ambiguous
                # original model request or alternate provider is retried.
                t.proven_unsent=True
                if await self._drive_intent_only(t):final=True;return
            if getattr(self.pipe,"first_reply_wire_rejected",0)>wire_before:self._mark(t,"replyWireRejected")
            self._mark(t,"unknown" if t.request_sent else "rejected")
            self._status(t,"withdrawn_unknown" if t.veto.is_set() and t.request_sent else
                         "unknown" if t.request_sent else "not_admitted",allow_retired=True)
        finally:
            try:
                if not final:await self._cancel(t)
            finally:
                with self.host.lock:
                    try:
                        if self._turns.get(t.ticket.binding.request_id) is t:
                            plan=t.ticket.input.intent_plan
                            if (plan is not None and self._intent_wait is plan and t.request_sent
                                    and not t.proven_unsent and not t.intent_consumed):
                                # A rejected planning result consumes no goal.
                                # Keep it in place, never restore a removed plan.
                                # A lost owner needs positive reattachment. With
                                # no receipt on a live pipe, do not repeat a POST.
                                lost=(self._physical_detached or self.generation!=t.ticket.binding.owner_generation
                                      or self.pipe.closed or self.pipe.stopping)
                                if t.accepted or (t.veto.is_set() and not lost):
                                    self._intent_wait=None
                                elif t.terminal_seen and not lost and self._intent_live(plan.original):
                                    plan.defer_visual_retry(self._now())
                                    t.intent_consumed=True
                                    try:self._status(t,"computer_deferred")
                                    except Exception:pass  # projection cannot block retirement
                                elif not lost:self._intent_wait=None
                            self._turns.pop(t.ticket.binding.request_id,None)
                            self._finish(t.ticket.input,t.ticket.selection,
                                         "retired" if t.superseded else
                                         "intent_deferred" if self._intent_wait is not None and (t.intent_consumed or
                                             t.accepted and getattr(t.ticket.selection.target,"route",None)=="A" and
                                             self._intent_wait.original.input.voice_activation is t.ticket.input.voice_activation and t.ticket.input.source=="voice") else
                                         "intent_answer" if t.intent_consumed else
                                         "deferred" if t.deferred else "declined" if t.c3_declined else
                                         "claimed" if final and t.accepted else
                                         "accepted_unknown" if t.accepted else "retired")
                    finally:
                        if self._active_turn is t:self._active_turn=None
                        resume=t.ticket.input.retained_new
                        if resume is not None and not (final and t.target_claim is not None
                                and t.target_claim.route=="C" and not t.target_claim.deferred):
                            self._finish_resume_new(resume,"computer_update_unverified")
                        if kept is not None:
                            if not (final and t.deferred and kept.confirmed):self._drop_kept(kept)
                            elif kept.observation is not None:self.loop.call_soon(self._observe_kept,kept)
                        self._advance_locked()

    async def _complete_multi(self,t,reserved,receipt):
        """Use same first lane and real Host authority; no second brain."""
        from computer_engine.runtime.multi_target_wire import VerifiedTargetReceipt
        from computer_engine.runtime.c_scheduler import NativeCTaskRef
        tx=t.target_tx;tkt=t.ticket;route=receipt["route"];rel=receipt.get("relation")
        kept=None
        def target_admissible(env,target,r,relation):
            return (env is tx.envelope and r==route and relation==rel and self._task_live(t)
                    and (target is None if r=="A" else target is not None and target is env.target(receipt.get("target_alias"))
                         and target.alias not in t.target_veto))
        try:
            with self.host.lock:
                if (route=="C" and tkt.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS
                        and sum(self._claim_lane(x) for x in self._turns.values())>=MAX_ACTIVE):
                    # Model already understood this final. Bound only
                    # physical pending receipt memory, not model admission.
                    self._status(t,"blocked_owner_input");return False
                if "overlay_count" in receipt and (tkt.scope.c_trial!=C_TRIAL_GOAL_CONTINUOUS
                        or route!="A" or reserved.get("frame_hash") is None):return False
                plan=tkt.input.intent_plan
                if plan is not None and (route!="C" or rel!=plan.physical_relation or receipt.get("goal")!=plan.goal
                        or receipt.get("target_alias")!=plan.physical_alias
                        or receipt.get("transition") not in ((None,"replace") if rel=="new" else (None,))):return False
                if (not self._live(t) or (route,rel) not in tkt.selection.allowed
                        or route=="D" and self._dsh_target is None):return False
                def authorize(env,target,r,relation):
                    return target_admissible(env,target,r,relation) and self._authorize(tkt,receipt,reserved) is True
                def retain(env,target,r,relation,transition=None):
                    nonlocal kept
                    if transition!=receipt.get("transition"):return None
                    kept=self._retain_c_multi(t,receipt,env,target)
                    if kept is None:return None
                    return (kept.token,kept.deadline) if transition is not None else kept.token
                # A true parked restore is already quiescent: no new
                # retained_final, no second first planning admission. The
                # private grant names exact old top token and t1 identity.
                restored="c3_resume_suspended" in t.header["direct_grant"]
                message=tx.accept(receipt,now_ns=self._now(),current=authorize,retain=None if restored else retain)
                if message is None:
                    self._mark(t,"rejected")
                    # In C3 a freshly current scope can still decline a
                    # stale/inconsistent model candidate or old target
                    # retention. That is a technical no-input decision, not
                    # a claim that the user must authorize again.
                    status="blocked_owner_input" if tkt.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS else "route_not_authorized"
                    self._status(t,status);return False
                t.accepted=True;t.accepted_alias=receipt.get("target_alias")
                if route=="C" or route=="A" and receipt.get("disposition") in ("pause","end"):
                    if not self._select_intent_locked(t,control=receipt.get("disposition") if route=="A" else None):return False
                    if route=="C":self._remember_goal_locked(t,receipt.get("goal"))
            await self._send(t,message)
            if route=="C" and tkt.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS:
                with self.host.lock:self._begin_claim_lane_locked(t)
            reply=await self._next(t)
            if route=="C":self._mark(t,"claimReceipt")
            declined=False;retained_decision=None
            with self.host.lock:
                from .native_c_trial import native_focus_trial
                if (route=="C" and (tkt.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS
                        or (rel=="new" and receipt.get("target_alias")=="new" and native_focus_trial(tkt.scope.c_trial)))
                        and reply.get("v")==2 and reply.get("op")=="retired" and reply.get("local_only") is True
                        and reply.get("request_id")==tkt.binding.request_id and reply.get("nonce")==reserved["nonce"]
                        and reply.get("header_hash")==reserved["header_hash"]
                        and reply.get("target_set_hash")==reserved["target_set_hash"]):
                    declined=True
                    if tkt.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS:
                        t.c3_declined=True
                        retained_decision=self._keep_declined_intent_locked(t,receipt)
                    self._mark(t,"nonterminal")
                    self._status(t,"computer_deferred" if retained_decision is not None else "blocked_owner_input")
                    tx.retire()
            if declined:
                # Exact old goal control, where a genuine old ref exists.
                # This does not assert old release or effect. Keep the
                # semantic decision even if the physical cancel fails.
                if retained_decision is not None and self._intent_control is not None:
                    try:await self._intent_control(tkt,retained_decision)
                    except Exception:pass
                return True
            with self.host.lock:
                fact=tx.claim(reply,now_ns=self._now(),current=target_admissible)
                if type(fact) is not VerifiedTargetReceipt or fact.route!=route:
                    raise RuntimeError("unconfirmed exact v2 claim")
                t.target_claim=fact
                if route=="A":
                    self._mark(t,"claimedA")
                    if fact.disposition not in ("pause","end"):
                        args=(tkt,fact.answer,fact.disposition)
                        if not self._task_live(t) or (self._answer(*args,overlay_presented=True) if fact.overlay_presented
                                else self._answer(*args)) is not True:
                            raise RuntimeError("answer withheld")
                        self._remember_answer_locked(t,fact.answer)
                        self._mark(t,"publishedA")
                        k=self._intent_wait
                        if k is not None and k.original.input.voice_activation is tkt.input.voice_activation and tkt.input.source=="voice":
                            k.latest_ordinal=max(k.latest_ordinal,tkt.input.ordinal)
                        return True
                    # The model's typed goal-control is not a chat answer or
                    # a visual effect receipt. Send the old exact owner wire
                    # outside Host lock, before retiring this speech decision.
                    if not self._task_live(t):return False
                else:
                    if fact.execution is None:raise RuntimeError("unconfirmed exact selected execution")
                    self._status(t,"target_claimed",fact,after_claim=True) # projection only; never changes Binding
                if route=="C":
                    if fact.deferred:
                        if (kept is None or self._kept_c.get(kept.request_id) is not kept
                                or fact.retained_final!=kept.token or fact.execution!=kept.execution_ref
                                or getattr(fact,"transition",None)!=kept.transition
                                or getattr(fact,"retained_goal_deadline_ns",None)!=(kept.deadline if kept.transition is not None else None)):
                            raise RuntimeError("unconfirmed exact retained C")
                        kept.confirmed=True;t.deferred=True
                        self._mark(t,"deferredC")
                        status={"queue":"computer_goal_queued","replace":"computer_goal_replacing"}.get(kept.transition,"computer_deferred")
                        self._status(t,status,after_claim=True)
                        return True
                    if receipt.get("transition") is not None:raise RuntimeError("new goal transition cannot claim physical input")
                    native_ref=NativeCTaskRef(**dict(fact.native_ref))
                    if not native_ref.matches(fact.execution,native_ref.native_task_id):
                        raise RuntimeError("wrong exact native execution")
                    self._mark(t,"claimedC");self._mark(t,"scheduledC")
                    self._status(t,"computer_scheduled",native_ref,after_claim=True)
                    if self._report_c_state is not None:
                        for state in t.c_states:self._report_c_state(state)
                    t.c_states.clear()
                    return True
            if route=="A":
                app=getattr(self.host,"_native_first_application",None)
                if (app is None or app.ingress is not self
                        or await app.apply_model_goal_control(tkt,fact,t.header) is not True):
                    self._mark(t,"rejected")
                    self._status(t,"blocked_owner_input" if tkt.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS else "route_not_authorized",after_claim=True)
                    return False
                return True
            # Actual professional executor consumes exact selected target,
            # with durable CAS on original delegation ledger. No v1 slot,
            # no Session ref from base candidate, and no automatic retry.
            self._mark(t,"claimedD")
            result=await self._dsh_target(tkt,fact,lambda:self._task_live(t))
            if type(result) is not DshDispatchReceipt:raise RuntimeError("unconfirmed official receipt")
            self._mark(t,{"submitted":"submittedD","unknown":"unknownD","not_admitted":"deniedD"}[result.status])
            self._status(t,"dsh_"+result.status,result.session_ref,
                         allow_retired=result.status=="unknown",after_claim=True)
            return True
        finally:
            if kept is not None:
                with self.host.lock:
                    if not t.deferred or not kept.confirmed:
                        self._drop_kept(kept,"computer_update_unverified" if kept.transition is not None else None)
                    elif kept.observation is not None:self.loop.call_soon(self._observe_kept,kept)

    async def close(self):
        if self._provider_relay is not None:self._provider_relay.close()
        with self.host.lock:
            self._closed=True
            self._recent_dialogue.clear()
            self._intent_wait=None
            self._last_audio=None
            for k in tuple(self._kept_c.values()):self._drop_kept(k)
            turns=list(self._turns.values())
            for t in turns:
                t.veto.set()
                if t is not self._active_turn and not self._claim_lane(t):
                    try:self._finish_queued_locked(t)
                    except Exception:pass
        await asyncio.gather(*(self._cancel(t) for t in turns if t.task is not None),return_exceptions=True)
        await asyncio.gather(*(t.task for t in turns if t.task is not None),return_exceptions=True)


CONVERSATION_LIMIT=100
CONVERSATION_BYTES=128*1024


class HostFirstProjection:
    """Transient view records from actual Host receipts, not another task store.

    The installed native presenter may read view() for the existing three
    bubbles. Idle direct replies also use the original Host text projection.
    An unrelated live C/D/local task is never hidden or stopped by this view.
    The separate current-scope conversation projection retains up to 100
    confirmed turns independently of three transient notifications. No
    private full text is newly persisted to disk; the original task history,
    memory and execution ownership are unchanged.
    """
    def __init__(self,host):
        self.host=host
        self._scope=None
        self._items=OrderedDict()
        self._conversation=OrderedDict()
        self._c_started={}

    def clear(self):
        # Called under the original Host lock across scope change/revoke.
        self._scope=None
        self._items.clear()
        self._conversation.clear()
        self._c_started.clear()

    def _conversation_record(self,item):
        # Only terminal confirmed A and actual accepted C/D states enter
        # this read-only transcript. Never store provisional model text,
        # tool output, screen content, provider IDs or guessed links.
        route,status=item.get("route"),item["status"]
        if not (route=="A" and status=="answer" or route=="C" and status.startswith("computer_")
                or route=="D" and status.startswith("dsh_")):return
        rid=item["requestId"]
        row=dict(taskId=item["taskId"],revision=item["revision"],requestId=rid,
                 route=route,status=status,text=item["text"] if route=="A" else "")
        if route=="C" and status=="computer_verified" and item.get("goalFeedback"):row["goalFeedback"]=item["goalFeedback"]
        if route=="A" and item.get("inputText"):row["inputText"]=item["inputText"]
        prior=self._conversation.get(rid)
        if prior is not None:
            if (prior["taskId"],prior["revision"],prior["route"])!=(row["taskId"],row["revision"],row["route"]):return
            if route=="A" and "inputText" not in row and "inputText" in prior:row["inputText"]=prior["inputText"]
            if route=="C" and prior["status"] in ("computer_verified","computer_unknown","computer_stopped","computer_handoff","computer_goal_paused","computer_interrupted"):
                if (prior["status"]!=status and
                        (prior["status"],status) not in (("computer_goal_paused","computer_stopped"),("computer_unknown","computer_stopped")) and
                        not (status=="computer_interrupted" and prior["status"] in ("computer_goal_paused","computer_unknown","computer_handoff"))):return
                if "elapsedMs" in prior:row["elapsedMs"]=prior["elapsedMs"]
            if route=="A":return  # claimed complete answer immutable
        if route=="C" and status=="computer_scheduled" and rid not in self._c_started:
            self._c_started[rid]=time.monotonic_ns()
        if route=="C" and status in ("computer_verified","computer_unknown","computer_stopped","computer_handoff","computer_goal_paused","computer_interrupted"):
            start=self._c_started.pop(rid,None)
            now=time.monotonic_ns()
            if start is not None and now>=start:
                row["elapsedMs"]=(now-start)//1_000_000
        if row==prior:return
        self._conversation[rid]=row
        # This history accompanies the existing 300ms loopback state poll.
        # Bound UTF-8 JSON size as well as count. Only evict whole oldest
        # records; admitted answer text is never chopped to fit a budget.
        size=lambda r:len(json.dumps(r,ensure_ascii=False).encode("utf-8"))+2
        total=sum(map(size,self._conversation.values()))
        while len(self._conversation)>CONVERSATION_LIMIT or total>CONVERSATION_BYTES:
            old,expired=self._conversation.popitem(last=False)
            total-=size(expired)
            self._c_started.pop(old,None)

    def conversation_status(self,request_id,task_id,revision,status,*,goal_feedback=None):
        # Caller already verified actual native C ref/receipt. Never recreate
        # an unrelated expired history row, or infer elapsed time from text.
        with self.host.lock:
            row=self._conversation.get(request_id)
            if row is not None and (row["taskId"],row["revision"],row["route"])==(task_id,revision,"C"):
                if status.startswith("computer_update_") or status=="computer_reobserved":
                    if row["status"] not in ("computer_deferred","computer_goal_queued","computer_goal_replacing","computer_reobserved"):return
                self._conversation_record(dict(row,status=status,**({"goalFeedback":goal_feedback} if goal_feedback is not None else {})))

    def _scope_current(self,ticket):
        return (self.host.assistant is ticket.profile and self.host.dsh_project==ticket.project
                and not self.host._closing)

    def _entry(self,ticket):
        scope=(ticket.profile,ticket.project)
        if self._scope!=scope:
            self.clear()
            self._scope=scope
        b=ticket.binding
        item=self._items.get(b.request_id)
        if item is None:
            item={"taskId":b.task_id,"revision":b.revision,"requestId":b.request_id,
                  "status":"waiting","text":""}
            self._items[b.request_id]=item
            while len(self._items)>3:self._items.popitem(last=False)
        return item

    def report(self,ticket,status,value=None):
        with self.host.lock:
            if not self._scope_current(ticket):return
            item=self._entry(ticket)
            if status=="target_claimed":
                from computer_engine.runtime.multi_target_wire import VerifiedTargetReceipt
                if (type(value) is not VerifiedTargetReceipt or value.request_binding is not ticket.binding
                        or value.execution is None or value.route not in ("C","D")):return
                item.update(taskId=value.execution.task_id,revision=value.execution.revision,route=value.route,
                            status="dsh_admitted" if value.route=="D" else "computer_admitted")
                self._conversation_record(item)
            elif status=="answer_delta":
                scope=getattr(ticket,"scope",None)
                if (getattr(scope,"c_trial",None)==C_TRIAL_GOAL_CONTINUOUS
                        and getattr(scope,"screen",None)=="selected-display"):
                    # Fully committed A answer is retained in conversation;
                    # neither an unavailable renderer nor old streaming mode
                    # may leak ordinary answer text into a floating bubble.
                    return
                candidate=item["text"]+value
                if len(candidate.encode())>TEXT_BYTES or "\x00" in candidate:raise ValueError("invalid answer")
                item["text"]=candidate;item["status"]="provisional"
            elif status=="route_hint":
                item["route"]=value  # explicitly provisional, no task effect
            else:
                item["status"]=status
                if status in ("computer_scheduled","computer_deferred","computer_goal_queued","computer_goal_replacing"):item["route"]="C"
                if status in ("dsh_submitted","dsh_unknown","dsh_not_admitted"):item["route"]="D"
                if status in ("computer_scheduled","computer_deferred","computer_goal_queued","computer_goal_replacing","dsh_submitted","dsh_unknown","dsh_not_admitted"):
                    self._conversation_record(item)
                    if status=="computer_scheduled" and ticket.input.retained_new is not None:
                        # The queued and running request have the SAME new
                        # logical goal/revision, not two tasks in the UI.
                        k=ticket.input.retained_new
                        old=self._conversation.get(k.request_id)
                        if old is not None and (old["taskId"],old["revision"],old["status"])==(
                                item["taskId"],item["revision"],"computer_reobserved"):
                            self._conversation.pop(k.request_id,None);self._items.pop(k.request_id,None)
                if status in ("unknown","withdrawn_unknown","not_admitted","provider_unavailable",
                              "blocked_visual","blocked_owner_input","route_not_authorized","queue_retired"):item["text"]=""

    def publish_answer(self,ticket,answer,disposition,*,overlay_presented=False):
        with self.host.lock:
            if not self._scope_current(ticket) or disposition not in ("ready","clarify"):return False
            text_hash(answer)
            if not answer.strip():return False
            item=self._entry(ticket)
            item.update(status="answer",route="A",text=answer,inputText=ticket.input.text)
            self._conversation_record(item)
            if overlay_presented is True:
                # Exact mapped ACK already verified by the original A claim.
                # Keep details but retire this notification and do not replace
                # any unrelated Host foreground status.
                self._items.pop(ticket.binding.request_id,None)
                return True
            scope=getattr(ticket,"scope",None)
            if (disposition=="ready" and getattr(scope,"c_trial",None)==C_TRIAL_GOAL_CONTINUOUS
                    and getattr(scope,"screen",None)=="selected-display"):
                # The native owner, not the V2 Host request Binding, owns
                # the actual reserved frame. Host frame_identity is None
                # even for a successfully authenticated screen-aware claim.
                # Preserve full text only in conversation. A miss must not
                # look like painted ink or disclose an answer on the desktop.
                item["text"]="未确认屏幕书写，完整回答已存入对话详情。"
                return True
            h=self.host
            # Reuse the exact existing local chat projection only when no
            # unrelated foreground task/reply is visible. Otherwise retain
            # the per-request view and leave that task's Stop/status intact.
            if (h.task is None and h._local_reply is None and not h._task_matches(h._dsh_task)
                    and not bool(getattr(h.assistant,"_dsh_live_creators",{}))
                    and h.phase not in ("acting","awaiting_approval","stopping","thinking")):
                h.phase,h.detail="done",answer
                h._reply_source=("local_clarification" if disposition=="clarify" else "local_chat")
                h._receipt_current=False
            return True

    def view(self):
        with self.host.lock:
            if self._scope is None or self._scope!=(self.host.assistant,self.host.dsh_project) or self.host._closing:
                return ()
            # The notification wire is likewise a status-only lane for
            # C/D. Do not send their prompt or execution output into WebKit.
            return tuple(dict(item) if item.get("route")=="A" else
                         {**{k:v for k,v in item.items() if k!="inputText"},"text":""}
                         for item in self._items.values())

    def conversation(self,dsh_views=()):
        with self.host.lock:
            if self._scope is None or self._scope!=(self.host.assistant,self.host.dsh_project) or self.host._closing:
                return ()
            # Exact official D lifecycle views were already checked against
            # profile/project/receiver/owner/authority by the original D
            # owner. Only update known history identities; no raw result,
            # session ID, fabricated URL or new task can enter.
            for view in dsh_views:
                rid=view["requestId"];prior=self._conversation.get(rid)
                if (prior is not None and prior["route"]==view.get("route")=="D"
                        and (prior["taskId"],prior["revision"])==(view["taskId"],view["revision"])):
                    self._conversation_record(dict(prior,status=view["status"]))
            return tuple(dict(row) for row in self._conversation.values())
