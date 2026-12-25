"""Explicit fresh direct audio factory on the original Host/Capture.

No microphone is opened by preparation, no local ASR or KWS is constructed.
A real path requires a separate actual native approval and its unique DSH
access. The original native mic command owns the one capture request.
A trusted worker may take exact source proof and source-selected snapshots.
"""
from desktop.assistant.continuous_voice import ContinuousFixtureSession
from desktop.assistant.ordinary_audio_consent import OrdinaryAudioApproval
from desktop.assistant.dsh import DshGateway
from desktop.voice.continuous import ContinuousSpeechSource
from desktop.voice.mic import SESSION_LIMIT, ORDINARY_LONG_CAPTURE_LIMIT


def prepare_direct_audio_session(core,approval,owner):
    if (type(approval) is not OrdinaryAudioApproval or type(approval.real) is not bool or approval.revision_fixture
            or type(owner) is not object or approval.is_current(owner) is not True
            or core._pet_preview._platform is not None):
        raise ValueError("exact scoped one-turn direct session required")
    desktop=approval.official_desktop
    if desktop:
        from desktop.assistant.official_desktop_link import OfficialDesktopLink
        if (type(core.dsh) is not OfficialDesktopLink or core.dsh.is_loopback_fixture is approval.real
                or not core.dsh.voice_preview or not approval.desktop_current(owner,core.dsh)):
            raise ValueError("exact keyless official desktop audio link")
    elif (type(core.dsh) is not DshGateway or core.dsh.is_loopback_fixture is not (not approval.real)
            or core.dsh._native_text_only is not True or core.dsh._natural_access.real is not approval.real
            or core.dsh._natural_access.max_turns!=1 or core.dsh._natural_access.search_allowed
            or core.dsh._natural_access.allow_new_roots
            or approval.real and (not approval.native_current(owner)
                    or not approval.dsh_current(owner,core.dsh._natural_access))):
        raise ValueError("exact scoped one-turn direct session required")
    seconds=approval.capture_seconds
    if (approval.profile,seconds) not in (("short",SESSION_LIMIT),("long",ORDINARY_LONG_CAPTURE_LIMIT)):
        raise ValueError("exact direct capture profile required")
    sources=[]
    session=ContinuousFixtureSession(core,authorized=True,mode='chat',evidence='ordered_pcm',
        natural_dsh=not desktop,kws_ready=False,ordinary_audio=(approval,owner),decide=None,
        allows=lambda mode,kind,text,task:mode=='chat' and kind=='chat',
        capture_seconds=seconds,
        diagnostic_view=lambda:sources[0].diagnostic_view() if sources else None,
        source_current=lambda token,u:sources[0].current(token,u) if sources else False,
        ordered_scope_current=lambda token,scope:sources[0].ordered_scope_current(token,scope) if sources else False,
        start_source=lambda until:sources[0].start(authorized=True,seconds=seconds,deadline=until) if sources else None,
        stop_source=lambda:sources[0].stop() if sources else False,
        join_source=lambda timeout:sources[0].join(timeout) if sources else True,
        release_known=lambda:sources[0].release_known if sources else None,
        standby_source=lambda token:sources[0].standby(token) if sources else False,
        attend_source=lambda token:sources[0].attend(token) if sources else False)
    try:
        src=ContinuousSpeechSource(decode=None,read_mode='ordered_pcm',chat_only=True,diagnostics=True,
            ordinary_audio=(approval,owner,core.dsh) if desktop else (approval,owner,core.dsh._natural_access) if approval.real else (approval,owner),
            on_open=session.on_open,on_onset=session.on_onset,
            on_final=session.on_final,on_incomplete=session.on_incomplete,on_retire=session.on_retire)
    except Exception:
        approval.revoke(owner);session.withdraw();session.join(2);raise
    sources.append(src)
    return session,src
