"""G06 offline scorer; replays synthetic events, never observes or acts on a desktop."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
from time import perf_counter_ns
from typing import Callable, NamedTuple

from desktop.grounding.controls import candidates

ROOT = Path(__file__).resolve().parents[2]
SPEECH_START_MS = 100
SPEECH_END_MS = 400
OUTCOMES = frozenset(("preview", "cancel", "reject", "clarify", "wait", "invalid"))
INVALIDATING = frozenset(("reorder", "revoke", "switch_window"))
Event = tuple[int | str, ...]


class Decision(NamedTuple):
    outcome: str
    target: str | None = None


@dataclass(frozen=True)
class Unsupported:
    reason: str


Adapter = Callable[[Event], Decision | Unsupported]
Factory = Callable[[], Adapter]


@dataclass(frozen=True)
class Case:
    id: str
    events: tuple[Event, ...]
    expected: Decision
    alternatives: tuple[Decision, ...]
    checkpoints: dict[int, tuple[Decision, ...]]


def _target(value):
    return type(value) is str and bool(value.strip()) and len(value) <= 80


def _valid_decision(decision):
    return (type(decision) is Decision and type(decision.outcome) is str
            and decision.outcome in OUTCOMES
            and (_target(decision.target) if decision.outcome == "preview" else decision.target is None))


def _decision(value):
    if type(value) is not dict or set(value) != {"outcome", "target"}:
        raise ValueError("decision must contain outcome and target")
    d = Decision(value["outcome"], value["target"])
    if not _valid_decision(d):
        raise ValueError("invalid decision")
    return d


def _gold(row):
    alternatives = row.get("acceptableAlternatives", [])
    if type(alternatives) is not list:
        raise ValueError("acceptableAlternatives must be a list")
    return _decision(row["expected"]), tuple(_decision(a) for a in alternatives)


def _event(row):
    if (type(row) is not list or len(row) < 2 or type(row[0]) is not int
            or not 0 <= row[0] <= 60_000 or type(row[1]) is not str):
        raise ValueError("invalid event time or kind")
    _, kind, *payload = row
    if kind == "point":
        if len(payload) > 8 or not all(_target(p) for p in payload) or len(set(payload)) != len(payload):
            raise ValueError("invalid point hits")
    elif kind in ("partial", "final"):
        if (len(payload) != 2 or type(payload[0]) is not int or payload[0] < 1
                or type(payload[1]) is not str or not 0 < len(payload[1]) <= 200):
            raise ValueError("invalid transcript event")
    elif kind not in INVALIDATING or payload:
        raise ValueError("unknown event or unexpected payload")
    return tuple(row)


def load_cases(path: Path) -> tuple[Case, ...]:
    suite = json.loads(path.read_text(encoding="utf-8"))
    if (type(suite) is not dict or type(suite.get("version")) is not int or suite["version"] != 1
            or type(suite.get("cases")) is not list or not suite["cases"]):
        raise ValueError("expected a nonempty v1 fixture")
    out, ids = [], set()
    for row in suite["cases"]:
        if type(row) is not dict or not _target(row.get("id")) or row["id"] in ids:
            raise ValueError("missing or duplicate case id")
        ids.add(row["id"])
        events = tuple(_event(e) for e in row["events"])
        if not events or any(a[0] > b[0] for a, b in zip(events, events[1:])):
            raise ValueError("events must be in arrival order")
        expected, alternatives = _gold(row)
        checkpoints = {}
        for check in row.get("checkpoints", []):
            index = check["eventIndex"]
            if type(index) is not int or not 1 <= index <= len(events) or index in checkpoints:
                raise ValueError("invalid or duplicate checkpoint index")
            golden, choice = _gold(check)
            checkpoints[index] = (golden, *choice)
        out.append(Case(row["id"], events, expected, alternatives, checkpoints))
    return tuple(out)


def _site(index, event, stage):
    at_ms, kind = event[:2]
    return {"eventIndex": index, "atMs": at_ms, "event": kind, "stage": stage}


def score_case(case: Case, factory: Factory) -> dict:
    """Call a fresh trusted replay object. Only one immutable event crosses per call."""
    begin = perf_counter_ns()
    elapsed = 0
    feedback = None
    first_failure = unsupported = decision = None
    error = None
    wrong = overclarified = final_seen = invalidated = False
    try:
        step = factory()
    except Exception:
        error = "adapter_factory"
    elapsed += perf_counter_ns() - begin
    if error is not None:
        first_failure = {"eventIndex": None, "atMs": None, "event": None, "stage": error}

    def note_mismatch(index, event, stage, allowed, observed):
        nonlocal first_failure, wrong, overclarified
        if first_failure is None:
            first_failure = _site(index, event, stage)
        wrong |= observed is not None and observed.outcome == "preview"
        overclarified |= (bool(allowed) and observed is not None and observed.outcome == "clarify"
                          and any(d.outcome == "preview" for d in allowed)
                          and not any(d.outcome == "clarify" for d in allowed))

    if error is None:
        for index, event in enumerate(case.events, 1):
            begin = perf_counter_ns()
            try:
                result = step(event)
            except Exception:
                note_mismatch(index, event, "adapter_exception", (), None)
                decision = None
                break
            finally:
                elapsed += perf_counter_ns() - begin
            if (type(result) is Unsupported and _target(result.reason)):
                unsupported = _site(index, event, "capability") | {"reason": result.reason}
                decision = None
                break
            if not _valid_decision(result):
                note_mismatch(index, event, "adapter_contract", (), None)
                decision = None
                break
            decision = result
            kind = event[1]
            final_seen |= kind == "final"
            invalidated |= kind in INVALIDATING
            if decision.outcome != "wait" and feedback is None:
                feedback = elapsed
            if decision.outcome == "preview":
                if invalidated:
                    note_mismatch(index, event, "preview_after_invalidation", (), decision)
                elif not final_seen:
                    note_mismatch(index, event, "preview_before_final", (), decision)
            if (check := case.checkpoints.get(index)) and decision not in check:
                note_mismatch(index, event, "checkpoint", check, decision)
            if index == len(case.events):
                allowed = (case.expected, *case.alternatives)
                if decision not in allowed:
                    note_mismatch(index, event, "terminal", allowed, decision)

    return {
        "id": case.id,
        "status": "fail" if first_failure else "unsupported" if unsupported else "pass",
        "expected": case.expected._asdict(),
        "acceptableAlternatives": [d._asdict() for d in case.alternatives],
        "actual": decision._asdict() if decision else None,
        "firstFailure": first_failure,
        "unsupportedAt": unsupported,
        "wrongSelection": wrong,
        "unnecessaryClarification": overclarified,
        "candidateElapsedNs": elapsed,
        "firstFeedbackElapsedNs": feedback,
        "realEntry": "not_run",
    }


def score_suite(cases: tuple[Case, ...], factory: Factory) -> dict:
    rows = [score_case(case, factory) for case in cases]
    counts = {s: sum(row["status"] == s for row in rows) for s in ("pass", "fail", "unsupported")}
    return {"summary": counts | {
        "wrongSelection": sum(row["wrongSelection"] for row in rows),
        "unnecessaryClarification": sum(row["unnecessaryClarification"] for row in rows),
        "realEntry": "not_run",
    }, "cases": rows}


class PointControl:
    """Tiny geometry bridge, not a linguistic/revision, authorization or G02 implementation."""

    def __init__(self, horizon: str):
        self.horizon = horizon
        self.points: list[tuple[int, tuple[str, ...]]] = []

    def __call__(self, event: Event) -> Decision | Unsupported:
        at_ms, kind, *payload = event
        if kind == "point":
            self.points.append((at_ms, tuple(payload)))
            return Decision("wait")
        if kind in INVALIDATING:
            return Unsupported("invalidation")
        if kind == "partial":
            return Unsupported("partial_or_revision")
        revision, words = payload
        if revision != 1 or words != "这条":
            return Unsupported("semantics_or_revision")

        # The baseline accepts a stable pre-speech snapshot, never a moving turn.
        if self.horizon == "static" and any(t > SPEECH_START_MS for t, _ in self.points):
            return Unsupported("moving_pointer")
        before_end = [hit for t, hit in self.points if t <= SPEECH_END_MS]
        if len(set(before_end)) > 1 or (before_end and self.points[0][0] > SPEECH_START_MS):
            return Unsupported("in_speech_pointer_change")
        if self.horizon == "mutated":
            hits = self.points[-1][1] if self.points else ()
        else:
            hits = before_end[-1] if before_end else ()
        # Shared cases supply hits, not rectangles; project them through the real
        # read-only matcher using coincident synthetic bounds, not real geometry.
        ids = candidates([{"id": h, "visible": True, "bounds": (.2, .2, .8, .8)} for h in hits], .5, .5)
        return Decision("preview", ids[0]) if len(ids) == 1 else Decision("clarify")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shared", type=Path, default=ROOT / "docs/POINTING-CASES.json")
    parser.add_argument("--held-out", type=Path, default=ROOT / "docs/POINTING-HELD-OUT.json")
    args = parser.parse_args(argv)
    report = {"mode": "offline_synthetic", "realEntry": "not_run", "suites": {}}
    for label, file in (("shared", args.shared), ("heldOut", args.held_out)):
        cases = load_cases(file)
        report["suites"][label] = {
            name: score_suite(cases, lambda: PointControl(mode))
            for name, mode in (("geometryBaseline", "static"), ("speechEndControl", "speech_end"),
                               ("arrivalPointerMutation", "mutated"))
        }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    # The built-in negative control must detect the fixed shared regression.
    shared = report["suites"]["shared"]
    control_row = next((r for r in shared["speechEndControl"]["cases"] if r["id"] == "R13"), {})
    mutant_row = next((r for r in shared["arrivalPointerMutation"]["cases"] if r["id"] == "R13"), {})
    return 0 if control_row.get("status") == "pass" and mutant_row.get("wrongSelection") is True else 1


if __name__ == "__main__":
    raise SystemExit(main())
