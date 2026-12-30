"""Native pre-POST readiness for an already model-selected C3 goal.

No model call, task allocation, arbitrary command, guessed release, or new
user permission. Host may re-probe locally on native frame notifications;
only actual old-owner idle/held/release and mapped current observation can
permit fresh visual planning. The original final physical gate is unchanged.
"""
from __future__ import annotations
import asyncio,time
from dataclasses import asdict
from copy import deepcopy
from .active_c_handoff import handoffs
from .c2_quiescence import idle_issue,held_issue,ledger_issue
from .c3_physical_release import PhysicalRelease
from .native_frame_factory import native_factory
from .action_ledger import CMD_ID


def _key(h):
    g=h["direct_grant"]
    return (h["authority_epoch"],h["owner_generation"],h["utterance_id"],h["text_hash"],g["c3_intent_plan"],g.get("c3_voice_generation"))

class IntentReleaseProbe:
    transition="replace"  # internal FIXED physical cleanup only; no logical replacement claim
    def __init__(self,rt,old,h):
        self.runtime=rt;self.old=old
        self.old_permit,self.prior,self.job,self.seed=old
        self.header=deepcopy(h);self.key=_key(h)
        self.deadline=h["deadline_ns"]
        self.physical_release=None
    def live(self):
        try:
            rt=self.runtime;g=self.header["direct_grant"]
            return (getattr(rt,"_c3_intent_probe",None) is self and rt.live()
                    and g.get("c3_intent_generation")==rt._c3_intent_generation
                    and rt._c2_last_transfer==self.old and rt.scope_epoch==self.header["authority_epoch"]
                    and rt.scope_key==rt.key(self.header,g) and time.monotonic_ns()<self.deadline
                    and (self.header["source"]!="voice" or g.get("c3_voice_generation")==rt._c3_voice_generation))
        except Exception:return False


def _old_exact(rt,old,h):
    try:
        o=rt.owner;p,ref,j,s=old;g=h["direct_grant"]
        task=o.tasks.get(ref.native_task_id)
        return (p.phase=="retired" and p.native_ref==ref and p.binding is s.binding and s._owner is o and s._cancelled.is_set()
                and rt.executing is None and o.job is j and j.done() and (j.cancelled() or j.exception() is None)
                and getattr(o,"_kouwen_active_c_seed",None) is None and getattr(o,"_kouwen_active_c_job",None) is None
                and o._kouwen_c_native.get((ref.profile_ref,ref.task_id))==ref and ref.matches(s.execution,s._native_id)
                and s.binding.authority_epoch==h["authority_epoch"] and rt.key(p.header,p.grant)==rt.key(h,g)
                and s._c3_goal is not None and s._c3_goal.selection is rt.selection
                and task is not None and task.status in ("queued","done")
                and not any(type(k) is str and CMD_ID.fullmatch(k) for k in o.pending))
    except Exception:return False


def retained_plan_ready(rt,h,identity):
    """Return (ready, actual fixed release witness or None).

    A cheap local readiness probe can repeat; model reservation/POST cannot
    begin until positively ready. A given sealed goal has at most ONE new
    cleanup attempt; another explicit user goal can initiate a new one.
    """
    try:
        g=h["direct_grant"];o=rt.owner;f=native_factory(o)
        relation=g["c3_intent_plan"]
        if f is None or f.latest_fresh(3_000_000_000)!=identity or idle_issue(o) is not None or handoffs(o) or rt.executing is not None:return False,None
        frame=f.latest_frame
        old=rt._c2_last_transfer
        if old is None:return (relation=="new" and held_issue(o) is None),None
        if not _old_exact(rt,old,h):return False,None
        p,ref,j,s=old;task=o.tasks.get(ref.native_task_id)
        closing=relation=="new" and task.status=="queued"
        if closing:
            # Host may never have learned the old claim. Only a newer sealed
            # goal may close this exact superseded park after real release.
            park=getattr(s,"_c3_user_pause",None)
            parked=(park is not None and park.superseding and park.state in ("paused","unknown")
                    and park.seed is s and park.ref==ref and park.job is j and park.current())
            # A selected goal can also have naturally paused (for example
            # after an unconfirmed display-only command). Its exact retired
            # queued row is safe to close for a genuinely newer model goal
            # without requiring a second, artificial cooperative park.
            naturally_paused=(s._c3_goal.state=="paused" and getattr(s,"_c3_terminal_status",None)=="goal_paused")
            if not ((parked or naturally_paused) and rt._c3_new_goal is None and h["task_id"]!=ref.task_id
                    and type(g.get("c3_intent_generation")) is int
                    and type(p.grant.get("c3_intent_generation")) is int
                    and g["c3_intent_generation"]==rt._c3_intent_generation
                    and g["c3_intent_generation"]>p.grant["c3_intent_generation"]):
                return False,None
        elif relation!="new" and (g.get("prior_c")!=asdict(ref)
                or getattr(s,"_c3_terminal_status",None) not in ("unknown","goal_paused")):
            return False,None
        # No new proposal may overtake a physical release worker, even a
        # positive held report arriving while the release ACK is pending.
        release=getattr(rt,"_c3_physical_recovery",None)
        if release is not None and release.worker is not None and not release.worker.done():return False,None
        probe=getattr(rt,"_c3_intent_probe",None)
        if probe is None or probe.key!=_key(h) or probe.old!=old:
            probe=IntentReleaseProbe(rt,old,h);rt._c3_intent_probe=probe
        else:probe.deadline=h["deadline_ns"]
        # The old capture and current bound frame prove exact scope/map,
        # not that old bytes/content remain unchanged or the goal succeeded.
        witness=PhysicalRelease(probe)
        floor=getattr(s._proof,"identity",None) or s.binding.frame_identity
        last=max((a.native_clock.mono_ns for a in s.action_ledger.actions if a.native_clock is not None),default=floor.captured_ns)
        current=witness.frame_current(frame,identity) and identity.frame_seq>=floor.frame_seq and identity.captured_ns>=max(floor.captured_ns,last)
        # Old semantic/display evidence remains unresolved in its original
        # ledger. The *retired* physical lane needs checked physical ACKs
        # and current held-empty, never a successful old annotation/effect.
        settled=current and ledger_issue(s,retired_c3_input_only=True) is None
        if settled or release is not None and release.current(probe,frame,identity):
            if not settled:probe.physical_release=release
            if not closing:return True,None if settled else release
            # Reuse the original exact retirement. A subsequent fresh
            # reserve must independently pass readiness after closure.
            from .c3_new_goal import supersede_parked_goal,supersede_unknown_goal
            retire=(supersede_parked_goal if settled and (naturally_paused or park is not None and park.state=="paused")
                    else supersede_unknown_goal)
            asyncio.create_task(retire(probe))
            return False,None
        if probe.physical_release is not None:return False,None # already attempted this exact model goal
        if not current or getattr(s,"_c3_terminal_status",None) not in ("unknown","stopped","interrupted","goal_paused"):return False,None
        if not witness.idle_current():return False,None
        # Existing fixed native-owned input cleanup. Never replay old input
        # or falsify its ACK/effect. Reuse/adapt only actual release evidence.
        probe.physical_release=witness;rt._c3_physical_recovery=witness
        witness.worker=asyncio.create_task(witness.run())
        return False,None
    except Exception:return False,None


def intent_release_current(rt,permit,frame,identity):
    try:
        probe=getattr(rt,"_c3_intent_probe",None);release=permit._c3_intent_release
        return (release is not None and release is rt._c3_physical_recovery and probe is not None
                and probe.key==_key(permit.header) and probe.live()
                and _old_exact(rt,probe.old,permit.header) and release.current(probe,frame,identity))
    except Exception:return False


def tagged_new_ready(rt,permit,result):
    """Already model-selected NEW, after fresh verified planning only.

    Retire the exact prior logical unknown without inventing success.
    Supports a true prior for which the Host did not learn a physical ref,
    and keyboard/voice on the same reviewed selected-display scope.
    """
    try:
        if permit.grant.get("c3_intent_plan")!="new" or permit.accepted.get("relation")!="new" or not permit.request_current():return False
        old=rt._c2_last_transfer;o=rt.owner
        if old is None or not _old_exact(rt,old,permit.header) or handoffs(o) or rt._c3_new_goal is not None:return False
        p,ref,j,s=old;task=o.tasks.get(ref.native_task_id)
        if task.status!="done" or getattr(s,"_c3_terminal_status",None) not in ("unknown","verified","stopped","interrupted"):return False
        i=permit.binding.frame_identity;frame=result.lease.original_for_owner()
        probe=IntentReleaseProbe(rt,old,permit.header);checker=PhysicalRelease(probe)
        floor=getattr(s._proof,"identity",None) or s.binding.frame_identity
        last=max((a.native_clock.mono_ns for a in s.action_ledger.actions if a.native_clock is not None),default=floor.captured_ns)
        if not checker.frame_current(frame,i) or i.frame_seq<floor.frame_seq or i.captured_ns<max(floor.captured_ns,last):return False
        if not (ledger_issue(s,retired_c3_input_only=True) is None or intent_release_current(rt,permit,frame,i)):return False
        if getattr(s,"_c3_terminal_status",None)=="unknown":
            s._c3_goal.state="interrupted";s._c3_goal.reason="retained_model_goal_replaced_unknown"
            emit=getattr(s,"_kouwen_c_state_emit",None)
            if not callable(emit) or emit("interrupted") is not True:return False
        return True
    except Exception:return False
