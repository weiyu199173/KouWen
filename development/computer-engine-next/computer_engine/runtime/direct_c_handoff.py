"""Retain one authenticated Host final; reuse existing native release and observation.

No new media collection, provider, per-action score, or automatic retry of old input.
"""
import asyncio,time
from dataclasses import asdict
from .active_c_handoff import DeferredCFinal,handoffs
from .native_handoff_wire import native_required,native_channel
from .native_frame_factory import native_factory
from .first_decision_ipc import digest,hex64
from .c_scheduler import CDispatchReceipt,NativeCTaskRef

async def retain_and_freeze(o,result,claim,permit,prior):
    from .c_execution import exact_c_coordinates
    coords=exact_c_coordinates(result,claim)
    if coords is None:return CDispatchReceipt("not_admitted","exact selected C claim required")
    d,b,x=coords;rel=d.relation
    token=permit.accepted.get("retained_final")
    from .chained_trial import is_c3_trial
    selected_c3=is_c3_trial(getattr(getattr(permit.runtime,"selection",None),"c_trial",None))
    if (not selected_c3 and not native_required(o)) or not hex64(token) or type(prior) is not NativeCTaskRef:
        return CDispatchReceipt("final_not_queued","verified Host retention and native release capability required")
    def exact(r,c,old):
        return (r is result and c is claim and old==prior and permit.request_current()
            and permit.grant["prior_c"]==asdict(prior) and prior.revision+1==x.revision
            and permit.accepted.get("retained_final")==token)
    def current(r,c,nid,brain):
        hs=handoffs(o).get((x.profile_ref,x.task_id))
        active=getattr(o,"_kouwen_active_c_seed",None)
        return (exact(r,c,prior) and nid==prior.native_task_id and (
            hs is not None and hs.prior==prior and (brain is None and hs.job.done() or brain is hs.seed._brain)
            or active is not None and o.current==nid and brain is active._brain and prior.matches(active.execution,nid)))
    def retained(final):
        # This private Host accept was sent only AFTER its exact final had
        # a bounded entry on the real selected Host; not a queue or grant
        # minted from model text/receipt alone.
        expected=DeferredCFinal(x.profile_ref,x.task_id,b.project_ref,b.owner_generation,prior.revision,
            x.revision,rel,b.utterance_id,b.utterance_revision,b.source_epoch,b.authority_epoch,
            prior.native_task_id,b.request_id,b.final_text)
        return type(final) is DeferredCFinal and final==expected and exact(result,claim,prior)
    return await o._defer_claimed_c(result,claim,host_current=current,advance_current=exact,enqueue_final=retained)

async def observe_deferred(o,header,receipt,emit):
    # Read only original completed release, ledger and newly arrived
    # metadata on the original owner. Unknown means NO new action. Do not
    # manufacture a post-release observation from an ACK or task.done.
    outcome="unverified";frame_hash=None
    try:
        rt=getattr(o,"_direct_owner_runtime",None)
        prior=header["direct_grant"].get("prior_c")
        if not isinstance(prior,dict):return
        if header.get("v")==2:
            # The candidate identity in a v2 reserve is not the selected
            # old C. Read and match the already authenticated execution ref;
            # do not derive its identity from the latest model's alias.
            selected=next((t for t in header["targets"] if t["alias"]==receipt.get("target_alias")),None)
            expected=dict(profile_ref=header["profile_ref"],project_ref=header["project_ref"],
                task_id=prior["task_id"],revision=prior["revision"]+1,owner_generation=header["owner_generation"],
                request_id=header["request_id"],prior_revision=prior["revision"],
                native_task_id=prior["native_task_id"],dsh_session_ref=None)
            if (selected is None or selected["task_id"]!=prior["task_id"]
                    or selected["revision"]!=expected["revision"] or selected["native_task_id"]!=prior["native_task_id"]
                    or receipt.get("execution_ref")!=expected or receipt.get("target_set_hash")!=header["target_set_hash"]
                    or not hex64(receipt.get("receipt_hash"))):return
        h=handoffs(o).get((header["profile_ref"],prior["task_id"]))
        if (h is None or h.freeze_worker is None or rt is None or not h.cooperative and not native_required(o)
                or header["request_id"] not in h.retired_requests
                or asdict(h.prior)!=header["direct_grant"].get("prior_c")):return
        def live():
            return (rt.live() and rt.scope_epoch==header["authority_epoch"]
                and rt.scope_key==rt.key(header,header["direct_grant"])
                and handoffs(o).get((header["profile_ref"],prior["task_id"])) is h
                and header["request_id"] in h.retired_requests and h.latest_update is not None
                and h.latest_update.utterance_id==header["utterance_id"]
                and h.latest_update.revision==prior["revision"]+1
                and h.latest_update.text_sha256==header["text_hash"]
                and h.phase not in ("cancelled","release_unknown","resume_unknown")
                and o.consent is True and o.mode=="drive" and o.frames_held is None)
        left=(header["deadline_ns"]-time.monotonic_ns())/1e9
        if left<=0 or not live():return
        async with asyncio.timeout(left):
            await asyncio.shield(h.freeze_worker)
            lane=native_channel(o);f=native_factory(o)
            if f is None or not h.seed.action_ledger.ready:return
            if not h.cooperative and (lane is None or lane.evidence is None):return
            while live():
                # Do not allocate another capture/idle polling loop. Register
                # on actual frame metadata, then recheck before sleeping.
                o._frame_meta_changed.clear()
                frame=f.latest_frame;i=f.latest
                def released(prior,seed,job,observed,identity,owner):
                    if not (live() and owner is o and prior==h.prior and seed is h.seed and job is h.job):return False
                    if h.cooperative:
                        from .c2_quiescence import idle_issue,ledger_issue
                        pause=getattr(seed,"_c3_user_pause",None);floor=getattr(pause,"release_identity",None)
                        return (pause is not None and pause.state=="paused" and floor is not None
                                and identity.epoch==floor.epoch and identity.mapping==floor.mapping
                                and identity.frame_seq>=floor.frame_seq and identity.captured_ns>=floor.captured_ns
                                and h.job.done() and h.seed.action_ledger.ready and idle_issue(o) is None and ledger_issue(seed) is None)
                    return lane.release_current(h,observed,identity)
                def fresh(prior,seed,job,observed,identity,owner):
                    return (released(prior,seed,job,observed,identity,owner) and native_factory(o) is f
                        and f.latest_frame is observed and f.identity_for(observed,o)==identity
                        and f.latest_fresh(3_000_000_000)==identity)
                if i is not None and frame is not None and fresh(h.prior,h.seed,h.job,frame,i,o):
                    verdict=o._complete_c_handoff(h.prior,frame,i,release_current=released,
                        effect_current=None,observation_current=fresh)
                    if verdict.status=="ready_to_reobserve" and live():
                        outcome="ready";frame_hash=digest(asdict(i));break
                await o._frame_meta_changed.wait()
    except asyncio.CancelledError:raise
    except (ValueError,TypeError,AttributeError,TimeoutError):pass
    finally:
        try:emit(dict(receipt,status=outcome,frame_hash=frame_hash))
        except Exception:pass
