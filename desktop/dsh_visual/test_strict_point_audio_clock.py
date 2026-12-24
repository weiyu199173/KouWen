"""Strict audio point clock with actual original Capture, scripted PortAudio.

No real audio device, screen, external model, input or private data. Synthetic
probe bounds test ordering and conservative support only, not hardware latency.
"""
from types import SimpleNamespace
import time
import unittest
from unittest.mock import patch

from desktop.dsh_visual.native import Surface
from desktop.dsh_visual.point_sources import BoardSource,ClockMap,PointFeed
from desktop.dsh_visual.reference_evidence import Bounds
from desktop.voice import mic
from desktop.voice.controller import MIN_VOICED,SILENT_END
from desktop.voice.test_mic import PortAudio


class StrictPointAudioClock(unittest.TestCase):
    def open(self,rate=16000,*,pointing=True):
        driver=PortAudio(rate)
        with patch.object(mic.importlib,"import_module",return_value=driver):
            capture=mic.Capture.start(authorized=True)
        self.addCleanup(capture.close)
        scope=capture.arm_timed(pointing=pointing)
        board=BoardSource(Surface(55,80,40,1,12,4),owner=object())
        task=SimpleNamespace(task_id="fictional-clock",revision=1)
        app=object()
        return driver,capture,scope,board,app,task

    def point(self,rate=16000):
        driver,capture,scope,board,app,task=self.open(rate)
        turn=PointFeed(app,task,board,capture,scope).begin(app,task,lambda:True,lambda:True)
        self.assertIsNotNone(turn)
        self.addCleanup(turn.close)
        return driver,capture,scope,turn

    def test_equal_probe_requires_strictly_later_and_earlier_samples(self):
        base=time.monotonic_ns()-100_000_000
        m=ClockMap()
        a,b=Bounds(base,base),Bounds(base+20_000_000,base+20_000_000)
        self.assertTrue(m.add(30.,a));self.assertTrue(m.add(30.02,b))
        # Preserve the old generic BoardSource route (native X11 tick
        # adapter independently excludes equality); audio uses strict_bound.
        self.assertEqual(m.bound(30.02),b)
        self.assertIsNone(m.strict_bound(30.02))
        following=Bounds(base+40_000_000,base+40_000_000)
        self.assertTrue(m.add(30.04,following))
        self.assertEqual(m.strict_bound(30.02),Bounds(a.lo,following.hi))
        self.assertIsNone(m.strict_bound(30.))
        self.assertIsNone(m.strict_bound(30.04))
        self.assertIsNone(m.strict_bound(float("nan")))

    def test_original_max_bracket_still_limits_strict_audio_support(self):
        base=time.monotonic_ns()-200_000_000
        for elapsed in (120_000_000,120_000_001):
            m=ClockMap()
            a=Bounds(base,base);b=Bounds(base+elapsed,base+elapsed)
            self.assertTrue(m.add(30.,a));self.assertTrue(m.add(31.,b))
            expected=Bounds(a.lo,b.hi) if elapsed==120_000_000 else None
            self.assertEqual(m.strict_bound(30.5),expected)

    def test_original_live_point_regression_retires_old_marks(self):
        driver,capture,scope,turn=self.point()
        base=time.monotonic_ns()-50_000_000
        self.assertTrue(turn.anchor(scope,30.,base,base))
        self.assertTrue(turn.anchor(scope,30.02,base+20_000_000,base+20_000_000))
        self.assertTrue(turn.available())
        self.assertFalse(turn.anchor(scope,30.019,base+21_000_000,base+21_000_000))
        self.assertEqual(turn.clock_rejection(),"audio_clock_regressed")
        self.assertFalse(turn.available())
        self.assertTrue(turn.closed)
        self.assertFalse(turn.clock.marks)
        self.assertIsNone(turn.result())
        self.assertIsNone(turn.feed.board.port)
        self.assertFalse(turn.anchor(scope,30.04,base+40_000_000,base+40_000_000))
        self.assertNotIn("close",driver.names())  # no invented driver release receipt

    def test_duplicate_ordered_read_adds_no_bound_or_refresh_but_tracks_host_order(self):
        _,_,scope,turn=self.point()
        base=time.monotonic_ns()-50_000_000
        self.assertTrue(turn.anchor(scope,30.,base,base))
        self.assertTrue(turn.anchor(scope,30.,base+20_000_000,base+20_000_000))
        self.assertEqual(len(turn.clock.marks),1)
        self.assertEqual(turn.clock.marks[0][1],Bounds(base,base))
        self.assertIsNone(turn.clock.strict_bound(30.))
        self.assertTrue(turn.available())
        # Host probe appears before the last redundant reading: not a
        # valid fresh sequential native observation even if value advances.
        self.assertFalse(turn.anchor(scope,30.01,base+10_000_000,base+10_000_000))
        self.assertEqual(turn.clock_rejection(),"audio_anchor_invalid")
        self.assertFalse(turn.available())
        self.assertIsNone(turn.result())

    def test_actual_capture_16k_equal_latest_voiced_end_waits_for_real_later_probe(self):
        driver,capture,scope,turn=self.point()
        adc=30.002
        driver.time=adc-.001
        self.assertIsNone(capture.read_timed(scope,0))
        driver.time=adc+.03
        driver.feed(b"\x00\x04"*480,adc=adc)
        frame=capture.read_timed(scope,0)
        self.assertEqual(frame.scope,scope)
        self.assertEqual(frame.support_end_s,driver.time)
        self.assertIsNotNone(turn.first)
        # End exactly equals the latest reading, no fabricated narrow bound.
        self.assertIsNone(turn.last)
        self.assertIsNone(turn.clock.strict_bound(frame.support_end_s))
        driver.time=adc+.031
        self.assertIsNone(capture.read_timed(scope,0))  # real software probe, no new frame
        self.assertIsNotNone(turn.last)
        self.assertEqual(turn.last,turn.clock.strict_bound(frame.support_end_s))
        self.assertIsNone(turn.clock_rejection())

    def test_actual_capture_48k_fir_uses_real_older_history_support(self):
        driver,capture,scope,turn=self.point(48000)
        adc=30.002
        driver.time=adc-.001
        self.assertIsNone(capture.read_timed(scope,0))
        driver.time=adc+.03
        driver.feed(b"\x00\x04"*1440,adc=adc)
        first=capture.read_timed(scope,0)
        self.assertEqual(first.support_start_s,first.start_s)
        self.assertLess(first.support_end_s,first.end_s)
        self.assertIsNotNone(turn.first)
        self.assertEqual(turn.last,turn.clock.strict_bound(first.support_end_s))
        second=adc+.03
        driver.time=second+.001  # after previous end, not an impossible pre-read retreat
        self.assertIsNone(capture.read_timed(scope,0))
        driver.time=second+.03
        driver.feed(b"\x00\x04"*1440,adc=second)
        frame=capture.read_timed(scope,0)
        self.assertLess(frame.support_start_s,frame.start_s)
        self.assertAlmostEqual(frame.support_start_s,first.start_s+1410/48000,places=11)
        self.assertAlmostEqual(frame.support_end_s,frame.start_s+1438/48000,places=11)
        self.assertEqual(turn.last,turn.clock.strict_bound(frame.support_end_s))
        self.assertIsNone(turn.clock_rejection())

    def test_stalled_stream_clock_never_yields_speech_or_image_at_complete_silence_tail(self):
        driver,capture,scope,turn=self.point()
        driver.time=30.001
        self.assertIsNone(capture.read_timed(scope,0))
        driver.time=30.032  # never progresses after this first accepted frame
        for i in range(MIN_VOICED+SILENT_END):
            data=(b"\x00\x04" if i<MIN_VOICED else b"\x00\x00")*480
            driver.feed(data,adc=30.002+i*.03)
            self.assertIsNotNone(capture.read_timed(scope,0))
        self.assertEqual(turn.clock_rejection(),"audio_strict_bracket_missing")
        self.assertTrue(turn.done.is_set())
        self.assertFalse(turn.available())
        self.assertIsNone(turn.window.voice)
        self.assertIsNone(turn.result())

    def test_original_44100_timed_format_is_not_point_permission(self):
        driver,capture,scope,board,app,task=self.open(44100,pointing=False)
        self.assertEqual(scope.input_rate,44100)
        driver.feed(b"\x00\x04"*1323,adc=30.002)
        self.assertEqual(len(capture.read_timed(scope,0).pcm),960)
        self.assertFalse(capture.point_scope_is_live(scope))
        with self.assertRaises(ValueError):PointFeed(app,task,board,capture,scope)
        capture.close()
        with self.assertRaises(mic.MicrophoneUnavailable):self.open(44100,pointing=True)
