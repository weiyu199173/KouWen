"""Offline additive adapters. Synthetic metadata only; no drivers, PCM, sockets or output."""
from collections import deque
from dataclasses import dataclass
from threading import Lock

from desktop.timeline import Timeline
from desktop.voice.mic import TimedFrame, TimedScope
from perception_contract import Perception, Surface

LIMIT = (1 << 63) - 1


def integer(v):
    return type(v) is int and 0 <= v <= LIMIT


@dataclass(frozen=True, slots=True)
class Bounds:
    lo: int
    hi: int

    def valid(self):
        return integer(self.lo) and integer(self.hi) and self.lo <= self.hi


class BracketClock:
    """Two same-epoch, bracketed reads; interpolate conservative drift envelopes, never extrapolate."""
    def __init__(self, source, first, last, *, ppm, max_error_ns):
        self.source = source  # must be a unique opaque object for this stream lifetime
        if type(source) not in (object, TimedScope) or not integer(ppm) or ppm > 10000 or not integer(max_error_ns):
            raise ValueError("invalid clock settings")
        for tick, host in (first, last):
            if not integer(tick) or type(host) is not Bounds or not host.valid():
                raise ValueError("invalid anchor")
        if first[0] >= last[0] or first[1].hi >= last[1].lo:
            raise ValueError("clock did not advance")
        self.a, self.b, self.ppm, self.max_error = first, last, ppm, max_error_ns
        if self.map(source, first[0]) is None or self.map(source, last[0]) is None:
            raise ValueError("incompatible or too imprecise")

    def map(self, source, tick):
        if source is not self.source or not integer(tick) or not self.a[0] <= tick <= self.b[0]:
            return None
        lower, upper = 0, LIMIT
        for t, sampled in (self.a, self.b):
            dt = tick - t
            err = (abs(dt) * self.ppm + 999999) // 1000000
            lower = max(lower, sampled.lo + dt - err)
            upper = min(upper, sampled.hi + dt + err)
        return Bounds(lower, upper) if lower <= upper and upper-lower <= self.max_error else None

    def at_seconds(self, source, seconds):
        # Outward round the exact represented float; never round to a convenient point.
        if type(seconds) not in (int, float) or not 0 <= seconds <= LIMIT // 1_000_000_000:
            return None
        numerator, denominator = seconds.as_integer_ratio()
        lo, rem = divmod(numerator * 1_000_000_000, denominator)
        a, b = self.map(source, lo), self.map(source, lo + bool(rem))
        return None if a is None or b is None else Bounds(a.lo, b.hi)


@dataclass(frozen=True, slots=True)
class VoiceWindow:
    epoch: object
    source: TimedScope
    first_sample: Bounds
    support_start: Bounds
    support_end: Bounds  # exclusive, never the existing timeline's lastVoicedUs


def from_timed_frame(p, epoch, frame, scope, clock, *, received):
    """Project a host-selected voiced frame; does not inspect PCM or classify speech."""
    if (epoch is None or epoch is not p.capture_epoch or type(frame) is not TimedFrame
            or type(scope) is not TimedScope or frame.scope is not scope or clock.source is not scope
            or not integer(received)):
        return None
    vals = (scope.floor_s, frame.support_start_s, frame.start_s, frame.support_end_s, frame.end_s)
    if (not all(type(v) in (int, float) and 0 <= v <= LIMIT // 1_000_000_000 for v in vals)
            or not vals[0] < vals[1] <= vals[2] < vals[3] <= vals[4]):
        return None
    first, start, end = [clock.at_seconds(scope, v) for v in
                         (frame.start_s, frame.support_start_s, frame.support_end_s)]
    if (None in (first, start, end) or start.hi >= end.lo or end.hi > received
            or not p.owns_observation(epoch, start.lo)):
        return None
    return VoiceWindow(epoch, scope, first, start, end)


@dataclass(frozen=True, slots=True)
class LocalVoiceMark:
    # Memory-only correlation hint, not serializable authority or a dispatch request.
    epoch: object
    task_revision: int
    capture_id: int
    utterance_id: int
    event_seq: int
    onset_ns: int


@dataclass(frozen=True, slots=True, eq=False)
class VoiceBinding:
    # Supplied by one trusted producer while this capture is opened, not reconstructed by a reader.
    epoch: object
    scope: TimedScope
    timeline: Timeline
    capture_id: int


@dataclass(frozen=True, slots=True, eq=False)
class VoiceTurn:
    # Supplied together by the same producer when it emitted the speech event.
    binding: VoiceBinding
    utterance_id: int
    observed_ns: int


def read_voice_mark(p, epoch, span, turn, *, task_revision):
    """Read-only lookup after a trusted source tagged the span; never add/replay a Timeline event.

    Timeline's voice revision is its producer's utterance number (not the DSH revision).
    A Timeline snapshot has relative microseconds, not a device-to-host clock mapping.
    """
    if type(turn) is not VoiceTurn:
        return None
    binding, utterance_id = turn.binding, turn.utterance_id
    if (epoch is None or epoch is not p.capture_epoch or type(span) is not VoiceWindow
            or span.epoch is not epoch or not p.owns_observation(epoch, span.first_sample.lo, revision=task_revision)
            or type(binding) is not VoiceBinding or binding.epoch is not epoch or binding.scope is not span.source
            or type(binding.timeline) is not Timeline
            or not all(integer(k) and k > 0 for k in (task_revision, binding.capture_id, utterance_id))
            or not integer(turn.observed_ns) or turn.observed_ns != span.first_sample.lo
            or span.first_sample.lo != span.first_sample.hi):
        return None
    capture_id = binding.capture_id
    shot = binding.timeline.snapshot()
    capture = shot["voiceCapture"]
    if not capture or capture["revision"] != capture_id:
        return None
    matches = [e for e in shot["events"] if e["seq"] > capture["afterSeq"]
               and e["source"] == "voice" and e["kind"] == "speech"
               and e["revision"] == utterance_id and e["observedUs"] >= capture["openedUs"]]
    if len(matches) != 1 or epoch is not p.capture_epoch:
        return None
    return LocalVoiceMark(epoch, task_revision, capture_id, utterance_id, matches[0]["seq"], span.first_sample.lo)


@dataclass(frozen=True, slots=True)
class FrameRef:
    seq: int
    when: Bounds


@dataclass(frozen=True, slots=True)
class FrameView:
    token: object
    during: tuple
    current: FrameRef


class FrameLane:
    """Normalized capture callbacks. Never decodes or claims a delta was a full frame."""
    def __init__(self, p, surface, clock, *, ttl_ns, capacity=32):
        if (type(p) is not Perception or p.capture_epoch is None or type(surface) is not Surface
                or not surface.valid() or type(clock) is not BracketClock
                or not p.owns_observation(p.capture_epoch, clock.b[1].hi, surface=surface) or not integer(ttl_ns) or not ttl_ns
                or not integer(capacity) or not 1 <= capacity <= 256):
            raise ValueError("invalid lane")
        self.p, self.epoch, self.surface, self.clock = p, p.capture_epoch, surface, clock
        self.ttl, self.ring = ttl_ns, deque(maxlen=capacity)
        self.token, self.seq, self.now, self.lost = object(), None, -1, -1

    def _cut(self, when):
        self.ring.clear()
        self.lost = max(self.lost, when)
        self.token = object()

    def feed(self, source, seq, tick, *, received, surface, flags=()):
        if self.epoch is None or self.epoch is not self.p.capture_epoch or source is not self.clock.source:
            return False
        if (not integer(received) or received < self.now or type(surface) is not Surface
                or not surface.valid() or surface != self.surface
                or type(flags) is not tuple or not all(type(f) is str for f in flags)):
            self.disconnect()
            return False
        self.now = received
        if "discontinuity" in flags:
            self.disconnect()  # new stream + new clock + independently verified surface required
            return False
        if not integer(seq) or self.seq is not None and seq <= self.seq:
            self._cut(received)
            return False
        skipped = self.seq is not None and seq != self.seq + 1
        self.seq = seq
        stamp = self.clock.map(source, tick)
        if (skipped or flags or stamp is None or stamp.hi > received
                or not self.p.owns_observation(self.epoch, stamp.lo, surface=surface)
                or stamp.lo < received-self.ttl or self.ring and stamp.lo <= self.ring[-1].when.hi):
            # This adapter has no independent decoder/reconstruction witness:
            # even a consecutive delta is NOT an unchanged or newly decoded full frame.
            self._cut(received)
            return False
        if len(self.ring) == self.ring.maxlen:
            self.lost = max(self.lost, self.ring[0].when.hi)
        self.ring.append(FrameRef(seq, stamp))
        return True

    def disconnect(self):
        self._cut(self.now)
        self.epoch = None  # cannot reopen this object; delayed old callback is inert

    def view(self, voice, *, now):
        if (self.epoch is None or self.epoch is not self.p.capture_epoch or type(voice) is not VoiceWindow
                or voice.epoch is not self.epoch or not integer(now) or now < self.now or not self.ring
                or voice.support_start.lo <= self.lost or voice.support_start.lo < now-self.ttl):
            return None
        self.now = now
        new = self.ring[-1]
        if new.when.lo <= voice.support_end.hi or new.when.hi > now:
            return None
        during = tuple(s for s in self.ring if voice.support_start.hi <= s.when.lo
                       and s.when.hi < voice.support_end.lo)
        return FrameView(self.token, during, new) if during else None

    def current(self, old, voice, *, now):
        return type(old) is FrameView and old == self.view(voice, now=now)


class MemoryPlaybackLane:
    """One owner's metadata queue/sink; calls to Perception itself run on its owner loop.
    This lock serializes this lane's revoke/offer/commit, not arbitrary real hardware.
    """
    def __init__(self, p, dac_clock, *, capacity=8):
        if (type(p) is not Perception or p.playback_epoch is None or type(dac_clock) is not BracketClock
                or not integer(capacity) or not 1 <= capacity <= 64):
            raise ValueError("invalid playback lane")
        self.p, self.owner, self.binding, self.dac = p, object(), p.playback_epoch, dac_clock
        self.epoch = object()  # private per-lane; another output may share the same delegation
        self.lock, self.closed, self.limit = Lock(), False, capacity
        self.pending, self.last, self.accepted = deque(), 0, deque(maxlen=capacity)
        self.last_dac_hi = -1

    def _live(self, owner, epoch):
        return not self.closed and owner is self.owner and epoch is self.epoch and self.p.playback_current(self.binding)

    def offer(self, owner, epoch, seq):
        with self.lock:
            if (not self._live(owner, epoch) or not integer(seq) or seq <= self.last
                    or len(self.pending) >= self.limit):
                return False
            self.pending.append(seq)
            self.last = seq
            return True

    def cut(self, owner, epoch):
        with self.lock:
            if not self._live(owner, epoch):
                return False
            self.pending.clear()
            self.epoch, self.last = object(), 0
            return True

    def revoke(self, owner):
        with self.lock:
            if owner is not self.owner:
                return False
            self.closed = True
            self.pending.clear()
            return True

    def commit(self, owner, epoch, seq, *, dac_source, device_ns, now):
        # No arbitrary callback between the final fence and the one local append.
        with self.lock:
            if (not self._live(owner, epoch) or not integer(seq) or not self.pending
                    or seq != self.pending[0] or self.dac.source is not dac_source or not integer(now)):

                return None
            mapped = self.dac.map(dac_source, device_ns)
            if mapped is None or mapped.lo < now or mapped.lo <= self.last_dac_hi:
                return None
            self.last_dac_hi = mapped.hi
            self.pending.popleft()
            self.accepted.append((seq, mapped))
            return mapped  # scheduled DAC interval; not audio played, much less hardware stopped
