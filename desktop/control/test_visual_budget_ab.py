"""Integrity/stage attribution checks for the offline visual budget experiment."""
from importlib.util import find_spec
import sys
import unittest

from desktop.qa.visual_budget_ab import compare_exact_pixels, one_round, reply_fixture, synthetic_pixels


@unittest.skipUnless(sys.platform == "linux" and find_spec("PIL"), "Linux waiter and Pillow")
class VisualBudgetTests(unittest.TestCase):
    def setUp(self):
        self.size = (161, 93)
        self.pixels = synthetic_pixels(*self.size, detailed=True)
        self.reply = reply_fixture(48000)

    def test_existing_path_measures_each_phase_without_input(self):
        status, phases, found = one_round(self.size, self.pixels, .001, self.reply)
        self.assertEqual(status, "limit")
        self.assertEqual((found["captures"], found["requests"], found["proposals"]), (1, 1, 1))
        self.assertGreater(found["request_bytes"], found["png_bytes"])
        self.assertEqual(set(phases), {"capture_png", "request_assembly", "fixture_wait",
                                       "reply_envelope", "proposal_parse", "waiter_total", "step_total"})

    def test_retirement_has_no_retry_or_proposal(self):
        for retire, expected, counts in (("before_capture", "stopped", (0, 0, 0)),
                                         ("before_request", "stale", (1, 0, 0)),
                                         ("after_reply", "stale", (1, 1, 0))):
            with self.subTest(retire=retire):
                status, phases, found = one_round(self.size, self.pixels, 0., self.reply, retire=retire)
                self.assertEqual(status, expected)
                self.assertEqual(tuple(found[k] for k in ("captures", "requests", "proposals")), counts)
                self.assertNotIn("proposal_parse", phases)
                self.assertEqual("reply_envelope" in phases, retire == "after_reply")

    def test_fast_png_is_lossless_on_each_fixture(self):
        for detailed in (False, True):
            with self.subTest(detailed=detailed):
                pixels = synthetic_pixels(*self.size, detailed=detailed)
                compare_exact_pixels(self.size, pixels)
