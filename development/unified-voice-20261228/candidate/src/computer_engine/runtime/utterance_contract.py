"""Serialized host lane after echo filtering and local VAD. No device or I/O."""
from collections import deque
from dataclasses import dataclass, field

PCM20_BYTES = 960  # MiniAudioIngress: 20 ms mono PCM16 at 24 kHz


@dataclass(frozen=True, slots=True)
class VoiceScope:
    source_epoch: int
    authority_epoch: int

    def __post_init__(self):
        for n in (self.source_epoch, self.authority_epoch):
            if type(n) is not int or not 0 <= n < 2**63:
                raise ValueError("invalid epoch")


@dataclass(frozen=True, slots=True, eq=False)
class Segment:
    scope: VoiceScope
    end_seq: int
    pcm: bytes = field(repr=False)


@dataclass(frozen=True, slots=True)
class Transcript:
    scope: VoiceScope
    end_seq: int
    final_text: str = field(repr=False)


class UtteranceLane:
    """One activated source. Host stamps callbacks with the original scope object.

    VAD emits idle/start/speech/end per frame, including trailing silence at
    end. A gap or overflow discards the sentence through the next boundary.
    Only one ASR ticket may be outstanding. Busy sentences are discarded whole.
    Host must recheck recipient permission immediately before dispatch.
    """

    def __init__(self, scope: VoiceScope, *, pre_roll: int, max_frames: int):
        if type(scope) is not VoiceScope:
            raise ValueError("invalid scope")
        if (type(pre_roll) is not int or type(max_frames) is not int
                or pre_roll < 0 or pre_roll + 2 > max_frames):
            raise ValueError("invalid frame budget")
        self.scope = scope
        self._pre = deque(maxlen=pre_roll)
        self._limit = max_frames
        self._frames = []
        self._last = None
        self._pending = None
        self._discard = False
        self._closed = False

    def _drop(self):
        self._pre.clear()
        self._frames.clear()
        self._discard = True

    def retire(self):
        """Mute, source loss or revocation. Resume requires a fresh lane."""
        self._closed = True
        self._pending = None
        self._drop()

    def feed(self, scope: VoiceScope, seq: int, pcm: bytes, event: str) -> Segment | None:
        if self._closed or scope is not self.scope:
            return None
        if type(seq) is not int or seq < 0:
            self._drop()
            return None
        if self._last is not None:
            if seq <= self._last:
                return None
            if seq != self._last + 1:
                self._drop()
        self._last = seq
        if (type(pcm) is not bytes or len(pcm) != PCM20_BYTES
                or event not in ("idle", "start", "speech", "end")):
            self._drop()
            return None
        if self._pending is not None or self._discard:
            self._discard = event not in ("idle", "end")
            return None
        if event == "idle":
            self._frames.clear()
            self._pre.append(pcm)
            return None
        if event == "start" and not self._frames:
            self._frames.extend(self._pre)
            self._pre.clear()
        elif event == "start" or not self._frames or len(self._frames) >= self._limit:
            self._drop()
            self._discard = event != "end"
            return None
        self._frames.append(pcm)
        if event != "end":
            return None
        self._pending = Segment(scope, seq, b"".join(self._frames))
        self._frames.clear()
        return self._pending

    def complete(self, ticket: Segment, *, final_text: str | None) -> Transcript | None:
        """Consume terminal ASR success or failure once. Never pass partials."""
        if self._pending is None or ticket is not self._pending:
            return None
        self._pending = None
        if type(final_text) is not str or not final_text.strip():
            return None
        return Transcript(ticket.scope, ticket.end_seq, final_text.strip())
