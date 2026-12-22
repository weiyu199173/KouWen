"""Compare a fixed OrderTurn experiment on labelled fictional traces (no I/O beyond files and stdout)."""
import argparse
from hashlib import sha1
import json
from pathlib import Path

from desktop.grounding.order_turn import OrderTurn
from desktop.grounding.order_turn_replay import HELDOUT, MAIN_CASES, common_events, load, replay

PROSPECTIVE = Path(__file__).with_name("order-turn-cancel-prospective.json")
INDEPENDENT_BLOB = "ba2da5ec4d143a2a32a4b9cc5da365ec6bf44665"


def adapt(case, kind):
    if kind in {"shared", "independent-65"}:
        rows = common_events(case["events"])
    else:
        rows = case["events"]
    if kind == "shared" and case["id"] == "R07":
        assert case["events"][2][1] == "final"
        labels = [(2, {"outcome":"wait","target":None}), (3, {"outcome":"cancel","target":None}),
                  (4, {"outcome":"cancel","target":None})]
    elif kind == "independent-65":
        # External fixture uses one-based raw event positions, including
        # pointer moves. The common projector emits no row for a point.
        def index_in_projection(i):
            if type(i) is not int or not 1 <= i <= len(case["events"]):
                raise ValueError("invalid supplied checkpoint")
            return 1 + sum(row[1] != "point" for row in case["events"][:i])
        labels = [
            (index_in_projection(a["eventIndex"]), a["expected"])
            for a in case.get("checkpoints", [])
        ]
    else:
        labels = [(int(i), {"outcome": outcome, "target": None})
                  for i, outcome in case.get("checkpoints", {}).items()]
    for i, label in labels:
        if not 0 <= i < len(rows):
            raise ValueError("checkpoint not represented by this projection")
    return rows, labels


def audited_snapshot(stage):
    return {key: stage[key] for key in ("outcome", "target")}


def compare_case(case, kind):
    rows, labels = adapt(case, kind)
    trace = replay(rows, OrderTurn)
    actual = audited_snapshot(trace[-1])
    permitted = [case["expected"], *case.get("acceptableAlternatives", [])]
    disagreements = []
    for i, label in labels:
        # #67's old held-out checkpoints label only outcome, not an ID.
        scope = ["outcome"] if kind in {"heldout-67","prospective"} and label["outcome"] == "preview" else ["outcome","target"]
        if any(trace[i][key] != label[key] for key in scope):
            disagreements.append(dict(index=i, expected=label, actual=trace[i]))
    if actual not in permitted:
        disagreements.append(dict(index=len(trace)-1, expected=case["expected"], actual=trace[-1]))
    disagreement = min(disagreements, key=lambda row: row["index"]) if disagreements else None

    # A new begin/context may start a fresh decision. Repeated or foreign
    # offers may not restore a preview after an accepted cancel in this turn.
    canceled = revivals = unexpected_cancel = 0
    accepted_cancels = []
    for i, step in enumerate(trace):
        if step["disposition"] == "applied" and step["event"] in {"begin", "context"}:
            canceled = 0
        if step["event"] == "offer" and step["outcome"] == "cancel" and step["disposition"] == "applied":
            canceled = 1
            accepted_cancels.append(step["ms"])
            if not any(index == i and label["outcome"] == "cancel" for index, label in labels) and case["expected"]["outcome"] != "cancel":
                unexpected_cancel += 1
        elif canceled and step["outcome"] == "preview":
            revivals += 1
    return {
        "id":case["id"], "passed":not disagreements, "expected":case["expected"],
        "actual":actual, "first_mismatch":disagreement, "revivals":revivals,
        "accepted_cancel_arrivals_ms":accepted_cancels, "unexpected_cancel":unexpected_cancel,
        "trace":trace,
    }


def audit(independent):
    raw = independent.read_bytes()
    if sha1(("blob %d\0" % len(raw)).encode() + raw).hexdigest() != INDEPENDENT_BLOB:
        raise ValueError("independent suite does not match pinned Draft #65")
    specs = (("shared", MAIN_CASES), ("heldout-67", HELDOUT), ("independent-65", independent),
             ("prospective", PROSPECTIVE))
    result = {}
    for kind, path in specs:
        cases, sha = load(path)
        result[kind] = (sha, [compare_case(case, kind) for case in cases])
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--independent", type=Path, required=True,
                   help="exact fictional POINTING-HELD-OUT.json from pinned Draft #65")
    args = p.parse_args()
    for dataset, (digest, cases) in audit(args.independent).items():
        for case in cases:
            print(json.dumps(dict(type="case", dataset=dataset, sha256=digest, **case), ensure_ascii=False))
        print(json.dumps(dict(type="summary", dataset=dataset, sha256=digest,
                              passed=sum(case["passed"] for case in cases), total=len(cases),
                              revivals=sum(case["revivals"] for case in cases),
                              unexpected_cancel=sum(case["unexpected_cancel"] for case in cases))))


if __name__ == "__main__":
    main()
