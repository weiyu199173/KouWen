"""Original retained-segment mechanics, separate direct-audio proof.

Only the original ContinuousSpeechSource's explicitly scoped direct mode can
make this lane. The old awake fixture and its tickets mint no such proof.
A native real grant remains independently required; callback order is not ADC.
"""
from .ordered_audio_fixture import OrderedAudioFixture
from desktop.assistant.ordinary_audio_consent import DirectAudioSnapshot


class _DirectCaptureCancel:
    """Keep driver-facing cancellation nonblocking, including pre-start veto."""
    def __init__(self,event,approval,owner,*,source=None,token=None,deadline=None):
        self._event,self._approval,self._owner=event,approval,owner
        self._source,self._token,self._deadline=source,token,deadline

    def _claim_long_capture(self,seconds,deadline):
        # Only the actual original reserved source's own first reader
        # thread can consume its exact long direct device opening. No
        # arbitrary seconds/boolean, HTTP/UI, old local wake or driver
        # permission can promote this. A later read remains Event-based.
        from .continuous import ContinuousSpeechSource
        from .mic import ORDINARY_LONG_CAPTURE_LIMIT
        from desktop.assistant.ordinary_audio_consent import OrdinaryAudioApproval
        import threading,time
        s,a=self._source,self._approval
        if type(s) is not ContinuousSpeechSource or type(a) is not OrdinaryAudioApproval:return False
        with s._cond:
            if (s._reader is not threading.current_thread() or s._ordinary_capture_started
                    or s._capture is not None or s._ordinary_approval is not a or s._ordinary_owner is not self._owner
                    or s._token is not self._token or self._token is None or s._cancel is not self._event
                    or s._ordinary_profile!="long" or a.profile!="long" or a.capture_seconds!=ORDINARY_LONG_CAPTURE_LIMIT
                    or a._source is not s or not s._ordinary_current()
                    or type(seconds) not in (int,float) or not 0<seconds<=ORDINARY_LONG_CAPTURE_LIMIT
                    or type(deadline) not in (int,float) or s._deadline!=deadline or self._deadline!=deadline
                    or not time.monotonic()<deadline<=min(a.deadline,time.monotonic()+seconds)
                    or self.is_set()):
                return False
            s._ordinary_capture_started=True
            return True

    def is_set(self):
        return self._event.is_set() or self._approval.capture_cancelled(self._owner)


class _DirectAudioLane(OrderedAudioFixture):
    def __init__(self,source,proof):
        # Explicit direct consent is for this fresh opened source, including
        # possible initial device buffering. No pre-gate frame is offered;
        # FIR support in the last *quiet* callback of this same source is
        # allowed. Never infer physical time from either receive ordinal.
        super().__init__(source,proof.token,proof.owner,proof.scope,proof.epoch,
                         proof.scope.floor,proof.deadline,snapshots=True)
        self._proof=proof
        self._seen=proof.quiet_floor
        self._completed=False
        self._direct_retire_kind=None
        self._prefix_taken=False
        self._final_taken=False

    def _retire_locked(self,reason):
        return self._retire_direct_locked(reason,reason)

    def _retire_direct_locked(self,kind,reason):
        # Preserve the *first* lane reason even if worker/source teardown
        # subsequently reports withdrawn. Only fixed internal tags, never
        # exception messages, source identities or sample/ticket contents.
        if self._reason is not None:return False
        kinds={"new_onset_after_prefix","new_onset_after_final","incomplete_after_prefix",
               "source_changed","source_unknown","frame_invalid","sequence_changed",
               "expired","withdrawn","backpressure","normal_release"}
        self._direct_retire_kind=kind if type(kind) is str and kind in kinds else "source_unknown"
        return super()._retire_locked(reason)

    def take_snapshot(self,owner):
        with self._source._cond:
            snapshot=super().take_snapshot(owner)
            if snapshot is not None:
                if snapshot.complete:self._final_taken=True
                else:self._prefix_taken=True
            return snapshot

    def _discard_later_pcm_locked(self):
        return self._completed  # original one-shot mode unchanged

    def _diagnostic_locked(self):
        return dict(directLaneRetireKind=self._direct_retire_kind,
                    directPrefixPublished=self._prefix_issued,directFinalPublished=self._completed,
                    directPrefixTaken=self._prefix_taken,directFinalTaken=self._final_taken)

    def _live_locked(self):
        if self._reason is not None:return False
        try:
            if self._source._ordinary_proof_live_locked(self._proof):return True
            self._retire_locked("source_changed")
        except Exception:self._retire_locked("source_unknown")
        return False

    def _advance_snapshot_locked(self,ordinal):
        # One complete utterance and at most one optional prefix for the
        # whole direct grant. New speech after a published prefix/complete
        # from a different ordinal cannot become a second upstream request.
        if (self._snapshot_ordinal is not None and self._snapshot_ordinal!=ordinal
                and (self._prefix_issued or self._completed)):
            self._retire_direct_locked("new_onset_after_final" if self._completed else
                                       "new_onset_after_prefix","source_changed");return
        super()._advance_snapshot_locked(ordinal)

    def _invalidate_snapshot_locked(self,ordinal):
        if self._snapshot_ordinal==ordinal and self._prefix_issued:
            self._retire_direct_locked("incomplete_after_prefix","source_changed");return
        super()._invalidate_snapshot_locked(ordinal)

    def _snapshot_bounds_locked(self,ordinal,complete,first,last,count,max_frames):
        if self._completed or not complete and not self._proof.approval.prefix_allowed:return False
        approval=self._proof.approval
        if approval.profile=="long" and not complete and count!=approval.max_prefix_frames:return False
        limit=min(max_frames,approval.max_segment_frames if complete else approval.max_prefix_frames)
        return (super()._snapshot_bounds_locked(ordinal,complete,first,last,count,limit)
                and self._reason is None and first.sequence>self._proof.quiet_floor
                and first.support_first>=self._proof.quiet_floor)

    def _make_snapshot_locked(self,ordinal,start,end,pcm,complete,first,last):
        return DirectAudioSnapshot(self._proof,ordinal,start,end,pcm,complete,first,last)

    def _snapshot_exact_type(self,snapshot):
        return type(snapshot) is DirectAudioSnapshot

    def _publish_snapshot_locked(self,*args):
        accepted=super()._publish_snapshot_locked(*args)
        if accepted and self._snapshot.complete:self._completed=True
        return accepted
