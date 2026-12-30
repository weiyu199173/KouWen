"""Exact parent-authenticated C3 voice activation epoch (not ASR epoch)."""
import asyncio

C3_VOICE_GENERATION_CAPABILITY="kouwen.c3.voice-gen.v2"

def generation_for(permit):
    try:
        return permit.grant.get("c3_voice_generation") if permit.header["source"]=="voice" else None
    except Exception:return None

def _schedule(rt,release):
    if release is None:return
    async def finish():
        try:await release
        except Exception:pass # physical admission independently checks release
    asyncio.create_task(finish())

def advance_voice_generation(rt,generation):
    """The parent authenticated a new actual microphone activation.

    Synchronously fence only old voice work. Actual cleanup is the original
    owner job/queued stop, not a state assertion. A-only remains independent;
    fresh physical work still needs exact previous settlement and idle held.
    """
    if type(generation) is not int or not 1<=generation<2**63:return False
    previous=rt._c3_voice_generation
    if previous is not None and generation<previous:
        if rt.metrics is not None:rt.metrics.count("native","c3VoiceGenerationRejected")
        return False
    if generation==previous:return True
    o=rt.owner
    try:
        for entry in tuple(rt._c3_suspended):
            if generation_for(entry.old[0])!=generation:
                _schedule(rt,entry.close(shutdown=True))
        slot=rt._c3_new_goal
        if slot is not None and slot.header["source"]=="voice" and slot.header["direct_grant"].get("c3_voice_generation")!=generation:
            slot.cancel()
        from .active_c_handoff import handoffs,cancel_cooperative_candidate
        for h in tuple(handoffs(o).values()):
            if h.cooperative and h.voice_generation is not None and h.voice_generation!=generation:
                cancel_cooperative_candidate(o,h)
        old=rt._c2_last_transfer
        if old is not None:
            permit,ref,job,seed=old
            gen=generation_for(permit)
            if gen is not None and gen!=generation:
                goal=seed._c3_goal
                if goal is not None and goal.state not in ("completed","stopped","interrupted"):
                    proof=getattr(seed,"_kouwen_exact_cancel",None)
                    if type(proof) is tuple and len(proof)==3 and proof[1]==ref and proof[2] is job:
                        _schedule(rt,rt.cancel_transferred(dict(proof[0])))
                    else:
                        # An unproven physical owner must not be used by a
                        # changed voice activation. Exact existing veto only.
                        seed.cancel()
        rt._c3_voice_generation=generation
        if rt.metrics is not None:rt.metrics.count("native","c3VoiceGenerationAdvanced")
        # This activation may already have produced an authenticated onset
        # before its first complete final reserved the model. Preserve
        # that exact newer hold; it owns no physical input authority.
        if rt._speech_hold is None or rt._speech_hold[0]!=generation:
            rt._clear_speech_hold()
        return True
    except Exception:
        return False
