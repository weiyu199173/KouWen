"""No real frame, input, provider or native service; pure Stage9 candidate."""
import dataclasses
import unittest

from computer_engine.runtime.frame_contract import (
    CapturePacing, CaptureTicket, FrameEpoch, FrameIdentity, FrameMailbox,
    FrameMapping, LatestOnlySlot, resize_advice,
)


EPOCH = FrameEpoch(1, 2, "scope1", "source1", "clock1")
MAP = FrameMapping("display1", 1, 1920, 1080, 960, 540,
                   (-960.0, 20.0, 960.0, 540.0))
NS = 1_000_000_000


def frame(seq, t=None, mapping=MAP, *, epoch=EPOCH, digest=None):
    return FrameIdentity(epoch.owner_generation, epoch.capture_epoch, epoch.scope_ref,
                         epoch.source_ref, epoch.clock_ref, seq, seq * NS if t is None else t,
                         mapping, digest or f"{seq:064x}")


def add(mail, f):
    return mail.publish(f, received_ns=f.captured_ns + 10,
                        now_clock_ref=mail.epoch.clock_ref)


def check(mail, f, now=None, witness=lambda old, latest: True, *, age=2 * NS, proposal_age=None,
          clock="clock1"):
    return mail.validate_for_proposal(f, now_ns=f.captured_ns + 10 if now is None else now,
               now_clock_ref=clock, max_age_ns=age, target_current=witness,
               max_proposal_age_ns=proposal_age)


class FrameContractTests(unittest.TestCase):
    def test_immutable_exact_identity_and_mapping(self):
        f = frame(1)
        with self.assertRaises(dataclasses.FrozenInstanceError):
            f.frame_seq = 2
        self.assertEqual(MAP.to_region(0, 0), (-959.5, 20.5))
        self.assertEqual(MAP.to_region(959, 539), (-0.5, 559.5))
        for bad in ((960, 0), (0, 540), (-1, 0), (True, 0), (1.5, 0)):
            with self.assertRaises(ValueError):
                MAP.to_region(*bad)

    def test_invalid_geometry_digest_and_sequence(self):
        for bad in ({"region": (0, 0, 1, float("nan"))}, {"region": (0, 0, 0, 10)},
                    {"source_width": True}, {"frame_height": 1081},
                    {"frame_height": 1}, {"region": (10**500, 0, 1, 1)}):
            with self.subTest(bad=tuple(bad)), self.assertRaises(ValueError):
                dataclasses.replace(MAP, **bad)
        with self.assertRaises(ValueError):
            frame(0)
        with self.assertRaises(ValueError):
            frame(1, digest="not-a-digest")

    def test_one_latest_and_owner_witness_even_same_frame(self):
        m = FrameMailbox(EPOCH)
        f = frame(1)
        self.assertTrue(add(m, f))
        self.assertEqual(m.latest, f)
        self.assertEqual(check(m, f, witness=None).reason, "owner_witness_missing")
        self.assertEqual(check(m, f, witness=lambda *_: 1).reason, "target_unverified")
        self.assertTrue(check(m, f).ok)

    def test_late_proposal_on_fresh_frame_needs_actual_target_recheck(self):
        m = FrameMailbox(EPOCH)
        f1, f2 = frame(1), frame(2)
        add(m, f1)
        add(m, f2)
        seen = []
        def witness(old, latest):
            seen.append((old.frame_seq, latest.frame_seq))
            return False
        self.assertEqual(check(m, f1, now=2 * NS + 10, witness=witness).reason, "target_unverified")
        self.assertEqual(seen, [(1, 2)])
        self.assertTrue(check(m, f1, now=2 * NS + 10).ok)

    def test_unchanged_digest_does_not_bypass_witness(self):
        m = FrameMailbox(EPOCH)
        f1 = frame(1)
        f2 = frame(2, digest=f1.content_sha256)
        add(m, f1)
        add(m, f2)
        self.assertFalse(check(m, f1, now=2 * NS + 10, witness=lambda *_: False).ok)

    def test_capture_age_not_receipt_time_and_explicit_proposal_limit(self):
        m = FrameMailbox(EPOCH)
        f1 = frame(1)
        self.assertTrue(m.publish(f1, received_ns=4 * NS, now_clock_ref="clock1"))
        self.assertEqual(check(m, f1, now=4 * NS).reason, "latest_expired")
        f2 = frame(5)
        add(m, f2)
        self.assertEqual(check(m, f1, now=5 * NS + 10, age=2*NS,
                               proposal_age=3*NS).reason, "proposal_expired")
        self.assertTrue(check(m, f1, now=5*NS+10, age=2*NS, proposal_age=5*NS).ok)

    def test_clock_domain_and_future_capture(self):
        m = FrameMailbox(EPOCH)
        f = frame(1)
        self.assertFalse(m.publish(f, received_ns=NS-1, now_clock_ref="clock1"))
        self.assertFalse(m.publish(f, received_ns=NS+1, now_clock_ref="clock2"))
        self.assertTrue(add(m, f))
        self.assertEqual(check(m, f, clock="clock2").reason, "clock_mismatch")
        self.assertEqual(check(m, f, now=NS-1).reason, "clock_mismatch")

    def test_fabricated_or_evicted_reference_refused(self):
        m = FrameMailbox(EPOCH, max_references=2)
        f1, f2, f3 = frame(1), frame(2), frame(3)
        for f in (f1, f2, f3):
            add(m, f)
        self.assertEqual(check(m, f1, now=3*NS+10, proposal_age=4*NS).reason, "unretained_frame")
        forged = dataclasses.replace(f2, content_sha256="a"*64)
        self.assertEqual(check(m, forged, now=3*NS+10).reason, "unretained_frame")

    def test_same_mapping_epoch_required_for_source_switch(self):
        m = FrameMailbox(EPOCH)
        f1 = frame(1)
        add(m, f1)
        for changed in ("scope_ref", "source_ref", "clock_ref", "owner_generation", "capture_epoch"):
            e = dataclasses.replace(EPOCH, **{changed: 9 if changed in ("owner_generation", "capture_epoch") else "new"})
            bad = frame(2, epoch=e)
            self.assertFalse(add(m, bad))
            self.assertEqual(check(m, bad, now=2*NS+10).reason, "epoch_mismatch")
        self.assertEqual(m.latest, f1)

    def test_resolution_change_revokes_previous_mapping_even_when_restored(self):
        m = FrameMailbox(EPOCH)
        f1 = frame(1)
        f2 = frame(2, mapping=dataclasses.replace(MAP, frame_width=1920, frame_height=1080))
        for f in (f1, f2):
            self.assertTrue(add(m, f))
        self.assertEqual(check(m, f1, now=2*NS+10).reason, "mapping_changed")
        f3 = frame(3)
        add(m, f3)
        self.assertEqual(check(m, f1, now=3*NS+10, proposal_age=4*NS).reason, "unretained_frame")

    def test_resize_needs_layout_revision_for_source_change(self):
        m = FrameMailbox(EPOCH)
        f1 = frame(1)
        add(m, f1)
        bad = frame(2, mapping=dataclasses.replace(MAP, region=(0.0, 0.0, 960.0, 540.0)))
        self.assertFalse(add(m, bad))
        self.assertEqual(check(m, f1, now=2*NS+10).reason, "retired")
        fresh = FrameMailbox(EPOCH)
        add(fresh, f1)
        moved = dataclasses.replace(bad, mapping=dataclasses.replace(bad.mapping, layout_revision=2))
        self.assertTrue(add(fresh, moved))
        self.assertEqual(check(fresh, f1, now=2*NS+10).reason, "mapping_changed")

    def test_duplicate_and_late_frame_never_refreshes_age(self):
        m = FrameMailbox(EPOCH)
        f1 = frame(1)
        add(m, f1)
        self.assertFalse(m.publish(f1, received_ns=9*NS, now_clock_ref="clock1"))
        self.assertEqual(check(m, f1, now=9*NS).reason, "latest_expired")
        f2 = frame(2)
        add(m, f2)
        self.assertFalse(add(m, f1))
        self.assertEqual(m.latest, f2)

    def test_sequence_collision_retires_inconsistent_source(self):
        m = FrameMailbox(EPOCH)
        f1 = frame(1)
        add(m, f1)
        self.assertFalse(add(m, dataclasses.replace(f1, content_sha256="f"*64)))
        self.assertEqual(check(m, f1).reason, "retired")

    def test_stop_and_witness_exception(self):
        m = FrameMailbox(EPOCH)
        f = frame(1)
        add(m, f)
        def failing(*_):
            raise RuntimeError("owner not available")
        self.assertEqual(check(m, f, witness=failing).reason, "owner_witness_failed")
        def stop(*_):
            m.retire()
            return True
        self.assertEqual(check(m, f, witness=stop).reason, "changed_during_witness")
        self.assertFalse(add(m, frame(2)))
        self.assertIsNone(m.latest)

    def test_new_frame_during_witness_requires_new_check(self):
        m = FrameMailbox(EPOCH)
        f = frame(1)
        add(m, f)
        def change(*_):
            add(m, frame(2))
            return True
        self.assertEqual(check(m, f, witness=change).reason, "changed_during_witness")


class LatestSlotTests(unittest.TestCase):
    def test_one_inflight_one_latest_pending_no_accumulation(self):
        s = LatestOnlySlot(EPOCH)
        f1 = CaptureTicket(EPOCH, 1, 1)
        self.assertTrue(s.offer(f1))
        self.assertIs(s.take(), f1)
        for i in range(2, 1002):
            self.assertTrue(s.offer(CaptureTicket(EPOCH, i, i)))
        self.assertTrue(s.in_flight)
        self.assertTrue(s.pending)
        self.assertIsNone(s.take())
        self.assertFalse(s.complete(dataclasses.replace(f1)))  # not the active ticket
        self.assertTrue(s.complete(f1))  # no starvation while newer frames arrive
        newest = s.take()
        self.assertEqual(newest.frame_seq, 1001)
        self.assertFalse(s.pending)
        self.assertTrue(s.complete(newest))
        self.assertIsNone(s.take())

    def test_late_wrong_epoch_and_stop(self):
        s = LatestOnlySlot(EPOCH)
        f = CaptureTicket(EPOCH, 2, 10)
        self.assertTrue(s.offer(f))
        self.assertFalse(s.offer(CaptureTicket(EPOCH, 1, 9)))
        self.assertFalse(s.offer(CaptureTicket(EPOCH, 3, 9)))
        self.assertFalse(s.offer(CaptureTicket(dataclasses.replace(EPOCH, capture_epoch=3), 3, 11)))
        self.assertIs(s.take(), f)
        s.retire()
        self.assertFalse(s.complete(f))
        self.assertFalse(s.offer(CaptureTicket(EPOCH, 4, 12)))
        self.assertIsNone(s.take())


def pace(policy=None, **overrides):
    params = dict(demand="preparing", capture_allowed=True, screen_changed=False,
                  needs_fresh_frame=True, requires_detail=False, encode_ns=0, pending=False,
                  source_width=1920, source_height=1080, backend="integer_box")
    params.update(overrides)
    return (policy or CapturePacing()).advise(**params)


class CapturePacingTests(unittest.TestCase):
    def test_default_observation_cadence_and_disabled(self):
        self.assertEqual(pace().fps, 4)
        self.assertEqual(pace(demand="idle", needs_fresh_frame=False).fps, 1)
        self.assertEqual(pace(demand="acting", needs_fresh_frame=False).fps, 2)
        self.assertEqual(pace(demand="settling").fps, 4)
        off = pace(capture_allowed=False)
        self.assertFalse(off.enabled)
        self.assertEqual(off.fps, 0)
        self.assertIsNone(off.resize)
        self.assertIsNone(off.interval_ns)

    def test_backend_correct_integer_resolution_and_unknown_platform(self):
        self.assertEqual(pace().resize.expected_dimensions, (960, 540))
        self.assertEqual(pace(requires_detail=True).resize.expected_dimensions, (1920, 1080))
        self.assertEqual(pace(source_width=2560, source_height=1440).resize.expected_dimensions,
                         (1280, 720))
        # 1280 and 1920 caps quantise to the same result at a 2560 source.
        self.assertEqual(pace(source_width=2560, source_height=1440, requires_detail=True)
                         .resize.expected_dimensions, (1280, 720))
        self.assertEqual(resize_advice(1921, 1081, 1280, backend="integer_box").expected_dimensions,
                         (960, 540))
        self.assertIsNone(pace(backend="unknown").resize.expected_dimensions)
        self.assertEqual(resize_advice(800, 450, 1280, backend="integer_box").expected_dimensions,
                         (800, 450))

    def test_backpressure_reduces_fps_not_required_detail(self):
        x = pace(pending=True, requires_detail=True, encode_ns=2*NS)
        self.assertTrue(x.overloaded)
        self.assertLess(x.fps, 1)
        self.assertEqual(x.resize.expected_dimensions, (1920, 1080))
        self.assertGreaterEqual(x.interval_ns, 2*NS)
        y = pace(encode_ns=300_000_000)
        self.assertTrue(y.overloaded)
        self.assertLess(y.fps, 4)

    def test_explicit_burst_config_not_silent(self):
        self.assertEqual(pace(screen_changed=True).fps, 4)
        self.assertEqual(pace(CapturePacing(burst_fps=6), screen_changed=True).fps, 6)
        with self.assertRaises(ValueError):
            pace(CapturePacing(active_fps=6, burst_fps=4))
        with self.assertRaises(ValueError):
            pace(capture_allowed=1)


if __name__ == "__main__":
    unittest.main()
