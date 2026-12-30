"""Exact C2 owner-local input quiescence. Never a visual effect proof."""
from time import monotonic_ns
from .verified_readback import command_clock,COMMAND_CLOCK_FIELD,finite_time,native_clock_required
from .chained_trial import is_c2_trial,is_c3_trial,is_chain_trial,C2_MAX_ACTIONS

def held_issue(owner,*,after_ns=0):
    """Original authenticated *positive* client.state, not absence of it."""
    try:
        if type(owner.state) is not dict or "held" not in owner.state:return "c2QuietNoHeldReport"
        if owner.state["held"]!=[]:return "c2QuietReportedHeld"
        if (not finite_time(owner.state_t) or owner.state_t<=0 or int(owner.state_t*1e9)<after_ns
                or not 0<=monotonic_ns()-int(owner.state_t*1e9)<=3_000_000_000):
            return "c2QuietStaleHeldReport"
        if owner.held:return "c2QuietLocalHeld"
        return None
    except Exception:return "c2QuietException"

def idle_issue(owner):
    try:
        if (owner.owner is not True or owner.local or owner.mode!="drive" or owner.consent is not True
                or owner.closing or owner.stopping or owner.guard_tripped() or owner.frames_held is not None):
            return "c2QuietScopeUnavailable"
        if (owner.current is not None or owner.planning is not None or owner.turn_busy()
                or owner.tasks.active() is not None or getattr(owner,"_selected_stop_id",None) is not None):
            return "c2QuietOwnerBusy"
        return None
    except Exception:return "c2QuietException"

def ledger_issue(seed,*,retired_c3_input_only=False):
    """The same original WireSink records every possible C2 post first.
    ACK clocks prove returned native commands only. Effects never decide
    whether another independently authorized task is technically safe.
    """
    try:
        o=seed._owner;b=seed.binding;ledger=seed.action_ledger;actions=ledger.actions
        if not seed._c2 or ledger.incomplete or not native_clock_required(o):
            return "c2QuietLedgerIncomplete"
        goal=seed._c3_goal
        if goal is not None and goal.selection is not None and is_c3_trial(getattr(goal.selection,"c_trial",None)):
            # A selected C3 goal's full reviewed resources are not the old
            # four-action C2 slice. Every retained command still needs its
            # exact ACK below; earlier rows were compacted only after actual
            # settlement. Display marks have their own separate limit.
            from .c3_display_mark import MAX_GOAL_MARKS
            if (not 0<=ledger.input_count<=goal.max_actions or not 0<=ledger.display_count<=MAX_GOAL_MARKS
                    or sum(not a.cleanup for a in actions)>ledger.input_count+ledger.display_count):
                return "c2QuietLedgerIncomplete"
        else:
            if sum(not a.cleanup for a in actions)>C2_MAX_ACTIONS+(1 if goal is not None else 0):
                return "c2QuietLedgerIncomplete"
            if goal is not None and ledger.input_count>goal.max_actions:return "c2QuietLedgerIncomplete"
        if not actions:
            if seed._sent or seed._action is not None or ledger._observed_input:return "c2QuietLedgerIncomplete"
            return held_issue(o)
        if not any(not a.cleanup for a in actions):return "c2QuietLedgerIncomplete"
        latest=0
        for a in actions:
            # Only the already retired exact old C3 goal/new input
            # admission may ignore unresolved display-only ink. This
            # native overlay lane never held physical keys/buttons.
            # Its semantic/display result remains unknown; active resume
            # and whole-goal verification use the original strict ledger.
            if retired_c3_input_only and a.display_only:
                if (goal is None or goal.selection is None or not is_c3_trial(getattr(goal.selection,"c_trial",None))
                        or a.cleanup):return "c2QuietLedgerIncomplete"
                continue
            stamp=a.native_clock
            if not ledger.settled_native_result(a) or not finite_time(a.native_at) or a.conflict or a.cancelled:
                return "c2QuietAckUnsettled"
            if (stamp is None or a.source.epoch!=b.frame_identity.epoch or a.source.mapping!=b.frame_identity.mapping
                    or not command_clock({COMMAND_CLOCK_FIELD:{"clock_ref":stamp.clock_ref,"mono_ns":stamp.mono_ns}},
                                         a.source,required=True)[0]):
                return "c2QuietAckClock"
            latest=max(latest,stamp.mono_ns)
        if seed._brain.gate.held:return "c2QuietLocalHeld"
        return held_issue(o,after_ns=latest)
    except Exception:return "c2QuietException"

def new_c_issue(runtime,permit):
    """Check actual original previous transfer, even after lost UI outcome.
    This permits only a *new explicit* request; no old frame, task or retry.
    """
    try:
        o=runtime.owner
        if (not is_chain_trial(runtime.selection.c_trial) or permit.runtime is not runtime
                or permit.owner is not o or permit.phase!="accepted" or not permit.request_current()
                or runtime.executing is not None or not runtime.live()):
            return "c2QuietPermitUnavailable"
        issue=idle_issue(o)
        if issue:return issue
        old=runtime._c2_last_transfer
        if old is None:return held_issue(o) # actual initial authenticated state
        previous,ref,job,seed=old
        if (previous is permit or previous.runtime is not runtime or previous.owner is not o
                or previous.phase!="retired" or previous.native_ref!=ref or previous.binding is not seed.binding
                or seed._owner is not o or seed._native_id!=ref.native_task_id
                or not ref.matches(seed.execution,ref.native_task_id)
                or o._kouwen_c_native.get((ref.profile_ref,ref.task_id))!=ref
                or not job.done() or (not job.cancelled() and job.exception() is not None)
                or getattr(o,"_kouwen_active_c_seed",None) is not None
                or getattr(o,"_kouwen_active_c_job",None) is not None):
            return "c2QuietPriorUnretired"
        task=o.tasks.get(ref.native_task_id)
        if (task is None or task.status!="done" and not (
                is_c3_trial(runtime.selection.c_trial) and task.status=="queued"
                and seed._c3_goal is not None and seed._c3_goal.state=="paused")):
            return "c2QuietTaskUnavailable"
        slot=getattr(runtime,"_c3_new_goal",None)
        recovery=getattr(slot,"physical_release",None)
        if (is_c3_trial(runtime.selection.c_trial) and recovery is not None
                and slot.prior==ref and slot.transition=="replace"
                and permit.grant.get("c3_reobserve_new")==slot.token):
            # Only the distinct retained replacement, never resuming the
            # unknown old task or changing its action ledger/effect result.
            identity=permit.binding.frame_identity
            frame=permit.lease.original_for_owner()
            return None if recovery.current(slot,frame,identity) else "c3RecoveryObservationUnconfirmed"
        return ledger_issue(seed,retired_c3_input_only=is_c3_trial(runtime.selection.c_trial))
    except Exception:return "c2QuietException"
