"""Offline, single-owner perception metadata experiment. No action, media or I/O."""
from collections import deque
from dataclasses import dataclass


def _integer(x, lower=0):
    return type(x) is int and lower <= x < (1 << 63)


@dataclass(frozen=True, slots=True)
class Surface:
    # Synthetic/local opaque IDs, never titles, application names or control data.
    window: int
    owner: int
    generation: int
    display: int
    logical_w: int
    logical_h: int
    pixel_w: int
    pixel_h: int

    def valid(self):
        return (_integer(self.display) and _integer(self.window, 2)
                and all(_integer(x, 1) for x in (self.owner, self.generation,
                    self.logical_w, self.logical_h, self.pixel_w, self.pixel_h)))


@dataclass(frozen=True, slots=True)
class Mark:
    # Host-monotonic nanoseconds only; no default clock and no synthesized timestamp.
    domain: str
    ns: int


@dataclass(frozen=True, slots=True)
class Sample:
    kind: str  # frame or pointer: opaque reference only, no image, coordinates or trajectory
    ref: int
    at_ns: int


@dataclass(frozen=True, slots=True)
class SpeechView:
    source_epoch: object
    start: Mark
    end: Mark
    during: tuple[Sample, ...]  # candidates, never an input permission
    latest_frame: Sample


class Perception:
    """Create from an already-authorized host delegation, never from model payloads.

    All calls belong to one ordered host event loop. Opaque generation objects
    are compared by identity; they are not serializable dispatch permissions.
    """

    def __init__(self, *, revision, surface, start, capacity=32, horizon_ns=2_000_000_000):
        if not (_integer(revision, 1) and type(surface) is Surface and surface.valid()
                and self._time(start) and _integer(capacity, 1) and capacity <= 256
                and _integer(horizon_ns, 1)):
            raise ValueError("unbound observation")
        self._surface, self._revision = surface, revision
        self._start, self._now, self._ttl = start.ns, start.ns, horizon_ns
        self._samples = deque(maxlen=capacity)
        self._last = {}
        self._capture, self._play = object(), object()
        self._open = True
        self._lost_until = -1

    @staticmethod
    def _time(stamp):
        return (type(stamp) is Mark and type(stamp.domain) is str
                and stamp.domain == "host-monotonic" and _integer(stamp.ns))

    @property
    def capture_epoch(self):
        return self._capture if self._open else None

    @property
    def playback_epoch(self):
        return self._play if self._open else None

    def owns_observation(self, epoch, observed_ns, *, revision=None, surface=None):
        """Read-only integration fence; not authority to submit, play or control input."""
        return (self._open and epoch is self._capture and _integer(observed_ns)
                and observed_ns >= self._start
                and (revision is None or _integer(revision, 1) and revision == self._revision)
                and (surface is None or type(surface) is Surface and surface.valid() and surface == self._surface))

    def _tick(self, now):
        if not self._time(now) or now.ns < self._now:
            return False
        self._now = now.ns
        return True

    def close(self):
        self._open = False
        self._samples.clear()
        self._last.clear()
        self._play = self._capture = None

    def revise(self, epoch, *, revision, surface, now):
        # Only the host may call this after it independently checked the same task/profile.
        # Malformed revision requests cannot reopen or replace an observation channel.
        if (not self._open or epoch is not self._capture
                or not _integer(revision, 1) or revision != self._revision + 1
                or type(surface) is not Surface or not surface.valid() or not self._tick(now)):
            return False
        self._revision, self._surface, self._start = revision, surface, now.ns
        self._samples.clear()
        self._last.clear()
        self._lost_until = -1
        self._capture, self._play = object(), object()
        return True

    def interrupt_playback(self, epoch):
        # A confirmed barge-in changes playback generation only, not delegation intent.
        if not self._open or epoch is not self._play:
            return False
        self._play = object()
        return True

    def playback_current(self, epoch):
        # Recheck at the final host sink; True does not mean played or authorized.
        return self._open and epoch is self._play

    def observe(self, epoch, *, surface, kind, ref, observed, now):
        if not self._open or epoch is not self._capture:
            return False
        if type(surface) is not Surface or not surface.valid() or surface != self._surface:
            self.close()  # current source lost binding; returning to an old surface cannot reopen it
            return False
        if (type(kind) is not str or kind not in ("frame", "pointer") or not _integer(ref, 1)
                or not self._time(observed) or not self._tick(now)
                or not (max(self._start, now.ns - self._ttl) <= observed.ns <= now.ns)):
            return False
        last = self._last.get(kind)
        if last is not None and (ref <= last.ref or observed.ns <= last.at_ns):
            return False
        event = Sample(kind, ref, observed.ns)
        if len(self._samples) == self._samples.maxlen:
            self._lost_until = max(self._lost_until, self._samples[0].at_ns)
        self._samples.append(event)
        self._last[kind] = event
        return True

    def select(self, epoch, *, speech_start, speech_end, now):
        if (not self._open or epoch is not self._capture or not self._time(speech_start)
                or not self._time(speech_end) or not self._tick(now)):
            return None
        if not (max(self._start, now.ns - self._ttl) <= speech_start.ns
                <= speech_end.ns <= now.ns) or speech_start.ns <= self._lost_until:
            return None
        frame = self._last.get("frame")
        if frame is None or frame.at_ns <= speech_end.ns:
            return None
        # A latest-frame pointer retained in _last is insufficient after ring eviction.
        if frame not in self._samples:
            return None
        during = sorted((s for s in self._samples if speech_start.ns <= s.at_ns <= speech_end.ns),
                        key=lambda s: (s.at_ns, s.kind))
        if not any(s.kind == "frame" for s in during):
            return None
        return SpeechView(epoch, speech_start, speech_end, tuple(during), frame)

    def still_current(self, epoch, view, *, now):
        # Only for an in-process consumer: never a remote authorization check.
        if type(view) is not SpeechView or view.source_epoch is not epoch:
            return False
        return view == self.select(epoch, speech_start=view.start, speech_end=view.end, now=now)
