"""Synthetic timestamps and fake IDs only. No OS access or external packages."""
from dataclasses import replace
import unittest
from perception_contract import Mark, Perception, Surface


def at(n):
    return Mark("host-monotonic", n)


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.s = Surface(20, 9, 71, 0, 900, 600, 1800, 1200)
        self.p = Perception(surface=self.s, revision=3, start=at(100), capacity=4, horizon_ns=80)
        self.e = self.p.capture_epoch

    def add(self, kind, ref, observed, received, **kw):
        return self.p.observe(kw.get("epoch", self.e), surface=kw.get("surface", self.s),
                              kind=kind, ref=ref, observed=observed, now=received)

    def view(self, a, b, n):
        return self.p.select(self.e, speech_start=at(a), speech_end=at(b), now=at(n))

    def test_speech_window_sorted_by_capture_not_delivery(self):
        self.assertTrue(self.add("frame", 1, at(102), at(120)))
        self.assertTrue(self.add("pointer", 1, at(101), at(121)))
        self.assertTrue(self.add("frame", 2, at(130), at(131)))
        view = self.view(101, 122, 140)
        self.assertEqual([s.kind for s in view.during], ["pointer", "frame"])
        self.assertEqual(view.latest_frame.ref, 2)

    def test_no_current_or_no_speech_frame_means_unknown(self):
        self.assertTrue(self.add("frame", 1, at(102), at(105)))
        self.assertIsNone(self.view(101, 104, 110))
        self.assertTrue(self.add("frame", 2, at(130), at(131)))
        self.assertIsNone(self.view(110, 120, 135))

    def test_unmapped_adc_wall_clock_future_or_missing_not_arrival_replaced(self):
        for bad in [None, Mark("adc", 105), Mark("wall", 105), at(True), at(-1), at(112)]:
            self.assertFalse(self.add("frame", 1, bad, at(110)), bad)

    def test_wrong_epoch_does_not_mutate_another_task(self):
        other = Perception(surface=self.s, revision=3, start=at(100))
        self.assertFalse(self.add("frame", 1, at(101), at(102),
                                  epoch=other.capture_epoch, surface=replace(self.s, window=30)))
        self.assertTrue(self.add("frame", 1, at(101), at(102)))
        self.assertFalse(self.p.playback_current(other.playback_epoch))

    def test_revision_invalidates_both_and_purges_history(self):
        old_play = self.p.playback_epoch
        self.assertTrue(self.add("frame", 1, at(105), at(106)))
        self.assertTrue(self.p.revise(self.e, revision=4, surface=self.s, now=at(110)))
        self.assertFalse(self.p.playback_current(old_play))
        self.assertFalse(self.add("frame", 2, at(113), at(114)))
        self.e = self.p.capture_epoch
        self.assertFalse(self.add("frame", 1, at(109), at(115)))
        self.assertIsNone(self.view(110, 115, 116))

    def test_barge_in_discards_late_tts_not_visual_scope(self):
        old = self.p.playback_epoch
        self.assertTrue(self.p.interrupt_playback(old))
        self.assertFalse(self.p.playback_current(old))
        self.assertFalse(self.p.interrupt_playback(old))
        self.assertTrue(self.p.playback_current(self.p.playback_epoch))
        self.assertTrue(self.add("frame", 1, at(102), at(105)))

    def test_missing_or_changed_witness_closes_even_if_old_surface_returns(self):
        for different in (None, replace(self.s, generation=0), replace(self.s, owner=10),
                          replace(self.s, window=21), replace(self.s, display=1),
                          replace(self.s, logical_w=901), replace(self.s, pixel_w=1801)):
            with self.subTest(different=different):
                p = Perception(surface=self.s, revision=3, start=at(100))
                epoch, play = p.capture_epoch, p.playback_epoch
                self.assertFalse(p.observe(epoch, surface=different, kind="frame", ref=1,
                                           observed=at(102), now=at(103)))
                self.assertIsNone(p.capture_epoch)
                self.assertFalse(p.playback_current(play))
                self.assertFalse(p.observe(epoch, surface=self.s, kind="frame", ref=2,
                                           observed=at(104), now=at(105)))

    def test_retained_interval_cannot_claim_missing_prefix(self):
        for i in range(1, 6):
            self.assertTrue(self.add("frame", i, at(100+i), at(100+i)))
        self.assertIsNone(self.view(101, 104, 107))
        self.assertIsNotNone(self.view(102, 104, 107))

    def test_ref_regression_timestamp_regression_and_late_observation(self):
        self.assertTrue(self.add("frame", 2, at(115), at(119)))
        self.assertFalse(self.add("frame", 1, at(118), at(120)))
        self.assertFalse(self.add("frame", 3, at(114), at(121)))
        self.assertFalse(self.add("pointer", 1, at(117), at(118)))
        self.assertFalse(self.add("frame", 3, at(116), at(250)))
        self.assertIsNone(self.view(114, 115, 251))

    def test_revoke_permanent_even_with_none_token(self):
        play = self.p.playback_epoch
        self.p.close()
        self.p.close()
        self.assertFalse(self.p.playback_current(play))
        self.assertFalse(self.p.playback_current(None))
        self.assertFalse(self.p.revise(self.e, revision=4, surface=self.s, now=at(110)))
        self.assertFalse(self.p.interrupt_playback(None))

    def test_end_boundary_is_not_a_separate_current_frame(self):
        self.assertTrue(self.add("frame", 1, at(110), at(112)))
        self.assertIsNone(self.view(105, 110, 115))
        self.assertTrue(self.add("frame", 2, at(116), at(117)))
        self.assertIsNotNone(self.view(105, 110, 118))

    def test_previously_selected_view_has_a_final_use_fence(self):
        self.assertTrue(self.add("frame", 1, at(110), at(112)))
        self.assertTrue(self.add("frame", 2, at(120), at(122)))
        old = self.view(105, 115, 125)
        self.assertTrue(self.p.still_current(self.e, old, now=at(126)))
        self.assertTrue(self.add("frame", 3, at(128), at(130)))
        self.assertFalse(self.p.still_current(self.e, old, now=at(131)))
        new = self.view(105, 115, 134)
        self.assertFalse(self.p.still_current(object(), new, now=at(135)))
        self.p.close()
        self.assertFalse(self.p.still_current(self.e, new, now=at(136)))

    def test_capacity_bounds_invalid_revision_and_surface(self):
        with self.assertRaises(ValueError):
            Perception(surface=self.s, revision=0, start=at(100))
        with self.assertRaises(ValueError):
            Perception(surface=self.s, revision=1, start=at(100), capacity=257)
        with self.assertRaises(ValueError):
            Perception(surface=replace(self.s, window=True), revision=1, start=at(100))
        self.assertFalse(self.p.revise(self.e, revision=5, surface=self.s, now=at(101)))


if __name__ == "__main__":
    unittest.main()
