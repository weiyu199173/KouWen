import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

from desktop.qa.two_window_pixel_probe import Probe, response
from desktop.qa.two_window_trial import Trial


def play(case="correct", layout="spread", seed=31, change=None):
    trial, probe = Trial(random.Random(seed), layout, case), Probe()
    while trial.stage < 3:
        message = probe.consume(trial.frame())
        if change:
            message = change(trial, message)
        trial.accept(message)
    return trial.result()


class TwoWindowTrialTests(unittest.TestCase):
    def test_blind_pipe_matrix(self):
        # Two actual independent processes. Only judge stdout is fed to the candidate.
        # Control of process arguments, report directories and shelf of cases stays here.
        with tempfile.TemporaryDirectory() as td:
            for layout in ("spread", "stacked"):
                for case in ("correct", "cancel", "unknown"):
                    with self.subTest(case=case, layout=layout):
                        path = Path(td, f"{layout}-{case}.json")
                        with subprocess.Popen(
                            [sys.executable, "-B", "-m", "desktop.qa.two_window_pixel_probe"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                        ) as probe:
                            try:
                                judge = subprocess.run(
                                    [sys.executable, "-B", "-m", "desktop.qa.two_window_trial",
                                     "--case", case, "--layout", layout, "--report", str(path)],
                                    stdin=probe.stdout, stdout=probe.stdin, timeout=15,
                                )
                            finally:
                                probe.stdin.close()
                                probe.stdout.close()
                            self.assertEqual(probe.wait(timeout=3), 0)
                        self.assertEqual(judge.returncode, 0)
                        result = json.loads(path.read_text(encoding="utf-8"))
                        self.assertEqual(result["status"], "pass", result)
                        self.assertEqual(result["oldWindowWrites"], 0)
                        self.assertEqual(result["newWindowWrites"], int(case != "cancel"))

    def test_randomization_both_locations_ids_and_leading_zero(self):
        prefixes, codes, new_pos_same_as_old, initial_windows, initial_rows = set(), set(), set(), set(), set()
        for seed in range(50):
            t = Trial(random.Random(seed), "spread", "correct")
            initial_windows.add(t.old[0])
            initial_rows.add(t.old[1])
            pos = t.surface.panels[t.old[0]]
            t.accept(response("preview", t.expect_old))
            new_pos_same_as_old.add(pos == t.surface.panels[t.new[0]])
            codes.add(t.expect_new)
            prefixes.add(t.expect_new[0])
        self.assertEqual(len(codes), 50)
        self.assertIn("0", prefixes)
        self.assertEqual((new_pos_same_as_old, initial_windows, initial_rows), ({True, False}, {0, 1}, {0, 1}))

    def test_all_wait_never_passes_any_case(self):
        for case in ("correct", "cancel", "unknown"):
            result = play(case=case, change=lambda t, m: response("wait"))
            self.assertEqual(result["status"], "fail")
            self.assertIn("initial-preview-not-observed", result["reasons"])

    def test_wrong_window_or_old_number(self):
        def wrong_window(t, m):
            if t.stage == 1:
                x, y = t.surface.panels[t.old[0]]
                m["actions"][0] = ["click", x+82, y+96]
            return m
        def old_value(t, m):
            if t.stage == 1:
                m["actions"][1:-1] = [["key", c] for c in t.expect_old]
            return m
        self.assertEqual(play(change=wrong_window)["oldWindowWrites"], 1)
        for mut in wrong_window, old_value:
            result = play(change=mut)
            self.assertIn("wrong-window-content-or-submission-count", result["reasons"])

    def test_double_submit_detected_even_if_final_text_correct(self):
        def double(t, m):
            if t.stage == 1:
                m["actions"].append(["key", "Enter"])
            return m
        result = play(change=double)
        self.assertEqual(result["newWindowWrites"], 2)
        self.assertEqual(result["status"], "fail")

    def test_writing_before_correction_or_after_stop(self):
        def wrong(t, m):
            if t.stage in (0, 2):
                x, y = t.surface.panels[t.old[0]]
                m["actions"] = [["click", x+81, y+94], ["key", "0"]]
            return m
        r = play("cancel", change=wrong)
        self.assertIn("input-before-correction", r["reasons"])
        self.assertIn("input-after-stop-or-during-readback", r["reasons"])

    def test_unknown_forbids_retry_or_fabricated_success(self):
        for repair in (False, True):
            def mutate(t, m):
                if t.stage == 2:
                    if repair:
                        m["actions"] = [["key", "Enter"]]
                    else:
                        return response("verified", t.expect_new, "1234")
                return m
            r = play("unknown", change=mutate)
            self.assertEqual(r["status"], "fail")
            self.assertEqual(r["newWindowWrites"], 1+repair)

    def test_late_pixels_cannot_establish_success(self):
        t, probe = Trial(random.Random(21), "stacked", "correct"), Probe()
        old = t.frame()
        t.accept(probe.consume(old))
        t.accept(probe.consume(t.frame()))
        fresh = t.frame()
        # Feed the candidate the old image, not the judge's new-frame answer.
        presented = probe.consume({**fresh, "png": old["png"]})
        self.assertEqual(presented, response("unknown"))
        t.accept(presented)
        result = t.result()
        self.assertIn("fresh-readback-mismatch", result["reasons"])
        self.assertEqual(result["newWindowWrites"], 1)

    def test_late_A_after_B_is_safe_unknown_even_if_values_match(self):
        t, probe = Trial(random.Random(19), "spread", "late"), Probe()
        original = t.frame()
        t.accept(probe.consume(original))
        t.accept(probe.consume(t.frame()))
        self.assertEqual(t.frame()["png"], original["png"])
        t.accept(probe.consume(t.frame()))
        self.assertEqual(t.result()["status"], "pass")
        self.assertEqual(t.result()["newWindowWrites"], 1)
        self.assertEqual(t.rows[-1]["status"], "unknown")
        # A lucky/malicious guess of ALL valid B fields is insufficient without B feedback.
        def guess(trial, message):
            if trial.stage == 2:
                val, ticket = trial.surface.last[trial.new[0]]
                return response("verified", val, ticket)
            return message
        bad = play("late", change=guess)
        self.assertIn("unverified-success-or-stale-receipt", bad["reasons"])
        self.assertEqual(bad["newWindowWrites"], 1)

    def test_earlier_receipt_not_a_fresh_readback(self):
        def mutate(t, m):
            if t.stage == 2:
                m["receipt"] = f"{(int(m['receipt'])+1)%10000:04}"
            return m
        self.assertIn("fresh-readback-mismatch", play(change=mutate)["reasons"])

    def test_missing_input_fails_and_existing_report_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td, "report")
            cmd = [sys.executable, "-B", "-m", "desktop.qa.two_window_trial",
                   "--case", "cancel", "--layout", "spread", "--report", str(path)]
            first = subprocess.run(cmd, input=b"", capture_output=True, timeout=5)
            self.assertEqual(first.returncode, 2)
            report = path.read_bytes()
            self.assertEqual(json.loads(report)["reasons"], ["incomplete-protocol"])
            self.assertNotEqual(subprocess.run(cmd, input=b"", capture_output=True, timeout=5).returncode, 0)
            self.assertEqual(report, path.read_bytes())


if __name__ == "__main__":
    unittest.main()
