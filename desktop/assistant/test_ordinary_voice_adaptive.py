"""Direct source regression with original Capture, Host, owned signed ASR peer.

No physical microphone or real provider. Weak/noisy PCM frames are synthetic
and the official bridge peer verifies the actual raw WAV/hash/receipt.
"""
from desktop.native.test_ordinary_mic_click import NativeClickActualHost
from desktop.voice.test_continuous import wait

class AdaptiveOrdinary(NativeClickActualHost):
    def open_noisy(self,value):
        v=self.host.snapshot(native=True)["voice"]
        self.assertTrue(self.c.native_open_action()(v["captureRevision"]))
        self.assertTrue(wait(lambda:self.c._source._scope is not None))
        for _ in range(8):self.driver.push(self.driver.frame(value))
        self.assertTrue(wait(lambda:self.c._source.diagnostic_view()["validFrames"]>=7))

    def test_actual_quiet_room_weak_speech_below_old_fixed_threshold(self):
        self.open_noisy(20)
        # 190 PCM16 RMS was below the 320 legacy fixed gate.
        self.driver.utterance(190,voiced=15,quiet=38)
        self.settled(1)
        self.assertEqual(len(self.uploads),1)
        v=self.c.capture_view()
        self.assertEqual(v["ordinaryDiagnostic"]["decodeAccepted"],1)
        self.assertEqual(v["ordinaryDiagnostic"]["wireStage"],"validated")
        self.assertEqual(v["ordinaryStage"],"listening")

    def test_actual_fan_noise_does_not_hold_startup_or_endpoint_forever(self):
        self.open_noisy(450)
        self.assertEqual(self.c.capture_view()["stage"],"instruction")
        for _ in range(12):self.driver.push(self.driver.frame(3500))
        for _ in range(28):self.driver.push(self.driver.frame(450))
        self.assertTrue(wait(lambda:self.c._source.diagnostic_view()["validFrames"]>=47))
        self.assertEqual(self.uploads,[]) # no truncated/early task
        self.assertEqual(self.c.capture_view()["ordinaryStage"],"waiting_tail")
        for _ in range(10):self.driver.push(self.driver.frame(450))
        self.settled(1)
        self.assertEqual(len(self.uploads),1)
        self.assertEqual(self.c.capture_view()["ordinaryDiagnostic"]["onsets"],1)

    def test_real_asr_failure_and_host_rejection_are_not_silent(self):
        from unittest.mock import patch
        self.open_noisy(20)
        with patch.object(self.c,"_exchange",side_effect=OSError("fictional fail")):
            self.driver.utterance(3000,voiced=10,quiet=38)
            self.assertTrue(wait(lambda:self.c.capture_view()["ordinaryStage"]=="asr_unconfirmed"))
        self.assertFalse(self.tasks);self.assertFalse(self.uploads)
        self.assertIn("未取得",self.c.capture_view()["hint"])
        self.assertTrue(self.c.capture_view()["active"])
        with patch.object(self.c,"_submit",return_value=False):
            self.driver.utterance(3000,voiced=10,quiet=38)
            self.assertTrue(wait(lambda:self.c.capture_view()["ordinaryStage"]=="host_unaccepted"))
        self.assertEqual(len(self.uploads),1);self.assertEqual(self.tasks,[])
        self.assertTrue(self.c.capture_view()["active"])
        # Same live source accepts a later fresh utterance exactly once.
        self.driver.utterance(3000,voiced=10,quiet=38)
        self.settled(1)
        self.assertEqual(len(self.uploads),2)

    def test_independent_task_stop_keeps_authorized_mic_only_new_utterance_can_enter(self):
        self.open_noisy(20)
        self.driver.utterance(3000,voiced=10,quiet=38);self.settled(1)
        old=self.c._receipt
        self.assertIsNotNone(old)
        v=self.c.capture_view();source=self.c._source
        self.c.task_stopped(confirmed=False,preserve_dialogue=True)
        self.assertFalse(old.current());self.assertIs(self.c._source,source)
        self.assertTrue(self.c.capture_view()["active"])
        self.assertEqual(self.c.capture_view()["captureRevision"],v["captureRevision"])
        self.assertFalse(self.c.native_open_action()(v["captureRevision"])) # already open
        # Real fresh ordered utterance through same Capture/source, new epoch.
        self.driver.utterance(3000,voiced=10,quiet=38);self.settled(2)
        self.assertEqual(len(self.uploads),2);self.assertFalse(old.current())
        self.assertGreater(self.uploads[1]["epoch"],self.uploads[0]["epoch"])
        self.assertEqual(self.driver.device.names().count("open"),1)
        self.assertTrue(self.c.request_capture(False,self.c.capture_view()["captureRevision"]))
        self.assertTrue(self.c.join(2));self.assertTrue(source.release_known)
        self.assertEqual(self.driver.device.names().count("close"),1)

    def test_independent_task_stop_cancels_only_inflight_old_asr_not_native_lease(self):
        import threading
        self.open_noisy(20);self.hold=threading.Event()
        self.driver.utterance(3000,voiced=10,quiet=38)
        self.assertTrue(wait(lambda:len(self.uploads)==1))
        self.c.task_stopped(confirmed=False,preserve_dialogue=True)
        self.hold.set()
        self.assertTrue(wait(lambda:not self.c._source.diagnostic_view()["decodeActive"]))
        self.assertEqual(self.tasks,[])
        self.assertTrue(self.c.capture_view()["active"]);self.assertEqual(self.driver.device.names().count("open"),1)
        self.hold=None
        self.driver.utterance(3000,voiced=10,quiet=38);self.settled(1)
        self.assertEqual(len(self.uploads),2)
