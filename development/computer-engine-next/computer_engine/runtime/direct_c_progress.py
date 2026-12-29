"""Exact C progress from the existing native plan job and action ledger.

Original task.updated is NOT a visual outcome proof. Emit metadata only;
the full original task, command IDs, screenshots, notes, probabilities and
user text never cross this display-status seam.
"""
from dataclasses import asdict
import asyncio,math,time
from .active_c_handoff import handoffs
from .verified_readback import VerifiedReadback,native_clock_required,command_clock,COMMAND_CLOCK_FIELD,finite_time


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
    def emit(status):
        try:
            if (not lane._closed and o._first_ipc is lane and o.owner is True and o.ws is ws
                    and not o.closing and o._direct_owner_runtime is rt and rt.scope_epoch==header["authority_epoch"]
                    and rt.scope_key==scope_key and transfer._state=="released"):
                value=dict(base,status=status)
                if header.get("v")==2 and not valid_reply_wire(value):return
                lane._emit(value)
                if metrics is not None and reserve_ns is not None:
                    label={"running":"taskRunning","verified":"taskVerified","stopped":"taskStopped",
                           "unknown":"taskUnknown","retired_unknown":"taskRetiredUnknown","handoff":"taskHandoff"}.get(status)
                    if label is not None:metrics.count("native",label)
                    if status=="verified":metrics.sample("native","reserveToVerifiedTask",time.monotonic_ns()-reserve_ns)
        except Exception:pass
    def running():
        nonlocal started
        if not started and o.job is job and o.current==ref.native_task_id and o.planning is seed._brain:
            started=True;emit("running")
    def clean_unknown_retirement(ended,task,outcome,actions):
        # Exact completed lifecycle, not an assertion of visual effect.
        # Original failed planner records stopped in its task history; an
        # actual Stop first retires the transfer/cancels the job and cannot
        # set the normal-job retirement marker.
        try:
            from .chained_trial import is_c2_trial,C2_MAX_ACTIONS
            if (header.get("v")!=2 or base.get("target_alias")!="new" or not is_c2_trial(rt.selection.c_trial)
                    or not seed._c2 or not started or pending is None or pending.binding is not b
                    or pending.phase!="retired" or pending._normal_job_retired is not True
                    or pending.native_ref!=ref or rt.executing is not None or not rt.live()
                    or ended is not o.job or not ended.done() or ended.cancelled() or ended.exception() is not None
                    or o.current is not None or o.planning is not None or o.turn_busy()
                    or o.tasks.active() is not None or o.state.get("held")!=[] or o.held
                    or seed._brain.gate.held or task is None or task.status!="done"
                    or o.last_planned!=(task.id,seed._brain) or task.id in o.asked
                    or type(outcome) is not tuple or len(outcome)!=2
                    or outcome[0] not in ("unverified","max_turns","error","stopped")
                    or seed.action_ledger.incomplete or not native_clock_required(o)
                    or sum(not a.cleanup for a in actions)>C2_MAX_ACTIONS):
                return False
            # Empty original ledger is positive zero-post evidence only
            # for the normally retired, started, exact transferred job
            # above. Every actual C2 WireSink input records before its post.
            if not actions:
                return (not seed._sent and seed._action is None and not seed.action_ledger._observed_input)
            if not any(not a.cleanup for a in actions):return False
            for a in actions:
                stamp=a.native_clock
                if (a.native_ok is not True or not finite_time(a.native_at) or a.conflict or a.cancelled or stamp is None
                        or a.source.epoch!=b.frame_identity.epoch or a.source.mapping!=b.frame_identity.mapping
                        or not command_clock({COMMAND_CLOCK_FIELD:{"clock_ref":stamp.clock_ref,"mono_ns":stamp.mono_ns}},
                                             a.source,required=True)[0]):return False
            return True
        except Exception:return False

    def terminal(ended):
        seed._kouwen_progress=None
        # A later native revision can reuse the same native task number.
        # No late result may label that new revision.
        if ended is not job:return
        try:
            previous=handoffs(o).get(key)
            if (previous is not None and previous.job is job and previous.prior==ref
                    and previous.phase!="cancelled"):
                emit("handoff");return
            if ended.cancelled():emit("stopped");return
            if ended.exception() is not None or ref!=o._kouwen_c_native.get(key):
                emit("unknown");return
            task=o.tasks.get(ref.native_task_id)
            outcome=getattr(seed,"_kouwen_plan_outcome",None)
            proof=seed._proof;actions=seed.action_ledger.actions;cfg=seed._brain.cfg
            if (started and task is not None and task.status=="done" and o.last_planned==(task.id,seed._brain)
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
                if (direct_trial_source_allowed(getattr(getattr(rt,"selection",None),"c_trial",None),b.source) and len(actions)==1
                        and trial_scroll_command(seed.command) and rt.scope_epoch==header["authority_epoch"]
                        and rt.scope_key==scope_key and transfer._state=="released"):
                    rt.c1_verified_scroll=(rt.scope_epoch,rt.scope_key,proof.identity.epoch,
                        "down" if seed.command.args["dy"]>0 else "up")
                emit("verified")
            # A planner killswitch may return "stopped" for an unacknowledged
            # or refused command, not a user Stop. Without a genuinely
            # cancelled original job that is still an UNKNOWN outcome.
            elif clean_unknown_retirement(ended,task,outcome,actions):
                emit("retired_unknown")
            else:emit("unknown")
        except Exception:emit("unknown")
        finally:
            # Historical evidence may attest only this active one-shot
            # verification. The immutable completed outcome/ledger remains,
            # but the old evidence capability cannot authorize future work.
            if getattr(seed,"_effect_pin",None) is not None:seed._effect_pin=None
            if getattr(seed,"_c2",False):
                seed._c2_focus=None;seed._c2_candidate_focus=None;seed._c2_plan=None
    seed._kouwen_progress=running
    job.add_done_callback(terminal)
    return True
