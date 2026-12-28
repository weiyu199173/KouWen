"""One explicitly provisioned continuous voice session on the original Host.

This is offline-fixture integration, not a general microphone, computer or
model grant. The trusted Capture owner observes the speech. The fixture
intent verdict supplies no words, action or permission. No browser-facing
source identity, second runtime, real provider or visual execution.
"""
from dataclasses import dataclass,field
from math import isfinite
from threading import Event,Lock,Thread
import time
import unicodedata

from desktop.assistant import Assistant
from desktop.assistant.dsh import DshGateway
from desktop.assistant.voice_intent import VoiceIntent
from desktop.voice.controller import STOPS
from desktop.voice.kws_policy import WakeDecision
from desktop.voice.continuous import OrderedSpeechMark
from desktop.voice.mic import SequenceScope, LOCAL_WAKE_PREVIEW_LIMIT
from desktop.voice.wake import WAKE_PHRASES

_PREP_SECONDS=180.
_CAPTURE_SECONDS=30.  # preserve original non-supervised Capture ceiling
_MODES=frozenset(('chat','control'))
_INTENTS=frozenset(('chat','task','revise','clarify'))


@dataclass(eq=False,slots=True)
class _Turn:
    source:object=field(repr=False)
    ordinal:int
    start:float | OrderedSpeechMark
    veto:Event=field(default_factory=Event,repr=False)
    final:tuple|None=field(default=None,repr=False)
    paused:bool=False
    consumed:bool=False
    witness:object=field(default=None,repr=False)
    successor:object=field(default=None,repr=False)
    fixture_veto:Event|None=field(default=None,repr=False)
    fixture_deadline:float|None=field(default=None,repr=False)
    routing_started:bool=False
    dsh_receipt:object=field(default=None,repr=False)


@dataclass(eq=False,slots=True)
class _DirectTaskCaptureHandoff:
    # Original local delegation and private request only. Created after
    # the actual natural reserve succeeds, never from a renderer or model.
    session:object=field(repr=False)
    voice_turn:_Turn=field(repr=False)
    task:object=field(repr=False)
    request:object=field(repr=False)
    ticket:object=field(repr=False)
    grant:object=field(repr=False)
    snapshot:object=field(repr=False)
    access:object=field(repr=False)
    deadline:float
    ready:bool=False
    terminal:bool=False


class ContinuousFixtureSession:
    """Explicit distinct chat/control mode in the original local test Host.

    Onset/retire only set a local instant veto and signal one bounded worker;
    a slower original Host pause or classifier does not block the reader.
    """
    def __init__(self,host,*,mode,authorized,decide,allows,source_current,start_source,stop_source=lambda:None,join_source=lambda timeout:True,
                 release_known=lambda:None,standby_source=lambda source:True,attend_source=lambda source:False,
                 evidence="timed",local_only=False,kws_ready=True,ordered_scope_current=None,
                 direct_local_listen=False,diagnostic_view=None,idle_seconds=None,idle_standby_source=None,
                 capture_seconds=_CAPTURE_SECONDS,local_acoustic_attention=False,natural_dsh=False,natural_team=False,natural_scope_request=False,clock=time.monotonic,ordinary_audio=None):
        from desktop.host import Host
        audio_approval=audio_owner=None
        audio_real=False;official_voice=False
        if ordinary_audio is not None:
            from .ordinary_audio_consent import OrdinaryAudioApproval
            if (type(ordinary_audio) is not tuple or len(ordinary_audio)!=2
                    or type(ordinary_audio[0]) is not OrdinaryAudioApproval or type(ordinary_audio[1]) is not object
                    or type(ordinary_audio[0].real) is not bool or ordinary_audio[0].is_current(ordinary_audio[1]) is not True
                    or (natural_dsh is not False if ordinary_audio[0].official_desktop else natural_dsh is not True)
                    or local_only or kws_ready is not False or direct_local_listen
                    or local_acoustic_attention or idle_seconds is not None or idle_standby_source is not None
                    or clock is not time.monotonic):
                raise ValueError('explicit direct audio mode required')
            audio_approval,audio_owner=ordinary_audio
            audio_real=audio_approval.real;official_voice=audio_approval.official_desktop
            if audio_real and not official_voice and not audio_approval.native_current(audio_owner):
                raise ValueError('native audio consent required')
            # Only the separately chosen direct LONG native scope may have
            # a longer local recording ceiling. A generic seconds setting,
            # old short approval, or old local wake/ASR mode cannot acquire it.
            if (audio_approval.profile not in ("short","long")
                    or audio_approval.capture_seconds!=(60. if audio_approval.profile=="long" else 30.)
                    or type(capture_seconds) not in (int,float) or not isfinite(capture_seconds)
                    or not 0<capture_seconds<=audio_approval.capture_seconds):
                raise ValueError('exact direct audio recording ceiling required')
        if (any(type(flag) is not bool for flag in (natural_dsh,natural_team,natural_scope_request))
                or sum((natural_dsh,natural_team,natural_scope_request,official_voice))>1):
            raise ValueError('invalid natural DSH mode')
        natural_voice=natural_dsh or natural_team or natural_scope_request or official_voice
        if (not isinstance(host,Host) or authorized is not True or mode not in _MODES
                or evidence not in ('timed','ordered_pcm') or evidence=='ordered_pcm' and mode!='chat'
                or type(local_only) is not bool or type(kws_ready) is not bool
                or type(direct_local_listen) is not bool
                or type(local_acoustic_attention) is not bool
                or local_acoustic_attention and (not (local_only or natural_dsh) or not kws_ready
                    or direct_local_listen or idle_seconds is None or evidence!='ordered_pcm')
                or direct_local_listen and (not local_only or kws_ready)
                or diagnostic_view is not None and (not (local_only or natural_voice) or not callable(diagnostic_view))
                or idle_seconds is not None and (type(idle_seconds) not in (int,float) or not isfinite(idle_seconds)
                    or not 1<=idle_seconds<=30 or not kws_ready or direct_local_listen
                    or not callable(idle_standby_source))
                or idle_seconds is None and idle_standby_source is not None
                or type(capture_seconds) not in (int,float) or not isfinite(capture_seconds)
                or not 0<capture_seconds<=_CAPTURE_SECONDS and not
                   (((local_only or natural_voice) and kws_ready and idle_seconds is not None
                    and _CAPTURE_SECONDS<capture_seconds<=LOCAL_WAKE_PREVIEW_LIMIT)
                    or (audio_approval is not None and audio_approval.profile=="long"
                        and _CAPTURE_SECONDS<capture_seconds<=audio_approval.capture_seconds==60.))
                or (evidence=='ordered_pcm')!=(callable(ordered_scope_current))
                or host._pet_preview._platform is not None
                or (decide is not None and not callable(decide))
                or any(not callable(f) for f in (allows,source_current,start_source,stop_source,join_source,release_known,standby_source,attend_source,clock))):
            raise ValueError('explicit distinct continuous local mode required')
        g=host.dsh
        if natural_dsh and (local_only or mode!='chat' or evidence!='ordered_pcm' or
                type(g) is not DshGateway or not g.is_natural_dsh or decide is not None
                or idle_seconds is None and audio_approval is None or not g._native_text_only):
            raise ValueError('exact bounded natural-language DSH gateway required')
        if official_voice:
            from .official_desktop_link import OfficialDesktopLink
            if (type(g) is not OfficialDesktopLink or not g.voice_preview or local_only or mode!='chat'
                    or evidence!='ordered_pcm' or decide is not None or not host._dsh_text_only
                    or g.is_loopback_fixture is audio_real or not audio_approval.desktop_current(audio_owner,g)):
                raise ValueError('exact keyless official desktop voice pairing required')
        elif audio_approval is not None and (g.is_loopback_fixture is not (not audio_real) or g._natural_access.real is not audio_real
                or g._natural_access.max_turns!=1 or g._natural_access.allow_new_roots or g._natural_access.search_allowed
                or audio_real and not audio_approval.dsh_current(audio_owner,g._natural_access)):
            raise ValueError('only the matching one-turn no-search DSH access in direct audio mode')
        if natural_team and (local_only or mode!='chat' or evidence!='ordered_pcm' or not kws_ready
                or type(g) is not DshGateway or not g.is_natural_team_fixture or decide is not None
                or idle_seconds is None or not g.is_loopback_fixture or not g._native_text_only):
            raise ValueError('exact owned fake-only natural Team capability required')
        if natural_scope_request and (local_only or mode!='chat' or evidence!='ordered_pcm' or not kws_ready
                or type(g) is not DshGateway or not g.is_natural_scope_request_fixture or decide is not None
                or idle_seconds is None or not g.is_loopback_fixture or not g._native_text_only):
            raise ValueError('exact owned fake-only natural scope-request capability required')
        if type(g) is DshGateway and (g.is_natural_dsh is not natural_dsh or g.is_natural_team_fixture is not natural_team
                or g.is_natural_scope_request_fixture is not natural_scope_request):
            raise ValueError('natural DSH capability must be explicitly selected')
        if local_only:
            if (mode!='chat' or evidence!='ordered_pcm' or g is not None or host._dsh_text_only
                    or any(value is not None for value in (host.hermes,host.timeline,host.executor,host.draft_executor,
                         host._external_mock,host._vision,host._dictation_panel,host._owned_x11_draft_executor,
                         host.assistant.local_model,host.assistant.external_model))):
                raise ValueError('local-only recognition cannot offer any model or device action')
        elif not official_voice and (type(g) is not DshGateway or not natural_dsh and g.is_loopback_fixture is not True
                or g.is_team_mode is not natural_team or g._native_text_only is not True
                or not (natural_team or natural_scope_request) and not g._env.get('XK_FIXTURE_PORT','').isdigit()
                or host._dsh_text_only is not True):
            raise ValueError('explicit continuous loopback-only mode required')
        self.local_only,self.evidence,self._kws_ready=local_only,evidence,kws_ready
        self.natural_dsh,self.natural_team,self.natural_voice=natural_dsh,natural_team,natural_voice
        self.natural_scope_request=natural_scope_request
        self.official_desktop_voice=official_voice
        self._bounded_fixture=natural_team or natural_scope_request
        self._bounded_access=(g._natural_team_access if natural_team else g._natural_scope_request_access if natural_scope_request else None)
        self._bounded_turns=0;self._bounded_terminal=None;self._bounded_rejections=0
        self.natural_new_roots=natural_dsh and g._natural_access.allow_new_roots
        self._real_multi=natural_dsh and g._natural_access.confirmed_new_roots
        self._natural_access=g._natural_access if natural_dsh else None
        self._natural_accepted=0
        self._next_root=self._new_root_wake=None
        self._direct_local_listen=direct_local_listen;self._diagnostic_view=diagnostic_view
        self._ordinary_audio,self._ordinary_owner=audio_approval,audio_owner
        self._ordinary_real=audio_real
        self._ordinary_partial=None
        self._ordinary_pending_final=None
        self._ordinary_handoff=None
        self._ordinary_feedback_origin=self._ordinary_feedback_ms=self._ordinary_feedback_kind=None
        self._capture_seconds=capture_seconds
        self._idle_seconds,self._idle_standby_source=idle_seconds,idle_standby_source
        self._idle_due=None;self._acoustic_wakes=0;self._idle_returns=0
        self._local_acoustic_attention=local_acoustic_attention
        self._weak_wakes=0;self._target_wakes=0;self._target_idle_returns=0
        self._last_wake_phrase=None;self._last_wake_kind=None
        self._ordered_scope=None;self._ordered_scope_current=ordered_scope_current
        self._local_text=None;self._local_finals=0
        self.host,self.mode,self._decide,self._allows=host,mode,decide,allows
        self._source_current,self._start_source,self._stop_source,self._clock=source_current,start_source,stop_source,clock
        self._join_source,self._release_known=join_source,release_known
        self._standby_source,self._attend_source=standby_source,attend_source
        self._control_authorized=mode=='control';self._control_revision=1
        self._lock=Lock();self._wake=Event()
        self._source=self._turn=self._task=None
        self._completed_natural=None;self._natural_replies=0;self._natural_failures=0
        self._deadline=None;self._grant_until=clock()+_PREP_SECONDS;self._ordinal=0;self._start=None
        if audio_approval is not None:self._grant_until=min(self._grant_until,audio_approval.deadline)
        self._source_stopped=False
        self._requested=False;self._awake=False;self._capture_revision=1;self._request_until=None
        self._status='waiting_mic';self._retired=False
        self._app=host.assistant;self._project=host.dsh_project;self._selection=host._visual_selection
        if not isinstance(self._app,Assistant):raise ValueError('current isolated profile required')
        with host.lock:
            if host._closing or host._continuous_voice is not None or host._dsh_task is not None or host._local_reply is not None:
                raise ValueError('one fresh original Host session required')
            host._continuous_voice=self
            if self.local_only or self.natural_voice:host._pet_preview.enabled=False
        self._worker=Thread(target=self._run,name='kw-continuous-host',daemon=True)
        self._worker.start()

    def _selected(self):
        h=self.host
        return (not h._closing and h._continuous_voice is self and h.assistant is self._app
                and h.dsh_project==self._project and h._visual_selection is self._selection)

    def _ordinary_current_locked(self):
        a,owner=self._ordinary_audio,self._ordinary_owner
        return (a is not None and a.real is self._ordinary_real and a.is_current(owner)
                and (a.desktop_current(owner,self.host.dsh) if self.official_desktop_voice else
                     not self._ordinary_real or a.native_current(owner)
                     and a.dsh_current(owner,self._natural_access)
                     and self.host.dsh._natural_access is self._natural_access))

    def _ordinary_task_release_mode(self):
        return bool((self._ordinary_real or self.official_desktop_voice) and self._ordinary_audio is not None
                    and self._ordinary_audio.profile=="long")

    def _task_ticket_current(self,ticket):
        return (self.host.dsh._voice_task_ticket is ticket if self.official_desktop_voice
                else self._natural_access._active is ticket)

    def _ordinary_handoff_current_locked(self,fact,*,ready=False):
        a=self._ordinary_audio
        return (type(fact) is _DirectTaskCaptureHandoff and self._ordinary_handoff is fact
                and fact.session is self and self._ordinary_task_release_mode()
                and not self._retired and self._selected() and self._ordinary_current_locked()
                and fact.deadline==a.deadline and self._clock()<fact.deadline
                and self._task_ticket_current(fact.ticket)
                and self._turn is fact.voice_turn and not fact.voice_turn.veto.is_set()
                and fact.voice_turn.fixture_veto is a._veto and not a._veto.is_set()
                and fact.task is self.host._dsh_task
                and (self._task is fact.task or self._task is None and not fact.ready)
                and (self.host._local_reply is fact.request
                     or fact.terminal and self.host._local_reply is None)
                and not fact.request.revoked and (not ready or fact.ready))

    def _bind_ordinary_task_capture(self,task,request,ticket):
        """Only the original Host's accepted local reserve can arm closure.

        Called under Host.lock; short local state checks only. Source
        request outside the session lock does not join or touch devices.
        """
        from .natural_dsh import _Grant
        from .ordinary_audio_consent import OrdinaryCaptureGrant
        from .ordinary_asr_official import OfficialAsrAccess,OrdinaryAudioTranscript
        from .official_desktop_speech import OfficialDesktopAsrAccess,OfficialVoiceTaskTicket
        required_ticket=OfficialVoiceTaskTicket if self.official_desktop_voice else _Grant
        required_access=OfficialDesktopAsrAccess if self.official_desktop_voice else OfficialAsrAccess
        with self._lock:
            t=self._turn;a,owner=self._ordinary_audio,self._ordinary_owner
            pending=self._ordinary_pending_final
            if (not self._ordinary_task_release_mode() or self._ordinary_handoff is not None
                    or t is None or not t.consumed or t.final is None or pending is None
                    or not self._valid_locked(t.source,t) or self._task is not None
                    or self.host._dsh_task is not task or self.host._local_reply is not request
                    or request.revoked or type(ticket) is not required_ticket
                    or ticket.scope!=(task.task_id,task.revision,request.id)
                    or not self._task_ticket_current(ticket)):
                return None
            access,receipt,grant=pending
            if (type(access) is not required_access or type(receipt) is not OrdinaryAudioTranscript
                    or type(grant) is not OrdinaryCaptureGrant or access._grant is not grant
                    or access._approval is not a or access._audio_owner is not owner or access._delivered is not receipt
                    or grant.proof.approval is not a or grant.proof.owner is not owner
                    or receipt.final is not True or receipt.snapshot.proof is not grant.proof
                    or receipt.snapshot.ordinal!=t.ordinal or receipt.text.strip()!=t.final[1]
                    or not a.capture_is_bound(owner,grant.proof)):
                return None
            fact=_DirectTaskCaptureHandoff(self,t,task,request,ticket,grant,receipt.snapshot,access,a.deadline)
            self._ordinary_handoff=fact
            self._ordinary_pending_final=None
            self._ordinary_partial=None
        if grant.proof.source.arm_ordinary_task_release(fact) is not True:
            with self._lock:
                if not self._retired:self._retire_locked("unconfirmed")
            return None
        return fact

    def _await_ordinary_task_capture_release(self,fact):
        """Original ask worker, before claim/admission/model I/O."""
        with self._lock:
            if not self._ordinary_handoff_current_locked(fact):return False
            grant,access=fact.grant,fact.access
        source=grant.proof.source
        try:
            released=(self._join_source(3) is True and source.ordinary_task_released(fact) is True
                      and self._release_known() is True)
            # Clear the independent ASR key/raw snapshots, never revoke the
            # parent DSH capability on normal and positively known closure.
            drained=(released and access._retire_transport() is True and access.report()["drained"] is True)
        except Exception:drained=False
        if drained:
            with self._lock:
                if self._ordinary_handoff_current_locked(fact) and self._task is fact.task:
                    fact.ready=True;fact.snapshot=fact.access=None
                    self._awake=False;self._local_text=None
                    self._wake.set()
                    return True
        self.withdraw()
        return False

    def _valid_locked(self,source,turn=None):
        fact=self._ordinary_handoff
        if fact is not None:
            return (source is fact.voice_turn.source and (turn is None or turn is fact.voice_turn)
                    and self._ordinary_handoff_current_locked(fact,ready=True))
        return (not self._retired and self._source is source and source is not None
                and (self._ordinary_audio is None or self._ordinary_current_locked())
                and self._deadline is not None and self._clock()<self._deadline
                and self._selected() and (turn is None or self._turn is turn and not turn.veto.is_set()
                    and (turn.fixture_veto is None or not turn.fixture_veto.is_set()
                         and turn.fixture_deadline is not None and self._clock()<turn.fixture_deadline)))

    def _local_live(self,turn):
        with self._lock:return self._valid_locked(turn.source,turn)

    def _live(self,turn):
        # No source lock under our lock; on_onset may be on the reader.
        with self._lock:
            if not self._valid_locked(turn.source,turn):return False
            if self._ordinary_handoff is not None:
                # Exact task-owned liveness only after actual known source
                # release. Neither this nor future tickets mint audio scope.
                return self.host._local_reply is self._ordinary_handoff.request
        if self._source_current(turn.source,turn.ordinal) is not True:return False
        with self._lock:return self._valid_locked(turn.source,turn)

    def view(self):
        with self._lock:
            handoff=self._ordinary_handoff
            remaining=0 if self._deadline is None or self._retired or handoff is not None else max(0,int(self._deadline-self._clock()+.999))
            turn=self._turn
            local_text=self._local_text if self.local_only or self.natural_voice else None
            direct_partial=self._ordinary_partial
            result=dict(mode=self.mode,status=self._status,remainingSeconds=remaining,scope='local_recognition' if self.local_only else 'native_dsh_team_fixture' if self.natural_team else 'native_dsh_scope_request_fixture' if self.natural_scope_request else ('native_dsh' if self.host.dsh._natural_access.real else 'native_dsh_fixture') if self.natural_dsh else ('native_dsh' if self._ordinary_real else 'native_dsh_fixture') if self.official_desktop_voice else 'local_fixture',
                        evidence=self.evidence,kwsReady=self._kws_ready,transcript=None,
                        localFinals=self._local_finals if self.local_only or self.natural_voice else 0,sourceOpened=self._source is not None,
                        listening=self._source is not None and not self._retired and remaining>0,
                        awake=self._awake and not self._retired and handoff is None,requested=self._requested,
                        controlAuthorized=self._control_authorized,controlRevision=self._control_revision,
                        directLocalListen=self._direct_local_listen,acousticWakes=self._acoustic_wakes,idleReturns=self._idle_returns,
                        acousticFollowups=self._weak_wakes,targetWakes=self._target_wakes,
                        targetIdleReturns=self._target_idle_returns,naturalReplies=self._natural_replies,naturalFailures=self._natural_failures)
            if self.natural_dsh or self.official_desktop_voice:result['naturalAcceptedTurns']=self._natural_accepted
            if self._ordinary_audio is not None:
                result['directOrdinaryAudio' if self._ordinary_real else 'directOrdinaryAudioFixture']=True
                result["ordinaryTaskFeedbackElapsedMs"]=self._ordinary_feedback_ms
                result["ordinaryTaskFeedbackKind"]=self._ordinary_feedback_kind
                if handoff is not None:result["ordinaryTaskCaptureRelease"]="known" if handoff.ready else "pending"
            if self.natural_team:result.update(teamBatchExhausted=not self._bounded_available(),teamRejectedTurns=self._bounded_rejections)
            if self.natural_scope_request:result.update(scopeRequestBatchExhausted=not self._bounded_available(),scopeRequestRejectedTurns=self._bounded_rejections)
        # No stale local caption from another actual source/utterance. Never
        # hold our own lock across source liveness checks.
        if local_text is not None and turn is not None and self._live(turn):
            with self._lock:
                if self._valid_locked(turn.source,turn) and self._local_text is local_text:
                    result['transcript']=local_text
                    if self._ordinary_audio is not None:result['transcriptKind']='final'
        elif direct_partial is not None:
            pturn,access,receipt,grant=direct_partial
            # Recheck the actual official current provisional outside the
            # session lock. It can be superseded by a real final at any time.
            if pturn is turn and self._live(pturn) and self._ordinary_receipt(access,receipt,grant,complete=False):
                with self._lock:
                    if (self._ordinary_partial is direct_partial and self._valid_locked(pturn.source,pturn)
                            and pturn.final is None and not pturn.consumed):
                        result['transcript']=receipt.text;result['transcriptKind']='partial'
        # Only the explicit local QA supplies this aggregate read-only source
        # witness. Nothing from the diagnostic source changes permissions.
        if self._diagnostic_view is not None:
            result['localDiagnostic']=self._diagnostic_view()
        return result

    def natural_budget_observation(self, task, request_id, *, terminal):
        # Only used by the same Host's exact current text-turn publication.
        # No peer, different selection or closed source, and no new task.
        if not self.natural_dsh:return None
        def exact():
            return (self._task is task and self.host._dsh_task is task
                    and self._valid_locked(self._source))
        with self._lock:
            if not exact():return None
            access=self.host.dsh._natural_access
        fact=access.budget_observation((task.task_id,task.revision),request_id,terminal=terminal)
        if fact is None:return None
        with self._lock:
            if not exact() or self.host.dsh._natural_access is not access:return None
            # All natural modes now count accepted complete Host turns at
            # commit, and reservations may still fail before any worker.
            if not 1<=fact["boundTurns"]<=self._natural_accepted<=access.max_turns:return None
            return {**fact,"acceptedTurns":self._natural_accepted}

    def ordinary_released_budget_current(self,task,request_id,view):
        """Read-only publication fence for a positively released direct task.

        The just-sampled source can be closed normally while the exact
        original task remains current. A local driver close receipt never
        confers another send/permission; it only permits the current meter.
        """
        if type(view) is not dict:return False
        diagnostic=view.get("localDiagnostic")
        if (view.get("ordinaryTaskCaptureRelease")!="known" or view.get("directOrdinaryAudio") is not True
                or view.get("listening") is not False or view.get("awake") is not False
                or type(view.get("remainingSeconds")) is not int or view["remainingSeconds"]!=0
                or type(view.get("naturalAcceptedTurns")) is not int or view["naturalAcceptedTurns"]!=1
                or view.get("status") not in ("delegated_text","reply") or type(diagnostic) is not dict
                or diagnostic.get("directProfile")!="long" or diagnostic.get("directLaneRetireKind")!="normal_release"
                or diagnostic.get("retireReason")!="complete_released"
                or diagnostic.get("directFinalPublished") is not True or diagnostic.get("directFinalTaken") is not True
                or diagnostic.get("ordinaryCaptureBound") is not False):return False
        def exact(fact):
            return (fact is not None and self._task is task and fact.task is task and fact.request.id==request_id
                    and self._natural_accepted==1 and self._status==view["status"]
                    and self._ordinary_handoff_current_locked(fact,ready=True))
        with self._lock:
            fact=self._ordinary_handoff
            if not exact(fact):return False
            source=fact.grant.proof.source
        if source.ordinary_task_released(fact) is not True:return False
        with self._lock:return exact(fact)

    def capture_view(self):
        with self._lock:
            requested,retired,awake,opened=self._requested,self._retired,self._awake,self._source is not None
            revision=self._capture_revision
            handoff=self._ordinary_handoff
        if handoff is not None and not retired:
            if handoff.ready:
                return dict(available=True,active=False,stage='off',hint='本次完整语段已核对，麦克风已释放；同一DSH文字任务仍可等待，Stop撤回。',captureRevision=revision)
            return dict(available=True,active=False,stage='releasing',hint='正在确认本次麦克风释放；尚未开始DSH请求。',captureRevision=revision)
        if retired and requested:
            if self._release_known() is not True:
                return dict(available=True,active=True,stage='release_unknown',hint='本次本地监听已撤回，麦克风释放未核实。' if self.local_only else '语音操控已撤回，麦克风释放未核实。',captureRevision=revision)
            stage,active,hint='off',False,'本次本地识别已关闭；没有发送模型。' if self.local_only else '本次语音操控已关闭，语音权限已撤回；其他独立委托不受影响。'
        elif retired:
            stage,active,hint='expired',False,'本次待命许可已结束，不自动开启麦克风。'
        elif not requested:
            stage,active,hint='off',False,'本机未监听。请明确开启本次本地连续识别；不会发送模型或操作电脑。' if self.local_only else '本机未监听。请明确开启本次持续唤醒演练；无真实模型或电脑操作。'
            if self._real_multi:hint='本机未监听。本人开启本次有限授权后，可使用已获准的 DSH 文字与公开搜索服务；尚未发送，不操作电脑。'
        elif not opened:
            stage,active,hint='starting',True,'正在打开本机麦克风。' if self._real_multi else '正在打开本机演练麦克风。'
        elif awake:
            stage,active,hint='instruction',True,('本次已明确开启聆听，仅本地连续识别，不调用模型。' if self._direct_local_listen else '本次已唤醒，可连续说多句，仅本地识别，不调用模型。') if self.local_only else '本次已唤醒，可继续说，不必逐句点击。仍无真实电脑操作。'
        else:
            stage,active,hint='wake',True,'本机待命：可说「你好，叩问」或「叩问，帮我」；未唤醒不发送。' if self._kws_ready else '本次未配置本地唤醒模型，请点球一次备用唤醒；不采用虚假或文字猜测唤醒。'
        if self._ordinary_audio is not None and not retired:
            if self._ordinary_real:
                if not requested:hint='本机未监听。本人开启已确认本次普通云语音直开；无电脑操作。'
                elif not opened:hint='正在打开本次普通云听写麦克风。'
                elif awake:
                    hint=('本次长句云听写，看到正在聆听后自然说一句；1.5秒安静后自动结句，无需手动发送。仅本次批准的声音和文字，无电脑操作。'
                          if self._ordinary_audio.profile=="long" else
                          '本次直接云听写，须等待实际安静门和声源就绪；看到正在聆听再说一句。仅本次批准的音频和文字，无电脑操作。')
                else:hint='本次直开委托已停止；不会自动提交新语段，请关闭麦克风。'
            else:
                if not requested:hint='本机未监听。本人开启本次虚构普通云语音直开；无真实服务或电脑操作。'
                elif not opened:hint='正在打开本次直开演练麦克风。'
                elif awake:hint='本次直开听写演练，先通过实际安静门；仅虚构ASR/文字，无真实服务或电脑操作。'
                else:hint='本次直开委托已停止；不会自动提交新语段，请关闭麦克风结束本次演练。'
        return dict(available=True,active=active,stage=stage,hint=hint,captureRevision=revision)

    def request_capture(self,enabled,revision):
        if type(enabled) is not bool or type(revision) is not int:return False
        with self._lock:
            if self._retired or not self._selected() or revision!=self._capture_revision:return False
            if enabled:
                if (self._requested or self._clock()>=self._grant_until
                        or self._ordinary_audio is not None and not self._ordinary_current_locked()):return False
                self._requested=True;self._capture_revision+=1
                self._request_until=min(self._grant_until,self._clock()+self._capture_seconds)
                deadline=self._request_until;self._status='starting'
            elif not self._requested:return False
        if not enabled:return self.withdraw()
        # Do not hold the Host lock or our state lock across device startup.
        # The trusted one-use source latches even a pre-token stop, closing
        # the race between this recheck and calling its asynchronous start.
        with self._lock:
            if self._retired:return False
        try:started=self._start_source(deadline)
        except Exception:started=False
        if started is None or started is False:
            self.withdraw();return False
        return True

    def on_open(self,source,deadline):
        now=self._clock()
        if (source is None or type(deadline) not in (float,int) or not isfinite(deadline)
                or not now<deadline):return False
        # The asynchronous on_open may race start's return. Recheck the
        # actual bound source itself rather than trust an old foreign token.
        if self._source_current(source,None) is not True:return False
        with self._lock:
            if (not self._requested or self._request_until is None or deadline>self._request_until
                    or self._source is not None or self._retired or not self._selected()):return False
            self._source,self._deadline=source,deadline
            self._status='standby';self._wake.set()
            revision=self._capture_revision
        # QA-only: the already accepted explicit mic gesture starts a local
        # recognition test. It is not an acoustic wake or a new grant.
        # No Host/session lock is held across the source attention operation.
        if self._ordinary_audio is not None:return self.attend(revision,ordinary_open=True)
        if self._direct_local_listen:return self.attend(revision)
        return True

    @staticmethod
    def _ordered_mark(mark):
        return (type(mark) is OrderedSpeechMark and type(mark.scope) is SequenceScope
                and type(mark.sequence) is int and type(mark.scope.floor) is int
                and mark.scope.floor<mark.sequence<2**53)

    def on_onset(self,source,ordinal,start):
        if type(ordinal) is not int or not 0<ordinal<2**53:return False
        if self.evidence=='timed':
            if type(start) not in (int,float) or not isfinite(start) or start<0:return False
        elif not self._ordered_mark(start) or self._ordered_scope_current(source,start.scope) is not True:return False
        with self._lock:
            if not self._valid_locked(source) or ordinal<=self._ordinal:return False
            if self.evidence=='ordered_pcm':
                if (self._ordered_scope is not None and start.scope is not self._ordered_scope
                        or self._start is not None and start.sequence<=self._start.sequence):return False
                self._ordered_scope=start.scope
            elif self._start is not None and start<=self._start:return False
            if self._turn is not None:self._turn.veto.set()
            self._local_text=None;self._ordinary_partial=None;self._ordinary_pending_final=None;self._idle_due=None;self._completed_natural=None
            self._turn=_Turn(source,ordinal,start)
            self._ordinal,self._start=ordinal,start
            self._status='speech_onset' if self._awake else 'standby';self._wake.set()
            return True

    @staticmethod
    def _text_ok(text):
        return (type(text) is str and 0<len(text.strip())<=2000 and
                not any(unicodedata.category(c) in ('Cc','Cf','Cs','Zl','Zp') for c in text))

    def _matching_final(self,source,ordinal,start,end):
        turn=self._turn
        if (turn is None or not self._valid_locked(source,turn) or type(ordinal) is not int
                or turn.ordinal!=ordinal or turn.final is not None or turn.consumed):return False
        if self.evidence=='ordered_pcm':
            return (self.mode=='chat' and self._ordered_mark(start) and self._ordered_mark(end)
                    and start.scope is end.scope is turn.start.scope is self._ordered_scope
                    and start.sequence<=turn.start.sequence<end.sequence
                    and turn.start.sequence-start.sequence<=6)
        return (type(start) in (int,float) and type(end) in (int,float)
                and isfinite(start) and isfinite(end) and 0<=start<=turn.start<end and turn.start-start<=.25)

    def on_wake(self,source,ordinal,start,end,decision):
        # Wake is only attention. It can neither authorize scope nor promote
        # chat to control. Only the existing exact local fusion agreement.
        if self.evidence=='ordered_pcm' and (not self._ordered_mark(start) or self._ordered_scope_current(source,start.scope) is not True):return False
        if type(decision) is not WakeDecision:return False
        weak=self._local_acoustic_attention and decision.source=='acoustic_followup' and decision.command is None
        if (decision.source!='agreement' and not weak or decision.phrase not in WAKE_PHRASES
                or decision.command is not None and not self._text_ok(decision.command)):return False
        with self._lock:
            if self._awake or not self._matching_final(source,ordinal,start,end):return False
            self._awake=True;self._status='listening';self._acoustic_wakes+=1
            self._weak_wakes+=int(weak);self._target_wakes+=int(decision.phrase=='你好叩问')
            self._last_wake_phrase,self._last_wake_kind=decision.phrase,decision.source
            # Only this fresh acoustic decision (not a timer, click, late
            # callback or prior awake conversation) can open a new root.
            if self.natural_new_roots and self._next_root is not None:
                self._new_root_wake=self._next_root
            turn=self._turn
            if decision.command is None:
                turn.consumed=True;turn.paused=True;self._arm_idle_locked()
            else:
                turn.final=(end,decision.command.strip())
                if self.natural_voice:self._local_text=turn.final[1];self._local_finals+=1
            self._wake.set()
            return True

    def on_final(self,source,ordinal,start,end,text):
        if self._ordinary_audio is not None:return False
        return self._accept_final(source,ordinal,start,end,text)

    def _on_ordinary_direct_fixture_final(self,grant,snapshot,text,*,veto):
        """Internal direct QA: actual bound source snapshot, no real receiver."""
        from .ordinary_audio_consent import OrdinaryCaptureGrant,DirectAudioSnapshot
        approval,owner=self._ordinary_audio,self._ordinary_owner
        if (approval is None or self._ordinary_real or approval.real is not False or type(grant) is not OrdinaryCaptureGrant
                or type(snapshot) is not DirectAudioSnapshot or snapshot.complete is not True
                or type(veto) is not Event or veto.is_set()
                or not approval.snapshot_current(owner,grant,snapshot)):
            return False
        proof=grant.proof
        return self._accept_final(proof.token,snapshot.ordinal,snapshot.start,snapshot.end,text,
                                  fixture_veto=veto,fixture_deadline=grant.deadline)

    def _ordinary_receipt(self,access,receipt,grant,*,complete):
        """Exact official new audio receiver and its current unique receipt.
        Call outside the Host session lock; no provider I/O is performed.
        """
        from .ordinary_audio_consent import OrdinaryCaptureGrant,DirectAudioSnapshot
        from .ordinary_asr_official import OfficialAsrAccess,OrdinaryAudioTranscript
        approval,owner=self._ordinary_audio,self._ordinary_owner
        from .official_desktop_speech import OfficialDesktopAsrAccess
        required_access=OfficialDesktopAsrAccess if self.official_desktop_voice else OfficialAsrAccess
        if (approval is None or (not approval.desktop_current(owner,self.host.dsh) if self.official_desktop_voice
                                 else not self._ordinary_real or not approval.native_current(owner))
                or type(access) is not required_access or type(receipt) is not OrdinaryAudioTranscript
                or type(grant) is not OrdinaryCaptureGrant or access._approval is not approval
                or access._audio_owner is not owner or access._grant is not grant
                or receipt.final is not complete or type(receipt.snapshot) is not DirectAudioSnapshot
                or receipt.snapshot.complete is not complete or receipt.snapshot.proof is not grant.proof
                or not self._text_ok(receipt.text)):
            return False
        if not approval.snapshot_current(owner,grant,receipt.snapshot):return False
        return (access.candidate_current(owner,receipt) if complete else access.caption_current(owner,receipt)) is True

    def _on_ordinary_direct_partial(self,access,receipt,grant):
        if not self._ordinary_receipt(access,receipt,grant,complete=False):return False
        snap=receipt.snapshot
        if self._ordered_scope_current(grant.proof.token,snap.start.scope) is not True:return False
        with self._lock:
            if not self._awake or not self._matching_final(grant.proof.token,snap.ordinal,snap.start,snap.end):return False
            self._ordinary_partial=(self._turn,access,receipt,grant)
            return True

    def _on_ordinary_direct_final(self,access,receipt,grant):
        if not self._ordinary_receipt(access,receipt,grant,complete=True):return False
        snap=receipt.snapshot;proof=grant.proof
        # Carry the exact approval's synchronous local veto into original
        # Host acceptance/voice_current and late model reply. Never accept
        # an arbitrary final text through this new ordinary source mode.
        return self._accept_final(proof.token,snap.ordinal,snap.start,snap.end,receipt.text,
                                  fixture_veto=self._ordinary_audio._veto,
                                  fixture_deadline=grant.deadline,direct_grant=grant,
                                  official_final=(access,receipt,grant))

    def _on_ordinary_fixture_final(self,source,ordinal,start,end,text,*,veto,deadline):
        """Private owned ASR receipt fence; cannot select a real DSH receiver.

        The source/owner already checked its immutable native PCM receipt.
        Carry its local veto into this exact original turn, not a separate
        task. Its irrevocable Event is checked at the same session accept
        transaction and by the original voice_current admission/response.
        This method is never a command/HTTP/native launcher entry point.
        """
        if (self._ordinary_audio is not None or self.natural_dsh is not True or self.local_only or self.evidence!='ordered_pcm'
                or type(veto) is not Event or type(deadline) not in (float,int)
                or not isfinite(deadline) or self._clock is not time.monotonic):return False
        return self._accept_final(source,ordinal,start,end,text,fixture_veto=veto,fixture_deadline=deadline)

    def _accept_final(self,source,ordinal,start,end,text,*,fixture_veto=None,fixture_deadline=None,direct_grant=None,official_final=None):
        if self._ordinary_audio is not None and (fixture_veto is None or (self._ordinary_real or self.official_desktop_voice) and direct_grant is None):return False
        if not self._text_ok(text):return False
        if self.evidence=='ordered_pcm' and (not self._ordered_mark(start) or self._ordered_scope_current(source,start.scope) is not True):return False
        with self._lock:
            # Raw standby text is never kept or submitted; the trusted
            # acoustic owner supplies only on_wake for an agreement.
            if not self._awake or not self._matching_final(source,ordinal,start,end):return False
            if fixture_veto is not None:
                g=self.host.dsh
                if self.official_desktop_voice:
                    from .official_desktop_link import OfficialDesktopLink
                    from .official_desktop_speech import OfficialDesktopAsrAccess
                    from .ordinary_audio_consent import OrdinaryCaptureGrant
                    from .ordinary_asr_official import OrdinaryAudioTranscript
                    a,owner=self._ordinary_audio,self._ordinary_owner
                    if (type(g) is not OfficialDesktopLink or not self._ordinary_current_locked()
                            or type(direct_grant) is not OrdinaryCaptureGrant or direct_grant.proof.approval is not a
                            or direct_grant.proof.owner is not owner or direct_grant.proof.token is not source
                            or direct_grant.proof.scope is not start.scope or fixture_veto is not a._veto
                            or fixture_veto.is_set() or fixture_deadline!=direct_grant.deadline
                            or not self._clock()<fixture_deadline<=self._deadline
                            or not a.capture_is_bound(owner,direct_grant.proof)
                            or type(official_final) is not tuple or len(official_final)!=3
                            or type(official_final[0]) is not OfficialDesktopAsrAccess
                            or type(official_final[1]) is not OrdinaryAudioTranscript or official_final[2] is not direct_grant
                            or official_final[0]._grant is not direct_grant or official_final[0]._approval is not a
                            or official_final[0]._audio_owner is not owner or official_final[0]._delivered is not official_final[1]
                            or official_final[1].final is not True or official_final[1].text!=text
                            or official_final[1].snapshot.proof is not direct_grant.proof
                            or official_final[1].snapshot.ordinal!=ordinal):
                        return False
                    self._ordinary_pending_final=official_final
                elif (type(g) is not DshGateway or g.is_loopback_fixture is not (direct_grant is None) or not g._native_text_only
                        or g._natural_access is not self._natural_access
                        or self.host._pet_preview._platform is not None
                        or fixture_veto.is_set() or not self._clock()<fixture_deadline<=self._deadline):
                    return False
                if not self.official_desktop_voice and direct_grant is not None:
                    from .ordinary_audio_consent import OrdinaryCaptureGrant
                    a,owner=self._ordinary_audio,self._ordinary_owner
                    if (a is None or not self._ordinary_real or self._natural_access.real is not True
                            or not self._ordinary_current_locked() or type(direct_grant) is not OrdinaryCaptureGrant
                            or direct_grant.proof.approval is not a or direct_grant.proof.owner is not owner
                            or direct_grant.proof.token is not source or direct_grant.proof.scope is not start.scope
                            or fixture_veto is not a._veto or fixture_deadline!=direct_grant.deadline
                            or not a.capture_is_bound(owner,direct_grant.proof)):
                        return False
                elif not self.official_desktop_voice and (self._natural_access.real is not False or self._ordinary_real):return False
                if not self.official_desktop_voice and self._ordinary_task_release_mode():
                    from .ordinary_asr_official import OfficialAsrAccess,OrdinaryAudioTranscript
                    if (type(official_final) is not tuple or len(official_final)!=3
                            or type(official_final[0]) is not OfficialAsrAccess or type(official_final[1]) is not OrdinaryAudioTranscript
                            or official_final[2] is not direct_grant or official_final[0]._grant is not direct_grant
                            or official_final[0]._approval is not a or official_final[0]._audio_owner is not owner
                            or official_final[0]._delivered is not official_final[1]
                            or official_final[1].final is not True or official_final[1].text!=text
                            or official_final[1].snapshot.proof is not direct_grant.proof
                            or official_final[1].snapshot.ordinal!=ordinal):return False
                    self._ordinary_pending_final=official_final
                # Attach BEFORE publication. A concurrent local retirement
                # between this check and publication is still visible to
                # _valid_locked, _live, and the original Host wire gate.
                self._turn.fixture_veto=fixture_veto
                self._turn.fixture_deadline=fixture_deadline
            self._turn.final=(end,text.strip())
            self._ordinary_partial=None
            if self.natural_voice:self._local_text=self._turn.final[1];self._local_finals+=1
            self._wake.set()
            return True

    def on_incomplete(self,source,ordinal,reason):
        # Incomplete utterances may leave the old task paused, never resume it.
        with self._lock:
            turn=self._turn
            if (turn is None or not self._valid_locked(source,turn) or turn.ordinal!=ordinal
                    or turn.final is not None or turn.consumed):return False
            turn.consumed=True;self._status='incomplete' if self._awake else 'standby'
            self._ordinary_partial=None
            self._arm_idle_locked();self._wake.set()
            return True

    def on_retire(self,source,reason):
        with self._lock:
            if self._retired or self._source is not None and self._source is not source:return False
            self._retire_locked('source_retired')
            return True

    def _retire_locked(self,status):
        self._retired=True;self._status=status;self._capture_revision+=1
        # Only the approval's local Event/key veto while this lock is held.
        # Actual transport retirement is outside in original source.stop().
        if self._ordinary_audio is not None:self._ordinary_audio.veto(self._ordinary_owner)
        self._local_text=None;self._ordinary_partial=None;self._ordinary_pending_final=None;self._idle_due=None
        if self._ordinary_handoff is not None:
            self._ordinary_handoff.snapshot=self._ordinary_handoff.access=None
        self._next_root=self._new_root_wake=None
        if self._bounded_fixture:self._bounded_access.close()
        # Owner's latest explicit choice: close microphone and revoke this
        # voice-control grant together. A task Stop alone does NOT do this.
        self._control_authorized=False;self._control_revision+=1
        if self._turn is not None:self._turn.veto.set()
        self._wake.set()

    def withdraw(self):
        with self._lock:
            if self._retired:return False
            self._retire_locked('withdrawn')
        self._stop_once()
        return True

    def _stop_once(self):
        with self._lock:
            if self._source_stopped:return
            self._source_stopped=True
        self._stop_source()

    def join(self,timeout=3):
        self._worker.join(timeout)
        return not self._worker.is_alive()

    def shutdown_confirmed(self,timeout=1.):
        self.withdraw()
        start=self._clock()
        if not self.join(timeout):return False
        if not self._requested:return True
        return (self._join_source(max(0,timeout-(self._clock()-start))) is True
                and self._release_known() is True)

    def task_stopped(self,task,confirmed):
        pending=False
        # Called by the original Host only for its exact stopped task.
        # Preserve microphone standby and the independent control grant.
        with self._lock:
            if self._task is not task:return
            if self._turn is not None:self._turn.veto.set()
            if confirmed:
                self._task=None
                if self._bounded_fixture:
                    self._bounded_terminal=None
                    self._bounded_access.close()  # one root; Stop preserves source only
                if self.natural_new_roots and not self._retired:
                    if self._real_multi:
                        # No new-root proof until the existing source actually
                        # confirms its standby transition.
                        pending=True;self._next_root=self._new_root_wake=None
                    else:
                        proof=self.host.dsh._natural_access.seal_root((task.task_id,task.revision))
                        self._next_root=(task,proof)
                        self._new_root_wake=None
            elif self.natural_new_roots:self._next_root=self._new_root_wake=None
            self._completed_natural=None;self._ordinary_partial=None
            self._awake=False;self._idle_due=None
            if not self._retired:self._status='stopped' if confirmed else 'stop_unconfirmed'
            if (self.natural_dsh or self.official_desktop_voice) and not confirmed:
                # The original Host has not confirmed this exact task's
                # shared Stop. Do not let another wake/correction resurrect
                # its unknown effects, in either single- or multi-root mode.
                # The captured capability's synchronous veto does no I/O.
                if not self._retired:self._retire_locked('stop_unconfirmed')
                if self.official_desktop_voice:self.host.dsh.reset()
                else:self._natural_access.retire_batch()
                # The Host deliberately retains the exact unknown-stop
                # task/error and explicit Stop control. This source is no
                # longer its execution owner and must not auto-retry the
                # same shared revoke from _run's teardown.
                self._task=None
            source=self._source if not self._retired else None
        if (self.natural_dsh or self.official_desktop_voice) and not confirmed:
            self._stop_once()
            return
        if self._real_multi:
            try:ready=source is not None and self._standby_source(source) is True
            except Exception:ready=False
            if not ready:
                self.withdraw()
            elif pending:
                with self._lock:
                    exact=(not self._retired and self._source is source and self._task is None and not self._awake)
                    if exact:
                        proof=self.host.dsh._natural_access.seal_root((task.task_id,task.revision))
                        self._next_root=(task,proof);self._new_root_wake=None
                if not exact:self.withdraw()
        elif source is not None and self._standby_source(source) is not True:
            self.withdraw()  # failed source transition, not a new permission

    def attend(self,revision,*,ordinary_open=False):
        """Trusted explicit backup click; wakes attention, grants nothing."""
        if (type(revision) is not int or self._ordinary_audio is not None and ordinary_open is not True):return False
        with self._lock:
            source=self._source
            if (self._awake or revision!=self._capture_revision or not self._valid_locked(source)
                    or self.natural_new_roots and self._next_root is not None):return False
        if self._attend_source(source) is not True:return False
        with self._lock:
            if not self._valid_locked(source) or revision!=self._capture_revision:return False
            if self._turn is not None:self._turn.veto.set();self._turn.consumed=True;self._turn.paused=True
            self._awake=True;self._status='listening';self._last_wake_phrase=self._last_wake_kind=None;self._arm_idle_locked()
            return True

    def _unoccupied_attention_locked(self):
        if self._task is None:return self.host._dsh_task is None
        if self._bounded_fixture and self._bounded_terminal is self._task:
            return self.host._dsh_task is self._task
        return (self.natural_new_roots and self._next_root is not None
                and self._next_root[0] is self._task and self.host._dsh_task is self._task)

    def _arm_idle_locked(self):
        # No speech silence ends an accepted task. This idle timer is solely
        # the otherwise unoccupied attention window after wake/complete speech.
        self._idle_due=(min(self._deadline,self._clock()+self._idle_seconds)
                        if self._idle_seconds is not None and self._awake and not self._retired
                        and self._deadline is not None and self._unoccupied_attention_locked() else None)

    def _idle_ready_locked(self):
        t=self._turn
        return (self._idle_due is not None and self._clock()>=self._idle_due
                and self._awake and self._unoccupied_attention_locked()
                and self._valid_locked(self._source)
                and (t is None or t.consumed and t.final is None and t.paused))

    def _idle_return(self):
        with self._lock:
            if not self._idle_ready_locked():return False
            source,due,turn,phrase=self._source,self._idle_due,self._turn,self._last_wake_phrase
        committed=False
        def confirm():
            nonlocal committed
            # Called under the source signal gate, not its reader condition.
            # A real onset or newer wake changes the exact witness first.
            with self._lock:
                if (self._source is not source or self._idle_due!=due
                        or self._turn is not turn or not self._idle_ready_locked()):return False
                if turn is not None:turn.veto.set()
                self._awake=False;self._local_text=None;self._idle_due=None
                self._new_root_wake=None
                self._status='standby';committed=True
                return True
        try:accepted=self._idle_standby_source(source,confirm) is True
        except Exception:accepted=False
        if committed:
            if accepted:
                with self._lock:
                    self._idle_returns+=1;self._target_idle_returns+=int(phrase=='你好叩问')
            else:self.withdraw()  # local veto already set, uncertain source cannot resume
        return committed

    def _ordinary_observe_feedback_from(self,approval,owner,origin):
        """One content-free same-worker relative timing origin; no authority."""
        if type(origin) not in (float,int) or not isfinite(origin):return False
        with self._lock:
            if (self._ordinary_audio is not approval or self._ordinary_owner is not owner
                    or self._ordinary_feedback_origin is not None or self._retired or self._requested
                    or not 0<=self._clock()-origin<=1):return False
            self._ordinary_feedback_origin=origin;return True

    def natural_completed(self,task,answered):
        """Accepted terminal text result, not proof of an external effect."""
        with self._lock:
            if (type(answered) is not bool or not self.natural_voice or self._task is not task or self._retired
                    or self.host._dsh_task is not task):return
            fact=self._ordinary_handoff
            if fact is not None:
                if (not fact.ready or fact.task is not task or fact.terminal or self._turn is not fact.voice_turn
                        or fact.voice_turn.veto.is_set() or fact.request.revoked or not self._ordinary_current_locked()
                        or self._clock()>=fact.deadline):return
                fact.terminal=True
                self._status="reply" if answered else "unconfirmed"
            elif not self._awake:return
            self._natural_replies+=int(answered);self._natural_failures+=int(not answered)
            if self._ordinary_feedback_origin is not None and self._ordinary_feedback_ms is None:
                elapsed=int((self._clock()-self._ordinary_feedback_origin)*1000)
                if 0<=elapsed<=180000:
                    self._ordinary_feedback_ms=elapsed
                    self._ordinary_feedback_kind="reply" if answered else "failure"
            if self._bounded_fixture:self._bounded_terminal=task
            self._completed_natural=(task,self._turn);self._wake.set()

    def _natural_standby(self):
        with self._lock:
            ended=self._completed_natural
            if ended is None or not self.natural_voice or self._ordinary_handoff is not None:return False
            source=self._source
        committed=False
        def confirm():
            nonlocal committed
            with self._lock:
                task,turn=ended
                if (self._completed_natural is not ended or self._task is not task
                        or self._turn is not turn or self.host._dsh_task is not task
                        or not self._valid_locked(source) or not self._awake):return False
                self._completed_natural=None;self._awake=False;self._status='standby'
                self._idle_due=None;self._local_text=None
                if self.natural_new_roots:
                    proof=self.host.dsh._natural_access.seal_root((task.task_id,task.revision))
                    self._next_root=(task,proof);self._new_root_wake=None
                if turn is not None:turn.veto.set()
                committed=True
                return True
        try:accepted=self._idle_standby_source(source,confirm) is True
        except Exception:accepted=False
        if committed and not accepted:self.withdraw()
        return committed

    def _set(self,turn,status):
        with self._lock:
            if self._turn is turn and not self._retired:self._status=status

    def _prepare_official_delegation(self,turn,text):
        """Consume one sealed final. Only D may arm the existing reservation."""
        with self._lock:
            pending=self._ordinary_pending_final
            if (pending is None or not self._valid_locked(turn.source,turn)
                    or not turn.consumed or turn.routing_started or turn.final is None
                    or turn.final[1]!=text):
                return False
            turn.routing_started=True
        access,receipt,grant=pending
        # No Host/session lock across the decision boundary. Revalidate the
        # exact receipt after a delayed result, including expiry and Stop.
        if not self._ordinary_receipt(access,receipt,grant,complete=True):return False
        try:
            route=self.host._official_final_route(text)
        except Exception:
            return False
        if type(route) is not str or route!='D':
            return False
        if not self._ordinary_receipt(access,receipt,grant,complete=True):return False
        h=self.host
        with h.lock:
            if (not self._live(turn) or h._dsh_task is not None or self._task is not None
                    or h._local_reply is not None or h._dsh_speech is not None):
                return False
            turn.witness=h._bind_dsh_onset(lambda:self._local_live(turn))
            if turn.witness is None:return False
            with self._lock:
                if self._ordinary_pending_final is not pending or not self._valid_locked(turn.source,turn):
                    if h._dsh_speech is turn.witness:h._dsh_speech=None
                    return False
                turn.dsh_receipt=receipt
            return True

    def reserve_official_voice(self,prompt,voice_current):
        # Called only by exact original CompanionHost before its existing
        # local delegation transaction. Same selected current consumed
        # voice turn and candidate, not a public typed command or text claim.
        if not self.official_desktop_voice or not callable(voice_current):return False
        with self._lock:
            t=self._turn;pending=self._ordinary_pending_final
            if (t is None or not t.consumed or t.final is None or t.final[1]!=prompt
                    or pending is None or not self._valid_locked(t.source,t)):
                return False
            access,receipt,grant=pending
            if t.dsh_receipt is not receipt:return False
            t.dsh_receipt=None  # one attempt, including a refused/unknown outcome
        if voice_current() is not True or access.candidate_current(self._ordinary_owner,receipt) is not True:
            return False
        return self.host.dsh.reserve_voice(receipt)

    def _natural_available(self):
        # Every bounded natural batch spends accepted complete Host turns
        # even if the worker cannot claim or enter the relay.
        return (self._natural_accepted<self.host.dsh._natural_access.max_turns
                and self.host.dsh._natural_access.has_turn_budget())

    def _bounded_available(self):
        # This local fixture also spends accepted Host turns conservatively;
        # a failed/late worker bind must not turn into a third accepted goal.
        return self._bounded_turns<2 and self._bounded_access.has_turn_budget()

    def _pause(self,turn):
        h=self.host
        with h.lock:
            if not self._local_live(turn) or h._dsh_task is not self._task:return False
            if self._bounded_fixture and not self._bounded_available() and (self._task is None or self._bounded_terminal is self._task):
                # Exhausted/closed batch has no new worker authority. A new
                # utterance still may be local Stop; don't rewrite a completed
                # receipt merely to reject another model turn.
                return True
            if (self.natural_dsh and not self.natural_new_roots
                    and not self._natural_available() and h._local_reply is None):
                # No active worker remains: a fourth sentence cannot replace
                # an already settled notification or create a new revision.
                # Its exact local Stop grammar is still processed below.
                return True
            if self.natural_new_roots:
                with self._lock:
                    next_root=self._next_root;wake=self._new_root_wake
                if next_root is not None:
                    # A genuinely ended root stays in history; never pause a
                    # completed result to manufacture a correction.
                    if (wake is not next_root or wake[1] is None
                            or not h._natural_predecessor_locked(self,self._task)):
                        return False
                    turn.successor=wake[1]
                    return True
            # An already witnessed actual onset is a veto even if its
            # following final is incomplete. This never submits or grants.
            turn.witness=h._bind_dsh_onset(lambda:self._local_live(turn))
            if self._bounded_fixture:self._bounded_terminal=None
            return turn.witness is not None

    def _stop_owned(self):
        h=self.host
        with h.lock:
            if self._task is not None and h._dsh_task is self._task and h._task_matches(self._task):
                fact=self._ordinary_handoff
                if (fact is not None and fact.terminal and fact.task is self._task
                        and h._local_reply is None and (h._dsh_completed is self._task
                            or h._reply_source=="dsh_text_failed")):
                    return True  # clean settled text receipt, not a running task
                ok=h._dsh_stop_locked(self._task)
                if ok:self._task=None
                return ok
            return self._task is None

    def _process(self,turn):
        if not self._live(turn):return
        _,text=turn.final
        if self.local_only:
            # This branch NEVER touches DSH, SQLite task/dialogue writes or
            # external services. A latest local caption only, cleared at the
            # next onset, exit, loss or deadline. It is not an AI response.
            if text.rstrip('。！!，,').strip() in STOPS:
                with self._lock:
                    if not self._valid_locked(turn.source,turn):return
                    self._awake=False;self._local_text=None;self._idle_due=None;self._status='standby'
                    source=self._source
                if self._standby_source(source) is not True:self.withdraw()
                return
            with self._lock:
                if self._valid_locked(turn.source,turn):
                    self._local_text=text;self._local_finals+=1;self._status='local_text'
            return
        # Only the existing exact, full, locally decoded stop grammar.
        # Negation, quotation and partials do not become a stop command.
        if text.rstrip('。！!，,').strip() in STOPS:
            h=self.host
            attention_only=False
            with h.lock:
                if not self._live(turn) or h._dsh_task is not self._task:return
                with self._lock:
                    if (self.natural_new_roots and self._next_root is not None
                            or self._bounded_fixture and self._task is None):
                        # The previous result is already settled. A local
                        # Stop with only attention open must not rewrite it.
                        self._awake=False;self._idle_due=None;self._local_text=None
                        self._new_root_wake=None;self._status='standby'
                        turn.veto.set();source=self._source;attention_only=True
                if not attention_only:self._set(turn,'stopped' if self._stop_owned() else 'stop_unconfirmed')
            if attention_only and self._standby_source(source) is not True:self.withdraw()
            return
        if self.official_desktop_voice and not self._prepare_official_delegation(turn,text):
            # The current preview grants only one D handoff. Other routes
            # never fall through to chat, create a Session or post input.
            self._set(turn,'unconfirmed')
            return
        # No standalone classification call. In the same original DSH
        # text turn ask for a strict voice intent response. An optional
        # trusted fixture verdict remains useful only for deterministic
        # source/owner tests. Ordinary chat still accepts ordinary text.
        structured=self._decide is None and self.mode=='control'
        if self._decide is None:kind='interpret' if structured else 'chat'
        else:
            try:kind=self._decide(self.mode,text,self._task)
            except Exception:kind='clarify'
            if type(kind) is not str or kind not in _INTENTS:kind='clarify'
        if self.mode=='chat' and kind!='chat':kind='clarify'
        if self.mode=='control' and kind=='chat':kind='clarify'
        if kind=='revise' and self._task is None:kind='clarify'
        if kind=='task' and self._task is not None:kind='clarify'  # one foreground demo
        if self.mode=='control' and not self._control_authorized:kind='clarify'
        h=self.host
        with h.lock:
            if not self._live(turn) or h._dsh_task is not self._task:return
            fresh_root=turn.successor is not None
            if self.natural_dsh and not self._natural_available():
                # Active earlier work already received its onset veto; a
                # settled root or empty local attention stays undisturbed.
                if turn.witness is not None and h._speech_current_locked(turn.witness):
                    h.phase,h.detail='done','本次 DSH 语音批次额度已到；旧执行已阻断，新语句未发送。'
                self._set(turn,'batch_exhausted')
                return
            if self._bounded_fixture and not self._bounded_available():
                with self._lock:
                    if not self._valid_locked(turn.source,turn):return
                    self._bounded_rejections+=1;self._status='batch_exhausted'
                    # Return to the SAME owned standby. Keep a real terminal
                    # tree/result intact if it already settled.
                    self._completed_natural=(self._task,turn);self._wake.set()
                return
            if fresh_root:
                with self._lock:
                    exact=(self.natural_new_roots and self._new_root_wake is self._next_root
                           and self._next_root is not None and self._next_root[1] is turn.successor)
                if not exact or not h._natural_predecessor_locked(self,self._task):return
            elif not h._speech_current_locked(turn.witness):return
            try:allowed=kind!='clarify' and self._allows(self.mode,kind,text,self._task) is True
            except Exception:allowed=False
            if not allowed:
                h.phase,h.detail='done','本机已收到完整语段，但意图或本会话范围不足；未交给模型、未操作。'
                self._set(turn,'clarify')
                return
            previous=self._task
            intent=VoiceIntent(text,previous.goal if previous is not None else None,previous.original_goal if previous is not None else None) if structured else None
            if intent is not None and intent.prompt() is None:
                h.phase,h.detail='done','本轮语音与原目标超出可核对范围。未发送，请说得更简短。'
                self._set(turn,'clarify');return
            # Original DSH task/revision/SDK/progress/receipt. The injected
            # verdict supplies no text: the full recognized sentence is used.
            success=h._ask_dsh_locked(text,revise=previous if not fresh_root and kind in ('revise','chat','interpret') and previous else None,
                source='voice',fresh=True,voice_current=lambda:self._live(turn),voice_intent=intent,
                on_voice_intent=(lambda status:self._set(turn,status)) if intent is not None else None,
                natural_successor=turn.successor)
            if (success and h._dsh_task is not None and h._dsh_profile is self._app
                    and (not fresh_root or h._dsh_task is not previous and h._dsh_task.revision==1
                         and (previous is None or previous.task_id!=h._dsh_task.task_id))):
                self._task=h._dsh_task
                if (self.natural_dsh or self.official_desktop_voice) and self._task is not previous:
                    with self._lock:self._natural_accepted+=1
                if self._bounded_fixture:
                    with self._lock:self._bounded_turns+=1;self._bounded_terminal=None
                if fresh_root:
                    with self._lock:self._next_root=self._new_root_wake=None
                self._set(turn,'delegated_text')
            else:self._set(turn,'unconfirmed')

    def _run(self):
        try:
            while True:
                self._wake.wait(.05);self._wake.clear()
                with self._lock:
                    if self._retired:break
                    fact=self._ordinary_handoff
                    limit=fact.deadline if fact is not None else self._request_until if self._request_until is not None else self._grant_until
                    if (not self._selected() or self._clock()>=limit
                            or fact is not None and not self._ordinary_current_locked()):
                        self._retire_locked('expired' if self._selected() else 'owner_changed');break
                    turn=self._turn
                    # Legacy correction sessions pause on onset. Official
                    # one-shot speech defers DSH binding until after routing.
                    pause=self._awake and turn is not None and not turn.paused
                if self._natural_standby() or self._idle_return():continue
                if pause:
                    if not self.local_only and not self.official_desktop_voice and not self._pause(turn):
                        with self._lock:
                            if self._turn is turn:
                                turn.consumed=True;turn.paused=True
                                if self.natural_dsh and not self._natural_available():
                                    turn.final=None;self._local_text=None;self._status='batch_exhausted'
                                    self._arm_idle_locked()
                                else:self._status='pause_unconfirmed'
                        continue
                    with self._lock:
                        if self._turn is turn:
                            turn.paused=True
                            if not turn.consumed and not self.official_desktop_voice:self._status='speech_paused'
                with self._lock:
                    turn=self._turn
                    if (turn is not None and turn.fixture_veto is not None and turn.paused
                            and not turn.consumed and (turn.fixture_veto.is_set()
                                or self._clock()>=turn.fixture_deadline)):
                        # Already locally queued, but this private fixture
                        # receipt was retired before original task admission.
                        # Do not leave a phantom queued caption or fabricate
                        # completion/idle for an actually active prior task.
                        turn.final=None;turn.consumed=True;self._local_text=None
                        self._status='incomplete';self._arm_idle_locked()
                        continue
                    if (turn is None or not turn.paused or turn.consumed or turn.final is None or
                            not self._valid_locked(turn.source,turn)):continue
                    turn.consumed=True
                try:self._process(turn)
                finally:
                    if self.official_desktop_voice and turn.witness is not None:
                        # A rejected admission must not leave the next voice
                        # turn permanently blocked. Never clear a newer witness.
                        with self.host.lock:
                            if self.host._dsh_speech is turn.witness:
                                self.host._dsh_speech=None
                    with self._lock:
                        turn.dsh_receipt=None
                        turn.final=None
                        if self._turn is turn:self._arm_idle_locked()
        finally:
            with self._lock:
                if not self._retired:self._retire_locked('unconfirmed')
            try:self._stop_once()
            finally:self._stop_owned()  # only this voice session's exact task
