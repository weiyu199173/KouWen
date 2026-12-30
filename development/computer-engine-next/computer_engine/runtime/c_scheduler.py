"""Private C claim -> original native task and one Session.plan job.

The Host remains the task/revision/reservation authority. This module stores
only same-owner native task references, not a new scheduler or memory store.
No wire/MCP command calls it. No route model/provider/input is created here
except the original SessionBrain factory through FirstDecisionResult.adopt_c.
"""
from __future__ import annotations
from dataclasses import dataclass, field, replace
import asyncio
from .first_decision import FirstDecisionResult
from .unified_route import Binding, ClaimedDecision
from .session_seed import SessionSeed, admissible_seed_request

@dataclass(frozen=True, slots=True)
class NativeCTaskRef:
    profile_ref: str
    task_id: str
    project_ref: str | None
    revision: int
    owner_generation: int
    native_task_id: int
    request_id: str
    phase: str = "reserved"
    @classmethod
    def from_binding(cls,b,native_id):
        return cls(b.profile_ref,b.task_id,b.project_ref,b.revision,
                   b.owner_generation,native_id,b.request_id)
    def matches(self,b,native_id):
        return ((self.profile_ref,self.task_id,self.project_ref,self.revision,
                 self.owner_generation,self.request_id,self.native_task_id)==
                (b.profile_ref,b.task_id,b.project_ref,b.revision,
                 b.owner_generation,b.request_id,native_id))

@dataclass(frozen=True, slots=True)
class CDispatchReceipt:
    status: str   # scheduled is not an execution/effect receipt
    reason: str = ""
    native_ref: NativeCTaskRef | None = None
    job: asyncio.Task | None = field(default=None,repr=False,compare=False)

class CExecutionBarrier:
    """Hold the original C job until actual provider reservation transfer."""
    def __init__(self):
        self._state="pending"
        self._event=asyncio.Event()
        self._cancel_pending=None
    @property
    def pending(self):return self._state=="pending"
    @property
    def bound(self):return self._cancel_pending is not None
    def bind(self,cancel_pending):
        if not self.pending or self.bound or not callable(cancel_pending):return False
        self._cancel_pending=cancel_pending
        return True
    def release(self):
        if not self.pending or not self.bound:return False
        self._state="released";self._event.set();return True
    def cancel(self):
        if not self.pending:return False
        self._state="cancelled"
        try:
            if self._cancel_pending is not None:self._cancel_pending()
        finally:self._event.set()
        return True
    async def wait(self):
        await self._event.wait()
        return self._state=="released"


def relation_revision_current(owner,result,claim,prior,advance_current):
    # The next execution revision was reserved before streaming, never
    # chosen or mutated by the model relation. Same-task continuation may
    # advance; legacy same-revision continuation keeps its prior grant.
    try:
        from .native_handoff_wire import native_required
        from .c_execution import exact_c_coordinates
        d,request,b=exact_c_coordinates(result,claim)
        rel=d.relation
        if (type(prior) is not NativeCTaskRef or prior.profile_ref!=b.profile_ref
                or prior.task_id!=b.task_id or prior.project_ref!=b.project_ref
                or prior.owner_generation!=b.owner_generation or rel not in ("continue","revise")):
            return False
        if rel=="continue" and b.revision==prior.revision:
            # Legacy callers already supplied exact trusted host_current;
            # a caller using the new revision permit cannot silently fall
            # back to that old compatibility path.
            return advance_current is None
        if b.revision!=prior.revision+1:return False
        if callable(advance_current):return advance_current(result,claim,prior) is True
        # Compatibility for the existing non-strict legacy revise caller,
        # never a hidden way for a modern native caller to mint authority.
        return advance_current is None and rel=="revise" and not native_required(owner)
    except Exception:return False

async def schedule_claimed_c(owner, result, claim, *, host_current, bind_native,
                             retire_native, resume_current, scope_current,
                             observation_current, identity_for, effect_current,
                             approved_context="", context_current=None, execution_barrier=None, advance_current=None,
                             configure_seed=None, resume_preflight=None,
                             new_goal_admit=None,new_goal_start=None,new_goal_abort=None):
    """Run on the authenticated owner's serialized event lane.

    host_current(result,claim,native_id_or_none,brain_or_none): exact current
    Host reservation/claim/task/revision/owner grants, NOT a model predicate.
    bind_native(result,claim,native_id,prior_ref_or_none): Host atomically
    records that precise native reference; return exactly True. retire_native
    (result,claim,native_id,reason) retires only this failed reservation, never
    another task (no fabricated executed/completed result).
    resume_current(result,claim,prior_ref,prior_brain): trusted independent
    prior task/release/outcome check; required for idle continue/revise.
    Scope/observation/identity/effect callbacks are the SessionSeed contract.
    approved_context is optional Host-reviewed, bound minimal context.
    advance_current(result,claim,old_native_ref) attests the Host's actual
    immutable old+next execution revision reservation, before native binding.
    It cannot derive the next revision from the model's selected relation.
    Active/revising tasks deliberately return blocked_active; the caller must
    retain the user's final, target the real existing Stop if authorized, and
    reobserve/reclaim rather than retry this now stale proposal.
    """
    from .session import ComputerSession
    from .active_c_handoff import handoff_admission,consume_handoff,register_active_seed,handoffs
    from .native_handoff_wire import native_required,native_channel
    from .c_execution import exact_c_coordinates
    coords=exact_c_coordinates(result,claim) if type(result) is FirstDecisionResult else None
    if (not isinstance(owner,ComputerSession) or type(result) is not FirstDecisionResult
            or coords is None or result.decision is None or result.status!="completed"
            or result.decision.route!="C" or type(result.decision.binding) is not Binding
            or result.session is not owner or result.lease is None):
        # A/D never allocate/activate a task or create a Brain.
        return CDispatchReceipt("not_admitted","completed native C claim required")
    d,b,x=coords
    relation=d.relation
    lease=result.lease
    key=(x.profile_ref,x.task_id)
    paused_goal=False
    if result._adoption.locked():
        # A duplicate caller must NOT retire the already running seed lease.
        old=getattr(owner,"_kouwen_c_native",{}).get(key)
        return CDispatchReceipt("already_adopted","request already adopted; existing execution unchanged",
                                old if old is not None and old.request_id==b.request_id else None)
    try:
        context_ok=type(approved_context) is str and len(approved_context.encode("utf-8"))<=4096 and "\x00" not in approved_context
    except UnicodeError:context_ok=False
    if (not all(callable(f) for f in (host_current,bind_native,retire_native,
              resume_current,scope_current,observation_current,identity_for,effect_current))
            or not context_ok
            or advance_current is not None and not callable(advance_current)
            or configure_seed is not None and not callable(configure_seed)
            or resume_preflight is not None and not callable(resume_preflight)
            or any(v is not None for v in (new_goal_admit,new_goal_start,new_goal_abort))
               and (relation!="new" or not all(callable(v) for v in (new_goal_admit,new_goal_start,new_goal_abort)))
            or execution_barrier is not None and (type(execution_barrier) is not CExecutionBarrier
                 or not execution_barrier.pending or execution_barrier.bound)):
        lease.cancel()
        return CDispatchReceipt("not_admitted","trusted owner callbacks/context required")
    if (owner.owner is not True or owner.local or owner.mode!="drive"
            or owner.capture_mode!="screen" or owner.closing or owner.stopping):
        lease.cancel()
        return CDispatchReceipt("not_admitted","native owner or scope unavailable")
    if (owner.planning is not None or owner.turn_busy() or owner.current is not None
            or result.expected_brain is not None or getattr(owner,"_kouwen_c_reserving",False)):
        lease.cancel()
        return CDispatchReceipt("blocked_active","existing execution remains; retain final and reobserve after actual handoff",
                          getattr(owner,"_kouwen_c_native",{}).get(key))
    if new_goal_admit is not None:
        allowed,why=(new_goal_admit(result,claim) is True,"exact retained new goal observation unavailable")
    else:allowed,why=handoff_admission(owner,b,relation,execution=x)
    if not allowed:
        lease.cancel()
        return CDispatchReceipt("blocked_prior_outcome",why)
    pending_handoff=handoffs(owner).get(key)
    strict_resume=pending_handoff is not None and native_required(owner) and not pending_handoff.cooperative
    if strict_resume and execution_barrier is None:
        lease.cancel()
        return CDispatchReceipt("not_admitted","strict native resume needs original transfer barrier")
    refs=getattr(owner,"_kouwen_c_native",None)
    if refs is None:refs=owner._kouwen_c_native={}
    prior=refs.get(key)
    prior_brain=None
    try:
        if (relation not in ("new","continue","revise")
                or not admissible_seed_request(owner,b,lease) or owner.guard_tripped()
                or host_current(result,claim,None if prior is None else prior.native_task_id,None) is not True
                or approved_context and (not callable(context_current) or
                    context_current(result,claim,approved_context) is not True)):
            lease.cancel()
            return CDispatchReceipt("not_admitted","current Host claim/scope/context unavailable")
        # Never silently deactivate an independently selected native task.
        if owner.tasks.active() is not None:
            lease.cancel()
            return CDispatchReceipt("blocked_active","existing native task selection remains")
        if relation=="new":
            if prior is not None:
                lease.cancel()
                return CDispatchReceipt("not_admitted","Host task already has a native execution reference",prior)
        else:
            current_prior_task=owner.tasks.get(prior.native_task_id) if prior is not None else None
            from .chained_trial import is_c3_trial
            rt=getattr(owner,"_direct_owner_runtime",None)
            old=getattr(rt,"_c2_last_transfer",None)
            parked=getattr(getattr(rt,"pending",None),"_c3_resume_suspended",None)
            if parked is not None and parked.ref==prior and parked.parked():old=parked.old
            paused_goal=(is_c3_trial(getattr(getattr(rt,"selection",None),"c_trial",None))
                         and old is not None and old[1]==prior and old[3]._c3_goal is not None
                         and old[3]._c3_goal.state=="paused"
                         and current_prior_task is not None and current_prior_task.status=="queued")
            if (prior is None or prior.project_ref!=x.project_ref
                    or prior.owner_generation!=x.owner_generation
                    or prior.phase not in ("scheduled","retired")
                    or not relation_revision_current(owner,result,claim,prior,advance_current)
                    or owner.tasks.get(prior.native_task_id) is None
                    or current_prior_task.status!="done" and not paused_goal
                    or prior.native_task_id not in owner.user_tasks):
                lease.cancel()
                return CDispatchReceipt("not_admitted","prior same-owner task/revision unavailable",prior)
            last=getattr(owner,"last_planned",None)
            if parked is not None and paused_goal and parked.ref==prior:prior_brain=parked.seed._brain
            elif last and last[0]==prior.native_task_id:prior_brain=last[1]
            if resume_current(result,claim,prior,prior_brain) is not True:
                lease.cancel()
                return CDispatchReceipt("blocked_prior_outcome","prior release/outcome not independently established",prior)
        owner.validate_mode(owner.mode)  # original native Drive consent
    except Exception:
        lease.cancel()
        return CDispatchReceipt("not_admitted","owner admission failed",prior)
    # No await from this point through actual job creation. The reentrancy
    # guard supplements the original single-turn scheduler; it is not a queue.
    owner._kouwen_c_reserving=True
    t=ref=seed=brain=None
    created=relation=="new"
    bind_attempted=False
    previous_stopped=previous_asked=False
    receipt=None
    reason="prepared C was not scheduled; no new input"
    try:
        owner.idle()
        if owner.planning is not None or owner.current is not None:
            raise ValueError("native turn changed")
        if created:
            t=owner.tasks.add(b.final_text,activate=True)
        else:
            previous_stopped=prior.native_task_id in owner.stopped
            previous_asked=prior.native_task_id in owner.asked
            t=owner.tasks.activate(prior.native_task_id)
            if t is None:raise ValueError("native task removed")
        owner.current=t.id
        owner.user_tasks.add(t.id)
        owner.stopped.discard(t.id)
        owner.asked.discard(t.id)
        ref=NativeCTaskRef.from_binding(x,t.id)
        refs[key]=ref
        owner._kouwen_c_reservation=ref
        bind_attempted=True
        if bind_native(result,claim,t.id,prior) is not True:
            raise ValueError("Host did not bind native task")
        def mapping_current():
            n=refs.get(key)
            return (n is not None and n.matches(x,t.id)
                    and n.phase in ("reserved","scheduled")
                    and owner.current==t.id and t.id in owner.user_tasks
                    and owner.owner is True and not owner.stopping and not owner.closing)
        def adopt_current(r,c,actual_brain):
            return (r is result and c is claim and mapping_current()
                    and host_current(result,claim,t.id,actual_brain) is True
                    and mapping_current())
        def install(actual_brain,c,actual_lease):
            nonlocal seed
            if (c is not claim or actual_lease is not lease or not adopt_current(result,c,actual_brain)):
                return False
            seed=SessionSeed(claim,lease,provider=result.provider,space=result.space,
                task_current=lambda bound,s,n:bound==b and s is owner and n==t.id
                    and adopt_current(result,claim,actual_brain),
                scope_current=scope_current,observation_current=observation_current,
                identity_for=identity_for,effect_current=effect_current)
            if configure_seed is not None and configure_seed(seed,actual_brain) is not True:return False
            owner._install_session_seed(actual_brain,t.id,seed)
            return True
        brain=result.adopt_c(claim,owner_current=adopt_current,install_seed=install)
        if brain is None or seed is None or not adopt_current(result,claim,brain):
            raise ValueError("original C Brain not admitted")
        if owner.turn_busy() or owner.planning is not None or owner.current!=t.id:
            raise ValueError("native owner changed before original scheduler")
        # Scope changes do not erase known sends or manufacture success.
        # Host-approved context may carry actual prior task facts, not
        # model-proposed goals or a second copy of private task history.
        if prior_brain is not None:
            brain.carry_sends(prior_brain)
            if relation=="continue":brain.carry_not_found(prior_brain)
        if approved_context:
            hint="Authorized ongoing task context: "+approved_context
            brain.hints.append(hint)
            brain.private_hints.append(hint)
        if not adopt_current(result,claim,brain) or lease.original_for_owner() is None:
            raise ValueError("owner retired reservation")
        ref=replace(ref,phase="scheduled");refs[key]=ref
        # The unchanged original scheduler publishes task/status and runs
        # the one original Brain; no Session.start/instant.match/raw path.
        if execution_barrier is None:
            if not consume_handoff(owner,b,relation,execution=x):raise ValueError("deferred final barrier changed")
            owner.job=asyncio.create_task(owner.plan(brain,t))
        else:
            # IPC acceptance is not actual provider reservation transfer.
            # Keep the original plan job gated and retire this exact new
            # reservation synchronously if transfer fails or Stop races it.
            def cancel_pending(reason="provider transfer not confirmed"):
                seed.cancel()
                if new_goal_abort is not None:new_goal_abort()
                if refs.get(key) is not ref:return
                # A failed resume reservation never overwrites the exact
                # old executed reference when no original input was sent.
                refs[key]=pending_handoff.prior if strict_resume else prior if paused_goal else replace(ref,phase="retired")
                if owner.current==t.id:
                    owner.tasks.note(reason+"; no input posted",t.id)
                    if paused_goal:owner.tasks.pause_goal(t.id)
                    else:owner.tasks.done(t.id,reason=reason);owner.stopped.add(t.id)
                    owner.current=None
                try:retire_native(result,claim,t.id,reason)
                except Exception:pass
            if not execution_barrier.bind(cancel_pending):
                raise ValueError("provider transfer barrier unavailable")
            async def gated_plan():
                try:
                    if await execution_barrier.wait():
                        if new_goal_start is not None:
                            if await new_goal_start(seed,seed.frame,owner,t.id,brain) is True:
                                return await owner.plan(brain,t)
                            cancel_pending("strict independent goal activation unavailable; no new input")
                            try:await owner.publish_tasks(t.id)
                            except Exception:pass
                            return
                        if strict_resume:
                            lane=native_channel(owner)
                            def resume_current_frame(frame):
                                try:
                                    return (frame is seed.frame and lease.original_for_owner() is frame
                                         and not seed._cancelled.is_set() and adopt_current(result,claim,brain)
                                         and (scope_current(b,seed.command,frame,owner,t.id) is True
                                              if resume_preflight is None
                                              else resume_preflight(seed,frame,owner,t.id) is True)
                                         and observation_current(b,frame,owner,t.id) is True
                                         and adopt_current(result,claim,brain))
                                except Exception:return False
                            if lane is None or not await lane.resume(pending_handoff,result,claim,t.id,resume_current_frame):
                                if pending_handoff.phase!="cancelled":pending_handoff.phase="resume_unknown"
                                if lane is not None:lane.close()
                                cancel_pending("strict native resume not proved; no original input")
                                try:await owner.publish_tasks(t.id)
                                except Exception:pass
                                return
                        if consume_handoff(owner,b,relation,execution=x):
                            return await owner.plan(brain,t)
                        if strict_resume:
                            pending_handoff.phase="resume_unknown"
                            lane=native_channel(owner)
                            if lane is not None:lane.close()
                        cancel_pending("deferred final barrier changed; no original plan")
                    try:await owner.publish_tasks(t.id)
                    except Exception:pass
                finally:
                    if execution_barrier.pending:execution_barrier.cancel()
            owner.job=asyncio.create_task(gated_plan())
            owner.job.add_done_callback(lambda _:execution_barrier.cancel() if execution_barrier.pending else None)
        register_active_seed(owner,seed,owner.job)
        receipt=CDispatchReceipt("scheduled","native task accepted for original execution",ref,owner.job)
    except Exception:
        lease.cancel()
        if seed is not None:seed.cancel()
        if ref is not None:
            ref=replace(ref,phase="retired");refs[key]=prior if paused_goal else ref
        if t is not None:
            # Keep the actual original id and history. A failed followup
            # must not erase its earlier verified/unknown outcome.
            owner.tasks.note(reason,t.id)
            if paused_goal:owner.tasks.pause_goal(t.id)
            else:owner.tasks.done(t.id,reason=reason)
            if created or previous_stopped:owner.stopped.add(t.id)
            else:owner.stopped.discard(t.id)
            if previous_asked:owner.asked.add(t.id)
            else:owner.asked.discard(t.id)
            if owner.current==t.id:owner.current=None
        if bind_attempted and t is not None:
            try:retired=retire_native(result,claim,t.id,reason) is True
            except Exception:retired=False
            if not retired:reason+="; Host mapping retirement unconfirmed (reconcile exact native id)"
        receipt=CDispatchReceipt("retired",reason,ref)
    finally:
        owner._kouwen_c_reservation=None
        owner._kouwen_c_reserving=False
    if receipt.status=="retired" and t is not None:
        try:await owner.publish_tasks(t.id)
        except Exception:pass
    return receipt
