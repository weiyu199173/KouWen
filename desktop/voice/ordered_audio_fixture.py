"""Owned memory-only *fixture* for received PCM order, never a real send grant.

Only ContinuousSpeechSource can bind this queue to its current, already
attentive ordered capture. A callback-order boundary is NOT an ADC boundary:
driver-delayed pre-wake audio is not ruled out. No endpoint, network, model,
device, execution permission, persistence or independent capture exists here.
"""
from collections import deque
from dataclasses import dataclass,field
from .mic import RATE,BYTES_PER_CHUNK,SequenceFrame,SequenceScope

MAX_FIXTURE_AUDIO_FRAMES=8 # 240 ms total, including a packet held for claim


@dataclass(eq=False,frozen=True,slots=True)
class FrameTicket:
    source:object=field(repr=False)
    epoch:int
    scope:SequenceScope=field(repr=False)
    sequence:int
    utterance:int|None


class OrderedAudioFixture:
    """One disposable same-source lane for an explicitly owned fake receiver.

    All state shares the original source condition. Reader work is bounded
    in-memory only; consumer methods do not wait, perform I/O, or retry.
    take does not expose PCM. claim consumes exactly that held ticket once.
    current allows the sole consumer to check the latest claimed ticket
    before/after fake use; it never restores the right to claim it.
    """
    def __init__(self,source,token,owner,scope,epoch,floor,deadline):
        self._source,self._token,self._owner=source,token,owner
        self._scope,self._epoch,self._floor,self._deadline=scope,epoch,floor,deadline
        self._queue=deque()
        self._seen=floor
        self._started=False
        self._held=self._claimed=None
        self._reason=None

    def _retire_locked(self,reason):
        if self._reason is not None:return False
        self._reason=reason
        self._queue.clear()
        self._held=self._claimed=None
        return True

    def _live_locked(self):
        if self._reason is not None:return False
        s=self._source
        try:
            if s._clock()>=self._deadline:
                self._retire_locked("expired");return False
            if (s._fixture_audio is not self or s._epoch!=self._epoch or s._scope is not self._scope
                    or not s._awake or not s._fixture_attention_confirmed
                    or not s._current_locked(self._token)):
                self._retire_locked("source_changed");return False
            return True
        except Exception:
            self._retire_locked("source_unknown");return False

    def _offer_locked(self,frame,utterance):
        if not self._live_locked():return False
        # The original Capture validates sequence/converter provenance.
        # Check the exact role/shape again at this independent fixture seam.
        if (type(frame) is not SequenceFrame or frame.scope is not self._scope
                or type(frame.sequence) is not int or not 0<frame.sequence<2**53
                or type(frame.support_first) is not int or type(frame.support_last) is not int
                or frame.support_last!=frame.sequence
                or frame.support_first!=(frame.sequence if self._scope.input_rate==RATE
                                              or frame.sequence==self._scope.floor+1 else frame.sequence-1)
                or type(frame.pcm) is not bytes or len(frame.pcm)!=BYTES_PER_CHUNK
                or utterance is not None and (type(utterance) is not int or not 0<utterance<2**53)):
            self._retire_locked("frame_invalid");return False
        if frame.sequence<=self._floor:
            if self._seen==self._floor:return True # accepted before boundary
            self._retire_locked("sequence_changed");return False
        if frame.sequence!=self._seen+1:
            self._retire_locked("sequence_changed");return False
        self._seen=frame.sequence
        if frame.support_first<=self._floor:
            if not self._started:return True # no FIR influence from earlier received samples
            self._retire_locked("frame_invalid");return False
        if len(self._queue)+int(self._held is not None)>=MAX_FIXTURE_AUDIO_FRAMES:
            self._retire_locked("backpressure");return False # not a dropped-block continuation
        self._started=True
        packet=FrameTicket(self._token,self._epoch,self._scope,frame.sequence,utterance)
        self._queue.append((packet,frame.pcm))
        return True

    def take(self,owner):
        with self._source._cond:
            if owner is not self._owner or not self._live_locked() or self._held is not None or not self._queue:
                return None
            self._claimed=None
            self._held=self._queue.popleft()
            return self._held[0]

    def claim(self,owner,ticket):
        with self._source._cond:
            if (owner is not self._owner or not self._live_locked() or self._held is None
                    or ticket is not self._held[0]):
                return None
            _,pcm=self._held
            self._held=None
            self._claimed=ticket
            return pcm

    def current(self,owner,ticket):
        with self._source._cond:
            return (owner is self._owner and type(ticket) is FrameTicket and self._live_locked()
                    and (self._held is not None and ticket is self._held[0] or ticket is self._claimed))

    def retire(self,owner):
        with self._source._cond:
            return owner is self._owner and self._retire_locked("withdrawn")

    @property
    def reason(self):
        with self._source._cond:
            self._live_locked()
            return self._reason
