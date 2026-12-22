"""Real QA control, VoiceController/VAD and Host; device, ASR and Qt witness are doubled."""
from collections import deque
from pathlib import Path
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from desktop.qa.order_spoken_preview_fixture import TimedFeed
from desktop.smoke import qt_source
from desktop.smoke.qt_voice_qa import OwnedVoiceQA
from desktop.smoke.test_qt_candidate_preview import Source, host
from desktop.voice import mic as audio
from desktop.voice.controller import FOLLOW_SILENT_END, SILENT_END
from desktop.voice.test_controller import wait
from desktop.voice.test_mic import PortAudio


class Timer:
    def __init__(self, interval, callback):
        self.interval, self.fire = interval, callback
        self.started = self.cancelled = False

    def start(self):
        self.started = True

    def cancel(self):
        self.cancelled = True


class Decoder:
    def __init__(self):
        self.replies = deque()
        self.validation = lambda: None
        self.validations = 0

    def validate(self):
        self.validations += 1
        self.validation()

    def decode_pcm16(self, pcm):
        assert type(pcm) is bytes and pcm, "VAD supplies transient PCM only"
        text, entered, resume = self.replies.popleft()
        if entered is not None:
            entered.set()
            assert resume.wait(2)
        return text

    def feed(self, pcm):
        return "不允许导出这条临时稿"


class VoiceQATests(unittest.TestCase):
    def setUp(self):
        self.core = host()
        self.fixture = Decoder()
        self.timings, self.opened = [], []
        self.tm = 100.
        self.mic = TimedFeed()
        model = patch("desktop.smoke.qt_voice_qa.LocalASR", return_value=self.fixture).start()
        self.addCleanup(patch.stopall)
        patch("desktop.smoke.qt_voice_qa.PartialStream", return_value=self.fixture).start()
        self.capture_start = audio.Capture.start
        patch("desktop.smoke.qt_voice_qa.Capture.start", side_effect=self.capture).start()
        self.gate = OwnedVoiceQA(self.core.timeline, Path("not-read"), clock=lambda: self.tm, timer=self.timer)
        model.assert_called_once()
        self.addCleanup(self.cleanup)

    def capture(self, **opts):
        self.opened.append(opts)
        return self.mic

    def timer(self, seconds, callback):
        t = Timer(seconds, callback)
        self.timings.append(t)
        return t

    def cleanup(self):
        t = self.gate.close()
        if t:
            t.join(2)
            self.assertFalse(t.is_alive())

    def stage(self):
        return self.gate._voice.view()["stage"]  # Test only; GUI cannot read the transcript.

    def wake(self):
        self.fixture.replies.append(("你好虚空", None, None))
        self.mic.push(10,SILENT_END)
        wait(lambda: self.stage()=="instruction")

    def test_explicit_same_host_round_no_draft_or_executed_stop(self):
        a=Source(self.core,"a"*36,"native-a")
        b=Source(self.core,"b"*36,"native-b")
        self.assertEqual(self.gate.controls(a),(True,False,"未开启麦克风。"))
        self.assertEqual(self.opened,[])
        self.assertEqual(self.fixture.validations,0)
        with patch.object(a,"sample",wraps=a.sample) as native_reads:
            self.assertTrue(qt_source._begin_owned_voice(self.gate,a,a.bridge,a.diagnostic,lambda: True))
            self.assertEqual(native_reads.call_count,1)
            wait(lambda: self.stage()=="wake")
            self.wake()
            self.assertTrue(a.finish(a.start("atlas","atlas-lake")))
            self.assertEqual(native_reads.call_count,3,"candidate still checks before and after its own read")
        self.assertEqual(self.timings[0].interval,20)
        self.assertEqual(self.opened[0]["seconds"],20)
        self.assertTrue(self.opened[0]["stamp_frames"])
        self.assertFalse(self.gate.start(b))
        scope_a = self.core.snapshot()["orderPreviewScope"]
        self.mic.push(10)
        wait(lambda: self.core.timeline.snapshot()["events"][-1]["kind"]=="preview")
        self.assertNotIn("临时稿",repr(self.gate.controls(a)))
        self.assertNotIn("orderPreview", self.core.snapshot())
        old_ticket=a.start("atlas","atlas-bridge")
        self.fixture.replies.append(("这条，算了", None, None))
        self.mic.push(0,FOLLOW_SILENT_END)
        wait(lambda: self.core.timeline.snapshot()["events"][-1]["orderCue"]=="cancel")
        self.assertFalse(a.finish(old_ticket))
        self.assertEqual(self.core.snapshot()["orderPreviewScope"],scope_a)
        a.diagnostic.focus_lost(allow_unbound=True)
        self.gate.stop(a).join(2)  # Same scoped revocation as Qt window loss.
        self.assertTrue(self.opened[0]["cancelled"].is_set())
        self.assertEqual(len(self.opened),1,"no automatic handover to B")
        self.assertTrue(b.finish(b.start("seeds","seeds-salt")))
        self.assertEqual(self.core.snapshot()["orderPreview"]["candidateId"],"QA-SEEDS-01")

        self.mic=TimedFeed()
        self.assertTrue(self.gate.start(b))
        wait(lambda: self.stage()=="wake")
        self.timings[0].fire() # A timeout callback that had already been queued.
        self.assertIsNone(self.gate.stop(a))
        self.assertFalse(self.opened[1]["cancelled"].is_set())
        self.wake()
        self.fixture.replies.append(("停止任务",None,None))
        self.mic.push(12,FOLLOW_SILENT_END)
        wait(lambda: self.stage()=="wake")
        t=self.gate.stop(b)
        self.assertIsNotNone(t)
        t.join(2)
        result=self.core.snapshot()
        self.assertIsNone(result["taskId"])
        self.assertIsNone(result["receipt"])
        self.assertIsNone(result["voiceDraft"])
        self.assertFalse(result["voice"]["available"],"QA voice is not a general Host command channel")
        events=repr(self.core.timeline.snapshot())
        for secret in ("临时稿","这条，算了","停止任务","你好虚空"):
            self.assertNotIn(secret,events)

    def test_click_budget_includes_model_validation_and_never_extends(self):
        a=object()
        begun, resume=Event(),Event()
        def validate():
            begun.set()
            assert resume.wait(2)
        self.fixture.validation=validate
        self.assertTrue(self.gate.start(a))
        self.assertTrue(begun.wait(1))
        self.tm=107.
        self.assertFalse(self.gate.start(a))
        self.assertEqual(len(self.timings),1)
        resume.set()
        wait(lambda: self.stage()=="wake")
        self.assertEqual(self.opened[0]["seconds"],13,"seven startup seconds are already spent")

    def test_timeout_during_model_validation_never_opens_device(self):
        a=object()
        begun, resume=Event(),Event()
        def validate():
            begun.set()
            assert resume.wait(2)
        self.fixture.validation=validate
        self.assertTrue(self.gate.start(a))
        self.assertTrue(begun.wait(1))
        self.tm=120.
        self.timings[0].fire()
        self.assertFalse(self.gate.controls(a)[0])
        self.assertFalse(self.gate.start(object()))
        resume.set()
        self.gate.close().join(2)
        self.assertEqual(self.opened,[])

    def test_timeout_during_driver_start_closes_late_result_before_new_request(self):
        a,b=object(),object()
        begun,resume=Event(),Event()
        self.mic.closed=0
        self.mic.close=lambda: setattr(self.mic,"closed",self.mic.closed+1)
        def open_late(**opts):
            self.opened.append(opts)
            begun.set()
            assert resume.wait(2)
            return self.mic
        with patch("desktop.smoke.qt_voice_qa.Capture.start",side_effect=open_late):
            self.assertTrue(self.gate.start(a))
            self.assertTrue(begun.wait(1))
            self.tm=120.
            self.timings[0].fire()
            self.assertTrue(self.opened[0]["cancelled"].is_set())
            self.assertMatchRelease(a)
            self.assertFalse(self.gate.start(b))
            resume.set()
            wait(lambda: self.stage()=="off")
        self.assertEqual(self.mic.closed,1,"late driver result closed, never installed")
        self.assertEqual(len(self.opened),1)
        self.assertTrue(self.gate.controls(b)[0])
        self.assertIn("到时限",self.gate.controls(b)[2])

    def test_slow_driver_cannot_open_after_the_click_deadline_before_watchdog(self):
        # Unlike the timer test above, run the shipped Capture and replace only
        # its device boundary and monotonic clock. No hardware or PCM is used.
        a = Source(self.core,"a"*36,"native-a")
        b = Source(self.core,"b"*36,"native-b")
        first, second = PortAudio(), PortAudio()
        opening, return_handle = Event(), Event()
        clocks = SimpleNamespace(monotonic=lambda: self.tm)
        drivers = iter((first,second))
        def open_slowly():
            opening.set()
            assert return_handle.wait(2)
        def local_fixture(name):
            assert name == "sounddevice"
            return next(drivers)
        first.open_hook = open_slowly
        with (patch.object(audio.Capture,"start",self.capture_start),
              patch.object(audio,"time",clocks),
              patch.object(audio,"importlib",SimpleNamespace(import_module=local_fixture))):
            try:
                self.assertTrue(qt_source._begin_owned_voice(self.gate,a,a.bridge,a.diagnostic,lambda: True))
                self.assertTrue(opening.wait(1))
                self.assertFalse(self.gate.controls(b)[0])
                self.tm = 120.0
                # The watchdog callback deliberately has not run.
                return_handle.set()
                wait(lambda: self.stage() in ("wake","expired"))
                self.assertEqual(first.names(),["query","check","open","abort","close"])
                self.assertEqual(self.stage(),"expired")
                self.assertEqual(second.names(),[],"no automatic capture in the other window")
                self.assertEqual(self.core.timeline.snapshot()["events"],[])

                a.diagnostic.focus_lost(allow_unbound=True)
                self.assertIsNone(qt_source._begin_owned_voice(self.gate,a,a.bridge,a.diagnostic,lambda: True))
                self.assertTrue(qt_source._begin_owned_voice(self.gate,b,b.bridge,b.diagnostic,lambda: True))
                wait(lambda: self.stage()=="wake")
                self.assertEqual(second.names(),["query","check","open","start"])
                self.assertTrue(b.finish(b.start("seeds","seeds-salt")))
                self.assertEqual(self.core.snapshot()["orderPreview"]["candidateId"],"QA-SEEDS-01")
                self.assertEqual(self.core.timeline.snapshot()["events"],[])
            finally:
                return_handle.set()
                self.cleanup()

    def test_immediate_manual_stop_never_adopts_pending_device_or_queued_audio(self):
        a,b=object(),object()
        begun,resume,closing,finished=Event(),Event(),Event(),Event()
        late = self.mic
        def open_late(**opts):
            self.opened.append(opts)
            late.push(20,SILENT_END)  # Queued wake-sized audio must not reach ASR.
            begun.set()
            assert resume.wait(2)
            return late
        def close_late():
            closing.set()
            assert finished.wait(2)
        late.close=close_late
        with patch("desktop.smoke.qt_voice_qa.Capture.start",side_effect=open_late):
            self.assertTrue(self.gate.start(a))
            self.assertTrue(begun.wait(1))
            try:
                worker=self.gate.stop(a)
                self.assertTrue(self.opened[0]["cancelled"].is_set())
                self.assertMatchRelease(a)
                self.assertFalse(self.gate.start(b))
                resume.set()
                self.assertTrue(closing.wait(1))
                self.assertMatchRelease(a)  # Driver returned, yet no listening state.
                self.assertFalse(self.gate.start(b))
            finally:
                resume.set()
                finished.set()
                worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(self.core.timeline.snapshot()["events"],[])
        self.assertEqual(len(self.opened),1)
        self.assertTrue(self.gate.controls(b)[0])
        self.mic=TimedFeed()
        self.assertTrue(self.gate.start(b))
        wait(lambda: self.stage()=="wake")
        self.assertEqual(len(self.opened),2)
        self.gate.stop(b).join(2)

    def test_explicit_stop_or_window_loss_discards_late_decode_before_reopen(self):
        for mode in ("stop","focus","close"):
            with self.subTest(mode=mode):
                owner=object()
                self.mic=TimedFeed()
                self.assertTrue(self.gate.start(owner))
                wait(lambda: self.stage()=="wake")
                self.wake()
                entered,resume=Event(),Event()
                self.fixture.replies.append(("这是不得留存的语音尾稿",entered,resume))
                self.mic.push(12,FOLLOW_SILENT_END)
                self.assertTrue(entered.wait(1))
                before=self.core.timeline.snapshot()
                self.assertEqual(before["events"][-1]["kind"],"speech")
                # Focus/close in Qt call exactly this owner-scoped stop path.
                t=self.gate.stop(owner)
                self.assertTrue(self.opened[-1]["cancelled"].is_set())
                self.assertMatchRelease(owner)
                self.assertFalse(self.gate.start(object()))
                resume.set()
                t.join(2)
                self.assertFalse(t.is_alive())
                self.assertEqual(self.core.timeline.snapshot()["events"],before["events"])
                self.assertIsNone(self.core.snapshot()["voiceDraft"])

    def test_native_witness_loss_suppresses_final_before_gui_poll(self):
        a=Source(self.core,"a"*36,"native-a")
        self.assertTrue(self.gate.start(a,source_live=a.bridge.source_live))
        wait(lambda: self.stage()=="wake")
        self.wake()
        self.assertTrue(a.finish(a.start("atlas","atlas-lake")))
        entered,resume=Event(),Event()
        self.fixture.replies.append(("选这条",entered,resume))
        self.mic.push(12,FOLLOW_SILENT_END)
        self.assertTrue(entered.wait(1))
        fence=self.core.timeline.order_cursor()
        # Native notice can arrive before the next GUI tick. Revoke the
        # witness first, and let the decoder finish before calling GUI stop.
        a.diagnostic.invalidate()
        resume.set()
        wait(lambda: self.stage()=="wake")
        self.assertEqual(self.core.timeline.order_cursor(),fence)
        self.assertNotIn("orderPreview",self.core.snapshot())
        self.gate.stop(a).join(2)
        self.assertFalse(self.gate.start(a,source_live=a.bridge.source_live))

    def test_native_precheck_unavailable_despite_active_Qt_never_opens_capture(self):
        a=Source(self.core,"a"*36,"native-unavailable",available=False)
        # Qt's reported active state and local fixed-document checks are true.
        accepted=qt_source._begin_owned_voice(self.gate,a,a.bridge,a.diagnostic,lambda: True)
        if accepted:
            wait(lambda: bool(self.opened))
            self.gate.stop(a).join(2)
        self.assertEqual(self.opened,[])
        self.assertEqual(self.timings,[])
        self.assertEqual(self.fixture.validations,0)
        self.assertIsNone(accepted)

    def test_changed_Qt_identity_during_native_precheck_never_starts(self):
        a=Source(self.core,"a"*36,"native-a")
        allowed=iter((True,False))
        self.assertIsNone(qt_source._begin_owned_voice(self.gate,a,a.bridge,a.diagnostic,lambda: next(allowed)))
        self.assertEqual(self.opened,[])
        self.assertEqual(self.timings,[])

    def test_release_unknown_prevents_any_new_capture_and_says_so(self):
        a=object()
        def failed_close():
            raise OSError("sensitive driver diagnostic")
        self.mic.close=failed_close
        self.assertTrue(self.gate.start(a))
        wait(lambda: self.stage()=="wake")
        self.gate.stop(a).join(2)
        self.assertTrue(self.gate.release_uncertain())
        self.assertIn("无法确认",self.gate.controls(a)[2])
        self.assertFalse(self.gate.start(object()))
        self.assertEqual(len(self.opened),1)

    def test_model_flag_needs_owned_window_mode_and_unsupported_platform_never_loads_Qt(self):
        with patch.object(qt_source,"_runtime") as runtime:
            with self.assertRaises(SystemExit):
                qt_source.main(["--confirm-source-only","--dataset","atlas","--voice-model-dir","ignored"])
            with patch.object(qt_source.sys,"platform","linux"):
                self.assertEqual(qt_source.main(["--confirm-source-only","--two-window-preview",
                                                 "--voice-model-dir","ignored"]),2)
            runtime.assert_not_called()

    def assertMatchRelease(self, owner):
        enabled, stopping, hint=self.gate.controls(owner)
        self.assertFalse(enabled or stopping)
        self.assertIn("等待驱动关闭", hint)
