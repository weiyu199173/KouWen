import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from desktop.qa.pointing_replay import (
    ROOT, Decision, PointControl, Unsupported, load_cases, score_case, score_suite,
)


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shared = load_cases(ROOT / "docs/POINTING-CASES.json")
        cls.held = load_cases(ROOT / "docs/POINTING-HELD-OUT.json")

    def test_shared_and_held_out_are_scored_separately_with_fresh_event_consumers(self):
        seen = []

        def new():
            events = []
            seen.append(events)

            def consume(event):
                self.assertIs(type(event), tuple)
                events.append(event)
                return Decision("wait")
            return consume

        score_suite(self.shared, new)
        self.assertEqual(len(self.shared), 14)
        self.assertEqual(len(self.held), 8)
        self.assertTrue(set(c.id for c in self.shared).isdisjoint(c.id for c in self.held))
        self.assertEqual([tuple(a) for a in seen], [c.events for c in self.shared])

    def test_baseline_unsupported_is_not_an_error_or_a_pass(self):
        baseline = score_suite(self.shared, lambda: PointControl("static"))
        self.assertEqual(baseline["summary"], {
            "pass": 4, "fail": 0, "unsupported": 10, "wrongSelection": 0,
            "unnecessaryClarification": 0, "realEntry": "not_run",
        })
        row = baseline["cases"][12]  # R13, pointer moved after speech
        self.assertIsNone(row["actual"])
        self.assertIsNone(row["firstFailure"])
        self.assertEqual(row["unsupportedAt"]["stage"], "capability")

    def test_decode_time_mutation_fails_both_post_speech_cases(self):
        for case_id, original, wrong, cases in (
            ("R13", "A-017", "B-025", self.shared),
            ("H05", "ZZ-2F", "QX-9T", self.held),
        ):
            case = next(c for c in cases if c.id == case_id)
            with self.subTest(case=case_id):
                good = score_case(case, lambda: PointControl("speech_end"))
                bad = score_case(case, lambda: PointControl("mutated"))
                self.assertEqual((good["status"], good["actual"]["target"]), ("pass", original))
                self.assertEqual((bad["status"], bad["actual"]["target"]), ("fail", wrong))
                self.assertTrue(bad["wrongSelection"])
                self.assertIsNone(bad["unsupportedAt"])
                self.assertEqual(bad["firstFailure"], {
                    "eventIndex": 3, "atMs": case.events[-1][0], "event": "final", "stage": "terminal",
                })

    def test_neutral_correct_clarification_is_not_excessive(self):
        clarify = lambda: lambda event: Decision("clarify")
        borderline = score_case(self.shared[12], clarify)
        obvious = score_case(self.shared[0], clarify)
        self.assertEqual(borderline["status"], "pass")
        self.assertFalse(borderline["unnecessaryClarification"])
        self.assertTrue(obvious["unnecessaryClarification"])
        self.assertEqual(obvious["firstFailure"]["atMs"], 500)

    def test_false_early_preview_is_not_hidden_by_later_cancel_or_unsupported(self):
        case = self.shared[6]  # positive partial, cancellation, then stale old final
        for tail in (Decision("cancel"), Unsupported("revision")):
            sequence = iter((Decision("wait"), Decision("preview", "A-017"), Decision("cancel"), tail))
            row = score_case(case, lambda: lambda event: next(sequence))
            self.assertEqual(row["status"], "fail")
            self.assertEqual(row["firstFailure"], {
                "eventIndex": 2, "atMs": 200, "event": "partial", "stage": "preview_before_final",
            })
            self.assertTrue(row["wrongSelection"])

    def test_first_checkpoint_mismatch_is_retained_even_when_terminal_recovers(self):
        case = next(c for c in self.held if c.id == "H03")
        sequence = iter((Decision("wait"), Decision("wait"), Decision("wait"), Decision("cancel")))
        row = score_case(case, lambda: lambda event: next(sequence))
        self.assertEqual(row["actual"], {"outcome": "cancel", "target": None})
        self.assertEqual(row["firstFailure"], {
            "eventIndex": 3, "atMs": 530, "event": "final", "stage": "checkpoint",
        })

    def test_invalidation_must_clear_preview_before_late_final(self):
        case = next(c for c in self.held if c.id == "H06")
        sequence = iter((Decision("wait"), Decision("preview", "ZZ-2F"), Decision("preview", "ZZ-2F"),
                         Decision("invalid")))
        row = score_case(case, lambda: lambda event: next(sequence))
        self.assertEqual(row["firstFailure"]["event"], "revoke")
        self.assertEqual(row["firstFailure"]["stage"], "preview_after_invalidation")
        self.assertEqual(row["actual"]["outcome"], "invalid")
        self.assertTrue(row["wrongSelection"])

    def test_error_and_malformed_result_do_not_turn_into_unsupported(self):
        def broken(event):
            raise OSError("must not leak")

        for adapter, stage in ((broken, "adapter_exception"),
                               (lambda event: Decision("click", "A-017"), "adapter_contract")):
            row = score_case(self.shared[0], lambda: adapter)
            self.assertEqual(row["status"], "fail")
            self.assertEqual(row["firstFailure"]["eventIndex"], 1)
            self.assertEqual(row["firstFailure"]["stage"], stage)
            self.assertNotIn("must not leak", json.dumps(row))
            self.assertGreaterEqual(row["candidateElapsedNs"], 0)
            self.assertIsNone(row["firstFeedbackElapsedNs"])

    def test_loader_retains_equal_time_arrival_order_and_rejects_inversions(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "pointing.json"
            ok = {"id": "LAB", "events": [[500, "final", 2, "算了"], [500, "final", 1, "这条"]],
                  "expected": {"outcome": "cancel", "target": None}}
            path.write_text(json.dumps({"version": 1, "cases": [ok]}), encoding="utf-8")
            self.assertEqual(tuple(e[2] for e in load_cases(path)[0].events), (2, 1))
            ok["events"][-1][0] = 499
            path.write_text(json.dumps({"version": 1, "cases": [ok]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "arrival order"):
                load_cases(path)


if __name__ == "__main__":
    unittest.main()
