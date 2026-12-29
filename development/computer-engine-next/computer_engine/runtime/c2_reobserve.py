"""One bounded new after-frame of an unresolved actual C2 action.

No post, planner, screen grab, new provider, task completion or permission.
Only the original owner stream and existing strict action verifier are used.
"""
import asyncio
from .verified_readback import PinnedActionEvidence,command_clock,native_clock_required,readback_after_ack

REOBSERVE_WAIT=1.2


async def reobserve_c2(seed,brain):
    """Return one newly pinned after-frame or None; spend before waiting."""
    from .session_seed import SessionSeed
    from .direct_action_effect import ActionEffectWitness

    try:
        if type(seed) is not SessionSeed or not seed._c2 or brain is not seed._brain or not seed._task_current():
            return None
        action=seed._action;ack=seed._ack;pin=seed._effect_pin;effect=getattr(seed,"_direct_effect",None)
        ledger=seed.action_ledger
        if (action is None or type(ack) is not dict or ack.get("ok") is not True or ack.get("cmd_id")!=action.cmd_id
                or type(pin) is not PinnedActionEvidence or not pin.current(seed) or type(effect) is not ActionEffectWitness
                or ledger.incomplete or len(ledger.unresolved)!=1 or not native_clock_required(seed._owner)):return None
        a=ledger.unresolved[0]
        ok,stamp=command_clock(ack,action.identity,required=True)
        if (not ok or stamp is None or a.cleanup or a.conflict or a.cancelled or a.effect is not None
                or a.native_ok is not True or a.native_clock!=stamp or a.native_at!=ack.get("at")
                or a.cmd_id!=action.cmd_id or a.source!=action.identity or a.verb!=action.verb):return None
        previous=pin._readback.identity if pin._readback is not None else action.identity
        attempts=getattr(seed,"_c2_reobserve_attempts",None)
        if attempts is None:attempts=seed._c2_reobserve_attempts=set()
        if action.cmd_id in attempts:return None
        attempts.add(action.cmd_id)
        deadline=asyncio.get_running_loop().time()+min(REOBSERVE_WAIT,brain.cfg.app_response_timeout_s)
        cursor=previous.frame_seq
        owner=seed._owner
        def current():
            return (seed._task_current() and seed._effect_pin is pin and seed._action is action
                    and seed._ack is ack and ledger.unresolved==(a,) and not ledger.incomplete and pin.current(seed))
        while current():
            for frame in reversed(owner.ring.latest(16)):
                if frame.seq<=previous.frame_seq:break
                identity=seed._identity(frame)
                if (identity is None or identity.frame_seq<=previous.frame_seq
                        or identity.captured_ns<=previous.captured_ns or identity.mapping!=action.identity.mapping
                        or not 0<=seed.lease._now()-identity.captured_ns<=seed.lease._age
                        or not readback_after_ack(action.identity,identity,frame,ack,required=True)):continue
                if not current():return None
                if pin._readback is None:
                    if seed._set_verifier_frame(frame) is None:return None
                else:
                    newer=pin.with_reobserved_readback(seed,frame,identity)
                    if newer is None:return None
                    seed._verify_frame=frame;seed._effect_pin=newer
                    from .native_frame_factory import native_factory
                    factory=native_factory(owner)
                    seed._c2_candidate_focus=factory.focus_for(frame) if factory is not None else None
                if seed.verifier_frame() is not frame or not seed._task_current():return None
                return frame if effect.arm_reobserve(brain,frame,previous) else None
            left=deadline-asyncio.get_running_loop().time()
            if left<=0:return None
            f=await owner.ring.wait_next_after(cursor,seed._ack_t,min(.05,left),ack["at"])
            if f is not None:cursor=max(cursor,f.seq)
        return None
    except asyncio.CancelledError:raise
    except Exception:return None
