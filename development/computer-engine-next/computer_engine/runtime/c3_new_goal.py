"""One bounded retained independent C3 goal on the existing native owner.

No model, task allocation, input, or second scheduler. Exact initial proposal
is retired after Host retention. Queue observes the original task terminal;
replace freezes the exact original task then uses its strict native release.
A fresh request with the same retained final may acquire a new native task ID
only through the actual original C scheduler.
"""
from dataclasses import asdict
from copy import deepcopy
import asyncio,time
from .first_decision_ipc import digest,hex64,text_hash
from .chained_trial import is_c3_trial,C3_POINTER_CAPABILITY
from .c3_goal_slices import GoalSliceLifecycle
from .active_c_handoff import ActiveCHandoff,handoffs,_freeze_native_owner
from .native_handoff_wire import native_channel,native_required
from .c2_quiescence import idle_issue,ledger_issue

C3_NEW_HANDOFF_CAPABILITY="kouwen.c3.handoff-new.v1"
_FINAL_FIELDS=("profile_ref","project_ref","owner_generation","source","source_epoch","authority_epoch",
               "utterance_id","utterance_revision","task_id","revision","text_hash")

class PendingNewGoal:
    __slots__=("runtime","old_permit","prior","job","seed","header","token","deadline","transition",
               "goal","cancel_witness","state","handoff","worker","frame_floor","parked_for_new","prior_park_worker","physical_release")
    def __init__(self,rt,old,header,a,goal):
        self.runtime=rt;self.old_permit,self.prior,self.job,self.seed=old
        self.header=deepcopy(header);self.token=a["retained_final"];self.deadline=a["retained_goal_deadline_ns"]
        self.transition=a["transition"];self.goal=goal
        self.cancel_witness=None;self.state="retained";self.handoff=None;self.worker=None
        self.frame_floor=None;self.parked_for_new=False;self.prior_park_worker=None;self.physical_release=None
    def live(self):
        rt=self.runtime;o=rt.owner
        return (rt._c3_new_goal is self and self.state not in ("cancelled","expired","spent")
                and time.monotonic_ns()<self.deadline and rt.live() and rt._c2_last_transfer is not None
                and rt._c2_last_transfer[1:]==(self.prior,self.job,self.seed)
                and o._kouwen_c_native.get((self.prior.profile_ref,self.prior.task_id))==self.prior
                and (self.header["source"]!="voice" or self.header["direct_grant"].get("c3_voice_generation")==rt._c3_voice_generation)
                and rt.scope_epoch==self.header["authority_epoch"]
                and rt.scope_key==rt.key(self.header,self.header["direct_grant"]))
    def bind_cancel(self,header,reserved):
        from .multi_target_wire import V2_BASE,valid_reply_wire
        try:
            if (self.cancel_witness is not None or self.header!=header or not self.live()
                    or not valid_reply_wire(reserved) or reserved["op"]!="reserved"
                    or reserved["header_hash"]!=digest(header)):return False
            self.cancel_witness={k:reserved[k] for k in V2_BASE};self.cancel_witness["op"]="cancel"
            return True
        except Exception:return False
    def cancel(self,reason="cancelled"):
        if self.state in ("cancelled","spent","expired"):return False
        self.state=reason
        if self.runtime._c3_new_goal is self:self.runtime._c3_new_goal=None
        # Queue never stops its old goal. If replacement already froze it,
        # leave native lane frozen; do not claim release or replay anything.
        if self.handoff is not None and self.handoff.phase!="cancelled":
            self.handoff.phase="cancelled"
            lane=native_channel(self.runtime.owner)
            if lane is not None and lane.handoff is self.handoff:lane.close()
            task=self.handoff.freeze_worker
            if task is not None and self.job.done() and not task.done():task.cancel()
        if self.worker is not None and self.worker is not asyncio.current_task() and not self.worker.done():
            self.worker.cancel()
        return True
    def matches_fresh(self,header):
        try:
            g=header["direct_grant"]
            return (self.live() and self.state=="ready" and self.cancel_witness is not None
                    and g.get("c3_reobserve_new")==self.token and g.get("prior_c")==asdict(self.prior)
                    and header["request_id"]!=self.header["request_id"] and all(header[k]==self.header[k] for k in _FINAL_FIELDS)
                    and g.get("c3_voice_generation")==self.header["direct_grant"].get("c3_voice_generation")
                    and len(header["targets"])==1 and header["targets"][0]["alias"]=="new"
                    and header["targets"][0]["task_id"]==self.header["task_id"]
                    and self.runtime.key(header,g)==self.runtime.scope_key)
        except Exception:return False
    def fresh_current(self,header,frame,identity):
        if not self.matches_fresh(header) or self.frame_floor is None:return False
        i=self.frame_floor
        if (identity is None or identity.epoch!=i.epoch or identity.mapping!=i.mapping
                or identity.frame_seq<i.frame_seq or identity.captured_ns<i.captured_ns):return False
        if self.physical_release is not None:
            return self.physical_release.current(self,frame,identity)
        if self.handoff is not None:
            lane=native_channel(self.runtime.owner)
            return lane is not None and lane.release_current(self.handoff,frame,identity)
        if self.parked_for_new:
            task=self.runtime.owner.tasks.get(self.prior.native_task_id)
            return (self.transition=="suspend" and self.seed._c3_goal.state=="paused"
                    and self.seed.action_ledger.ready and task is not None and task.status=="queued"
                    and idle_issue(self.runtime.owner) is None and ledger_issue(self.seed) is None)
        return True
    def consume(self):
        if self.runtime._c3_new_goal is not self or self.state!="ready":return False
        self.state="spent";self.runtime._c3_new_goal=None
        if self.physical_release is not None and getattr(self.runtime,"_c3_physical_recovery",None) is self.physical_release:
            self.runtime._c3_physical_recovery=None
        return True

def retain_new_goal(rt,permit,result,claim):
    try:
        o=rt.owner;old=rt._c2_last_transfer;h=permit.header;a=permit.accepted
        if (not is_c3_trial(rt.selection.c_trial)
                or h["direct_grant"].get("c3_new_goal") is not True
                or claim.proposal.transition not in ("queue","replace","suspend") or claim.proposal.transition!=a.get("transition")
                or claim.execution.revision!=1 or claim.execution.native_task_id is not None
                or claim.execution.task_id!=h["task_id"] or old is None or asdict(old[1])!=h["direct_grant"]["prior_c"]
                or old[3].binding.authority_epoch!=h["authority_epoch"]
                or old[3]._owner is not o
                or old[0].header["source"]=="voice" and h["source"]=="voice"
                   and old[0].grant.get("c3_voice_generation")!=h["direct_grant"].get("c3_voice_generation")
                   and not old[2].done()
                or old[1].task_id==h["task_id"] or not hex64(a.get("retained_final"))
                or type(a.get("retained_goal_deadline_ns")) is not int
                or not 0<a["retained_goal_deadline_ns"]-time.monotonic_ns()<=rt.selection.c3_max_seconds*1_000_000_000
                or permit.request_current() is not True or o._kouwen_c_native.get((old[1].profile_ref,old[1].task_id))!=old[1]
                or type(old[3]._c3_goal) is not GoalSliceLifecycle or old[3]._c3_goal.selection is not rt.selection
                or old[3]._c3_goal.state not in ("running","paused","completed","stopped","pause_pending","pause_unknown","interrupted")
                or C3_POINTER_CAPABILITY not in o.capabilities):
            return None
        if a["transition"]=="suspend":
            from .c3_suspended_goals import C3_SUSPEND_CAPABILITY,MAX_SUSPENDED_GOALS
            if (C3_SUSPEND_CAPABILITY not in o.capabilities or h["source"]!="voice" or old[3].binding.source!="voice"
                    or len(rt._c3_suspended)>=MAX_SUSPENDED_GOALS
                    or old[0].grant.get("c3_voice_generation")!=h["direct_grant"].get("c3_voice_generation")):return None
        # Selected C3 replacement uses its actual cancellable cooperative
        # park, not a persistent native handoff pause. Earlier strict native
        # handoff protocol remains available to its original legacy paths.
        # A rapid independent new final can supersede a previously
        # retained same-goal revision while its single original park is
        # still settling. Transfer no old action or physical authority.
        prior_h=handoffs(o).get((old[1].profile_ref,old[1].task_id))
        previous_slot=rt._c3_new_goal
        shared_worker=None
        if previous_slot is not None:
            if (a["transition"]!="replace" or previous_slot.transition!="replace"
                    or not previous_slot.live() or previous_slot.prior!=old[1]
                    or previous_slot.job is not old[2] or previous_slot.seed is not old[3]
                    or previous_slot.handoff is not None):return None
            shared_worker=previous_slot.prior_park_worker
        if old[3]._c3_goal.state=="pause_pending" and shared_worker is None and prior_h is None:
            park=getattr(old[3],"_c3_user_pause",None)
            if (a["transition"]=="replace" and park is not None and park.seed is old[3]
                    and park.ref==old[1] and park.job is old[2] and park.state=="pending"
                    and isinstance(park.worker,asyncio.Task) and park.current()):
                shared_worker=park.worker
        if old[3]._c3_goal.state=="pause_pending" and shared_worker is None:
            if (a["transition"] not in ("replace","suspend") or prior_h is None or not prior_h.cooperative
                    or prior_h.seed is not old[3] or prior_h.prior!=old[1] or prior_h.job is not old[2]
                    or prior_h.freeze_worker is None):return None
        if prior_h is not None and a["transition"] in ("replace","suspend"):
            if not prior_h.cooperative or prior_h.seed is not old[3] or prior_h.prior!=old[1] or prior_h.job is not old[2] or prior_h.freeze_worker is None:return None
        slot=PendingNewGoal(rt,old,h,a,result.decision.goal)
        if not result._adoption.acquire(blocking=False):return None
        result.lease.cancel() # the old-view proposed new input is NEVER adopted
        if prior_h is not None and a["transition"] in ("replace","suspend"):
            from .active_c_handoff import cancel_cooperative_candidate
            slot.prior_park_worker=prior_h.freeze_worker
            if not cancel_cooperative_candidate(o,prior_h):return None
        if previous_slot is not None:
            if not previous_slot.cancel():return None
            if rt.metrics is not None:rt.metrics.count("native","c3ReplaceSuperseded")
        slot.prior_park_worker=shared_worker or slot.prior_park_worker
        rt._c3_new_goal=slot
        # Fence the original task synchronously on successful replacement
        # claim. Host may now release its local speech hold: the prior seed
        # is retired before any subsequent physical command can be posted.
        # One actual park worker belongs to the old job, not its newest
        # candidate. Rapid replacement must not cancel that physical cleanup.
        if slot.transition=="replace" and not slot.job.done() and slot.prior_park_worker is None:
            from .c3_voice_control import begin_suspend
            park=begin_suspend(rt,slot)
            if park is None:
                slot.cancel()
                return None
            slot.prior_park_worker=asyncio.create_task(park)
        if old[3]._c3_goal.state=="paused" and rt.metrics is not None:rt.metrics.count("native","c3ParkedNewRetained")
        return slot
    except Exception:return None

def _released_settled(slot):
    # Exact checked native RELEASE is the current no-held evidence during a
    # frozen native lane. The rolling client.state reporter may legitimately
    # pause. All actual posted ledger entries must still have strict ACKs.
    from .verified_readback import command_clock,COMMAND_CLOCK_FIELD,finite_time
    o=slot.runtime.owner;s=slot.seed;l=s.action_ledger
    lane=native_channel(o)
    if (lane is None or lane.handoff is not slot.handoff or lane.evidence is None
            or lane.evidence.status!="released" or l.incomplete or o.held or s._brain.gate.held):
        return False
    for a in l.actions:
        c=a.native_clock
        if (not l.settled_native_result(a) or a.cancelled or a.conflict or not finite_time(a.native_at)
                or c is None or a.source.epoch!=s.binding.frame_identity.epoch
                or a.source.mapping!=s.binding.frame_identity.mapping
                or not command_clock({COMMAND_CLOCK_FIELD:dict(clock_ref=c.clock_ref,mono_ns=c.mono_ns)},
                                     a.source,required=True)[0]):
            return False
    return bool(l.actions) or (not s._sent and s._action is None and not l._observed_input)

async def supersede_parked_goal(slot):
    """Only an already confirmed, actually settled parked old goal can be
    logically closed for an independent new goal. No old command is replayed
    and no completion is inferred. A user's own pause followed by a new
    independent goal supersedes the park even when the model chose queue;
    a resource pause still requires explicit replace."""
    try:
        rt=slot.runtime;o=rt.owner;old=slot.seed;goal=old._c3_goal;ref=slot.prior
        park=getattr(old,"_c3_user_pause",None)
        user_park=(park is not None and park.seed is old and park.ref==ref
                   and park.job is slot.job and park.state=="paused" and park.current())
        task=o.tasks.get(ref.native_task_id)
        if (not slot.live() or goal.selection is not rt.selection or goal.state!="paused"
                or getattr(old,"_c3_terminal_status",None)!="goal_paused"
                or slot.transition!="replace" and not user_park
                or task is None or task.status!="queued" or not slot.job.done()
                or o.job is not slot.job or rt.executing is not None or slot.old_permit.phase!="retired"
                or handoffs(o) or idle_issue(o) is not None
                or not (prior_release_current(slot) if slot.transition=="replace" else
                        old.action_ledger.ready and ledger_issue(old) is None)):return None
        # The existing exact parked Stop seam, not a synthetic task.done or
        # a fabricated native release. This closes a logical goal only.
        stopped=rt.stop_paused_goal(ref.native_task_id)
        if stopped is None:return None
        await stopped
        task=o.tasks.get(ref.native_task_id)
        if (not slot.live() or task is None or task.status!="done"
                or goal.state!="stopped" or getattr(old,"_c3_terminal_status",None)!="stopped"
                or rt.executing is not None or idle_issue(o) is not None
                or not (prior_release_current(slot) if slot.transition=="replace" else
                        old.action_ledger.ready and ledger_issue(old) is None)):return None
        if rt.metrics is not None:rt.metrics.count("native","c3ParkedGoalStopped")
        return time.monotonic_ns()
    except asyncio.CancelledError:raise
    except Exception:return None

async def supersede_unknown_goal(slot):
    """Close an unknown historical goal only on exact mechanical retirement.

    Unknown semantic outcome is neither success nor an input veto. The new
    model-authenticated replacement may retire the old *logical* goal, but
    still requires exact original job/permit, released native state, all
    posted ACKs, and a new captured frame before its own physical proposal.
    """
    try:
        rt=slot.runtime;o=rt.owner;s=slot.seed;goal=s._c3_goal;ref=slot.prior
        task=o.tasks.get(ref.native_task_id)
        if (slot.transition!="replace" or not slot.live()
                or getattr(s,"_c3_terminal_status",None) not in (
                    ("unknown","goal_paused") if slot.physical_release is not None else ("unknown",))
                or goal.selection is not rt.selection or s.binding.authority_epoch!=slot.header["authority_epoch"]
                or slot.old_permit.phase!="retired" or rt.executing is not None
                or not slot.job.done() or (not slot.job.cancelled() and slot.job.exception() is not None)
                or o.job is not slot.job or getattr(o,"_kouwen_active_c_seed",None) is not None
                or getattr(o,"_kouwen_active_c_job",None) is not None or handoffs(o)
                or task is None or task.status not in ("done","queued")
                or idle_issue(o) is not None or not prior_release_current(slot)):
            if rt.metrics is not None:rt.metrics.count("native","c3ReplaceUnknownBlocked")
            return None
        emit=getattr(s,"_kouwen_c_state_emit",None)
        if not callable(emit):return None
        if task.status=="queued":
            # Exact original queued revision only, no additional operation.
            task=o.tasks.done(task.id,reason="unknown goal superseded")
            if task is None or task.status!="done":return None
        goal.state="interrupted";goal.reason="superseded_unknown_goal"
        s._c3_paused_stop=None
        if emit("interrupted") is not True:return None
        if rt.metrics is not None:rt.metrics.count("native","c3ReplaceUnknownReleased")
        await o.publish_tasks(ref.native_task_id)
        return time.monotonic_ns()
    except asyncio.CancelledError:raise
    except Exception:return None


def prior_release_current(slot,frame=None,identity=None):
    if slot.physical_release is not None:
        return slot.physical_release.current(slot,frame,identity)
    # Suspend/queue preserve their historical full ledger and resumability.
    # Only an exact independent replacement retires the old semantics.
    return (ledger_issue(slot.seed,retired_c3_input_only=True) is None if slot.transition=="replace"
            else slot.seed.action_ledger.ready and ledger_issue(slot.seed) is None)

async def ensure_prior_release(slot):
    if prior_release_current(slot):return True
    if slot.transition!="replace" or getattr(slot.seed,"_c3_terminal_status",None) not in (
            "unknown","goal_paused","stopped","interrupted"):return False
    from .c3_physical_release import recover_for
    return await recover_for(slot)


async def observe_new_goal(o,header,receipt,emit):
    """Called after the exact private deferred reply is constructed."""
    rt=o._direct_owner_runtime;slot=rt._c3_new_goal
    status="unverified";frame_hash=None;matched=False
    try:
        if (slot is None or slot.header!=header or not slot.live() or slot.cancel_witness is None
                or receipt.get("transition")!=slot.transition or receipt.get("retained_final")!=slot.token
                or receipt.get("retained_goal_deadline_ns")!=slot.deadline):return
        matched=True
        slot.worker=asyncio.current_task()
        left=(slot.deadline-time.monotonic_ns())/1e9
        async with asyncio.timeout(left):
            old=slot.seed;goal=old._c3_goal;ref=slot.prior;closed_ns=None
            if slot.transition in ("suspend","replace") and (not slot.job.done() or slot.transition=="suspend" or slot.prior_park_worker is not None):
                from .c3_voice_control import begin_suspend
                if slot.prior_park_worker is not None:
                    # Exactly the same original already-running park worker.
                    # Never make a second release attempt for this revision.
                    await asyncio.shield(slot.prior_park_worker)
                elif not slot.job.done():
                    park=begin_suspend(rt,slot)
                    if park is None:return
                    # Cancelling a new candidate cannot strand its old
                    # cooperative parking/settlement worker.
                    park_worker=asyncio.create_task(park)
                    await asyncio.shield(park_worker)
                await asyncio.sleep(0)
                if (not slot.live() or idle_issue(o) is not None or slot.old_permit.phase!="retired"
                        or not await ensure_prior_release(slot)):return
                terminal=getattr(old,"_c3_terminal_status",None)
                if terminal=="goal_paused" and slot.physical_release is not None:
                    closed_ns=await supersede_unknown_goal(slot)
                    if closed_ns is None:return
                elif terminal=="goal_paused":
                    task=o.tasks.get(ref.native_task_id)
                    if goal.state!="paused" or task is None or task.status!="queued":return
                    if slot.transition=="suspend":
                        if not old.action_ledger.ready:return
                        slot.parked_for_new=True
                        closed_ns=time.monotonic_ns()
                    else:
                        closed_ns=await supersede_parked_goal(slot)
                        if closed_ns is None:return
                elif terminal=="unknown":
                    closed_ns=await supersede_unknown_goal(slot)
                    if closed_ns is None:return
                elif terminal not in ("verified","stopped","interrupted"):return
                # A naturally completed old task is not fabricated into a
                # suspended entry; a fresh new goal may follow actual release.
            else:
                # A queue never cancels old. Replace racing a normal terminal
                # also preserves that native outcome instead of relabeling.
                if not slot.job.done():
                    try:await asyncio.shield(slot.job)
                    except asyncio.CancelledError:
                        if asyncio.current_task().cancelling() or not slot.job.done():raise
                await asyncio.sleep(0) # original terminal/retire callbacks
                if not slot.live() or idle_issue(o) is not None or slot.old_permit.phase!="retired":return
                if not await ensure_prior_release(slot):return
                if getattr(old,"_c3_terminal_status",None)=="goal_paused" and slot.physical_release is not None:
                    closed_ns=await supersede_unknown_goal(slot)
                    if closed_ns is None:return
                elif getattr(old,"_c3_terminal_status",None)=="goal_paused":
                    if slot.transition!="replace":return # never close a parked old goal for queue
                    closed_ns=await supersede_parked_goal(slot)
                    if closed_ns is None:return
                elif getattr(old,"_c3_terminal_status",None)=="unknown":
                    closed_ns=await supersede_unknown_goal(slot)
                    if closed_ns is None:return
                elif getattr(old,"_c3_terminal_status",None) not in ("verified","stopped","interrupted"):
                    return
            if slot.transition=="replace" and closed_ns is None:
                closed_ns=time.monotonic_ns()
            from .native_frame_factory import native_factory
            f=native_factory(o);base=old.binding.frame_identity
            last=getattr(old._proof,"identity",None)
            if last is not None and last.epoch==base.epoch and last.mapping==base.mapping:
                base=last
            event=o._frame_meta_changed
            while slot.live() and f is not None:
                event.clear()
                i=f.latest_fresh(3_000_000_000);frame=f.latest_frame
                if (i is not None and i.epoch==base.epoch and i.mapping==base.mapping
                        and i.captured_ns>=base.captured_ns and i.frame_seq>=base.frame_seq
                        and (closed_ns is None or i.captured_ns>=closed_ns and i.frame_seq>base.frame_seq
                             and idle_issue(o) is None and prior_release_current(slot,frame,i))
                        and 0<=f.now_ns()-i.captured_ns<=3_000_000_000
                        and (slot.handoff is None or native_channel(o).release_current(slot.handoff,frame,i))):
                    slot.frame_floor=i;slot.state="ready"
                    if slot.handoff is not None:slot.handoff.phase="ready"
                    if closed_ns is not None and rt.metrics is not None:rt.metrics.count("native","c3ParkedNewReady")
                    status="ready";frame_hash=digest(asdict(i));break
                await event.wait()
    except asyncio.CancelledError:raise
    except Exception:pass
    finally:
        if matched and slot is not None and status!="ready":slot.cancel("expired" if time.monotonic_ns()>=slot.deadline else "cancelled")
        try:emit(dict(receipt,status=status,frame_hash=frame_hash))
        except Exception:pass
