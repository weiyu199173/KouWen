"""One explicitly opened, clock-attested local speech source.

Capture has one reader. A separate bounded worker decodes *complete* utterances.
No network, device control, semantic command parsing, recording, or authority
is provided here. A Host must still check current(source, ordinal) and its
own exact scope/turn at use. Signals are trusted in-process, never HTTP tokens.
"""
from collections import deque
from dataclasses import dataclass, field
import math
import threading
import time
import unicodedata

from .controller import FOLLOW_SILENT_END, MAX_FRAMES, MIN_VOICED, SILENT_END, voiced_pcm
from .kws_policy import decide_wake
from .local_asr import MAX_TEXT_CHARS
from .ordered_audio_fixture import OrderedAudioFixture,MIN_FIXTURE_PREFIX_FRAMES
from .mic import (ORDINARY_LONG_CAPTURE_LIMIT,Capture, MicrophoneSessionExpired, MicrophoneTeardownError, SESSION_LIMIT, LOCAL_WAKE_PREVIEW_LIMIT,
                  TimedFrame, SequenceFrame, SequenceScope, MicError, CAPTURE_FAILURE_KINDS)

_FRAME_STALL = 1.0  # no fabricated silence or endless invisible failure
_REASONS = frozenset(("withdrawn", "temporary_mute", "expired", "capture_failed", "release_unknown",
                       "decoder_backlog", "frame_stall", "callback_rejected", "callback_failed"))


@dataclass(frozen=True, slots=True)
class OrderedSpeechMark:
    """Callback-frame index in one exact *untimed* local-text scope, not seconds."""
    scope: SequenceScope = field(repr=False)
    sequence: int


@dataclass(frozen=True, slots=True)
class _Final:
    ordinal: int
    epoch: int
    standby: bool
    start: float | OrderedSpeechMark
    end: float | OrderedSpeechMark
    pcm: bytes = field(repr=False)
    sealed_ns: int | None = field(default=None, repr=False)
    last_voice_observed_ns: int | None = field(default=None, repr=False)


class _Utterance:
    """Existing followup gate and pre/terminal PCM, with original frame support."""
    def __init__(self, *, max_frames=MAX_FRAMES, quiet_end=FOLLOW_SILENT_END, trim_limit_tail=False, adaptive=False, min_voiced=MIN_VOICED):
        self.max_frames=max_frames
        self.quiet_end=quiet_end
        self._base_quiet_end=quiet_end
        self._adaptive=adaptive
        if type(min_voiced) is not int or min_voiced not in (3,MIN_VOICED):raise ValueError("reviewed voiced frame bound")
        self.min_voiced=min_voiced
        self.trim_limit_tail=trim_limit_tail
        self.pre = deque(maxlen=5)
        self.frames = []
        self.voiced = self.quiet = 0
        self.discard = False
        self.ordinal = None

    def clear(self):
        self.pre.clear()
        self.frames.clear()
        self.voiced = self.quiet = 0
        self.discard = False
        self.ordinal = None
        self.quiet_end=self._base_quiet_end

    def feed(self, frame, loud):
        if not self.frames and not self.discard:
            if not loud:
                self.pre.append(frame)
                return None
            self.frames.extend(self.pre)
            self.pre.clear()
        # Experimental acoustic endpoint for the new listening lane only.
        # A substantial internal pause or longer speech extends the tail;
        # do not infer semantic completion or ASR text from an energy flag.
        if self._adaptive and loud and not self.discard:
            if self.voiced>=34 or self.voiced>0 and self.quiet>=6:
                self.quiet_end=max(self.quiet_end,26)  # 780ms at 30ms/frame
        self.quiet = 0 if loud else self.quiet + 1
        if self.discard:
            if self.quiet >= self.quiet_end:
                self.clear()
            return None
        self.frames.append(frame)
        self.voiced += int(loud)
        # As in the original whole-final gate, do not include unbounded
        # settling silence. An interior pause counts again if speech resumes.
        size = len(self.frames) - max(0, self.quiet-SILENT_END)
        # The new long mode may use only part of its true terminal quiet
        # at the upload cap. If speech resumes, every intervening frame
        # again belongs to the same original retained segment.
        effective_size=len(self.frames)-self.quiet if self.trim_limit_tail else size
        if effective_size > self.max_frames:
            self.frames.clear()
            self.voiced = 0
            self.discard = True
            return ("too_long", None)
        if self.quiet < self.quiet_end:
            return None
        if self.trim_limit_tail:size=min(size,self.max_frames)
        frames = self.frames[:size]
        result = ("final", frames) if self.voiced >= self.min_voiced else ("short", None)
        self.clear()
        return result


class ContinuousSpeechSource:
    """One-use capture plus at most one queued and one running final.

    start is an explicit user-authorized trusted call, not an auto-wake grant.
    Optional acoustic KWS runs locally before decoding standby speech; if
    configured, only the original exact acoustic+text agreement awakens it.
    Without it a source remains in standby until trusted click attention;
    no acoustic/ASR-only or network fallback.
    A callback must not access devices or perform I/O on open/onset/incomplete/
    wake/retire. Return literally True to accept those signals except retire.
    on_final runs on the worker without the source state lock; recheck current
    and your own scope under the Host transaction before consuming a final.
    """
    def __init__(self, *, decode, on_open, on_onset, on_final, on_retire,
                 on_incomplete=None, detect_wake=None, on_wake=None,
                 start_capture=Capture.start, clock=time.monotonic, read_mode="timed", chat_only=False, diagnostics=False, local_wake_preview=False,ordinary_audio=None,listening_fixture=None,aggregate_timings=None):
        approval=owner=direct_dsh=None
        listening=listening_owner=stream_transcribe=None
        if listening_fixture is not None:
            from desktop.assistant.ordinary_audio_consent import _ListeningGeneration
            if (type(listening_fixture) is not tuple or len(listening_fixture)!=3
                    or type(listening_fixture[0]) is not _ListeningGeneration
                    or not listening_fixture[0].current(listening_fixture[1])
                    or not callable(listening_fixture[2]) or ordinary_audio is not None
                    or decode is not None or detect_wake is not None or on_wake is not None
                    or read_mode!="ordered_pcm" or chat_only is not True or local_wake_preview
                    or clock is not time.monotonic):
                raise ValueError("exact continuous listening source required")
            listening,listening_owner,stream_transcribe=listening_fixture
            if listening.approval.real:
                from desktop.assistant.continuous_listening import exact_native_asr
                if start_capture!=Capture.start or not exact_native_asr(listening.approval,stream_transcribe):
                    raise ValueError("exact native listening capture and signed adapter required")
            elif start_capture==Capture.start:raise ValueError("explicit synthetic capture factory required")
        direct_real=False
        direct_profile="short"
        direct_seconds=SESSION_LIMIT
        direct_frames=MAX_FRAMES
        direct_quiet=FOLLOW_SILENT_END
        direct_prefix=MAX_FRAMES
        if ordinary_audio is not None:
            from desktop.assistant.ordinary_audio_consent import OrdinaryAudioApproval
            if (type(ordinary_audio) is not tuple or len(ordinary_audio) not in (2,3)
                    or type(ordinary_audio[0]) is not OrdinaryAudioApproval or type(ordinary_audio[1]) is not object
                    or type(ordinary_audio[0].real) is not bool or ordinary_audio[0].is_current(ordinary_audio[1]) is not True
                    or read_mode!="ordered_pcm" or chat_only is not True or local_wake_preview is not False
                    or decode is not None or detect_wake is not None or on_wake is not None or clock is not time.monotonic):
                raise ValueError("explicit direct source required")
            approval,owner=ordinary_audio[:2]
            # Exact typed consent determines the sole new long profile.
            # No user/renderer argument chooses endpoint parameters.
            direct_profile=approval.profile
            params=(approval.capture_seconds,approval.max_segment_frames,approval.silence_frames,approval.max_prefix_frames)
            if (direct_profile=="long" and params==(ORDINARY_LONG_CAPTURE_LIMIT,666,50,34)):
                direct_seconds,direct_frames,direct_quiet,direct_prefix=params
            elif direct_profile!="short" or params!=(SESSION_LIMIT,MAX_FRAMES,FOLLOW_SILENT_END,MAX_FRAMES):
                raise ValueError("exact direct audio profile required")
            direct_real=approval.real
            if approval.official_desktop:
                if (len(ordinary_audio)!=3 or not approval.desktop_current(owner,ordinary_audio[2])
                        or start_capture!=Capture.start):
                    raise ValueError("exact keyless official desktop audio and paired permission required")
                direct_dsh=ordinary_audio[2]
            elif direct_real:
                if (len(ordinary_audio)!=3 or not approval.native_current(owner)
                        or not approval.dsh_current(owner,ordinary_audio[2]) or start_capture!=Capture.start):
                    raise ValueError("exact new native audio and bound DSH permission required")
                direct_dsh=ordinary_audio[2]
            elif len(ordinary_audio)!=2:raise ValueError("fake direct source cannot carry a real DSH grant")
        if (type(read_mode) is not str or read_mode not in ("timed","ordered_pcm")
                or read_mode=="ordered_pcm" and chat_only is not True
                or type(diagnostics) is not bool or diagnostics and read_mode!="ordered_pcm"
                or aggregate_timings is not None and type(aggregate_timings) is not bool
                or type(local_wake_preview) is not bool
                or local_wake_preview and (read_mode!="ordered_pcm" or chat_only is not True
                                            or detect_wake is None or on_wake is None)
                or (approval is None and listening is None and not callable(decode))
                or not all(callable(f) for f in (on_open,on_onset,on_final,on_retire,start_capture,clock))
                or on_incomplete is not None and not callable(on_incomplete)
                or (detect_wake is not None and (not callable(detect_wake) or not callable(on_wake)))
                or (detect_wake is None and on_wake is not None)):
            raise TypeError("trusted speech source callbacks required")
        self._decode,self._open,self._onset,self._final,self._retire = decode,on_open,on_onset,on_final,on_retire
        self._incomplete,self._detect_wake,self._wake = on_incomplete,detect_wake,on_wake
        self._start_capture,self._clock = start_capture,clock
        self._read_mode=read_mode
        self._local_wake_preview=local_wake_preview
        self._ordinary_approval,self._ordinary_owner=approval,owner
        self._listening,self._listening_owner,self._stream_transcribe=listening,listening_owner,stream_transcribe
        self._stream_active=self._stream_receipt=self._stream_segment=None
        self._stream_claimed=False
        self._stream_issue=None
        # Detailed performance clocks are explicit for the real native
        # lane; retain pre-existing synthetic fixture timing by default.
        # State counters and the actual VAD/ASR admission stay independent.
        timing=(listening is not None and diagnostics and
                (aggregate_timings is True or aggregate_timings is None and not listening.approval.real))
        self._stream_timing=deque(maxlen=128) if timing else None
        self._endpoint_timing=deque(maxlen=128) if self._stream_timing is not None else None
        self._ordinary_real,self._ordinary_dsh=direct_real,direct_dsh
        self._ordinary_profile=direct_profile
        self._ordinary_capture_seconds=direct_seconds
        self._ordinary_max_frames=direct_frames
        self._ordinary_quiet_end=direct_quiet
        self._ordinary_prefix_frames=direct_prefix
        self._ordinary_capture_started=False
        self._ordinary_task_close=None
        self._ordinary_task_closed=None
        self._ordinary_attended=False
        self._ordinary_proof=self._ordinary_lane=None
        self._ordinary_proof_taken=False
        # A notification only. The worker must still claim the exact proof
        # and snapshot under the source condition and recheck consent.
        self._ordinary_ready = threading.Event()
        self._ordinary_started_at=None
        self._ordinary_elapsed_ms=None
        self._cond=threading.Condition(threading.RLock())
        self._signals=threading.RLock()
        self._cancel=threading.Event()
        self._token=None
        self._deadline=None
        self._capture=self._scope=None
        self._reader=self._decoder=None
        self._reason=None
        self._release_known=None
        self._epoch=0
        self._ordinal=0
        self._latest=None
        self._sealed=False
        self._awake=False
        # Dormant local-memory fixture tap, never a real audio send path.
        self._fixture_audio=None
        self._fixture_audio_bound_epoch=None
        self._fixture_snapshot_epoch=None
        self._fixture_attention_confirmed=False
        self._fixture_attention_anchor=None
        self._fixture_local_decode_active=False
        self._reset_quiet=read_mode=="ordered_pcm"
        self._pending=None
        # Optional local recognition aggregates only. No PCM, ASR text,
        # acoustic identifiers or timestamps are recorded here.
        self._diagnostic=(dict(validFrames=0,voicedFrames=0,quietFrames=0,
            consecutiveQuiet=0,maxConsecutiveQuiet=0,quietGatePasses=0,
            gatePending=True,attentionAccepted=0,onsets=0,segments=0,
            decodeStarted=0,decodeAccepted=0,decodeActive=False,incompleteCount=0,
            incompleteReason=None,readerStage="not_open",retireReason=None,captureFailureKind=None) if diagnostics else None)

    def _direct_elapsed_ms(self,now):
        # Diagnostic only. Use the already observed receipt clock, not a
        # separate probe or a claim about physical sample/voice times.
        try:
            elapsed=now-self._ordinary_started_at
            if math.isfinite(elapsed) and elapsed>=0:
                return min(int(self._ordinary_capture_seconds*1000),int(elapsed*1000))
        except Exception:pass
        return None

    def _timing_marks_for_claimed_final(self,receipt):
        # Same private source+job only, from one monotonic host clock. No
        # PCM/text, no re-claim, no mutation, no time derived from input ID.
        with self._cond:
            job=self._stream_active
            if (self._stream_timing is None or job is None or receipt is not self._stream_receipt
                    or not self._stream_claimed or (receipt.epoch,receipt.ordinal)!=(job.epoch,job.ordinal)
                    or job.last_voice_observed_ns is None or job.sealed_ns is None):return None
            return job.last_voice_observed_ns,job.sealed_ns

    def diagnostic_view(self):
        with self._cond:
            if self._diagnostic is None:return None
            result=dict(self._diagnostic)
            if self._stream_timing is not None:
                samples=tuple(self._stream_timing)
                def percentile(col,q):
                    values=sorted(row[col] for row in samples)
                    return values[max(0,math.ceil(q*len(values))-1)] if values else None
                result["listeningLatency"]={"sampleCount":len(samples),
                    "completedCount":result["decodeAccepted"],
                    **{name:{"p50Ms":percentile(i,.50),"p95Ms":percentile(i,.95)}
                       for i,name in enumerate(("queue","asr","host","sealedToAccepted"))}}
                endpoints=tuple(self._endpoint_timing)
                def ep(i,q):
                    vals=sorted(row[i] for row in endpoints)
                    return vals[math.ceil(len(vals)*q)-1] if vals else None
                result["listeningEndpoint"]={"sampleCount":len(endpoints),"sealedCount":result["segments"],
                    "lastVoicedObservationToSeal":{"p50Ms":ep(0,.50),"p95Ms":ep(0,.95)},
                    "quietAudioTail":{"p50Ms":ep(1,.50),"p95Ms":ep(1,.95)}}
            if self._ordinary_approval is not None:
                proof=self._ordinary_proof
                result["sourceElapsedMs"]=self._ordinary_elapsed_ms
                result["directProfile"]=self._ordinary_profile
                if self._ordinary_profile=="long":
                    for key in ("lastVoicedElapsedMs","hardFinalPublishedElapsedMs","hardFinalQuietFrames"):
                        result.setdefault(key,None)
                result.update(self._ordinary_lane._diagnostic_locked() if self._ordinary_lane is not None else
                    dict(directLaneRetireKind=None,directPrefixPublished=False,directFinalPublished=False,
                         directPrefixTaken=False,directFinalTaken=False))
                result["ordinaryCaptureBound"]=bool(
                    self._ordinary_proof_taken and self._ordinary_proof_live_locked(proof)
                    and self._ordinary_lane._reason is None
                    and self._ordinary_approval.capture_is_bound(self._ordinary_owner,proof))
            return result

    @property
    def read_mode(self):
        return self._read_mode

    @property
    def release_known(self):
        with self._cond:return self._release_known

    @property
    def reason(self):
        with self._cond:return self._reason or ("complete_released" if self._ordinary_task_closed is not None else None)

    def start(self, *, authorized, seconds=SESSION_LIMIT, deadline=None):
        persistent=self._listening is not None and self._listening.approval.activation is not None
        if persistent:
            if (authorized is not True or seconds is not None or deadline is not None
                    or not self._listening.approval.authority_current(self._listening_owner)):return None
            now=self._clock();end=float("inf")
        else:
            if (authorized is not True or type(seconds) not in (int,float)
                    or not math.isfinite(seconds) or not 0<seconds<=(self._ordinary_capture_seconds if self._ordinary_approval is not None
                             else LOCAL_WAKE_PREVIEW_LIMIT if self._local_wake_preview else SESSION_LIMIT)
                    or deadline is not None and (type(deadline) not in (int,float) or not math.isfinite(deadline))):
                return None
            now=self._clock()
            end=min(now+seconds,deadline) if deadline is not None else now+seconds
        if self._ordinary_approval is not None:end=min(end,self._ordinary_approval.deadline)
        if self._listening is not None:end=min(end,self._listening.deadline)
        if end<=now:return None
        with self._cond:
            if self._token is not None or self._reason is not None or self._cancel.is_set():return None
            if self._ordinary_approval is not None and (not self._ordinary_current()
                    or self._ordinary_approval.reserve_source(self._ordinary_owner,self) is not True):
                return None
            if self._listening is not None and not self._listening.bind(self._listening_owner,self):return None
            token=self._token=object()
            self._deadline=end
            if self._ordinary_approval is not None:self._ordinary_started_at=now
            if self._ordinary_approval is None:
                self._decoder=threading.Thread(target=self._decode_loop, name="kw-local-speech-final", daemon=True)
            self._reader=threading.Thread(target=self._read_loop,args=(seconds,),name="kw-local-speech-reader",daemon=True)
            if self._decoder is not None:self._decoder.start()
            self._reader.start()
            return token

    def _current_locked(self, source, ordinal=None, epoch=None):
        return (source is self._token and source is not None and not self._cancel.is_set()
                and self._deadline is not None and self._clock()<self._deadline
                and (self._ordinary_approval is None or self._ordinary_current())
                and (self._listening is None or self._listening.current(self._listening_owner))
                and self._capture is not None
                and (self._capture.sequence_scope_is_live(self._scope) if self._read_mode=="ordered_pcm"
                     else self._capture.timed_scope_is_live(self._scope))
                and (ordinal is None or type(ordinal) is int and self._latest==ordinal)
                and (epoch is None or self._epoch==epoch))

    def current(self, source, utterance=None):
        """Instant source/ordinal freshness only; no input or outside grant."""
        with self._cond:return self._current_locked(source,utterance)

    def ordered_scope_current(self,source,scope):
        """Only this actual receive-order scope; never an ADC proof."""
        with self._cond:
            return (self._read_mode=='ordered_pcm' and type(scope) is SequenceScope
                    and scope is self._scope and self._current_locked(source))

    def _ordinary_current(self):
        try:
            a,owner=self._ordinary_approval,self._ordinary_owner
            return (a.real is self._ordinary_real and a.is_current(owner) is True
                    and a.profile==self._ordinary_profile and
                    (a.capture_seconds,a.max_segment_frames,a.silence_frames,a.max_prefix_frames)==
                    (self._ordinary_capture_seconds,self._ordinary_max_frames,self._ordinary_quiet_end,self._ordinary_prefix_frames)
                    and (a.desktop_current(owner,self._ordinary_dsh) is True if a.official_desktop
                         else not self._ordinary_real or a.native_current(owner) is True
                         and a.dsh_current(owner,self._ordinary_dsh) is True))
        except Exception:return False

    def _ordinary_quiet_ready_locked(self,frame):
        from desktop.assistant.ordinary_audio_consent import DirectAudioSourceProof
        from .ordinary_direct_source import _DirectAudioLane
        if (self._ordinary_approval is None or self._ordinary_proof is not None or not self._ordinary_attended
                or not self._awake or self._reset_quiet or self._latest is not None or self._pending is not None
                or self._decoder is not None or type(frame) is not SequenceFrame or frame.scope is not self._scope
                or not self._current_locked(self._token)):
            return False
        proof=DirectAudioSourceProof(self._ordinary_approval,self._ordinary_owner,self,self._token,
                                    self._scope,self._epoch,frame.sequence,self._deadline)
        self._ordinary_proof=proof
        self._ordinary_lane=_DirectAudioLane(self,proof)
        self._ordinary_ready.set()
        return True

    def _ordinary_proof_live_locked(self,proof):
        # Local-only witness, no approval.current() recursion; does not
        # call any sender or claim real ADC. Read under original condition.
        return (self._ordinary_approval is not None and self._ordinary_lane is not None
                and proof is self._ordinary_proof and proof is not None and proof.source is self and proof.approval is self._ordinary_approval
                and proof.owner is self._ordinary_owner and proof.scope is self._scope
                and proof.epoch==self._epoch and self._awake and not self._reset_quiet
                and self._current_locked(proof.token,epoch=proof.epoch))

    def take_ordinary_audio_proof(self,owner):
        with self._cond:
            proof=self._ordinary_proof
            if (owner is not self._ordinary_owner or self._ordinary_proof_taken
                    or not self._ordinary_proof_live_locked(proof) or self._ordinary_lane._reason is not None):
                return None
            self._ordinary_proof_taken=True
            return proof

    def ordinary_audio_proof_current(self,proof):
        with self._cond:
            return (self._ordinary_proof_taken and self._ordinary_proof_live_locked(proof)
                    and self._ordinary_lane._reason is None)

    def take_ordinary_audio_snapshot(self,owner,proof):
        with self._cond:
            if (owner is not self._ordinary_owner or not self.ordinary_audio_proof_current(proof)
                    or not self._ordinary_approval.capture_is_bound(owner,proof)):
                return None
            return self._ordinary_lane.take_snapshot(owner)

    def ordinary_audio_snapshot_current(self,proof,snapshot):
        with self._cond:
            return (self.ordinary_audio_proof_current(proof)
                    and self._ordinary_approval.capture_is_bound(self._ordinary_owner,proof)
                    and self._ordinary_lane.snapshot_current(self._ordinary_owner,snapshot))

    def arm_ordinary_task_release(self,fact):
        """Exact actual accepted original task asks the reader to close.

        Only a complete actual source-selected and already-taken snapshot.
        This never extends a capture, opens a device or generates authority.
        Request is short and memory only; driver closure stays reader-owned.
        """
        from desktop.assistant.continuous_voice import _DirectTaskCaptureHandoff,ContinuousFixtureSession
        from desktop.assistant.ordinary_audio_consent import OrdinaryCaptureGrant,DirectAudioSnapshot
        from desktop.assistant.ordinary_asr_official import OfficialAsrAccess,OrdinaryAudioTranscript
        from desktop.assistant.natural_dsh import _Grant
        from desktop.assistant.official_desktop_speech import OfficialDesktopAsrAccess,OfficialVoiceTaskTicket
        if type(fact) is not _DirectTaskCaptureHandoff or type(fact.session) is not ContinuousFixtureSession:return False
        with self._cond:
            s=fact.session;a,owner=self._ordinary_approval,self._ordinary_owner
            desktop=s.official_desktop_voice and a is not None and a.official_desktop
            required_access=OfficialDesktopAsrAccess if desktop else OfficialAsrAccess
            required_ticket=OfficialVoiceTaskTicket if desktop else _Grant
            ticket_current=(getattr(self._ordinary_dsh,"_voice_task_ticket",None) is fact.ticket if desktop
                            else getattr(self._ordinary_dsh,"_active",None) is fact.ticket)
            grant,snapshot,access=fact.grant,fact.snapshot,fact.access
            if (self._ordinary_profile!="long" or not (self._ordinary_real or desktop) or self._ordinary_task_close is not None
                    or s._ordinary_handoff is not fact or s._ordinary_audio is not a or s._ordinary_owner is not owner
                    or s.host._dsh_task is not fact.task or s.host._local_reply is not fact.request
                    or fact.request.revoked or type(fact.ticket) is not required_ticket or not ticket_current
                    or fact.ticket.scope!=(fact.task.task_id,fact.task.revision,fact.request.id)
                    or fact.voice_turn.veto.is_set() or fact.voice_turn.fixture_veto is not a._veto
                    or type(grant) is not OrdinaryCaptureGrant or type(snapshot) is not DirectAudioSnapshot
                    or type(access) is not required_access or access._grant is not grant
                    or access._approval is not a or access._audio_owner is not owner
                    or type(access._delivered) is not OrdinaryAudioTranscript or access._delivered.snapshot is not snapshot
                    or access._delivered.final is not True
                    or grant.proof.source is not self or grant.proof is not self._ordinary_proof
                    or snapshot.proof is not grant.proof or snapshot.complete is not True
                    or snapshot.ordinal!=fact.voice_turn.ordinal or fact.voice_turn.source is not self._token
                    or fact.deadline!=a.deadline or not self._ordinary_current()
                    or not self.ordinary_audio_snapshot_current(grant.proof,snapshot)):
                return False
            self._ordinary_task_close=fact
            self._cond.notify_all()
            return True

    def ordinary_task_released(self,fact):
        with self._cond:
            return (fact is not None and self._ordinary_task_closed is fact
                    and self._release_known is True and self._capture is None and self._scope is None
                    and self._reason is None and not self._cancel.is_set() and self._ordinary_current())

    def _finish_ordinary_task_capture(self,capture):
        """Reader only. A known normal close never sets the parent veto."""
        with self._cond:
            fact=self._ordinary_task_close
            if (fact is None or self._reason is not None or self._cancel.is_set()
                    or type(capture) is not Capture or capture is not self._capture):
                return None
        # Do not reinterpret a true device/sequence fault or unknown
        # release as normal completion. Expiry of a sealed, already-accepted
        # source itself is allowed; no authority is inferred from that.
        healthy=(capture._fault is None and capture._sequence_fault is False
                 and capture._release_unknown is False)
        try:capture.close();closed=True
        except Exception:closed=False
        healthy=healthy and capture._fault is None and capture._sequence_fault is False and not capture._release_unknown
        with self._cond:
            self._capture=self._scope=None
            self._release_known=closed
            if (closed and healthy and self._ordinary_task_close is fact and self._reason is None
                    and not self._cancel.is_set() and self._ordinary_current()):
                self._ordinary_lane._retire_direct_locked("normal_release","withdrawn")
                self._pending=None;self._ordinary_task_closed=fact
                try:self._ordinary_elapsed_ms=self._direct_elapsed_ms(self._clock())
                except Exception:pass
                if self._diagnostic is not None:
                    self._diagnostic["retireReason"]="complete_released"
                    self._diagnostic["readerStage"]="closed_after_final"
                self._cond.notify_all()
                return closed
            self._cond.notify_all()
        self.stop("release_unknown" if not closed else "capture_failed")
        if closed and self._diagnostic is not None and self.reason=="capture_failed":
            try:kind=capture.failure_observation()
            except Exception:kind=None
            with self._cond:self._diagnostic["captureFailureKind"]=kind if type(kind) is str and kind in CAPTURE_FAILURE_KINDS else "unknown"
        return closed

    def _selected_audio_lane(self):
        return self._ordinary_lane if self._ordinary_approval is not None else self._fixture_audio

    def _retire_ordinary_audio_locked(self):
        if self._ordinary_lane is not None:self._ordinary_lane._retire_locked("source_changed")

    def _retire_fixture_audio_locked(self):
        if self._fixture_audio is not None:
            self._fixture_audio._retire_locked("source_changed")
            self._fixture_audio=None

    def open_fixture_audio(self,source,owner,deadline,*,fixture_only=False):
        """Internal fake frame ingress, mutually exclusive with snapshots."""
        return self._open_fixture_audio(source,owner,deadline,fixture_only=fixture_only,snapshots=False)

    def open_fixture_utterances(self,source,owner,deadline,*,fixture_only=False):
        """Internal fake original retained utterances; no local final duplicate.

        The bound epoch cannot silently fall back to the local final decoder.
        Standby recognizer and other unbound epochs retain their original path.
        """
        return self._open_fixture_audio(source,owner,deadline,fixture_only=fixture_only,snapshots=True)

    def _fixture_snapshot_start_locked(self):
        # An exclusive fake-ordinary route begins before the first awake
        # utterance, not during/after a local final that may still arrive.
        # Strong wake anchor is its accepted standby ordinal; explicit
        # attention clears latest. A prior awake local worker/callback may
        # outlive that new epoch, and must actually finish before binding.
        return (self._latest==self._fixture_attention_anchor
                and not self._fixture_local_decode_active
                and (self._pending is None or self._pending.standby))

    def _open_fixture_audio(self,source,owner,deadline,*,fixture_only,snapshots):
        """Internal owned fake receiver only; no external data/tool permission.

        Require an accepted strong local wake or original trusted manual
        attention and the actual ordered scope. The one-use epoch boundary
        excludes *previously received* samples, not physical driver backlog.
        A real sender must independently prove an allowed physical boundary
        and external authorization; this method cannot be used for that.
        """
        if (self._ordinary_approval is not None or fixture_only is not True or self._read_mode!="ordered_pcm"
                or type(owner) is not object or owner is source
                or type(deadline) not in (int,float) or not math.isfinite(deadline)):
            return None
        with self._signals:
            with self._cond:
                if (not self._current_locked(source) or not self._awake
                        or not self._fixture_attention_confirmed or self._reset_quiet
                        or self._fixture_audio_bound_epoch==self._epoch
                        or snapshots and not self._fixture_snapshot_start_locked()):
                    return None
                capture,scope,epoch=self._capture,self._scope,self._epoch
                end=min(deadline,self._deadline)
                if end<=self._clock():return None
            # No device/time read; nonblocking original callback-order
            # snapshot. Do not wait for reader callback locks.
            try:floor=capture.sequence_boundary(scope)
            except Exception:return None
            if type(floor) is not int:return None
            with self._cond:
                if (not self._current_locked(source,epoch=epoch) or self._capture is not capture
                        or self._scope is not scope or not self._awake or self._reset_quiet
                        or not self._fixture_attention_confirmed or end<=self._clock()
                        or self._fixture_audio_bound_epoch==epoch
                        or snapshots and not self._fixture_snapshot_start_locked()):
                    return None
                lane=OrderedAudioFixture(self,source,owner,scope,epoch,floor,end,snapshots=snapshots)
                self._fixture_audio=lane
                self._fixture_audio_bound_epoch=epoch
                if snapshots:self._fixture_snapshot_epoch=epoch
                return lane

    def _attention(self, source, awake, guard=None):
        # Serialize an idle deadline CAS against onset and wake signals, but
        # never hold the reader condition while invoking the trusted Host.
        with self._signals:
            with self._cond:
                if not self._current_locked(source):return False
            if guard is not None and guard() is not True:return False
            with self._cond:
                if not self._current_locked(source):return False
                if self._listening is not None and (not awake or self._awake):return False
                if self._ordinary_approval is not None:
                    if awake and self._ordinary_attended:return False
                    if awake:self._ordinary_attended=True
                    else:self._retire_ordinary_audio_locked()
                self._reset_quiet=self._reset_quiet or (self._latest is not None and not self._sealed)
                self._retire_fixture_audio_locked()
                self._fixture_attention_confirmed=awake # accepted original attention, not outgoing grant
                self._fixture_attention_anchor=None
                self._epoch+=1
                self._latest=None
                self._sealed=False
                self._pending=None  # explicit task stop/click attention supersedes earlier utterance
                self._awake=awake
                if self._diagnostic is not None:
                    self._diagnostic["attentionAccepted"]+=int(awake)
                    self._diagnostic["gatePending"]=self._reset_quiet
                    self._diagnostic["readerStage"]="waiting_quiet" if self._reset_quiet else "ready"
                self._cond.notify_all()
                return True

    def standby(self, source):
        """Explicit current task Stop goes back to local wake, not mic close."""
        return self._attention(source, False)

    def standby_if(self,source,guard):
        """Atomically return a still-idle source to standby; no new capture.

        The Host predicate must check its no-task/utterance deadline and
        commit its local veto in a short lock. A concurrent genuine onset
        or newer wake wins by changing that exact predicate's witness.
        """
        if not callable(guard):return False
        return self._attention(source,False,guard)

    def attend(self, source):
        """Trusted explicit click attention; never synthesizes an acoustic hit."""
        return self._attention(source, True)

    def stop(self, reason="withdrawn"):
        """Immediate local veto. A separate join/release_known proves teardown."""
        if reason not in _REASONS:reason="withdrawn"
        with self._cond:
            token=self._token
            if self._reason is not None:return False
            self._reason=reason
            if self._ordinary_started_at is not None and self._ordinary_task_closed is None:
                # Aggregate elapsed duration from the actual one-use source
                # start, capped at its original maximum. Do not publish any
                # absolute clock or pretend this is physical sample time.
                try:self._ordinary_elapsed_ms=self._direct_elapsed_ms(self._clock())
                except Exception:pass
            if self._diagnostic is not None and self._ordinary_task_closed is None:
                self._diagnostic["retireReason"]=reason
            self._cancel.set()
            if self._listening is not None:
                self._listening.retire_unstarted(self._listening_owner,self)
                self._stream_receipt=self._stream_segment=None
            if token is None:
                # A Stop/mute can race with the still-unstarted authorized
                # source. Latch permanently; no device call or fake receipt.
                self._release_known=True  # demonstrably never started
                capture=None
            else:
                self._retire_fixture_audio_locked()
                self._retire_ordinary_audio_locked()
                self._fixture_attention_confirmed=False
                self._epoch+=1
                self._latest=None
                self._pending=None
                capture=self._capture
            self._cond.notify_all()
        # Retire both local permissions and microphone input before
        # cleanup touches the provider/companion. A slow transport cleanup
        # must not delay the device's wakeup or permit another PCM callback.
        approval=self._ordinary_approval
        if approval is not None:approval.veto(self._ordinary_owner)
        try:
            if capture is not None:capture.request_stop()
        finally:
            # No external cleanup callback under the source condition.
            if approval is not None:approval.revoke(self._ordinary_owner)
            if self._listening is not None:self._listening.cancel_transport(self._listening_owner,self)
        if token is None:return True
        with self._signals:
            try:self._retire(token,reason)
            except Exception:pass  # veto is already established; never reveal exception details
        return True

    def join(self, timeout=1.0):
        if type(timeout) not in (int,float) or not math.isfinite(timeout) or timeout<0:return False
        end=time.monotonic()+timeout
        for thread in (self._reader,self._decoder):
            if thread is not None:
                if thread is threading.current_thread():return False
                thread.join(max(0,end-time.monotonic()))
        return not any(t is not None and t.is_alive() for t in (self._reader,self._decoder))

    def _signal(self, fn, *args, ordinal=None, epoch=None):
        with self._signals:
            with self._cond:
                if not self._current_locked(self._token,ordinal,epoch):return False
            try:accepted=fn(*args) is True
            except Exception:
                self.stop("callback_failed")
                return False
            if not accepted:
                # A fresh denied observation is not a new authority; retire.
                with self._cond:live=self._current_locked(self._token,ordinal,epoch)
                if live:self.stop("callback_rejected")
            return accepted

    def _no_final(self, ordinal, epoch, reason):
        with self._cond:
            if self._diagnostic is not None:
                self._diagnostic["incompleteCount"]+=1
                self._diagnostic["incompleteReason"]=reason
        if self._incomplete is not None:
            self._signal(self._incomplete,self._token,ordinal,reason,ordinal=ordinal,epoch=epoch)

    def _read_loop(self, seconds):
        capture=None
        closed=True
        long=self._ordinary_approval is not None and self._ordinary_profile=="long"
        if self._listening is not None:
            from desktop.assistant.ordinary_audio_consent import LISTENING_SEGMENT_MAX_FRAMES
            from desktop.assistant.native_c_trial import C_TRIAL_GOAL_CONTINUOUS
            activation=self._listening.approval.activation
            # A 90 ms energy-gated syllable such as “停” may be a complete
            # command during a reviewed computer voice session. Preserve
            # the normal semantic endpoint and the original sealed ASR,
            # never promote raw onset or noise to an executable instruction.
            short_control=(activation is not None and activation.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS)
            segment=_Utterance(max_frames=LISTENING_SEGMENT_MAX_FRAMES,quiet_end=SILENT_END,
                               trim_limit_tail=True,adaptive=True,min_voiced=3 if short_control else MIN_VOICED)
        else:
            segment=_Utterance(max_frames=self._ordinary_max_frames,quiet_end=self._ordinary_quiet_end,
                               trim_limit_tail=long) if long else _Utterance()
        epoch=-1
        last_loud=None
        quiet_gate=0
        reset=False
        failure_kind=None
        def observed_capture_failure():
            try:
                kind=capture.failure_observation() if type(capture) is Capture else None
                return kind if type(kind) is str and kind in CAPTURE_FAILURE_KINDS else None
            except Exception:return None
        try:
            args=dict(authorized=True,cancelled=self._cancel,seconds=seconds,request_deadline=self._deadline if seconds is not None else None)
            if self._ordinary_approval is not None:
                from .ordinary_direct_source import _DirectCaptureCancel
                args["cancelled"]=_DirectCaptureCancel(self._cancel,self._ordinary_approval,self._ordinary_owner,
                    source=self,token=self._token,deadline=self._deadline)
            if self._listening is not None:
                from desktop.assistant.ordinary_audio_consent import _ListeningCaptureCancel
                args["cancelled"]=_ListeningCaptureCancel(self._cancel,self._listening,self._listening_owner,
                    source=self,token=self._token)
            if self._local_wake_preview:args["local_ordered_wake"]=True
            capture=self._start_capture(**args)
            if type(capture) is not Capture:raise TypeError("audited source required")
            closed=False
            with self._cond:
                self._capture=capture
            if self._cancel.is_set():return
            ordered=self._read_mode=="ordered_pcm"
            scope=capture.arm_sequence(local_text_only=True) if ordered else capture.arm_timed(pointing=False)
            with self._cond:
                self._scope=scope
                if self._diagnostic is not None:self._diagnostic["readerStage"]="waiting_quiet"
            if not self._signal(self._open,self._token,self._deadline):
                failure_kind=observed_capture_failure()
                return
            if (self._ordinary_approval is not None or self._listening is not None) and not self._awake:
                self.stop("callback_rejected");return
            last_frame=self._clock();next_authority_check=last_frame
            while not self._cancel.is_set():
                if self._ordinary_task_close is not None:break
                if self._ordinary_approval is not None and not self._ordinary_current():
                    self.stop("withdrawn");break
                if self._listening is not None and not self._listening.current(self._listening_owner):
                    self.stop("withdrawn");break
                if (self._listening is not None and self._listening.approval.activation is not None
                        and self._clock()>=next_authority_check):
                    # No SQLite/OS/provider read inside PortAudio or source
                    # condition. Local user revoke is Event-immediate; the
                    # reader also catches external scoped changes.
                    if not self._listening.approval.authority_current(self._listening_owner):
                        self.stop("withdrawn");break
                    next_authority_check=self._clock()+.25
                if self._clock()>=self._deadline:
                    self.stop("expired");break
                frame=(capture.read_sequence(scope,timeout=.05) if ordered
                       else capture.read_timed(scope,timeout=.05))
                if self._cancel.is_set() or self._ordinary_task_close is not None:break
                now=self._clock()
                if now>=self._deadline:
                    self.stop("expired");break
                if frame is None:
                    if now-last_frame>=_FRAME_STALL:
                        self.stop("frame_stall");break
                    continue  # no synthetic quiet
                if type(frame) is not (SequenceFrame if ordered else TimedFrame) or frame.scope is not scope:
                    failure_kind="reader_frame_contract"
                    self.stop("capture_failed");break
                last_frame=now
                loud=voiced_pcm(frame.pcm)
                with self._signals:
                    with self._cond:
                        if not self._current_locked(self._token):
                            failure_kind=observed_capture_failure()
                            break
                        d=self._diagnostic
                        if d is not None:
                            d["validFrames"]+=1
                            d["voicedFrames"]+=int(loud)
                            d["quietFrames"]+=int(not loud)
                            d["consecutiveQuiet"]=0 if loud else d["consecutiveQuiet"]+1
                            d["maxConsecutiveQuiet"]=max(d["maxConsecutiveQuiet"],d["consecutiveQuiet"])
                        if epoch!=self._epoch:
                            segment.clear()
                            epoch=self._epoch
                            reset=self._reset_quiet
                            quiet_gate=0
                        if reset:
                            if d is not None:d["readerStage"]="waiting_quiet"
                            quiet_gate=0 if loud else quiet_gate+1
                            if quiet_gate>=FOLLOW_SILENT_END:
                                reset=False
                                self._reset_quiet=False
                                if d is not None:
                                    d["gatePending"]=False
                                    d["quietGatePasses"]+=1
                                    d["readerStage"]="ready"
                                if self._ordinary_approval is not None and not self._ordinary_quiet_ready_locked(frame):
                                    raise MicError("explicit direct source boundary unavailable")
                            continue
                        if self._ordinary_approval is not None and not self._awake:
                            segment.clear();continue
                        if long and self._ordinary_lane is not None and self._ordinary_lane._completed:
                            # Hard-sealed single utterance. Read only to retain
                            # device health/withdrawal; discard all later PCM,
                            # no new ordinal/intent, no second ASR admission.
                            # The exact selected final and its original proof
                            # remain current until explicit veto/real fault.
                            if d is not None:d["readerStage"]="direct_sealed"
                            continue
                        if long and d is not None and loud and not segment.discard:
                            # Host receive elapsed only, never ADC or audio
                            # content. Later sound after hard seal is excluded.
                            d["lastVoicedElapsedMs"]=self._direct_elapsed_ms(now)
                        if loud and segment.ordinal is None and not segment.discard:
                            self._ordinal+=1
                            segment.ordinal=self._latest=self._ordinal
                            self._sealed=False
                            lane=self._selected_audio_lane()
                            if lane is not None:lane._advance_snapshot_locked(segment.ordinal)
                            onset=segment.ordinal
                            if d is not None:d["onsets"]+=1
                        else:onset=None
                        ordinal=segment.ordinal
                        if self._stream_timing is not None and loud and ordinal is not None and not segment.discard:
                            last_loud=(epoch,ordinal,time.monotonic_ns())
                        if d is not None:
                            d["readerStage"]=("discarding" if segment.discard else
                                "speech" if ordinal is not None and loud else
                                "waiting_tail" if ordinal is not None else "ready")
                    if onset is not None:
                        begin=(OrderedSpeechMark(scope,frame.support_first) if ordered else frame.support_start_s)
                        if not self._signal(self._onset,self._token,onset,begin,
                                            ordinal=onset,epoch=epoch):
                            # An explicit attention reset can supersede this onset.
                            continue
                    # Only the exact already-open fake lane. No network,
                    # decoder work, receiver callback or waiting in reader.
                    with self._cond:
                        lane=self._selected_audio_lane()
                        if lane is not None:
                            try:lane._offer_locked(frame,ordinal)
                            except Exception:lane._retire_locked("source_unknown")
                result=segment.feed(frame,loud)
                if result is None:
                    # Optional once-per-utterance prefix uses the actual
                    # original candidate minus the same potential tail trim.
                    # Build bytes only when all exact retained bounds qualify.
                    if (ordinal is not None and segment.voiced>=MIN_VOICED
                            and (self._ordinary_approval is not None or self._fixture_snapshot_epoch==epoch)):
                        count=len(segment.frames)-max(0,segment.quiet-SILENT_END)
                        if (count==self._ordinary_prefix_frames if long else count>=MIN_FIXTURE_PREFIX_FRAMES):
                            with self._cond:
                                lane=self._selected_audio_lane()
                                if lane is not None and self._current_locked(self._token,ordinal,epoch):
                                    try:
                                        first,last=segment.frames[0],segment.frames[count-1]
                                        limit=self._ordinary_prefix_frames if long else MAX_FRAMES
                                        if lane._snapshot_bounds_locked(ordinal,False,first,last,count,limit):
                                            lane._publish_snapshot_locked(ordinal,False,first,last,count,limit,
                                                OrderedSpeechMark(scope,first.support_first),
                                                OrderedSpeechMark(scope,last.support_last+1),
                                                b"".join(f.pcm for f in segment.frames[:count]))
                                    except Exception:lane._retire_locked("source_unknown")
                    continue
                kind,frames=result
                with self._cond:
                    if not self._current_locked(self._token,ordinal,epoch):continue
                    if kind!="final":
                        self._sealed=kind=="short"
                        lane=self._selected_audio_lane()
                        if lane is not None:lane._invalidate_snapshot_locked(ordinal)
                    else:
                        if self._diagnostic is not None:
                            self._diagnostic["segments"]+=1
                            if self._listening is not None:
                                q=self._diagnostic["consecutiveQuiet"]
                                self._diagnostic["endpointQuietFrames"]=q
                                bucket="endpointShortCount" if q<=SILENT_END else "endpointExtendedCount"
                                self._diagnostic[bucket]=self._diagnostic.get(bucket,0)+1
                        self._sealed=True
                        begin=(OrderedSpeechMark(scope,frames[0].support_first) if ordered else frames[0].support_start_s)
                        end=(OrderedSpeechMark(scope,frames[-1].support_last+1) if ordered else frames[-1].support_end_s)
                        job=_Final(ordinal,epoch,not self._awake,begin,end,b"".join(f.pcm for f in frames),
                            time.monotonic_ns() if self._stream_timing is not None else None,
                            last_loud[2] if last_loud is not None and last_loud[:2]==(epoch,ordinal) else None)
                        if self._endpoint_timing is not None and job.last_voice_observed_ns is not None:
                            from .mic import BLOCK_MS
                            if job.sealed_ns>=job.last_voice_observed_ns:
                                self._endpoint_timing.append((round((job.sealed_ns-job.last_voice_observed_ns)/1e6,3),
                                                             self._diagnostic["consecutiveQuiet"]*BLOCK_MS))
                        if (self._ordinary_approval is not None or self._fixture_snapshot_epoch==epoch) and self._awake:
                            # Explicit fake-only route *instead of* local final
                            # decode. If it failed, no fallback/duplicate turn.
                            lane=self._selected_audio_lane()
                            accepted=False
                            if lane is not None:
                                try:accepted=lane._publish_snapshot_locked(ordinal,True,frames[0],frames[-1],
                                        len(frames),self._ordinary_max_frames if long else MAX_FRAMES,job.start,job.end,job.pcm)
                                except Exception:lane._retire_locked("source_unknown")
                            if not accepted and lane is not None:lane._retire_locked("frame_invalid")
                            if long and accepted and self._diagnostic is not None:
                                self._diagnostic["hardFinalPublishedElapsedMs"]=self._direct_elapsed_ms(now)
                                self._diagnostic["hardFinalQuietFrames"]=self._diagnostic["consecutiveQuiet"]
                                self._diagnostic["readerStage"]="direct_sealed"
                            overloaded=False
                        else:
                            overloaded=self._pending is not None
                            if not overloaded:
                                self._pending=job
                                self._cond.notify_all()
                        job=None
                if kind!="final":
                    self._no_final(ordinal,epoch,kind)
                elif overloaded:
                    if self._listening is not None:
                        with self._cond:self._stream_issue="decoder_backlog"
                    self.stop("decoder_backlog");break
                del frames
        except MicrophoneSessionExpired:
            if self._ordinary_task_close is None:self.stop("expired")
        except MicrophoneTeardownError:
            closed=False
            self.stop("release_unknown")
        except Exception as exc:
            # Only a fixed tag of the actually raised original MicError.
            # Untagged failures stay unknown; never parse messages/paths.
            if isinstance(exc,MicError):
                try:
                    kind=getattr(exc,"capture_failure_kind",None)
                    if type(kind) is str and kind in CAPTURE_FAILURE_KINDS:failure_kind=kind
                except Exception:pass
            self.stop("capture_failed")
        finally:
            segment.clear()
            normal=self._finish_ordinary_task_capture(capture)
            if normal is None:
                self.stop(self._reason or "capture_failed")
                if self._diagnostic is not None and self.reason=="capture_failed":
                    with self._cond:self._diagnostic["captureFailureKind"]=failure_kind or "unknown"
                if type(capture) is Capture:
                    try:capture.close();closed=True
                    except Exception:closed=False
                with self._cond:
                    self._capture=self._scope=None
                    self._release_known=closed
                    self._cond.notify_all()

    def _listening_job_current_locked(self,job):
        # An exact complete job in the sole worker survives a new onset;
        # its *capture generation* and source epoch must still be current.
        return (self._listening is not None and self._stream_active is job
                and not job.standby and self._current_locked(self._token,epoch=job.epoch))

    def listening_segment_current(self,owner,segment):
        from desktop.assistant.ordinary_audio_consent import ListeningSegment
        with self._cond:
            job=self._stream_active
            return (self._listening is not None and owner is self._listening_owner
                    and type(segment) is ListeningSegment and segment is self._stream_segment
                    and job is not None and self._listening_job_current_locked(job)
                    and segment.source is self and segment.token is self._token
                    and segment.generation==self._listening.generation
                    and (segment.epoch,segment.ordinal)==(job.epoch,job.ordinal)
                    and segment.start is job.start and segment.end is job.end and segment.pcm is job.pcm)

    def claim_listening_final(self,owner,receipt):
        from desktop.assistant.ordinary_audio_consent import ListeningFinal
        if self._listening is None:return False
        # The scope revoke/retire and final admission share a lock. Keep
        # the established source -> scope order and do not call Host here.
        with self._cond,self._listening.approval._lock:
            job=self._stream_active
            if (owner is not self._listening_owner or type(receipt) is not ListeningFinal
                    or receipt is not self._stream_receipt or self._stream_claimed or job is None
                    or not self._listening_job_current_locked(job)
                    or receipt.source is not self or receipt.token is not self._token
                    or receipt.generation!=self._listening.generation
                    or (receipt.epoch,receipt.ordinal)!=(job.epoch,job.ordinal)):return False
            # This is Host acceptance of an exact fixture input, not task,
            # provider, screen or input authority.
            self._stream_claimed=True
            return True

    def _run_listening_job(self,job):
        from desktop.assistant.ordinary_audio_consent import ListeningFinal,ListeningSegment,LISTENING_SEGMENT_MAX_FRAMES
        def current():
            with self._cond:return self._listening_job_current_locked(job)
        delivered=False
        try:
            if not current():return
            if (type(job.start) is not OrderedSpeechMark or type(job.end) is not OrderedSpeechMark
                    or job.start.scope is not self._scope or job.end.scope is not self._scope
                    or type(job.pcm) is not bytes or not 0<len(job.pcm)<=LISTENING_SEGMENT_MAX_FRAMES*960
                    or len(job.pcm)%960 or job.end.sequence-job.start.sequence not in
                    (len(job.pcm)//960,len(job.pcm)//960+1)):
                with self._cond:self._stream_issue="segment_unconfirmed"
                return
            segment=ListeningSegment(self,self._token,self._listening.generation,
                                      job.epoch,job.ordinal,job.start,job.end,job.pcm)
            with self._cond:
                if not self._listening_job_current_locked(job):return
                self._stream_segment=segment
                if self._diagnostic is not None:
                    self._diagnostic["decodeStarted"]+=1;self._diagnostic["decodeActive"]=True
            # Only a complete original ordered PCM job reaches this explicit
            # paired or synthetic callback. No prefix, local model or fallback.
            asr_start=time.monotonic_ns() if job.sealed_ns is not None else None
            text=self._stream_transcribe(segment,current)
            asr_end=time.monotonic_ns() if asr_start is not None else None
            if (type(text) is not str or not text.strip() or len(text)>MAX_TEXT_CHARS
                    or any(unicodedata.category(c).startswith("C") for c in text)):
                issue="asr_unconfirmed"
                # Only the exact original direct adapter's fixed status for
                # this sealed segment may explain failure. No provider text.
                from desktop.assistant.direct_listening_asr import DirectListeningAsrAccess,ASR_SAFE_ISSUES
                if type(self._stream_transcribe) is DirectListeningAsrAccess:
                    observed=self._stream_transcribe.failure_issue(segment)
                    if observed in ASR_SAFE_ISSUES:issue=observed
                with self._cond:self._stream_issue=issue
                return
            segment=None
            with self._cond:
                if not self._listening_job_current_locked(job):return
                r=ListeningFinal(self,self._token,self._listening.generation,
                                  job.epoch,job.ordinal,text.strip())
                self._stream_receipt=r;self._stream_claimed=False
            # No source lock held across the trusted Host callback. The Host
            # must consume this exact record once in its own transaction.
            delivered=True
            accepted=self._final(r) is True
            with self._cond:
                if self._stream_claimed and accepted:
                    self._stream_issue=None
                    if self._diagnostic is not None:self._diagnostic["decodeAccepted"]+=1
                    if self._stream_timing is not None and asr_end is not None:
                        received=time.monotonic_ns()
                        marks=(job.sealed_ns,asr_start,asr_end,received)
                        if all(a<=b for a,b in zip(marks,marks[1:])):
                            # Only elapsed milliseconds, no absolute timestamp,
                            # text, identity, provider response or PCM retained.
                            self._stream_timing.append(tuple(round((b-a)/1e6,3) for a,b in zip(marks,marks[1:]))+
                                                       (round((received-job.sealed_ns)/1e6,3),))
                else:self._stream_issue="host_unaccepted"
        except Exception:
            with self._cond:self._stream_issue="asr_unconfirmed"
        finally:
            # A real sealed segment with no usable transcription must
            # release its exact VAD cue too. A newer onset is not cleared.
            if not delivered and current():
                self._no_final(job.ordinal,job.epoch,"asr_unconfirmed")
            with self._cond:
                if self._stream_active is job:
                    self._stream_active=self._stream_receipt=self._stream_segment=None
                    self._stream_claimed=False
                if self._diagnostic is not None:self._diagnostic["decodeActive"]=False
                self._cond.notify_all()

    def _decode_loop(self):
        while True:
            with self._cond:
                while not self._cancel.is_set() and self._pending is None:self._cond.wait(.05)
                if self._cancel.is_set():return
                job,self._pending=self._pending,None
                if self._listening is not None:
                    if job.standby or not self._current_locked(self._token,epoch=job.epoch):
                        job=None;continue
                    self._stream_active=job
                else:
                    if not self._current_locked(self._token,job.ordinal,job.epoch):
                        job=None
                        continue
                    if not job.standby:self._fixture_local_decode_active=True
            if self._listening is not None:
                self._run_listening_job(job);job=None;continue
            try:
                # Minimize local standby decoding: no transcript of non-wake
                # sounds gets into Host/UI or external services.
                acoustic = self._detect_wake(job.pcm) if job.standby and self._detect_wake is not None else None
                if job.standby and acoustic is None:
                    self._no_final(job.ordinal,job.epoch,"no_wake")
                    continue
                with self._cond:
                    if not self._current_locked(self._token,job.ordinal,job.epoch):continue
                with self._cond:
                    if self._diagnostic is not None:
                        self._diagnostic["decodeStarted"]+=1
                        self._diagnostic["decodeActive"]=True
                text=self._decode(job.pcm)
                if (type(text) is not str or len(text)>MAX_TEXT_CHARS
                        or any(unicodedata.category(c).startswith("C") for c in text)):
                    self._no_final(job.ordinal,job.epoch,"invalid_text")
                    continue
                text=text.strip()
                if not text and not (self._local_wake_preview and job.standby):
                    self._no_final(job.ordinal,job.epoch,"empty")
                    continue
                if job.standby:
                    decision=decide_wake(text,acoustic,require_acoustic=True)
                    # Only this distinct bounded no-model/ordered local QA
                    # may use the existing thresholded acoustic followup as
                    # attention; never take mismatched text or a guessed tail.
                    weak=(self._local_wake_preview and decision is not None
                          and decision.source=="acoustic_followup" and decision.command is None)
                    if decision is None or decision.source!="agreement" and not weak:
                        self._no_final(job.ordinal,job.epoch,"no_wake")
                        continue
                    # A reset or new onset cannot revive a stale wake.
                    with self._signals:
                        with self._cond:
                            if not self._current_locked(self._token,job.ordinal,job.epoch):continue
                            self._awake=True
                        accepted=self._signal(self._wake,self._token,job.ordinal,job.start,job.end,decision,
                                              ordinal=job.ordinal,epoch=job.epoch)
                        with self._cond:
                            if accepted and self._awake and self._current_locked(self._token,job.ordinal,job.epoch):
                                # Weak acoustic attention must not open even a
                                # fake outbound audio lane or guess a tail.
                                self._fixture_attention_confirmed=decision.source=="agreement"
                                self._fixture_attention_anchor=job.ordinal if self._fixture_attention_confirmed else None
                else:
                    with self._cond:
                        if not self._current_locked(self._token,job.ordinal,job.epoch):continue
                    # Host can queue a trusted final; never keep reader/state
                    # locks across that callback or a slower Host transaction.
                    try:accepted=self._final(self._token,job.ordinal,job.start,job.end,text) is True
                    except Exception:
                        self.stop("callback_failed")
                        return
                    if accepted:
                        with self._cond:
                            if self._diagnostic is not None:self._diagnostic["decodeAccepted"]+=1
                    else:
                        with self._cond:live=self._current_locked(self._token,job.ordinal,job.epoch)
                        if live:self.stop("callback_rejected")
            except Exception:
                # An isolated local ASR/KWS error cannot turn into a partial or
                # external fallback. Preserve the original onset veto.
                self._no_final(job.ordinal,job.epoch,"decode_failed")
            finally:
                # No local PCM/text/hypothesis references retained between jobs.
                with self._cond:
                    if not job.standby:self._fixture_local_decode_active=False
                    if self._diagnostic is not None:self._diagnostic["decodeActive"]=False
                job=text=acoustic=decision=None
