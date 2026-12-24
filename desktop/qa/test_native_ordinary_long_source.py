"""Original Capture/Host long profile with synthetic PCM and owned TLS only.

The fixed official symbols are replaced before any connection; the native
mint/key are synthetic test objects, not an actual user grant. No hardware,
user content, actual service, model or native window.
"""
from threading import Event
from unittest.mock import patch
import shutil
import time
import unittest

from desktop.assistant.ordinary_audio_consent import OrdinaryAudioApproval
from desktop.qa.native_ordinary_cloud_dsh import OrdinaryAudioWorker
from desktop.qa import test_native_ordinary_direct_official as fixture
from desktop.voice.mic import Capture,MicrophoneUnavailable
from desktop.voice.test_continuous import Driver,wait


@unittest.skipUnless(shutil.which("openssl"),"owned TLS requires openssl")
class LongDirectSource(unittest.TestCase):
    frames=fixture.DirectOfficialGate.frames

    def prepare(self,*,prefix=True,rate=44100):
        # Exactly the new actual class and distinct native-shaped long
        # profile. Only the existing fixture's constructor call is selected.
        def make(*args,**kwargs):
            return OrdinaryAudioApproval(*args,**kwargs,profile="long")
        def scripted(case,*,rate=None,ordered=False):
            return Driver(case,self._test_rate,ordered=ordered)
        self._test_rate=rate
        with patch.object(fixture,"OrdinaryAudioApproval",side_effect=make),patch.object(fixture,"Driver",side_effect=scripted):
            fixture.DirectOfficialGate.prepare(self,prefix=prefix)
        self.assertEqual(self.approval.profile,"long")
        self.worker=OrdinaryAudioWorker(self.session,self.source,self.approval,self.owner)
        self.addCleanup(self.worker.stop,3)
        self.assertEqual(self.driver.device.names(),[])
        # Generic longer start cannot use the direct cap, nor open a device.
        with self.assertRaises(ValueError):
            Capture.start(authorized=True,seconds=60,request_deadline=time.monotonic()+60)
        self.assertEqual(self.driver.device.names(),[])

    def start(self):
        self.assertTrue(self.worker.start())
        self.assertTrue(self.h.command(dict(kind="voice_capture",enabled=True,captureRevision=1)))
        self.assertTrue(wait(lambda:self.session.view()["sourceOpened"] and self.session.view()["awake"]))
        self.assertTrue(30<self.session.view()["remainingSeconds"]<=60)
        self.assertTrue(self.source._ordinary_capture_started)
        self.assertEqual(self.source._capture._seconds,60)
        self.assertTrue(self.source._capture._ordered_direct_only)
        self.assertFalse(self.source._capture._ordered_wake_only)
        with self.assertRaises(MicrophoneUnavailable):self.source._capture.arm_timed()
        self.frames([0]*30)
        self.assertTrue(wait(lambda:self.worker.report()["source_proof_bound"]),self.worker.report())

    def to_actual_quiet(self,count):
        current=self.source.diagnostic_view()["consecutiveQuiet"]
        # Wait for the original reader after each bounded new callback.
        # Prior voiced input may still shape the first output via FIR.
        for _ in range(count+3):
            if current>=count:break
            before=self.source.diagnostic_view()["validFrames"]
            self.frames([0])
            self.assertTrue(wait(lambda:self.source.diagnostic_view()["validFrames"]>before))
            current=self.source.diagnostic_view()["consecutiveQuiet"]
        self.assertEqual(current,count)

    def wait_prefix(self):
        self.assertTrue(wait(lambda:self.worker.report()["asr"]["validated"]==1,4),self.worker.report())
        self.assertEqual(self.worker.report()["asr"]["uploadFrames"],34)

    def hold_final(self):
        entered,release=Event(),Event()
        original=self.asr_server.respond
        def respond(h,n):
            if n>34:
                entered.set()
                if not release.wait(6):return
            original(h,n)
        self.asr_server.respond=respond
        self.addCleanup(release.set)
        return entered,release

    def finished(self):
        def check():
            if self.session.view()["naturalReplies"]==1:return True
            self.frames([0]);return False
        self.assertTrue(wait(check,4),self.worker.report())

    def test_natural_long_pause_hard_endpoint_then_later_sound_never_second_segment(self):
        self.prepare();self.start()
        entered,release=self.hold_final()
        self.frames([3100]*150);self.wait_prefix()
        # 1.02s is a real natural pause, over the old 0.9s but strictly
        # below the new 1.5s end: no final/no additional ASR/one ordinal.
        self.assertTrue(wait(lambda:self.source.diagnostic_view()["validFrames"]>=180))
        self.to_actual_quiet(34)
        d=self.source.diagnostic_view()
        self.assertEqual((d["onsets"],d["segments"]),(1,0))
        self.assertFalse(d["directFinalPublished"])
        self.assertEqual(self.worker.report()["asr"]["attempts"],1)
        before=self.source.diagnostic_view()["validFrames"]
        self.frames([3200]*170)
        self.assertTrue(wait(lambda:self.source.diagnostic_view()["validFrames"]>=before+170))
        self.to_actual_quiet(49)
        self.assertFalse(self.source.diagnostic_view()["directFinalPublished"])
        self.frames([0])
        self.assertTrue(entered.wait(4),self.worker.report())
        self.assertTrue(self.source.diagnostic_view()["directFinalTaken"])
        # A distinct later sound while this actual final POST waits must
        # not replace the first hard-sealed utterance or generate new PCM.
        self.frames([4300]*40)
        self.assertTrue(wait(lambda:self.driver.index==self.driver.scheduled))
        d=self.source.diagnostic_view()
        self.assertEqual((d["onsets"],d["segments"],d["readerStage"]),(1,1,"direct_sealed"))
        self.assertEqual(d["hardFinalQuietFrames"],50)
        self.assertTrue(0<=d["lastVoicedElapsedMs"]<=d["hardFinalPublishedElapsedMs"]<=60000)
        self.assertIsNone(d["directLaneRetireKind"])
        self.assertEqual(self.worker.report()["asr"]["attempts"],2)
        self.assertGreater(len(self.asr_server.received[1]),245*960)
        self.assertTrue(self.asr_server.received[1].startswith(self.asr_server.received[0]))
        self.assertEqual(len(self.asr_server.received[0]),34*960)
        release.set()
        self.finished()
        self.assertEqual(len(self.asr_plans),2);self.assertEqual(len(self.model_plans),1)
        self.assertTrue(self.worker.report()["complete_handed_to_original_host"])
        self.assertEqual(self.source.diagnostic_view()["onsets"],1)

    def test_true_tail_at_exact_long_cap_keeps_all_voiced_pcm_once(self):
        self.prepare(prefix=False,rate=16000);self.start()
        self.frames([3100]*666)
        self.assertTrue(wait(lambda:self.source.diagnostic_view()["voicedFrames"]>=666,6))
        self.assertFalse(self.source.diagnostic_view()["directFinalPublished"])
        self.frames([0]*50)
        self.finished()
        wire=self.worker.report()["asr"]
        self.assertEqual((wire["attempts"],wire["validated"],wire["uploadFrames"],
                          wire["roundedUploadSeconds"]),(1,1,666,20))
        self.assertEqual(len(self.asr_server.received[0]),666*960)
        self.assertEqual(self.source.diagnostic_view()["incompleteCount"],0)

    def test_prefix_opportunity_with_too_few_voiced_frames_is_not_retried_later(self):
        self.prepare(rate=16000);self.start()
        self.frames(([3100]+[0]*15)*3)
        self.assertTrue(wait(lambda:self.source.diagnostic_view()["validFrames"]>=78))
        self.assertEqual(self.source.diagnostic_view()["voicedFrames"],3)
        self.assertFalse(self.source.diagnostic_view()["directPrefixPublished"])
        self.assertEqual(self.worker.report()["asr"]["attempts"],0)
        self.frames([3100]*80+[0]*50)
        self.finished()
        self.assertEqual((len(self.asr_plans),len(self.model_plans)),(1,1))
        self.assertFalse(self.source.diagnostic_view()["directPrefixPublished"])
        self.assertTrue(self.source.diagnostic_view()["directFinalTaken"])

    def test_oversized_long_speech_never_submits_a_truncated_complete(self):
        self.prepare();self.start()
        self.frames([3100]*100);self.wait_prefix()
        self.frames([3100]*567)
        self.assertTrue(wait(lambda:self.worker.report()["audio_worker_failure"]=="audio_scope_retired",6))
        self.assertTrue(self.source.join(3))
        d=self.source.diagnostic_view()
        self.assertEqual(d["incompleteReason"],"too_long")
        self.assertFalse(d["directFinalPublished"])
        self.assertEqual(self.worker.report()["asr"]["attempts"],1)
        self.assertEqual(self.model_plans,[])
        self.assertFalse(self.worker.report()["complete_handed_to_original_host"])

    def test_hard_sealed_held_final_still_obeys_original_mute(self):
        self.prepare(prefix=False);self.start()
        entered,release=self.hold_final()
        self.frames([3100]*300+[0]*53)
        self.assertTrue(entered.wait(4),self.worker.report())
        self.assertTrue(self.source.diagnostic_view()["directFinalTaken"])
        self.assertTrue(self.h.command(dict(kind="voice_capture",enabled=False,captureRevision=self.session.capture_view()["captureRevision"])))
        release.set()
        self.assertTrue(self.source.join(3))
        self.assertTrue(self.worker._done.wait(3))
        self.assertIs(self.source.release_known,True)
        self.assertFalse(self.worker.report()["complete_handed_to_original_host"])
        self.assertEqual(self.model_plans,[])
        self.assertEqual(len(self.asr_plans),1)


if __name__=="__main__":unittest.main()
