"""Engineering-only read-only planner. No providers, network or execution import."""
from dataclasses import dataclass, field
from threading import Event
from time import monotonic
import json

_STEPS = ("recheck_indicator", "present_readonly_summary")


class InvalidPlan(ValueError):
    pass


def _strict_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidPlan("duplicate key")
        result[key] = value
    return result


def assemble(chunks, evidence, current):
    """Reject the full proposal, never publish a prefix. Require end plus clean EOF."""
    parts, buf, total, ended = [], b"", 0, False
    for chunk in chunks:
        if not current() or ended or type(chunk) is not bytes or not chunk:
            raise InvalidPlan("stale or invalid chunk")
        total += len(chunk)
        if total > 2048:
            raise InvalidPlan("over budget")
        buf += chunk
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            event = json.loads(line.decode("utf-8"), object_pairs_hook=_strict_object)
            if ended or type(event) is not dict:
                raise InvalidPlan("trailing or invalid record")
            common = {"version", "candidateId", "kind"}
            if (type(event.get("version")) is not int or event["version"] != evidence.revision
                    or event.get("candidateId") != evidence.candidate):
                raise InvalidPlan("wrong evidence")
            if (set(event) == common | {"index", "step"} and event["kind"] == "step"
                    and type(event["index"]) is int and event["index"] == len(parts) + 1
                    and len(parts) < len(_STEPS) and event["step"] == _STEPS[len(parts)]):
                parts.append(event["step"])
            elif (set(event) == common | {"count"} and event["kind"] == "end"
                  and type(event["count"]) is int and event["count"] == len(_STEPS)
                  and tuple(parts) == _STEPS and not buf):
                ended = True
            else:
                raise InvalidPlan("invalid record")
    if not ended or buf or not current():
        raise InvalidPlan("incomplete or stale")
    return tuple(parts)


def canned_stream(evidence, cancelled):
    """Local, hand-authored fixture; never called with real screen/microphone data."""
    shared = {"version": evidence.revision, "candidateId": evidence.candidate}
    for i, step in enumerate((*_STEPS, None), 1):
        row = {**shared, "kind": "step", "index": i, "step": step} if step else {
            **shared, "kind": "end", "count": len(_STEPS)}
        raw = json.dumps(row, separators=(",", ":")).encode() + b"\n"
        if cancelled.wait(.015):
            return
        yield raw[:17]
        yield raw[17:]


@dataclass(frozen=True, slots=True)
class Evidence:
    scope: int
    revision: int
    candidate: str
    voice: int
    expires: float


@dataclass(frozen=True, slots=True, eq=False)
class _Run:
    evidence: Evidence
    deadline: float
    cancelled: Event = field(default_factory=Event)


class PlanPreview:
    """Host-owned projection; callers never see planner bytes or executables."""

    def __init__(self, lock, observe, stream=canned_stream):
        self._lock, self._observe, self._stream = lock, observe, stream
        self._run = None
        self._withdrawn = None
        self._active = None
        self._state = None
        self._steps = ()

    def _current(self, run):
        with self._lock:
            return (run is self._run and not run.cancelled.is_set()
                    and monotonic() < run.deadline and self._observe() == run.evidence)

    def view(self):
        with self._lock:
            evidence = self._observe()
            if evidence is None:
                self.invalidate()
                self._withdrawn = None
                return {}
            run = self._run
            withdrawn = self._withdrawn == evidence
            ready = not withdrawn and self._active is None and (run is None or run.evidence != evidence)
            state = {"scope": evidence.scope, "revision": evidence.revision,
                     "candidateId": evidence.candidate, "ready": ready,
                     "remainingMs": max(0, int((evidence.expires - monotonic()) * 1000))}
            if withdrawn:
                state["status"] = "cancelled"
            elif run and run.evidence == evidence:
                if self._state == "waiting" and not self._current(run):
                    self.invalidate()
                state["status"] = self._state
                if self._state == "complete":
                    state["steps"] = list(self._steps)
            return state

    def invalidate(self):
        # Caller holds Host lock. Preserve a running worker slot until it drains.
        if self._run is not None:
            self._run.cancelled.set()
            self._state, self._steps = "cancelled", ()

    def cancel(self, revision):
        with self._lock:
            evidence = self._observe()
            if evidence is None or evidence.revision != revision:
                return None
            # Esc may arrive before the start request. Seal only the current
            # owned evidence (lease ownership is checked by Host under this lock).
            self._withdrawn = evidence
            if self._run is not None and self._run.evidence == evidence:
                self.invalidate()
            return {}

    def start(self, evidence, revision):
        with self._lock:
            if (evidence is None or evidence.revision != revision or self._observe() != evidence
                    or self._withdrawn == evidence or self._active is not None
                    or self._run and self._run.evidence == evidence):
                return None  # One explicit attempt per evidence generation.
            self.invalidate()
            self._withdrawn = None  # Only a distinct valid generation can reach this.
            run = self._run = self._active = _Run(evidence, monotonic() + .65)
            self._state = "waiting"
        try:
            steps = assemble(self._stream(evidence, run.cancelled), evidence, lambda: self._current(run))
        except Exception:
            steps = ()
        with self._lock:
            self._active = None
            if not self._current(run):
                self.invalidate()
                return None
            self._state, self._steps = ("complete" if steps else "unavailable"), steps
            return {}
