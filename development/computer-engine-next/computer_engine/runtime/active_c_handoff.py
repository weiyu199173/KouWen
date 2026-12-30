"""Active same-task C update: retain the Host final, freeze, then reobserve.

No scheduler, provider, frame capture or input. Only the actual current native
job may be stopped. A deferred model proposal is always retired; the Host
must provide a *new* completed request on the independently verified readback.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from hashlib import sha256
import asyncio
from .first_decision import FirstDecisionResult
from .unified_route import ClaimedDecision
from .verified_readback import matches_frame, retained

def text_digest(text):
    return sha256(text.encode("utf-8")).hexdigest()

@dataclass(frozen=True,slots=True)
class DeferredCFinal:
    """Passed only to the existing trusted Host queue; no proposal/image/lease."""
    profile_ref:str
    task_id:str
    project_ref:str|None
    owner_generation:int
    old_revision:int
    revision:int
    relation:str
    utterance_id:str
    utterance_revision:int
    source_epoch:int
    authority_epoch:int
    old_native_id:int
    retired_request_id:str
    final_text:str=field(repr=False)

@dataclass(frozen=True,slots=True)
class FinalRef:
    revision:int
    relation:str
    utterance_id:str
    utterance_revision:int
    text_sha256:str
    goal:str=field(default="",repr=False) # actual selected strict C goal, not another grant
    def matches(self,b,relation,*,execution=None):
        x=b if execution is None else execution
        return (self.revision,self.relation,self.utterance_id,self.utterance_revision,self.text_sha256)==(
            x.revision,relation,b.utterance_id,b.utterance_revision,text_digest(b.final_text))

@dataclass(slots=True)
class ActiveCHandoff:
    prior:object
    seed:object=field(repr=False)
    job:asyncio.Task=field(repr=False)
    updates:dict=field(default_factory=dict,repr=False) # identity digests only, Host owns text
    retired_requests:set=field(default_factory=set,repr=False)
    phase:str="freezing"
    barrier:object|None=field(default=None,repr=False)
    freeze_worker:asyncio.Task|None=field(default=None,repr=False)
    latest_update:FinalRef|None=field(default=None,repr=False)
    cooperative:bool=False
    latest_request_id:str|None=field(default=None,repr=False)
    cancel_witnesses:dict=field(default_factory=dict,repr=False)
    voice_generation:int|None=None

def key(b):return (b.profile_ref,b.task_id)

def handoffs(owner):
    refs=getattr(owner,"_kouwen_c_handoffs",None)
    if refs is None:refs=owner._kouwen_c_handoffs={}
    return refs

def register_active_seed(owner,seed,job):
    """Called only when original scheduler assigns its actual plan job."""
    if (seed._owner is not owner or seed._native_id!=owner.current
            or job is not owner.job or not isinstance(job,asyncio.Task)):
        raise ValueError("actual original C job required")
    owner._kouwen_active_c_seed=seed
    owner._kouwen_active_c_job=job
    def done(ended):
        if (getattr(owner,"_kouwen_active_c_seed",None) is seed
                and getattr(owner,"_kouwen_active_c_job",None) is ended):
            owner._kouwen_active_c_seed=None
            owner._kouwen_active_c_job=None
            seed.cancel()  # retire only completed request, not persistent grant
    job.add_done_callback(done)

async def _freeze_native_owner(owner,h):
    # This is only a release/receipt worker owned by the original Session.
    # Never await a native reply on ComputerSession.receive's WS reader.
    from .native_handoff_wire import native_channel
    lane=native_channel(owner,create=True)
    try:
        if h.phase=="cancelled":return
        if (owner.current==h.prior.native_task_id and owner.job is h.job and not h.job.done()
                and getattr(owner,"_kouwen_active_c_seed",None) is h.seed):
            await owner.stop_task(h.prior.native_task_id,_handoff=h)
        if h.phase=="cancelled":return
        h.phase="release_pending"
        if lane is None or not await lane.release(h):
            if h.phase!="cancelled":h.phase="release_unknown"
    except asyncio.CancelledError:
        if h.phase!="cancelled":h.phase="release_unknown"
        raise
    except Exception:
        if h.phase!="cancelled":h.phase="release_unknown"
        if lane is not None:lane.close()

async def _wait_cooperative_park(owner,h,park):
    try:
        await park
        if h.phase=="cancelled":return
        pause=getattr(h.seed,"_c3_user_pause",None)
        if (pause is None or pause.state!="paused" or pause.release_identity is None
                or h.seed._c3_goal.state!="paused" or not h.seed.action_ledger.ready):
            h.phase="release_unknown";return
        h.phase="release_pending"
    except asyncio.CancelledError:
        if h.phase!="cancelled":h.phase="release_unknown"
        raise
    except Exception:
        if h.phase!="cancelled":h.phase="release_unknown"

def bind_cooperative_cancel(owner,header,reserved):
    from .multi_target_wire import V2_BASE,valid_reply_wire
    from .first_decision_ipc import digest
    try:
        prior=header["direct_grant"]["prior_c"]
        h=handoffs(owner).get((header["profile_ref"],prior["task_id"]))
        if h is None or not h.cooperative:return False
        if (header["request_id"] not in h.retired_requests or header["request_id"] in h.cancel_witnesses
                or len(h.cancel_witnesses)>=64 or not valid_reply_wire(reserved)
                or reserved["header_hash"]!=digest(header) or reserved["request_id"]!=header["request_id"]):return False
        cancel={k:reserved[k] for k in V2_BASE};cancel["op"]="cancel"
        h.cancel_witnesses[header["request_id"]]=cancel
        return True
    except Exception:return False

def cancel_cooperative_candidate(owner,h,value=None):
    # A retained candidate owns NO native input. It cannot stop an unrelated
    # task, nor leave a permanent native input freeze. Old real parking
    # continues independently and remains available for explicit continuation.
    k=(h.prior.profile_ref,h.prior.task_id)
    if not h.cooperative or handoffs(owner).get(k) is not h:return False
    if value is not None:
        rid=value.get("request_id")
        if h.cancel_witnesses.get(rid)!=value:return False
        h.cancel_witnesses.pop(rid,None)
        if h.latest_request_id!=rid:return True
    h.phase="cancelled";handoffs(owner).pop(k,None)
    metric=getattr(getattr(owner,"_direct_owner_runtime",None),"metrics",None)
    if metric is not None:metric.count("native","c3CooperativeCandidateCancelled")
    return True

async def defer_claimed_c(owner,result,claim,*,host_current,enqueue_final,advance_current=None):
    """Trusted active-C owner seam, never calls adopt_c()/native scheduler.

    enqueue_final(DeferredCFinal)->True means the authoritative Host has
    retained that actual finalized request in its existing task queue.
    Failure leaves old execution intact; do not silently discard user text.
    Successful defer returns status='deferred', not action admission or a
    provider transfer. finish('retired') retires the model reservation.
    """
    from .c_scheduler import CDispatchReceipt,NativeCTaskRef,relation_revision_current
    from .session import ComputerSession
    from .session_seed import SessionSeed
    from .c_execution import exact_c_coordinates
    coords=exact_c_coordinates(result,claim) if type(result) is FirstDecisionResult else None
    if (not isinstance(owner,ComputerSession) or type(result) is not FirstDecisionResult
            or coords is None or result.status!="completed"
            or result.session is not owner or result.lease is None
            or not callable(host_current) or not callable(enqueue_final)
            or advance_current is not None and not callable(advance_current)):
        return CDispatchReceipt("not_admitted","trusted active C final required")
    d,b,x=coords
    relation=d.relation
    if result._adoption.locked():
        # A duplicate of the running seed must not close its actual lease.
        return CDispatchReceipt("already_adopted","already adopted/retired; existing execution unchanged")
    prior=getattr(owner,"_kouwen_c_native",{}).get(key(x))
    old=handoffs(owner).get(key(x))
    if (owner.owner is not True or owner.local or owner.closing or owner.stopping
            or owner.mode!="drive" or owner.capture_mode!="screen" or owner.guard_tripped()
            or type(prior) is not NativeCTaskRef or prior.project_ref!=b.project_ref
            or prior.owner_generation!=b.owner_generation
            or prior.phase!="scheduled" or b.request_id==prior.request_id
            or not relation_revision_current(owner,result,claim,prior,advance_current)):
        result.lease.cancel()
        return CDispatchReceipt("not_admitted","exact old same-task revision unavailable",prior)
    if old is None:
        seed=getattr(owner,"_kouwen_active_c_seed",None)
        job=getattr(owner,"_kouwen_active_c_job",None)
        if (type(seed) is not SessionSeed or seed._owner is not owner
                or not prior.matches(seed.execution,seed._native_id)
                or owner.current!=prior.native_task_id
                or not isinstance(job,asyncio.Task) or job is not owner.job or job.done()
                or result.expected_brain not in (None,seed._brain)):
            result.lease.cancel()
            return CDispatchReceipt("blocked_other_task","do not interrupt another execution; retain final in Host",prior)
        goal=getattr(seed,"_c3_goal",None)
        h=ActiveCHandoff(prior,seed,job,cooperative=goal is not None and goal.selection is not None)
    else:
        h=old
        if h.phase in ("cancelled","release_unknown","resume_unknown"):
            result.lease.cancel()
            return CDispatchReceipt("blocked_prior_outcome","old native handoff retired/unknown; retain final in Host",prior)
        if not prior.matches(h.seed.execution,h.seed._native_id):
            result.lease.cancel()
            return CDispatchReceipt("not_admitted","handoff from a different old revision",prior)
    try:
        if host_current(result,claim,prior.native_task_id,None if h.job.done() else h.seed._brain) is not True:
            result.lease.cancel()
            return CDispatchReceipt("not_admitted","Host update reservation retired",prior)
        ref=FinalRef(x.revision,relation,b.utterance_id,b.utterance_revision,text_digest(b.final_text),d.goal if h.cooperative else "")
        ukey=(b.utterance_id,b.utterance_revision,x.revision)
        existing=h.updates.get(ukey)
        latest=h.latest_update
        if (existing is not None and existing!=ref
                or existing is not None and latest is not None and existing!=latest
                or latest is not None and (ref.revision<latest.revision
                     or ref.revision==latest.revision and ref.utterance_id==latest.utterance_id
                        and ref.utterance_revision<latest.utterance_revision)):
            result.lease.cancel()
            return CDispatchReceipt("not_admitted","same finalized utterance changed or was superseded",prior)
        if not result._adoption.acquire(blocking=False):
            return CDispatchReceipt("already_adopted","existing execution unchanged",prior)
        final=DeferredCFinal(b.profile_ref,x.task_id,b.project_ref,b.owner_generation,
               prior.revision,x.revision,relation,b.utterance_id,b.utterance_revision,
               b.source_epoch,b.authority_epoch,prior.native_task_id,b.request_id,b.final_text)
        if existing is None and enqueue_final(final) is not True:
            result.lease.cancel()
            return CDispatchReceipt("final_not_queued","Host has not retained update; old task unchanged",prior)
        h.updates[ukey]=ref
        # Actual Host queue retention order chooses the latest deferred final
        # even when several corrections share the same NEXT execution rev.
        # A distinct exact old duplicate can never overwrite it.
        if existing is None:
            h.latest_update=ref;h.latest_request_id=b.request_id
            rt=getattr(owner,"_direct_owner_runtime",None);p=getattr(rt,"pending",None)
            h.voice_generation=getattr(p,"grant",{}).get("c3_voice_generation")
        h.retired_requests.add(b.request_id)
        result.lease.cancel() # only the new stale proposal; never adopt/repost
        if old is not None:
            return CDispatchReceipt("deferred","Host retained the update; existing handoff remains",prior,h.job)
        # No await between Host queue retention and exact old input veto.
        # This is the old task's real original Stop, not another Brain.
        handoffs(owner)[key(x)]=h
        if h.cooperative:
            from .c3_voice_control import begin_revision_park
            park=begin_revision_park(owner._direct_owner_runtime,h)
            if park is None:
                handoffs(owner).pop(key(x),None)
                return CDispatchReceipt("not_admitted","exact old cooperative park unavailable",prior)
            h.freeze_worker=asyncio.create_task(_wait_cooperative_park(owner,h,park))
            return CDispatchReceipt("deferred","Host retained update; actual prior C3 input settlement pending",prior,h.job)
        goal=getattr(h.seed,"_c3_goal",None)
        if goal is not None and goal.selection is not None and goal.state=="running":
            goal.state="handoff";goal.reason="explicit_same_goal_revision"
        h.seed.cancel()
        from .native_handoff_wire import native_required
        if native_required(owner):
            # Return deferred at once after actual Host retention and old
            # seed veto. The receive loop continues serving original receipts,
            # screen and independent speech; no new planner/scheduler.
            h.freeze_worker=asyncio.create_task(_freeze_native_owner(owner,h))
            return CDispatchReceipt("deferred","Host retained update; strict native release pending",prior,h.job)
        if (owner.current!=prior.native_task_id or owner.job is not h.job
                or getattr(owner,"_kouwen_active_c_seed",None) is not h.seed or h.job.done()):
            h.phase="release_pending"
            return CDispatchReceipt("deferred","Host retained update; old execution changed; observe exact old release/outcome",prior,h.job)
        try:
            await owner.stop_task(prior.native_task_id,_handoff=h)
        except asyncio.CancelledError:
            # Queue and veto remain. No future execution may assume release.
            raise
        except Exception:
            return CDispatchReceipt("deferred","Host retained update; exact native freeze/release unconfirmed",prior,h.job)
        h.phase="release_pending"
        return CDispatchReceipt("deferred","Host retained update; await independent release/effect readback",prior,h.job)
    except asyncio.CancelledError:
        raise
    except Exception:
        result.lease.cancel()
        return CDispatchReceipt("not_admitted","Host update could not be admitted",prior)

def complete_c_handoff(owner,prior,frame,identity,*,release_current,
                       effect_current,observation_current):
    """Trusted owner-only after real native release and independent effect.

    Each witness receives (prior,old_seed,old_job,actual_frame,identity,owner).
    Job.done is necessary, not proof of native release, success or no input.
    The actual readback capture is the barrier, not verifier completion time.
    """
    from .c_scheduler import CDispatchReceipt,NativeCTaskRef
    if type(prior) is not NativeCTaskRef:
        return CDispatchReceipt("not_admitted","exact old execution required")
    k=(prior.profile_ref,prior.task_id)
    h=handoffs(owner).get(k)
    try:
        if (h is None or h.prior!=prior or h.phase not in ("release_pending","ready") or not h.job.done()
                or owner.current is not None or owner.planning is not None or owner.turn_busy()
                or owner.owner is not True or owner.closing or owner.stopping or owner.guard_tripped()
                or not matches_frame(frame,identity) or not retained(owner.ring,frame)
                or identity.owner_generation!=prior.owner_generation
                or identity.epoch!=h.seed.binding.frame_identity.epoch
                or identity.frame_seq<=h.seed.binding.frame_identity.frame_seq
                or identity.captured_ns<=h.seed.binding.frame_identity.captured_ns
                or owner.fresh_after is not None and frame.t<=owner.fresh_after
                or owner.frame_hold(frame) is not None
                or not all(callable(f) for f in (release_current,observation_current))):
            return CDispatchReceipt("awaiting_readback","old execution release or actual observation not established",prior)
        from .native_handoff_wire import native_required,native_channel
        lane=native_channel(owner)
        if native_required(owner) and not h.cooperative and (lane is None or not lane.release_current(h,frame,identity)):
            return CDispatchReceipt("awaiting_readback","strict actual native release receipt/frame missing",prior)
        args=(prior,h.seed,h.job,frame,identity,owner)
        if release_current(*args) is not True or observation_current(*args) is not True:
            return CDispatchReceipt("awaiting_readback","native release/provider or observation unknown",prior)
        if h.cooperative:
            from .c2_quiescence import idle_issue,ledger_issue
            if not h.seed.action_ledger.ready or idle_issue(owner) is not None or ledger_issue(h.seed) is not None:
                return CDispatchReceipt("awaiting_readback","actual cooperative input settlement unavailable",prior)
        elif native_required(owner):
            ledger=h.seed.action_ledger
            if ledger.incomplete:
                return CDispatchReceipt("awaiting_readback","old native command ledger incomplete",prior)
            if ledger.unresolved:
                # Caller supplies exact independent per-action VerifiedReadback
                # witnesses on this already retained frame, only for ambiguous
                # old sends; never ask a blanket score for every normal step.
                proofs=effect_current(*args,ledger.unresolved) if callable(effect_current) else None
                if not ledger.reconcile(frame,identity,proofs):
                    return CDispatchReceipt("awaiting_readback","old native action effect unverified",prior)
        elif not callable(effect_current) or effect_current(*args) is not True:
            return CDispatchReceipt("awaiting_readback","legacy old effect unknown",prior)
        if (observation_current(*args) is not True
                or handoffs(owner).get(k) is not h or h.phase not in ("release_pending","ready") or not h.job.done()
                or native_required(owner) and not h.cooperative and (lane is None or not lane.release_current(h,frame,identity))
                or owner.current is not None or owner.planning is not None or owner.turn_busy()
                or owner.owner is not True or owner.stopping or owner.closing or owner.mode!="drive"
                or not matches_frame(frame,identity) or not retained(owner.ring,frame)
                or owner.fresh_after is not None and frame.t<=owner.fresh_after
                or owner.frame_hold(frame) is not None or owner.guard_tripped()):
            return CDispatchReceipt("awaiting_readback","native release or old effect unknown; no new action",prior)
        h.barrier=identity
        h.phase="ready"
        return CDispatchReceipt("ready_to_reobserve","actual old release/effect independently reviewed; fresh route required",prior)
    except Exception:
        return CDispatchReceipt("awaiting_readback","old execution outcome unverified",prior)

def handoff_admission(owner,binding,relation,*,execution=None):
    """Additional local admission before actual C scheduler allocates or adopts.

    Unknown release/effect blocks native input on this owner, never A/D.
    For resumed same task, Host must re-route the exact deferred final with a
    new request, real latest/current frame at least as fresh as readback.
    """
    hs=handoffs(owner)
    if any(h.phase!="ready" for h in hs.values()):
        return False,"old native release/effect pending; preserve final"
    x=binding if execution is None else execution
    h=hs.get(key(x))
    from .native_handoff_wire import native_required
    if native_required(owner) and hs and h is None:
        return False,"another exact native handoff owns the input pause; preserve final"
    if h is None:return True,""
    if native_required(owner) and not h.seed.action_ledger.ready:
        return False,"old native action ledger remains unresolved"
    i=binding.frame_identity
    latest=h.latest_update
    if (latest is None or binding.request_id==h.prior.request_id or binding.request_id in h.retired_requests
            or i is None or h.barrier is None or i.epoch!=h.barrier.epoch
            or i.frame_seq<h.barrier.frame_seq or i.captured_ns<h.barrier.captured_ns
            or not latest.matches(binding,relation,execution=x)):
        return False,"deferred final must be newly routed on actual readback/current frame"
    return True,""

def consume_handoff(owner,binding,relation,*,execution=None):
    """Only after the caller has scheduled the legitimate new original job."""
    x=binding if execution is None else execution
    ok,_=handoff_admission(owner,binding,relation,execution=x)
    if not ok:return False
    h=handoffs(owner).get(key(x))
    from .native_handoff_wire import native_required,native_channel
    if h is not None and native_required(owner) and not h.cooperative:
        lane=native_channel(owner)
        if lane is None or lane.consumed(h) is not True:return False
    handoffs(owner).pop(key(x),None)
    return True
