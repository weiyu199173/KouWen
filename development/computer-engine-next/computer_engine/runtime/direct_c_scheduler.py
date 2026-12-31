"""Actual authenticated direct C -> original ComputerSession scheduler.

Private owner lane only: no renderer command, model-derived authority, new
scheduler, additional capture, second Brain, or raw/native input call.
First narrow live path accepts C/new on an actually selected display. A later
same-task final requires the existing Host's independently retained revision
and release/effect handoff, never a fabricated enqueue/readback witness.
"""
from __future__ import annotations
import asyncio,time
from dataclasses import asdict
from freefall.commands import Command
from freefall.server.dispatch import SessionBrain, WireGate, WireSink
from freefall.decide.structured import StructuredDecider
from .c_scheduler import CDispatchReceipt, CExecutionBarrier, NativeCTaskRef
from .first_decision import FirstDecisionResult,trial_scroll_command,_proposal_valid
from .scroll_trial import is_scroll_trial,scroll_trial_source_allowed
from .chained_trial import is_c2_trial,is_c3_trial,is_chain_trial,is_direct_trial,direct_trial_source_allowed,c2_command_allowed,c3_command_allowed,C2_MAX_ACTIONS,C3_POINTER_CAPABILITY,C3_POINTER_VERBS,c3_first_verbs
from .first_decision_ipc import FIELDS, digest, text_hash, valid_header, valid_direct_grant, valid_direct_accept
from .native_frame_factory import NativeFrameFactory, native_factory
from .unified_route import Binding, ClaimedDecision
from .direct_first_provider import CONFIGURATION, DirectFirstDeepSeekProvider
from .direct_action_effect import ActionEffectWitness
from .c3_display_mark import MARK_VERBS,available_verbs,mark_bounds,ANNOTATION_GRAMMAR

COORD = {"click":("x","y"),"double":("x","y"),"move":("x","y"),
         "drag":("x1","y1","x2","y2"),"scroll":("x","y"),
         "inspect":("x","y"),"circle":("x","y")}
SINGLE_DISPLAY = frozenset(("press","type","open","hold","release"))
NONACTING = frozenset(("say","done","note","task","wait"))
POINTER_FIRST = frozenset(("click","double","drag","scroll"))
OPEN_CAPABILITY = "kouwen.native.open.v1"


def _released_unknown_revision(runtime,permit,result,prior):
    """Fresh *same logical* revision after UNKNOWN retired old outcome.

    A model-selected continue/revise is not a replay of the earlier physical
    action. Require actual retired exact prior, positive Native ACK/held
    release, current captured scope/mapping and frame no earlier than every
    posted ACK. Explicit stopped/verified/interrupted goals never qualify.
    """
    try:
        from .c2_quiescence import new_c_issue
        from .active_c_handoff import handoffs
        from .c3_physical_release import PhysicalRelease
        old=runtime._c2_last_transfer;o=runtime.owner
        if (old is None or old[1]!=prior or permit.grant.get("prior_c")!=asdict(prior)
                or permit.accepted is None or permit.accepted.get("relation") not in ("continue","revise")
                or handoffs(o) or runtime._c3_new_goal is not None):return None
        old_permit,ref,job,seed=old;goal=seed._c3_goal
        from .c3_intent_readiness import intent_release_current
        i=permit.binding.frame_identity;frame=result.lease.original_for_owner()
        fixed=intent_release_current(runtime,permit,frame,i)
        if (goal is None or goal.selection is not runtime.selection or goal.state in ("completed","interrupted")
                or getattr(seed,"_c3_terminal_status",None)!="unknown"
                or seed.binding.authority_epoch!=permit.binding.authority_epoch
                or runtime.key(old_permit.header,old_permit.grant)!=runtime.key(permit.header,permit.grant)
                or o.last_planned!=(ref.native_task_id,seed._brain)
                or o.tasks.get(ref.native_task_id) is None or o.tasks.get(ref.native_task_id).status!="done"
                or not fixed and new_c_issue(runtime,permit) is not None):return None
        # Read-only view of the same checked native recovery frame criteria.
        from types import SimpleNamespace
        view=SimpleNamespace(runtime=runtime,old_permit=old_permit,prior=ref,job=job,seed=seed,header=permit.header)
        proof=PhysicalRelease(view);i=permit.binding.frame_identity;frame=result.lease.original_for_owner()
        floor=getattr(seed._proof,"identity",None) or seed.binding.frame_identity
        last=max((a.native_clock.mono_ns for a in seed.action_ledger.actions if a.native_clock is not None),default=floor.captured_ns)
        if (not proof.frame_current(frame,i) or i.frame_seq<floor.frame_seq or i.captured_ns<max(floor.captured_ns,last)):
            return None
        return old
    except Exception:return None

class DirectCScheduler:
    def __init__(self, owner):
        from .session import ComputerSession
        if not isinstance(owner,ComputerSession) or owner.owner is not True or owner.local or owner.ws is None:
            raise ValueError("actual authenticated native owner required")
        self.owner=owner
        self._ws=owner.ws

    def first_verbs(self,permit):
        """Original selected display grammar; capability never inferred from
        OS/model name or merely from the existence of an open parser."""
        from .direct_owner_bootstrap import DirectPermit
        try:
            o=self.owner;b=permit.binding;g=dict(permit.grant);f=native_factory(o)
            if (type(permit) is not DirectPermit or permit.owner is not o
                    or type(b) is not Binding or b.frame_identity is None
                    or not valid_direct_grant(g) or g["configuration"]!=CONFIGURATION
                    or g["screen"]!="selected-display" or g["input"]!="selected-display"
                    or not any(route=="C" for route,_ in g["allowed"])
                    or permit.request_current() is not True or o.ws is not self._ws
                    or not o.owner or o.local or o.closing or o.stopping or o.guard_tripped()
                    or o.mode!="drive" or o.consent is not True or "drive" not in o.modes
                    or o.capture_mode!="screen" or o.frames_held is not None
                    or type(f) is not NativeFrameFactory or f.generation!=b.owner_generation
                    or f.latest is None or f.latest.epoch!=b.frame_identity.epoch
                    or f.latest.mapping.display_ref!=str(o.display) or o.display not in o.displays):
                return frozenset()
            if is_direct_trial(permit.runtime.selection.c_trial):
                from .verified_readback import native_clock_required
                receipt=f.receipt_for(f.latest_frame)
                if (not direct_trial_source_allowed(permit.runtime.selection.c_trial,permit.header["source"]) or permit.header["v"]!=2
                        or not is_c3_trial(permit.runtime.selection.c_trial) and (
                            {tuple(r) for r in g["allowed"]}!={("A",None),("C","new")} or "prior_c" in g)
                        or receipt is None or receipt.source_kind!="x11_sync"
                        or receipt.target_signature!=g.get("target_signature") or not native_clock_required(o)):
                    return frozenset()
                if is_c3_trial(permit.runtime.selection.c_trial):
                    return c3_first_verbs(o.capabilities) if C3_POINTER_CAPABILITY in o.capabilities else frozenset()
                return frozenset({"click","scroll"}) if is_c2_trial(permit.runtime.selection.c_trial) else frozenset({"scroll"})
            verbs=POINTER_FIRST
            if set(o.displays)=={o.display}:
                verbs|=frozenset(("press","type"))
                if OPEN_CAPABILITY in o.capabilities:verbs|={"open"}
            return frozenset(verbs)
        except Exception:return frozenset()

    async def accept(self,result,claim,barrier,*,permit):
        from .direct_owner_bootstrap import DirectPermit
        from .c_execution import exact_c_coordinates
        from .multi_target_route import TargetClaim
        o=self.owner
        def reject(reason,status="not_admitted"):
            return CDispatchReceipt(status,reason)
        try:
            coords=exact_c_coordinates(result,claim) if type(result) is FirstDecisionResult else None
            if (type(permit) is not DirectPermit or permit.owner is not o
                    or type(result) is not FirstDecisionResult or coords is None or result.decision is None
                    or result.status!="completed" or result.session is not o
                    or type(barrier) is not CExecutionBarrier or not barrier.pending or barrier.bound):
                return reject("exact accepted direct C owner reservation required")
            d,b,x=coords
            if (type(b) is not Binding or permit.binding is not b or d.route!="C"
                    or x.dsh_session_ref is not None or b.dsh_session_ref is not None
                    or result.provider is not permit.provider
                    or type(result.provider) is not DirectFirstDeepSeekProvider
                    or result.lease is None or result.lease.binding is not b
                    or result.lease._ring is not o.ring or result.expected_brain is not None):
                return reject("wrong actual direct C model/frame reservation")
            h=dict(permit.header);g=dict(permit.grant);a=dict(permit.accepted)
            i=b.frame_identity
            if h.get("v")==2:
                from .multi_target_wire import valid_header as validate,valid_v2_direct_accept as validate_accept
                # Explicit target claim: preserve original request/frame
                # identity while selecting independently pre-bound task.
                proposal=result.target_proposal
                if proposal is None or proposal.route!="C" or proposal.decision is not d:
                    return reject("not the original v2 C proposal")
                if type(claim) is not TargetClaim and proposal.alias!="new":
                    return reject("old C needs exact selected execution claim")
            else:validate=valid_header;validate_accept=valid_direct_accept
            if (i is None or not validate(h) or not valid_direct_grant(g) or not validate_accept(a)
                    or h.get("direct_grant")!=g or g["configuration"]!=CONFIGURATION
                    or any(h.get(k)!=getattr(b,k) for k in FIELDS)
                    or h["text_hash"]!=text_hash(b.final_text)
                    or h["clock_ref"]!=i.clock_ref
                    or {k:v for k,v in a.items() if k not in {"retained_final","transition","retained_goal_deadline_ns"}}!={"route":"C","relation":d.relation,"task_id":x.task_id,
                            "revision":x.revision,"authority_epoch":b.authority_epoch,
                            "frame_hash":digest(asdict(i)),"configuration":g["configuration"],
                            "dsh_configuration":g["dsh_configuration"]}
                    or ["C",d.relation] not in g["allowed"] or permit.request_current() is not True
                    or not result.verbs or not result.verbs<=self.first_verbs(permit)):
                return reject("exact Host C relation/grant claim unavailable")
            # The existing C scheduler only supports full selected-display
            # Drive, not a window-limited session. Never widen the latter.
            if g["screen"]!="selected-display" or g["input"]!="selected-display":
                return reject("original selected-display input scope required")
            single_scroll=is_scroll_trial(permit.runtime.selection.c_trial)
            if single_scroll and (h["v"]!=2 or not scroll_trial_source_allowed(permit.runtime.selection.c_trial,h["source"]) or d.relation!="new"
                    or result.target_proposal.alias!="new" or "prior_c" in g
                    or result.verbs!=frozenset({"scroll"})
                    or not _proposal_valid(d,result.lease.original_for_owner(),result.space,result.verbs,
                                           c_trial=permit.runtime.selection.c_trial)):
                return reject("bounded trial admits only one original authorized scroll")
            c2=is_chain_trial(permit.runtime.selection.c_trial)
            c3=is_c3_trial(permit.runtime.selection.c_trial)
            if c2 and (h["v"]!=2 or not direct_trial_source_allowed(permit.runtime.selection.c_trial,h["source"])
                    or not c3 and (d.relation!="new" or result.target_proposal.alias!="new" or "prior_c" in g)
                    or c3 and (d.relation not in ("new","continue","revise")
                              or result.target_proposal.alias!=("new" if d.relation=="new" else "t1"))
                    or result.verbs!=(c3_first_verbs(o.capabilities) if c3 else frozenset({"click","scroll"})) or not result.lease.c2_target_bound
                    or not _proposal_valid(d,result.lease.original_for_owner(),result.space,result.verbs,
                                           c_trial=permit.runtime.selection.c_trial)):
                return reject("bounded C2 first pointer proposal unavailable")
            slot=None
            if c3 and result.target_proposal.transition is not None:
                from .c3_new_goal import retain_new_goal
                slot=retain_new_goal(permit.runtime,permit,result,claim)
                if slot is None:return reject("exact retained independent goal unavailable","owner_input_unavailable")
                return CDispatchReceipt("deferred","distinct retained goal; old input not reused")
            if c3 and "c3_reobserve_new" in g:
                slot=permit.runtime._c3_new_goal
                if (slot is None or d.relation!="new" or d.goal!=slot.goal
                        or not slot.fresh_current(h,result.lease.original_for_owner(),i)):
                    return reject("exact retained new goal observation unavailable","owner_input_unavailable")
            orphan_ready=False
            if c3 and slot is None:
                # A background exact old cleanup can still own the original
                # command lane. Cloud decisions already succeeded; do not
                # let a plain new/revision post ahead of release confirmation,
                # even if a positive held report arrived mid-cleanup.
                recovery=getattr(permit.runtime,"_c3_physical_recovery",None)
                worker=getattr(recovery,"worker",None)
                if worker is not None and not worker.done():
                    if permit.runtime.metrics is not None:permit.runtime.metrics.count("native","c3OrphanReleasePending")
                    return reject("old native cleanup still pending; no input","owner_input_unavailable")
            if c3 and d.relation=="new" and slot is None:
                old=permit.runtime._c2_last_transfer
                from .c3_orphan_release import orphan_new_decision
                from .c3_intent_readiness import tagged_new_ready
                if tagged_new_ready(permit.runtime,permit,result):orphan,orphan_ready=True,True
                else:orphan,orphan_ready=orphan_new_decision(permit.runtime,permit,result)
                if orphan and not orphan_ready:
                    return reject("exact old voice-generation release recovery pending; no input","owner_input_unavailable")
                if (not orphan_ready and (permit.runtime._c3_new_goal is not None or old is not None and (
                        getattr(old[3]._c3_goal,"state",None) not in ("completed","stopped","interrupted")
                        or getattr(old[3],"_c3_terminal_status",None) not in ("verified","stopped","interrupted")))):
                    if permit.runtime.metrics is not None:permit.runtime.metrics.count("native","c3PhysicalNewNeedsReplacement")
                    return reject("exact replacement transition required for prior goal","owner_input_unavailable")
            if c2 and (not c3 or d.relation=="new") and not (slot is not None and slot.handoff is not None):
                from .c2_quiescence import new_c_issue
                issue=None if orphan_ready else new_c_issue(permit.runtime,permit)
                if issue is not None:
                    if permit.runtime.metrics is not None:permit.runtime.metrics.count("native",issue)
                    return reject("actual prior input settlement or current owner readiness unavailable","owner_input_unavailable")
            refs=getattr(o,"_kouwen_c_native",{});previous=refs.get((x.profile_ref,x.task_id))
            continuation=d.relation in ("continue","revise")
            prior_g=g.get("prior_c")
            if c3 and continuation and permit.runtime._c3_new_goal is not None:
                # A newer retained independent final already owns the old
                # cooperative park. A can still answer independently, but
                # the superseded revision cannot post or resume stale input.
                return reject("newer independent goal retains the original release","owner_input_unavailable")
            suspended=permit._c3_resume_suspended if c3 else None
            if suspended is not None:
                from .c3_suspended_goals import latest_physical_terminal
                from .c2_quiescence import new_c_issue
                latest=latest_physical_terminal(permit.runtime)
                if (not c3 or not suspended.header_matches(h) or d.relation!="continue"
                        or suspended.ref!=previous or latest is None or not suspended.fresh(i,latest)
                        or new_c_issue(permit.runtime,permit) is not None):
                    return reject("exact suspended goal/current physical release unavailable","owner_input_unavailable")
            if c3 and b.source=="voice" and d.relation=="continue":
                old=suspended.old if suspended is not None else permit.runtime._c2_last_transfer
                goal=getattr(old[3],"_c3_goal",None) if old is not None else None
                if (old is None or old[1]!=previous or goal is None or d.goal!=goal.goal_text):
                    return reject("exact original goal required for model-selected continue","owner_input_unavailable")
            if continuation:
                if c3 and suspended is None:
                    old=permit.runtime._c2_last_transfer
                    if (old is None or old[1]!=previous or old[3].binding.authority_epoch!=b.authority_epoch
                            or old[3]._owner is not o or getattr(old[3]._c3_goal,"selection",None) is not permit.runtime.selection):
                        if permit.runtime.metrics is not None:permit.runtime.metrics.count("native","c3PhysicalStaleContinuation")
                        return reject("stale old context cannot authorize native continuation","owner_input_unavailable")
                    if getattr(old[3],"_c3_terminal_status",None)=="unknown":
                        exact=_released_unknown_revision(permit.runtime,permit,result,previous)
                        if exact is None:
                            if permit.runtime.metrics is not None:permit.runtime.metrics.count("native","c3UnknownRevisionReleaseUnconfirmed")
                            return reject("unknown prior physical release/current frame unavailable; no input","owner_input_unavailable")
                        permit._c3_unknown_revision=exact
                        if permit.runtime.metrics is not None:permit.runtime.metrics.count("native","c3UnknownRevisionReady")
                    elif old[3]._c3_goal.state in ("completed","stopped","interrupted"):
                        if permit.runtime.metrics is not None:permit.runtime.metrics.count("native","c3PhysicalStaleContinuation")
                        return reject("stale old context cannot authorize native continuation","owner_input_unavailable")
                if c3 and h["source"]=="voice" and suspended is None:
                    old=permit.runtime._c2_last_transfer
                    if (old is not None and old[1]==previous and old[0].header["source"]=="voice"
                            and old[0].grant.get("c3_voice_generation")!=g.get("c3_voice_generation")):
                        return reject("old voice activation cannot resume","owner_input_unavailable")
                if (type(previous) is not NativeCTaskRef or prior_g!=asdict(previous)
                        or x.revision!=previous.revision+1 or b.request_id==previous.request_id
                        or type(claim) is TargetClaim and (x.prior_revision!=previous.revision or x.native_task_id!=previous.native_task_id)
                        or previous.owner_generation!=b.owner_generation or previous.project_ref!=b.project_ref):
                    return reject("exact prior native execution grant unavailable","blocked_prior_outcome")
            # V2 offers several mutually exclusive aliases. A verified old
            # target offered for revision is not the selected "new" binding.
            # Never relax C1/C2/C3 transition or physical readiness gates.
            if (prior_g is not None and h["v"]==2 and permit.runtime.selection.c_trial is None
                    and type(claim) is TargetClaim and proposal.alias=="new" and d.relation=="new"
                    and x.revision==1 and x.native_task_id is None and x.prior_revision is None
                    and x.task_id!=prior_g["task_id"] and previous is None):
                old=refs.get((x.profile_ref,prior_g["task_id"]))
                if (type(old) is NativeCTaskRef and asdict(old)==prior_g
                        and getattr(permit.runtime,"last_verified_v2",None)==(
                            old,b.authority_epoch,permit.runtime.key(h,g))
                        and o.tasks.get(old.native_task_id) is not None
                        and o.tasks.get(old.native_task_id).status=="done"
                        and old.native_task_id not in o.stopped):
                    prior_g=None
            if (not continuation and (d.relation!="new" or prior_g is not None and slot is None)) or permit.native_ref is not None:
                return reject("same-task update requires actual Host retention and release/effect handoff","blocked_prior_outcome")
            from .active_c_handoff import handoffs
            pending_handoff=handoffs(o).get((x.profile_ref,x.task_id))
            busy=(o.current is not None or o.planning is not None or o.turn_busy() or o.tasks.active() is not None)
            if suspended is not None and (busy or handoffs(o)):
                return reject("suspended goal requires settled current physical owner","owner_input_unavailable")
            if continuation and (busy or pending_handoff is not None and pending_handoff.phase!="ready"):
                from .direct_c_handoff import retain_and_freeze
                return await retain_and_freeze(o,result,claim,permit,previous)
            if (o.current is not None or o.planning is not None or o.turn_busy()
                    or o.tasks.active() is not None or not continuation and previous is not None):
                return reject("existing native task remains unchanged","blocked_active")
            f=native_factory(o)
            current_original=result.lease.original_for_owner()
            if (type(f) is not NativeFrameFactory or f.generation!=b.owner_generation or f.clock_ref!=i.clock_ref
                    or result.lease._mailbox is not f.mailbox or f.owner is not o
                    or current_original is None
                    or (f.identity_for(current_original,o)!=i if (single_scroll and result.lease.scroll_target_bound) or c2
                        else f.bound_frame_current(b,current_original) is not True)
                    or f.latest_fresh(result.lease._age) is None):
                return reject("actual native frame, clock or current target unavailable")
        except Exception:return reject("invalid actual direct C owner admission")
        key=(x.profile_ref,x.task_id)
        context_holder={"brain":None,"witness":None,"seed":None}

        def scope_live():
            try:
                observed=f.scope_observation(result.lease._age,allow_pending=True)
                actual=observed[1] if observed is not None else None
                return (o.owner is True and not o.local and o.ws is self._ws
                        and not o.closing and not o.stopping and o.mode=="drive" and o.consent is True
                        and "drive" in o.modes and o.capture_mode=="screen" and not o.private_capture
                        and not o.guard_tripped() and o.frames_held is None
                        and native_factory(o) is f and f.live()
                        and f.generation==b.owner_generation and f.clock_ref==i.clock_ref
                        and actual is not None and actual.epoch==i.epoch
                        and actual.mapping.display_ref==str(o.display)
                        and str(o.display)==i.mapping.display_ref and o.display in o.displays)
            except Exception:return False

        def permit_current():
            try:
                if not scope_live():return False
                if permit.phase=="transferred":return permit.execution_current() is True
                return permit.request_current() is True
            except Exception:return False

        def mapping(nid):
            if nid is None:return permit.native_ref is None
            r=getattr(o,"_kouwen_c_native",{}).get(key)
            return (type(r) is NativeCTaskRef and type(permit.native_ref) is NativeCTaskRef
                    and r.matches(x,nid) and permit.native_ref.matches(x,nid)
                    and r.phase in ("reserved","scheduled") and o.current==nid
                    and nid in o.user_tasks and o.tasks.get(nid) is not None)

        def previous_current():
            return (continuation and type(previous) is NativeCTaskRef and ref_for_task()==previous
                    and permit.native_ref is None and permit.request_current() is True
                    and o.current is None and o.planning is None and not o.turn_busy()
                    and o.tasks.active() is None)
        def ref_for_task():return getattr(o,"_kouwen_c_native",{}).get(key)
        def advance(r,c,prior):
            return (r is result and c is claim and continuation and prior==previous
                    and asdict(prior)==g.get("prior_c") and permit.request_current() is True
                    and prior.revision+1==x.revision and prior.request_id!=b.request_id)
        def resume(r,c,prior,old_brain):
            # A finished task row or a successful native ACK is not proof.
            # Match the actual ended original plan, complete exact action
            # ledger and verified readback; never resume a stopped/unknown job.
            try:
                if not (advance(r,c,prior) and previous_current()):return False
                tid=prior.native_task_id
                if permit._c3_unknown_revision is not None:
                    return (old_brain is permit._c3_unknown_revision[3]._brain and
                        _released_unknown_revision(permit.runtime,permit,result,prior)==permit._c3_unknown_revision)
                if suspended is not None:
                    from .c3_suspended_goals import latest_physical_terminal
                    from .c2_quiescence import new_c_issue
                    latest=latest_physical_terminal(permit.runtime)
                    return (suspended.ref==prior and suspended.header_matches(h) and suspended.parked()
                            and old_brain is suspended.seed._brain and latest is not None
                            and suspended.fresh(i,latest) and new_c_issue(permit.runtime,permit) is None)
                if pending_handoff is not None:
                    from .native_handoff_wire import native_channel
                    lane=native_channel(o);hs=pending_handoff
                    if hs.cooperative:
                        from .c2_quiescence import new_c_issue
                        return (hs.phase=="ready" and hs.prior==prior and hs.job.done() and o.job is hs.job
                                and hs.seed._c3_goal.state=="paused" and hs.seed.action_ledger.ready
                                and hs.latest_update.matches(b,d.relation,execution=x)
                                and new_c_issue(permit.runtime,permit) is None)
                    return (hs.phase=="ready" and hs.prior==prior and hs.job.done() and o.job is hs.job
                        and (not c3 or (hs.seed._c3_goal is not None and hs.seed._c3_goal.state=="handoff"
                             and hs.seed.binding.authority_epoch==b.authority_epoch))
                        and hs.seed.action_ledger.ready and hs.latest_update.matches(b,d.relation,execution=x)
                        and lane is not None and lane.release_current(hs,result.lease.original_for_owner(),i))
                old_seed=getattr(old_brain,"_kouwen_session_seed",None)
                if c3 and old_seed is None and permit.runtime._c2_last_transfer is not None:
                    actual=permit.runtime._c2_last_transfer[3]
                    park=getattr(actual,"_c3_user_pause",None)
                    if park is not None and park.state=="paused" and park.current() and not actual._sent:
                        old_seed=actual
                proof=old_seed._proof if old_seed is not None else None
                old_job=o.job
                if c3:
                    from .c2_quiescence import new_c_issue
                    old=permit.runtime._c2_last_transfer
                    goal=getattr(old_seed,"_c3_goal",None)
                    floor=proof.identity if proof is not None else old_seed.binding.frame_identity
                    # The exact paused old seed is retired; the model chose
                    # this fresh revision, not a resumption of its old plan.
                    # Preserve actual mechanical proof even if a display-only
                    # receipt or semantic readback of that old goal is absent.
                    last=max((a.native_clock.mono_ns for a in old_seed.action_ledger.actions
                              if not a.display_only and a.native_clock is not None),default=floor.captured_ns)
                    ready=(old is not None and old[1]==prior and old[2] is old_job and old[3] is old_seed
                            and goal is not None and goal.state=="paused" and goal.selection is permit.runtime.selection
                            and (o.last_planned==(tid,old_brain) or (old_brain is None and not old_seed._sent and
                                getattr(getattr(old_seed,"_c3_user_pause",None),"state",None)=="paused"))
                            and old_seed.binding.authority_epoch==b.authority_epoch
                            and floor.epoch==i.epoch and floor.mapping==i.mapping
                            and i.frame_seq>floor.frame_seq and i.captured_ns>floor.captured_ns and i.captured_ns>=last
                            and new_c_issue(permit.runtime,permit) is None)
                    if ready:permit._c3_retired_paused_revision=old
                    return ready
                return (o.last_planned==(tid,old_brain) and old_seed._brain is old_brain
                    and old_seed._owner is o and old_seed._native_id==tid
                    and prior.matches(old_seed.execution,tid) and tid not in o.stopped
                    and not o.state.get("held") and o.state.get("held")==[]
                    and isinstance(old_job,asyncio.Task) and old_job.done()
                    and not old_job.cancelled() and old_job.exception() is None
                    and old_seed.action_ledger.ready and proof is not None and proof.binding==old_seed.binding
                    and proof.identity.epoch==i.epoch and proof.identity.captured_ns<=i.captured_ns
                    and proof.identity.frame_seq<=i.frame_seq and permit.request_current() is True)
            except Exception:return False

        def recipient(brain):
            try:
                return (context_holder["brain"] is brain and brain.executor.s is o and brain.ring is o.ring
                        and brain.provider is permit.provider and type(brain.decider) is StructuredDecider
                        and brain.gate.decider is brain.decider and permit.visual_recipient_current(brain) is True)
            except Exception:return False

        def host_current(r,c,nid,brain):
            try:
                if r is not result or c is not claim or not permit_current():return False
                if not mapping(nid):
                    return (brain is None and previous_current() and nid==previous.native_task_id)
                if brain is None:return context_holder["brain"] is None
                if (not isinstance(brain,SessionBrain) or not isinstance(brain.executor,WireSink)
                        or not isinstance(brain.gate,WireGate) or brain.executor.s is not o
                        or brain.provider is not permit.provider or brain.ring is not o.ring):
                    return False
                # Called on the one actual Brain constructed by adopt_c(),
                # never on a prospective Brain or A/D. Bind an independent
                # timing object for the original visual verifier, but exact
                # same approved direct recipient; no default local/other model.
                if context_holder["brain"] is None:
                    decider=permit.make_effect_decider(brain)
                    if type(decider) is not StructuredDecider:return False
                    brain.decider=brain.gate.decider=decider
                    context_holder["brain"]=brain
                return recipient(brain) and permit_current() and mapping(nid)
            except Exception:return False

        def bind_native(r,c,nid,prior):
            try:
                expected=getattr(o,"_kouwen_c_native",{}).get(key)
                if (r is not result or c is not claim or prior!=previous or not permit_current()
                        or permit.native_ref is not None or type(expected) is not NativeCTaskRef
                        or expected.phase!="reserved" or not expected.matches(x,nid)
                        or o.current!=nid or nid not in o.user_tasks
                        or o.tasks.get(nid) is None or (not continuation and o.tasks.get(nid).title!=b.final_text)):
                    return False
                permit.native_ref=expected
                return mapping(nid)
            except Exception:return False

        def retire_native(r,c,nid,reason):
            try:
                if (r is not result or c is not claim or type(permit.native_ref) is not NativeCTaskRef
                        or not permit.native_ref.matches(x,nid)):return False
                permit.retire(reason)
                return True
            except Exception:return False

        def current_identity(bound,frame,owner,nid):
            try:
                if (bound is not b or owner is not o or permit.phase!="transferred"
                        or not permit_current() or not mapping(nid) or not recipient(context_holder["brain"])):
                    return None
                observed=f.scope_observation(result.lease._age,allow_pending=True)
                ident=f.identity_for(frame,o);latest=observed[1] if observed is not None else None
                if (ident is None or latest is None or ident.epoch!=i.epoch
                        or latest.epoch!=i.epoch or ident.mapping.display_ref!=i.mapping.display_ref
                        or ident.mapping.source_geometry()!=i.mapping.source_geometry()
                        or latest.mapping.source_geometry()!=i.mapping.source_geometry()
                        or o.frame_hold(frame) is not None
                        or not 0<ident.captured_ns<=f.now_ns()):
                    return None
                return ident
            except Exception:return None

        def observation_current(bound,frame,owner,nid):
            return current_identity(bound,frame,owner,nid) is not None

        def scope_reject(label):
            if c3 and permit.runtime.metrics is not None:permit.runtime.metrics.count("native",label)
            return False

        def scope_current(bound,cmd,frame,owner,nid):
            try:
                ident=current_identity(bound,frame,owner,nid)
                # Final parsed command and native post stay on the complete
                # newest frame mapping. The scope-only half-frame grace is
                # never accepted by this input admission.
                latest=f.latest_fresh(result.lease._age)
                if ident is None:return scope_reject("c3GateScopeIdentityUnavailable")
                if latest is None:return scope_reject("c3GateScopeLatestUnavailable")
                if type(cmd) is not Command:return scope_reject("c3GateScopeCommandInvalid")
                if not 0<=f.now_ns()-ident.captured_ns<=result.lease._age:return scope_reject("c3GateScopeSourceExpired")
                if single_scroll:
                    from .verified_readback import native_clock_required
                    seed=context_holder["seed"];receipt=f.receipt_for(frame)
                    if (seed is None or not seed._first_active or seed._sent
                            or not trial_scroll_command(cmd) or not native_clock_required(o)
                            or receipt is None or receipt.source_kind!="x11_sync"
                            or receipt.target_signature!=g.get("target_signature")):
                        return False
                # The same already bound exact point is independently checked
                # at the very last original gate/WireSink post. Other modes
                # retain the original full-screen exact witness.
                if c2:
                    seed=context_holder["seed"]
                    if seed is None or not seed.c2_target_current(frame,cmd):return scope_reject("c3GateScopeTargetUnconfirmed")
                elif single_scroll and result.lease.scroll_target_bound:
                    if ident!=i or not result.lease.scroll_target_current(frame,cmd):return False
                elif f.exact_target_current(ident,latest) is not True:return False
                if cmd.verb in MARK_VERBS:
                    bounds=mark_bounds(cmd,frame)
                    if (not c3 or cmd.verb not in available_verbs(o.capabilities) or bounds is None):return False
                    ident.mapping.to_region(*bounds[:2]);ident.mapping.to_region(*bounds[2:])
                elif cmd.verb in COORD:
                    fields=COORD[cmd.verb]
                    for x,y in zip(fields[::2],fields[1::2]):
                        ident.mapping.to_region(cmd.args[x],cmd.args[y])
                    if cmd.verb=="inspect":
                        w,h=cmd.args["w"],cmd.args["h"]
                        if type(w) is not int or type(h) is not int or w<1 or h<1:return False
                        ident.mapping.to_region(cmd.args["x"]+w-1,cmd.args["y"]+h-1)
                elif cmd.verb in SINGLE_DISPLAY:
                    # The selected C3 desktop-keyboard command already passed
                    # the exact current native scope witness above. It accepts
                    # an actually selected signed whole X11 root (which also
                    # advertises its physical monitors), or the one physical
                    # display plus reserved root metadata; native core still
                    # checks full actual root scope and release. Do not apply
                    # the obsolete single-display-list/focus veto twice.
                    from .native_key_nav import C3_WINDOW_KEYBOARD_CAPABILITY,scope_keyboard_command
                    desktop_key=(c3 and c2 and C3_WINDOW_KEYBOARD_CAPABILITY in o.capabilities
                                 and scope_keyboard_command(cmd))
                    if not desktop_key and set(o.displays)!={o.display}:
                        return scope_reject("c3GateScopeTopologyDenied")
                    if cmd.verb=="open" and OPEN_CAPABILITY not in o.capabilities:return False
                elif cmd.verb not in NONACTING:return False
                return permit.execution_current() is True and mapping(nid)
            except Exception:return False

        def resume_preflight(seed,frame,owner,nid):
            # The native release/resume receipt precedes Session.plan, so the
            # running Brain's physical-input gate must still be closed. Check
            # only the same exact sealed C3 first proposal and current frame
            # here; this callback sends no physical action. The normal gate
            # independently checks all scope, task and target again at post.
            try:
                if (not c3 or pending_handoff is None or pending_handoff.phase!="ready"
                        or seed is not context_holder["seed"] or seed._owner is not o
                        or seed._native_id!=nid or owner is not o or o.planning is not None
                        or seed._entered or seed._first_active or seed._offered or seed._sent
                        or seed._cancelled.is_set() or frame is not seed.frame
                        or seed.binding is not b or seed.lease is not result.lease
                        or not seed.action_ledger.ready or seed._effect_pin is not None
                        or not c3_command_allowed(seed.command,first=True,window_keyboard="kouwen.c3.desktop-keyboard.v1" in o.capabilities)
                        or C3_POINTER_CAPABILITY not in o.capabilities
                        or current_identity(b,frame,o,nid)!=i):return False
                return (seed.lease.original_for_owner() is frame
                        and seed.lease.c2_target_current(frame,seed.command) is True
                        and permit.execution_current() is True)
            except Exception:return False

        def admit_new_goal(r,c):
            return (slot is not None and r is result and c is claim and x.revision==1
                    and slot.fresh_current(h,result.lease.original_for_owner(),i)
                    and permit.request_current() is True)

        async def start_new_goal(seed,frame,owner,nid,brain):
            # Only original scheduled transfer may switch native lane. Old
            # task ID remains retired; current original new ID/rev1 are exact.
            try:
                def current(f0):
                    return (slot is not None and permit.runtime._c3_new_goal is slot and slot.state=="ready"
                        and time.monotonic_ns()<slot.deadline and seed is context_holder["seed"]
                        and seed._owner is o and owner is o and seed._native_id==nid
                        and brain is context_holder["brain"] and o.current==nid and o.planning is None
                        and not seed._entered and not seed._cancelled.is_set()
                        and f0 is seed.frame and seed.lease.original_for_owner() is f0
                        and current_identity(b,f0,o,nid)==i and seed.lease.c2_target_current(f0,seed.command)
                        and permit.execution_current() is True)
                if not current(frame):return False
                if slot.handoff is not None:
                    from .native_handoff_wire import native_channel
                    from .active_c_handoff import handoffs
                    lane=native_channel(o)
                    if (lane is None or not await lane.resume_new(slot.handoff,result,claim,nid,current)
                            or not current(frame) or lane.consumed(slot.handoff) is not True):
                        return False
                    handoffs(o).pop((slot.prior.profile_ref,slot.prior.task_id),None)
                return current(frame) and slot.consume()
            except Exception:return False

        def identity_for(frame,owner):
            return f.identity_for(frame,o) if owner is o and scope_live() else None

        def effect_current(bound,cmdid,frame,identity,p):
            witness=context_holder["witness"]
            return witness is not None and witness.attests(bound,cmdid,frame,identity,p)

        def configure_seed(seed,brain):
            if (seed.binding is not b or seed.execution!=x or brain is not context_holder["brain"]
                    or context_holder["witness"] is not None or not recipient(brain)
                    or not permit_current()):
                return False
            if c2:
                if (not (c3_command_allowed(seed.command,first=True,window_keyboard="kouwen.c3.desktop-keyboard.v1" in o.capabilities) if c3 else c2_command_allowed(seed.command,first=True))
                        or not seed.lease.c2_target_bound
                        or c3 and C3_POINTER_CAPABILITY not in o.capabilities):return False
                brain.cfg.max_turns=C2_MAX_ACTIONS
                seed._c2=True;context_holder["seed"]=seed
                if c3:
                    from .c3_goal_slices import configure_selected_goal
                    if not configure_selected_goal(seed,brain,permit,prior_context=(claim.target.context if continuation and type(claim) is TargetClaim else "")):return False
                    seed._kouwen_c3_initial_speech_cue=permit.speech_cue_at_reserve
                if c3:
                    from .chained_trial import c3_continue_prompt
                    from .c3_goal_progress import C3_CONTINUATION_PROMPT
                    permit.provider._kouwen_c3_prompt=c3_continue_prompt(seed.space)+C3_CONTINUATION_PROMPT
                    from .c3_display_mark import C3_MARK_CAPABILITY
                    if C3_MARK_CAPABILITY in o.capabilities:
                        permit.provider._kouwen_c3_prompt+=(
                            "\nDisplay-only mark available in action field: circle X Y R, actual target only, full ring within frame. "
                            "No pointer move/click for painting. Observe actual presentation and whole goal.")
                    annotation=[g for v,g in ANNOTATION_GRAMMAR.items() if v in available_verbs(o.capabilities)]
                    if annotation:
                        brain.cfg.draw=True
                        permit.provider._kouwen_c3_prompt+=("\nDisplay-only native overlay tools (not application input): "
                            +" ; ".join(annotation)+" . Use for explanation and handwriting. One command per turn; visually check output.")
                    permit.provider._kouwen_c3_open_progress=seed.open_c3_progress
                    permit.provider._kouwen_c3_discard_progress=seed.discard_c3_progress
                permit.provider._kouwen_c2_continuation=seed.prepare_c2_continuation
                permit.provider._kouwen_c2_context=seed.c2_continuation_context
            if single_scroll:
                if (not trial_scroll_command(seed.command) or
                        seed.lease.scroll_target_bound and not seed.lease.scroll_target_matches(seed.frame,seed.command)):
                    return False
                brain.cfg.max_turns=1
                context_holder["seed"]=seed
            witness=ActionEffectWitness(seed,recipient)
            seed._direct_effect=context_holder["witness"]=witness
            return True

        # No false legacy/simulated callback path for active/previous task
        # relations. They were rejected before original native allocation.
        # No other v2 target's context is injected into this execution.
        approved=(claim.target.context if type(claim) is TargetClaim else permit.minimal_context) if continuation else ""
        def context_current(r,c,ctx):
            if not (r is result and c is claim and h["context_allowed"] and ctx==approved and permit.request_current()):return False
            if type(claim) is TargetClaim:
                return claim.target.context_allowed and claim.target.manifest() in h["targets"] and ctx==claim.target.context
            return text_hash(ctx,4096)==h["context_hash"]
        receipt=await o._schedule_claimed_c(result,claim,host_current=host_current,
            bind_native=bind_native,retire_native=retire_native,resume_current=resume,
            scope_current=scope_current,observation_current=observation_current,
            identity_for=identity_for,effect_current=effect_current,configure_seed=configure_seed,
            execution_barrier=barrier,advance_current=advance,
            approved_context=approved,context_current=context_current,
            resume_preflight=resume_preflight if c3 and pending_handoff is not None else None,
            new_goal_admit=admit_new_goal if slot is not None else None,
            new_goal_start=start_new_goal if slot is not None else None,
            new_goal_abort=slot.cancel if slot is not None else None)
        if receipt.status=="scheduled":
            if (type(receipt.native_ref) is not NativeCTaskRef or type(permit.native_ref) is not NativeCTaskRef
                    or not receipt.native_ref.matches(x,permit.native_ref.native_task_id)
                    or receipt.job is not o.job or not barrier.pending or not barrier.bound):
                barrier.cancel();return reject("exact original native C scheduling receipt unavailable")
            permit.native_ref=receipt.native_ref
            if orphan_ready or permit._c3_unknown_revision is not None and permit._c3_intent_release is not None:
                permit.runtime._c3_physical_recovery=None
                permit.runtime._c3_intent_probe=None
            def done(job):
                # Retire only this execution's short-lived provider object;
                # neither persistent authorization nor actual task history.
                if (job is receipt.job and type(permit.native_ref) is NativeCTaskRef
                        and permit.native_ref.matches(x,receipt.native_ref.native_task_id)):
                    try:
                        if (c2 and permit.phase=="transferred" and permit.runtime.executing is permit
                                and job.done() and not job.cancelled() and job.exception() is None):
                            permit._normal_job_retired=True
                        permit.retire("original native C job ended")
                    except Exception:pass
            receipt.job.add_done_callback(done)
        return receipt
