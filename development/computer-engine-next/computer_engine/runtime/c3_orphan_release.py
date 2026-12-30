"""Recover a prior native voice transfer the Host never learned.

No reconstructed Host ref/alias or execution grant. A plain independent NEW
model claim in the same or a newer authenticated voice generation can use
this owner's exact old retired, positively settled transfer. Only a newer
generation may initiate fixed release recovery when not yet positively
settled; the same generation is not another permission requirement. An unproved old release
cannot block cloud understanding, and cannot authorize a new physical post.
"""
import asyncio
from .c3_physical_release import PhysicalRelease
from .c3_voice_generation import generation_for
from .c2_quiescence import ledger_issue,idle_issue
from .action_ledger import CMD_ID
from .verified_readback import native_clock_required
from .chained_trial import is_c3_trial

class NativeOrphan:
    transition="replace" # internal cleanup only; no Host transition/token
    def __init__(self,rt,permit,old):
        self.runtime=rt;self.permit=permit;self.header=permit.header
        self.old_permit,self.prior,self.job,self.seed=old
        self.physical_release=None
        self.old=old
    def live(self):
        try:
            rt=self.runtime;o=rt.owner;p=self.permit;h=self.header;g=p.grant
            old=self.old_permit;ref=self.prior;s=self.seed;j=self.job
            before=generation_for(old);now=generation_for(p)
            return (is_c3_trial(rt.selection.c_trial) and rt.live()
                and p.request_current() is True and p.phase=="accepted" and p.accepted["route"]=="C"
                and p.accepted["relation"]=="new" and p.accepted["task_id"]==h["task_id"]
                and h.get("v")==2 and h["source"]=="voice"
                and type(before) is int and type(now) is int and before<=now==rt._c3_voice_generation
                and old.header["source"]=="voice" and old.header["authority_epoch"]==h["authority_epoch"]
                and rt.key(old.header,old.grant)==rt.key(h,g)==rt.scope_key
                and not ({"prior_c","c3_new_goal","c3_reobserve_new","c3_resume_suspended"}&set(g))
                and h["targets"] and len(h["targets"])==1 and h["targets"][0]["alias"]=="new"
                and h["targets"][0]["task_id"]==h["task_id"] and h["task_id"]!=ref.task_id
                and rt._c3_new_goal is None and rt._c2_last_transfer==self.old
                and old.phase=="retired" and old.native_ref==ref and old.binding is s.binding
                and s._owner is o and s._cancelled.is_set() and ref.matches(s.execution,s._native_id)
                and s._c3_goal is not None and s._c3_goal.selection is rt.selection
                and j.done() and (j.cancelled() or j.exception() is None)
                and rt.executing is None and o.job is j and idle_issue(o) is None
                and getattr(o,"_kouwen_active_c_seed",None) is None
                and getattr(o,"_kouwen_active_c_job",None) is None
                and o._kouwen_c_native.get((ref.profile_ref,ref.task_id))==ref
                and o.tasks.get(ref.native_task_id) is not None
                and o.tasks.get(ref.native_task_id).status=="done"
                and not any(type(k) is str and CMD_ID.fullmatch(k) for k in o.pending)
                and native_clock_required(o))
        except Exception:return False

    def mechanical_frame_current(self,frame,identity):
        if not self.live() or ledger_issue(self.seed,retired_c3_input_only=True) is not None:return False
        try:
            # Already settled old native ACKs are NOT visual success. A new
            # plain proposal may act only against a frame no earlier than
            # every posted input ACK and its original selected mapping.
            probe=PhysicalRelease(self)
            if not probe.frame_current(frame,identity):return False
            base=self.seed.binding.frame_identity
            last=max((a.native_clock.mono_ns for a in self.seed.action_ledger.actions
                      if a.native_clock is not None),default=base.captured_ns)
            return identity.frame_seq>=base.frame_seq and identity.captured_ns>=last
        except Exception:return False

    def retire_logical_unknown(self):
        # The old native row is already done, no new task is allocated. Keep
        # its exact unknown physical/semantic ledger; never forge success.
        s=self.seed
        if getattr(s,"_c3_terminal_status",None)=="unknown":
            s._c3_goal.state="interrupted"
            s._c3_goal.reason="new_model_goal_replaced_orphan"
            emit=getattr(s,"_kouwen_c_state_emit",None)
            if callable(emit):emit("interrupted")

def orphan_new_decision(runtime,permit,result):
    """Return (applicable, physically ready).

    On an exact orphan, a release-only check may be initiated by the already
    accepted independent NEW decision. It runs without retaining its stale
    click/typing plan. The next explicit NEW always gets a fresh model frame,
    and may use only independently proved current release.
    """
    old=runtime._c2_last_transfer
    if old is None:return False,False
    view=NativeOrphan(runtime,permit,old)
    if not view.live():return False,False
    def count(name):
        if runtime.metrics is not None:runtime.metrics.count("native",name)
    try:
        identity=permit.binding.frame_identity
        frame=result.lease.original_for_owner()
        if view.mechanical_frame_current(frame,identity):
            view.retire_logical_unknown();count("c3OrphanPriorSettled")
            return True,True
        # A same-activation orphan is recoverable only from existing
        # positive mechanical evidence. Do not widen the separate fixed
        # release-only repair to an unproved same-generation input state.
        if generation_for(view.old_permit)==generation_for(permit):
            count("c3OrphanReleaseUnconfirmed");return True,False
        release=getattr(runtime,"_c3_physical_recovery",None)
        if release is not None and release.current(view,frame,identity):
            view.retire_logical_unknown();count("c3OrphanRecovered")
            return True,True
        if release is not None and release.worker is not None and not release.worker.done():
            count("c3OrphanReleasePending");return True,False
        # If a checked release is already current but this proposal used an
        # earlier frame, retire it; the next fresh user final will reobserve.
        if release is not None and release.current(view):
            count("c3OrphanReleasePending");return True,False
        release=PhysicalRelease(view)
        if not release.idle_current():
            count("c3OrphanReleaseUnconfirmed");return True,False
        runtime._c3_physical_recovery=release
        release.worker=asyncio.create_task(release.run())
        count("c3OrphanReleasePending")
        return True,False
    except Exception:
        count("c3OrphanReleaseUnconfirmed");return True,False
