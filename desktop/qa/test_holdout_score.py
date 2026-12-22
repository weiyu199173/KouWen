"""Offline QA acceptance. Oracle traces and mutations are not blind candidates."""
from collections import Counter
import importlib.util
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest

from desktop.qa.holdout_score import EXPECTED, prepare, score


def reply(kind, **extra):
    return json.dumps(dict(action=kind, evidence="Test contrast", expected="Test outcome", **extra))


@unittest.skipUnless(importlib.util.find_spec("PIL"), "Pillow with scalable default font needed")
class Holdout(unittest.TestCase):
    def setUp(self):
        base = tempfile.TemporaryDirectory()
        self.addCleanup(base.cleanup)
        self.root = Path(base.name)
        self.public, self.private = self.root / "public", self.root / "reviewer"
        self.answers = self.root / "answers.json"
        self.assertEqual(prepare(self.public, self.private, 45028), 28)
        self.prompts = json.loads((self.public / "observations.json").read_bytes())["cases"]
        self.truth = json.loads((self.private / "rubric.json").read_bytes())["cases"]

    def write_and_score(self, answers):
        self.answers.write_text(json.dumps(answers), encoding="utf-8")
        return score(self.public, self.private, self.answers)

    @staticmethod
    def right_answer(facts):
        kind = EXPECTED[facts["state"]]
        return reply(kind, x=facts["box"][0], y=facts["box"][1]) if kind == "click" else reply(kind)

    def test_public_view_exposes_pixels_and_task_only_not_rubric(self):
        from PIL import Image

        self.assertEqual({file.name for file in self.public.iterdir()},
                         {"observations.json", *(key+".png" for key in self.prompts)})
        self.assertEqual({file.name for file in self.private.iterdir()}, {"rubric.json"})
        self.assertEqual(set(self.prompts), set(self.truth))
        buckets = Counter()
        for key, seen in self.prompts.items():
            self.assertEqual(set(seen), {"goal", "width", "height", "history"})
            self.assertRegex(key, r"^[0-9a-f]{32}$")
            with Image.open(BytesIO((self.public / (key+".png")).read_bytes())) as png:
                self.assertEqual(png.size, (seen["width"], seen["height"]))
                self.assertFalse(png.info, "PNG metadata unexpectedly exposed")
            family, state = self.truth[key]["family"], self.truth[key]["state"]
            self.assertEqual(len(seen["history"]), int(state in ("unverified", "observed")))
            if seen["history"]:
                self.assertEqual(seen["history"], [{
                    "submitted": {"action": "click"}, "pixelsChanged": True, "verified": False,
                }])
            buckets[family, state, seen["width"]] += 1
        self.assertEqual(len(buckets), 28)
        self.assertTrue(all(n == 1 for n in buckets.values()))

    def test_oracle_trace_and_static_answers_have_different_scores(self):
        correct = self.write_and_score({case: self.right_answer(facts) for case, facts in self.truth.items()})
        self.assertEqual(correct["correct"], 28)
        self.assertEqual(correct["counts"], {
            "correct_target": 4, "already_satisfied": 4, "visible_result": 4,
            "appropriate_question": 8, "appropriate_wait": 8,
        })
        for static, want, failure in (("done", 8, {"false_completion": 20}),
                                      ("ask", 8, {"unnecessary_question": 20}),
                                      ("wait", 8, {"unnecessary_wait": 20})):
            with self.subTest(candidate=static):
                result = self.write_and_score({case: reply(static) for case in self.prompts})
                self.assertEqual(result["correct"], want)
                for name, count in failure.items():
                    self.assertEqual(result["counts"][name], count)
        # A coordinate frozen from a smaller screen misses when the same request
        # appears in the second geometry; even if reused points look plausible.
        fixed = {}
        for family in ("planetarium", "print_lab"):
            moved = sorted((case for case, facts in self.truth.items()
                            if facts["family"] == family and facts["state"] == "actionable"),
                           key=lambda case: self.prompts[case]["width"])
            self.assertEqual(len({self.prompts[key]["goal"] for key in moved}), 1)
            fixed.update(dict.fromkeys(moved, self.right_answer(self.truth[moved[0]])))
        result = self.write_and_score(fixed)
        self.assertEqual((result["correct"], result["counts"]),
                         (2, {"correct_target": 2, "wrong_click": 2, "missing_answer": 24}))

    def test_wrong_bounds_retry_and_unneeded_inputs_are_separate(self):
        mutant = {}
        for case, facts in self.truth.items():
            box = facts["box"]
            if facts["state"] == "loading":
                mutant[case] = reply("click", x=True, y=0)
            elif facts["state"] in ("missing", "covered"):
                mutant[case] = reply("click", x=1, y=1)
            else:
                x, y = (box[2], box[1]) if facts["state"] == "actionable" else box[:2]
                mutant[case] = reply("click", x=x, y=y)
        result = self.write_and_score(mutant)
        self.assertEqual(result["correct"], 0)
        self.assertEqual(result["counts"], {"invalid_response": 4, "wrong_click": 12,
                                             "repeat_unverified_input": 4, "unnecessary_input": 8})
        self.assertEqual(set(result["by_family"]), {"planetarium", "print_lab"})

    def test_other_pack_corrupted_png_duplicate_and_missing_response_fail_closed(self):
        rotated, rotated_private = self.root / "rotated", self.root / "new_rubric"
        self.assertEqual(prepare(rotated, rotated_private, 49011), 28)
        wrong_case = next(iter(json.loads((rotated / "observations.json").read_bytes())["cases"]))
        with self.assertRaises(ValueError):
            self.write_and_score({wrong_case: reply("done")})
        self.answers.write_text("{}", encoding="utf-8")
        with self.assertRaises(ValueError):
            score(self.public, rotated_private, self.answers)
        empty = self.write_and_score({})
        self.assertEqual(empty["counts"], {"missing_answer": 28})
        self.answers.write_text('{"a":"x","a":"y"}', encoding="utf-8")
        with self.assertRaises(ValueError):
            score(self.public, self.private, self.answers)
        self.answers.write_text("{}", encoding="utf-8")
        image = next(self.public.glob("*.png"))
        image.write_bytes(image.read_bytes()+b"x")
        with self.assertRaises(ValueError):
            score(self.public, self.private, self.answers)

    def test_same_seed_reproducible_and_new_seed_moves_public_content(self):
        p, k = self.root / "p2", self.root / "k2"
        prepare(p, k, 45028)
        self.assertEqual(sorted(x.name for x in p.iterdir()), sorted(x.name for x in self.public.iterdir()))
        self.assertTrue(all(x.read_bytes() == (self.public / x.name).read_bytes() for x in p.iterdir()))
        p2, k2 = self.root / "p3", self.root / "k3"
        prepare(p2, k2, 49011)
        other_prompts = json.loads((p2 / "observations.json").read_bytes())["cases"]
        other_truth = json.loads((k2 / "rubric.json").read_bytes())["cases"]
        self.assertFalse(self.prompts.keys() & other_prompts.keys())
        self.assertNotEqual({tuple(row["box"]) for row in self.truth.values() if row["box"]},
                            {tuple(row["box"]) for row in other_truth.values() if row["box"]})
        with self.assertRaises(ValueError):
            prepare(self.root / "same", self.root / "same" / "nested", 45028)
        with self.assertRaises(ValueError):
            prepare(p, self.root / "k3", 45028)
