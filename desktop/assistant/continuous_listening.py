"""One continuous input lane on the original Capture.

Historical fixture naming is retained for compatibility. Native mode needs
the exact installed signed provider plus a trusted active consent owner.
Default/legacy one-shot launchers remain unchanged; no raw Key or additional
Brain is introduced here.
"""
import copy,math,threading,time
from collections import Counter,deque

from desktop.voice.continuous import ContinuousSpeechSource,_REASONS
from desktop.voice.mic import Capture,CAPTURE_FAILURE_KINDS
from .ordinary_audio_consent import ListeningFixtureApproval
from .direct_listening_asr import DirectListeningAsrAccess,ASR_DIAGNOSTICS,ASR_SAFE_ISSUES


# Exit-only, opt-in aggregates. Keep fixed vocabulary as dictionary keys and
# numeric values only, never arbitrary strings, source IDs or timestamps.
ACTIVATION_WINDOW=16
_ISSUES=frozenset(("decoder_backlog","segment_unconfirmed","asr_unconfirmed","host_unaccepted"))|ASR_SAFE_ISSUES
_INCOMPLETE=frozenset(("short","too_long","no_wake","invalid_text","empty","decode_failed"))
_COUNT_LIMIT=(1<<53)-1


def _count(value):
    return value if type(value) is int and 0<=value<=_COUNT_LIMIT else None


def _ms(value):
    return value if type(value) in (int,float) and 0<=value<=_COUNT_LIMIT and math.isfinite(value) else None


def _flag(value):
    return int(value) if type(value) is bool else None


def _one(value,allowed,*,unknown=False):
    if type(value) is str and value in allowed:return {value:1}
    return {"unknown":1} if unknown else {}


def _distribution(raw):
    if type(raw) is not dict:return {"p50Ms":None,"p95Ms":None}
    lo,hi=_ms(raw.get("p50Ms")),_ms(raw.get("p95Ms"))
    if lo is None or hi is None or hi<lo:return {"p50Ms":None,"p95Ms":None}
    return {"p50Ms":lo,"p95Ms":hi}


def _series(raw,counts,spans):
    if type(raw) is not dict:return None
    return {**{n:_count(raw.get(n)) for n in counts},
            **{n:_distribution(raw.get(n)) for n in spans}}


def _activation_observation(source):
    # Source already maintains these counters. No additional device/API,
    # no private scope/PCM/text/event ID read, no blocking join or logging.
    with source._cond:
        raw=source.diagnostic_view()
        reason=source.reason
        release=source.release_known
        issue=source._stream_issue
    if type(raw) is not dict:raw={}
    retired=_one(reason,_REASONS,unknown=reason is not None)
    failed=(_one(raw.get("captureFailureKind"),CAPTURE_FAILURE_KINDS,unknown=True)
            if reason=="capture_failed" else {})
    joined=source.join(0) if reason is not None else False
    adapter=getattr(source,"_stream_transcribe",None)
    direct_asr=None
    if type(adapter) is DirectListeningAsrAccess:
        data=adapter.diagnostic_snapshot()
        direct_asr={k:_count(data.get(k)) for k in sorted(ASR_DIAGNOSTICS)}
    return {
        "jobStarted":_count(raw.get("decodeStarted")),"accepted":_count(raw.get("decodeAccepted")),
        "onsets":_count(raw.get("onsets")),"segments":_count(raw.get("segments")),
        "incompleteCount":_count(raw.get("incompleteCount")),"quietGatePasses":_count(raw.get("quietGatePasses")),
        "validFrames":_count(raw.get("validFrames")),"voicedFrames":_count(raw.get("voicedFrames")),
        "releaseKnown":_flag(release),"joined":_flag(joined),
        "retiredBy":retired,"captureFailureBy":failed,"lastIssue":_one(issue,_ISSUES),
        "lastIncompleteBy":_one(raw.get("incompleteReason"),_INCOMPLETE),
        "directAsr":direct_asr,  # local opt-in exit report only
        "latency":_series(raw.get("listeningLatency"),("sampleCount","completedCount"),
                          ("queue","asr","host","sealedToAccepted")),
        "endpoint":_series(raw.get("listeningEndpoint"),("sampleCount","sealedCount"),
                           ("lastVoicedObservationToSeal","quietAudioTail")),
    }


def exact_native_asr(approval,access):
    if approval.direct_asr:
        from .direct_listening_asr import DirectListeningAsrAccess
        return type(access) is DirectListeningAsrAccess and access._approval is approval and approval.native_link is None
    from .official_desktop_speech import OfficialListeningAsrAccess
    return type(access) is OfficialListeningAsrAccess and access._approval is approval and access._link is approval.native_link


class ListeningFixtureController:
    def __init__(self,approval,owner,*,start_capture,transcribe,submit,capture_hint=None,aggregate_timings=None):
        if (type(approval) is not ListeningFixtureApproval or not approval.current(owner)
                or not all(callable(x) for x in (start_capture,transcribe,submit))
                or capture_hint is not None and not callable(capture_hint)
                or aggregate_timings is not None and type(aggregate_timings) is not bool):
            raise ValueError("exact listening input owner required")
        if approval.real:
            if start_capture!=Capture.start or not exact_native_asr(approval,transcribe):
                raise ValueError("real capture requires the exact installed signed provider")
        elif start_capture==Capture.start:
            raise ValueError("explicit synthetic capture and provider required")
        self._approval,self._owner=approval,owner
        self._start_capture,self._transcribe,self._submit=start_capture,transcribe,submit
        self._capture_hint=capture_hint
        self._aggregate_timings=aggregate_timings
        self._hint_identity=None
        self._hint_open=False
        self._decision_pending=None
        self._hint_lock=threading.Lock()
        self._control=threading.RLock()
        self._revision=1
        self._source=None
        self._activation_archive=deque(maxlen=ACTIVATION_WINDOW)
        self._archived_count=0
        self._retire_counts=Counter()
        self._failure_counts=Counter()

    def _archive_activation(self,source):
        # Call once, under _control, only immediately before a verified old
        # source is replaced. Never keep its object, generation or PCM.
        if self._aggregate_timings is not True or source is None:return
        try:
            if source.reason is None or source.release_known is not True or not source.join(0):return
            row=_activation_observation(source)
            self._activation_archive.append(row)
            self._archived_count+=1
            self._retire_counts.update(row["retiredBy"])
            self._failure_counts.update(row["captureFailureBy"])
        except Exception:pass  # an optional read cannot affect real capture/rebind

    def activation_diagnostics(self):
        """Local exit projection only, not renderer state or authority."""
        if self._aggregate_timings is not True:return None
        try:
            with self._control:
                current=None if self._source is None else _activation_observation(self._source)
                retire=copy.copy(self._retire_counts);fail=copy.copy(self._failure_counts)
                if current is not None:
                    retire.update(current["retiredBy"]);fail.update(current["captureFailureBy"])
                return {"window":ACTIVATION_WINDOW,"archivedCount":self._archived_count,
                        "retireCounts":dict(retire),"captureFailureCounts":dict(fail),
                        "previous":copy.deepcopy(list(self._activation_archive)),"current":current}
        except Exception:return None

    def _open(self,source,token,deadline):
        # The trusted capture click is the attention grant. No KWS, no
        # automatic reopen, and the existing ordered quiet gate remains.
        if self._source is not source or not self._approval.current(self._owner):
            return False
        ready=source.attend(token)
        a=self._approval.activation
        # Called by original reader only after actual Capture starts and
        # arms its ordered source. Quiet/valid speech/ASR are later gates.
        if ready is True and self._approval.real and a is not None and a.startup_trace is not None:
            a.startup_trace.capture_armed()
        return ready

    def _capture_onset(self,source,token,ordinal,_begin):
        # The VAD reader must not block on screen scheduling or fail the
        # valid local speech segment on an unavailable optional hint.
        activation=self._approval.activation
        if (self._capture_hint is not None and self._source is source
                and token is source._token and activation is not None
                and activation.local_current()):
            identity=(activation.generation,ordinal)
            with self._hint_lock:
                self._hint_identity=(source,*identity)
                self._hint_open=True
            try:self._capture_hint(*identity,True)
            except Exception:pass
        return True

    def _capture_end(self,source,ordinal=None):
        with self._hint_lock:
            h=self._hint_identity
            if h is None or h[0] is not source or ordinal is not None and ordinal!=h[2]:return
            self._hint_open=False
            if self._decision_pending is not None:return
            self._hint_identity=None
        try:self._capture_hint(h[1],h[2],False)
        except Exception:pass

    def decision_done(self,generation,ordinal):
        """Original Host has a real model decision for this exact final.

        A newer short/noisy cue cannot release an unresolved earlier final.
        A newer valid final supersedes earlier unresolved decisions; a late
        completion cannot clear it. No raw speech leaves this state machine.
        """
        from .native_c_trial import C_TRIAL_GOAL_CONTINUOUS
        a=self._approval.activation
        if (a is None or a.scope.c_trial!=C_TRIAL_GOAL_CONTINUOUS
                or generation!=a.generation or not a.local_current()):return
        with self._hint_lock:
            if self._decision_pending!=(self._source,generation,ordinal):return
            self._decision_pending=None
            h=self._hint_identity
            if h is None or h[:2]!=(self._source,generation) or self._hint_open:return
            self._hint_identity=None
        try:self._capture_hint(h[1],h[2],False)
        except Exception:pass

    def _final(self,source,receipt):
        # The matching end only, so an old ASR completion cannot reduce
        # the capture frequency of a newer voice segment.
        # In selected C3 a sealed final is handed to the cloud model. Do
        # not release the speech hold at ASR delivery: the model has not
        # decided whether this is a pause, revision or another new goal.
        # The same trusted Host closes the exact cue after a real decision.
        from .native_c_trial import C_TRIAL_GOAL_CONTINUOUS
        a=self._approval.activation
        if (self._approval.real and a is not None and a.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS
                and source is self._source and a.local_current()):
            with self._hint_lock:
                last=self._decision_pending
                if last is None or receipt.ordinal>last[2]:
                    self._decision_pending=(source,a.generation,receipt.ordinal)
                if self._hint_identity==(source,a.generation,receipt.ordinal):
                    self._hint_open=False
            return self._submit(receipt)
        try:return self._submit(receipt)
        finally:self._capture_end(source,receipt.ordinal)

    def _capture_incomplete(self,source,token,ordinal,_reason):
        if self._source is source and token is source._token:
            self._capture_end(source,ordinal)
        return True

    def _source_retired(self,source):
        # Driver failure/backlog retires this actual activation, not the
        # saved user scope. C3 must never wake an old physical job on mute;
        # exact owner cancellation/new generation clears its native hold.
        from .native_c_trial import C_TRIAL_GOAL_CONTINUOUS
        a=self._approval.activation
        if a is not None and a.scope.c_trial==C_TRIAL_GOAL_CONTINUOUS:
            with self._hint_lock:
                if self._hint_identity is not None and self._hint_identity[0] is source:
                    self._hint_identity=None;self._hint_open=False
                if self._decision_pending is not None and self._decision_pending[0] is source:
                    self._decision_pending=None
        else:self._capture_end(source)
        if self._source is source:
            activation=self._approval.activation
            if activation is not None:activation.veto.set()
            if self._approval.direct_asr:self._transcribe.retire()

    def rebind_activation(self,owner,approval,transcribe):
        # Reuse the existing controller. A new native click has a new
        # activation and source; only after the old reader/ASR is fully
        # joined and the driver released may the selected adapter change.
        if (owner is not self._owner or type(approval) is not ListeningFixtureApproval
                or approval.activation is None or not callable(transcribe)
                or not approval.authority_current(owner)):return False
        with self._control:
            old=self._source;prior=self._approval.activation
            if (prior is None or prior.local_current() or approval.activation.generation<=prior.generation
                    or approval.real is not self._approval.real
                    or approval.native_link is not self._approval.native_link or approval.direct_asr is not self._approval.direct_asr
                    or old is not None and (old.release_known is not True or not old.join(0))):return False
            if approval.real and not exact_native_asr(approval,transcribe):return False
            self._archive_activation(old)
            self._approval,self._transcribe,self._source=approval,transcribe,None
            self._revision+=1;return True

    def control(self,owner,action,revision):
        # Called only by private native fixture seam, not /api/command.
        if owner is not self._owner or type(action) is not str or type(revision) is not int:return False
        with self._control:
            if revision!=self._revision:return False
            old=self._source
            if action=="start":
                if (not self._approval.current(owner)
                        or old is not None and old.reason!="temporary_mute"):return False
                lease=self._approval.next_source(owner)
                if lease is None:return False
                source=ContinuousSpeechSource(decode=None,read_mode="ordered_pcm",chat_only=True,diagnostics=True,
                    aggregate_timings=self._aggregate_timings,listening_fixture=(lease,owner,self._transcribe),start_capture=self._start_capture,
                    on_open=lambda token,deadline:self._open(source,token,deadline),
                    on_onset=lambda *args:self._capture_onset(source,*args),
                    on_incomplete=lambda *args:self._capture_incomplete(source,*args),
                    on_final=lambda receipt:self._final(source,receipt),on_retire=lambda *args:self._source_retired(source))
                self._archive_activation(old)
                self._source=source;self._revision+=1
                if self._approval.activation is not None:
                    started=source.start(authorized=True,seconds=None,deadline=None)
                else:
                    seconds=min(source._listening.deadline-time.monotonic(),source._listening.approval.deadline-time.monotonic())
                    started=source.start(authorized=True,seconds=seconds,deadline=lease.deadline) if seconds>0 else None
                if started is not None:return True
                source.stop("withdrawn");self._approval.revoke(owner);return False
            if action=="mute":
                if old is None or old.reason is not None:return False
                self._revision+=1
                return old.stop("temporary_mute")
            if action=="revoke":
                self._revision+=1;self._approval.revoke(owner)
                if old is not None:old.stop("withdrawn")
                if self._approval.direct_asr:self._transcribe.retire()
                return True
            return False

    def revoke(self):
        with self._control:
            return self.control(self._owner,"revoke",self._revision)

    def shutdown_confirmed(self,timeout=3):
        self.revoke()
        src=self._source
        return src is None or (src.join(timeout) and src.release_known is True)

    def view(self):
        with self._control:source,rev=self._source,self._revision
        valid=self._approval.current(self._owner)
        released=source.release_known if source is not None else True
        reason=source.reason if source is not None else None
        if source is None:stage="off"
        elif reason is None and valid:
            stage="listening" if source.current(source._token) else "starting"
        elif not source.join(0):stage="releasing"
        elif released is not True:stage="release_unknown"
        elif reason=="temporary_mute" and valid:stage="muted"
        else:stage="off"
        return dict(fixture=not self._approval.real,authorized=valid,captureRevision=rev,stage=stage,
            releaseKnown=released,reason=reason,generation=source._listening.generation if source is not None else 0,
            incomplete=None if source is None else source._stream_issue)
