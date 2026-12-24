"""No-send physical-boundary counterexamples, actual Capture + scripted PortAudio.

The fixture assigns ADC/stream clock values. It does not verify any real
driver, establish a real consent or read a hardware clock. Keep the existing
strict and low-authority ordered modes distinct.
"""
import math
import unittest
from unittest.mock import patch

from . import mic
from .test_mic import PortAudio


class PostwakeSupportContract(unittest.TestCase):
    def opened(self,driver):
        with patch.object(mic.importlib,"import_module",return_value=driver):
            return mic.Capture.start(authorized=True)

    def test_ordered_received_after_boundary_can_include_physically_earlier_adc(self):
        d=PortAudio()
        with self.opened(d) as c:
            scope=c.arm_sequence(local_text_only=True)
            d.feed(adc=30.012);first=c.read_sequence(scope,0)
            self.assertIs(type(first),mic.SequenceFrame)
            floor=first.sequence
            d.time=50.0 # hypothetical later approved attention in fixture
            # Delayed callback with earlier physical ADC under explicit
            # fixture assumptions, not an allegation about real audio input.
            d.feed(data=b"\x42\x00"*480,adc=49.0)
            observed=c.read_sequence(scope,0)
            self.assertEqual(observed.sequence,floor+1)
            self.assertGreater(observed.support_first,floor)
            self.assertEqual(observed.pcm,b"\x42\x00"*480)
            self.assertFalse(hasattr(observed,"support_start_s"))
            # The original mode latch remains; neither a sequence nor a
            # newly guessed float can be promoted to actual TimedFrame.
            with self.assertRaises(mic.MicrophoneUnavailable):c.arm_timed()
            with self.assertRaises(mic.MicrophoneUnavailable):c.read_timed(scope,0)

    def test_same_timed_scope_start_is_not_enough_fir_support_must_follow_wake_cutoff(self):
        for rate in (16000,44100,48000):
            with self.subTest(rate=rate):
                d=PortAudio(rate)
                with self.opened(d) as c:
                    scope=c.arm_timed(pointing=False)
                    d.feed(adc=30.012)
                    first=c.read_timed(scope,0)
                    self.assertIs(type(first),mic.TimedFrame)
                    lookback=c._conversion.timed_support_shape()[0]
                    # Delayed driver callback at .042; next raw frame .072.
                    # For FIR place the wake between the oldest contributing
                    # prior sample and the nominal next frame start.
                    d.time=30.072-(lookback/(2*rate) if lookback else .0001)
                    # Use the original actual stream clock accessor, not a
                    # host timestamp or a callback-arrival proxy.
                    self.assertTrue(c.timed_scope_is_live(scope))
                    cutoff=c._record_clock()
                    self.assertGreater(cutoff,first.end_s)
                    self.assertLessEqual(math.ulp(cutoff),mic._ADC_EPS/2)
                    d.feed(adc=30.042)
                    late=c.read_timed(scope,0)
                    self.assertIs(late.scope,scope)
                    self.assertLess(late.support_start_s,cutoff)
                    # Same initial strict *live* source accepts delayed
                    # older continuous PCM; this does not make it post-wake.
                    self.assertTrue(c.timed_scope_is_live(scope))
                    d.feed(adc=30.072)
                    overlap=c.read_timed(scope,0)
                    self.assertGreater(overlap.start_s,cutoff)
                    if lookback:
                        self.assertLessEqual(overlap.support_start_s,cutoff)
                    else:
                        self.assertGreater(overlap.support_start_s,cutoff)
                    d.feed(adc=30.102)
                    fresh=c.read_timed(scope,0)
                    self.assertIs(fresh.scope,scope)
                    self.assertGreater(fresh.support_start_s,cutoff)
                    self.assertGreater(fresh.support_end_s,fresh.support_start_s)
                    self.assertTrue(c.timed_scope_is_live(scope))
                    # Deliberately no external delivery and no re-arm even
                    # though a later support-qualified frame exists.

    def test_missing_adc_or_gap_does_not_become_postwake_silence_or_resume(self):
        for next_adc in (None,30.072): # expected second raw ADC .042
            with self.subTest(next_adc=next_adc):
                d=PortAudio(44100)
                with self.opened(d) as c:
                    scope=c.arm_timed(pointing=False)
                    d.feed(adc=30.012);self.assertIsNotNone(c.read_timed(scope,0))
                    d.time=30.05;cutoff=c._record_clock()
                    self.assertEqual(cutoff,30.05)
                    d.feed(adc=next_adc)
                    with self.assertRaises(mic.MicrophoneUnavailable):c.read_timed(scope,0)
                    self.assertFalse(c.timed_scope_is_live(scope))
                    with self.assertRaises(mic.MicrophoneUnavailable):c.read_timed(scope,0)
                    with self.assertRaises(mic.MicrophoneUnavailable):c.arm_sequence(local_text_only=True)

    def test_known_software_close_then_new_stream_still_needs_fresh_timed_floor(self):
        old=PortAudio(16000)
        with self.opened(old) as c:
            ordered=c.arm_sequence(local_text_only=True)
            old.feed(adc=30.012);self.assertIsNotNone(c.read_sequence(ordered,0))
        self.assertEqual(old.names().count("close"),1)
        self.assertFalse(c.sequence_scope_is_live(ordered))
        new=PortAudio(44100);new.time=91.
        with self.opened(new) as n:
            scope=n.arm_timed(pointing=False)
            self.assertEqual(scope.floor_s,91.)
            self.assertIsNot(scope.capture_key,ordered.capture_key)
            # Actual original startup gate rejects stale ADC and any
            # overlap. Reopening alone is not what proves this predicate.
            new.feed(adc=90.99)
            self.assertIsNone(n.read_timed(scope,0))
            new.feed(adc=91.012)
            frame=n.read_timed(scope,0)
            self.assertGreater(frame.support_start_s,scope.floor_s)
            self.assertTrue(n.timed_scope_is_live(scope))
        self.assertEqual(new.names().count("close"),1)
        # A newly opened driver can equally lack a usable time. Do not
        # promote or automatically fallback this attempted timed source.
        unavailable=PortAudio(44100);unavailable.time=0.
        with self.opened(unavailable) as n:
            with self.assertRaises(mic.MicrophoneUnavailable):n.arm_timed(pointing=False)
            with self.assertRaises(mic.MicrophoneUnavailable):n.arm_sequence(local_text_only=True)
        self.assertEqual(unavailable.names().count("close"),1)


if __name__=="__main__":unittest.main()
