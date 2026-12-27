"""Locked-upstream speech adapters; no device opens at import."""
from __future__ import annotations
from .pipeline import SpeechPipeline
def ordinary(*,emit,vad_config,asr_config,remote_asr=None):
    from skydive_agent.audio.vad import make_vad
    from skydive_agent.audio.asr import LocalSenseVoiceASR
    from skydive_agent.api.skydive_session import resample_pcm16
    from freefall.live.echo import PlaybackMatch,TranscriptEcho
    if int(vad_config.sample_rate)!=16000:raise ValueError('16kHz VAD required')
    asr=remote_asr if remote_asr is not None else LocalSenseVoiceASR(asr_config,auto_download=False)
    return SpeechPipeline(mode='ordinary',emit=emit,vad=make_vad(vad_config),asr=asr,
        resample=lambda pcm:resample_pcm16(pcm,24000,16000),playback_echo=PlaybackMatch(),text_echo=TranscriptEcho())
def live(*,emit,transport):
    from freefall.live.echo import PlaybackMatch,TranscriptEcho
    return SpeechPipeline(mode='live',emit=emit,live=transport,playback_echo=PlaybackMatch(),text_echo=TranscriptEcho())
