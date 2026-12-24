"""Original long source and accepted original DSH task lifetime, TLS fixture.

The time offsets inject software deadline crossings only. All audio,
credentials and Native-shaped consent synthetic; official HTTPS symbols map
to owned numeric 127 TLS before connection. No actual microphone, API or data.
"""
from threading import Event,Lock,Thread
from unittest.mock import patch
import shutil,time,unittest

from desktop.qa import test_native_ordinary_long_source as long_fixture
from desktop.qa import test_native_ordinary_direct_official as official_fixture
from desktop.voice.mic import Capture
from desktop.voice.test_continuous import wait


@unittest.skipUnless(shutil.which("openssl"),"owned TLS requires openssl")
class DirectTaskHandoff(unittest.TestCase):
    prepare=long_fixture.LongDirectSource.prepare
    start=long_fixture.LongDirectSource.start
    frames=long_fixture.LongDirectSource.frames

    def held_model(self):
        entered,release=Event(),Event()
        actual=official_fixture.DirectOfficialModel.do_POST
        def held(handler):
            entered.set()
            if release.wait(6):actual(handler)
        self.enterContext(patch.object(official_fixture.DirectOfficialModel,"do_POST",held))
        self.addCleanup(release.set)
        return entered,release

    def accepted(self):
        self.prepare(prefix=False)
        entered,release=self.held_model()
        self.start()
        self.frames([3100]*100+[0]*53)
        self.assertTrue(entered.wait(4),self.worker.report())
        self.assertTrue(wait(lambda:self.session.view()["naturalAcceptedTurns"]==1))
        self.assertEqual(len(self.model_plans),1)
        self.assertIsNotNone(self.h._dsh_task)
        self.assertIsNotNone(self.h._local_reply)
        self.assertEqual(self.access.report()["bound_turns"],1)
        self.assertTrue(self.worker.report()["complete_handed_to_original_host"])
        # Crucial: actual known hardware release *before* the real guarded
        # model request, no current audio source or possible new grant.
        self.assertTrue(self.source.join(1))
        self.assertIs(self.source.release_known,True)
        self.assertEqual(self.source.reason,"complete_released")
        self.assertFalse(self.source.current(self.source._token,1))
        self.assertIsNone(self.source._capture)
        self.assertEqual(self.driver.device.names().count("close"),1)
        self.assertTrue(self.worker.report()["asr"]["retired"])
        self.assertTrue(self.worker.report()["asr"]["drained"])
        self.assertEqual(self.session.view()["ordinaryTaskCaptureRelease"],"known")
        self.assertFalse(self.session.view()["listening"])
        self.assertFalse(self.session.capture_view()["active"])
        self.assertIsNone(self.source.take_ordinary_audio_snapshot(self.owner,self.source._ordinary_proof))
        # Actual Host view (not a made-up DOM fact) must keep its exact
        # budget and SDK stage projection after the microphone released.
        view=self.h.snapshot();fact=view["dshTextTurn"];budget=view["dshNaturalBudget"]
        self.assertEqual((budget["taskId"],budget["revision"],budget["turn"]),
                         (fact["taskId"],fact["revision"],fact["turn"]))
        self.assertEqual(fact["status"],"waiting")
        self.assertEqual((budget["acceptedTurns"],budget["boundTurns"],budget["messagesAttempted"],
                         budget["messagesValidated"]),(1,1,1,0))
        return release

    def reply(self,release):
        task=self.h._dsh_task
        release.set()
        self.assertTrue(wait(lambda:self.session.view()["naturalReplies"]==1,4),self.worker.report())
        self.assertIs(self.h._dsh_completed,task)
        self.assertEqual(len(self.model_plans),1)
        self.assertEqual(len(self.asr_plans),1)
        self.assertTrue(self.approval.is_current(self.owner))
        self.assertEqual(self.source.diagnostic_view()["directLaneRetireKind"],"normal_release")
        view=self.h.snapshot();fact=view["dshTextTurn"];budget=view["dshNaturalBudget"]
        self.assertEqual((budget["taskId"],budget["revision"],budget["turn"]),
                         (fact["taskId"],fact["revision"],fact["turn"]))
        self.assertEqual(fact["status"],"reply")
        self.assertEqual((budget["acceptedTurns"],budget["boundTurns"],budget["messagesAttempted"],
                         budget["messagesValidated"]),(1,1,1,1))

    def test_original_source_deadline_after_task_admission_no_longer_discards_model_return(self):
        release=self.accepted()
        deadline=self.source._deadline
        self.source._clock=lambda:deadline+.01
        self.reply(release)

    def test_original_host_capture_window_after_task_admission_no_longer_discards_model_return(self):
        release=self.accepted()
        deadline=self.session._request_until
        self.session._clock=lambda:deadline+.01
        self.reply(release)

    def test_unknown_close_before_model_wire_never_authorizes_handoff(self):
        self.enterContext(patch.object(Capture,"_active",Lock()))
        self.prepare(prefix=False);self.start()
        self.driver.device.fail_close=True
        self.frames([3100]*100+[0]*53)
        self.assertTrue(wait(lambda:self.session.view()["naturalAcceptedTurns"]==1,3))
        self.assertTrue(self.source.join(3))
        self.assertIs(self.source.release_known,False)
        self.assertTrue(wait(lambda:not self.approval.is_current(self.owner)))
        self.assertEqual(self.model_plans,[])
        self.assertEqual(self.session.view()["naturalReplies"],0)
        self.assertIsNone(self.h._dsh_completed)
        self.assertEqual(self.driver.device.names().count("close"),1)
        self.assertTrue(Capture._active.locked())

    def test_explicit_mute_after_normal_release_still_vetoes_held_reply(self):
        release=self.accepted()
        self.assertTrue(self.h.command(dict(kind="voice_capture",enabled=False,
            captureRevision=self.session.capture_view()["captureRevision"])))
        release.set()
        self.assertTrue(self.session.join(3))
        self.assertFalse(self.approval.is_current(self.owner))
        self.assertEqual(self.session.view()["naturalReplies"],0)
        self.assertIsNone(self.h._dsh_completed)

    def test_exact_stop_after_normal_release_still_vetoes_held_reply(self):
        release=self.accepted()
        task=self.h._dsh_task
        self.assertTrue(self.h.command(dict(kind="dsh_stop",taskId=task.task_id,revision=task.revision)))
        release.set()
        self.assertTrue(self.session.join(3))
        self.assertFalse(self.approval.is_current(self.owner))
        self.assertEqual(self.session.view()["naturalReplies"],0)
        self.assertIsNone(self.h._dsh_completed)

    def held_driver_close(self):
        entered,release=Event(),Event()
        actual=Capture.close
        def held(capture):
            entered.set()
            if not release.wait(5):raise AssertionError("fixture close not released")
            return actual(capture)
        self.enterContext(patch.object(Capture,"close",held))
        self.addCleanup(release.set)
        return entered,release

    def test_explicit_mute_during_held_physical_close_is_immediate_and_never_sends(self):
        self.prepare(prefix=False)
        entered,release=self.held_driver_close()
        self.start();self.frames([3100]*100+[0]*53)
        self.assertTrue(entered.wait(3))
        self.assertEqual(self.session.view()["ordinaryTaskCaptureRelease"],"pending")
        self.assertEqual(self.model_plans,[])
        done=Event();accepted=[]
        def mute():
            accepted.append(self.h.command(dict(kind="voice_capture",enabled=False,
                captureRevision=self.session.capture_view()["captureRevision"])))
            done.set()
        t=Thread(target=mute,daemon=True);t.start()
        try:
            self.assertTrue(done.wait(1))
            self.assertEqual(accepted,[True]);self.assertFalse(self.approval.is_current(self.owner))
            self.assertEqual(self.model_plans,[])
        finally:release.set();t.join(2)
        self.assertTrue(self.source.join(3));self.assertIs(self.source.release_known,True)
        self.assertEqual(self.session.view()["naturalReplies"],0)

    def test_capture_deadline_crossing_during_normal_close_still_waits_for_known_release(self):
        self.prepare(prefix=False)
        entered,release=self.held_driver_close()
        self.start();self.frames([3100]*100+[0]*53)
        self.assertTrue(entered.wait(3))
        self.assertEqual(self.model_plans,[])
        self.assertTrue(wait(lambda:self.session.view()["naturalAcceptedTurns"]==1))
        source_limit=self.source._deadline;host_limit=self.session._request_until
        self.source._clock=lambda:source_limit+.01
        self.session._clock=lambda:host_limit+.01
        release.set()
        self.assertTrue(wait(lambda:self.session.view()["naturalReplies"]==1,4),self.worker.report())
        self.assertTrue(self.source.join(1));self.assertIs(self.source.release_known,True)
        self.assertEqual(len(self.model_plans),1)
        self.assertEqual(self.source.reason,"complete_released")

    def test_original_total_batch_deadline_is_not_extended(self):
        release=self.accepted()
        self.session._clock=lambda:self.approval.deadline+.01
        self.assertTrue(self.session.join(3))
        release.set()
        self.assertFalse(self.approval.is_current(self.owner))
        self.assertEqual(self.session.view()["naturalReplies"],0)
        self.assertIsNone(self.h._dsh_completed)


if __name__=="__main__":unittest.main()
