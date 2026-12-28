"""Exact C progress from the existing native plan job and action ledger.

Original task.updated is NOT a visual outcome proof. Emit metadata only;
the full original task, command IDs, screenshots, notes, probabilities and
user text never cross this display-status seam.
"""
from dataclasses import asdict
import asyncio,math,time
from .active_c_handoff import handoffs
from .verified_readback import VerifiedReadback,native_clock_required


def watch_c(lane,entry,receipt):
    o=lane.session;ref=receipt.native_ref;job=receipt.job
    seed=getattr(o,"_kouwen_active_c_seed",None)
    try:
        b=seed.binding;rt=o._direct_owner_runtime;key=(b.profile_ref,b.task_id)
        if (seed._owner is not o or seed._native_id!=ref.native_task_id or not ref.matches(b,ref.native_task_id)
                or b is not entry.binding or o._kouwen_active_c_job is not job or o.job is not job
                or not isinstance(job,asyncio.Task) or ref!=o._kouwen_c_native.get(key)
                or getattr(seed,"_kouwen_progress",None) is not None):return False
    except (AttributeError,TypeError,ValueError):return False
    # Bind immutable shape before provider transfer; claim comes over this
    # exact original reply queue before the gated original plan can run.
    base=lane._reply(entry,"computer_state",route="C",native_ref=asdict(ref))
    header=entry.header;scope_key=rt.key(header,header["direct_grant"])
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
                lane._emit(dict(base,status=status))
                if metrics is not None and reserve_ns is not None:
                    label={"running":"taskRunning","verified":"taskVerified","stopped":"taskStopped",
                           "unknown":"taskUnknown","handoff":"taskHandoff"}.get(status)
                    if label is not None:metrics.count("native",label)
                    if status=="verified":metrics.sample("native","reserveToVerifiedTask",time.monotonic_ns()-reserve_ns)
        except Exception:pass
    def running():
        nonlocal started
        if not started and o.job is job and o.current==ref.native_task_id and o.planning is seed._brain:
            started=True;emit("running")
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
                emit("verified")
            # A planner killswitch may return "stopped" for an unacknowledged
            # or refused command, not a user Stop. Without a genuinely
            # cancelled original job that is still an UNKNOWN outcome.
            else:emit("unknown")
        except Exception:emit("unknown")
    seed._kouwen_progress=running
    job.add_done_callback(terminal)
    return True
