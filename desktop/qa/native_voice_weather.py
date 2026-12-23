"""Trusted fixture-only factory for the original continuous weather task.
No real-model mode, genuine forecast network, device shortcut or general tools.
The actual native CLI is deliberately not exposed until explicit real-provider
authorization is separately verified.
"""
from desktop.assistant.continuous_voice import ContinuousFixtureSession
from desktop.assistant.dsh import DshGateway
from desktop.assistant.weather_fixture import forecast_intent
from desktop.voice.continuous import ContinuousSpeechSource
from desktop.voice.local_asr import LocalASR
from desktop.voice.local_kws import LocalKWS
from desktop.voice.mic import LOCAL_WAKE_PREVIEW_LIMIT


def prepare_weather_session(core,asr,kws):
    if (type(core.dsh) is not DshGateway or not core.dsh.is_weather_fixture or
        type(asr) is not LocalASR or type(kws) is not LocalKWS):
        raise ValueError('exact weather loopback and pinned local voice models required')
    asr.validate();kws.validate()
    sources=[]
    session=ContinuousFixtureSession(core,authorized=True,mode='chat',evidence='ordered_pcm',
        weather_fixture=True,kws_ready=True,local_acoustic_attention=True,decide=None,
        allows=lambda mode,kind,text,task:mode=='chat' and kind=='chat' and forecast_intent(text,revised=task is not None) is not None,
        capture_seconds=LOCAL_WAKE_PREVIEW_LIMIT,idle_seconds=5.,
        source_current=lambda token,u:sources[0].current(token,u) if sources else False,
        ordered_scope_current=lambda token,scope:sources[0].ordered_scope_current(token,scope) if sources else False,
        start_source=lambda until:sources[0].start(authorized=True,seconds=LOCAL_WAKE_PREVIEW_LIMIT,deadline=until) if sources else None,
        stop_source=lambda:sources[0].stop() if sources else False,
        join_source=lambda timeout:sources[0].join(timeout) if sources else True,
        release_known=lambda:sources[0].release_known if sources else None,
        standby_source=lambda token:sources[0].standby(token) if sources else False,
        idle_standby_source=lambda token,guard:sources[0].standby_if(token,guard) if sources else False,
        attend_source=lambda token:sources[0].attend(token) if sources else False)
    src=ContinuousSpeechSource(decode=asr.decode_pcm16,read_mode='ordered_pcm',chat_only=True,
        local_wake_preview=True,diagnostics=True,detect_wake=kws.find_pcm16,
        on_wake=session.on_wake,on_open=session.on_open,on_onset=session.on_onset,
        on_final=session.on_final,on_incomplete=session.on_incomplete,on_retire=session.on_retire)
    sources.append(src)
    return session,src
