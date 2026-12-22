"""Bounded diagnostics. No task credentials, control names, text, pixels or PCM."""
from collections import deque
from dataclasses import asdict, dataclass
from threading import Lock
import time


@dataclass(frozen=True, slots=True)
class Event:
    seq: int
    revision: int
    source: str
    kind: str
    observedUs: int
    receivedUs: int
    lastVoicedUs: int | None = None
    orderCue: str | None = None


_TRANSITIONS = {
    "idle": {"calculator": "pending", "editor_draft": "pending"},
    "pending": {"approved": "acting", "denied": "cancelled"},
    "stopping": {"late_callback": "stopping"},
    "acting": {"opened": "acting", "target": "acting", "invoked": "acting",
               "readback": "acting", "submitted": "acting", "stop_requested": "stopping",
               "start_failed": "error"},
}
for _phase in ("acting", "stopping"):
    _TRANSITIONS[_phase] = {**_TRANSITIONS.get(_phase, {}), "verified": "done",
                            "unverified": "error", "unavailable": "error", "stopped": "paused"}


def replay(events):
    """Pure projection of retained events. Never reissue an effect or infer a missing prefix."""
    phase, revision, last = "idle", 0, 0
    for event in events:
        if last and event.seq != last + 1:
            return "incomplete"
        last = event.seq
        if event.source == "voice":
            continue
        if event.revision != revision:
            if revision and (event.revision != revision + 1 or phase in ("pending", "acting", "stopping")):
                return "incomplete"
            phase, revision = "idle", event.revision
        phase = _TRANSITIONS.get(phase, {}).get(event.kind)
        if phase is None:
            return "incomplete"
    return "incomplete" if last and not revision and events[0].seq > 1 else phase


# A forward-only phase of a real controller turn, not an execution permit.
_ORDER_PHASE = {"preview": 1, "speech": 2, "untimed": 2,
                "decoded": 3, "empty": 3, "preview_discarded": 3}


class Timeline:
    def __init__(self, capacity=256):
        self._events = deque(maxlen=capacity)
        self._seq = 0
        self._order_turn = (0, 0)
        self._order_fence = 0
        self._capture_number = 0
        self._voice_capture = None
        self._lock = Lock()
        self._epoch = time.monotonic_ns()

    def _us(self, stamp):
        return (stamp - self._epoch) // 1000

    def begin_voice_capture(self):
        """A monotonic, observation-only identity independent of utterance revisions."""
        with self._lock:
            self._capture_number += 1
            self._voice_capture = (self._capture_number, self._seq, self._us(time.monotonic_ns()))
            return self._capture_number

    def end_voice_capture(self, capture):
        with self._lock:
            if self._voice_capture and capture == self._voice_capture[0]:
                self._voice_capture = None

    def record(self, revision, source, kind, observed_ns=None, *, last_voiced_ns=None,
               order_cue=None, capture=None):
        with self._lock:
            if capture is not None and (self._voice_capture is None or capture != self._voice_capture[0]):
                return
            now = time.monotonic_ns()
            stamp = now if observed_ns is None else observed_ns
            # Both estimates refer to the first sample of a voiced frame.
            # A bad endpoint must not erase a usable onset or invent duration.
            last = None
            if (source == "voice" and kind == "speech" and observed_ns is not None
                    and type(last_voiced_ns) is int and self._epoch <= stamp < last_voiced_ns <= now):
                last = self._us(last_voiced_ns)
            cue = None
            if (source == "voice" and kind == "decoded" and type(order_cue) is str
                    and order_cue in ("select", "reject", "cancel", "clarify", "unknown")):
                cue = order_cue
            self._seq += 1
            phase = _ORDER_PHASE.get(kind) if source == "voice" else None
            if phase and type(revision) is int and revision > 0 and (revision, phase) > self._order_turn:
                self._order_turn = revision, phase
                self._order_fence = self._seq
            self._events.append(Event(self._seq, revision, source, kind,
                                      self._us(stamp), self._us(now), last, cue))

    def task_progress(self, revision):
        """Latest retained executor step scoped to the selected Host revision, not a receipt."""
        with self._lock:
            return next((e.kind for e in reversed(self._events)
                         if e.revision == revision and e.source == "executor" and
                         e.kind in ("opened", "target", "invoked", "submitted", "readback")), None)

    def order_cursor(self):
        # No callbacks and no Host or Voice locks inside the timeline lock.
        with self._lock:
            return self._order_fence, self._seq

    def snapshot(self):
        with self._lock:
            events = tuple(self._events)
            dropped = self._seq - len(events)
            capture = self._voice_capture
            now = self._us(time.monotonic_ns())
        return {"events": [asdict(e) for e in events], "dropped": dropped,
                "voiceCapture": None if capture is None else {
                    "revision": capture[0], "afterSeq": capture[1], "openedUs": capture[2]},
                "projection": replay(events), "nowUs": now}
