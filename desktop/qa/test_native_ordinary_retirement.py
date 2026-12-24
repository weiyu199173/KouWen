"""Reproduce two first-preview-only outcomes with exact original software.
Synthetic driver, synthetic approval/key, two guarded official symbols
redirected only to owned TLS loopback before connection; no real device/API.
"""
from threading import Event
from unittest.mock import patch
import shutil
import unittest

from desktop.assistant.ordinary_asr_official import OfficialAsrAccess
from desktop.qa.native_ordinary_cloud_dsh import OrdinaryAudioWorker
from desktop.qa import test_native_ordinary_direct_official as fixture
from desktop.voice.controller import FOLLOW_SILENT_END,MAX_FRAMES
from desktop.voice.test_continuous import wait


@unittest.skipUnless(shutil.which("openssl"),"owned TLS requires openssl")
class DirectRetirement(unittest.TestCase):
    prepare=fixture.DirectOfficialGate.prepare
    frames=fixture.DirectOfficialGate.frames

    def exercise(self,scenario):
        self.prepare()
        worker=OrdinaryAudioWorker(self.session,self.source,self.approval,self.owner)
        entered,release=Event(),Event()
        actual=OfficialAsrAccess.send_snapshot
        self.addCleanup(lambda:(release.set(),worker.stop(3)))
        def held(access,owner,snapshot):
            result=actual(access,owner,snapshot)
            if not snapshot.complete:
                report=access.report()
                self.assertEqual((report["attempts"],report["validated"],report["uploadFrames"],
                                  report["lastHttpStatus"]),(1,1,34,200))
                entered.set()
                if not release.wait(8):raise AssertionError("held prefix timed out")
            return result
        with patch.object(OfficialAsrAccess,"send_snapshot",held):
            self.assertTrue(worker.start())
            self.assertTrue(self.h.command(dict(kind="voice_capture",enabled=True,captureRevision=1)))
            self.assertTrue(wait(lambda:self.session.view()["sourceOpened"] and self.session.view()["awake"]))
            self.frames([0]*(FOLLOW_SILENT_END+6))
            self.assertTrue(wait(lambda:worker.report()["source_proof_bound"]))
            self.frames([3100]*40)
            self.assertTrue(entered.wait(3),worker.report())
            if scenario=="too_long":
                self.frames([3100]*(MAX_FRAMES+5-40))
                self.assertTrue(wait(lambda:self.source.diagnostic_view()["incompleteReason"]=="too_long"))
            else:
                self.frames([0]*(FOLLOW_SILENT_END+2))
                self.assertTrue(wait(lambda:self.source.diagnostic_view()["segments"]==1))
                self.frames([3100]*5)
                self.assertTrue(wait(lambda:self.source.diagnostic_view()["onsets"]==2))
            self.assertTrue(wait(lambda:self.source._ordinary_lane._reason=="source_changed"))
            release.set()
            self.assertTrue(worker._done.wait(3),worker.report())
            self.assertTrue(self.source.join(3));self.assertIs(self.source.release_known,True)
            report=worker.report();wire=report["asr"]
            self.assertEqual(report["audio_worker_failure"],"audio_scope_retired")
            self.assertEqual(report["failure_stage"],"waiting_after_prefix")
            self.assertEqual(report["worker_exit_reason"],"failure")
            diagnostic=report["source_at_first_failure"]
            expected="incomplete_after_prefix" if scenario=="too_long" else "new_onset_after_final"
            self.assertEqual(diagnostic["directLaneRetireKind"],expected)
            self.assertTrue(diagnostic["directPrefixPublished"] and diagnostic["directPrefixTaken"])
            self.assertFalse(diagnostic["directFinalTaken"])
            self.assertEqual(diagnostic["directFinalPublished"],scenario!="too_long")
            times=report["worker_stage_elapsed_ms"]
            observed=[times[k] for k in ("proof_taken","proof_bound","prefix_taken","prefix_returned","failure","exit")]
            self.assertTrue(all(type(v) is int and 0<=v<=180000 for v in observed))
            self.assertEqual(observed,sorted(observed))
            self.assertIsNone(times["final_taken"]);self.assertIsNone(times["host_handoff"])
            self.assertFalse(report["complete_handed_to_original_host"])
            self.assertEqual((wire["attempts"],wire["validated"],wire["uploadFrames"],
                              wire["roundedUploadSeconds"],wire["lastHttpStatus"]),(1,1,34,2,200))
            self.assertTrue(wire["retired"]);self.assertTrue(wire["drained"])
            self.assertEqual(self.access.report()["bound_turns"],0)
            self.assertEqual(self.model_plans,[]);self.assertEqual(len(self.asr_plans),1)
            self.assertEqual(self.session.view()["localFinals"],0)
            self.assertEqual(self.source.diagnostic_view()["decodeStarted"],0)
            return self.source.diagnostic_view()

    def test_long_speech_invalidates_a_validated_prefix(self):
        d=self.exercise("too_long")
        self.assertEqual((d["onsets"],d["segments"],d["incompleteReason"]),(1,0,"too_long"))
        self.assertEqual(d["directLaneRetireKind"],"incomplete_after_prefix")
        self.assertTrue(d["directPrefixPublished"] and d["directPrefixTaken"])
        self.assertFalse(d["directFinalPublished"] or d["directFinalTaken"])
        self.assertIs(type(d["sourceElapsedMs"]),int)
        self.assertGreaterEqual(d["sourceElapsedMs"],0);self.assertLess(d["sourceElapsedMs"],30000)

    def test_pause_then_onset_retires_ready_final_before_worker_takes_it(self):
        d=self.exercise("new_onset")
        self.assertEqual((d["onsets"],d["segments"],d["incompleteReason"]),(2,1,None))
        self.assertEqual(d["directLaneRetireKind"],"new_onset_after_final")
        self.assertTrue(d["directPrefixPublished"] and d["directPrefixTaken"] and d["directFinalPublished"])
        self.assertFalse(d["directFinalTaken"])
        self.assertIs(type(d["sourceElapsedMs"]),int)
        self.assertGreaterEqual(d["sourceElapsedMs"],0);self.assertLess(d["sourceElapsedMs"],30000)


if __name__=="__main__":unittest.main()
