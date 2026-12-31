"""Private prepared-first adapter for the existing authenticated SessionBrain.

No new scheduler, provider, capture, grant, wire event or raw actuator.
The owner gives an already-claimed completed C Decision and its exact,
consumed FrameLease. The original parser, SafetyGate, acting/input lock,
WireSink and native command-result protocol remain in use.
"""
from __future__ import annotations
from threading import Event
from dataclasses import dataclass
import asyncio
from freefall.commands import Command, LineParser
from freefall.types import Frame
from math import isfinite
from .c3_display_mark import MARK_VERBS,available_verbs

FIRST_VERBS = frozenset(("click","double","drag","open","scroll","press","type"))

def finite(t):
    try:
        return type(t) in (int,float) and isfinite(t) and t >= 0
    except OverflowError:
        return False

def admissible_seed_request(owner,binding,lease,*,commit=False):
    """Local one-use window; prune ONLY truly expired same-clock entries.

    Global Host reserve_once still owns unique request IDs: no evicting a
    still-actionable request and never comparing incompatible clock domains.
    Bound live entries supplement the Host ledger, not a lifetime task cap.
    """
    try:
        now=lease._now()  # existing trusted owner/lease monotonic clock
        ident=binding.frame_identity
        if (lease.binding!=binding or ident is None or lease._clock!=ident.clock_ref
                or type(now) is not int or not 0<=now<binding.deadline_ns
                or lease.original_for_owner() is None):
            return False
        clock=ident.clock_ref
        clock_old=getattr(owner,"_kouwen_seed_clock_ref",None)
        if clock_old is not None and clock_old!=clock:return False
        last=getattr(owner,"_kouwen_seed_last_now",None)
        if last is not None and (type(last) is not int or now<last):return False
        owner._kouwen_seed_last_now=now
        requests=getattr(owner,"_kouwen_seed_requests",None)
        if requests is None:
            requests=owner._kouwen_seed_requests={}
            owner._kouwen_seed_clock_ref=clock
        if type(requests) is not dict:return False  # no hot-reset of old ledger
        for req,deadline in tuple(requests.items()):
            if type(deadline) is not int:return False
            if deadline<=now:requests.pop(req)
        if binding.request_id in requests or len(requests)>=4096:return False
        if commit:requests[binding.request_id]=binding.deadline_ns
        return True
    except Exception:return False

@dataclass(frozen=True,slots=True,repr=False)
class PostedAction:
    cmd_id:str
    verb:str
    line:str
    frame:object
    identity:object


class SessionSeed:
    """Trusted owner-only object, not a JSON payload or permission grant.

    task_current(binding,owner,native_id): current Host task/rev/grants.
    scope_current(binding,cmd,frame,owner,native_id): actual current target,
    scope and native input lease, for the *parsed* command.
    observation_current(binding,frame,owner,native_id): current capture/recipient
    authorization, true native observation & clock mapping (after action).
    identity_for(frame,owner): retained actual native FrameIdentity, never model.
    effect_current(binding,cmd_id,frame,identity,p): independently verified effect
    on that exact frame, in addition to the original whole-task verifier p.
    None of these callbacks comes from a model, renderer or wire command.
    """
    def __init__(self, claim, lease, *, provider, space, task_current, scope_current,
                 observation_current, identity_for, effect_current):
        from .frame_lease import FrameLease
        from .unified_route import Binding, ClaimedDecision, Decision
        from .c_execution import c_coordinates
        coords=c_coordinates(claim)
        if coords is None or type(lease) is not FrameLease or type(coords[0]) is not Decision:
            raise ValueError("completed owner claim and consumed frame lease required")
        d,request,self.execution=coords
        if (d.route!="C" or d.disposition!="ready" or type(d.binding) is not Binding
                or d.binding.frame_identity is None or lease.binding!=d.binding
                or getattr(provider,"name",None)!=d.binding.provider_name
                or getattr(provider,"strict_action_stream",False) is not True
                or type(d.proposal) is not str or not d.proposal or "\n" in d.proposal
                or "\r" in d.proposal or any(ord(c)<32 or c in "\u2028\u2029" for c in d.proposal)
                or d.proposal.strip()!=d.proposal or len(d.proposal.encode("utf-8"))>2048
                or d.relation not in ("new","continue","revise")
                or not all(callable(f) for f in (task_current,scope_current,observation_current,
                                                 identity_for,effect_current))):
            raise ValueError("invalid prepared C decision")
        frame=lease.original_for_owner()
        if type(frame) is not Frame:
            raise ValueError("owner's original retained frame unavailable")
        parser=LineParser(width=frame.width,height=frame.height,space=space)
        parts=parser.feed(d.proposal+"\n")+parser.flush()
        if (len(parts)!=1 or not isinstance(parts[0],Command) or parts[0].as_written!=d.proposal
                or parts[0].verb not in FIRST_VERBS and not
                   (parts[0].verb in ({"move"}|MARK_VERBS) and getattr(lease,"_c3_factory",None) is not None)
                or "el" in parts[0].args):
            raise ValueError("one complete original coordinate/action line required")
        self.binding,self.lease,self.space,self.provider=d.binding,lease,space,provider
        self.frame,self.line,self.command=frame,d.proposal,parts[0]
        self.decision_goal=d.goal
        self.task_current,self.scope_current=task_current,scope_current
        self.observation_current,self.identity_for,self.effect_current=observation_current,identity_for,effect_current
        self._brain=self._owner=self._native_id=None
        self._cancelled=Event()
        self._entered=self._offered=self._sent=self._first_active=False
        self._ack=self._ack_t=self._verify_frame=self._proof=None
        self._action=None
        self._effect_pin=None # one active historical action pair, never an input frame/lease
        self._c2=False;self._c2_plan=None;self._c2_action_cmd=None;self._c2_action_key=None
        self._c2_focus=None;self._c2_candidate_focus=None
        self._c3_document_focus=None
        self._c3_goal=None # selected C3 or dormant explicit fixture only
        self._c3_paused_stop=None
        self._c3_progress_memory=None;self._c3_progress_turn=None
        self._c3_noninput=None
        self._c3_noninput_turn_count=0;self._c3_noninput_streak=0;self._c3_plan_rejected=0
        from .action_ledger import ActionLedger
        self.action_ledger=ActionLedger(self)

    def cancel(self):
        self._cancelled.set()
        if self._c3_progress_memory is not None:self._c3_progress_memory.retire()
        self._c3_progress_turn=None;self._c3_noninput=None
        clear=getattr(self,"_c3_continuation_unpin",None)
        if callable(clear):clear()
        if self._c3_goal is not None:self._c3_goal.stop_local()
        self._effect_pin=None;self._c2_plan=None;self._c2_focus=None;self._c2_candidate_focus=None
        self._c3_document_focus=None
        detail=getattr(self,"_kouwen_native_detail_slot",None)
        if detail is not None:detail.retire()
        self.lease.cancel()

    def install(self, brain, owner, native_id):
        from freefall.server.dispatch import SessionBrain, WireSink, WireGate
        from .c_scheduler import NativeCTaskRef
        reservation=getattr(owner,"_kouwen_c_reservation",None)
        mapped=type(reservation) is NativeCTaskRef and reservation.matches(self.execution,native_id)
        if (self._brain is not None or self._cancelled.is_set()
                or not isinstance(brain,SessionBrain) or not isinstance(brain.executor,WireSink)
                or not isinstance(brain.gate,WireGate) or brain.executor.s is not owner
                or owner.owner is not True or owner.local or owner.mode!="drive"
                or owner.capture_mode!="screen" or owner.stopping or owner.closing or owner.guard_tripped()
                or type(native_id) is not int or owner.current!=native_id
                or native_id not in owner.user_tasks or brain.ring is not owner.ring
                or brain.cfg.dry_run or brain.cfg.guide or brain.executor.scripted
                or owner.planning not in (None,brain)
                or brain.space!=self.space or brain.provider is not self.provider
                or brain.provider.name!=self.binding.provider_name
                or owner.tasks.get(native_id) is None
                or (owner.tasks.get(native_id).title!=self.binding.final_text and not mapped)
                or getattr(brain,"_kouwen_session_seed",None) is not None):
            raise ValueError("existing authentic native owner/Brain/task/gate required")
        if not admissible_seed_request(owner,self.binding,self.lease,commit=True):
            raise ValueError("prepared request expired, replayed, or active owner ledger full")
        if self.task_current(self.binding,owner,native_id) is not True:
            raise ValueError("owner task authority unavailable")
        self._brain,self._owner,self._native_id=brain,owner,native_id
        brain._kouwen_session_seed=self
        brain.gate._kouwen_scope_admit=self.gate_scope
        if self.c3_window_keyboard_profile():
            brain.gate._kouwen_c3_window_keyboard_target=self.c3_window_keyboard_target
            brain.gate._kouwen_c3_keyboard_metadata=self.await_keyboard_metadata
            brain.gate._kouwen_c3_keyboard_verdict=self.note_keyboard_gate
        else:
            if self._c2:brain.gate._kouwen_c2_navigation_target=self.c2_navigation_target
            if self._c3_goal is not None and self._c3_goal.selection is not None:
                brain.gate._kouwen_c3_document_target=self.c3_document_target
                brain.gate._kouwen_c3_editable_target=self.c3_editable_target

    def plan_request(self, owner, task):
        """Only the original Session.plan may use the verified Host final.

        The native title is retained/redacted history; it is never reinterpreted
        as a new followup instruction or authority.
        """
        if (owner is not self._owner or task.id!=self._native_id
                or owner.planning is not self._brain or owner.current!=task.id
                or self._cancelled.is_set() or owner.stopping or owner.closing
                or self.task_current(self.binding,owner,task.id) is not True):
            raise ValueError("prepared native task mapping retired")
        return self.binding.final_text

    def _task_current(self):
        b,s,n=self._brain,self._owner,self._native_id
        try:
            return (not self._cancelled.is_set() and b is not None and s.owner is True
                and not s.local and s.mode=="drive" and s.capture_mode=="screen"
                and s.planning is b and s.current==n and n in s.user_tasks
                and b.ring is s.ring and b.executor.s is s and b.task==self.binding.final_text
                and not b._stopping() and not s.stopping and not s.closing and not s.guard_tripped()
                and s.ring.newest() is not None and s.frame_hold(s.ring.newest()) is None
                and self.task_current(self.binding,s,n) is True
                and not self._cancelled.is_set()
                and s.owner is True and s.planning is b and s.current==n
                and n in s.user_tasks and s.mode=="drive" and not s.stopping
                and not s.closing and not b._stopping() and not s.guard_tripped())
        except Exception:
            return False

    def _first_frame(self):
        if not self._task_current():
            return None
        f=self.lease.original_for_owner()
        return f if f is self.frame and self._owner.frame_hold(f) is None else None

    def enter(self, brain):
        if self._entered or brain is not self._brain:
            return None
        self._entered=True
        f=self._first_frame()
        self._first_active=f is not None
        return f

    async def stream(self):
        # A complete route line already exists. No provider/timing replacement.
        if not self._first_active or self._offered or self._first_frame() is None:
            return
        self._offered=True
        yield self.line+"\n"

    def end_first_turn(self):
        self._first_active=False

    def gate_scope(self, cmd, frame):
        """Per-instance original gate hook, never an answer or permission flag."""
        b,s=self._brain,self._owner
        def decline(label):
            if self.c3_pointer_profile():self._c2_count("native",label)
            return False
        try:
            # Original release cleanup must not be trapped by a revoked lease.
            if b._releasing and cmd.verb=="release":return True
            if not self._task_current():return decline("c3GateScopeTaskUnavailable")
            if s.frame_hold(frame) is not None:return decline("c3GateScopeFrameHeld")
            if self._first_active:
                if not self._offered:return decline("c3GateScopeFirstUnoffered")
                if frame is not self._first_frame():return decline("c3GateScopeFirstFrameUnavailable")
                if (cmd.as_written!=self.command.as_written or cmd.verb!=self.command.verb
                        or any(cmd.args.get(k)!=v for k,v in self.command.args.items())):return decline("c3GateScopeFirstCommandMismatch")
            elif not self._checked_next(frame):return decline("c3GateScopeContinuationUnavailable")
            if self.scope_current(self.binding,cmd,frame,s,self._native_id) is not True:return decline("c3GateScopeNativeRejected")
            return self._task_current() or decline("c3GateScopeTaskUnavailable")
        except Exception:return decline("c3GateScopeException")

    def pending_effect(self):
        # The existing ledger is the authority; never plan again from an
        # observation preceding an unverified physical input.
        return not self.action_ledger.ready

    def _remember_action(self,cmd,frame,item,identity):
        self._action=PostedAction(item["cmd_id"],cmd.verb,cmd.as_written,frame,identity)
        self._ack=self._ack_t=self._verify_frame=None

    def _c2_focus_for(self,frame,cmd=None):
        """Exact original native focus evidence, never a UI/model assertion."""
        try:
            from .native_frame_factory import native_factory
            from .chained_trial import C2_FOCUS_CAPABILITY
            o=self._owner;f=native_factory(o)
            if (not self._c2 or f is None or C2_FOCUS_CAPABILITY not in o.capabilities
                    or not self._task_current()):return None
            if self._c2_focus is None and not self.c3_pointer_profile():return None
            from .c2_quiescence import held_issue
            if held_issue(o) is not None:return None
            latest=f.latest_fresh(self.lease._age)
            source=f.focus_for(frame);actual=f.focus_for(f.latest_frame)
            if (latest is None or source is None or actual is None or not source.same_field(actual)
                    or (cmd is not None and cmd.verb=="press" and not source.navigation)):
                return None
            # The actual editable field may first appear one frame AFTER the
            # original native click's first mechanical observation. Do not
            # trap a valid later same-field proof or weaken C2 legacy.
            if (self._c2_focus is None and self.c3_pointer_profile() and self.action_ledger.ready
                    and self._c3_document_after_click(source)):
                self._c2_focus=source
            return source if source.same_field(self._c2_focus) else None
        except Exception:return None

    def _c3_document_after_click(self,focus):
        try:
            cmd=self._c2_action_cmd
            if (cmd is None or cmd.verb!="click" or cmd.args["button"]!="left" or cmd.args["count"]!=1
                    or self._action is None or self._proof is None or self._proof.command_id!=self._action.cmd_id
                    or self._proof.ack_clock is None or focus.observed_mono_ns<self._proof.ack_clock.mono_ns
                    or focus.frame_seq<self._proof.identity.frame_seq):return False
            x,y=self._action.identity.mapping.to_region(cmd.args["x"],cmd.args["y"])
            l,t,w,h=focus.rect
            return l<=x<l+w and t<=y<t+h
        except Exception:return False

    def _c3_document_for(self,frame,cmd=None):
        from .native_frame_factory import native_factory
        from .native_document_focus import C3_DOCUMENT_CAPABILITY,NativeDocumentFocus
        from .c2_quiescence import held_issue
        try:
            o=self._owner;f=native_factory(o)
            if (not self.c3_pointer_profile() or not self._task_current()
                    or C3_DOCUMENT_CAPABILITY not in o.capabilities or f is None
                    or held_issue(o) is not None or not self.action_ledger.ready
                    or cmd is not None and (cmd.verb not in ("type","press")
                        or cmd.verb=="press" and cmd.as_written!="press return")):return None
            current=f.latest_fresh(self.lease._age);source=f.document_focus_for(frame);latest=f.document_focus_for(f.latest_frame)
            if current is None or type(source) is not NativeDocumentFocus or not source.same_field(latest):return None
            anchor=self._c3_document_focus
            # A positive native AT-SPI field may arrive a frame after the
            # first mechanical click observation. Bind only the exact last
            # settled single-left click inside this actual attested field.
            if anchor is None and self._c3_document_after_click(source):
                self._c3_document_focus=anchor=source
            return source if source.same_field(anchor) else None
        except Exception:return None

    def scoped_focus_for(self,frame,cmd=None):
        if self.c3_window_keyboard_profile():return None
        document=self._c3_document_for(frame,cmd)
        return document if document is not None else self._c2_focus_for(frame,cmd)

    def c3_document_target(self,cmd,frame):
        # Exact trusted native semantic adapter for original SafetyGate;
        # does not change/apply any model or user permission.
        return ((cmd.verb=="type" or cmd.verb=="press" and cmd.as_written=="press return")
                and self.c2_target_current(frame,cmd) and self._c3_document_for(frame,cmd) is not None)

    def c3_editable_target(self,cmd,frame):
        """Positive native ordinary editable field, not Return or generic focus.
        Preserve all actual original AX facts and security floors.
        """
        from .native_frame_factory import NativeFocusReceipt
        return (self.c3_pointer_profile() and cmd.verb=="type"
                and self.c2_target_current(frame,cmd)
                and type(self._c2_focus_for(frame,cmd)) is NativeFocusReceipt)

    def c2_navigation_target(self,cmd,frame):
        """Adapt *only* a positively proved navigation-field capability.

        The installed original gate still evaluates this normalized role and
        its known screen/target/system/text floors. This is not a made-up AX
        element identifier, generic focus guess, or rule denial override.
        Native owner independently rechecks the exact sidecar before input.
        """
        if (not self._c2 or cmd.verb!="press" or not self.c2_target_current(frame,cmd)):
            return None
        from .native_frame_factory import NativeFocusReceipt
        focus=self.scoped_focus_for(frame,cmd)
        if type(focus) is not NativeFocusReceipt or focus.navigation is not True:return None
        return {"role":"AXSearchField"} # normalized search/address navigation semantic only

    def c3_window_keyboard_profile(self):
        from .native_key_nav import C3_WINDOW_KEYBOARD_CAPABILITY
        return self.c3_pointer_profile() and C3_WINDOW_KEYBOARD_CAPABILITY in self._owner.capabilities

    def c3_window_keyboard_target(self,cmd,frame):
        from .native_key_nav import scope_keyboard_command
        return (self.c3_window_keyboard_profile() and scope_keyboard_command(cmd)
                and self.c2_target_current(frame,cmd))

    def _desktop_key(self,cmd):
        from .native_key_nav import scope_keyboard_command
        return self.c3_window_keyboard_profile() and scope_keyboard_command(cmd)

    async def await_keyboard_metadata(self,cmd):
        # Exact existing <=50ms pairing grace, only on the genuine pending
        # same-scope metadata. The current source and actual latest complete
        # mapping must still pass the original gate and last-post checks.
        if not self._desktop_key(cmd) or not self._task_current():return
        from .native_frame_factory import native_factory
        f=native_factory(self._owner)
        if f is not None and f.pending_scope_observation(self.lease._age) is not None:
            self._c2_count("native","c3KeyMetadataPending")
            ok=await f.await_pending_metadata(self.lease._age)
            self._c2_count("native","c3KeyMetadataReady" if ok else "c3KeyMetadataMiss")

    def note_keyboard_gate(self,cmd,verdict):
        if not self._desktop_key(cmd):return
        # Classify locally, never record dynamic verdict text, typed value,
        # app/title, target or identifiers. Known safety boundaries remain.
        if verdict.action=="allow":label="c3KeyGateAllowed"
        else:
            reason=verdict.reason or ""
            if reason.startswith("current C scope"):label="c3KeyGateScopeDenied"
            elif "focused element is unknown" in reason:label="c3KeyGateUnknownFocus"
            elif "line was recalled, pasted or edited" in reason:label="c3KeyGateUnseenLine"
            elif "permission prompt" in reason or "system" in reason:label="c3KeyGateSystemDenied"
            elif "always asks" in reason or "target is " in reason or "focused element is " in reason:label="c3KeyGateProtectedOrRisk"
            elif "repeated action" in reason:label="c3KeyGateRepeated"
            else:label="c3KeyGateOtherDenied"
        self._c2_count("native",label)

    def note_keyboard_dispatch(self,timing):
        if not self.c3_window_keyboard_profile():return
        if timing.command.split(" ",1)[0] not in ("type","press"):return
        if timing.extra.get("verdict")=="deny":label="c3KeyDispatchDenied"
        elif timing.extra.get("error"):label="c3KeyDispatchError"
        else:label="c3KeyDispatchFinished"
        self._c2_count("native",label)

    def note_keyboard_post(self,cmd,ok):
        if self._desktop_key(cmd):self._c2_count("native","c3KeyPrePostAdmitted" if ok else "c3KeyPrePostRejected")

    def _c3_key_nav_for(self,frame,cmd=None):
        from .native_key_nav import NativeKeyNav
        from .native_frame_factory import native_factory
        from .c2_quiescence import held_issue
        try:
            o=self._owner;f=native_factory(o)
            if (not self.c3_pointer_profile() or f is None or not self._task_current()
                    or held_issue(o) is not None or not self.action_ledger.ready):return None
            p=f.key_nav_for(frame);current=f.latest_fresh(self.lease._age)
            if (current is None or type(p) is not NativeKeyNav or not p.same_focus(f.key_nav_for(f.latest_frame))
                    or cmd is not None and not p.permits(cmd,self.c3_window_keyboard_profile())):return None
            return p
        except Exception:return None

    def c2_continuation_context(self,frame):
        from .native_document_focus import NativeDocumentFocus
        goal=self._c3_goal.prompt_context() if self._c3_goal is not None else ""
        if self.c3_window_keyboard_profile():
            from .native_key_nav import scope_keyboard_prompt
            return goal+scope_keyboard_prompt()
        focus=self.scoped_focus_for(frame)
        if self.c3_pointer_profile():
            from .native_key_nav import C3_KEY_NAV_CAPABILITY,focus_prompt
            if C3_KEY_NAV_CAPABILITY in self._owner.capabilities:goal+=focus_prompt(self._c3_key_nav_for(frame))
        if type(focus) is NativeDocumentFocus:
            return "\nActual native same nonsecure multiline document field attested: short printable type or plain press return for a document newline; no other keys."+goal
        if focus is None:
            if self.c3_pointer_profile():return "\nNo native editable focus attested: no type or Return. Use actual available pointer or reviewed UI navigation only."+goal
            return "\nNo native editable focus attested for this observation: only pointer actions now."+goal
        return ("\nActual native verified editable focus present; navigation Return is "
                +("attested." if focus.navigation else "not attested."))+goal

    def _c2_count(self,lane,label):
        timing=getattr(self.provider,"_kouwen_timing",None)
        if timing is not None:timing.count(lane,label)

    def scoped_action_credit(self):
        from .chained_trial import C2_MAX_ACTIONS
        return (self._c3_goal.permits_new_action() if self._c3_goal is not None
                else sum(not a.cleanup for a in self.action_ledger.actions)<C2_MAX_ACTIONS)

    def open_c3_progress(self,frame):
        # This is only called by the original provider continuation before
        # making its single request. No new model, task, or frame source.
        from .c3_goal_progress import GoalProgressMemory
        if (not self.c3_pointer_profile() or self._c3_progress_turn is not None
                or self._c3_noninput is not None):return None
        if self._c3_progress_memory is None:self._c3_progress_memory=GoalProgressMemory(self)
        memory=self._c3_progress_memory
        turn=memory.open_turn(frame)
        if turn is None:return None
        context=memory.prompt_context(turn,frame)
        if type(context) is not str:
            memory.discard(turn);return None
        self._c3_progress_turn=turn
        from .native_frame_factory import native_factory
        f=native_factory(self._owner)
        if f is not None:
            clear=f.pin_c3_source(self.binding,frame)
            if callable(clear):self._c3_continuation_unpin=clear
        from .visual_grounding import settled_pointer_context
        context+=settled_pointer_context(self,frame)
        if self._c3_plan_rejected:
            context+="\nPrevious proposal was not executable; no input was sent for that proposal. Reobserve the actual screen and choose one valid exact action or read-only goal_check JSON. Do not repeat a stale command."
        return context

    def discard_c3_progress(self):
        turn=self._c3_progress_turn;self._c3_progress_turn=None
        if self._c3_progress_memory is not None:
            self._c3_progress_memory.discard(turn)

    def c3_pointer_profile(self):
        from .chained_trial import C3_POINTER_CAPABILITY,C3_WIRE_CAPABILITY
        return (self._c3_goal is not None and self._c3_goal.selection is not None
                and self._owner is not None and {C3_POINTER_CAPABILITY,C3_WIRE_CAPABILITY}<=self._owner.capabilities
                and getattr(self.lease,"_c3_factory",None) is not None)

    def c3_mark_profile(self):
        return self.c3_pointer_profile() and bool(available_verbs(self._owner.capabilities))

    def scoped_action_key(self,cmd):
        from .chained_trial import c2_command_key,c3_command_key
        selected_c3=self._c3_goal is not None and self._c3_goal.selection is not None
        if selected_c3 and not self.c3_pointer_profile():return None
        return (c3_command_key if selected_c3 else c2_command_key)(cmd)

    def prepare_c2_continuation(self,frame,raw):
        """One complete strict model line after its actual provider exhausted.
        This local witness is not usable on a different observation or line.
        """
        def reject(label):
            self._c2_count("continuation",label)
            return None
        def recover(frame,i,label):
            # Model output rejected before any input post. Only selected C3
            # may turn this into a bounded fresh observation; never replay.
            self._c2_count("continuation",label)
            if not self.c3_pointer_profile() or self._c3_plan_rejected>=3:return None
            from .c3_goal_progress import C3Continuation
            from .c3_noninput import NonInputProposal
            pending=NonInputProposal.capture(self,frame,i,C3Continuation("observe"))
            if pending is None:return None
            self._c3_plan_rejected+=1;self._c3_noninput=pending
            self._c2_count("continuation","c3PlanRecovery")
            return pending
        def recover_current(label):
            # A slow provider may return after its original observation has
            # aged out. Never dispatch the stale proposal; use the actual
            # current retained frame under the same still-settled goal only.
            if not self.c3_pointer_profile() or not self._task_current() or not self.action_ledger.ready:
                return reject(label)
            current=self.continuation_frame(self._brain)
            identity=self._identity(current) if current is not None else None
            if (identity is None or identity.mapping!=self.binding.frame_identity.mapping
                    or not 0<=self.lease._now()-identity.captured_ns<=self.lease._age):return reject(label)
            return recover(current,identity,label)
        try:
            from .chained_trial import parse_c2_line,parse_c3_line,C3_POINTER_VERBS,C2_MAX_ACTIONS
            from .native_frame_factory import native_factory
            if (not self._c2 or self._first_active or self._c2_plan is not None
                    or self._effect_pin is not None or not self._task_current()
                    or not self.action_ledger.ready or self._proof is None
                    or not (self.scoped_action_credit() or self._c3_goal is not None
                            and self._c3_goal.permits_final_read())):
                return reject("c2PlanContextRejected")
            i=self._identity(frame);f=native_factory(self._owner)
            if (i is None or f is None or not self._checked_next(frame,i)
                    or i.mapping!=self.binding.frame_identity.mapping
                    or not 0<=self.lease._now()-i.captured_ns<=self.lease._age):
                memory=self._c3_progress_memory;turn=self._c3_progress_turn
                if self.c3_pointer_profile() and memory is not None and turn is not None and memory._pending is turn:
                    memory.discard(turn);self._c3_progress_turn=None
                    return recover_current("c2SourceRejected")
                return reject("c2SourceRejected")
            c3=self.c3_pointer_profile()
            if self._c3_goal is not None and self._c3_goal.selection is not None and not c3:
                return reject("c2PlanContextRejected")
            if c3:
                from .c3_goal_progress import parse_c3_envelope,C3Continuation
                def parse_action(line,source,space):
                    return parse_c3_line(line,source,space,window_keyboard=self.c3_window_keyboard_profile())
                proposal=parse_c3_envelope(raw,frame,self.space,action_parser=parse_action)
                if proposal is None:
                    # The underlying original Drive grammar also describes a
                    # single line: accept only exact same constrained original
                    # command (not prose, fences, multiple lines or tools).
                    try:plain=parse_action(raw,frame,self.space)
                    except (UnicodeError,ValueError,TypeError):plain=None
                    if plain is not None:
                        proposal=C3Continuation("action",plain.as_written)
                        self._c2_count("continuation","c3PlainActionAccepted")
                turn=self._c3_progress_turn;self._c3_progress_turn=None
                if self._c3_progress_memory is None or turn is None or self._c3_progress_memory._pending is not turn:
                    return reject("c2PlanContextRejected")
                if proposal is None:
                    from .visual_grounding import key_proposal_hint
                    if key_proposal_hint(raw):self._c2_count("continuation","c3KeyProposalLineRejected")
                    from .c3_goal_progress import continuation_rejection_code
                    self._c2_count("continuation",continuation_rejection_code(raw,frame,self.space,action_parser=parse_action))
                    # Consume only the exact current progress turn; a stale
                    # response or missing scope cannot manufacture recovery.
                    if not self._c3_progress_memory.accept(turn,frame,C3Continuation("observe")):
                        return recover_current("c2PlanContextRejected")
                    return recover(frame,i,"c2LineRejected")
                if not self._c3_progress_memory.accept(turn,frame,proposal):
                    return recover_current("c2PlanContextRejected")
                if proposal.kind!="action":
                    from .c3_noninput import NonInputProposal
                    pending=NonInputProposal.capture(self,frame,i,proposal)
                    if pending is None:return reject("c2PlanContextRejected")
                    self._c3_noninput=pending
                    return pending
                if self._c3_goal.final_read_only:
                    self._c3_goal.pause("resource_action_budget")
                    return reject("c2PlanContextRejected")
                cmd=parse_action(proposal.action_line,frame,self.space)
            else:cmd=parse_c2_line(raw,frame,self.space)
            if cmd is None:return recover(frame,i,"c2LineRejected") if c3 else reject("c2LineRejected")
            if c3:
                metrics=getattr(self.provider,"_kouwen_timing",None)
                if metrics is not None:
                    try:metrics.visual_proposal(cmd,i,space=self.space,role="continuation")
                    except Exception:pass
                if cmd.verb in ("type","press"):self._c2_count("continuation","c3KeyProposalParsed")
            if cmd.verb in MARK_VERBS and (not self.c3_mark_profile() or cmd.verb not in available_verbs(self._owner.capabilities) or not self._c3_goal.permits_mark()):
                return reject("c2PlanContextRejected")
            from .native_key_nav import key_nav_command,scope_keyboard_command
            if cmd.verb in (C3_POINTER_VERBS|MARK_VERBS if c3 else ("click","scroll")) or c3 and (key_nav_command(cmd) or self.c3_window_keyboard_profile() and scope_keyboard_command(cmd)):
                witness=(f.create_c3_target_witness(self.binding,frame,cmd,identity=i,max_age_ns=self.lease._age)
                    if c3 else f.create_c2_target_witness(self.binding,frame,(cmd.args["x"],cmd.args["y"]),
                                                   identity=i,max_age_ns=self.lease._age))
                if not callable(witness):
                    if self.c3_window_keyboard_profile() and scope_keyboard_command(cmd):
                        self._c2_count("continuation","c3DesktopKeyboardScopeUnavailable")
                        self._c2_count("continuation","c3KeyProposalScopeRejected")
                    return recover(frame,i,"c2TargetRejected") if c3 else reject("c2TargetRejected")
                if self.c3_window_keyboard_profile() and scope_keyboard_command(cmd):
                    self._c2_count("continuation","c3DesktopKeyboardScopeCurrent")
                focus=None
            else:
                focus=self.scoped_focus_for(frame,cmd)
                if focus is None:
                    if c3:
                        from .chained_trial import C2_FOCUS_CAPABILITY
                        from .native_document_focus import C3_DOCUMENT_CAPABILITY
                        if not {C2_FOCUS_CAPABILITY,C3_DOCUMENT_CAPABILITY}&self._owner.capabilities:
                            reason="c3FocusCapabilityAbsent"
                        elif f.focus_for(frame) is None and f.document_focus_for(frame) is None:
                            reason="c3FocusReceiptMissing"
                        elif not ((f.focus_for(frame) is not None and f.focus_for(frame).same_field(f.focus_for(f.latest_frame)))
                                  or (f.document_focus_for(frame) is not None and f.document_focus_for(frame).same_field(f.document_focus_for(f.latest_frame)))):
                            reason="c3FocusReceiptMismatch"
                        else:reason="c3FocusAnchorMissing"
                        self._c2_count("continuation",reason)
                    return recover(frame,i,"c2FocusUnavailable") if c3 else reject("c2FocusUnavailable")
                witness=None
            self._c2_plan=(frame,i,self.scoped_action_key(cmd),witness,focus)
            if not self.c2_target_current(frame,cmd):
                if c3 and cmd.verb in ("type","press"):self._c2_count("continuation","c3KeyProposalScopeRejected")
                self._c2_plan=None;return recover(frame,i,"c2TargetRejected") if c3 else reject("c2TargetRejected")
            if c3:self._c3_plan_rejected=0
            self._c2_count("continuation","c2PlanAdmitted")
            if c3 and cmd.verb in ("type","press"):
                kind=("Type" if cmd.verb=="type" else "Return" if list(cmd.args.get("keys",()))==["return"] else "Nav")
                self._c2_count("continuation","c3KeyAdmitted"+kind)
            return cmd.as_written
        except Exception:
            self._c2_plan=None;return reject("c2PlanContextRejected")

    def c2_target_current(self,frame,cmd):
        try:
            from .chained_trial import c2_command_allowed,c3_command_allowed
            from .native_frame_factory import native_factory
            c3=self.c3_pointer_profile()
            if self._c3_goal is not None and self._c3_goal.selection is not None and not c3:return False
            if (not self._c2 or not self._task_current()
                    or not (c3_command_allowed(cmd,first=self._first_active,window_keyboard=self.c3_window_keyboard_profile()) if c3 else c2_command_allowed(cmd,first=self._first_active))
                    or not self.action_ledger.ready or self._effect_pin is not None
                    or not (self.c3_mark_profile() and cmd.verb in available_verbs(self._owner.capabilities) and self._c3_goal.permits_mark() if cmd.verb in MARK_VERBS
                            else self.scoped_action_credit())):return False
            if self._first_active:return not self._sent and self.lease.c2_target_current(frame,cmd)
            p=self._c2_plan;f=native_factory(self._owner);i=self._identity(frame)
            if (p is None or p[0] is not frame or p[1]!=i or p[2]!=self.scoped_action_key(cmd)
                    or i is None or f is None or not self._checked_next(frame,i)
                    or not 0<=self.lease._now()-i.captured_ns<=self.lease._age):return False
            latest=f.latest_fresh(self.lease._age)
            if latest is None or i.mapping!=latest.mapping:return False
            if p[3] is not None:return p[3](i,latest) is True
            return p[4] is not None and self.scoped_focus_for(frame,cmd)==p[4]
        except Exception:return False

    def _c2_wire_current(self,cmd,frame,item):
        if not self._c2:return True
        if not self.c2_target_current(frame,cmd):return False
        from .chained_trial import C3_POINTER_VERBS
        from .native_key_nav import key_nav_command,scope_keyboard_command
        if self.c3_window_keyboard_profile() and scope_keyboard_command(cmd):
            # Native core validates this exact signed source frame and current
            # task/scope independently; no focus token to manufacture/send.
            return not any(k in item for k in ("kouwen_focus","kouwen_document_focus","kouwen_key_nav","element")) and item.get("target") is None
        if self.c3_pointer_profile() and key_nav_command(cmd):
            p=self._c3_key_nav_for(frame,cmd)
            if (p is None or any(k in item for k in ("kouwen_focus","kouwen_document_focus","kouwen_key_nav"))
                    or item.get("target") is not None):return False
            item["kouwen_key_nav"]=p.wire()
            return True
        if "kouwen_key_nav" in item:return False
        if self.c3_pointer_profile() and cmd.verb in MARK_VERBS:
            from freefall.commands import COORD_VERBS
            if cmd.verb not in available_verbs(self._owner.capabilities) or any(k in item for k in ("kouwen_focus","kouwen_document_focus","element")):return False
            if cmd.verb in COORD_VERBS:
                expected={"x":cmd.args.get("x",cmd.args.get("x1")),
                          "y":cmd.args.get("y",cmd.args.get("y1")),"display":frame.meta.get("display",0)}
                if item.get("target")!=expected or str(expected["display"])!=self.binding.frame_identity.mapping.display_ref:return False
                # Native display-only marks carry no physical target sidecar.
                item.pop("target")
            elif item.get("target") is not None:return False
            return True
        if cmd.verb in (C3_POINTER_VERBS if self.c3_pointer_profile() else ("click","scroll")):
            expected={"x":cmd.args.get("x",cmd.args.get("x1")),
                      "y":cmd.args.get("y",cmd.args.get("y1")),"display":frame.meta.get("display",0)}
            return (item.get("target")==expected and "kouwen_focus" not in item and "kouwen_document_focus" not in item
                    and str(expected["display"])==self.binding.frame_identity.mapping.display_ref)
        from .native_document_focus import NativeDocumentFocus
        focus=self.scoped_focus_for(frame,cmd)
        if (focus is None or "kouwen_focus" in item or "kouwen_document_focus" in item
                or item.get("target") is not None):return False
        # Native owner consumes the exact original retained sidecar and
        # independently rechecks its real local focus immediately before keys.
        item["kouwen_document_focus" if type(focus) is NativeDocumentFocus else "kouwen_focus"]=focus.wire()
        return True

    def _pin_current_action(self,cmd):
        if cmd.verb in MARK_VERBS and self.c3_mark_profile():
            # Actual display-only mark has exact original source witness and
            # native mapped ACK; no physical historical-input pin is created.
            self._c2_action_cmd=cmd;self._c2_action_key=self.scoped_action_key(cmd);self._c2_plan=None
            self._c2_candidate_focus=None
            return self._c2_action_key is not None
        from .verified_readback import PinnedActionEvidence
        if self._c2:
            self._c2_action_cmd=cmd;self._c2_action_key=self.scoped_action_key(cmd);self._c2_plan=None
            self._c2_candidate_focus=None
        self._effect_pin=PinnedActionEvidence.capture_source(self)
        if self._effect_pin is None:return False
        timing=getattr(self.provider,"_kouwen_timing",None)
        if timing is not None:timing.count("verify","effectHistoricalSourcePinned")
        return True

    def before_post(self, cmd, frame, item, owner):
        """Independent last-moment veto after the original WireSink awaits."""
        try:
            if (owner is not self._owner or not self._task_current()
                    or owner.frame_hold(frame) is not None
                    or item.get("line")!=cmd.raw or item.get("seq")!=frame.seq
                    or item.get("frame_seq")!=frame.seq or item.get("mode")!="drive"
                    or self.scope_current(self.binding,cmd,frame,owner,self._native_id) is not True
                    or not self._task_current() or not self._c2_wire_current(cmd,frame,item)):
                return False
            if self._first_active:
                if (self._sent or not self._offered or frame is not self._first_frame()
                        or cmd.as_written!=self.command.as_written or cmd.verb!=self.command.verb
                        or any(cmd.args.get(k)!=v for k,v in self.command.args.items())):
                    return False
                if self.lease.scroll_target_bound:
                    expected={"x":cmd.args["x"],"y":cmd.args["y"],"display":frame.meta.get("display",0)}
                    if (not self.lease.scroll_target_matches(frame,cmd)
                            or type(item.get("target")) is not dict or item["target"]!=expected
                            or str(expected["display"])!=self.binding.frame_identity.mapping.display_ref):
                        return False
                if not self.action_ledger.record(item.get("cmd_id"),cmd.verb,item["line"],
                        self.binding.frame_identity,owner=owner):
                    return False
                self._sent=True  # before native request: never retry uncertain effects
                self._remember_action(cmd,frame,item,self.binding.frame_identity)
                if (self.lease.scroll_target_bound or self._c2) and not self._pin_current_action(cmd):return False
                return True
            # Continuation stays on this same task/Brain, after proved first
            # readback and original native/gate path. Never grant new scope.
            identity=self._identity(frame)
            if (self._proof is None or identity is None or not self._checked_next(frame,identity)
                    or not self.action_ledger.ready):
                return False
            from .action_ledger import ACTING
            if cmd.verb not in ACTING and not (cmd.verb in MARK_VERBS and self.c3_mark_profile()):
                return True  # e.g. inspect, not a physical input
            if not self.action_ledger.record(item.get("cmd_id"),cmd.verb,item["line"],identity,owner=owner):
                return False
            self._remember_action(cmd,frame,item,identity)
            if self._c2 and not self._pin_current_action(cmd):return False
            return True
        except Exception:
            return False

    def note_cleanup_before_post(self,verb,frame,item,owner):
        # Cleanup must never be trapped by a cancelled old input lease.
        # Keep only its original wire identity if available; otherwise block
        # uncertain later handoff, not the actual native release attempt.
        try:
            from .verified_readback import matches_frame,retained
            i=self.identity_for(frame,owner)
            if (owner is not self._owner or not matches_frame(frame,i) or not retained(owner.ring,frame)
                    or frame.seq!=item.get("frame_seq")
                    or not self.action_ledger.record(item.get("cmd_id"),verb,item["line"],i,owner=owner,cleanup=True)):
                self.action_ledger.incomplete=True
        except Exception:self.action_ledger.incomplete=True

    def note_ack(self, cmd_id, reply):
        recorded=self.action_ledger.native_ack(cmd_id,reply)
        if self._action is None or self._action.cmd_id!=cmd_id or self._ack is not None:
            return
        if (recorded is True and type(reply) is dict and reply.get("cmd_id")==cmd_id
                and type(reply.get("ok")) is bool and finite(reply.get("at"))):
            ok=reply["ok"];failure=self.action_ledger.pointer_failure_for(cmd_id) if not ok else None
            mark=self.action_ledger.mark_receipt_for(cmd_id) if self._action.verb in MARK_VERBS else None
            if self._action.verb in MARK_VERBS and mark is None:return
            if not ok and failure is None:return
            if self._c3_goal is not None and self._c3_goal.selection is not None:
                if not self.c3_pointer_profile():return
                from .chained_trial import C3_POINTER_VERBS,c3_pointer_receipt_matches
                if (ok and self._action.verb in C3_POINTER_VERBS
                        and not c3_pointer_receipt_matches(self._c2_action_cmd,reply)):
                    self._c2_count("native","c3PointerReceiptRejected")
                    return
                from .native_key_nav import key_nav_command,key_nav_receipt_matches,window_keyboard_command,window_keyboard_receipt_matches
                if (ok and self.c3_window_keyboard_profile() and window_keyboard_command(self._c2_action_cmd,scope=True)
                        and not window_keyboard_receipt_matches(self._c2_action_cmd,reply)):
                    self._c2_count("native","c3DesktopKeyboardReceiptRejected");return
                if (ok and key_nav_command(self._c2_action_cmd,scope=self.c3_window_keyboard_profile())
                        and not key_nav_receipt_matches(self._c2_action_cmd,reply,scope=self.c3_window_keyboard_profile())):
                    self._c2_count("native","c3KeyNavReceiptRejected")
                    return
            if ok and self.c3_pointer_profile():
                metrics=getattr(self.provider,"_kouwen_timing",None)
                if metrics is not None:
                    try:
                        from .visual_grounding import grounding_geometry
                        cmd=self._c2_action_cmd or self.command
                        if cmd.as_written==self._action.line:
                            record=grounding_geometry(cmd,self._action.identity,reply,space=self.space)
                            if record is not None:metrics.geometry(record)
                    except Exception:pass  # Diagnostics never gate the original ACK.
            from .verified_readback import COMMAND_CLOCK_FIELD
            self._ack={"cmd_id":cmd_id,"ok":ok,"at":reply["at"]}
            if failure is not None:self._ack["observed"]={"kouwen_c3_pointer_failure":failure.wire()}
            elif mark is not None:self._ack["observed"]={"kouwen_c3_mark":mark.wire()}
            if COMMAND_CLOCK_FIELD in reply:self._ack[COMMAND_CLOCK_FIELD]=dict(reply[COMMAND_CLOCK_FIELD])
            self._ack_t=self._owner.clock.now()

    def known_settled_pointer_failure(self,cmd,frame=None,cmd_id=None):
        """Only the exact original native false ACK with positive checked
        release. This permits observation, never marks the input successful.
        Actual new retained frame is still required before another action.
        """
        from .c3_pointer_failure import C3_POINTER_FAILURE_CAPABILITY,parse_failure
        from .verified_readback import command_clock
        from .c2_quiescence import held_issue
        try:
            a=self._action;ack=self._ack;o=self._owner
            if (not self.c3_pointer_profile() or C3_POINTER_FAILURE_CAPABILITY not in o.capabilities
                    or not self._task_current() or a is None or ack is None or ack.get("ok") is not False
                    or self.scoped_action_key(cmd)!=self._c2_action_key or a.verb!=cmd.verb
                    or frame is not None and frame is not a.frame or cmd_id is not None and cmd_id!=a.cmd_id
                    or ack.get("cmd_id")!=a.cmd_id or self.action_ledger.ready):return False
            failure=self.action_ledger.pointer_failure_for(a.cmd_id)
            valid,clock=command_clock(ack,a.identity,required=True)
            return (failure is not None and parse_failure(ack)==failure and failure.matches(cmd)
                    and valid and clock is not None and held_issue(o,after_ns=clock.mono_ns) is None)
        except Exception:return False

    def _identity(self, f):
        from .verified_readback import matches_frame, retained
        s=self._owner
        try:
            if (not self._task_current() or not retained(s.ring,f)
                    or s.frame_hold(f) is not None
                    or self.observation_current(self.binding,f,s,self._native_id) is not True):
                return None
            i=self.identity_for(f,s)
            if (not matches_frame(f,i) or i.epoch!=self.binding.frame_identity.epoch
                    or not retained(s.ring,f) or s.frame_hold(f) is not None or not self._task_current()):
                return None
            return i
        except Exception:
            return None

    async def _scroll_readback_frame(self, action, timeout, required):
        """C1 post-ACK selection only: prefer latest actual changed target view.

        The immutable pre-input point is an observation anchor, not proof
        that scrolling worked. Keep original signed frames and ACK; never
        relabel a frame, crop the model payload, recapture or post again.
        """
        from .verified_readback import matches_frame,retained,readback_after_ack
        if not required or action.verb!="scroll":return None
        if self._c2:
            from .chained_trial import c2_command_key
            from .first_decision import trial_scroll_command
            cmd=self._c2_action_cmd
            from .chained_trial import c3_command_allowed
            if (not (c3_command_allowed(cmd,first=True) if self.c3_pointer_profile() else trial_scroll_command(cmd))
                    or self.scoped_action_key(cmd)!=self._c2_action_key
                    or action.line!=cmd.as_written or self._effect_pin is None):return None
        else:
            cmd=self.command
            if (not self.lease.scroll_target_bound or action.frame is not self.frame
                    or action.identity!=self.binding.frame_identity or action.line!=cmd.as_written
                    or not self.lease.scroll_target_matches(action.frame,cmd)):return None
        s=self._owner;base=action.identity;mapping=base.mapping
        w,h=mapping.frame_width,mapping.frame_height
        x,y=cmd.args["x"],cmd.args["y"]
        # Same bounded neighborhood as the original scroll-point witness.
        # Clipping at the physical edge is only for candidate selection:
        # it neither extends the pre-action witness nor grants input.
        rx=max(48,min(96,w//10));ry=max(36,min(96,h//6))
        box=(max(0,x-rx),max(0,y-ry),min(w,x+rx+1),min(h,y+ry+1))
        cache={}
        def digest(f,i):
            if i.content_sha256 in cache:return cache[i.content_sha256]
            value=None
            try:
                if (len(cache)<17 and 0<w*h<=4*1024*1024
                        and 0<len(f.jpeg)<=3*1024*1024):
                    from io import BytesIO
                    from hashlib import sha256
                    from PIL import Image
                    with Image.open(BytesIO(f.jpeg)) as im:
                        if im.format=="JPEG" and im.size==(w,h):
                            value=sha256(im.crop(box).convert("RGB").tobytes()).digest()
            except (OSError,ValueError,TypeError):pass
            if len(cache)<17:cache[i.content_sha256]=value
            return value

        def source_current():
            # This is a historical evidence check AFTER dispatch/ACK,
            # never a substitute for _first_frame or input scope checks.
            from .verified_readback import PinnedActionEvidence
            pin=self._effect_pin
            if type(pin) is PinnedActionEvidence:
                return pin.source_valid(self,action.frame,base)
            return matches_frame(action.frame,base) and retained(s.ring,action.frame)
        if not source_current():return None
        original=digest(action.frame,base)
        loop=asyncio.get_running_loop();deadline=loop.time()+timeout
        cursor=action.frame.seq;change_due=None;unchanged_due=None
        while self._task_current() and source_current():
            rows=s.ring.latest(16)
            # Poll the existing ring outside its nonrecursive waiter lock.
            # Only completed post-ACK observations of the SAME mapping.
            # Ignore unrelated display/geometry changes, late old metadata
            # and any frame lacking native timestamp/receipt/authority.
            observations=[]
            for f in reversed(rows):
                if f.seq<=base.frame_seq:break
                if f.meta.get("meta_received") is True:cursor=max(cursor,f.seq)
                i=self._identity(f)
                if (i is None or i.mapping!=mapping
                        or not 0<=self.lease._now()-i.captured_ns<=self.lease._age
                        or not readback_after_ack(base,i,f,self._ack,required=True)):
                    continue
                observations.append((f,i,digest(f,i)))
                if len(observations)>=2:break
            now=loop.time()
            if observations:
                f,i,value=observations[0]
                # The ROI is only a local readiness cue. If it cannot be
                # decoded, the original independent full-image verifier
                # may still establish the effect from this valid readback.
                choose=original is None or value is None
                if not choose and value!=original:
                    unchanged_due=None
                    if change_due is None:change_due=min(deadline,now+.28)
                    choose=(len(observations)>1 and observations[1][2]==value
                            or now>=change_due)
                else:
                    change_due=None
                    # A scroll over blank content can move other visible
                    # page features without changing this ROI. Once an actual
                    # post-ACK frame exists, allow a short additional grace;
                    # do not exhaust the full readback budget before the
                    # independent model sees the latest real observation.
                    if unchanged_due is None:unchanged_due=min(deadline,now+.65)
                    choose=choose or now>=unchanged_due
                if choose or now>=deadline:
                    # Never cherry-pick an earlier changed frame after the
                    # newest valid target returned to its original state.
                    # ACK alone/changed pixels are NOT the effect verdict.
                    return f if (self._task_current() and self._identity(f)==i
                                 and 0<=self.lease._now()-i.captured_ns<=self.lease._age
                                 and source_current()) else None
            else:change_due=unchanged_due=None
            if now>=deadline:return None
            left=min(deadline,change_due if change_due is not None else deadline,
                     unchanged_due if unchanged_due is not None else deadline)-now
            # Existing event-driven stream, bounded 50ms Stop recheck,
            # not another grab. A slow animation cannot extend the budget.
            if left>0:
                await s.ring.wait_next_after(cursor,self._ack_t,min(.05,left),self._ack["at"])
            else:await asyncio.sleep(0)
        return None

    def _set_verifier_frame(self,f):
        self._verify_frame=f
        from .verified_readback import PinnedActionEvidence
        if type(self._effect_pin) is PinnedActionEvidence:
            i=self._identity(f)
            pin=self._effect_pin.with_readback(self,f,i) if i is not None else None
            if pin is None:self._verify_frame=None;return None
            self._effect_pin=pin
            timing=getattr(self.provider,"_kouwen_timing",None)
            if timing is not None:timing.count("verify","effectHistoricalReadbackPinned")
            if self._c2:
                from .native_frame_factory import native_factory
                factory=native_factory(self._owner)
                self._c2_candidate_focus=factory.focus_for(f) if factory is not None and not self.c3_window_keyboard_profile() else None
        elif self._c2:
            self._verify_frame=None;return None
        return f

    async def get_readback_frame(self):
        if self._action is None or self._ack is None or not self._task_current():
            return None
        try:
            from .verified_readback import (command_clock,native_clock_required,readback_after_ack)
            b,s=self._brain,self._owner;action=self._action
            base=action.identity;required=native_clock_required(s)
            ok,stamp=command_clock(self._ack,base,required=required)
            if not ok:return None
            timeout=min(2.0,b.cfg.app_response_timeout_s)
            if self.lease.scroll_target_bound or (self._c2 and action.verb=="scroll" and not (self._c3_goal is not None and self._c3_goal.selection is not None)):
                # C1/C2 scroll always requires the native absolute command clock;
                # leave every other C/legacy readback path untouched.
                if stamp is None:return None
                f=await self._scroll_readback_frame(action,timeout,required)
                if f is None:return None
                return self._set_verifier_frame(f)
            if self._c2 and stamp is None:return None
            def proved(f):
                i=self._identity(f)
                return i is not None and readback_after_ack(base,i,f,self._ack,required=required)
            if stamp is None:
                # Genuinely legacy native transport, same original wait.
                f=await s.ring.wait_next_after(action.frame.seq,self._ack_t,timeout,self._ack["at"])
                if not proved(f):return None
                return self._set_verifier_frame(f)
            # Real absolute command-return bound. Inspect retained accepted
            # observations first; a cached/predating frame whose relative
            # capture time looks new is not readback. Continue using only
            # the original Ring's bounded wait, never another grab/provider.
            deadline=asyncio.get_running_loop().time()+timeout
            cursor=action.frame.seq
            while self._task_current():
                # Never call identity_for/retained inside FrameRing.wait_for
                # predicates: the original ring holds its own nonrecursive lock.
                for f in reversed(s.ring.latest(16)):
                    if f.seq<=action.frame.seq:break
                    if proved(f):
                        return self._set_verifier_frame(f)
                left=deadline-asyncio.get_running_loop().time()
                if left<=0:return None
                f=await s.ring.wait_next_after(cursor,self._ack_t,left,self._ack["at"])
                if f is None:return None
                if proved(f):
                    return self._set_verifier_frame(f)
                cursor=max(cursor,f.seq)
            return None
        except Exception:
            return None

    def _verifier_identity(self,frame):
        # Only the already selected, strictly attested C1 verifier pair
        # may survive rolling buffer eviction. General input/reobservation
        # still uses _identity() and real retained current frames.
        from .verified_readback import PinnedActionEvidence
        pin=self._effect_pin
        if type(pin) is PinnedActionEvidence:
            return pin.readback_identity(self,frame)
        return self._identity(frame)

    def verifier_frame(self):
        f=self._verify_frame
        return f if f is not None and self._verifier_identity(f) is not None else None

    async def observe_selected_c3_action(self):
        # No per-action model verdict. This uses only original actual native
        # ACK+release and actual current post-ACK frame, not old pixels.
        from .verified_readback import native_clock_required,command_clock,readback_after_ack
        from .c2_quiescence import held_issue
        import asyncio,time
        goal=self._c3_goal
        if goal is None or goal.selection is None:return False
        a=self._action;ack=self._ack
        if a is None or ack is None or not native_clock_required(self._owner):return False
        valid,stamp=command_clock(ack,a.identity,required=True)
        if not valid or stamp is None:return False
        if ack.get("ok") is not True and not self.known_settled_pointer_failure(self._c2_action_cmd,a.frame,a.cmd_id):
            return False
        event=self._owner._frame_meta_changed
        while self._task_current() and time.monotonic_ns()<goal.deadline_ns:
            event.clear()
            if held_issue(self._owner,after_ns=stamp.mono_ns) is None:
                for f in reversed(self._owner.ring.latest(16)):
                    i=self._identity(f)
                    if (i is not None and 0<=self.lease._now()-i.captured_ns<=self.lease._age
                            and readback_after_ack(a.identity,i,f,ack,required=True)
                            and self.note_c3_observed(f)):return True
            # Continue waiting on real screen frames and local state; no
            # extra semantic model call or repeated physical input.
            try:await asyncio.wait_for(event.wait(),.075)
            except asyncio.TimeoutError:pass
        return False

    def note_c3_observed(self,frame):
        from .verified_readback import SettledFrameReadback,native_clock_required,command_clock
        from .c2_quiescence import held_issue
        goal=self._c3_goal;a=self._action;ack=self._ack
        if (goal is None or goal.selection is None or a is None or ack is None
                or not self._task_current() or not native_clock_required(self._owner)):return False
        ok,stamp=command_clock(ack,a.identity,required=True);identity=self._identity(frame)
        if not ok or stamp is None or identity is None or held_issue(self._owner,after_ns=stamp.mono_ns) is not None:return False
        def current(b,c,f,i):
            return (b is self.binding and c==a.cmd_id and self._action is a and self._ack is ack and self._task_current()
                    and self._identity(f)==i and 0<=self.lease._now()-i.captured_ns<=self.lease._age
                    and held_issue(self._owner,after_ns=stamp.mono_ns) is None)
        failure=self.action_ledger.pointer_failure_for(a.cmd_id) if ack.get("ok") is False else None
        if ack.get("ok") is False and not self.known_settled_pointer_failure(self._c2_action_cmd,a.frame,a.cmd_id):return False
        proof=SettledFrameReadback.observe(self.binding,ring=self._owner.ring,command_id=a.cmd_id,native_reply=ack,
            source_identity=a.identity,frame=frame,identity=identity,current=current,pointer_failure=failure,
            mark_receipt=self.action_ledger.mark_receipt_for(a.cmd_id) if a.verb in MARK_VERBS else None)
        if proof is None or not self._task_current() or not self.action_ledger.observed_settled(proof):return False
        self._proof=proof;self._verify_frame=frame
        from .native_frame_factory import native_factory
        factory=native_factory(self._owner)
        self._c2_candidate_focus=factory.focus_for(frame) if factory is not None and not self.c3_window_keyboard_profile() else None
        if ack.get("ok") is True:self._c3_finish_focus(frame)
        else:
            # A failed click may have moved the pointer or pressed partway;
            # do not arm a new keyboard field from that gesture.
            self._c2_focus=None
            if hasattr(self,"_c3_document_focus"):self._c3_document_focus=None
        self._effect_pin=None;self._c2_candidate_focus=None
        return True

    def _c3_finish_focus(self,frame):
        # Native actual field latch, independent of semantic model judgment.
        from .native_frame_factory import native_factory
        f=native_factory(self._owner);after=self._c2_candidate_focus
        if self.c3_window_keyboard_profile():
            self._c2_focus=self._c3_document_focus=self._c2_candidate_focus=None
            return
        actual=f.focus_for(f.latest_frame) if f is not None else None
        valid=after is not None and after.same_field(actual);cmd=self._c2_action_cmd
        # Actual document latch after the settled ACK/current frame, not a
        # semantic model verdict. Only one exact click can arm it; typing or
        # newline refresh requires the same positively observed native field.
        doc=f.document_focus_for(frame) if f is not None else None
        current_doc=f.document_focus_for(f.latest_frame) if f is not None else None
        if doc is not None and doc.same_field(current_doc):
            if self._c3_document_after_click(doc):self._c3_document_focus=doc
            elif cmd.verb in ("type","press") and doc.same_field(self._c3_document_focus):
                self._c3_document_focus=doc
            else:self._c3_document_focus=None
        else:self._c3_document_focus=None
        if cmd.verb=="click" and valid and cmd.args["button"]=="left" and cmd.args["count"]==1:
            x,y=self._action.identity.mapping.to_region(cmd.args["x"],cmd.args["y"]);l,t,w,h=after.rect
            self._c2_focus=after if l<=x<l+w and t<=y<t+h else None
        elif cmd.verb=="type" and valid and after.same_field(self._c2_focus):self._c2_focus=after
        else:self._c2_focus=None
        if cmd.verb=="click":
            self._c2_count("native","c2FocusAfterClick" if self._c2_focus is not None else "c2FocusAfterClickAbsent")
            self._c2_count("native","c3DocumentAfterClick" if self._c3_document_focus is not None else "c3DocumentAfterClickAbsent")

    def note_verified(self, frame, p):
        from .verified_readback import VerifiedReadback,native_clock_required
        def reject(reason):
            timing=getattr(self.provider,"_kouwen_timing",None)
            if timing is not None:timing.count("verify",reason)
            return False
        if (frame is not self._verify_frame or self._ack is None or self._action is None
                or type(p) not in (float,int) or not 0<=p<=1 or not self._task_current()):
            return reject("effectProofRejected")
        identity=self._verifier_identity(frame)
        if identity is None:
            return reject("effectProofRejected")
        proof=VerifiedReadback.attest(self.binding,ring=self._owner.ring,
            command_id=self._ack["cmd_id"],native_reply=self._ack,observed_frame=frame,
            observed_identity=identity,
            effect_current=lambda b,c,f,i:self.effect_current(b,c,f,i,p),
            authority_current=lambda b,f,i:self._verifier_identity(f)==i,
            require_native_clock=native_clock_required(self._owner),
            source_identity=self._action.identity,source_frame=self._action.frame,
            historical_pin=self._effect_pin)
        if proof is None or not self._task_current():
            return reject("effectProofRejected")
        if not self.action_ledger.verified(proof):
            return reject("effectLedgerRejected")
        self._proof=proof
        if self._c2:
            from .native_frame_factory import native_factory
            f=native_factory(self._owner);after=self._c2_candidate_focus
            actual=f.focus_for(f.latest_frame) if f is not None else None
            valid=after is not None and after.same_field(actual)
            cmd=self._c2_action_cmd
            if (cmd.verb=="click" and valid and (not self.c3_pointer_profile()
                    or cmd.args["button"]=="left" and cmd.args["count"]==1)):
                x,y=self._action.identity.mapping.to_region(cmd.args["x"],cmd.args["y"])
                l,t,w,h=after.rect
                self._c2_focus=after if l<=x<l+w and t<=y<t+h else None
                self._c2_count("native","c2FocusAfterClick" if self._c2_focus is not None else "c2FocusAfterClickAbsent")
            elif cmd.verb=="click":
                self._c2_focus=None
                self._c2_count("native","c2FocusAfterClickAbsent")
            elif cmd.verb=="type" and valid and after.same_field(self._c2_focus):
                self._c2_focus=after
            else:self._c2_focus=None
            verified={"click":"c2ClickVerified","scroll":"c2ScrollVerified",
                      "type":"c2TypeVerified","press":"c2ReturnVerified"}.get(cmd.verb)
            if verified:self._c2_count("native",verified)
            # Historical proof establishes ONLY the completed action. The
            # next action must create its own current retained source/pin.
            self._effect_pin=None;self._c2_candidate_focus=None
        return True

    def _checked_next(self, frame, identity=None):
        i=self._identity(frame) if identity is None else identity
        if i is None or self._proof is None:return False
        old=self._proof.identity
        return (i.epoch==old.epoch and i.frame_seq>=old.frame_seq
                and i.captured_ns>=old.captured_ns
                and (i.frame_seq!=old.frame_seq or (i==old and frame is self._proof.original)))

    def continuation_frame(self, brain):
        # No new capture barrier after verifier. Prefer already present fresh
        # owner-attested newest frame, or the exact still-valid readback.
        if brain is not self._brain or not self._task_current() or self._proof is None or not self.action_ledger.ready:
            return None
        if self._c2:
            return next((candidate for candidate in reversed(self._owner.ring.latest(16))
                         if self._checked_next(candidate) and
                         0<=self.lease._now()-self._identity(candidate).captured_ns<=self.lease._age),None)
        detail=getattr(self,"_kouwen_native_detail_slot",None)
        selected=detail.preferred_main() if detail is not None else None
        if selected is not None:return selected
        f=self._owner.ring.newest()
        if self._checked_next(f):return f
        if self._effect_pin is not None:
            # For C1, the historical proof is not a continuation frame.
            # A new authenticated complete observation may be behind the
            # latest JPEG while its metadata arrives.
            return next((candidate for candidate in reversed(self._owner.ring.latest(16))
                         if self._checked_next(candidate)),None)
        f=self._proof.original
        return f if self._checked_next(f) else None
