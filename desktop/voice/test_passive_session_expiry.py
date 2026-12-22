"""G07: deterministic passive 30s boundary. No wall sleeps, microphone, or playback."""
import math
from threading import Event, Lock
import unittest
from unittest.mock import patch

from desktop.voice import mic
from desktop.voice.controller import FOLLOW_SILENT_END, SILENT_END, VoiceController
from desktop.voice.test_mic import Abort, PortAudio

BASE = 100.0
END = BASE + 30
BEFORE = math.nextafter(END, -math.inf)
AFTER = math.nextafter(END, math.inf)
LOUD = b"\x00\x05" * mic.SAMPLES
QUIET = bytes(mic.BYTES_PER_CHUNK)


class VirtualClock:
    def __init__(self):
        self.now = BASE

    def monotonic(self):
        return self.now

    def monotonic_ns(self):
        return round(self.now * 1e9)

    def advance_to(self, value):
        if value < self.now:
            raise AssertionError("virtual time cannot go backwards")
        self.now = value


class PassiveThirtySeconds(unittest.TestCase):
    def driver_context(self, clock, audio):
        return patch.object(mic, "time", clock), patch.object(mic.importlib, "import_module", return_value=audio)

    def test_half_open_capture_boundary_discards_unconsumed_pcm_and_never_reopens(self):
        clock, audio = VirtualClock(), PortAudio()
        clock_context, driver_context = self.driver_context(clock, audio)
        with clock_context, driver_context:
            capture = mic.Capture.start(authorized=True)
            try:
                self.assertEqual(mic.SESSION_LIMIT, 30)
                clock.advance_to(BEFORE)
                audio.feed(LOUD, adc=40.1)
                self.assertEqual(capture.read_chunk(0), LOUD)
                audio.feed(LOUD, adc=40.2)  # queued before cutoff, not consumed
                clock.advance_to(END)
                with self.assertRaises(mic.MicrophoneSessionExpired):
                    capture.read_chunk(0)
                with self.assertRaises(Abort):
                    audio.feed(LOUD, adc=40.3)
                clock.advance_to(AFTER)
                with self.assertRaises(mic.MicrophoneClosed):
                    capture.check_passive_current()
                self.assertEqual(audio.names().count("open"), 1)
                self.assertTrue(mic.Capture._active.locked())
            finally:
                capture.close()
            self.assertFalse(mic.Capture._active.locked())
            self.assertEqual(audio.names().count("close"), 1)
            with self.assertRaises(mic.MicrophoneUnavailable):
                mic.Capture.start(authorized=False)
            self.assertEqual(audio.names().count("open"), 1)
            fresh = mic.Capture.start(authorized=True)  # explicitly simulate a new click
            fresh.close()
            self.assertEqual(audio.names().count("open"), 2)

    def test_driver_start_returning_at_cutoff_still_cleans_up_once(self):
        clock, audio = VirtualClock(), PortAudio()
        clock_context, driver_context = self.driver_context(clock, audio)
        audio.start_hook = lambda: clock.advance_to(END)
        with clock_context, driver_context, self.assertRaises(mic.MicrophoneClosed):
            mic.Capture.start(authorized=True)
        self.assertEqual(audio.names().count("open"), 1)
        self.assertEqual(audio.names().count("close"), 1)
        self.assertFalse(mic.Capture._active.locked())

    def _passive_turn(self, decoder_return_at, permit_at=None, *, failure=None):
        """Use real VAD, Capture and controller transitions; inject only time/PCM/ASR/sink."""
        clock, audio, event = VirtualClock(), PortAudio(), Event()
        decodes, permits, drafts, legacy, stops = [], [], [], [], []
        clock_context, driver_context = self.driver_context(clock, audio)
        audio.fail_close = failure == "close"
        frames = iter([(125+i*.03, b) for i, b in enumerate([LOUD]*8+[QUIET]*SILENT_END)]
                      + [(128.76+i*.03, b) for i, b in enumerate([LOUD]*8+[QUIET]*FOLLOW_SILENT_END)])
        real_read = mic.Capture.read_chunk

        def feed_one(capture, timeout):
            item = next(frames, None)
            if item is None:
                clock.advance_to(max(clock.now, END))
            else:
                stamp, pcm = item
                clock.advance_to(stamp)
                adc = 200 + (stamp - BASE)
                audio.time = adc + .03
                audio.feed(pcm, adc=adc)
            return real_read(capture, 0)

        def decode(_pcm):
            decodes.append(clock.now)
            if len(decodes) == 1:
                return "你好虚空"
            if failure == "input_overflow":
                try:
                    audio.feed(LOUD, status=True, adc=229.9)
                except Abort:
                    pass
            clock.advance_to(decoder_return_at)
            if failure == "recognizer":
                raise OSError("private synthetic ASR detail")
            if failure == "manual":
                event.set()
            return "帮我回看星图"

        def sink(text, permit):
            permits.append(clock.now)
            if permit_at is not None:
                clock.advance_to(permit_at)
            if not permit():
                return False
            drafts.append((clock.now, text))
            return True

        control = VoiceController(
            lambda e: mic.Capture.start(authorized=True, cancelled=e), decode,
            legacy.append, lambda: stops.append(clock.now), clock=clock.monotonic, deliver_passive=sink,
        )
        control._signal = event  # direct synchronous fixture, no background thread or driver
        with (clock_context, driver_context, patch.object(mic.Capture, "read_chunk", feed_one),
              patch.object(mic.Capture, "_active", Lock()) as capture_slot):
            control._run(event)
            self.assertEqual(capture_slot.locked(), failure == "close")
        self.assertEqual(len(decodes), 2)
        self.assertLess(decodes[-1], END)
        self.assertEqual(legacy, [])
        self.assertEqual(stops, [])
        self.assertEqual(audio.names().count("open"), 1)
        self.assertEqual(audio.names().count("close"), 1)
        self.assertEqual(control.view()["active"], failure == "close")
        state = control.view()
        rev = state["captureRevision"]
        with patch.object(control, "_start_passive_locked", return_value=True) as manual_open:
            self.assertFalse(control.set_capture_target(True, rev - 1))
            reopening_allowed = control.set_capture_target(True, rev)
            self.assertEqual(manual_open.call_count, int(reopening_allowed))
        return {"drafts": drafts, "permits": permits, "stage": state["stage"],
                "hint": state["hint"], "reopening_allowed": reopening_allowed}

    def test_decoder_return_boundary_before_vs_exact_vs_after(self):
        for point, draft_count in ((BEFORE, 1), (END, 0), (AFTER, 0)):
            with self.subTest(return_at=point):
                r = self._passive_turn(point)
                self.assertEqual(len(r["drafts"]), draft_count)
                self.assertEqual(len(r["permits"]), draft_count)
                self.assertEqual(r["stage"], "expired")
                self.assertIn("已到时限", r["hint"])
                self.assertTrue(r["reopening_allowed"])
                self.assertNotIn("未能打开", r["hint"])

    def test_sync_sink_delay_at_cutoff_is_rejected_by_the_permit_recheck(self):
        for point, draft_count in ((BEFORE, 1), (END, 0), (AFTER, 0)):
            with self.subTest(permit_at=point):
                r = self._passive_turn(BEFORE, point)
                self.assertEqual(len(r["permits"]), 1)
                self.assertEqual(len(r["drafts"]), draft_count)
                self.assertEqual(r["stage"], "expired")
                self.assertIn("已到时限", r["hint"])
                self.assertTrue(r["reopening_allowed"])

    def test_confirmed_close_after_manual_stop_is_not_a_timeout(self):
        r = self._passive_turn(END, failure="manual")
        self.assertEqual(r["stage"], "off")
        self.assertEqual(r["hint"], "麦克风已关闭。")
        self.assertEqual(r["drafts"], [])

    def test_driver_cleanup_uncertainty_still_wins_over_timeout(self):
        r = self._passive_turn(END, failure="close")
        self.assertEqual(r["stage"], "release_unknown")
        self.assertIn("未确认", r["hint"])
        self.assertFalse(r["reopening_allowed"])
        self.assertNotIn("麦克风已关闭", r["hint"])
        self.assertNotIn("已到时限", r["hint"])
        self.assertEqual(r["drafts"], [])

    def test_known_input_and_decoder_failures_are_not_mislabeled_as_expiry(self):
        for cause, hint in (("input_overflow", "输入中断"), ("recognizer", "完成识别")):
            with self.subTest(cause=cause):
                r = self._passive_turn(END, failure=cause)
                self.assertEqual(r["stage"], "error")
                self.assertIn(hint, r["hint"])
                self.assertNotIn("已到时限", r["hint"])
                self.assertNotIn("private synthetic", r["hint"])
                self.assertEqual(r["drafts"], [])


if __name__ == "__main__":
    unittest.main()
