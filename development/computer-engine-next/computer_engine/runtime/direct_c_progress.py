"""Exact C progress from the existing native plan job and action ledger.

Original task.updated is NOT a visual outcome proof. Emit metadata only;
the full original task, command IDs, screenshots, notes, probabilities and
user text never cross this display-status seam.
"""
from dataclasses import asdict
import asyncio,math,time
from .active_c_handoff import handoffs
from .verified_readback import VerifiedReadback,native_clock_required


def watch_c(lane,entry,receipt,*,claim_reply=None):
    o=lane.session;ref=receipt.native_ref;job=receipt.job
    seed=getattr(o,"_kouwen_active_c_seed",None)
    try:
        b=seed.binding;x=seed.execution;rt=o._direct_owner_runtime;key=(x.profile_ref,x.task_id)
        if (seed._owner is not o or seed._native_id!=ref.native_task_id or not ref.matches(x,ref.native_task_id)
                or b is not entry.binding or o._kouwen_active_c_job is not job or o.job is not job
                or not isinstance(job,asyncio.Task) or ref!=o._kouwen_c_native.get(key)
                or getattr(seed,"_kouwen_progress",None) is not None):return False
    except (AttributeError,TypeError,ValueError):return False
    # Bind immutable shape before provider transfer; claim comes over this
    # exact original reply queue before the gated original plan can run.
    header=entry.header
    if header.get("v")==2:
        from .multi_target_wire import valid_reply_wire,V2_BASE
        if (not valid_reply_wire(claim_reply) or claim_reply.get("op")!="claimed" or claim_reply.get("route")!="C"
                or claim_reply.get("native_ref")!=asdict(ref)
                or claim_reply.get("target_set_hash")!=header.get("target_set_hash")
                or claim_reply.get("receipt_hash") is None
                or any(claim_reply.get(k)!=entry.reserved.get(k) for k in V2_BASE-{"op"})):
            return False
        base={k:claim_reply[k] for k in V2_BASE|{"route","target_alias","execution_ref","receipt_hash","native_ref"}}
        base["op"]="computer_state"
    else:
        if claim_reply is not None:return False
        base=lane._reply(entry,"computer_state",route="C",native_ref=asdict(ref))
    scope_key=rt.key(header,header["direct_grant"])
    transfer=entry.execution_barrier
    # Optional observation of the actual exact original task's lifetime.
    # Captured before the original retained permit transfers: never derive
    # a completion from a scheduler enqueue, task.updated or raw ACK.
    pending=rt.pending
    metrics=getattr(rt,"metrics",None)
    reserve_ns=getattr(pending,"reserve_ns",None) if getattr(pending,"binding",None)==b else None
    ws=o.ws;started=False
    def emit(status,goal_feedback=None):
        try:
            if (not lane._closed and o._first_ipc is lane and o.owner is True and o.ws is ws
                    and not o.closing and o._direct_owner_runtime is rt and rt.scope_epoch==header["authority_epoch"]
                    and rt.scope_key==scope_key and transfer._state=="released"):
                value=dict(base,status=status)
                if goal_feedback is not None:
                    if status!="verified" or header.get("v")!=2:return False
                    value["goal_feedback"]=goal_feedback
                if header.get("v")==2 and not valid_reply_wire(value):return
                lane._emit(value)
                # One immutable receipt for the current V2 owner. Never hold
                # a plan, frame or action to resume from this reference.
                if header.get("v")==2 and rt.selection.c_trial is None:
                    rt.last_verified_v2=(ref,rt.scope_epoch,scope_key) if status=="verified" else None
                if seed._c3_goal is not None and seed._c3_goal.selection is rt.selection:
                    seed._c3_terminal_status=status
                if metrics is not None and reserve_ns is not None:
                    label={"running":"taskRunning","verified":"taskVerified","stopped":"taskStopped",
                           "unknown":"taskUnknown","retired_unknown":"taskRetiredUnknown","goal_paused":"taskGoalPaused","handoff":"taskHandoff"}.get(status)
                    if label is not None:metrics.count("native",label)
                    if status=="verified":metrics.sample("native","reserveToVerifiedTask",time.monotonic_ns()-reserve_ns)
                return True
        except Exception:pass
        return False
    def running():
        nonlocal started
        if not started and o.job is job and o.current==ref.native_task_id and o.planning is seed._brain:
            started=True;emit("running")
    def clean_unknown_retirement(ended,task,outcome,actions):
        # Only actual normal-job retirement can produce this UI evidence.
        # New explicit C admission separately rechecks the owner and ledger,
        # never depends on this historical outcome or on display delivery.
        def reject(label):
            if metrics is not None:metrics.count("native",label)
            return False
        try:
            from .chained_trial import is_c2_trial
            from .c2_quiescence import idle_issue,ledger_issue
            if not is_c2_trial(rt.selection.c_trial):return False
            if (header.get("v")!=2 or base.get("target_alias")!="new" or not seed._c2 or not started):
                return reject("c2QuietClaimUnavailable")
            if (pending is None or pending.binding is not b or pending.phase!="retired"
                    or pending._normal_job_retired is not True or pending.native_ref!=ref
                    or rt.executing is not None or not rt.live()):
                return reject("c2QuietPermitUnavailable")
            if (ended is not o.job or not ended.done() or ended.cancelled() or ended.exception() is not None):
                return reject("c2QuietPriorUnretired")
            issue=idle_issue(o)
            if issue:return reject(issue)
            if (task is None or task.status!="done" or o.last_planned!=(task.id,seed._brain)
                    or task.id in o.asked):
                return reject("c2QuietTaskUnavailable")
            if (type(outcome) is not tuple or len(outcome)!=2
                    or outcome[0] not in ("unverified","max_turns","error","stopped")):
                return reject("c2QuietOutcomeUnavailable")
            issue=ledger_issue(seed)
            return reject(issue) if issue else True
        except Exception:return reject("c2QuietException")

    def terminal(ended):
        seed._kouwen_progress=None
        # A later native revision can reuse the same native task number.
        # No late result may label that new revision.
        if ended is not job:return
        try:
            user_pause=getattr(seed,"_c3_user_pause",None)
            if user_pause is not None and user_pause.job is ended:
                return # actual cooperative worker reports release/park/unknown
            previous=handoffs(o).get(key)
            if (previous is not None and previous.job is job and previous.prior==ref
                    and previous.phase!="cancelled"):
                slot=getattr(rt,"_c3_new_goal",None)
                if slot is not None and slot.handoff is previous and slot.seed is seed:
                    def interrupted(actual):
                        from .c3_new_goal import _released_settled
                        return (actual is slot and slot.live() and slot.prior==ref and slot.job is job
                                and job.done() and o.current is None and o.planning is None
                                and _released_settled(slot) and emit("interrupted") is True)
                    seed._c3_interrupted_emit=interrupted
                emit("handoff");return
            if ended.cancelled():
                from .chained_trial import is_c3_trial
                if is_c3_trial(rt.selection.c_trial):
                    # A cancelled job is not a native mechanical release.
                    # No post remains only when original owner retired and
                    # positive held/ACK evidence independently permits it.
                    from .c2_quiescence import ledger_issue
                    from .action_ledger import CMD_ID
                    # Stop's current/stopping row may still be unwinding at
                    # the done callback. It owns no physical dispatch once
                    # the exact old job is done, seed vetoed, permit retired
                    # and original pending native command futures are gone.
                    # Admission of a later goal still checks full idle state.
                    exact_retired=(ended.done() and o.job is ended and o.current in (None,ref.native_task_id)
                        and o.planning is None and seed._cancelled.is_set() and rt.executing is None
                        and o._kouwen_c_native.get(key)==ref
                        and not any(type(k) is str and CMD_ID.fullmatch(k) for k in o.pending))
                    issue=ledger_issue(seed) if exact_retired else "c2QuietOwnerBusy"
                    if issue is not None:
                        if metrics is not None:metrics.count("native",issue)
                        emit("unknown");return
                emit("stopped");return
            if ended.exception() is not None or ref!=o._kouwen_c_native.get(key):
                if getattr(seed,"_c2",False) and metrics is not None:metrics.count("native","c2QuietTerminalMismatch")
                emit("unknown");return
            task=o.tasks.get(ref.native_task_id)
            outcome=getattr(seed,"_kouwen_plan_outcome",None)
            proof=seed._proof;actions=seed.action_ledger.actions;cfg=seed._brain.cfg
            goal=getattr(seed,"_c3_goal",None)
            witness=getattr(getattr(seed,"_direct_effect",None),"_goal_witness",None)
            if (goal is not None and goal.selection is rt.selection and goal.state=="completed"
                    and started and task is not None and task.status=="done" and o.last_planned==(task.id,seed._brain)
                    and task.id not in o.stopped and task.id not in o.asked and outcome==("done",None)
                    and witness is not None and witness.completed_observation() is True):
                emit("verified",witness.confirmed_feedback())
            elif (started and task is not None and task.status=="done" and o.last_planned==(task.id,seed._brain)
                    and task.id not in o.stopped and task.id not in o.asked
                    and type(outcome) is tuple and len(outcome)==2 and outcome[0]=="done"
                    and type(outcome[1]) in (int,float) and math.isfinite(outcome[1]) and 0<=outcome[1]<=1
                    and cfg.verify_done and type(proof) is VerifiedReadback and proof.binding is b and proof.ring is o.ring
                    and (not native_clock_required(o) or proof.ack_clock is not None)
                    and seed.action_ledger.ready and actions
                    and any(a.cmd_id==proof.command_id and a.effect==proof.identity for a in actions)):
                # Same owner/scope, original action ledger and independent
                # verified outcome. Store only a bounded direction fact for
                # understanding the person's next explicit request, never a
                # reusable coordinate, command or permission.
                from .first_decision import trial_scroll_command
                from .chained_trial import direct_trial_source_allowed
                if (seed._c3_goal is None and direct_trial_source_allowed(getattr(getattr(rt,"selection",None),"c_trial",None),b.source) and seed.action_ledger.input_count==1 and len(actions)==1
                        and trial_scroll_command(seed.command) and rt.scope_epoch==header["authority_epoch"]
                        and rt.scope_key==scope_key and transfer._state=="released"):
                    rt.c1_verified_scroll=(rt.scope_epoch,rt.scope_key,proof.identity.epoch,
                        "down" if seed.command.args["dy"]>0 else "up")
                emit("verified")
            # A planner killswitch may return "stopped" for an unacknowledged
            # or refused command, not a user Stop. Without a genuinely
            # cancelled original job that is still an UNKNOWN outcome.
            elif (getattr(seed,"_c3_goal",None) is not None and seed._c3_goal.selection is rt.selection
                    and seed._c3_goal.state=="paused" and task is not None and task.status=="queued"
                    and type(outcome) is tuple and outcome==("goal_paused",None)
                    and ended.done() and not ended.cancelled() and o.current is None and o.planning is None):
                def stop_paused():
                    # Exact original queued revision only. This closes a
                    # logical goal without claiming any old input effect.
                    try:
                        current=o.tasks.get(ref.native_task_id)
                        goal=seed._c3_goal
                        if (goal.state!="paused" or o.owner is not True or o.ws is not ws
                                or not job.done() or o.current is not None or o.planning is not None
                                or o._kouwen_c_native.get(key)!=ref
                                or current is None or current.status!="queued"):return None
                        closed=o.tasks.done(ref.native_task_id,reason="user stopped paused goal")
                        if closed is None or closed.status!="done":return None
                        goal.state="stopped";goal.reason="user_stopped_paused_goal"
                        seed.cancel();o.stopped.add(ref.native_task_id);o.asked.discard(ref.native_task_id)
                        seed._c3_paused_stop=None
                        emit("stopped")
                        async def publish():
                            try:await o.publish_tasks(ref.native_task_id)
                            except Exception:pass
                        return publish()
                    except Exception:return None
                seed._c3_paused_stop=stop_paused
                emit("goal_paused")
            elif clean_unknown_retirement(ended,task,outcome,actions):
                emit("retired_unknown")
            else:emit("unknown")
        except Exception:
            if getattr(seed,"_c2",False) and metrics is not None:metrics.count("native","c2QuietException")
            emit("unknown")
        finally:
            # Historical evidence may attest only this active one-shot
            # verification. The immutable completed outcome/ledger remains,
            # but the old evidence capability cannot authorize future work.
            if getattr(seed,"_effect_pin",None) is not None:seed._effect_pin=None
            if getattr(seed,"_c2",False):
                seed._c2_focus=None;seed._c2_candidate_focus=None;seed._c2_plan=None
    seed._kouwen_c_state_emit=emit
    seed._kouwen_progress=running
    job.add_done_callback(terminal)
    return True
