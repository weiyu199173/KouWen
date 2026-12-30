"""Concrete original Host/grant binding for an installed first-decision owner.

Private launcher supplies the already authenticated native owner and actual
official configured carrier. No process discovery, new provider, key,
screen source, task scheduler or synthetic readiness. This application
retains only the existing HostFirstIngress input reservations and the
original Host's DSH delegation slot; C remains the original native owner.
"""
from __future__ import annotations
import asyncio
from dataclasses import dataclass,field,replace
import secrets,sqlite3,threading,time
from . import delegation
from .first_decision_host import HostFirstTicket,HostFirstIngress,HostFirstProjection,HostTaskSelection,voice_activation_current
from .official_desktop_link import OfficialDesktopLink
from .official_desktop_speech import OfficialListeningAsrAccess
from .persistent_interaction_consent import InteractionReceiver,InteractionScope,NativeInteractionConsent,InteractionActivation
from .official_first_dsh import OfficialFirstDshOwner
from .native_c_trial import (C_TRIAL_VOICE_KEYBOARD_MULTIACTION,C_TRIAL_GOAL_CONTINUOUS,valid_c_trial,
    direct_input_matches,c_trial_source_allowed,native_focus_trial,native_review_matches,voice_control_trial)
from computer_engine.runtime.c_scheduler import NativeCTaskRef
from computer_engine.runtime.c3_suspended_goals import MAX_SUSPENDED_GOALS as _C3_MAX_SUSPENDED
from computer_engine.runtime.native_control import NativePipeOwner

@dataclass(frozen=True,slots=True,repr=False)
class NativeFirstCapability:
    # Actual paired owner snapshot, private selection witness. A provider
    # string/pipe connection alone does not furnish this receipt.
    selection:object
    owner_generation:int
    receiver:InteractionReceiver
    provider_name:str
    screen:str
    input:str
    inline_image:bool
    max_tokens:int
    c_prior:NativeCTaskRef|None=None
    context:str=""
    context_allowed:bool=False
    dsh_receiver:InteractionReceiver|None=None
    target_signature:str|None=None
    target_label:str|None=field(default=None,compare=False,repr=False)
    multi_target:bool=False
    audio_enabled:bool=True
    audio_transport:str="paired"
    c_trial:str|None=None
    c3_max_actions:int|None=None
    c3_max_seconds:int|None=None
    def __post_init__(self):
        if (self.selection is None or type(self.owner_generation) is not int or self.owner_generation<0
                or type(self.receiver) is not InteractionReceiver
                or self.dsh_receiver is not None and type(self.dsh_receiver) is not InteractionReceiver
                or type(self.provider_name) is not str
                or not self.provider_name or type(self.inline_image) is not bool
                or type(self.context_allowed) is not bool or type(self.context) is not str
                or type(self.audio_enabled) is not bool or not self.audio_enabled and (self.input!="none" or self.dsh_receiver is not None)
                or self.audio_transport not in ("direct","paired")
                or not valid_c_trial(self.c_trial)
                or self.c_trial is not None and (self.audio_transport!="direct" or not self.multi_target or not self.inline_image)
                or self.audio_transport=="direct" and (not self.audio_enabled or self.dsh_receiver is not None
                    or not direct_input_matches(self.c_trial,self.screen,self.input,self.target_signature,self.target_label))
                or type(self.multi_target) is not bool or self.multi_target and self.receiver.provider!="deepseek-direct"
                or len(self.context.encode())>4096 or "\x00" in self.context
                or not self.context_allowed and self.context
                or type(self.max_tokens) is not int or not 1<=self.max_tokens<=16384
                or self.c_prior is not None and type(self.c_prior) is not NativeCTaskRef):
            raise ValueError("actual owner capability required")
        # Validate independently bounded ranges. A selected image scope may
        # not be silently converted to text when the carrier lacks inline.
        # Separate official D recipient is an explicitly reviewed scope,
        # never inferred from the direct first brain provider/key.
        InteractionScope(self.receiver,self.receiver,self.screen,self.input,dsh_receiver=self.dsh_receiver,
                         target_signature=self.target_signature,target_label=self.target_label,c_trial=self.c_trial,
                         c3_max_actions=self.c3_max_actions,c3_max_seconds=self.c3_max_seconds)

@dataclass(slots=True,repr=False)
class _SuspendedC:
    # Original private authenticated old goal, not another scheduler. The
    # native owner independently holds actual paused job/progress and input
    # release evidence; no audio/frame or model proposal is retained here.
    entry:tuple
    token:str
    activation:InteractionActivation
    goal:str
    veto:bool=False

    @property
    def ref(self):return self.entry[6]


@dataclass(slots=True,repr=False)
class _Permit:
    admission:object
    profile:object
    project:object
    selection:object
    consent:NativeInteractionConsent
    consent_revision:int
    scope:InteractionScope
    capability:NativeFirstCapability
    c_prior:NativeCTaskRef|None
    d_prior:object
    allowed:frozenset
    targets:tuple|None=None
    d_priors:tuple=()
    selected_target:object|None=None
    route:str|None=None
    relation:str|None=None
    retired:bool=False
    allow_new_transition:bool=False
    transition:str|None=None
    model_control:str|None=None
    allow_suspend:bool=False
    suspended_resume:_SuspendedC|None=None
    resume_foreground:NativeCTaskRef|None=None

class NativeFirstApplication:
    """Bind the actual private app owner to original Host, no default factory.

    capability() reads the same already configured owner selection;
    capability_current(cap) validates that exact trusted owner snapshot.
    authorize_owner(ticket,proposal,reserved,prior_c,prior_d) installs the
    actual owner/Host relation grant for this one immutable request;
    claimed_c_current(ticket,prior_c) rechecks its accepted C task binding
    across transfer/deferred handoff (not a generic bool or a model flag).
    retire_input(ticket_or_selection,reason) retires only the local first
    reservation. A claimed/deferred native execution stays in its actual
    owner registry; never tear down it (or a D Session) on mute.
    stop_c/close_owner refer only to the actual existing native owner.
    """

    def __init__(self,host,gateway,*,pipe,loop,owner_generation,clock_ref,ttl_ns,
        capability,capability_current,os_permission,authorize_owner,claimed_c_current,
        retire_input,stop_c,close_owner,dsh_describe=None,dsh_dispatch=None,first_provider_access=None,dsh_target_current=None,
        dsh_owner_access=None,
        now_ns=None,enable_intent_only=False):
        standalone=(gateway is None and getattr(host,"_native_direct_only",False) is True)
        if (type(enable_intent_only) is not bool or enable_intent_only and not standalone or
                (not standalone and (type(gateway) is not OfficialDesktopLink or gateway.is_loopback_fixture
                or gateway.listening_native is not True)) or host.dsh is not gateway
                or standalone and any(x is not None for x in (dsh_describe,dsh_dispatch,dsh_owner_access,first_provider_access,dsh_target_current))
                or not host._dsh_text_only or type(pipe) is not NativePipeOwner
                or not all(callable(x) for x in (capability,capability_current,os_permission,
                    authorize_owner,claimed_c_current,retire_input,stop_c,close_owner))
                or (dsh_describe is None)!=(dsh_dispatch is None)
                or dsh_target_current is not None and (not callable(dsh_target_current) or dsh_describe is None)):
            raise ValueError("exact installed paired owner required")
        self.host,self.gateway,self.pipe,self.loop=host,gateway,pipe,loop
        self.generation=owner_generation;self._capability=capability;self._cap_current=capability_current
        self._os=os_permission;self._authorize_owner=authorize_owner;self._claimed_c=claimed_c_current
        self._retire_input=retire_input;self._stop_c=stop_c;self._close_owner=close_owner
        self._closing=False;self._shutdown_future=None;self._display_key=None;self._display_scope=None
        self._dsh_retired_on_shutdown=False
        self._last_selected=None;self._last_cap=None;self._last_selection=None
        self._physical_detached=False;self._enable_intent_only=enable_intent_only
        self._c_observed_seq=0  # newest exact native claim; older delayed ACK historical only
        self._c_observed=None  # last typed native receipt, scoped to this selected execution owner only
        self._c_observed_voice_generation=None
        self._c_observed_voice_activation=None
        self._c_observed_goal=None
        self._c3_suspended=[] # bound LIFO; only actual new/restored native claims push/pop
        self._c3_user_paused=None # exact actual user pause, never a guessed model state
        self._c3_pause_pending=None # exact ref, activation, one already claimed continue final
        self._c3_fenced_ref=None # mechanically superseded old native plan, not explicit user end
        self._c3_end_requested=None # exact original logical goal, not a native release proof
        self._c_trial_claim=None   # admitted C1 whose actual terminal may still be unknown
        self.projection=HostFirstProjection(host)
        from .official_owner_access import OfficialOwnerAccess
        access=dsh_owner_access if dsh_owner_access is not None else getattr(dsh_dispatch,"__self__",None)
        if type(access) is not OfficialOwnerAccess or access.link is not gateway:access=None
        if dsh_owner_access is not None and access is None:raise ValueError("original paired D observation access")
        def schedule(job):
            asyncio.run_coroutine_threadsafe(job,self.loop)
            return True
        self.dsh=None if dsh_describe is None else OfficialFirstDshOwner(host,describe=dsh_describe,
                        dispatch=dsh_dispatch,grant_current=self.grant_current,target_current=dsh_target_current or self.target_current,
                        observe=None if access is None else access.observe_d,
                        stop=None if access is None else access.stop_d,
                        observation_current=None if access is None else self.dsh_observation_current,
                        schedule=None if access is None else schedule)
        self._dsh_watch=None
        self.ingress=HostFirstIngress(host,gateway,pipe=pipe,loop=loop,owner_generation=owner_generation,
           clock_ref=clock_ref,ttl_ns=ttl_ns,selected=self.selected,provider_ready=self.ready,
           os_permission=self.os_permission,bind_input=self.bind_input,current=self.current,
           authorize=self.authorize,finish_input=self.finish_input,publish_answer=self.publish_answer,
           report=self.report,report_retained=self.report_retained,report_c_state=self.report_c_state,dsh_executor=None if self.dsh is None else self.dsh.adapter(),
           dsh_target_executor=None if self.dsh is None else self.dsh.run_target,now_ns=now_ns,
           **(dict(intent_provider=self._intent_provider,intent_current=self._intent_current,
                    intent_control=self._intent_control,offline_scope=self._offline_scope) if enable_intent_only else {}))
        # Keep the original native process/owner's event callback. No
        # second pipe poller or competing native owner.
        if first_provider_access is not None and not self.ingress.bind_official_first_provider(first_provider_access):
            raise ValueError("actual paired first provider relay unavailable")
        self._previous_event=previous=pipe.on_event
        def event(receipt):
            if not self.ingress.on_native_event(owner_generation,receipt):previous(receipt)
        self._event=event
        pipe.on_event=event
        if self.dsh is not None and self.dsh.lifecycle_enabled and loop.is_running():
            self._dsh_watch=asyncio.run_coroutine_threadsafe(self._watch_dsh(),loop)

    def _cap(self):
        try:
            c=self._capability()
            if (type(c) is not NativeFirstCapability or c.owner_generation!=self.generation
                    or self._cap_current(c) is not True or c.screen!="none" and not c.inline_image
                    or c.provider_name=="dsh-official:deepseek-flash" and self.ingress._provider_relay is None):
                return None
            # A target-bound durable scope is positive authority only if
            # the same actual authenticated native Gate selected it. Do not
            # accept a missing signature from an X11 owner as old schema.
            direct=self.pipe.direct_evidence
            if c.target_signature is not None:
                if (type(direct) is not dict or direct.get("source")!="x11"
                        or direct.get("target_signature")!=c.target_signature
                        or direct.get("review",{}).get("target_signature")!=c.target_signature):return None
            elif direct is not None and direct.get("source")=="x11":return None
            if c.c_trial is not None and (direct is None or direct["review"].get("input")!=c.input
                    or direct["review"].get("screen")!=c.screen or direct.get("source")!="x11"
                    or not native_review_matches(c.c_trial,direct["review"])):return None
            return c
        except Exception:return None

    def _sample(self):
        if self._closing or self.host._closing or self.host.dsh is not self.gateway:return None
        c=self._cap()
        if c is None:return None
        if c.audio_transport=="direct":
            if self.gateway is not None or not self.host._native_direct_only:return None
            from .direct_listening_asr import direct_recipient
            audio=direct_recipient()
        else:
            if self.gateway is None:return None
            audio=OfficialListeningAsrAccess.native_recipient(self.gateway) if c.audio_enabled else None
        if c.audio_enabled and audio is None:return None
        scope=InteractionScope(audio,c.receiver,c.screen,c.input,dsh_receiver=c.dsh_receiver,
                               target_signature=c.target_signature,target_label=c.target_label,c_trial=c.c_trial,
                               c3_max_actions=c.c3_max_actions,c3_max_seconds=c.c3_max_seconds)
        self._last_selected=scope;self._last_cap=c;self._last_selection=self.host._visual_selection
        return c,scope

    def selected(self):
        sample=self._sample()
        return None if sample is None else sample[1]

    def ready(self,scope):
        sample=self._sample()
        return (sample is not None and sample[1]==scope and self.pipe.ready
                and not self.pipe.closed and not self.pipe.stopping)

    def os_permission(self,scope):
        try:return self.selected()==scope and self._os(scope) is True
        except Exception:return False

    def _standalone_c3(self,scope):
        # The Host's direct-only constructor explicitly disallows all
        # legacy executors, vision/draft integrations and DSH. Old UI or
        # professional-record slots in this isolated app are not another
        # physical owner and cannot veto the selected model's new final.
        return (scope.c_trial==C_TRIAL_GOAL_CONTINUOUS and self.gateway is None
                and self.dsh is None and self.host._native_direct_only is True)

    def _consent(self,scope,*,display_read=False):
        # Real persisted original profile grant; do not bind accepted task
        # authority to the current microphone activation or its mute veto.
        h=self.host;c=h._interaction_consent
        if type(c) is not NativeInteractionConsent or c.store.app is not h.assistant:return None
        try:
            with c._lock:
                if c._closed or c._durable_unknown:return None
            deadline=time.monotonic()+.030
            while True:
                try:o=c.store.observe();break
                except sqlite3.OperationalError as exc:
                    code=getattr(exc,"sqlite_errorcode",None)
                    if (display_read or not self._standalone_c3(scope) or type(code) is not int
                            or code&0xff not in (sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED)):raise
                    left=deadline-time.monotonic()
                    if left<=0:return None
                    # A temporary lock isn't a new review. Briefly retry an
                    # actual positive read, never reuse a cached approval.
                    time.sleep(min(.005,left))
                    with c._lock:
                        if c._closed or c._durable_unknown:return None
                    if h._interaction_consent is not c or c.store.app is not h.assistant:return None
            if not c.store.matches(o,scope):return None
            with c._lock:
                if c._closed or c._durable_unknown:return None
            return c,o.row.revision,c.store._bound[2]
        except sqlite3.OperationalError as exc:
            # A busy profile read can hide private display data for this
            # instant, but must not turn uncertainty into durable revocation
            # or erase the current session history. No authority or cache
            # is returned on contention; every later read rechecks scope.
            if display_read and (getattr(exc,"sqlite_errorcode",0)&0xff) in (sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED):
                raise
            return None
        except Exception:return None

    def _dsh_scope(self,scope):
        c=self.dsh.configuration() if self.dsh is not None else None
        return c is not None and c.receiver_matches(scope)

    def bind_input(self,admission,scope):
        h=self.host
        # One original model ingress, one original physical owner. A stale
        # legacy presentation slot is not an active C3 input lease. Other
        # installed/legacy routes retain their original single foreground gate.
        if not h.lock._is_owned():return None
        standalone=self._standalone_c3(scope)
        if not standalone and (h.task is not None or h._local_reply is not None):return None
        offline=admission.offline_intent and self._physical_detached and self.offline_scope_available(scope)
        sample=(self._last_cap,scope) if offline else self._sample();grant=self._consent(scope)
        if sample is None or sample[1]!=scope or grant is None:return None
        # Standalone's concrete native callback checks selected scope and
        # actual Gate evidence itself. Avoid rereading the same selected
        # capability through os_permission() immediately after _sample().
        if standalone:
            if not offline and self._os(scope) is not True:return None
        elif not self.os_permission(scope):return None
        cap=sample[0];consent,grant_revision,profile_ref=grant
        d_prior=self.dsh.prior() if self.dsh is not None and h._dsh_task is not None else None
        c_prior=cap.c_prior or self.native_c_prior()
        if c_prior is not None and (c_prior.profile_ref!=profile_ref
                or c_prior.project_ref!=h.dsh_project or c_prior.owner_generation!=self.generation
                or c_prior.revision>=delegation.MAX_REVISION
                or c_prior.phase not in ("scheduled","retired")):
            # An unusable old identity cannot be a continuation alias.
            # C3's independent NEW model proposal does not adopt that ref;
            # native owner still independently proves real input settlement.
            if not standalone:return None
            c_prior=None
        if d_prior is not None and (d_prior.task is not h._dsh_task or d_prior.task.revision>=delegation.MAX_REVISION):
            return None
        # Direct v2 prebinds independent D targets and the original C
        # target together. Existing legacy selected D remains v1 until
        # explicitly retired; it is never silently adopted as a new owner.
        if cap.c_trial is not None or cap.multi_target and h._dsh_task is None:
            return self._bind_multi(admission,scope,cap,consent,grant_revision,profile_ref,c_prior)
        # A is always a non-execution answer within the exact model scope.
        # Candidate new task identity is not an allocated native task/DSH
        # Session. Already-active exact task uses the immutable next revision
        # for both continue/revise, not a relation guess before the model.
        allowed={("A",None)};task_id=admission.request_id;revision=1;ref=None;context=""
        if c_prior is not None and h._dsh_task is None:
            task_id,revision=c_prior.task_id,c_prior.revision+1
            if scope.input!="none" and cap.inline_image:
                allowed|={("C","continue"),("C","revise")}
                if cap.context_allowed:context=cap.context
        elif d_prior is not None and c_prior is None:
            task_id,revision,ref=d_prior.task.task_id,d_prior.task.revision+1,d_prior.session_ref
            if self._dsh_scope(scope) and self.dsh.can_select(d_prior):
                allowed|={("D","continue"),("D","revise")}
                if cap.context_allowed and len(d_prior.task.goal.encode())<=4096:context=d_prior.task.goal
        elif c_prior is None and h._dsh_task is None:
            if scope.input!="none" and cap.inline_image:allowed.add(("C","new"))
            if self._dsh_scope(scope) and self.dsh.can_select():allowed.add(("D","new"))
        # Unknown/legacy or inconsistent same-window task ownership is A
        # only. Never silently select another execution owner or old Session.
        permit=_Permit(admission,h.assistant,h.dsh_project,h._visual_selection,consent,grant_revision,
                       scope,cap,c_prior,d_prior,frozenset(allowed))
        return HostTaskSelection(permit,profile_ref,h.dsh_project,task_id,revision,grant_revision,
              cap.provider_name,ref,permit.allowed,cap.max_tokens,context=context,
              context_allowed=bool(context),want_frame=scope.screen!="none")

    def _voice_c_live(self,admission,scope,consent):
        # C2 voice control is the specific open-mic generation, not the
        # durable installation review nor the success of the previous task.
        # Keyboard is its own explicit trusted gesture; already claimed A
        # may finish after mute, and independent D is not changed here.
        if not voice_control_trial(scope.c_trial) or admission.source!="voice":return True
        if scope.c_trial==C_TRIAL_GOAL_CONTINUOUS:
            return voice_activation_current(admission.voice_activation,scope,consent,admission.source_generation)
        try:
            with consent._lock:
                a=consent._active
                return (a is not None and not a.text_only and not a.preparing and a.scope==scope
                        and a.local_current() and a.generation==admission.source_generation
                        and admission.receipt.source._listening.approval.activation is a)
        except (AttributeError,TypeError):return False

    def _offline_scope(self):
        scope=self._last_selected
        return scope if self.offline_scope_available(scope) else None

    def offline_scope_available(self,scope):
        # Current durable model recipient + selected review, independent of
        # physical native evidence. The actual ListeningFinal still needs its
        # same live activation at admission; no microphone grant is minted.
        h=self.host
        with h.lock:
            if (not self._enable_intent_only or self._closing or h._closing or scope is None
                    or not self._standalone_c3(scope) or scope!=self._last_selected or self._last_cap is None
                    or h._visual_selection is not self._last_selection or h.dsh is not self.gateway):return False
            return self._consent(scope) is not None

    def detach_physical(self):
        with self.host.lock:
            if not self.offline_scope_available(self._last_selected):return False
            self._physical_detached=True
            if self.ingress.detach_physical():return True
            self._physical_detached=False;return False

    def reattach_physical(self,preparation,*,pipe,owner_generation,clock_ref,capability,capability_current,
                          os_permission,authorize_owner,claimed_c_current,stop_c,close_owner):
        from .persistent_interaction_consent import PhysicalPreparation
        with self.host.lock:
            h=self.host
            if (type(preparation) is not PhysicalPreparation or preparation.controller is not h._interaction_consent
                    or h._native_first_application is not self or h._native_first_start_activation is not preparation
                    or preparation.preparing or not preparation.owner_scope_current() or not self._physical_detached
                    or self._closing or h._closing or type(pipe) is not NativePipeOwner
                    or pipe is self.pipe or owner_generation==self.generation
                    or not all(callable(x) for x in (capability,capability_current,os_permission,authorize_owner,
                                                    claimed_c_current,stop_c,close_owner))):return False
            scope=preparation.scope
            c=capability()
            if (type(c) is not NativeFirstCapability or not capability_current(c) or not os_permission(scope)
                    or c.owner_generation!=owner_generation or c.receiver!=scope.model_receiver
                    or c.screen!=scope.screen or c.input!=scope.input or c.target_signature!=scope.target_signature
                    or c.c_trial!=C_TRIAL_GOAL_CONTINUOUS or not c.inline_image
                    or not self.offline_scope_available(scope)):return False
            # Retain logical scope, current projection, one-use final ledger
            # and any verified model intent. Old physical foreground only
            # existed under its own now positively released owner.
            if not self.ingress.reattach_physical(pipe,owner_generation,clock_ref):return False
            old_pipe=self.pipe
            if old_pipe.on_event is self._event:old_pipe.on_event=self._previous_event
            self.pipe=pipe;self.generation=owner_generation
            self._capability,self._cap_current,self._os=capability,capability_current,os_permission
            self._authorize_owner,self._claimed_c=authorize_owner,claimed_c_current
            self._stop_c,self._close_owner=stop_c,close_owner
            self._last_selected,self._last_cap,self._last_selection=scope,c,h._visual_selection
            self._physical_detached=False
            self._c_observed=None;self._c_observed_voice_generation=None;self._c_observed_voice_activation=None
            self._c_observed_goal=None;self._c_trial_claim=None;self._c3_suspended.clear()
            self._c3_user_paused=None;self._c3_pause_pending=None;self._c3_end_requested=None;self._c3_fenced_ref=None
            previous=pipe.on_event
            def event(receipt):
                if not self.ingress.on_native_event(owner_generation,receipt):previous(receipt)
            self._previous_event,self._event=previous,event
            pipe.on_event=event
            return True

    def admit_offline(self,receipt):
        if not self._physical_detached or self._offline_scope() is None:return False
        return self.ingress.admit_offline(receipt)

    def _intent_current(self,ticket):
        # Deliberately independent of the current frame and physical owner
        # lease. Verify the exact original persisted cloud receiver grant
        # and the actual still-open voice generation (or keyboard gesture).
        h=self.host;p=ticket.selection.target
        if (type(p) is not _Permit or self._closing or h._closing
                or not self._standalone_c3(p.scope) or self.gateway is not h.dsh
                or ticket.scope!=p.scope or ticket.profile is not p.profile or h.assistant is not p.profile
                or h.dsh_project!=p.project or h._visual_selection is not p.selection
                or h._interaction_consent is not p.consent or ticket.binding.authority_epoch!=p.consent_revision):return False
        g=self._consent(p.scope)
        return (g is not None and g[0] is p.consent and g[1:]==(p.consent_revision,ticket.binding.profile_ref)
                and self._voice_c_live(ticket.input,p.scope,p.consent))

    def _intent_provider(self,ticket,current):
        from freefall.config import Config
        from computer_engine.runtime.direct_first_provider import (BASE_URL,KEY_SLOT,NAME,DirectFirstReceiver,reserve_direct_first)
        r=ticket.scope.model_receiver;expected=DirectFirstReceiver()
        if (r.provider,r.endpoint,r.configuration,ticket.binding.provider_name)!=(expected.provider,expected.endpoint,expected.configuration,NAME) or not current():return None
        # Same pinned original provider and dedicated env slot; no DSH key,
        # alternate URL, visual input or second brain/session created here.
        cfg=Config(provider=NAME,key_envs={"deepseek":[KEY_SLOT]},base_urls={"deepseek":BASE_URL},max_tokens=ticket.selection.max_tokens)
        return reserve_direct_first(cfg,expected,owner_current=current)

    async def _intent_control(self,ticket,decision):
        from computer_engine.runtime.c3_intent_only import IntentOnlyDecision
        from computer_engine.runtime.multi_target_wire import valid_request_wire
        try:
            with self.host.lock:
                t=self.ingress._turns.get(ticket.binding.request_id)
                if (type(decision) is not IntentOnlyDecision or t is None or t.ticket is not ticket
                        or t.target_tx is None or decision.envelope is not t.target_tx.envelope
                        or not (t.intent_started and (not t.request_sent or t.proven_unsent)
                                or t.c3_declined and t.accepted and t.intent_consumed)
                        or self.ingress._choice_seq(t)<self.ingress._intent_choice_seq
                        or not self._intent_current(ticket)):return False
                old=self._model_control_target(ticket)
                if old is None:
                    # A new goal is still valid when there is no exact old
                    # Host claim; native scheduler will independently check
                    # any orphan physical state on fresh planning.
                    return decision.route=="C" and decision.relation=="new"
                ref,entry=old
                if decision.route=="A" and decision.disposition not in ("pause","end"):return False
                end=(decision.route=="A" and decision.disposition=="end" or decision.route=="C" and decision.relation=="new")
                if not end and entry[9]=="goal_paused":return True
                if not end and entry[9] not in ("running","scheduled"):
                    # Never pretend an unknown old state is paused; the
                    # current voice fence and native evidence remain intact.
                    return decision.route=="C"
                wire=self.native_c_cancel(ref.task_id,ref.revision)
                if wire is None:return decision.route=="C"
                if not end:wire=dict(wire,op="pause")
                if not valid_request_wire(wire):return False
            try:await self.pipe.send("kouwen.first.v1",wire)
            except Exception:
                # Do not reject clear new semantic intent merely because
                # mechanical release is pending or a physical pipe failed.
                # Only future original native proof can enable input.
                return decision.route=="C" and self._intent_current(ticket)
            return self._intent_current(ticket)
        except Exception:return False

    def _model_control_target(self,ticket):
        # Only a current reviewed user input ticket for the exact existing
        # prior may control that prior. Keyboard is the same conversation;
        # pausing an exact old task does not widen any input authority.
        p=ticket.selection.target
        ref=self.native_c_prior();entry=self._c_observed
        if (p.scope.c_trial!=C_TRIAL_GOAL_CONTINUOUS or ticket.input.source not in ("voice","text")
                or not self._voice_c_live(ticket.input,p.scope,p.consent)
                or ref is None or ref!=p.c_prior or entry is None or entry[4]!=p.scope
                or entry[9] not in ("scheduled","running","goal_paused","unknown","handoff")
                or not any(t.alias=="t1" and (t.task_id,t.prior_revision,t.native_task_id)==
                   (ref.task_id,ref.revision,ref.native_task_id) for t in p.targets or ())):
            return None
        return ref,entry

    async def apply_model_goal_control(self,ticket,fact,header):
        """Only after the original model's exact verified C3-v2 A claim."""
        from dataclasses import asdict
        from computer_engine.runtime.multi_target_wire import VerifiedTargetReceipt,valid_request_wire
        try:
            with self.host.lock:
                current=self._model_control_target(ticket)
                if (type(fact) is not VerifiedTargetReceipt or fact.request_binding is not ticket.binding
                        or fact.route!="A" or fact.disposition not in ("pause","end")
                        or fact.target is not None or current is None or not self.grant_current(ticket)
                        or ticket.selection.target.route!="A"):return False
                ref,entry=current;activation=ticket.input.voice_activation
                grant=header.get("direct_grant",{})
                if (grant.get("prior_c")!=asdict(ref)
                        or ticket.input.source=="voice" and grant.get("c3_voice_generation")!=ticket.input.source_generation
                        or ticket.input.source=="text" and grant.get("c3_new_goal") is not True):return False
                if fact.disposition=="pause" and entry[9]=="goal_paused":
                    self._c3_user_paused=ref
                    self.projection._items.pop(ticket.binding.request_id,None)
                    return True
                if fact.disposition=="pause" and entry[9] not in ("running","scheduled"):return False
                wire=self.native_c_cancel(ref.task_id,ref.revision)
                if wire is None:return False
                if fact.disposition=="pause":
                    wire=dict(wire,op="pause")
                    if self._c3_pause_pending is not None:
                        return self._c3_pause_pending[:2]==(ref,activation)
                    self._c3_pause_pending=(ref,activation,None)
                else:
                    self._c3_pause_pending=None;self._c3_end_requested=ref
                    self.ingress.stop(ref.task_id,ref.revision,c_prior=ref)
                if not valid_request_wire(wire):return False
            # Send the exact old native reserved identity before the current
            # semantic decision can release its temporary VAD speech fence.
            await self.pipe.send("kouwen.first.v1",wire)
            with self.host.lock:
                self.projection._items.pop(ticket.binding.request_id,None)
            if fact.disposition=="pause":
                async def expire():
                    await asyncio.sleep(6)
                    with self.host.lock:
                        pending=self._c3_pause_pending
                        if pending is not None and pending[:2]==(ref,activation):self._c3_pause_pending=None
                asyncio.create_task(expire())
            return True
        except Exception:
            with self.host.lock:
                pending=self._c3_pause_pending
                if pending is not None and pending[1] is ticket.input.voice_activation:self._c3_pause_pending=None
            return False

    def fence_latest_final(self,ticket):
        # Trusted Host external complete-input ticket only, never a model
        # phrase or a retained visual replan. This invalidates older native
        # mechanics; semantic continuation remains cloud-owned separately.
        with self.host.lock:
            p=ticket.selection.target;ad=ticket.input
            g=getattr(ad,"intent_generation",None)
            if (type(g) is not int or g<=0 or not self.host.lock._is_owned()
                    or not self._standalone_c3(ticket.scope) or not self.grant_current(ticket)
                    or not self._voice_c_live(ad,ticket.scope,p.consent)
                    or ad.intent_plan is not None or ad.retained_new is not None):return False
            ref=self.native_c_prior();entry=self._c_observed
            if (self._physical_detached or ref is None or entry is None
                    or self._c_observed_seq>=ad.request_seq
                    or entry[9] not in ("scheduled","running","goal_paused","unknown","handoff")):return True
            # Do not rebrand this mechanical cancellation as an explicit
            # user's end instruction. Only actual typed terminal/release
            # observations can advance the old historical native state.
            self._c3_fenced_ref=ref
            wire=self.native_c_cancel(ref.task_id,ref.revision)
            if wire is None:return False
            # Exact park destroys the old running seed/provider/job, but
            # retains its stable logical cursor for a fresh model revision.
            wire=dict(wire,op="pause")
            physical_pipe=self.pipe;generation=self.generation
            async def cancel():
                if self.pipe is not physical_pipe or self.generation!=generation:return
                try:await physical_pipe.send("kouwen.first.v1",wire)
                except Exception:pass # old exact generation gate remains independent
            try:self.loop.call_soon_threadsafe(lambda:asyncio.create_task(cancel()))
            except RuntimeError:return False
            return True

    def retire_voice_activation(self,activation):
        # Mute is the end of this voice control session. Veto only C from
        # that authentic generation, not a keyboard request, earlier A/D,
        # or durable permission. Use the existing exact owner Stop/cancel.
        with self.host.lock:
            if (activation.controller is not self.host._interaction_consent
                    or not voice_control_trial(activation.scope.c_trial)
                    or activation.text_only or activation.local_current()):return False
            if activation.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS:
                if self._c3_pause_pending is not None and self._c3_pause_pending[1] is activation:self._c3_pause_pending=None
                self.ingress.retire_c3_voice(activation)
                # Local veto before the exact original archived Stop. No
                # physical resumption, and no unrelated keyboard/A/D mute.
                for parked in tuple(self._c3_suspended):
                    if parked.activation is activation and not parked.veto:
                        parked.veto=True
                        try:self._stop_c(parked.ref.task_id,parked.ref.revision)
                        except Exception:pass
            else:
                self._retire_c2_voice(activation)
            entry=self._c_observed;ref=self.native_c_prior()
            stoppable=("scheduled","running","unknown","goal_paused","handoff") if activation.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS else ("scheduled","running","unknown")
            if (entry is not None and ref is not None and self._c_observed_voice_generation==activation.generation
                    and entry[4]==activation.scope and entry[9] in stoppable):
                if activation.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS:self._c3_end_requested=ref
                self._stop_c(ref.task_id,ref.revision)
            return True

    def _retire_c2_voice(self,activation):
        # Keep the exact historical C2 one-new-target retirement behavior.
        with self.host.lock:
            for t in tuple(self.ingress._turns.values()):
                p=t.ticket.selection.target;ad=t.ticket.input
                if (ad.source!="voice" or ad.source_generation!=activation.generation
                        or p.scope!=activation.scope or p.consent is not activation.controller):continue
                if p.route=="C":self.ingress.stop(t.ticket.binding.task_id,t.ticket.binding.revision)
                elif p.route is None:t.target_veto.add("new")

    def _bind_multi(self,admission,scope,cap,consent,grant_revision,profile_ref,c_prior):
        from computer_engine.runtime.multi_target_route import ExecutionTarget,MAX_TARGETS
        h=self.host;fresh=set();targets=[];priors=[]
        candidate_id=(admission.intent_plan.logical_task_id if admission.intent_plan is not None and admission.intent_plan.physical_relation=="new" else admission.request_id);allow_new_transition=False;allow_suspend=False
        suspended_resume=None;resume_foreground=None
        if cap.c_trial==C_TRIAL_GOAL_CONTINUOUS:
            # Every complete utterance goes through the model: the manifest
            # offers the exact current old goal and a fresh independent goal
            # without interpreting words locally. No pending candidate is
            # physical authority; only actual claim/release may execute.
            if (c_trial_source_allowed(cap.c_trial,admission.source)
                    and self._voice_c_live(admission,scope,consent)
                    and (self._standalone_c3(scope) or h._dsh_task is None)):
                resume=admission.retained_new
                selectable=self._c3_prior_selectable(c_prior,scope)
                plan=admission.intent_plan
                if plan is not None and plan.physical_relation=="new":
                    # Model already selected a distinct logical goal. A fresh
                    # tagged planning reserve proves actual prior release;
                    # do not offer old semantic routing again.
                    fresh.add(("C","new"))
                elif plan is not None:
                    if selectable:
                        fresh.clear()
                elif resume is not None:
                    if self._c3_resume_new_current(admission,scope,c_prior,starting=True):
                        candidate_id=resume.execution_ref.task_id;fresh.add(("C","new"))
                elif selectable:
                    allow_new_transition=self._c3_new_transition_permitted(c_prior,admission.request_id)
                    if allow_new_transition:fresh.add(("C","new"))
                elif self._trial_fresh_c_permitted(c_prior,admission.request_id,c_trial=cap.c_trial):
                    fresh.add(("C","new"))
                if resume is None and selectable and (plan is None or plan.physical_relation!="new"):
                    entry=self._c_observed
                    raw=entry[11] if len(entry)>11 else ""
                    if entry[9]=="goal_paused":raw="旧目标已实际暂停。旧目标："+raw
                    elif entry[9]=="unknown":raw="旧目标效果未知，未确认完成。旧目标："+raw
                    elif entry[9]=="interrupted":raw="旧目标已被替换，结果可能未知，不得恢复旧动作；新的用户目标用 new。旧目标："+raw
                    context=raw.encode()[:256].decode("utf-8","ignore") if cap.context_allowed else ""
                    targets.append(ExecutionTarget("t1",c_prior.task_id,c_prior.revision+1,
                        frozenset({("C",plan.physical_relation)}) if plan is not None else frozenset({("C","continue"),("C","revise")}),prior_revision=c_prior.revision,
                        native_task_id=c_prior.native_task_id,context=context,context_allowed=cap.context_allowed))
        elif cap.c_trial is not None:
            # Exact reviewed C1 input sources only; no continuation,
            # revision, D or second outstanding C. Old keyboard-only
            # trial never widens to voice. A remains available.
            if (c_trial_source_allowed(cap.c_trial,admission.source) and self._voice_c_live(admission,scope,consent) and h._dsh_task is None
                    and self._trial_fresh_c_permitted(c_prior,admission.request_id,c_trial=cap.c_trial)):
                fresh.add(("C","new"))
        elif scope.input!="none" and cap.inline_image:
            if self._fresh_c_permitted(c_prior):fresh.add(("C","new"))
            if c_prior is not None and c_prior.phase=="scheduled":
                observed=self._c_observed
                raw=cap.context or (observed[11] if observed is not None and len(observed)>11 else "")
                context=raw.encode()[:256].decode("utf-8","ignore") if cap.context_allowed else ""
                targets.append(ExecutionTarget("t1",c_prior.task_id,c_prior.revision+1,
                    frozenset({("C","continue"),("C","revise")}),prior_revision=c_prior.revision,
                    native_task_id=c_prior.native_task_id,context=context,context_allowed=cap.context_allowed))
        config=self.dsh.configuration() if self.dsh is not None and cap.c_trial is None else None
        if config is not None and config.receiver_matches(scope):
            fresh.add(("D","new"))
            # Existing exact owned targets only. The list bound is per
            # first request (context size), not a task/session lifetime cap.
            n=MAX_TARGETS-1-len(targets)
            old=[p for p in self.dsh.native_priors(limit=n) if p.configuration==config.configuration
                           and p.task.revision<delegation.MAX_REVISION] if n else []
            for i,p in enumerate(old,len(targets)+1):
                context=p.task.goal.encode()[:256].decode("utf-8","ignore") if cap.context_allowed else ""
                target=ExecutionTarget("t"+str(i),p.task.task_id,p.task.revision+1,
                    frozenset({("D","continue"),("D","revise")}),prior_revision=p.task.revision,
                    dsh_session_ref=p.session_ref,context=context,context_allowed=cap.context_allowed)
                targets.append(target);priors.append((target.alias,p))
        if fresh:targets.insert(0,ExecutionTarget("new",candidate_id,1,frozenset(fresh)))
        targets=tuple(targets);allowed=frozenset({("A",None)}|{row for t in targets for row in t.allowed})
        p=_Permit(admission,h.assistant,h.dsh_project,h._visual_selection,consent,grant_revision,
                   scope,cap,c_prior,None,allowed,targets=targets,d_priors=tuple(priors),allow_new_transition=allow_new_transition,
                   allow_suspend=allow_suspend,suspended_resume=suspended_resume,resume_foreground=resume_foreground)
        return HostTaskSelection(p,profile_ref,h.dsh_project,candidate_id,1,grant_revision,
              cap.provider_name,None,allowed,cap.max_tokens,context_allowed=True,want_frame=scope.screen!="none",
              targets=targets)

    def _c3_can_suspend(self,admission,scope,prior):
        # First stack profile is voice-origin and the exact same still
        # open activation for both old and temporary goal. A keyboard old
        # task is never given a voice-scoped parked retirement policy.
        e=self._c_observed;a=admission.voice_activation
        return (len(self._c3_suspended)<_C3_MAX_SUSPENDED and admission.source=="voice"
                and e is not None and e[6]==prior and e[4]==scope
                and e[9] in ("scheduled","running","goal_paused")
                and self._c3_prior_selectable(prior,scope)
                and not any(k.ref.task_id==prior.task_id for k in self._c3_suspended)
                and self._c_observed_voice_activation is a
                and self._c_observed_voice_generation==admission.source_generation
                and type(self._c_observed_goal) is str and bool(self._c_observed_goal)
                and voice_activation_current(a,scope,self.host._interaction_consent,admission.source_generation))

    def _c3_suspended_top(self,scope,activation,generation,foreground,request_id=None):
        # Only a real foreground verified/stopped receipt frees an explicit
        # top restoration. Native separately validates actual held/ledger
        # settlement and latest frame. A pending/paused/unknown temp, stale
        # first claim, vetoed top, or changed mic activation is not enough.
        e=self._c_observed
        if (not self._c3_suspended or scope.c_trial!=C_TRIAL_GOAL_CONTINUOUS
                or e is None or e[6]!=foreground or foreground!=self.native_c_prior()
                or e[4]!=scope or e[9] not in ("verified","stopped")
                or self._c3_pause_pending is not None or self.ingress.pending_c3_new() is not None
                or not (self._c_trial_claim==foreground.request_id or request_id is not None
                        and self._c_trial_claim==request_id)):return None
        parked=self._c3_suspended[-1];old=parked.entry
        if (parked.veto or parked.activation is not activation or old[4]!=scope
                or old[9]!="goal_paused" or parked.ref.task_id==foreground.task_id
                or parked.ref.revision>=delegation.MAX_REVISION or not self._c_entry_current(old)
                or not voice_activation_current(activation,scope,self.host._interaction_consent,generation)):return None
        return parked

    def _c3_restore_current(self,p):
        a=p.admission;k=p.suspended_resume
        if (type(k) is not _SuspendedC or p.c_prior!=k.ref or p.resume_foreground is None
                or a.source!="voice"
                or p.suspended_resume is not self._c3_suspended_top(p.scope,a.voice_activation,
                        a.source_generation,p.resume_foreground,a.request_id)):return False
        return True

    def _c3_prior_selectable(self,prior,scope):
        e=self._c_observed
        return (type(prior) is NativeCTaskRef and prior==self.native_c_prior()
                and prior.phase=="scheduled" and e is not None and e[4]==scope
                and scope.c_trial==C_TRIAL_GOAL_CONTINUOUS and e[6]==prior
                and e[9] in ("scheduled","running","goal_paused","unknown","handoff","interrupted"))

    def _c3_new_transition_permitted(self,prior,request_id):
        # A candidate is not a task or input grant. This only reserves one
        # explicit new goal alongside the exact existing logical target.
        return self._c_observed is not None and self._c3_prior_selectable(prior,self._c_observed[4])

    def _c3_resume_new_current(self,admission,scope,prior,*,starting=False):
        k=admission.retained_new;e=self._c_observed
        if (k is None or k.transition not in ("replace","queue","suspend") or not k.confirmed
                or k.cancelled or k.observation!="ready" or scope!=k.scope or k.prior!=prior or prior!=self.native_c_prior()
                or e is None or e[6]!=prior or e[4]!=scope
                or (e[9]!="goal_paused" or not self._c3_can_suspend(admission,scope,prior)
                    if k.transition=="suspend" else not self._trial_terminal_releases(e,scope.c_trial))
                or k.deadline<=self.ingress._now() or k.profile is not self.host.assistant
                or k.project!=self.host.dsh_project or k.execution_ref is None
                or k.execution_ref.task_id==prior.task_id or k.execution_ref.revision!=1
                or k.execution_ref.prior_revision is not None or k.execution_ref.native_task_id is not None
                or (admission.utterance_id,admission.source_generation,admission.source_epoch,admission.ordinal,admission.text)!=
                    (k.binding.utterance_id,k.generation,k.binding.source_epoch,k.ordinal,k.binding.final_text)):
            return False
        if starting:return self.ingress.pending_c3_new() is k and not k.resume_started
        return k.resume_started

    def _trial_fresh_c_permitted(self,prior,request_id,*,c_trial=None):
        # C3 manifest eligibility is a model proposal, not a physical
        # input authorization. A lost claim ACK/capture retirement can
        # leave an orphan Host ID while the original native owner has
        # already stopped. Never hide NEW from a subsequent authenticated
        # final for that reason or another unstarted reservation. Only the
        # native owner can prove idle/held/ledger settlement before acting.
        # If there is an actual selectable prior, _bind_multi separately
        # offers new+t1, with exact old-goal transition requirements.
        if c_trial==C_TRIAL_GOAL_CONTINUOUS:
            return self._fresh_c_permitted(prior,c_trial=c_trial)
        # Preserve original C1/C2 admission policy unchanged.
        if not self._fresh_c_permitted(prior,c_trial=c_trial):return False
        if self._c_trial_claim is not None and c_trial!=C_TRIAL_VOICE_KEYBOARD_MULTIACTION:
            if (prior is None or prior.request_id!=self._c_trial_claim
                    or self._c_observed is None or not self._trial_terminal_releases(self._c_observed,c_trial)):return False
        return not any(rid!=request_id and ("C","new") in turn.ticket.selection.allowed
                       for rid,turn in self.ingress._turns.items())

    @staticmethod
    def _trial_terminal_releases(entry,c_trial):
        # Only fresh independently submitted C2 commands may follow an
        # explicitly quiescent original owner terminal. The old action
        # stays unverified and is never automatically retried or resumed.
        return (entry[9]=="verified" or (entry[4].c_trial==c_trial and (
                c_trial==C_TRIAL_VOICE_KEYBOARD_MULTIACTION and entry[9]=="retired_unknown"
                or c_trial==C_TRIAL_GOAL_CONTINUOUS and entry[9] in ("stopped","interrupted"))))

    def _fresh_c_permitted(self,prior,*,c_trial=None):
        # A bounded old-task manifest does not monopolize all later C.
        # Only genuine verified original native terminal frees the fresh
        # candidate alongside that old task; unknown/active stays old-only.
        # In isolated C3, NEW is an independently named intent, even when
        # the Host cannot reconstruct an old terminal/continuation ref.
        # This does not assert completion, release or physical readiness;
        # the actual native owner checks those separately at C admission.
        if c_trial==C_TRIAL_GOAL_CONTINUOUS and self.gateway is None and self.dsh is None and self.host._native_direct_only is True:
            return True
        actual=self.native_c_prior()
        # C2 admission offers only a NEW identity; the original owner must
        # itself check actual quiescence before scheduling any native input.
        if c_trial==C_TRIAL_VOICE_KEYBOARD_MULTIACTION:return actual==prior
        if prior is None:return actual is None
        entry=self._c_observed
        return (actual==prior and entry is not None and entry[6]==prior and self._trial_terminal_releases(entry,c_trial))

    def _dsh_target_live(self,ticket,target,task=None,*,before=False):
        h=self.host;p=ticket.selection.target
        if type(p) is not _Permit or p.targets is None or target is None or self.dsh is None or not self._dsh_scope(p.scope):
            return False
        prior=next((v for alias,v in p.d_priors if alias==target.alias),None)
        actual=delegation.native_owned(h.assistant,h.dsh_project,target.task_id)
        if task is not None:
            return (actual==task and task.native and (task.task_id,task.revision)==(target.task_id,target.revision))
        # After authentic consumption, the original keyed record advances.
        if not before and actual is not None and actual.revision==target.revision:return True
        if target.alias=="new":
            return actual is None and target.prior_revision is None and target.revision==1 and target.dsh_session_ref is None
        return (prior is not None and self.dsh.prior_task(target.task_id)==prior
                and target.prior_revision==prior.task.revision and target.revision==prior.task.revision+1
                and target.dsh_session_ref==prior.session_ref)

    def target_current(self,ticket,claim,task):
        # Real installed Host exact v2 selected claim identity, not the old
        # in-process fixture's matching ID or a model-provided task string.
        from computer_engine.runtime.multi_target_wire import VerifiedTargetReceipt
        with self.host.lock:
            t=self.ingress._turns.get(ticket.binding.request_id)
            p=ticket.selection.target
            return (type(claim) is VerifiedTargetReceipt and t is self.ingress._active_turn and t is not None
                    and t.ticket is ticket and t.target_claim is claim and not t.veto.is_set()
                    and p.route=="D" and p.relation==claim.relation and p.selected_target is claim.target
                    and claim.request_binding is ticket.binding and claim.target.alias not in t.target_veto
                    and self.grant_current(ticket) and self._dsh_target_live(ticket,claim.target,task,before=task is None))

    def dsh_observation_current(self,scope,stop=False):
        # An admitted D task is independent of capture/mic readiness. Read
        # only actual original consent and selected D receiver/current
        # profile/generation, never start a provider or copy a Key.
        h=self.host
        with h.lock:
            c=h._interaction_consent
            if (self._closing or h._closing or h.dsh is not self.gateway or type(c) is not NativeInteractionConsent
                    or c.store.app is not h.assistant or scope["ownerGeneration"]!=self.generation
                    or scope["projectRef"]!=h.dsh_project):return False
            try:
                if c.store._current()[2]!=scope["profileRef"]:return False
            except Exception:return False
            config=self.dsh.configuration() if self.dsh is not None else None
            if (config is None or (config.provider,config.endpoint,config.configuration)!=
                    (scope["provider"],scope["endpoint"],scope["configuration"])):return False
            if stop is True:
                # Exact explicit local Stop can remove the already-owned
                # original pending input even after the microphone was
                # muted/revoked. It gives no new model/data send capability.
                return True
            selected=self.selected() or self._last_selected
            if selected is None or not config.receiver_matches(selected):return False
            g=self._consent(selected)
            return g is not None and g[1:]==(scope["authorityEpoch"],scope["profileRef"])

    async def _watch_dsh(self):
        # Original app loop, bounded read-only round-robin of its own actual
        # submitted Sessions. Never poll during an active first decision;
        # actual D/Stop takes priority over any in-flight observation.
        while not self._closing:
            if not self.ingress._turns and self.dsh is not None:
                await self.dsh.observe_one()
            await asyncio.sleep(.9)

    def grant_current(self,ticket):
        h=self.host;p=ticket.selection.target
        if (type(p) is not _Permit or p.retired or self._closing or h._closing
                or h.dsh is not self.gateway or h.assistant is not p.profile or ticket.profile is not p.profile
                or h.dsh_project!=p.project or h._visual_selection is not p.selection
                or h._interaction_consent is not p.consent or ticket.scope!=p.scope
                or ticket.binding.authority_epoch!=p.consent_revision):
            return False
        g=self._consent(p.scope)
        return g is not None and g[0] is p.consent and g[1:]==(p.consent_revision,ticket.binding.profile_ref)

    def current(self,ticket):
        h=self.host;p=ticket.selection.target
        if not self.grant_current(ticket):return False
        if (ticket.input.offline_intent or self._physical_detached) and p.route is None:return self._intent_current(ticket)
        if p.route=="A":
            # Model receipt already claimed: unrelated physical pipe/mic
            # retirement does not revoke the exact accepted direct reply.
            return True
        if p.route=="D":
            if p.targets is not None:return self._dsh_target_live(ticket,p.selected_target)
            # Actual D owner checks its own selected config and durable task;
            # the old native pipe is not a D Session lifetime.
            t=h._dsh_task
            if p.d_prior is None and t is None:return True
            if p.d_prior is not None and t is p.d_prior.task:return True
            return h._task_matches(t) and not h._dsh_paused and (
                t.task_id,t.revision)==(ticket.binding.task_id,ticket.binding.revision)
        if p.route=="C":
            return (self._voice_c_live(ticket.input,p.scope,p.consent)
                    and (p.suspended_resume is None or self._c3_restore_current(p))
                    and self._claimed_c(ticket,p.c_prior) is True)
        sample=self._sample()
        if (sample is None or sample[1]!=p.scope or sample[0]!=p.capability
                or sample[0].selection is not p.capability.selection):return False
        if self._standalone_c3(p.scope):
            if self._os(p.scope) is not True:return False
        elif not self.os_permission(p.scope):return False
        if p.targets is not None:
            if p.suspended_resume is not None and not self._c3_restore_current(p):return False
            if ticket.input.retained_new is not None:
                k=ticket.input.retained_new
                if not self._c3_resume_new_current(ticket.input,p.scope,p.c_prior,starting=not k.resume_started):return False
            # Existing target liveness is checked only for the actual
            # selected route, not a preclassification Stop of unrelated A.
            return True
        if p.d_prior is not None:
            return self.dsh is not None and self.dsh.prior()==p.d_prior
        # A-only on a known legacy/unknown slot must not lose a live
        # unrelated task just because its own first turn is received.
        return not any(r=="D" for r,_ in p.allowed) or h._dsh_task is None

    def authorize(self,ticket,proposal,reserved):
        h=self.host;p=ticket.selection.target;r=proposal["route"];rel=proposal.get("relation")
        if (self._physical_detached or ticket.input.offline_intent or not h.lock._is_owned() or not self.current(ticket) or p.route is not None
                or (r,rel) not in p.allowed):return False
        if r=="A" and proposal.get("disposition") in ("pause","end"):
            if self._model_control_target(ticket) is None:return False
            p.model_control=proposal["disposition"]
        if r=="C" and (not self._voice_c_live(ticket.input,p.scope,p.consent) or reserved["frame_hash"] is None or p.scope.input=="none"
                or not p.capability.inline_image):return False
        if p.capability.c_trial is not None and r!="A":
            trial=p.capability.c_trial
            if (r!="C" or not c_trial_source_allowed(trial,ticket.input.source)
                    or ticket.binding.source!=ticket.input.source or ticket.scope.c_trial!=trial
                    or p.targets is None or h._dsh_task is not None and not self._standalone_c3(p.scope)):return False
            if p.suspended_resume is not None:
                if (trial!=C_TRIAL_GOAL_CONTINUOUS or rel!="continue" or proposal.get("transition") is not None
                        or proposal.get("target_alias")!="t1" or proposal.get("goal")!=p.suspended_resume.goal
                        or not self._c3_restore_current(p)):return False
            elif rel=="new":
                if trial==C_TRIAL_GOAL_CONTINUOUS and ticket.input.retained_new is not None:
                    k=ticket.input.retained_new
                    if (proposal.get("transition") is not None or proposal.get("goal")!=k.goal
                            or not self._c3_resume_new_current(ticket.input,p.scope,p.c_prior)):return False
                elif trial==C_TRIAL_GOAL_CONTINUOUS and p.allow_new_transition:
                    if (proposal.get("transition")!="replace"
                            or not self._c3_new_transition_permitted(p.c_prior,ticket.binding.request_id)):return False
                elif (proposal.get("transition") is not None
                        or not self._trial_fresh_c_permitted(p.c_prior,ticket.binding.request_id,c_trial=trial)):return False
            elif (trial!=C_TRIAL_GOAL_CONTINUOUS or rel not in ("continue","revise")
                    or proposal.get("transition") is not None
                    or proposal.get("target_alias")!="t1" or not self._c3_prior_selectable(p.c_prior,p.scope)
                    or self._c_observed[9]=="interrupted"):
                return False
        if r!="C" and proposal.get("transition") is not None:return False
        selected=None;d_prior=p.d_prior
        if p.targets is not None:
            if r=="A":
                if proposal.get("target_alias") is not None:return False
            else:
                selected=next((x for x in ticket.selection.targets if x.alias==proposal.get("target_alias")),None)
                if selected is None or (r,rel) not in selected.allowed:return False
                if r=="C":
                    actual=self.native_c_prior()
                    if selected.alias=="new":
                        if rel!="new":return False
                        if proposal.get("transition") is not None:
                            if not p.allow_new_transition or actual!=p.c_prior:return False
                        elif ticket.input.retained_new is not None:
                            if selected.task_id!=ticket.input.retained_new.execution_ref.task_id:return False
                        elif not self._fresh_c_permitted(p.c_prior,c_trial=p.capability.c_trial):return False
                    elif (p.c_prior is None or (actual!=p.c_prior if p.suspended_resume is None else
                                actual!=p.resume_foreground or not self._c3_restore_current(p)) or rel not in ("continue","revise")
                            or (selected.task_id,selected.prior_revision,selected.native_task_id)!=(
                                p.c_prior.task_id,p.c_prior.revision,p.c_prior.native_task_id)
                            or selected.revision!=p.c_prior.revision+1):return False
                elif r=="D":
                    d_prior=next((v for alias,v in p.d_priors if alias==selected.alias),None)
                    if (not self._dsh_target_live(ticket,selected,before=True)
                            or not self.dsh.can_select_target(d_prior)):return False
        elif r=="D" and (not self._dsh_scope(p.scope) or not self.dsh.can_select(p.d_prior)):return False
        # This actual authenticated owner callback updates its original
        # reservation authority. Neither the model relation nor a local
        # bool from renderer creates a task or grants input.
        if self._authorize_owner(ticket,proposal,reserved,p.c_prior,d_prior) is not True:return False
        p.route,p.relation=r,rel;p.selected_target=selected;p.transition=proposal.get("transition")
        # C1/C2 retain their original one-shot gate. C3 model acceptance
        # is not a native claim; a lost reply must not create an orphan
        # Host task latch. C3 tracks this only after the actual exact
        # scheduled receipt, never at model authorization.
        if (p.capability.c_trial not in (None,C_TRIAL_GOAL_CONTINUOUS)
                and r=="C" and p.transition is None):self._c_trial_claim=ticket.binding.request_id
        return True

    def revision_current(self,result,claim,prior_ref):
        # Original native C scheduler's next-revision admission witness.
        # May be carried only on its existing authenticated owner channel.
        b=claim.decision.binding
        with self.host.lock:
            t=self.ingress._turns.get(b.request_id)
            if t is None:return False
            p=t.ticket.selection.target
            return (type(p) is _Permit and p.route=="C" and p.relation in ("continue","revise")
                    and p.c_prior==prior_ref and type(prior_ref) is NativeCTaskRef
                    and replace(b,frame_identity=None)==t.ticket.binding
                    and claim.decision.relation==p.relation
                    and b.task_id==prior_ref.task_id and b.revision==prior_ref.revision+1
                    and b.owner_generation==prior_ref.owner_generation
                    and self.current(t.ticket))

    def finish_input(self,admission,selection,reason):
        p=selection.target
        if type(p) is not _Permit or p.admission is not admission or p.retired:return
        p.retired=True
        if (reason=="declined" and p.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS
                and p.route=="C"
                and self._c_trial_claim==admission.request_id):
            # Only the exact authenticated local-only no-claim from the
            # original native owner frees this candidate. Unknown never does.
            old=self.native_c_prior()
            self._c_trial_claim=None if old is None else old.request_id
        # Native owner remains authoritative for a successfully transferred
        # C/deferred task. D durable original task slot also stays attached.
        self._retire_input(selection,reason)
        if (p.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS and admission.source=="voice"
                and reason in ("claimed","deferred","intent_answer") and p.model_control is None):
            # Only a decided and claimed final can release this exact VAD
            # hold. A semantic pause/end intentionally leaves input held
            # until a later cloud decision or native voice retirement.
            # Earlier/retained finals cannot clear a newer cue. A
            # transport failure or an unknown decision never resumes old
            # input; a new full utterance or mic close can still intervene.
            # A purely text-only answer during unknown old physical
            # retirement must not send a resume cue to that old seed.
            # A new exact native C claim (or native A claim under its newer
            # checked intent generation) independently fences old input.
            if reason=="intent_answer" and not self._physical_detached and self._c3_fenced_ref is not None:
                entry=self._c_observed
                if entry is not None and entry[6]==self._c3_fenced_ref and entry[9] in ("scheduled","running","unknown","handoff"):
                    return
            listener=getattr(self.host,"_listening_fixture",None)
            if listener is not None:
                plan=admission.intent_plan
                listener.decision_done(admission.source_generation,plan.latest_ordinal if plan is not None else admission.ordinal)

    def capture_hint(self,generation,ordinal,active=True):
        if (type(generation) is not int or generation<=0 or type(ordinal) is not int or ordinal<=0
                or type(active) is not bool or self._closing):return
        def start_current():
            with self.host.lock:
                h=self.host;c=h._interaction_consent
                if type(c) is not NativeInteractionConsent:return False
                with c._lock:
                    a=c._active
                    if (a is not None and self._standalone_c3(a.scope)):
                        # C3 onset only vetoes new physical actions. The
                        # authenticated native lane still binds exact owner,
                        # scope revision, voice generation and cue ordinal.
                        # Do not suppress a safety veto merely because the
                        # provider/display/storage cannot currently admit data.
                        return (not h._closing and h.dsh is self.gateway and c.store.app is h.assistant
                                and not c._closed and not c._durable_unknown and a.generation==generation
                                and not a.preparing and not a.text_only and a.local_current())
                s=self.selected()
                # Preserve legacy connection-warmup hint checks.
                if s is None or not self.ready(s) or not self.os_permission(s):return False
                return a is not None and a.generation==generation and a.authority_current()
        physical_pipe=self.pipe
        async def send():
            if (self._closing or self.pipe is not physical_pipe or not physical_pipe.ready or physical_pipe.closed or physical_pipe.stopping
                    or active and not start_current()):return
            try:await physical_pipe.send("kouwen.capture.hint",{"generation":generation,"ordinal":ordinal,"active":active})
            except Exception:pass
        try:self.loop.call_soon_threadsafe(lambda:asyncio.create_task(send()))
        except RuntimeError:pass

    def native_binding(self):
        return replace(self.ingress.native_binding(),capture_hint=self.capture_hint)

    def _display(self,key):
        if key!=self._display_key:
            self.projection.clear()
            self._display_key=key;self._display_scope=None if key is None else secrets.token_hex(16)

    def _display_ticket(self,ticket):
        if not self.grant_current(ticket):return False
        p=ticket.selection.target
        self._display((p.profile,p.selection,p.project,p.consent,p.consent_revision))
        return True

    def report_retained(self,k,status):
        # Update an existing same-scope display item only. Never install an
        # execution ticket, revive an old projection, or return retained text.
        allowed=("computer_update_unverified","computer_update_expired","computer_update_stopped","computer_reobserved")
        with self.host.lock:
            grant=self._consent(k.scope)
            # A real local Stop can withdraw an existing logical goal while
            # the old physical owner is detached, including unknown release.
            # Recheck the actual configured scope and durable review even here;
            # projection changes never assert mechanical release or success.
            selected_current=(self.selected()==k.scope or self._physical_detached
                and self.host._interaction_consent is not None
                and self.host._interaction_consent._scope()==k.scope
                and self.offline_scope_available(k.scope))
            if (status not in allowed or self._closing or self.host.assistant is not k.profile
                    or self.host.dsh_project!=k.project or not selected_current
                    or grant is None or grant[1:]!=(k.binding.authority_epoch,k.binding.profile_ref)
                    or self._display_key!=(k.profile,self.host._visual_selection,k.project,grant[0],grant[1])
                    or self._display_scope is None):return
            ref=k.binding if type(k) is HostFirstTicket else k.execution_ref or k.binding
            rid=k.binding.request_id
            row=self.projection._items.get(rid)
            self.projection.conversation_status(rid,ref.task_id,ref.revision,status)
            if (row is not None and row["status"] in ("computer_deferred","computer_goal_queued","computer_goal_replacing","computer_reobserved") and row["taskId"]==ref.task_id
                    and row["revision"]==ref.revision):
                row.update(status=status,text="")

    def _c_entry_current(self,entry):
        if entry is None or self._closing:return False
        profile,project,selection,consent,scope,revision,ref,_,_,_=entry[:10]
        h=self.host
        if (h._closing or h.dsh is not self.gateway or h.assistant is not profile
                or h.dsh_project!=project or h._visual_selection is not selection
                or h._interaction_consent is not consent or ref.owner_generation!=self.generation):return False
        g=self._consent(scope)
        return g is not None and g[0] is consent and g[1:]==(revision,ref.profile_ref)

    def native_c_prior(self):
        # Exact foreground only; never infer foreground from parked history.
        with self.host.lock:
            entry=self._c_observed
            return entry[6] if self._c_entry_current(entry) else None

    def native_suspended_refs(self):
        # Read-only exact locally admitted archived task identities for the
        # existing native Stop chooser. No task/route/permission creation.
        with self.host.lock:
            return tuple(k.ref for k in self._c3_suspended
                         if not k.veto and self._c_entry_current(k.entry))

    def native_c_cancel(self,task_id,revision):
        # The actual typed claimed ref and its exact originating reserve.
        # Never turn a reused native task number into a later revision Stop.
        from computer_engine.runtime.first_decision_ipc import valid_request_wire
        with self.host.lock:
            entry=self._c_observed
            if (entry is None or (entry[6].task_id,entry[6].revision)!=(task_id,revision)):
                parked=next((k for k in self._c3_suspended if (k.ref.task_id,k.ref.revision)==(task_id,revision)),None)
                if parked is None:return None
                entry=parked.entry
            if not self._c_entry_current(entry):return None
            ref=entry[6]
            if (ref.task_id,ref.revision,ref.owner_generation)!=(task_id,revision,self.generation):return None
            evidence=entry[10] if len(entry)>10 else None
            data=dict(v=1,op="cancel",request_id=ref.request_id,nonce=entry[7],header_hash=entry[8])
            if evidence is not None:
                from computer_engine.runtime.multi_target_wire import valid_request_wire as validate
                target_set_hash,receipt_hash,alias,x=evidence
                if (not isinstance(x,dict) or any(x.get(k)!=getattr(ref,k) for k in
                        ("task_id","revision","owner_generation","request_id","profile_ref","project_ref"))
                        or x.get("native_task_id") not in (None,ref.native_task_id)):
                    return None
                data.update(v=2,target_set_hash=target_set_hash)
            else:validate=valid_request_wire
            return data if validate(data) else None

    def report(self,ticket,status,value=None):
        with self.host.lock:
            if self._display_ticket(ticket):
                if (status=="computer_scheduled" and type(value) is NativeCTaskRef
                        and value.phase=="scheduled" and ticket.selection.target.route=="C"):
                    p=ticket.selection.target
                    t=self.ingress._turns.get(value.request_id)
                    if t is not None and t.ticket is ticket and t.reserved is not None:
                        evidence=None;execution=ticket.binding;fact=None
                        if t.target_tx is not None:
                            from dataclasses import asdict
                            fact=t.target_claim
                            if fact is None or fact.route!="C" or fact.execution is None:return
                            execution=fact.execution
                            evidence=(t.header["target_set_hash"],fact.receipt_hash,fact.target.alias,asdict(fact.execution))
                        if not value.matches(execution,value.native_task_id):return
                        raw=ticket.binding.final_text;goal=None
                        if p.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS:
                            # A continued goal keeps the original full
                            # identity/goal, not the short "continue" final.
                            if fact is None or type(fact.goal) is not str:return
                            if ticket.input.request_seq<self._c_observed_seq:
                                # This actual older physical claim is only
                                # historical. It cannot replace newer exact
                                # current owner state or claim latch.
                                return
                            old=self._c_observed;goal=fact.goal
                            if p.suspended_resume is not None:
                                parked=p.suspended_resume
                                if (not self._c3_restore_current(p) or fact.relation!="continue"
                                        or fact.goal!=parked.goal
                                        or (value.task_id,value.revision,value.native_task_id)!=
                                           (parked.ref.task_id,parked.ref.revision+1,parked.ref.native_task_id)):
                                    return
                                raw=parked.entry[11];goal=parked.goal
                                # Only the actual claim of the archived
                                # original task commits pop/restoration.
                                self._c3_suspended.pop()
                            elif ticket.input.retained_new is not None and ticket.input.retained_new.transition=="suspend":
                                k=ticket.input.retained_new
                                if (not self._c3_resume_new_current(ticket.input,p.scope,p.c_prior)
                                        or old is None or old[9]!="goal_paused" or fact.relation!="new"
                                        or value.task_id==old[6].task_id):return
                                # Exact old typed claim plus actual native
                                # paused and retained-ready receipts. Push
                                # only once new physical admission is real.
                                self._c3_suspended.append(_SuspendedC(old,k.token,
                                    self._c_observed_voice_activation,self._c_observed_goal))
                                raw=goal
                            elif fact.relation=="continue" and old is not None and old[6]==p.c_prior:
                                raw=old[11] if len(old)>11 else fact.goal
                                goal=self._c_observed_goal or fact.goal
                            else:raw=fact.goal
                        context=raw.encode()[:256].decode("utf-8","ignore") if p.capability.context_allowed else ""
                        self._c_observed=(p.profile,p.project,p.selection,p.consent,p.scope,p.consent_revision,value,
                                          t.reserved["nonce"],t.reserved["header_hash"],"scheduled",evidence,context)
                        self._c_observed_voice_generation=(ticket.input.source_generation
                            if voice_control_trial(p.scope.c_trial) and ticket.input.source=="voice" else None)
                        self._c_observed_voice_activation=(ticket.input.voice_activation
                            if p.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS and ticket.input.source=="voice" else None)
                        self._c_observed_goal=goal;self._c3_user_paused=None
                        if p.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS:
                            self._c_trial_claim=value.request_id
                            self._c_observed_seq=ticket.input.request_seq
                            if self._c3_fenced_ref!=value:self._c3_fenced_ref=None
                        if self._c_observed_voice_generation is not None and not self._voice_c_live(ticket.input,p.scope,p.consent):
                            self._stop_c(value.task_id,value.revision)
                self.projection.report(ticket,status,value)

    @staticmethod
    def _c_state_matches(entry,receipt,ref):
        if entry is None or ref is None or entry[6]!=ref or entry[7]!=receipt.get("nonce") or entry[8]!=receipt.get("header_hash"):
            return False
        evidence=entry[10] if len(entry)>10 else None
        return (receipt.get("v")==1 if evidence is None else
                receipt.get("v")==2 and (receipt.get("target_set_hash"),receipt.get("receipt_hash"),
                   receipt.get("target_alias"),receipt.get("execution_ref"))==evidence)

    def _report_suspended_state(self,receipt,ref):
        parked=next((k for k in self._c3_suspended if k.ref==ref),None)
        if parked is None or not self._c_entry_current(parked.entry) or not self._c_state_matches(parked.entry,receipt,ref):
            return False
        # The original engine emits stopped for exact parked task retirement.
        # Late running/verified/paused observations of old revision are not
        # current foreground, not permission to resume or to report success.
        if receipt["status"]!="stopped" or "goal_feedback" in receipt:return True
        e=parked.entry;rid=ref.request_id
        if self._display_key==(e[0],e[2],e[1],e[3],e[5]):
            row=self.projection._items.get(rid)
            if row is not None and (row["taskId"],row["revision"],row.get("route"))==(ref.task_id,ref.revision,"C"):
                row.update(status="computer_stopped",text="")
            self.projection.conversation_status(rid,ref.task_id,ref.revision,"computer_stopped")
        self._c3_suspended.remove(parked)
        return True

    def report_c_state(self,receipt):
        # Same prior/claim ledger: a native task number, ACK, task.updated,
        # renderer event or independently supplied status string is not proof.
        with self.host.lock:
            entry=self._c_observed;ref=self.native_c_prior()
            try:received=NativeCTaskRef(**receipt["native_ref"])
            except (TypeError,ValueError,KeyError):return False
            if received!=ref:
                return self._report_suspended_state(receipt,received)
            if not self._c_state_matches(entry,receipt,ref):return False
            old,new=entry[9],receipt["status"]
            feedback=receipt.get("goal_feedback")
            mechanical=ref==self._c3_fenced_ref
            if mechanical and new=="stopped" and self._c3_end_requested!=ref:
                # Mechanical-only Stop closes the old execution. An exact
                # later model end (or explicit session closure) is different
                # and must retain its actual stopped terminal evidence.
                new="interrupted";feedback=None
            if "goal_feedback" in receipt and (receipt.get("v")!=2 or new!="verified" or entry[4].c_trial!=C_TRIAL_GOAL_CONTINUOUS):return False
            if new=="retired_unknown" and (receipt.get("v")!=2 or entry[4].c_trial!=C_TRIAL_VOICE_KEYBOARD_MULTIACTION):return False
            if new=="goal_paused" and (receipt.get("v")!=2 or entry[4].c_trial!=C_TRIAL_GOAL_CONTINUOUS):return False
            # An unfinished C3 paused goal is terminal for the previous
            # execution slice, not immutable success. Its exact original
            # owner may later prove Stop on this same native revision.
            if new=="interrupted" and (receipt.get("v")!=2 or entry[4].c_trial!=C_TRIAL_GOAL_CONTINUOUS):return False
            paused_stopped=(old=="goal_paused" and new=="stopped"
                            and entry[4].c_trial==C_TRIAL_GOAL_CONTINUOUS and receipt.get("v")==2)
            interrupted=(new=="interrupted" and old in ("goal_paused","unknown","handoff")
                         and entry[4].c_trial==C_TRIAL_GOAL_CONTINUOUS and receipt.get("v")==2)
            requested_end=(old=="unknown" and new=="stopped" and self._c3_end_requested==ref
                           and entry[4].c_trial==C_TRIAL_GOAL_CONTINUOUS and receipt.get("v")==2)
            if old not in ("scheduled","running") and not (paused_stopped or interrupted or requested_end) or new==old:return True
            if self._display_key!=(entry[0],entry[2],entry[1],entry[3],entry[5]):return True
            # This is the existing scoped three-record projection. A final
            # receipt can return after an ordinary A evicted the progress
            # item; it occupies a slot as a terminal, not a second task.
            rows=self.projection._items;rid=ref.request_id
            row=rows.get(rid)
            if row is None and new!="running":
                row=rows[rid]={"taskId":ref.task_id,"revision":ref.revision,"requestId":rid,
                               "route":"C","status":"computer_scheduled","text":""}
                while len(rows)>3:rows.popitem(last=False)
            shown=("interrupted" if mechanical and new=="goal_paused" else "unknown" if new=="retired_unknown" else new)
            if row is not None and (row["taskId"],row["revision"],row.get("route"))==(ref.task_id,ref.revision,"C"):
                row.update(status="computer_"+shown,text="")
                if feedback is not None:row["goalFeedback"]=feedback
            self.projection.conversation_status(rid,ref.task_id,ref.revision,"computer_"+shown,goal_feedback=feedback)
            self._c_observed=(*entry[:9],new,*entry[10:])
            pending=self._c3_pause_pending
            if new=="stopped" and self._c3_end_requested==ref:self._c3_end_requested=None
            if pending is not None and pending[0]==ref and new not in ("running","scheduled"):
                self._c3_pause_pending=None
                if new=="goal_paused":self._c3_user_paused=ref
            return True

    def publish_answer(self,ticket,answer,disposition,*,overlay_presented=False):
        with self.host.lock:
            return self._display_ticket(ticket) and self.projection.publish_answer(ticket,answer,disposition,overlay_presented=overlay_presented)

    def view(self):
        return self.views()[0]

    def views(self):
        """Same authorized sample for notifications and current conversation."""
        # Display-only local scope. Rotation on profile, project, actual
        # selection or durable revoke removes earlier private reply details.
        h=self.host
        with h.lock:
            # Mere loss of a capture/provider-ready endpoint does not
            # erase already claimed local text. A real selected-scope change
            # or durable veto still retires the private display immediately.
            scope=self.selected() or self._last_selected
            try:g=self._consent(scope,display_read=True) if scope is not None else None
            except sqlite3.OperationalError:return None,None
            key=None if self._closing or g is None else (h.assistant,h._visual_selection,h.dsh_project,g[0],g[1])
            self._display(key)
            if key is None:return None,None
            # Same original briefing model (still at most three visual
            # slots). D list/terminal observations come from actual keyed
            # task proof rows, not a second scheduler or foreground slot.
            records={r["requestId"]:r for r in self.projection.view()}
            dsh_views=()
            if self.dsh is not None:
                dsh_views=self.dsh.lifecycle_views(profile=h.assistant,project=h.dsh_project,
                        authority_epoch=g[1],owner_generation=self.generation,receiver=scope.dsh_receiver)
                for r in dsh_views:
                    for old_id,old in tuple(records.items()):
                        if (r["status"]!="dsh_not_admitted" and old.get("route")=="D" and old["taskId"]==r["taskId"]
                                and old["revision"]<r["revision"]):records.pop(old_id,None)
                    records[r["requestId"]]={**{k:v for k,v in r.items() if k!="inputText"},"text":""}
            return ({"scope":self._display_scope,"records":tuple(records.values())},
                    {"scope":self._display_scope,"records":self.projection.conversation(dsh_views)})

    def pending_d_targets(self):
        """Exact local D accept before/while the official submission is known."""
        from computer_engine.runtime.multi_target_wire import VerifiedTargetReceipt
        with self.host.lock:
            t=self.ingress._active_turn
            if (t is None or not t.accepted or t.veto.is_set() or not self.current(t.ticket)):return ()
            p=t.ticket.selection.target;b=t.ticket.binding
            if type(p) is not _Permit or p.route!="D":return ()
            if p.targets is None:return ((b.task_id,b.revision),)
            target=p.selected_target
            if (target is None or t.accepted_alias!=target.alias or target.alias in t.target_veto
                    or target is not next((x for x in t.ticket.selection.targets if x.alias==target.alias),None)
                    or ("D",p.relation) not in target.allowed):
                return ()
            if t.target_claim is not None:
                fact=t.target_claim
                if (type(fact) is not VerifiedTargetReceipt or fact.request_binding is not b
                        or fact.target is not target or fact.route!="D" or fact.deferred or fact.execution is None
                        or (fact.execution.task_id,fact.execution.revision)!=(target.task_id,target.revision)):
                    return ()
            return ((target.task_id,target.revision),)

    def stoppable_d_target(self,task_id,revision):
        with self.host.lock:
            if self._closing or self.host._closing or self.host.dsh is not self.gateway:return False
            return ((task_id,revision) in self.pending_d_targets()
                    or self.dsh is not None and self.dsh.stoppable_revision(task_id,revision))

    def stop_d_target(self,task_id,revision):
        # Trusted native UI revalidates exact D independently of any A/C.
        # This says only that local withdrawal was requested; original
        # official Stop observation, not this return, proves remote stop.
        with self.host.lock:
            if self._closing or self.host._closing or self.host.dsh is not self.gateway:return False
            own=self.dsh is not None and self.dsh.stoppable_revision(task_id,revision)
            pending=(task_id,revision) in self.pending_d_targets()
            if not own and not pending:return False
            veto=self.ingress.stop(task_id,revision)
            if own:
                self.dsh.stop_local(task_id,revision)
                return "local_requested"
            return "local_requested" if veto else False

    def stop_task(self,task_id,revision):
        # Exact scoped Stop; not a microphone mute, blanket app reset, or
        # assertion about a prior action whose readback is still unknown.
        with self.host.lock:
            pending=self._c3_pause_pending
            if pending is not None and (pending[0].task_id,pending[0].revision)==(task_id,revision):self._c3_pause_pending=None
        with self.host.lock:
            parked=next((k for k in self._c3_suspended
                if (k.ref.task_id,k.ref.revision)==(task_id,revision) and self._c_entry_current(k.entry)),None)
            if parked is not None:parked.veto=True
        if parked is not None:
            pending=self.ingress.stop(task_id,revision,c_prior=parked.ref)
            try:return self._stop_c(task_id,revision) is True or pending
            except Exception:return pending
        retained=self.ingress.retained_prior_for_stop(task_id,revision)
        current_c=self.native_c_prior()
        target_c=(current_c if current_c is not None and current_c.task_id==task_id
                  and revision in (current_c.revision,current_c.revision+1) else None)
        with self.host.lock:
            if target_c is not None and self._c_observed is not None and self._c_observed[4].c_trial==C_TRIAL_GOAL_CONTINUOUS:self._c3_end_requested=target_c
        pending=self.ingress.stop(task_id,revision,c_prior=target_c)
        if retained is not None and current_c==retained:
            try:return self._stop_c(retained.task_id,retained.revision) is True or pending
            except Exception:return pending
        with self.host.lock:
            h=self.host;t=h._dsh_task
            if self.dsh is not None:
                native=delegation.native_owned(h.assistant,h.dsh_project,task_id,live=False)
                if native is not None or h._task_matches(t) and t.task_id==task_id:
                    # D owner revalidates exact observed revision. A newer
                    # definitively refused attempt never hides the older
                    # real submitted message or redirects this Stop.
                    return self.dsh.stop_local(task_id,revision)
        try:return self._stop_c(task_id,revision) is True or pending
        except Exception:return pending

    def shutdown(self,wait=False,*,retire_dsh=True):
        # Local veto immediately, release only the original owned generation.
        # Incidental native peer/capture loss is not professional D Stop.
        # An eventual explicit app/scope closure may still retire its own
        # local D rows; remote execution status is never fabricated here.
        with self.host.lock:
            first=not self._closing
            if first:
                self._closing=True
                self._c3_suspended.clear()
                self._c_observed_voice_activation=None;self._c_observed_goal=None
                self.projection.clear()
                if self._dsh_watch is not None:self._dsh_watch.cancel()
                for t in self.ingress._turns.values():t.veto.set()
            if retire_dsh and not self._dsh_retired_on_shutdown:
                self._dsh_retired_on_shutdown=True
                if self.dsh is not None:self.dsh.retire_native_owned(self.host.assistant,self.host.dsh_project)
            if first:
                async def close():
                    try:await self.ingress.close()
                    finally:
                        if self.pipe.on_event is self._event:self.pipe.on_event=self._previous_event
                        released=await self._close_owner()
                    return released is True
                try:self._shutdown_future=asyncio.run_coroutine_threadsafe(close(),self.loop)
                except RuntimeError:self._shutdown_future=None
            f=self._shutdown_future
        if wait and f is not None:
            try:
                # The owning asyncio loop may itself initiate shutdown.
                if asyncio.get_running_loop() is self.loop:return False
            except RuntimeError:pass
            try:return f.result(timeout=3.) is True
            except Exception:return False
        return False
