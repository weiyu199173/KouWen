"""Original authenticated native ComputerSession direct-first bootstrap.

The installed launcher must pass the actual reviewed activation and exact
configured local recipient. This module trusts only the original owner
pipe's authenticated reserve/explicit acceptance, not model proposals.
No default mode switch, second Brain, new network service or copied DSH key.
"""
from __future__ import annotations
from dataclasses import dataclass
import asyncio,json,os,time
from .direct_first_provider import (BASE_URL,KEY_SLOT,NAME,CONFIGURATION,
    describe_direct_first,reserve_direct_first)
from .first_decision import FIRST_VERBS,FirstDecisionAttempt
from .scroll_trial import (KEYBOARD_SCROLL_ONCE,VOICE_KEYBOARD_SCROLL_ONCE,is_scroll_trial,scroll_trial_source_allowed)
from .chained_trial import C2_FOCUS_CAPABILITY,C3_POINTER_CAPABILITY,C3_WIRE_CAPABILITY,is_c2_trial,is_c3_trial,is_chain_trial,is_direct_trial,direct_trial_source_allowed,valid_c3_budget
from .first_decision_ipc import FirstOwnerIPC,OwnerReservation,valid_header,valid_direct_grant,valid_reply_wire,digest,BASE,FIELDS
from .native_frame_factory import local_clock_ref,native_factory
from .unified_route import Authority,Binding
from freefall.commands import NORM1000,PIXELS

DIRECT_MARKER="KOUWEN_DIRECT_FIRST_OWNER"
GENERATION_SLOT="KOUWEN_DIRECT_OWNER_GENERATION"
CLOCK_SLOT="KOUWEN_DIRECT_CLOCK_REF"
CAP_SLOT="KOUWEN_DIRECT_MAX_TOKENS"
TRIAL_SLOT="KOUWEN_DIRECT_C_TRIAL"
C3_ACTION_SLOT="KOUWEN_DIRECT_C3_MAX_ACTIONS"
C3_SECONDS_SLOT="KOUWEN_DIRECT_C3_MAX_SECONDS"
C3_PROFILE_SLOT="KOUWEN_DIRECT_C3_ACTION_PROFILE"
MAX_FRAME_AGE_NS=3_000_000_000

@dataclass(frozen=True,slots=True)
class DirectOwnerSelection:
    generation:int
    clock_ref:str
    max_tokens:int=600
    c_trial:str|None=None
    c3_max_actions:int|None=None
    c3_max_seconds:int|None=None
    c3_action_profile:str|None=None
    def __post_init__(self):
        if (type(self.generation) is not int or not 0<self.generation<2**63
                or not self.clock_ref or self.clock_ref!=local_clock_ref() or type(self.max_tokens) is not int or not 1<=self.max_tokens<=16384):
            raise ValueError("actual direct owner clock and generation required")
        if self.c_trial is not None and not is_direct_trial(self.c_trial):
            raise ValueError("unsupported direct C trial")
        if is_c3_trial(self.c_trial):
            from .native_key_nav import C3_KEY_NAV_PROFILE
            if (not valid_c3_budget(self.c3_max_actions,self.c3_max_seconds)
                    or self.c3_action_profile not in (None,"c3-goal-v1",C3_KEY_NAV_PROFILE)):
                raise ValueError("explicit bounded reviewed C3 goal resources required")
        elif self.c3_max_actions is not None or self.c3_max_seconds is not None or self.c3_action_profile is not None:
            raise ValueError("C3 resources only on selected C3 owner")

def selection_from_environment():
    mode=os.environ.get(DIRECT_MARKER)
    if mode is None:return None
    if mode!="1":raise ValueError("invalid direct owner selection")
    try:
        trial=os.environ.get(TRIAL_SLOT)
        has_budget=C3_ACTION_SLOT in os.environ or C3_SECONDS_SLOT in os.environ
        if is_c3_trial(trial)!=has_budget:raise ValueError("C3 resource selection mismatch")
        return DirectOwnerSelection(int(os.environ[GENERATION_SLOT]),os.environ[CLOCK_SLOT],int(os.environ[CAP_SLOT]),trial,
            int(os.environ[C3_ACTION_SLOT]) if has_budget else None,int(os.environ[C3_SECONDS_SLOT]) if has_budget else None,os.environ.get(C3_PROFILE_SLOT))
    except (KeyError,ValueError,TypeError):raise ValueError("direct owner selection unavailable") from None

def configure_direct_owner(cfg,selection):
    """Before creating the actual owner Session: explicit configured Key only."""
    if cfg.provider!=NAME or cfg.decider!="local" or cfg.stt!="off":
        raise ValueError("direct first requires the original selected provider, no legacy voice or risk decider")
    c3=is_c3_trial(selection.c_trial)
    allowed=("auto",NORM1000,PIXELS) if c3 else ("auto",NORM1000)
    if cfg.base_url("deepseek")!=BASE_URL or cfg.coordinate_space not in allowed:
        raise ValueError("wrong direct recipient or coordinates")
    cfg.key_envs=dict(cfg.key_envs,deepseek=[KEY_SLOT])
    cfg.coordinate_space=(PIXELS if c3 and cfg.coordinate_space=="auto" else
                          NORM1000 if cfg.coordinate_space=="auto" else cfg.coordinate_space)
    cfg.max_tokens=selection.max_tokens
    if describe_direct_first(cfg) is None:
        raise ValueError("explicit direct first provider not configured")
    return cfg

class DirectPermit:
    def __init__(self,runtime,header,frame):
        self.runtime=runtime;self.owner=runtime.owner
        self.header=json.loads(json.dumps(header,allow_nan=False));self.grant=json.loads(json.dumps(header["direct_grant"],allow_nan=False))
        self.reserve_ns=time.monotonic_ns() if runtime.metrics is not None else None
        self.speech_cue_at_reserve=runtime._warm_highwater
        if self.reserve_ns is not None and frame is not None:
            runtime.metrics.sample("native","reserveFrameAge",self.reserve_ns-frame.captured_ns)
        self.frame=frame;self.binding=None;self.lease=None;self.provider=None;self.minimal_context=""
        self.accepted=None;self.phase="prepared";self.native_ref=None
        self._transfer_stop=None
        self._normal_job_retired=False
        self._c3_resume_suspended=None
        self._c3_unknown_revision=None  # exact mechanically released unknown prior; not semantic completion
        self._c3_intent_release=None  # actual fixed native release proof, only for retained planning
        self._effect_provider=None;self._effect_decider=None
    def request_current(self):
        try:
            return (self.phase in ("prepared","accepted") and self.runtime.pending is self
                 and self.runtime.current(self) and time.monotonic_ns()<self.header["deadline_ns"])
        except Exception:return False
    def execution_current(self):
        try:
            o=self.owner;ref=self.native_ref
            return (self.phase=="transferred" and self.runtime.executing is self
                 and self.accepted is not None and self.accepted["route"]=="C" and ref is not None
                 and self.runtime.current(self) and o.current==ref.native_task_id
                 and o.tasks.get(ref.native_task_id) is not None
                 and o.mode=="drive" and o.capture_mode=="screen" and o.consent is True)
        except Exception:return False
    def provider_current(self):
        return self.request_current() if self.phase!="transferred" else self.execution_current()
    def authority(self,binding):
        if type(binding) is not Binding or binding!=self.binding:return Authority(binding)
        allowed=self.provider_current()
        image=allowed and self.frame is not None and binding.frame_identity==self.frame
        can_c=allowed and image and self.grant["input"]=="selected-display" and self.owner.mode=="drive" and self.owner.consent is True and any(r[0]=="C" for r in self.grant["allowed"])
        can_d=allowed and self.grant["dsh_configuration"] is not None and any(r[0]=="D" for r in self.grant["allowed"])
        accepted=self.accepted
        return Authority(binding,model_allowed=allowed,image_allowed=image,computer_allowed=can_c,
            input_allowed=can_c,dsh_allowed=can_d,dsh_create_allowed=can_d and ["D","new"] in self.grant["allowed"],
            accepted_relation=accepted["relation"] if accepted is not None else None)
    def accept_authority(self,accept,result):
        # Called only by FirstOwnerIPC after authenticated exact accept/hash
        # and exact direct_accept fields have been matched to the receipt.
        if self.phase!="prepared" or not self.request_current() or result.decision is None or result.decision.binding!=self.binding:
            return False
        if [accept["route"],accept["relation"]] not in self.grant["allowed"]:return False
        transition=getattr(result.target_proposal,"transition",None)
        if accept.get("transition")!=transition:return False
        if transition is not None and (not is_c3_trial(self.runtime.selection.c_trial)
                or self.grant.get("c3_new_goal") is not True
                or type(accept.get("retained_goal_deadline_ns")) is not int
                or not 0<accept["retained_goal_deadline_ns"]-time.monotonic_ns()<=self.runtime.selection.c3_max_seconds*1_000_000_000):
            return False
        self.accepted=dict(accept);self.phase="accepted"
        if is_direct_trial(self.runtime.selection.c_trial) and accept["route"]=="C":
            self.runtime.c1_verified_scroll=None
        return True
    def bind_transfer(self,header,reserved,ref,job):
        # The existing one C permit retains only its original exact cancel
        # identity across the local claimed-receipt gap. Not another job,
        # Session, grant or task registry.
        from .c_scheduler import NativeCTaskRef
        if header.get("v")==2:
            from .multi_target_wire import V2_BASE as base,valid_reply_wire as validate
        else:base,validate=BASE,valid_reply_wire
        o=self.owner;seed=getattr(o,"_kouwen_active_c_seed",None)
        try:
            if (self._transfer_stop is not None or self.phase!="accepted" or not self.request_current()
                    or self.header!=header or not validate(reserved) or reserved["op"]!="reserved"
                    or reserved["request_id"]!=header["request_id"] or reserved["header_hash"]!=digest(header)
                    or reserved.get("target_set_hash")!=header.get("target_set_hash")
                    or self.accepted["route"]!="C" or reserved["frame_hash"]!=self.accepted["frame_hash"]
                    or type(ref) is not NativeCTaskRef or ref.phase!="scheduled" or self.native_ref!=ref
                    or (ref.task_id,ref.revision)!=(self.accepted["task_id"],self.accepted["revision"])
                    or o.current!=ref.native_task_id or o.job is not job or job.done()
                    or seed is None or seed._owner is not o or seed._native_id!=ref.native_task_id
                    or seed.binding is not self.binding or not ref.matches(seed.execution,ref.native_task_id)
                    or getattr(seed,"_kouwen_exact_cancel",None) is not None
                    or getattr(o,"_kouwen_active_c_job",None) is not job
                    or getattr(o,"_kouwen_c_native",{}).get((ref.profile_ref,ref.task_id))!=ref):
                return False
            cancel={k:reserved[k] for k in base};cancel["op"]="cancel"
            self._transfer_stop=(cancel,ref,job,seed)
            # The same actual seed may remain as an exact retained old
            # handoff after its provider/plan job ends. Keep only this
            # immutable witness on that original object, not in a registry.
            seed._kouwen_exact_cancel=(tuple(sorted(cancel.items())),ref,job)
            return True
        except (ValueError,TypeError,KeyError,AttributeError):return False

    def make_effect_decider(self,brain):
        from freefall.decide.structured import StructuredDecider
        if (not self.request_current() or self.accepted is None or self.accepted["route"]!="C"
                or brain.provider is not self.provider or self._effect_decider is not None):return None
        p=reserve_direct_first(self.owner.cfg,self.runtime.receiver,owner_current=self.provider_current,effect_mode=True)
        if p is None:return None
        p._kouwen_timing=self.runtime.metrics
        self._effect_provider=p;self._effect_decider=StructuredDecider(p)
        return self._effect_decider
    def visual_recipient_current(self,brain):
        return (self.provider_current() and self.accepted is not None and self.accepted["route"]=="C"
                and brain.provider is self.provider and self._effect_decider is not None
                and brain.decider is self._effect_decider and brain.decider.provider is self._effect_provider)
    def finish(self,kind):
        if kind=="transferred":
            if (self.phase!="accepted" or not self.request_current() or self.accepted["route"]!="C"
                    or self.native_ref is None or self._transfer_stop is None or self.owner.current!=self.native_ref.native_task_id
                    or self.runtime.executing is not None):return False
            self.phase="transferred";self.runtime.executing=self;self.runtime.pending=None
            if self.execution_current():
                if is_chain_trial(self.runtime.selection.c_trial):
                    _,ref,job,seed=self._transfer_stop
                    rt=self.runtime
                    if is_c3_trial(rt.selection.c_trial):
                        from .c3_suspended_goals import commit_suspension,commit_resume
                        slot=rt._c3_new_goal
                        if (slot is not None and self.grant.get("c3_reobserve_new")==slot.token and slot.parked_for_new
                                and not commit_suspension(rt,slot)):
                            self.retire("exact old suspension not committed");return False
                        if self._c3_resume_suspended is not None and not commit_resume(rt,self):
                            self.retire("exact suspended goal restore not committed");return False
                    rt._c2_last_transfer=(self,ref,job,seed)
                return True
            self.retire("transfer not current");return False
        self.retire(kind)
        return True
    def retire(self,reason="retired"):
        self.phase="retired";self._transfer_stop=None
        if self.lease is not None:self.lease.cancel()
        if self.runtime.pending is self:self.runtime.pending=None
        if self.runtime.executing is self:self.runtime.executing=None

class DirectOwnerBootstrap:
    """One private runtime lane on the original authenticated Session."""
    def __init__(self,owner,selection):
        from .session import ComputerSession
        receiver=describe_direct_first(owner.cfg)
        if (not isinstance(owner,ComputerSession) or owner.owner is not True or owner.local or owner.ws is None
                or type(selection) is not DirectOwnerSelection or receiver is None):
            raise ValueError("actual configured original native owner required")
        self.owner,self.selection,self.receiver=owner,selection,receiver
        self.ws=owner.ws;self.pending=self.executing=None;self.closed=False
        self.scope_epoch=None;self.scope_key=None;self.scheduler=None
        self.c1_verified_scroll=None # only previous independently verified direction in exact scope
        self.last_verified_v2=None  # Legacy multi-target metadata only. No action or input authority.
        self._c2_last_transfer=None # one exact original transfer, independent of visual outcome
        self._c3_new_goal=None # one Host-retained independent goal, no task/physical claim
        self._c3_suspended=[] # bounded retired original queued goals, no active permit
        self._c3_voice_generation=None
        self._c3_intent_generation=None;self._c3_intent_utterance=None
        self._speech_hold=None
        self._speech_changed=asyncio.Event()
        self._cold_warm_attempted=False;self._cold_warm_task=None;self._warm_highwater=None
        from .direct_timing import MARKER,DirectTiming
        self.metrics=DirectTiming() if os.environ.get(MARKER)=="1" else None
    def live(self):
        o=self.owner
        return (not self.closed and o.owner is True and o.ws is self.ws and not o.local
                and not o.closing and not o.stopping and not o.guard_tripped()
                and describe_direct_first(o.cfg)==self.receiver and local_clock_ref()==self.selection.clock_ref)
    def current(self,permit):
        g=permit.grant;h=permit.header
        # Newest trusted complete final permanently invalidates older
        # physical plan generations. Scope/OS/frame still independently
        # gate new execution. Exact Stop/held-input release does not use
        # this positive execution-current predicate.
        if (is_c3_trial(self.selection.c_trial) and self._c3_intent_generation is not None
                and g.get("c3_intent_generation")!=self._c3_intent_generation):return False
        if (is_c3_trial(self.selection.c_trial) and h["source"]=="voice"
                and g.get("c3_voice_generation")!=self._c3_voice_generation):return False
        if (not self.live() or h["provider_name"]!=NAME or g["configuration"]!=self.receiver.configuration
                or h["owner_generation"]!=self.selection.generation or h["clock_ref"]!=self.selection.clock_ref
                or self.scope_epoch!=h["authority_epoch"] or self.scope_key!=self.key(h,g)):
            return False
        if g["screen"]=="none":
            return (self.owner._direct_no_screen is True and not h["want_frame"]
                    and self.owner.mode=="dry-run" and self.owner.capture_mode=="app" and not self.owner.target_app
                    and g["input"]=="none" and g.get("target_signature") is None and not any(row[0]=="C" for row in g["allowed"]))
        if self.owner._direct_no_screen:return False
        f=native_factory(self.owner)
        observed=f.scope_observation(MAX_FRAME_AGE_NS,allow_pending=True) if f is not None else None
        actual=observed[1] if observed is not None else None
        receipt=f.receipt_for(observed[0]) if observed is not None else None
        return (actual is not None and permit.frame is not None and actual.epoch==permit.frame.epoch
                and receipt is not None and receipt.target_signature==g.get("target_signature") and receipt.scope_kind==("screen" if g["screen"]=="selected-display" else "private")
                and (g["input"]!="selected-display" or self.owner.mode=="drive" and self.owner.consent is True))
    @staticmethod
    def key(h,g):
        return (h["profile_ref"],h["project_ref"],g["configuration"],g["dsh_configuration"],g["screen"],g["input"],g.get("target_signature"))
    def channel_current(self):return self.live()
    def cancel_connection_warm(self):
        task=self._cold_warm_task
        if task is not None and not task.done():task.cancel() # never block real Stop or request
    def _clear_speech_hold(self):
        self._speech_hold=None;self._speech_changed.set()
    def speech_hold_active(self,seed):
        try:
            h=self._speech_hold;p=self.executing
            if h is None:return False
            # An expired network/ASR decision is not permission to resume
            # stale physical input. The authenticated matching inactive
            # cue, new activation or owner shutdown releases this hold;
            # the existing task budget still limits the original job.
            gen=p.grant.get("c3_voice_generation") if p is not None else None
            return (is_c3_trial(self.selection.c_trial) and p is not None and p.binding is seed.binding
                    and (seed.binding.source=="text" or type(gen) is int and h[0]>=gen))
        except Exception:return False
    async def wait_speech_release(self,seed):
        while self.speech_hold_active(seed):
            if not seed._task_current():return False
            self._speech_changed.clear()
            try:await asyncio.wait_for(self._speech_changed.wait(),.10)
            except asyncio.TimeoutError:pass
        return seed._task_current()
    def connection_hint(self,d):
        # This event comes only from the actual direct reviewed native owner
        # after its exact OS Gate accepted the same receiver and range.
        keys={"owner_generation","scope_revision","generation","ordinal","active"}
        if (type(d) is not dict or set(d)!=keys or type(d["active"]) is not bool
                or any(type(d[k]) is not int or not 0<d[k]<2**63 for k in keys-{"active"})
                or d["owner_generation"]!=self.selection.generation
                or self.scope_epoch is not None and d["scope_revision"]!=self.scope_epoch or not self.live()):
            return False
        key=(d["generation"],d["ordinal"])
        old=self._warm_highwater
        if old is not None and (key<old or key==old and d["active"]):return False
        self._warm_highwater=key
        if is_c3_trial(self.selection.c_trial) and (
                self._c3_voice_generation is None or d["generation"]>=self._c3_voice_generation):
            if d["active"]:
                self._speech_hold=(d["generation"],d["ordinal"],time.monotonic_ns()+30_000_000_000)
                self._speech_changed.set()
            elif self._speech_hold is not None and self._speech_hold[:2]==key:self._clear_speech_hold()
        if not d["active"]:
            self.cancel_connection_warm();return True
        if self._cold_warm_attempted or self.pending is not None or self.executing is not None:return True
        self._cold_warm_attempted=True  # never repeated on noise, failure or idle
        async def warm():
            if not self.live() or self._warm_highwater!=key or self.pending is not None or self.executing is not None:return
            # Same original HTTP pool, fixed HTTPS origin, at most one
            # unauthenticated root HEAD; no provider payload or ASR POST.
            try:
                from freefall.providers import _http
                from .direct_first_provider import BASE_URL
                async with asyncio.timeout(2.0):await _http.warm_if_no_direct_pool(BASE_URL)
            except (TimeoutError,AttributeError):pass
            except asyncio.CancelledError:raise
            except Exception:pass
        self._cold_warm_task=asyncio.create_task(warm())
        return True
    def fence_new_intent(self,header):
        """Negative-only mechanical retirement from a verified newer final.

        Called from the original authenticated native reserve reader before
        frame availability or physical scheduler can stall newer model work.
        A fresh internal visual replan carries its original intent generation.
        """
        try:
            g=header["direct_grant"];generation=g.get("c3_intent_generation")
            if (not is_c3_trial(self.selection.c_trial) or not self.live() or header.get("v")!=2
                    or type(generation) is not int or not 0<generation<2**63 or not valid_direct_grant(g)
                    or header["provider_name"]!=NAME
                    or header["owner_generation"]!=self.selection.generation or header["clock_ref"]!=self.selection.clock_ref
                    or g["configuration"]!=self.receiver.configuration or g["screen"]!="selected-display"
                    or g["input"]!="selected-display" or self.owner.mode!="drive" or self.owner.consent is not True
                    or not direct_trial_source_allowed(self.selection.c_trial,header["source"])):return False
            if header["source"]=="voice":
                auth=g.get("c3_voice_generation")
                if (type(auth) is not int or not 0<auth<2**63 or self._c3_voice_generation is not None
                        and auth<self._c3_voice_generation):return False
            # First genuine physical reservation has no prior native
            # scope/seed to invalidate. Actual prepare below still proves
            # the real scope/frame before adopting this first generation.
            if self.scope_epoch is None:
                return self.pending is None and self.executing is None and self._c2_last_transfer is None
            if header["authority_epoch"]!=self.scope_epoch or self.key(header,g)!=self.scope_key:return False
            previous=self._c3_intent_generation
            if previous is not None and generation<=previous:
                return generation==previous and header["utterance_id"]==self._c3_intent_utterance
            # Veto old permit synchronously BEFORE any asynchronous stop or
            # new model reservation. A failed visual frame cannot undo this.
            self._c3_intent_generation=generation;self._c3_intent_utterance=header["utterance_id"]
            lane=self.owner._first_ipc
            p=self.executing
            if p is not None and p._transfer_stop is not None and p.grant.get("c3_intent_generation")!=generation:
                wire,ref,job,seed=p._transfer_stop
                if (header["request_seq"]>p.header["request_seq"] and p.native_ref==ref
                        and seed._owner is self.owner and seed.binding is p.binding):
                    # Exact mechanical park synchronously cancels the old
                    # seed, provider and job. Only the logical task/cursor
                    # and real release witness remain for a fresh revision.
                    if not lane._stop_transferred(dict(wire,op="pause")):
                        lane._stop_transferred(dict(wire))
            if self._c2_last_transfer is not None:
                old,ref,job,seed=self._c2_last_transfer
                if old.grant.get("c3_intent_generation")!=generation and header["request_seq"]>old.header["request_seq"]:
                    park=getattr(seed,"_c3_user_pause",None)
                    if park is not None and park.seed is seed and park.ref==ref:
                        park.superseding=True
                        seed._c3_goal.reason="intent_superseded_released" if park.state=="paused" else "intent_superseded_park"
            # Do not end an already parked logical task. Its old seed is
            # already canceled; a newer model can choose continue/revise.
            return True
        except Exception:return False

    def supersede_unsent(self,previous,header):
        # Only the exact original still-prepared C3 permit on the same
        # reviewed actual scope. A newly sealed user final must not wait for
        # an old nonce that the retired Host never received. No model or
        # physical completion can be inferred, canceled or replayed.
        try:
            p=self.pending;g=header["direct_grant"];old=previous["direct_grant"]
            if (not is_c3_trial(self.selection.c_trial) or not self.live()
                    or type(p) is not DirectPermit or p.header!=previous or p.phase!="prepared"
                    or p.accepted is not None or p.native_ref is not None or p.binding is not None
                    or header.get("v")!=2 or previous.get("v")!=2
                    or previous["request_seq"]>=header["request_seq"]
                    or not valid_direct_grant(g) or not direct_trial_source_allowed(self.selection.c_trial,header["source"])
                    or header["provider_name"]!=NAME or g["configuration"]!=self.receiver.configuration
                    or header["owner_generation"]!=self.selection.generation or header["clock_ref"]!=self.selection.clock_ref
                    or header["authority_epoch"]!=previous["authority_epoch"] or self.scope_epoch!=header["authority_epoch"]
                    or self.key(header,g)!=self.key(previous,old) or self.scope_key!=self.key(header,g)
                    or g["screen"]!="selected-display" or g["input"]!="selected-display"
                    or self.owner.mode!="drive" or self.owner.consent is not True):return False
            if header["source"]=="voice":
                generation=g.get("c3_voice_generation")
                if (type(generation) is not int or not 0<generation<2**63
                        or self._c3_voice_generation is not None and generation<self._c3_voice_generation):return False
            f=native_factory(self.owner)
            actual=f.scope_observation(MAX_FRAME_AGE_NS,allow_pending=True) if f is not None else None
            receipt=f.receipt_for(actual[0]) if actual is not None else None
            if receipt is None or receipt.target_signature!=g.get("target_signature"):return False
            if self.metrics is not None:self.metrics.count("native","c3SupersededUnsent")
            return True
        except Exception:return False

    def pending_frame_wait(self,header):
        # Only an already authorized selected C3 scope can wait for this
        # ordinary half-frame transport race. Actual model/physical prepare
        # still validates exact original header and real complete image.
        try:
            if (not is_c3_trial(self.selection.c_trial) or not self.live()
                    or header.get("v")!=2 or header.get("want_frame") is not True
                    or header.get("owner_generation")!=self.selection.generation
                    or header.get("clock_ref")!=self.selection.clock_ref
                    or header.get("provider_name")!=NAME):return None
            g=header["direct_grant"];epoch=header["authority_epoch"];key=self.key(header,g)
            if (not valid_direct_grant(g) or g["configuration"]!=self.receiver.configuration
                    or g["screen"]!="selected-display" or g["input"]!="selected-display"
                    or self.scope_epoch is not None and (epoch<self.scope_epoch or epoch==self.scope_epoch and key!=self.scope_key)
                    or self.owner.mode!="drive" or self.owner.consent is not True):return None
            f=native_factory(self.owner)
            prior=f.pending_scope_observation(MAX_FRAME_AGE_NS) if f is not None else None
            receipt=f.receipt_for(prior[0]) if prior is not None else None
            if receipt is None or receipt.target_signature!=g.get("target_signature"):return None
            if self.metrics is not None:self.metrics.count("native","c3PendingMetadataWait")
            async def wait():
                ok=await f.await_pending_metadata(MAX_FRAME_AGE_NS)
                if self.metrics is not None:self.metrics.count("native","c3PendingMetadataReady" if ok else "c3PendingMetadataMiss")
                return ok
            return wait
        except Exception:return None

    def prepare(self,header):
        def unavailable(reason):
            # Fixed numeric vocabulary only; never log headers, text, images,
            # provider credentials, task IDs, or exception strings.
            if self.metrics is not None and is_c3_trial(self.selection.c_trial):self.metrics.count("native",reason)
            return None
        if type(header) is not dict:return unavailable("c3ReserveMalformed")
        multi=header.get("v")==2
        if multi:
            from .multi_target_wire import valid_header as validate,bind_targets
        else:validate=valid_header
        if self.pending is not None:return unavailable("c3ReserveBusy")
        if (not self.live() or not validate(header)
                or not valid_direct_grant(header.get("direct_grant"))):return unavailable("c3ReserveMalformed")
        # Keep the authenticated pipe alive so an older native artifact
        # receives a proper local unavailable result, not a silent timeout.
        # No C3 model reservation or new v2 control is possible without
        # the actual native peer's exact protocol capability.
        if is_c3_trial(self.selection.c_trial) and C3_WIRE_CAPABILITY not in self.owner.capabilities:return unavailable("c3ReserveCapability")
        from .native_key_nav import C3_KEY_NAV_PROFILE,C3_KEY_NAV_CAPABILITY
        if (self.selection.c3_action_profile==C3_KEY_NAV_PROFILE
                and any(row[0]=="C" for row in header["direct_grant"]["allowed"])
                and C3_KEY_NAV_CAPABILITY not in self.owner.capabilities):return unavailable("c3ReserveCapability")
        from .c3_voice_control import C3_PAUSE_CAPABILITY
        from .c3_suspended_goals import C3_SUSPEND_CAPABILITY,select_resume
        if is_c3_trial(self.selection.c_trial) and any(row[0]=="C" for row in header["direct_grant"]["allowed"]) and not {C3_PAUSE_CAPABILITY,C3_SUSPEND_CAPABILITY}<=self.owner.capabilities:return unavailable("c3ReserveCapability")
        suspended_resume=None
        # Never let optional DNS/TLS setup delay an actual model reservation.
        self.cancel_connection_warm()
        g=header["direct_grant"]
        if (is_c3_trial(self.selection.c_trial) and self._c3_intent_generation is not None
                and (g.get("c3_intent_generation")!=self._c3_intent_generation
                    or header["utterance_id"]!=self._c3_intent_utterance)):return unavailable("c3ReserveScope")
        if {"c3_new_goal","c3_reobserve_new","c3_resume_suspended","c3_voice_generation","c3_intent_plan"}&set(g) and not is_c3_trial(self.selection.c_trial):return unavailable("c3ReserveMalformed")
        if is_c3_trial(self.selection.c_trial) and header["source"]=="voice":
            from .c3_voice_generation import C3_VOICE_GENERATION_CAPABILITY,advance_voice_generation
            # Validate exact original reviewed owner before a generation
            # can fence previous work; a stale scope/receiver cannot do so.
            epoch=header["authority_epoch"];scope_key=self.key(header,g)
            f=native_factory(self.owner)
            actual=f.scope_observation(MAX_FRAME_AGE_NS,allow_pending=True) if f is not None else None
            receipt=f.receipt_for(actual[0]) if actual is not None else None
            if (C3_VOICE_GENERATION_CAPABILITY not in self.owner.capabilities
                    or header["owner_generation"]!=self.selection.generation or header["clock_ref"]!=self.selection.clock_ref
                    or g["configuration"]!=self.receiver.configuration or header["provider_name"]!=NAME
                    or self.scope_epoch is not None and (epoch<self.scope_epoch or epoch==self.scope_epoch and scope_key!=self.scope_key)
                    or receipt is None or receipt.target_signature!=g.get("target_signature")
                    or self.owner.mode!="drive" or self.owner.consent is not True
                    or not advance_voice_generation(self,g.get("c3_voice_generation"))):
                return unavailable("c3ReserveVoiceScope")
        if is_direct_trial(self.selection.c_trial):
            grants={tuple(row) for row in g["allowed"]}
            c3=is_c3_trial(self.selection.c_trial)
            permitted={("A",None)}
            if direct_trial_source_allowed(self.selection.c_trial,header["source"]):
                permitted.add(("C","new"))
                if c3:permitted.update({("C","continue"),("C","revise")})
            if (not multi or g["screen"]!="selected-display" or g["input"]!="selected-display"
                    or not g.get("target_signature") or g["dsh_configuration"] is not None
                    or not {("A",None)}<=grants<=permitted
                    or is_chain_trial(self.selection.c_trial) and any(r=="C" for r,_ in grants)
                       and (C3_POINTER_CAPABILITY if c3 else C2_FOCUS_CAPABILITY) not in self.owner.capabilities):
                return unavailable("c3ReserveCapability")
            if not c3:
                if ("prior_c" in g or any(t["alias"]!="new" or t["allowed"]!=[["C","new"]] for t in header["targets"])):
                    return unavailable("c3ReserveMalformed")
            else:
                if any((t["alias"]=="new" and t["allowed"]!=[["C","new"]])
                       or (t["alias"]!="new" and (t["alias"]!="t1" or not {tuple(a) for a in t["allowed"]}<=
                           {("C","continue"),("C","revise")})) for t in header["targets"]):return unavailable("c3ReserveMalformed")
                previous=self._c2_last_transfer
                if "c3_resume_suspended" in g:
                    suspended_resume=select_resume(self,header)
                    if suspended_resume is None or self._c3_new_goal is not None:return unavailable("c3ReserveRetainedMismatch")
                    previous=suspended_resume.old
                # The Host may have bound a final while previous execution was
                # changing. This manifest authorizes a *model decision*, not
                # physical input. Ordinary A and new-intent understanding
                # must not depend on a prior goal's visual/retirement status.
                # Special retained retries/resumptions still require the exact
                # immutable prior and token; stale retries cannot run a model.
                fresh="c3_reobserve_new" in g
                special=fresh or "c3_resume_suspended" in g
                slot=self._c3_new_goal
                if fresh and (slot is None or not slot.matches_fresh(header)):
                    return unavailable("c3ReserveRetainedMismatch")
                if not fresh and any(t["alias"]=="t1" for t in header["targets"])!=("prior_c" in g):
                    return unavailable("c3ReserveMalformed")
                if "prior_c" in g:
                    from dataclasses import asdict
                    matched=False
                    if previous is not None:
                        old,ref,job,seed=previous;goal=getattr(seed,"_c3_goal",None)
                        matched=(asdict(ref)==g["prior_c"] and seed.binding.authority_epoch==header["authority_epoch"]
                            and seed._owner is self.owner and goal is not None and goal.selection is self.selection
                            and self.owner._kouwen_c_native.get((ref.profile_ref,ref.task_id))==ref)
                    if not matched:
                        if special:return unavailable("c3ReserveRetainedMismatch")
                        if self.metrics is not None:self.metrics.count("native","c3ReservePriorObservationStale")
                    elif fresh:
                        states=("completed","stopped","interrupted","paused") if slot.parked_for_new else ("completed","stopped","interrupted")
                        if goal.state not in states:return unavailable("c3ReserveRetainedMismatch")
                    elif getattr(goal,"state",None) not in ("running","paused","handoff"):
                        if self.metrics is not None:self.metrics.count("native","c3ReservePriorObservationTerminal")
        # Native session's actual no-device capability is fixed at the
        # original authenticated startup. Never downgrade a selected screen
        # or use a no-screen parent request on a real capture owner.
        if ((g["screen"]=="none")!=self.owner._direct_no_screen
                or self.owner._direct_no_screen and (header["want_frame"] or g["input"]!="none" or any(r[0]=="C" for r in g["allowed"]))):return unavailable("c3ReserveScope")
        if (g["configuration"]!=self.receiver.configuration or header["owner_generation"]!=self.selection.generation
                or header["clock_ref"]!=self.selection.clock_ref):return unavailable("c3ReserveScope")
        epoch=header["authority_epoch"];key=self.key(header,g)
        if self.scope_epoch is not None and (epoch<self.scope_epoch or epoch==self.scope_epoch and key!=self.scope_key):return unavailable("c3ReserveScope")
        # This exact parent-authenticated grant replaces an older epoch only
        # after the previous task is retired. No implicit transfer/grant.
        if self.executing is not None and (epoch!=self.scope_epoch or key!=self.scope_key):return unavailable("c3ReserveScope")
        if any(row[0]=="C" for row in g["allowed"]):
            try:
                from .direct_c_scheduler import DirectCScheduler
                if self.scheduler is None:self.scheduler=DirectCScheduler(self.owner)
            except (ImportError,ValueError,TypeError):return unavailable("c3ReserveScope")
        frame=None
        if header["want_frame"]:
            f=native_factory(self.owner)
            frame=f.latest_fresh(MAX_FRAME_AGE_NS) if f is not None else None
            if frame is None:return unavailable("c3ReserveFrame")
            receipt=f.receipt_for(f.latest_frame)
            if receipt is None or receipt.target_signature!=g.get("target_signature"):return unavailable("c3ReserveFrame")
            if is_direct_trial(self.selection.c_trial):
                from .verified_readback import native_clock_required
                if (receipt.source_kind!="x11_sync" or not native_clock_required(self.owner)
                        or self.owner.platform!="linux" or self.owner.mode!="drive"
                        or self.owner.consent is not True):return unavailable("c3ReserveScope")
        if (epoch,key)!=(self.scope_epoch,self.scope_key):
            self.c1_verified_scroll=None
            for entry in tuple(self._c3_suspended):
                retired=entry.close(shutdown=True)
                if retired is not None:asyncio.create_task(retired)
            self._c3_suspended.clear()
        self.scope_epoch,self.scope_key=epoch,key
        if is_c3_trial(self.selection.c_trial) and self._c3_intent_generation is None:
            gen=g.get("c3_intent_generation")
            if type(gen) is int and 0<gen<2**63:
                self._c3_intent_generation=gen;self._c3_intent_utterance=header["utterance_id"]
        intent_release=None
        if "c3_intent_plan" in g:
            from .c3_intent_readiness import retained_plan_ready
            ready,intent_release=retained_plan_ready(self,header,frame)
            if not ready:return unavailable("c3ReserveIntentPhysicalPending")
        p=DirectPermit(self,header,frame);p._c3_resume_suspended=suspended_resume;p._c3_intent_release=intent_release;self.pending=p
        try:
            if not p.request_current():raise ValueError("direct scope not current")
            p.provider=reserve_direct_first(self.owner.cfg,self.receiver,owner_current=p.provider_current)
            if p.provider is None:raise ValueError("direct configured provider unavailable")
            p.provider._kouwen_timing=self.metrics
            p.provider._kouwen_c3_coordinate_frame=is_c3_trial(self.selection.c_trial)
            def current(h,b):return h==p.header and p.request_current() and (b is None or all(getattr(b,k)==h[k] for k in FIELDS))
            cap=int(self.owner.cfg.max_tokens)
            coordinate_contract=self.owner.cfg.coordinate_space
            if not 1<=cap<=16384:raise ValueError("invalid direct token cap")
            def make(b,context,stop,consume,on_route,on_text):
                p.binding=b;p.minimal_context=context
                targets=bind_targets(header,b,context) if multi else None
                if frame is not None:
                    f=native_factory(self.owner)
                    from .answer_overlay import offered
                    p.lease=f.lease(b,lambda:p.authority(b),max_age_ns=MAX_FRAME_AGE_NS,
                        allow_c3_presentation=(multi and is_c3_trial(self.selection.c_trial)
                            and direct_trial_source_allowed(self.selection.c_trial,header["source"])
                            and g["screen"]=="selected-display" and g["input"]=="selected-display"
                            and offered(self.owner)),
                        allow_scroll_target=(is_scroll_trial(self.selection.c_trial) and multi
                            and scroll_trial_source_allowed(self.selection.c_trial,header["source"]) and {tuple(row) for row in g["allowed"]}=={("A",None),("C","new")}),
                        allow_c2_target=(is_c2_trial(self.selection.c_trial) and multi
                            and direct_trial_source_allowed(self.selection.c_trial,header["source"])
                            and {tuple(row) for row in g["allowed"]}=={("A",None),("C","new")}),
                        allow_c3_target=(is_c3_trial(self.selection.c_trial) and multi
                            and direct_trial_source_allowed(self.selection.c_trial,header["source"])
                            and any(r[0]=="C" for r in g["allowed"])))
                    if p.lease is None:raise ValueError("actual current native frame lease unavailable")
                verbs=frozenset()
                if any(row[0]=="C" for row in g["allowed"]):
                    if self.scheduler is None:raise ValueError("original C scheduler unavailable")
                    verbs=self.scheduler.first_verbs(p)
                    if type(verbs) is not frozenset or not verbs or not verbs<=FIRST_VERBS:raise ValueError("original C verbs unavailable")
                def owner_current(bound,provider,session,brain,space,max_tokens,actual_verbs):
                    return (bound==b and provider is p.provider and session is self.owner and brain is None
                        and max_tokens==cap and space==coordinate_contract==self.owner.cfg.coordinate_space
                        and actual_verbs==verbs and p.request_current())
                prior_scroll=None
                fact=self.c1_verified_scroll
                if (not is_c3_trial(self.selection.c_trial) and direct_trial_source_allowed(self.selection.c_trial,header["source"]) and verbs==(frozenset({"click","scroll"}) if is_c2_trial(self.selection.c_trial) else frozenset({"scroll"}))
                        and header["context_allowed"] is True and b.frame_identity is not None
                        and fact is not None and fact[:3]==(self.scope_epoch,self.scope_key,b.frame_identity.epoch)):
                    prior_scroll=fact[3]
                resumed=None;continuation_goal=None
                if is_c3_trial(self.selection.c_trial) and b.source=="voice" and targets is not None and targets.target("t1") is not None:
                    # The model selects continue versus revise/new/A from the
                    # complete final. Exact old goal is context, not a local
                    # keyword test, and is bound to the actual prior.
                    from dataclasses import asdict
                    old=suspended_resume.old if suspended_resume is not None else self._c2_last_transfer
                    goal=old[3]._c3_goal if old is not None and asdict(old[1])==g.get("prior_c") else None
                    if goal is not None:
                        if ("C","continue") in targets.target("t1").allowed:continuation_goal=goal.goal_text
                        if suspended_resume is not None and goal.state=="paused":resumed=goal.goal_text
                if suspended_resume is not None and (resumed is None or not suspended_resume.header_matches(header)):
                    raise ValueError("exact suspended-goal target required")
                # Same-task cooperative reobserve: the exact retained Host
                # final still seals local utterance identity, while the old
                # *model selected* target/relationship/goal is already known.
                # Only use it when the original actual handoff reports ready
                # and matches the single retained target and exact raw hash.
                revision_goal=None;revision_relation=None
                if (is_c3_trial(self.selection.c_trial) and targets is not None and len(targets.targets)==1
                        and targets.targets[0].alias=="t1" and suspended_resume is None):
                    from dataclasses import asdict
                    from .active_c_handoff import handoffs
                    t=targets.targets[0];hs=handoffs(self.owner).get((b.profile_ref,t.task_id))
                    previous=hs.latest_update if hs is not None else None
                    if (hs is not None and hs.cooperative and hs.phase=="ready" and previous is not None
                            and g.get("prior_c")==asdict(hs.prior) and b.request_id not in hs.retired_requests
                            and ("C",previous.relation) in t.allowed
                            and previous.matches(b,previous.relation,execution=t) and previous.goal):
                        revision_goal,revision_relation=previous.goal,previous.relation
                return FirstDecisionAttempt(b,p.provider,session=self.owner,verbs=verbs,frame_lease=p.lease,
                    reserve_once=consume,authority=p.authority,owner_current=owner_current,now_ns=time.monotonic_ns,
                    stop=stop,max_tokens=cap,minimal_context=context,context_allowed=header["context_allowed"],
                    on_route=on_route,on_text=on_text,target_set=targets,c_trial=self.selection.c_trial,
                    prior_verified_scroll=prior_scroll,allow_new_transition=g.get("c3_new_goal") is True,
                    retained_goal=b.final_text if "c3_intent_plan" in g else self._c3_new_goal.goal if g.get("c3_reobserve_new") and self._c3_new_goal is not None else revision_goal if revision_goal is not None else resumed,
                    retained_goal_relation=g.get("c3_intent_plan",revision_relation or ("continue" if resumed is not None else "new")),continuation_goal=continuation_goal,
                    intent_plan="c3_intent_plan" in g,historical_context=g.get("c3_previous_context",""))
            return OwnerReservation(p.provider,self.owner,frame,cap,header["context_allowed"],current,p.authority,make,p.finish,p.accept_authority,p.bind_transfer)
        except Exception:
            p.retire("not_admitted");return unavailable("c3ReserveProvider")
    async def accept_c(self,result,claim,barrier):
        p=self.pending
        if p is None or p.provider is not result.provider or p.accepted is None or not p.request_current():return False
        try:
            from .direct_c_scheduler import DirectCScheduler
            if self.scheduler is None:self.scheduler=DirectCScheduler(self.owner)
            return await self.scheduler.accept(result,claim,barrier,permit=p)
        except Exception:return False
    def bind(self):
        lane=FirstOwnerIPC(session=self.owner,generation=self.selection.generation,clock_ref=self.selection.clock_ref,
            now_ns=time.monotonic_ns,channel_current=self.channel_current,prepare=self.prepare,emit=lambda _:None,
            accept_c=self.accept_c,multi_target=True,cancel_transferred=self.cancel_transferred,pending_frame_wait=self.pending_frame_wait,
            supersede_unsent=self.supersede_unsent,fence_new_intent=self.fence_new_intent)
        return self.owner.bind_first_ipc(lane,native_wire=True)
    def cancel_transferred(self,value):
        # Original claimed Stop and claim-ack-gap Stop are the same exact
        # request. Current grant/capture may be lost; local veto still applies
        # only to the identical actual owner, job, seed and execution ref.
        p=self.executing;o=self.owner
        if o.owner is not True or o.ws is not self.ws:return None
        if value.get("op")=="pause":
            from .c3_voice_control import begin_pause
            return begin_pause(self,value)
        if value.get("op")!="cancel":return None
        def matches(ref,job,seed):
            return (o.current==ref.native_task_id and o.job is job and not job.done()
                    and getattr(o,"_kouwen_active_c_job",None) is job
                    and getattr(o,"_kouwen_active_c_seed",None) is seed
                    and seed._owner is o and seed._native_id==ref.native_task_id
                    and ref.matches(seed.execution,ref.native_task_id)
                    and getattr(o,"_kouwen_c_native",{}).get((ref.profile_ref,ref.task_id))==ref)
        try:
            if is_c3_trial(self.selection.c_trial):
                from .active_c_handoff import handoffs,cancel_cooperative_candidate
                for h in tuple(handoffs(o).values()):
                    if h.cooperative and cancel_cooperative_candidate(o,h,value):
                        async def no_input():return None
                        return no_input()
                for entry in tuple(self._c3_suspended):
                    proof=getattr(entry.seed,"_kouwen_exact_cancel",None)
                    if (type(proof) is tuple and len(proof)==3 and dict(proof[0])==value
                            and proof[1]==entry.ref and proof[2] is entry.old[2]):
                        return entry.close()
            if is_c3_trial(self.selection.c_trial) and self._c2_last_transfer is not None:
                _,pref,pjob,ps=self._c2_last_transfer
                proof=getattr(ps,"_kouwen_exact_cancel",None);pause=getattr(ps,"_c3_user_pause",None)
                if (pause is not None and type(proof) is tuple and len(proof)==3 and dict(proof[0])==value
                        and proof[1]==pref and proof[2] is pjob):
                    h=handoffs(o).get((pref.profile_ref,pref.task_id))
                    if h is not None and h.cooperative:cancel_cooperative_candidate(o,h)
                    stopped=pause.end()
                    if stopped is not None:return stopped
            slot=self._c3_new_goal
            if slot is not None and slot.cancel_witness==value:
                slot.cancel()
                async def no_input():return None
                return no_input()
            if p is not None and p.phase=="transferred" and p._transfer_stop is not None:
                expected,ref,job,seed=p._transfer_stop
                if (value==expected and p.native_ref==ref and seed.binding is p.binding and matches(ref,job,seed)):
                    p.retire("exact transferred request Stop")
                    seed.cancel()  # synchronous parser/gate/last-post veto
                    async def release():
                        if matches(ref,job,seed):await o.stop_task(ref.native_task_id)
                    return release()
            # A paused C3 goal has no executing permit. The exact original
            # transferred cancel witness still names only its queued revision.
            if is_c3_trial(self.selection.c_trial) and self._c2_last_transfer is not None:
                old,ref,job,seed=self._c2_last_transfer
                proof=getattr(seed,"_kouwen_exact_cancel",None)
                if (type(proof) is tuple and len(proof)==3 and dict(proof[0])==value
                        and proof[1]==ref and proof[2] is job):
                    stopped=self.stop_paused_goal(ref.native_task_id)
                    if stopped is not None:return stopped
            # During actual retained handoff the old plan/provider may have
            # ended already. Cancel only a surviving original handoff whose
            # seed still carries the identical original claim-cancel
            # witness and prior ref. A later reserved/scheduled revision
            # replaces _kouwen_c_native; old packets then cannot match.
            from .native_handoff_wire import stop_exact_handoff
            for h in tuple(getattr(o,"_kouwen_c_handoffs",{}).values()):
                seed=h.seed;proof=getattr(seed,"_kouwen_exact_cancel",None)
                if (type(proof) is not tuple or len(proof)!=3 or dict(proof[0])!=value
                        or h.prior!=proof[1] or h.job is not proof[2]
                        or seed._owner is not o or seed._native_id!=h.prior.native_task_id
                        or not h.prior.matches(seed.execution,seed._native_id)
                        or getattr(o,"_kouwen_c_native",{}).get((h.prior.profile_ref,h.prior.task_id))!=h.prior):
                    continue
                if not stop_exact_handoff(o,h):return None
                ref,job=h.prior,h.job
                async def retire_retained():
                    if matches(ref,job,seed):await o.stop_task(ref.native_task_id)
                return retire_retained()
        except Exception:return None
        return None

    def stop_paused_goal(self,native_id=None):
        try:
            if not is_c3_trial(self.selection.c_trial) or self._c2_last_transfer is None:return None
            old,ref,job,seed=self._c2_last_transfer;o=self.owner
            if (native_id is not None and ref.native_task_id!=native_id
                    or old.runtime is not self or old.phase!="retired" or old.native_ref!=ref
                    or seed._owner is not o or seed._native_id!=ref.native_task_id
                    or not ref.matches(seed.execution,ref.native_task_id) or not job.done()
                    or o._kouwen_c_native.get((ref.profile_ref,ref.task_id))!=ref
                    or not callable(seed._c3_paused_stop)):return None
            return seed._c3_paused_stop()
        except Exception:return None
    def retire_executing(self,native_id=None):
        p=self.executing
        if p is None or p.native_ref is None:return None
        actual=p.native_ref.native_task_id
        if native_id is not None and native_id!=actual:return None
        if self.owner.current!=actual:return None
        p.retire("exact native C Stop")
        return actual
    def stop(self):
        # A real owner-wide Stop/revoke retires a queued goal as well; it
        # cannot silently resume later when this owner closes.
        if self._c3_new_goal is not None:self._c3_new_goal.cancel()
        for entry in tuple(self._c3_suspended):
            ended=entry.close(shutdown=True)
            if ended is not None:
                try:asyncio.create_task(ended)
                except RuntimeError:ended.close()
        self._c3_suspended.clear()
        paused=self.stop_paused_goal()
        if paused is not None:
            try:asyncio.create_task(paused)
            except RuntimeError:paused.close()
        self.c1_verified_scroll=None
        self._clear_speech_hold()
        self.cancel_connection_warm()
        for p in (self.pending,self.executing):
            if p is not None:p.retire("owner Stop")
    def close(self):
        self.closed=True;self.stop()
