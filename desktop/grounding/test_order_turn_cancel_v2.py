"""Review only the anchored cancel grammar and unchanged revision gate."""
import unittest

from desktop.grounding.order_turn_v2_replay import PROSPECTIVE, compare_case, load


class AnchoredCancel(unittest.TestCase):
    def test_frozen_cases_include_polite_cancellation(self):
        cases, _ = load(PROSPECTIVE)
        self.assertEqual(len(cases), 13)
        failed = []
        for case in cases:
            with self.subTest(case=case["id"]):
                result = compare_case(case, "prospective")
                if not result["passed"]:
                    failed.append((case["id"], result["actual"]["outcome"]))
                self.assertEqual(result["revivals"], 0)
                self.assertEqual(result["unexpected_cancel"], 0)
        self.assertEqual(failed, [])


if __name__ == "__main__":
    unittest.main()
