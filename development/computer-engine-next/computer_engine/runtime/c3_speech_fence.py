"""Transient speech veto for already authorized C3 voice physical operations.

A VAD onset is neither a task command nor an authorization. It only prevents
more physical input while the sealed utterance is being understood. A plan
made before an onset is discarded; current scene must be observed again.
"""
import asyncio,time
from dataclasses import dataclass,field

@dataclass(frozen=True,slots=True)
class SpeechVeto:
    identity:object=field(repr=False)
    input_count:int
    display_count:int

def runtime_for(seed):
    try:
        g=seed._c3_goal
        if (g is None or g.selection is None or seed.binding.source!="voice"
                or not seed._task_current()):return None
        rt=seed._owner._direct_owner_runtime
        if not callable(getattr(rt,"speech_hold_active",None)) or not callable(getattr(rt,"wait_speech_release",None)):
            return None
        return rt
    except Exception:return None

async def before_plan(seed):
    rt=runtime_for(seed)
    if rt is None:return True
    if rt.speech_hold_active(seed) and not await rt.wait_speech_release(seed):return False
    # A first proposal was already generated at its reservation. Later
    # continuation planning starts now. Keep the cue as a proposal epoch
    # even if ASR and the new model decision finish before this model call.
    seed._kouwen_c3_plan_speech_cue=(getattr(seed,"_kouwen_c3_initial_speech_cue",rt._warm_highwater)
                                     if not seed._entered else rt._warm_highwater)
    return True

async def before_post(seed,cmd,frame):
    """True only to discard this physical proposal without posting it."""
    from .action_ledger import ACTING
    rt=runtime_for(seed)
    if rt is None or cmd.verb not in ACTING:return False
    if (not rt.speech_hold_active(seed) and
            getattr(seed,"_kouwen_c3_plan_speech_cue",rt._warm_highwater)==rt._warm_highwater):return False
    ledger=seed.action_ledger;i=seed._identity(frame)
    if i is not None and ledger.ready:
        seed._kouwen_c3_speech_veto=SpeechVeto(i,ledger.input_count,ledger.display_count)
    # Wait only for this same real speech cue or actual cancellation.
    # Always discard the old plan, even if the new image looks identical.
    await rt.wait_speech_release(seed)
    return True

def proves_unposted(seed,frame,owner):
    try:
        mark=getattr(seed,"_kouwen_c3_speech_veto",None);ledger=seed.action_ledger
        return (type(mark) is SpeechVeto and owner is seed._owner and owner.sent_cmd_id!=owner.cmd_id
                and mark.identity==seed._identity(frame) and ledger.ready
                and ledger.input_count==mark.input_count and ledger.display_count==mark.display_count
                and seed._task_current())
    except Exception:return False

async def reobserve_unposted(seed,brain):
    """Replan a continuation only with zero additional physical input."""
    mark=getattr(seed,"_kouwen_c3_speech_veto",None)
    seed._kouwen_c3_speech_veto=None
    ledger=seed.action_ledger
    try:
        if (type(mark) is not SpeechVeto or brain is not seed._brain or seed._proof is None
                or ledger.input_count!=mark.input_count or ledger.display_count!=mark.display_count
                or not ledger.ready or seed._effect_pin is not None or not seed._task_current()):
            return False
        # Neither the interrupted proposal nor focus it imagined survived.
        seed._c2_plan=None;seed._c2_candidate_focus=None
        rt=runtime_for(seed)
        if rt is None or not await rt.wait_speech_release(seed):return False
        goal=seed._c3_goal;event=seed._owner._frame_meta_changed
        while seed._task_current() and time.monotonic_ns()<goal.deadline_ns:
            event.clear()
            fr=seed.continuation_frame(brain);i=seed._identity(fr) if fr is not None else None
            if (i is not None and i.epoch==mark.identity.epoch and i.mapping==mark.identity.mapping
                    and i.frame_seq>mark.identity.frame_seq and i.captured_ns>mark.identity.captured_ns
                    and ledger.ready and ledger.input_count==mark.input_count
                    and ledger.display_count==mark.display_count):return True
            try:await asyncio.wait_for(event.wait(),.12)
            except TimeoutError:pass
        return False
    except asyncio.CancelledError:raise
    except Exception:return False
