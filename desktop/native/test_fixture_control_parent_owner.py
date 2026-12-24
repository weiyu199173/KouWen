"""Original Scope+SQLite and actual scripted speech source, no real grant."""
import threading
import time
import unittest
from dataclasses import replace
from unittest.mock import patch

from desktop.assistant import visual_progress
from desktop.native import test_takeover_scope_projection as fixture
from desktop.native.muted_status_strip import ResumeMicrophone, can_resume
from desktop.native.takeover_controls import TakeoverAction
from desktop.qa.fixture_control_parent import FixtureControlParentOwner
from desktop.voice.mic import Capture


class FixtureParentOwnerContract(unittest.TestCase):
    # Reuse the exact current scoped Host and scripted timed source fixtures
    # without inheriting or duplicating the old 19 projection tests.
    setUp=fixture.ActualLocalScope.setUp
    tearDown=fixture.ActualLocalScope.tearDown
    wait=fixture.ActualLocalScope.wait
    call=fixture.ActualLocalScope.call
    claim=fixture.ActualLocalScope.claim
    controlled_mic=fixture.ActualLocalScope.controlled_mic
    silence=fixture.ActualLocalScope.silence

    def owner(self,source,token,deadline,*,fixture_only=True):
        return FixtureControlParentOwner(self.h,self.lane,self.attempt,self.scope,self.screen,
            source=source,token=token,deadline=deadline,fixture_only=fixture_only,
            visual_current=lambda:self.open and self.backend.surface.return_value==self.surface,
            visual_closed=lambda:self.closed)

    def actual_claim(self):
        self.claim()
        self.assertTrue(self.record("waiting_model",live=True))

    def end_visual(self,controller):
        self.record("stopped")
        stamp=visual_progress.witness(self.app,self.app.path,project=self.task.project)
        self.assertIn(stamp.view.outcome,("stopped","interrupted"))
        self.assertFalse(controller.projection.finish())  # original visual source still current
        self.open=False;self.closed=True
        self.assertTrue(controller.projection.finish())
        return controller.projection.read_notice()

    def mute(self,controller,source,token):
        first=controller.projection.read_state()
        self.assertIsNotNone(first)
        self.assertTrue(controller.temporary_mute(TakeoverAction(first,"temporary_mute")))
        self.assertFalse(source.current(token))
        self.assertTrue(controller.consume_retired(source,token))
        self.assertFalse(self.withdrawn())
        self.assertTrue(source.join(2))
        state=controller.projection.read_state()
        self.assertIsNotNone(state)
        self.assertIs(state.task,first.task)
        self.assertEqual((state.turn,state.deadline),(first.turn,first.deadline))
        self.assertFalse(controller.temporary_mute(TakeoverAction(first,"temporary_mute")))
        return state

    def test_consumes_original_claim_source_epochs_and_rejects_old_requests(self):
        deadline=min(self.scope.active_until,time.monotonic()+10.)
        with self.controlled_mic(deadline) as (d1,s1,t1,e1):
            with self.assertRaises(PermissionError):self.owner(s1,t1,deadline)
            self.actual_claim()
            with self.assertRaises(PermissionError):self.owner(s1,t1,deadline,fixture_only=False)
            c=self.owner(s1,t1,deadline)
            first=c.projection.read_state()
            self.silence(d1,e1)
            self.assertTrue(s1.current(t1))
            self.assertEqual(c.projection.read_state().serial,first.serial)
            muted=self.mute(c,s1,t1)
            self.assertEqual(muted.microphone,"muted")
            self.assertIs(muted.release_known,True)
            self.assertEqual(d1.device.names().count("close"),1)
            request=TakeoverAction(muted,"resume_microphone")
            ticket=c.begin_resume(request)
            self.assertIsNotNone(ticket)
            self.assertIsNone(c.begin_resume(request))
            self.assertFalse(c.accept_resume(ticket,s1,t1))
        with self.controlled_mic(deadline) as (d2,s2,t2,e2):
            self.assertFalse(c.accept_resume(object(),s2,t2))
            self.assertTrue(c.accept_resume(ticket,s2,t2))
            self.assertFalse(c.accept_resume(ticket,s2,t2))
            self.assertFalse(c.consume_retired(s1,t1))
            state=c.projection.read_state()
            self.assertIsNotNone(state)
            self.assertIs(state.session,first.session)
            self.assertIs(state.task,self.task)
            self.assertEqual((state.turn,state.deadline),(first.turn,deadline))
            self.assertGreater(state.serial,muted.serial)
            self.assertEqual(state.microphone,"recording")
            self.assertIsNone(c.begin_resume(request))
            original_stop=s2.stop
            def stop_after_task_veto(reason="withdrawn"):
                self.assertTrue(self.withdrawn())
                return original_stop(reason)
            with patch.object(s2,"stop",side_effect=stop_after_task_veto):
                self.assertTrue(c.withdraw_parent())
            self.assertFalse(c.withdraw_parent())
            self.assertTrue(s2.join(2))
            self.assertIs(s2.release_known,True)
            self.assertTrue(self.withdrawn())
            self.assertIsNone(c.projection.read_state())
            self.assertIsNone(c.projection.read_notice())
            self.assertFalse(c.accept_resume(ticket,s2,t2))

    def test_observed_visual_loss_rejects_old_pending_resume_even_after_return(self):
        deadline=min(self.scope.active_until,time.monotonic()+10.)
        with self.controlled_mic(deadline) as (d1,s1,t1,e1):
            self.actual_claim()
            c=self.owner(s1,t1,deadline)
            muted=self.mute(c,s1,t1)
            ticket=c.begin_resume(TakeoverAction(muted,"resume_microphone"))
            self.assertIsNotNone(ticket)
            self.open=False  # old visual owner has lost its current witness
            self.assertIsNone(c.projection.read_state())
            self.open=True
            self.assertIsNone(c.projection.read_state())  # old native binding permanently retired
        with self.controlled_mic(deadline) as (d2,s2,t2,e2):
            # A test source is explicitly opened by this test and cleaned by
            # its context. The old owner must not adopt it using its old ticket.
            self.assertFalse(c.accept_resume(ticket,s2,t2))
            self.assertTrue(c.withdraw_parent())

    def test_actual_scripted_release_failure_blocks_resume_not_exact_stop(self):
        deadline=min(self.scope.active_until,time.monotonic()+10.)
        # Unknown physical close deliberately leaves a process slot held.
        # Isolate that existing contract to a fixture-owned lock; never
        # unlock a real or uncertain device slot, nor start a new source.
        with patch.object(Capture,"_active",threading.Lock()):
            with self.controlled_mic(deadline) as (driver,source,token,events):
                self.actual_claim()
                c=self.owner(source,token,deadline)
                driver.device.fail_close=True
                unknown=self.mute(c,source,token)
                self.assertIs(source.release_known,False)
                self.assertEqual(unknown.microphone,"unknown")
                self.assertIs(unknown.release_known,False)
                self.assertIsNone(c.begin_resume(TakeoverAction(unknown,"resume_microphone")))
                wrong=replace(unknown,task=replace(self.task))
                self.assertFalse(c.stop_operation(TakeoverAction(wrong,"stop_operation")))
                self.assertTrue(c.stop_operation(TakeoverAction(unknown,"stop_operation")))
                self.assertTrue(self.withdrawn())
                self.assertIsNone(c.projection.read_state())
                notice=self.end_visual(c)
                self.assertIsNotNone(notice)
                self.assertEqual(notice.microphone,"unknown")
                self.assertFalse(can_resume(notice))
                self.assertIsNone(c.begin_resume(ResumeMicrophone(notice)))
                self.assertEqual(driver.device.names().count("open"),1)
                self.assertEqual(driver.device.names().count("close"),1)

    def test_stop_cancels_pending_resume_but_parent_can_request_fresh_after_end(self):
        deadline=min(self.scope.active_until,time.monotonic()+10.)
        with self.controlled_mic(deadline) as (driver,source,token,events):
            self.actual_claim()
            c=self.owner(source,token,deadline)
            muted=self.mute(c,source,token)
            ticket=c.begin_resume(TakeoverAction(muted,"resume_microphone"))
            self.assertIsNotNone(ticket)
            resuming=c.projection.read_state()
            self.assertEqual(resuming.microphone,"resuming")
            self.assertTrue(c.stop_operation(TakeoverAction(resuming,"stop_operation")))
            self.assertFalse(c.accept_resume(ticket,source,token))
            self.assertIsNone(c.projection.read_state())
            notice=self.end_visual(c)
            self.assertTrue(can_resume(notice))
            next_ticket=c.begin_resume(ResumeMicrophone(notice))
            self.assertIsNotNone(next_ticket)
            self.assertIsNot(next_ticket,ticket)
            self.assertEqual(driver.device.names().count("open"),1)
            self.assertFalse(source.current(token))
            self.assertTrue(c.withdraw_parent())
            self.assertFalse(c.accept_resume(next_ticket,source,token))
            self.assertIsNone(c.projection.read_notice())

    def test_external_source_retire_vetoes_and_exact_original_stop(self):
        deadline=min(self.scope.active_until,time.monotonic()+10.)
        with self.controlled_mic(deadline) as (driver,source,token,events):
            self.actual_claim()
            c=self.owner(source,token,deadline)
            old=c.projection.read_state()
            self.assertIsNotNone(old)
            self.assertTrue(source.stop("capture_failed"))
            self.assertIsNone(c.projection.read_state())  # before owner worker consumes retirement
            self.assertFalse(c.stop_operation(TakeoverAction(old,"stop_operation")))
            self.assertTrue(c.consume_retired(source,token))
            self.assertTrue(self.withdrawn())
            self.assertFalse(c.consume_retired(source,token))
            self.assertIsNone(c.projection.read_notice())

    def test_full_withdraw_does_not_stop_successor_revision(self):
        deadline=min(self.scope.active_until,time.monotonic()+10.)
        with self.controlled_mic(deadline) as (driver,source,token,events):
            self.actual_claim()
            c=self.owner(source,token,deadline)
            original=c.projection.read_state()
            with self.h.lock:
                self.assertTrue(self.h._ask_dsh_locked("另一个虚构目标",revise=self.task,source="voice",fresh=True))
            self.wait(lambda:self.h.phase=="done")
            successor=self.h._dsh_task
            self.assertEqual(successor.task_id,self.task.task_id)
            self.assertEqual(successor.revision,self.task.revision+1)
            self.assertIsNone(c.projection.read_state())
            self.assertFalse(c.stop_operation(TakeoverAction(original,"stop_operation")))
            self.assertFalse(c.withdraw_parent())  # old exact Stop is not confirmed, no successor affected
            self.assertIs(self.h._dsh_task,successor)
            self.assertTrue(source.join(2));self.assertFalse(source.current(token))


if __name__=="__main__":unittest.main()
