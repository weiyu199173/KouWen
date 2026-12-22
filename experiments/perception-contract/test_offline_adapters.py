"""Integration tests of the unchanged real mic and timeline types, synthetic data only."""
import threading
import unittest
from unittest.mock import patch

from desktop.timeline import Timeline
from desktop.voice.mic import TimedFrame, TimedScope
from perception_contract import Mark, Perception, Surface
from offline_adapters import (Bounds, BracketClock, FrameLane, MemoryPlaybackLane,
                              from_timed_frame, read_voice_mark, VoiceBinding, VoiceTurn)

N = 1_000_000_000
STAMP = "host-monotonic"


class Adapters(unittest.TestCase):
    def setUp(self):
        self.surface = Surface(22, 7, 57, 0, 800, 600, 1600, 1200)
        self.p = Perception(revision=5, surface=self.surface, start=Mark(STAMP, 9*N))
        self.epoch = self.p.capture_epoch
        self.adc = TimedScope(object(), 1.0)
        self.cam, self.dac = object(), object()
        self.audio = self.clock(self.adc)
        self.video = self.clock(self.cam)
        self.play = self.clock(self.dac)
        self.lane = FrameLane(self.p, self.surface, self.video, ttl_ns=N)
        self.q = MemoryPlaybackLane(self.p, self.play, capacity=2)
        self.frame = TimedFrame(self.adc, 1.125, 1.25, 1.0625, 1.25, b"fake-unread-pcm")
        self.window = self.voice()

    def clock(self, source, uncertainty=0):
        return BracketClock(source, (N, Bounds(10*N, 10*N+uncertainty)),
                            (2*N, Bounds(11*N, 11*N+uncertainty)), ppm=0,
                            max_error_ns=uncertainty)

    def voice(self, frame=None, clock=None, received=11*N):
        return from_timed_frame(self.p, self.epoch, frame or self.frame,
                                self.adc, clock or self.audio, received=received)

    def feed(self, seq, tick, *, flags=(), received=None, cam=None):
        return self.lane.feed(self.cam if cam is None else cam, seq, tick,
                              received=(9*N+tick+50 if received is None else received),
                              surface=self.surface, flags=flags)

    def commit(self, q, seq=1, *, owner=None, epoch=None, source=None):
        return q.commit(owner if owner is not None else q.owner,
                        epoch if epoch is not None else q.epoch, seq,
                        dac_source=self.dac if source is None else source,
                        device_ns=1_600_000_000, now=10_500_000_000)

    def test_calibration_no_cross_clock_extrapolation_or_guess(self):
        self.assertEqual(self.audio.map(self.adc, N+123), Bounds(10*N+123, 10*N+123))
        for value in (N-1, 2*N+1, None, True):
            self.assertIsNone(self.audio.map(self.adc, value))
        self.assertIsNone(self.audio.map(self.cam, N))
        with self.assertRaises(ValueError):
            BracketClock(self.cam, (1, Bounds(5, 5)), (9, Bounds(42, 42)), ppm=10, max_error_ns=2)
        c = BracketClock(self.cam, (0, Bounds(100, 100)), (1000, Bounds(1100, 1100)),
                         ppm=100, max_error_ns=2)
        self.assertEqual(c.map(self.cam, 500), Bounds(599, 601))

    def test_real_mic_type_and_conservative_support_not_callback_time(self):
        self.assertEqual(self.window.support_start, Bounds(10_062_500_000, 10_062_500_000))
        self.assertEqual(self.window.first_sample.lo, 10_125_000_000)
        self.assertIsNone(self.voice(received=10*N))
        alien = TimedScope(self.adc.capture_key, self.adc.floor_s)
        self.assertIsNone(self.voice(TimedFrame(alien, 1.125, 1.25, 1.125, 1.25, b"")))
        self.assertIsNone(self.voice(TimedFrame(self.adc, 1.125, 1.25, 0.5, 1.25, b"")))
        self.assertNotIn("pcm", repr(self.window))

    def test_voice_mark_reads_actual_timeline_without_advancing_its_order_fence(self):
        with patch("desktop.timeline.time.monotonic_ns", return_value=9*N):
            timeline = Timeline()
            capture = timeline.begin_voice_capture()
        bind = VoiceBinding(self.epoch, self.adc, timeline, capture)
        def read(binding=bind, task_revision=5, utterance_id=41, onset=10_125_000_000):
            return read_voice_mark(self.p, self.epoch, self.window,
                                   VoiceTurn(binding, utterance_id, onset), task_revision=task_revision)
        with patch("desktop.timeline.time.monotonic_ns", return_value=11*N):
            self.assertIsNone(read())  # the reader cannot create a speech event
            timeline.record(41, "voice", "speech", observed_ns=self.window.first_sample.lo, capture=capture)
            before = timeline.snapshot(), timeline.order_cursor()
            note = read()
            self.assertEqual((note.task_revision, note.capture_id, note.utterance_id,
                              note.event_seq, note.onset_ns), (5, capture, 41, 1, 10_125_000_000))
            self.assertIsNone(read(task_revision=41))
            self.assertIsNone(read(utterance_id=5))
            self.assertIsNone(read(onset=10_126_000_000))
            self.assertIsNone(read(binding=VoiceBinding(self.epoch, self.adc, timeline, capture+1)))
            self.assertIsNone(read(binding=VoiceBinding(self.epoch, TimedScope(object(), 1), timeline, capture)))
            self.assertIsNone(read_voice_mark(self.p, self.epoch, self.voice(clock=self.clock(self.adc, 8)),
                              VoiceTurn(bind, 41, 10_125_000_000), task_revision=5))
            self.assertEqual((timeline.snapshot(), timeline.order_cursor()), before)
            self.assertIsNone(before[0]["events"][0]["lastVoicedUs"])
            timeline.end_voice_capture(capture)
            self.assertIsNone(read())
            self.assertEqual(len(timeline.snapshot()["events"]), 1)

    def test_same_number_from_closed_capture_or_duplicate_event_is_not_a_new_reference(self):
        with patch("desktop.timeline.time.monotonic_ns", return_value=10*N):
            timeline = Timeline()
            old = timeline.begin_voice_capture()
            timeline.record(5, "voice", "speech", observed_ns=10*N, capture=old)
            timeline.end_voice_capture(old)
            active = timeline.begin_voice_capture()
            bind = VoiceBinding(self.epoch, self.adc, timeline, active)
            turn = VoiceTurn(bind, 5, self.window.first_sample.lo)
            ids = dict(task_revision=5)
            self.assertIsNone(read_voice_mark(self.p, self.epoch, self.window, turn, **ids))
            for _ in range(2):
                timeline.record(5, "voice", "speech", observed_ns=10*N, capture=active)
            self.assertIsNone(read_voice_mark(self.p, self.epoch, self.window, turn, **ids))
            self.p.close()
            self.assertIsNone(read_voice_mark(self.p, self.epoch, self.window, turn, **ids))

    def test_uncertain_bounds_do_not_imply_order_or_use_arrival_as_capture(self):
        self.lane = FrameLane(self.p, self.surface, self.clock(self.cam, 8), ttl_ns=N)
        self.assertTrue(self.feed(1, 1_100_000_000))
        self.assertTrue(self.feed(2, 1_250_000_000))
        self.assertIsNone(self.lane.view(self.window, now=10_250_000_051))
        self.assertTrue(self.feed(3, 1_300_000_000))
        result = self.lane.view(self.window, now=10_350_000_000)
        self.assertEqual(tuple(x.seq for x in result.during), (1,))
        self.assertEqual(result.current.seq, 3)
        self.assertFalse(self.lane.current(result, self.window, now=12*N))

    def test_damage_dependency_and_missing_seq_are_not_unchanged(self):
        for flags in [("corrupted",), ("gap",), ("delta",), ("unknown-flag",), ()]:
            with self.subTest(flags=flags):
                self.lane = FrameLane(self.p, self.surface, self.video, ttl_ns=N)
                self.assertTrue(self.feed(1, 1_100_000_000))
                self.assertTrue(self.feed(2, 1_300_000_000))
                old = self.lane.view(self.window, now=10_301_000_000)
                self.assertIsNotNone(old)
                self.assertFalse(self.feed(4 if not flags else 3, 1_400_000_000, flags=flags))
                self.assertFalse(self.lane.current(old, self.window, now=10_410_000_000))
                self.assertTrue(self.feed(5 if not flags else 4, 1_500_000_000))
                self.assertIsNone(self.lane.view(self.window, now=10_510_000_000))

    def test_discontinuity_and_disconnect_invalidate_old_callbacks(self):
        self.assertTrue(self.feed(1, 1_100_000_000))
        self.assertFalse(self.feed(2, 1_200_000_000, flags=("discontinuity",)))
        self.assertFalse(self.feed(3, 1_300_000_000))
        self.lane.disconnect()
        self.assertFalse(self.feed(4, 1_400_000_000))

    def test_wrong_source_and_wrong_surface(self):
        self.assertFalse(self.feed(1, 1_100_000_000, cam=object()))
        self.assertTrue(self.feed(1, 1_100_000_000))
        wrong = Surface(23, 7, 57, 0, 800, 600, 1600, 1200)
        with self.assertRaises(ValueError):
            FrameLane(self.p, wrong, self.video, ttl_ns=N)
        self.assertFalse(self.lane.feed(self.cam, 2, 1_200_000_000, received=11*N, surface=wrong))
        self.assertFalse(self.feed(3, 1_300_000_000))

    def test_stream_clock_never_relabels_predelegation_audio_or_frame(self):
        self.assertTrue(self.p.revise(self.epoch, revision=6, surface=self.surface, now=Mark(STAMP, 10_200_000_000)))
        self.assertFalse(self.feed(1, 1_100_000_000))
        self.epoch = self.p.capture_epoch
        self.assertIsNone(self.voice())
        self.lane = FrameLane(self.p, self.surface, self.video, ttl_ns=N)
        self.assertFalse(self.feed(1, 1_100_000_000))

    def test_only_own_queue_cancels_and_late_completion_is_dropped(self):
        q2 = MemoryPlaybackLane(self.p, self.play)  # even on one delegation, lanes are independent
        for q in (self.q, q2):
            self.assertTrue(q.offer(q.owner, q.epoch, 1))
        old=self.q.epoch
        self.assertFalse(self.q.cut(q2.owner, old))
        self.assertTrue(self.q.cut(self.q.owner, old))
        self.assertIsNone(self.commit(self.q, epoch=old))
        self.assertEqual(self.commit(q2), Bounds(10_600_000_000, 10_600_000_000))
        self.assertFalse(self.q.accepted)

    def test_capacity_order_replay_wrong_dac_and_expired_authority(self):
        q=self.q
        self.assertTrue(q.offer(q.owner, q.epoch, 1))
        self.assertTrue(q.offer(q.owner, q.epoch, 2))
        self.assertFalse(q.offer(q.owner, q.epoch, 3))
        self.assertIsNone(self.commit(q, 2))
        self.assertIsNone(self.commit(q, source=self.cam))
        self.assertIsNotNone(self.commit(q))
        self.assertFalse(q.offer(q.owner, q.epoch, 1))
        self.p.close()  # host denial posted on owner loop before final output
        self.assertIsNone(self.commit(q, 2))
        self.assertEqual(len(q.accepted), 1)

    def test_dac_in_past_repeated_or_ambiguous_is_not_an_observed_playback(self):
        q = self.q
        self.assertTrue(q.offer(q.owner, q.epoch, 1))
        self.assertIsNone(q.commit(q.owner, q.epoch, 1, dac_source=self.dac,
                                  device_ns=1_500_000_000, now=10_600_000_000))
        self.assertIsNotNone(self.commit(q, 1))
        self.assertTrue(q.offer(q.owner, q.epoch, 2))
        self.assertIsNone(self.commit(q, 2))
        self.assertEqual(len(q.accepted), 1)

    def test_stop_or_revision_ends_all_older_binding_even_after_local_cut(self):
        a, b = self.q, MemoryPlaybackLane(self.p, self.play)
        self.assertTrue(a.cut(a.owner, a.epoch))
        for q in (a, b):
            self.assertTrue(q.offer(q.owner, q.epoch, 1))
        self.assertTrue(self.p.revise(self.epoch, revision=6, surface=self.surface,
                                      now=Mark(STAMP, 11*N)))
        for q in (a, b):
            self.assertIsNone(self.commit(q))
            self.assertFalse(q.accepted)

    def test_queued_callback_released_only_after_revoke_is_denied_at_sink(self):
        q=self.q
        q.offer(q.owner, q.epoch, 1)
        ready, release = threading.Event(), threading.Event()
        results=[]
        def delayed():
            ready.set()
            if release.wait(2):
                results.append(self.commit(q))
        thread=threading.Thread(target=delayed)
        thread.start()
        try:
            self.assertTrue(ready.wait(2))
            self.assertTrue(q.revoke(q.owner))
        finally:
            release.set()
            thread.join(2)
        self.assertFalse(thread.is_alive())
        self.assertEqual(results, [None])
        self.assertFalse(q.accepted)


if __name__ == "__main__":
    unittest.main()
