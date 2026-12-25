"""Two exact source-selected finals for the separate software-only lane.

The original Capture, sequence/44.1k FIR, quiet gate and VAD remain the
sole source. New onset synchronously invalidates the old task result,
without I/O. P7 hard seal and the one-shot authorization never enter here.
"""
from .ordinary_direct_source import _DirectAudioLane
from .ordered_audio_fixture import OrderedAudioFixture


class _RevisionAudioLane(_DirectAudioLane):
    def __init__(self,source,proof):
        if not proof.approval.revision_fixture or proof.approval.real:
            raise ValueError("separate revision fixture required")
        super().__init__(source,proof)
        self._final_count=0;self._first_task=None;self._latest_task=None;self._second_onset=None;self._onset_taken=False

    def _discard_later_pcm_locked(self):
        # First final does not stop the original reader. A third segment
        # is excluded after the second hard seal, not forwarded as a new task.
        return self._final_count>=2

    def bind_task_locked(self,ticket):
        from desktop.assistant.official_voice_revision_pair import RevisionVoiceTicket
        if (type(ticket) is not RevisionVoiceTicket or self._reason is not None or not self._completed
                or ticket.revision!=self._final_count or ticket.receipt.request.snapshot is not self._snapshot_taken
                or ticket.receipt.request.snapshot is not self._snapshot
                or ticket.receipt.request.snapshot.proof is not self._proof
                or ticket.veto.is_set() or not ticket.pair._source_arming_current(ticket)):
            return False
        if ticket.revision==1:
            if self._first_task is not None or self._latest_task is not None:return False
            self._first_task=ticket
        elif ticket.revision==2:
            if (self._first_task is None or self._latest_task is not self._first_task or not self._first_task.veto.is_set()
                    or ticket.receipt.request.snapshot.ordinal!=self._second_onset):return False
        else:return False
        self._latest_task=ticket
        return True

    def onset_current_locked(self,ticket):
        return (self._reason is None and self._first_task is ticket and ticket.veto.is_set()
                and self._second_onset is not None and self._live_locked()
                and self._source._current_locked(self._token,self._second_onset,self._epoch))

    def take_onset_locked(self,ticket):
        if self._onset_taken or not self.onset_current_locked(ticket):
            return None
        self._onset_taken=True
        return self._second_onset

    def _advance_snapshot_locked(self,ordinal):
        if self._snapshot_ordinal==ordinal:return
        if self._completed:
            # Only the first actually taken, ASR-verified, locally accepted
            # task can arm this successor. A new onset during the first ASR
            # retires the still unaccepted result rather than guessing it.
            if self._final_count!=1 or self._first_task is None:
                self._retire_direct_locked("new_onset_after_final","source_changed");return
            self._first_task.veto.set()
            self._second_onset=ordinal;self._completed=False
        OrderedAudioFixture._advance_snapshot_locked(self,ordinal)

    def _invalidate_snapshot_locked(self,ordinal):
        if self._second_onset==ordinal:
            # Already retired the old result on onset. An incomplete new
            # phrase must not auto-restore it or submit a third revision.
            self._retire_direct_locked("source_changed","source_changed");return
        super()._invalidate_snapshot_locked(ordinal)

    def _publish_snapshot_locked(self,*args):
        if self._final_count>=2:return False
        if self._final_count==1 and self._second_onset!=args[0]:return False
        accepted=super()._publish_snapshot_locked(*args)
        if accepted and self._completed:self._final_count+=1
        return accepted

    def _retire_direct_locked(self,kind,reason):
        if self._first_task is not None:self._first_task.veto.set()
        if self._latest_task is not None:self._latest_task.veto.set()
        return super()._retire_direct_locked(kind,reason)

    def _diagnostic_locked(self):
        result=super()._diagnostic_locked()
        result.update(revisionFinals=self._final_count,revisionSecondOnset=self._second_onset is not None,
                      revisionOldVeto=bool(self._first_task and self._first_task.veto.is_set()))
        return result
