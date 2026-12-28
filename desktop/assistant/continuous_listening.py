"""One continuous input lane on the original Capture.

Historical fixture naming is retained for compatibility. Native mode needs
the exact installed signed provider plus a trusted active consent owner.
Default/legacy one-shot launchers remain unchanged; no raw Key or additional
Brain is introduced here.
"""
import threading,time

from desktop.voice.continuous import ContinuousSpeechSource
from desktop.voice.mic import Capture
from .ordinary_audio_consent import ListeningFixtureApproval


class ListeningFixtureController:
    def __init__(self,approval,owner,*,start_capture,transcribe,submit):
        if (type(approval) is not ListeningFixtureApproval or not approval.current(owner)
                or not all(callable(x) for x in (start_capture,transcribe,submit))):
            raise ValueError("exact listening input owner required")
        if approval.real:
            from .official_desktop_speech import OfficialListeningAsrAccess
            if (start_capture!=Capture.start or type(transcribe) is not OfficialListeningAsrAccess
                    or transcribe._approval is not approval or transcribe._link is not approval.native_link):
                raise ValueError("real capture requires the exact installed signed provider")
        elif start_capture==Capture.start:
            raise ValueError("explicit synthetic capture and provider required")
        self._approval,self._owner=approval,owner
        self._start_capture,self._transcribe,self._submit=start_capture,transcribe,submit
        self._control=threading.RLock()
        self._revision=1
        self._source=None

    def _open(self,source,token,deadline):
        # The trusted capture click is the attention grant. No KWS, no
        # automatic reopen, and the existing ordered quiet gate remains.
        if self._source is not source or not self._approval.current(self._owner):
            return False
        return source.attend(token)

    def _source_retired(self,source):
        # Driver failure/backlog retires this actual activation, not the
        # saved user scope. No lock, dialog, device or durable write here.
        if self._source is source:
            activation=self._approval.activation
            if activation is not None:activation.veto.set()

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
                    or approval.native_link is not self._approval.native_link
                    or old is not None and (old.release_known is not True or not old.join(0))):return False
            if approval.real:
                from .official_desktop_speech import OfficialListeningAsrAccess
                if type(transcribe) is not OfficialListeningAsrAccess or transcribe._approval is not approval:return False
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
                    listening_fixture=(lease,owner,self._transcribe),start_capture=self._start_capture,
                    on_open=lambda token,deadline:self._open(source,token,deadline),
                    on_onset=lambda *args:True,on_final=self._submit,on_retire=lambda *args:self._source_retired(source))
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
