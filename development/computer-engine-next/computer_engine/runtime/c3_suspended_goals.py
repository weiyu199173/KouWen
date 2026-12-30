"""Bounded logical stack of original, physically parked C3 goals.

Each entry is a retired original execution, never a runnable Brain, plan,
lease or a permission. Only a fresh exact current selected-display claim may
resume the top entry. No automatic scheduling or input.
"""
from dataclasses import dataclass,field,asdict
from .first_decision_ipc import hex64
from .chained_trial import is_c3_trial
from .c2_quiescence import idle_issue,ledger_issue

C3_SUSPEND_CAPABILITY="kouwen.c3.suspend.v2"
MAX_SUSPENDED_GOALS=16

@dataclass(slots=True,repr=False)
class SuspendedGoal:
    runtime:object=field(repr=False)
    token:str=field(repr=False)
    old:tuple=field(repr=False)
    frame_floor:object=field(repr=False)
    @property
    def ref(self):return self.old[1]
    @property
    def seed(self):return self.old[3]
    def scope_current(self):
        rt=self.runtime;s=self.seed;o=rt.owner
        try:
            return (rt.live() and C3_SUSPEND_CAPABILITY in o.capabilities
                and is_c3_trial(rt.selection.c_trial) and s._owner is o
                and s._c3_goal.selection is rt.selection
                and s.binding.source=="voice" and s.binding.authority_epoch==rt.scope_epoch
                and self.old[0].grant.get("c3_voice_generation")==rt._c3_voice_generation
                and rt.scope_key==rt.key(self.old[0].header,self.old[0].grant))
        except Exception:return False
    def parked(self,*,require_stack=True):
        try:
            rt=self.runtime;o=rt.owner;p,r,j,s=self.old;t=o.tasks.get(r.native_task_id)
            return (self.scope_current() and (not require_stack or self in rt._c3_suspended)
                    and p.runtime is rt and p.phase=="retired" and p.native_ref==r
                    and j.done() and s._cancelled.is_set() and r.matches(s.execution,s._native_id)
                    and s._c3_goal.state=="paused" and getattr(s,"_c3_terminal_status",None)=="goal_paused"
                    and o._kouwen_c_native.get((r.profile_ref,r.task_id))==r
                    and t is not None and t.status=="queued" and o.current!=t.id
                    and s.action_ledger.ready and not s._brain.gate.held)
        except Exception:return False
    def header_matches(self,header):
        try:
            rt=self.runtime;g=header["direct_grant"]
            return (rt._c3_suspended and rt._c3_suspended[-1] is self and self.parked()
                    and header["v"]==2 and header["source"]=="voice"
                    and g.get("c3_resume_suspended")==self.token and g.get("prior_c")==asdict(self.ref)
                    and g.get("c3_voice_generation")==self.old[0].grant.get("c3_voice_generation")==rt._c3_voice_generation
                    and header["authority_epoch"]==rt.scope_epoch and rt.key(header,g)==rt.scope_key
                    and header["owner_generation"]==self.ref.owner_generation)
        except Exception:return False
    def fresh(self,identity,latest):
        # Exact same actual selected screen/clock/mapping as BOTH old parked
        # and most recent physical task; no stale coordinate or lease reuse.
        try:
            floor=self.frame_floor
            last=getattr(latest[3]._proof,"identity",None) or latest[3].binding.frame_identity
            return (identity is not None and all(identity.epoch==f.epoch and identity.mapping==f.mapping
                    and identity.frame_seq>f.frame_seq and identity.captured_ns>f.captured_ns
                    for f in (floor,last)))
        except Exception:return False
    def close(self,*,shutdown=False):
        """Only close this queued logical goal. Never affect foreground I/O."""
        rt=self.runtime;o=rt.owner;r=self.ref;s=self.seed
        try:
            if self not in rt._c3_suspended:return None
            if not shutdown and not self.scope_current():return None
            task=o.tasks.get(r.native_task_id)
            if (s._owner is not o or not s._cancelled.is_set() or not self.old[2].done()
                    or o._kouwen_c_native.get((r.profile_ref,r.task_id))!=r or o.current==r.native_task_id
                    or task is None or task.status!="queued"):return None
            closed=o.tasks.done(task.id,reason="user ended suspended goal")
            if closed is None or closed.status!="done":return None
            rt._c3_suspended.remove(self)
            goal=s._c3_goal;goal.state="stopped";goal.reason="user_ended_suspended_goal"
            park=getattr(s,"_c3_user_pause",None)
            if park is not None:park.state="ended";park.progress=""
            s._c3_paused_stop=None;o.stopped.add(task.id);o.asked.discard(task.id)
            emit=getattr(s,"_kouwen_c_state_emit",None)
            if callable(emit):emit("stopped")
            async def publish():
                try:await o.publish_tasks(task.id)
                except Exception:pass
            return publish()
        except Exception:return None

def latest_physical_terminal(rt):
    try:
        last=rt._c2_last_transfer
        if (last is None or rt.executing is not None or idle_issue(rt.owner) is not None
                or last[0].phase!="retired" or not last[2].done()
                or last[3]._c3_goal.state not in ("completed","stopped")
                or getattr(last[3],"_c3_terminal_status",None) not in ("verified","stopped")
                or not last[3].action_ledger.ready or ledger_issue(last[3]) is not None):return None
        return last
    except Exception:return None

def select_resume(rt,header):
    try:
        entry=rt._c3_suspended[-1]
        latest=latest_physical_terminal(rt)
        if latest is not None and latest[1]!=entry.ref and entry.header_matches(header):return entry
    except Exception:pass
    return None

def commit_suspension(rt,slot):
    try:
        if (rt._c3_new_goal is not slot or slot.transition!="suspend" or slot.state!="ready"
                or slot.frame_floor is None or not hex64(slot.token)
                or len(rt._c3_suspended)>=MAX_SUSPENDED_GOALS
                or any(x.token==slot.token or x.ref==slot.prior for x in rt._c3_suspended)):
            return False
        # Before updating last physical transfer, the old actual retired
        # permit is still exact. New gated task has not posted anything.
        old=(slot.old_permit,slot.prior,slot.job,slot.seed)
        if rt._c2_last_transfer!=old:return False
        entry=SuspendedGoal(rt,slot.token,old,slot.frame_floor)
        if not entry.parked(require_stack=False):return False
        rt._c3_suspended.append(entry)
        return True
    except Exception:return False

def commit_resume(rt,permit):
    try:
        o=rt.owner;entry=permit._c3_resume_suspended
        if (entry is None or not rt._c3_suspended or rt._c3_suspended[-1] is not entry
                or not entry.scope_current() or not entry.seed.action_ledger.ready
                or entry.seed._c3_goal.state!="paused"
                or permit.grant.get("c3_resume_suspended")!=entry.token or permit.native_ref is None
                or permit.native_ref.native_task_id!=entry.ref.native_task_id
                or permit.native_ref.task_id!=entry.ref.task_id or permit.native_ref.revision!=entry.ref.revision+1
                or o._kouwen_c_native.get((entry.ref.profile_ref,entry.ref.task_id))!=permit.native_ref
                or o.current!=entry.ref.native_task_id or o.planning is not None
                or o.tasks.get(o.current) is None or o.tasks.get(o.current).status!="active"):
            return False
        rt._c3_suspended.pop()
        # Inactive seed still has a distinct archived historic execution.
        # Discard parked capability and live progress cursor only after
        # configuring the new original seed with the bounded observations.
        entry.seed._c3_paused_stop=None
        park=getattr(entry.seed,"_c3_user_pause",None)
        if park is not None:park.state="resumed";park.progress=""
        return True
    except Exception:return False
