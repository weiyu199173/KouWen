"""Locked-upstream speech adapters; no device opens at import."""
from __future__ import annotations
from .pipeline import SpeechPipeline
from dataclasses import replace
def ordinary(*,emit,vad_config,asr_config,remote_asr=None,stt_early="auto"):
    from skydive_agent.audio.vad import make_vad
    from skydive_agent.audio.asr import LocalSenseVoiceASR
    from skydive_agent.api.skydive_session import resample_pcm16
    from freefall.live.echo import PlaybackMatch,TranscriptEcho
    from freefall.audio.early import check_mode
    mode=check_mode(stt_early)
    early=mode=="on" or (mode=="auto" and remote_asr is None)
    vad_config=replace(vad_config,streaming_partial=bool(vad_config.streaming_partial and early))
    if int(vad_config.sample_rate)!=16000:raise ValueError('16kHz VAD required')
    asr=remote_asr if remote_asr is not None else LocalSenseVoiceASR(asr_config,auto_download=False)
    return SpeechPipeline(mode='ordinary',emit=emit,vad=make_vad(vad_config),asr=asr,
        resample=lambda pcm:resample_pcm16(pcm,24000,16000),playback_echo=PlaybackMatch(),text_echo=TranscriptEcho())
def live(*,emit,transport):
    from freefall.live.echo import PlaybackMatch,TranscriptEcho
    return SpeechPipeline(mode='live',emit=emit,live=transport,playback_echo=PlaybackMatch(),text_echo=TranscriptEcho())
