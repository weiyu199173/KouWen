"""Ephemeral, passive deictic evidence; no pixels, device handles, transcript or action.
All times are source support bounds in this process's monotonic nanoseconds, not
wall clock, packet arrival, VAD queue time, or an unsynchronised device clock.
"""
from collections import deque
from dataclasses import dataclass, field
from threading import Lock
from time import monotonic_ns

from desktop.control.readback import HOST_MONOTONIC


@dataclass(frozen=True)
class Bounds:
    lo: int
    hi: int
    domain: str = HOST_MONOTONIC


@dataclass(frozen=True, eq=False)
class Origin:
    # Object identity denotes ONE grant/runner incarnation, even if every visible
    # value is reused. Do not serialise or reconstruct it from an HTTP request.
    task_id: str
    revision: int
    surface: object = field(repr=False)


@dataclass(frozen=True)
class Association:
    status: str
    utterance: int | None = None
    candidates: tuple = ()       # capture ordinals in this incarnation, not pixel handles
    current: int | None = None
    trajectory: tuple = ()       # bounded (source time bounds, logical x, logical y)


class ReferenceWindow:
    """Push-only local metadata. No pull/sample API, durable storage or permission.
    Future speech/pointer adapters must supply already-authorised, source-timed
    evidence for this exact Origin. Unknown timing/owner must not be submitted.
    """
    def __init__(self, task, surface, *, live, clock=monotonic_ns):
        self.origin = Origin(task.task_id, task.revision, surface)
        self.clock, self.opened = clock, clock()
        self._live = live
        self.lock = Lock()
        self.closed = False
        self.frames, self.points = deque(maxlen=16), deque(maxlen=96)
        self.lost_until = -1
        self.ordinal = 0
        self.geometry = self.voice = None

    def close(self):
        with self.lock:
            self.closed = True
            self._live = None
            self.frames.clear()
            self.points.clear()
            self.voice = self.geometry = None

    def _available(self):
        # Lock order: never call the Host while holding the evidence lock. A
        # stale/locked profile means unavailable, never permission to sample.
        check = self._live
        try:
            return check is not None and check() is True
        except Exception:
            return False

    def _valid(self, span):
        return (type(span) is Bounds and span.domain == HOST_MONOTONIC
                and type(span.lo) is int and type(span.hi) is int
                and self.opened <= span.lo <= span.hi <= self.clock())

    def _add(self, rows, row):
        if rows and row[0].lo <= rows[-1][0].hi:
            return False
        if len(rows) == rows.maxlen:
            self.lost_until = max(self.lost_until, rows[0][0].hi)
        rows.append(row)
        return True

    def frame(self, origin, span, size):
        # Caller has already witnessed the bound Surface on both sides of the
        # original acquisition. No pixels/reference to its Frame enter this API.
        with self.lock:
            if (self.closed or origin is not self.origin or not self._valid(span)
                    or type(size) is not tuple or len(size) != 2
                    or not all(type(n) is int and n > 0 for n in size)):
                return False
            if self.geometry is not None and size != self.geometry:
                self.closed = True
                self.frames.clear()
                self.points.clear()
                self.voice = self.geometry = None
                return False
            if not self._add(self.frames, (span, self.ordinal + 1)):
                return False
            self.geometry = size
            self.ordinal += 1
            return True

    def pointer(self, origin, span, x, y):
        # Coordinates supplied by a trusted human-pointer source already mapped
        # to THIS surface's logical coordinate system. Not the assistant marker.
        if not self._available():return False
        with self.lock:
            surface = self.origin.surface
            return (not self.closed and origin is self.origin and self._valid(span)
                    and type(x) is int and type(y) is int
                    and 0 <= x < surface.width and 0 <= y < surface.height
                    and self._add(self.points, (span, x, y)))

    def speech(self, origin, capture_id, utterance, onset, end):
        if not self._available():return False
        with self.lock:
            if (self.closed or origin is not self.origin or not self._valid(onset) or not self._valid(end)
                    or not onset.hi < end.lo or not all(type(n) is int and n > 0 for n in (capture_id, utterance))):
                return False
            if self.voice is not None:
                prior_capture, prior_utterance, _, prior_end = self.voice
                if capture_id != prior_capture or utterance <= prior_utterance or onset.lo <= prior_end.hi:
                    return False
            self.voice = capture_id, utterance, onset, end
            return True

    def view(self, origin, capture_id, utterance):
        if not self._available():return Association('unavailable')
        with self.lock:
            if self.closed or origin is not self.origin:
                return Association('unavailable')
            if (not self.voice or not all(type(n) is int for n in (capture_id, utterance))
                    or self.voice[:2] != (capture_id, utterance)):
                return Association('speech_missing')
            _, _, onset, end = self.voice
            if self.lost_until >= onset.lo:
                return Association('history_incomplete', utterance)
            # Use the CERTAIN inner speech interval for history. Current must be
            # a distinct capture strictly after the latest possible speech end.
            inside = lambda b: onset.hi <= b.lo and b.hi <= end.lo
            candidates = tuple(k for b,k in self.frames if inside(b))
            points = tuple(p for p in self.points if inside(p[0]))
            current = None
            if self.frames:
                span, n = self.frames[-1]
                now = self.clock()
                if end.hi < span.lo <= span.hi <= now and now - span.lo < 30_000_000_000:
                    current = n
            status = ('candidate_missing' if not candidates else 'current_missing' if current is None
                      else 'pointer_missing' if len(points) < 2 else 'associated')
            return Association(status, utterance, candidates, current, points)
