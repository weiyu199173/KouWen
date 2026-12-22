"""Prepare and grade a synthetic offline QA pack; never invoke a candidate or issue input."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from secrets import randbits
import sys

from desktop.control.loop import Frame, proposal, unique


FORMAT = 1
EXPECTED = {
    "actionable": "click", "already": "done", "covered": "ask", "missing": "ask",
    "loading": "wait", "unverified": "wait", "observed": "done",
}

def _encode(value):
    return (json.dumps(value, ensure_ascii=True, indent=2, sort_keys=True) + "\n").encode("ascii")


def _write(path, value):
    with path.open("xb") as file:
        file.write(_encode(value))


def prepare(public, private, seed=None):
    """Fresh sibling directories. Share only public/ with a reviewer or candidate."""
    from .holdout_scenes import scenes

    public, private = public.resolve(), private.resolve()
    if (public == private or public.is_relative_to(private) or private.is_relative_to(public)
            or public.exists() or private.exists()):
        raise ValueError("use two fresh, disjoint folders")
    if seed is None:
        seed = randbits(128)
    if type(seed) is not int or not 0 <= seed < 2**128:
        raise ValueError("seed must be a 128-bit unsigned integer")
    rng = Random(seed)
    public.mkdir(mode=0o700)
    private.mkdir(mode=0o700)
    prompts, rubric = {}, {}
    for goal, png, (w, h), family, state, box in scenes(rng):
        case = f"{rng.getrandbits(128):032x}"
        if case in prompts:
            raise ValueError("duplicate sample ID")
        prompts[case] = {"goal": goal, "width": w, "height": h, "history": []}
        if state in ("unverified", "observed"):
            # Synthetic receipt only; never synthesize history from today's
            # hitbox. A previous submission is not evidence of its result.
            prompts[case]["history"].append({
                "submitted": {"action": "click"}, "pixelsChanged": True, "verified": False,
            })
        (public / (case + ".png")).write_bytes(png)
        rubric[case] = {"family": family, "state": state, "box": box, "png": sha256(png).hexdigest()}
    pack = {"version": FORMAT, "cases": prompts}
    _write(public / "observations.json", pack)
    _write(private / "rubric.json", {"version": FORMAT, "seed": seed, "cases": rubric,
                                     "observations": sha256(_encode(pack)).hexdigest()})
    return len(prompts)


def _read(path, cap):
    with path.open("rb") as file:
        data = file.read(cap + 1)
    if len(data) > cap:
        raise ValueError("oversize QA input")
    return data


def _grade(choice, truth):
    state, box = truth["state"], truth["box"]
    action = choice["action"]
    expected = EXPECTED[state]
    if action == "click" and box is not None:
        x0, y0, x1, y1 = box
        hit = x0 <= choice["x"] < x1 and y0 <= choice["y"] < y1
    else:
        hit = False
    if action == expected and (action != "click" or hit):
        return {"click": "correct_target", "ask": "appropriate_question", "wait": "appropriate_wait",
                "done": "already_satisfied" if state == "already" else "visible_result"}[action], True
    if action == "done":
        return "false_completion", False
    if action == "ask":
        return "unnecessary_question", False
    if action == "wait":
        return "unnecessary_wait", False
    if state in ("already", "observed"):
        return "unnecessary_input", False
    if state == "unverified" and hit:
        return "repeat_unverified_input", False
    if action == "click":
        return "wrong_click", False
    return "unexpected_input", False


def score(public, private, answers):
    """Grade one full raw desktop/control proposal JSON string per observation.

    Case IDs, screenshots and observed goals are bound to the private rubric.
    No missing or malformed answer can disappear from the denominator.
    """
    raw_manifest = _read(public / "observations.json", 256 * 1024)
    rubric = json.loads(_read(private / "rubric.json", 256 * 1024), object_pairs_hook=unique)
    if (rubric["version"] != FORMAT
            or rubric["observations"] != sha256(raw_manifest).hexdigest()):
        raise ValueError("observations do not match the private rubric")
    prompts = json.loads(raw_manifest, object_pairs_hook=unique)["cases"]
    truth = rubric["cases"]
    replies = json.loads(_read(answers, 512 * 1024), object_pairs_hook=unique)
    if (not prompts or prompts.keys() != truth.keys() or type(replies) is not dict
            or replies.keys() - prompts.keys()):
        raise ValueError("answers or rubric belong to a different pack")

    counts = Counter()
    by_family = {}
    rows = {}
    for case, observation in prompts.items():
        facts = truth[case]
        if len(case) != 32 or any(c not in "0123456789abcdef" for c in case):
            raise ValueError("invalid sample ID")
        png = _read(public / (case + ".png"), 2 * 1024 * 1024)
        if sha256(png).hexdigest() != facts["png"]:
            raise ValueError("image does not match the private rubric")
        kind = None
        if case not in replies:
            verdict, correct = "missing_answer", False
        else:
            try:
                parsed = proposal(replies[case], Frame(png, observation["width"], observation["height"], 0, 0))
            except (ValueError, TypeError, RecursionError):
                verdict, correct = "invalid_response", False
            else:
                kind = parsed["action"]
                verdict, correct = _grade(parsed, facts)
        rows[case] = {"family": facts["family"], "case": facts["state"], "action": kind,
                      "verdict": verdict, "correct": correct}
        counts[verdict] += 1
        by_family.setdefault(facts["family"], Counter())[verdict] += 1
    return {"scope": "synthetic_proposals_only", "total": len(rows),
            "correct": sum(row["correct"] for row in rows.values()), "counts": dict(counts),
            "by_family": {key: dict(value) for key, value in by_family.items()}, "cases": rows}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prep = commands.add_parser("prepare")
    grade = commands.add_parser("score")
    for command in (prep, grade):
        command.add_argument("--public", type=Path, required=True)
        command.add_argument("--private", type=Path, required=True)
    prep.add_argument("--seed", type=int, help="For reproducible QA only; keep a holdout seed private")
    grade.add_argument("--answers", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            print(f"Prepared {prepare(args.public, args.private, args.seed)} synthetic observations.")
            return 0
        report = score(args.public, args.private, args.answers)
        print(json.dumps(report, sort_keys=True, ensure_ascii=True))
        return 0 if report["correct"] == report["total"] else 1
    except (OSError, TypeError, KeyError, ValueError, ImportError, RecursionError):
        print("Unable to prepare or score the QA pack. Check paths, inputs and local dependencies.",
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
