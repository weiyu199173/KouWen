"""Original retained-segment mechanics, separate direct-audio proof.

Only the original ContinuousSpeechSource's explicitly scoped direct mode can
make this lane. The old awake fixture and its tickets mint no such proof.
A native real grant remains independently required; callback order is not ADC.
"""
from .ordered_audio_fixture import OrderedAudioFixture
from desktop.assistant.ordinary_audio_consent import DirectAudioSnapshot


class _DirectCaptureCancel:
    """Keep driver-facing cancellation nonblocking, including pre-start veto."""
    def __init__(self,event,approval,owner):
        self._event,self._approval,self._owner=event,approval,owner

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
            self._retire_locked("source_changed");return
        super()._advance_snapshot_locked(ordinal)

    def _invalidate_snapshot_locked(self,ordinal):
        if self._snapshot_ordinal==ordinal and self._prefix_issued:
            self._retire_locked("source_changed");return
        super()._invalidate_snapshot_locked(ordinal)

    def _snapshot_bounds_locked(self,ordinal,complete,first,last,count,max_frames):
        if self._completed or not complete and not self._proof.approval.prefix_allowed:return False
        return (super()._snapshot_bounds_locked(ordinal,complete,first,last,count,max_frames)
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
