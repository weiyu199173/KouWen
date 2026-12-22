"""Synthetic replay/measurement; only the scorer gets expected labels."""
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from desktop.grounding.order_turn import Evidence, OrderTurn, Speech, Step, View

HERE = Path(__file__).resolve()
MAIN_CASES = HERE.parents[2] / "docs" / "POINTING-CASES.json"
HELDOUT = HERE.with_name("order-turn-heldout.json")


def load(path):
    raw = path.read_bytes()
    return json.loads(raw)["cases"], sha256(raw).hexdigest()


def common_events(rows):
    """Bind explicit fixture provenance; do not generalize the 100–400ms span."""
    result = [[0, "context", "qa", 1, True], [100, "begin", "qa", 1, 1]]
    candidates, points, point_seq, epoch = set(), (), 0, 1
    for at, kind, *args in rows:
        if kind == "point":
            points = args
            if at <= 400:
                candidates.update(args)
                point_seq += 1
        elif kind in {"reorder", "revoke", "switch_window"}:
            epoch += 1
            result.append([at, "context", "qa", epoch, False])
        else:
            rev, words = args
            # A third-party decoder does not get to pick the active epoch.
            event = ["qa", 1, 1, rev, kind == "final", words]
            result.append([at, "offer", *event, ["qa", 1, 1, rev, point_seq or 1,
                                                sorted(candidates)], points])
    return result


class LastArrival:
    """Toy baseline: last pointer + last text; deliberately no ordering latch.

    This is not existing product code. Main has no speech resolver to score.
    """
    def __init__(self, _session):
        self.view = View("invalid", "baseline_no_context")

    def context(self, *_args, available):
        self.view = View("wait" if available else "invalid", "baseline_context")
        return Step(True, "baseline", self.view)

    def begin(self, *_args):
        self.view = View("wait", "baseline_begin")
        return Step(True, "baseline", self.view)

    def offer(self, item, evidence=None, current=None):
        candidates = current if current is not None else (evidence.ids if evidence else ())
        if any(word in item.text for word in ("算了", "不用了", "取消", "当我没说", "不选了")):
            self.view = View("cancel", "baseline_substring")
        elif any(word in item.text for word in ("这条", "这个", "那条", "那个", "这笔", "那笔")) and candidates:
            self.view = View("preview", "baseline_latest_point", candidates[-1])
        else:
            self.view = View("clarify", "baseline_unknown")
        return Step(True, "baseline", self.view)


class NoTerminalLatch(OrderTurn):
    """Failure control. Keep grammar/binding but allow a late final to reopen."""
    def offer(self, item, evidence=None):
        if item.final and self.closed and self._same_scope(item.session, item.epoch):
            self.closed, self.revision = False, 0
        return super().offer(item, evidence)


def replay(rows, runner):
    # No oracle values are visible here. The trailing current pointer on shared
    # offers is only for the baseline; the reducer uses the sentence evidence.
    gate = runner("qa")
    trail = []
    for at, kind, *fields in rows:
        if kind == "context":
            step = gate.context(*fields[:2], available=fields[2])
        elif kind == "begin":
            step = gate.begin(*fields)
        elif kind == "offer":
            item = Speech(*fields[:6])
            ev = fields[6]
            block = Evidence(*ev[:5], tuple(ev[5])) if ev else None
            step = gate.offer(item, block, fields[7] if len(fields) > 7 else None) if runner is LastArrival else gate.offer(item, block)
        else:
            raise ValueError("unknown synthetic event")
        stamps = {}
        if kind == "offer":
            stamps = dict(epoch=item.epoch, utterance=item.utterance, revision=item.revision, final=item.final)
        trail.append(dict(ms=at, event=kind, disposition=step.disposition, **stamps, **asdict(step.view)))
    return trail


def assess(case, trail, dataset):
    expected = case["expected"]
    allowed = [expected, *case.get("acceptableAlternatives", [])]
    checkpoints = dict(case.get("checkpoints", {}))
    if dataset == "shared" and case["id"] == "R07":
        checkpoints.update({"2": "wait", "3": "cancel", "4": "cancel"})
    bad_points = [int(index) for index, outcome in checkpoints.items()
                  if trail[int(index)]["outcome"] != outcome]
    actual = {field: trail[-1][field] for field in ("outcome", "target")}
    fail_step = min(bad_points) if bad_points else (len(trail) - 1 if actual not in allowed else None)
    false_preview = actual["outcome"] == "preview" and actual not in allowed
    cancel_replays, cancelled = 0, False
    for event in trail:
        if event["event"] in {"begin", "context"} and event["outcome"] != "cancel":
            cancelled = False
        if event["outcome"] == "cancel":
            cancelled = True
        if cancelled and event["outcome"] == "preview":
            cancel_replays += 1
    cancel_at = next((t["ms"] for t in trail if t["outcome"] == "cancel"), None)
    premature_previews = sum(
        row["event"] == "offer" and row["outcome"] == "preview"
        and fields[1] == "offer" and fields[6] is False
        for row, fields in zip(trail, common_events(case["events"]) if dataset == "shared" else case["events"])
    )
    return dict(id=case["id"], expected=expected, actual=actual,
                ok=fail_step is None,
                first_mismatch=trail[fail_step] if fail_step is not None else None,
                false_preview=false_preview, cancel_replays=cancel_replays,
                premature_previews=premature_previews, first_cancel_arrival_ms=cancel_at)


def run(dataset_paths=(MAIN_CASES, HELDOUT), repeat=60):
    rows = {}
    for dataset, path in zip(("shared", "heldout"), dataset_paths):
        cases, digest = load(path)
        for runner in (LastArrival, OrderTurn, NoTerminalLatch):
            record = rows[(dataset, runner.__name__)] = []
            for case in cases:
                events = common_events(case["events"]) if dataset == "shared" else case["events"]
                trail = replay(events, runner)
                result = assess(case, trail, dataset)
                timings = []
                for _ in range(repeat):
                    start = perf_counter_ns()
                    replay(events, runner)
                    timings.append(perf_counter_ns() - start)
                # Oracle event indices are measurement labels, not read by replay().
                cancel_index = {"shared": {"R03": 2, "R07": 3},
                                "heldout": {"H02": 3, "H10": 4, "H14": 2}}[dataset].get(case["id"])
                on_or_after = trail[cancel_index:] if cancel_index is not None else []
                feedback = next((row["ms"] for row in on_or_after if row["outcome"] == "cancel"), None)
                synthetic_delay = feedback - trail[cancel_index]["ms"] if feedback is not None else None
                item = dict(type="case", dataset=dataset, dataset_sha256=digest,
                            runner=runner.__name__, timing_replays=repeat,
                            median_replay_us=round(median(timings)/1_000, 2),
                            synthetic_cancel_feedback_delay_ms=synthetic_delay,
                            **result, trail=trail)
                record.append(item)
    return rows


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeat", type=int, default=60)
    args = parser.parse_args()
    if not 1 <= args.repeat <= 1000:
        parser.error("repeat must be 1–1000")
    data = run(repeat=args.repeat)
    for (dataset, runner), cases in data.items():
        for case in cases:
            print(json.dumps(case, ensure_ascii=False))
        print(json.dumps({"type": "summary", "dataset": dataset, "runner": runner,
                          "passed": sum(case["ok"] for case in cases), "total": len(cases),
                          "false_preview": sum(case["false_preview"] for case in cases),
                          "premature_previews": sum(case["premature_previews"] for case in cases),
                          "cancel_replays": sum(case["cancel_replays"] for case in cases)},
                         ensure_ascii=False))


if __name__ == "__main__":
    main()
