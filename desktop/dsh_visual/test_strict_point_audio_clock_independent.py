"""Independent actual Capture -> PointTurn software timing contract.

Only fixed synthetic PCM/PortAudio and same original capture reader.
No actual microphone/screen/ASR/API/desktop input. No source timestamps or
audio contents are printed. Run unchanged on old and revised tracked trees.
"""
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from desktop.dsh_visual.native import Surface
from desktop.dsh_visual.point_sources import BoardSource,PointFeed
from desktop.voice import mic
from desktop.voice.test_mic import PortAudio


class IndependentPointClockReader(unittest.TestCase):
    def source(self):
        driver=PortAudio(16000)
        with patch.object(mic.importlib,'import_module',return_value=driver):
            capture=mic.Capture.start(authorized=True)
        self.addCleanup(capture.close)
        scope=capture.arm_timed(pointing=True)
        board=BoardSource(Surface(55,80,40,1,12,4),owner=object())
        app=object();task=SimpleNamespace(task_id='fictional',revision=1)
        turn=PointFeed(app,task,board,capture,scope).begin(app,task,lambda:True,lambda:True)
        self.assertIsNotNone(turn)
        self.addCleanup(turn.close)
        return driver,capture,scope,board,turn

    def test_equal_support_cannot_be_certified_before_later_source_probe(self):
        driver,capture,scope,board,turn=self.source()
        adc=30.002
        driver.time=adc-.001
        self.assertIsNone(capture.read_timed(scope,0))
        driver.time=adc+.03
        driver.feed(b"\x00\x04"*480,adc=adc)
        frame=capture.read_timed(scope,0)
        self.assertIsNotNone(frame)
        self.assertEqual(frame.support_end_s,driver.time)
        self.assertIsNotNone(turn.first)
        self.assertFalse(any(value>frame.support_end_s for value,_ in turn.clock.marks))
        self.assertTrue(turn.last is None,'equal audio support falsely got an end bound without a strictly later probe')
        # The unchanged real reader obtains the following source-clock sample,
        # not a synthetic callback-arrival timestamp or a new capture.
        driver.time=adc+.031
        self.assertIsNone(capture.read_timed(scope,0))
        self.assertIsNotNone(turn.last)
        self.assertEqual(turn.last,turn.clock.strict_bound(frame.support_end_s))
        self.assertIsNone(turn.clock_rejection())

    def test_read_loop_source_clock_regression_permanently_retires_same_observer(self):
        driver,capture,scope,board,turn=self.source()
        for value in (30.,30.02):
            driver.time=value
            self.assertIsNone(capture.read_timed(scope,0))
        self.assertTrue(turn.available())
        self.assertEqual(len(turn.clock.marks),2)
        driver.time=30.019
        self.assertIsNone(capture.read_timed(scope,0))
        # Read through actual Capture, not a manually invoked turn.anchor.
        # Exact point retirement is not proof the independently owned mic
        # has been released: its separate scope stays live until cleanup.
        self.assertEqual((turn.available(),turn.closed,len(turn.clock.marks),
                          board.port is None,capture.point_scope_is_live(scope)),
                         (False,True,0,True,True))
        self.assertEqual(turn.clock_rejection(),'audio_clock_regressed')
        self.assertNotIn('close',driver.names())
        self.assertIsNone(turn.result())
        driver.time=30.04
        self.assertIsNone(capture.read_timed(scope,0))
        self.assertTrue(turn.closed and not turn.available())
        self.assertFalse(turn.clock.marks)
        self.assertIsNone(board.port)
