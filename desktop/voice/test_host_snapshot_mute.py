"""Explicit microphone mute while a pet state poll is awaiting unrelated I/O.

Real Host command handler, VoiceController, Capture and VAD; synthetic PortAudio,
decoder, and partials. Nothing opens a device, submits an action, or uses a model.
"""
from concurrent.futures import ThreadPoolExecutor
from threading import Event, Lock
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from desktop.host import Host
from . import local_asr, mic
from .controller import FOLLOW_SILENT_END, SILENT_END
from .test_controller import LOUD, QUIET, wait
from .test_mic import PortAudio
from .test_passive_release import _post
from .test_passive_session_expiry import VirtualClock


class HostSnapshotMute(TestCase):
    def setUp(self):
        self.due_entered, self.due_release = Event(), Event()
        self.audio, self.adc = PortAudio(), 31.
        self.partial, self.final = '虚构临时甲', '虚构终稿甲'
        self.final_entered, self.final_release = Event(), Event()
        self.final_release.set()
        self.slow_due = False
        self.decode_count = 0
        self.execute = Mock(side_effect=AssertionError("no authority"))
        self.host = Host(SimpleNamespace(due=self.due), executor=self.execute, draft_executor=self.execute)
        self.enterContext(patch.object(mic.Capture, "_active", Lock()))
        self.enterContext(patch.object(mic.importlib, "import_module", return_value=self.audio))
        self.enterContext(patch.object(local_asr, "PartialStream",
                                      return_value=SimpleNamespace(feed=lambda _pcm:self.partial)))
        with patch.object(local_asr, "LocalASR", return_value=self):
            self.host.configure_voice("synthetic", partials=True)
        self.addCleanup(self.close)
        self.capture(True)

    def due(self):
        if self.slow_due:
            self.due_entered.set()
            if not self.due_release.wait(5):
                raise AssertionError("fixture timed out")
        return []

    @staticmethod
    def validate():
        pass

    def decode_pcm16(self, _pcm):
        self.decode_count += 1
        if self.decode_count % 2:
            return "你好虚空"
        self.final_entered.set()
        if not self.final_release.wait(5):
            raise AssertionError("decoder timed out")
        return self.final

    def capture(self, enabled):
        voice = self.host.voice
        self.assertEqual(_post(self.host, dict(kind="voice_capture", enabled=enabled,
                               captureRevision=voice.view()["captureRevision"])), (200, {"ok":True}))
        if enabled:
            wait(lambda:voice.view()["stage"] == "wake")

    def close(self):
        self.final_release.set()
        self.due_release.set()
        worker = self.host.mute_voice()
        if worker is not None:
            worker.join(2)
            self.assertFalse(worker.is_alive())
        self.execute.assert_not_called()
        self.assertIsNone(self.host.task)

    def feed(self, frames):
        capture = self.host.voice._capture
        for frame in frames:
            with capture._cond:
                self.audio.feed(frame, adc=self.adc)
            self.adc += .03
            wait(lambda:not capture._queue)

    def start_sentence(self):
        self.feed([LOUD]*8+[QUIET]*SILENT_END)
        wait(lambda:self.host.voice.view()["stage"] == "instruction")
        self.feed([LOUD]*8)
        wait(lambda:self.host.voice.view().get("partial") == self.partial)

    def staged(self):
        self.start_sentence()
        self.feed([QUIET]*FOLLOW_SILENT_END)
        wait(lambda:self.host.voice.view()["stage"] == "wake")
        return self.host.snapshot()["voiceDraft"]

    def delayed_poll(self, update):
        self.slow_due = True
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(self.host.snapshot)
            try:
                self.assertTrue(self.due_entered.wait(2))
                update()
            finally:
                self.slow_due = False
                self.due_release.set()
            return pending.result(2)

    def test_completed_draft_does_not_cross_mute_in_an_inflight_poll(self):
        old = self.staged()
        self.assertEqual(old["text"], self.final)
        result = self.delayed_poll(lambda:self.capture(False))
        self.assertNotIn(self.final, repr(result))
        self.assertFalse(_post(self.host,dict(kind="take_voice_draft",draftId=old["id"]))[1]["ok"])
        self.assertIsNone(self.host.snapshot()["voiceDraft"])

    def test_active_partial_and_delayed_final_do_not_cross_mute(self):
        self.start_sentence()
        self.assertEqual(self.host.snapshot()["voice"]["partial"], self.partial)
        self.final_release.clear()
        def mute_while_decoding():
            self.feed([QUIET]*FOLLOW_SILENT_END)
            self.assertTrue(self.final_entered.wait(2))
            self.capture(False)
            self.final_release.set()
            wait(lambda:self.host.voice.view()["stage"]=="off")
        result = self.delayed_poll(mute_while_decoding)
        self.assertNotIn(self.partial, repr(result))
        self.assertNotIn(self.final, repr(result))
        self.assertIsNone(self.host.snapshot()["voiceDraft"])

    def test_reopen_never_republishes_the_previous_draft(self):
        old = self.staged()
        def reopen():
            self.capture(False)
            wait(lambda:self.host.voice.view()["stage"]=="off")
            self.capture(True)
        result = self.delayed_poll(reopen)
        self.assertNotIn(old["text"], repr(result))
        self.assertNotIn(old["id"], repr(result))
        self.assertIsNone(self.host.snapshot()["voiceDraft"])
        self.partial, self.final = '虚构临时乙', '虚构终稿乙'
        fresh = self.staged()
        self.assertEqual(fresh["text"],self.final)
        self.assertNotEqual(old["id"],fresh["id"])

    def test_mute_after_sampling_discards_partial_even_when_both_draft_ids_are_empty(self):
        self.start_sentence()
        sampled, release = Event(), Event()
        sample_pair = self.host._snapshot_voice_pair
        def delay_return(*args):
            value = sample_pair(*args)
            self.assertEqual(value["voice"]["partial"], self.partial)
            sampled.set()
            if not release.wait(4):
                raise AssertionError("sample handoff timed out")
            return value
        with (patch.object(self.host, "_snapshot_voice_pair", side_effect=delay_return),
              ThreadPoolExecutor(max_workers=1) as pool):
            pending = pool.submit(self.host.snapshot)
            try:
                self.assertTrue(sampled.wait(2))
                # Native explicit mute uses this same Host method.
                worker = self.host.mute_voice()
                worker.join(2)
                self.assertFalse(worker.is_alive())
            finally:
                release.set()
            self.assertNotIn(self.partial, repr(pending.result(2)))

    def test_expiry_preserves_earlier_draft_but_poll_does_not_report_active_capture(self):
        old = self.staged()
        voice = self.host.voice
        clock = VirtualClock()
        clock.now = voice._capture._deadline
        def expire():
            with patch.object(mic, "time", clock), patch.object(voice, "_clock", clock.monotonic):
                voice._thread.join(2)
                self.assertFalse(voice._thread.is_alive())
                self.assertEqual(voice.view()["stage"], "expired")
        state = self.delayed_poll(expire)
        self.assertEqual(state["voiceDraft"], old)
        self.assertEqual(state["voice"]["stage"], "expired")
        self.assertFalse(state["voice"]["active"])

    def test_no_mute_does_not_hide_a_legitimate_draft(self):
        old = self.staged()
        result = self.delayed_poll(lambda:None)
        self.assertEqual(result["voiceDraft"], old)
        self.assertEqual(result["voice"]["stage"],"wake")
