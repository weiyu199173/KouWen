"""Actual original Host, private scope grant, and SQLite visual claim.

All backing devices and future parent-owner facts are explicit fixture
substitutes. No window, API, mic, synthetic OS input or production activation.
"""
from contextlib import nullcontext
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
import time
import unittest
from unittest.mock import Mock, patch
from PIL import Image

from desktop.assistant import Assistant, visual_progress
from desktop.dsh_visual.native import ForegroundScreen, Surface
from desktop.dsh_visual.pet_scope import ScopeAccess, Platform, BoundScreen, live
from desktop.dsh_visual.scope_relay import DeepSeekReceiver, LoopbackReceiver
from desktop.host import Host
from desktop.test_dsh_delegation_flow import Gateway
from .takeover_scope_projection import ControlParentView, TakeoverScopeProjection
from .takeover_controls import TakeoverAction
from .muted_status_strip import ResumeMicrophone, can_resume


class ActualLocalScope(unittest.TestCase):
    def setUp(self):
        root=Path(self.enterContext(TemporaryDirectory()))
        self.app=Assistant(root/"state.sqlite3")
        self.plat=Platform();self.plat.focus_delay=0
        self.surface=Surface(42,800,600,1,5,31)
        self.backend=Mock()
        self.backend.surface.return_value=self.surface
        self.backend.grab.side_effect=lambda _:Image.new("RGB",(800,600))
        self.plat.open=lambda:ForegroundScreen(self.backend)
        self.plat.screen_lease=nullcontext
        # Construct the existing real receiver type purely for input-scope
        # policy matching, but forbid every possible actual model/relay call.
        self.plat.destination=DeepSeekReceiver("test-only-no-real-provider")
        self.api_block=self.enterContext(patch.object(DeepSeekReceiver,"model",side_effect=AssertionError("no provider")))
        self.h=Host(self.app,dsh=Gateway(),dsh_project_name="public-fixture",
                    scope_access=ScopeAccess(self.plat,frozenset({"input"})))
        self.addCleanup(self.h.begin_shutdown)
        with self.h.lock:
            self.assertTrue(self.h._ask_dsh_locked("虚构语音目标",source="voice",fresh=True))
        self.wait(lambda:self.h.phase=="done")
        self.task=self.h._dsh_task
        self.lane=self.h._pet_preview
        self.base={"taskId":self.task.task_id,"revision":self.task.revision}
        offer=self.lane.command(self.h,{"kind":"dsh_preview_prepare",**self.base})
        self.base["offerId"]=offer["previewOffer"]["offerId"]
        self.assertEqual(self.call("dsh_preview_start"),{})
        self.wait(lambda:self.lane.attempt.status=="awaiting_permissions")
        result=self.call("dsh_scope_prepare",mode="input")
        self.attempt=self.lane.attempt;self.scope=self.attempt.scope
        self.scope_id=result["permissionScope"]["scopeId"]
        self.wait(lambda:self.scope.phase=="offered")
        # Original grant command is actually used, but its worker is not
        # launched; we independently enter the exact original BoundScreen
        # seam and true begin_linked ledger below without any model/device POST.
        with patch("desktop.dsh_visual.pet_scope.launch") as queued:
            self.assertEqual(self.call("dsh_scope_grant",scopeId=self.scope_id),{})
            queued.assert_called_once()
        self.assertTrue(self.scope.used)
        self.open=True;self.closed=False
        self.screen=BoundScreen(ForegroundScreen(self.backend),self.surface,
                                lambda:live(self.lane,self.h,self.attempt,self.scope),
                                True,lambda:True,lambda:True,lambda:None)
        self.parent=ControlParentView(object(),self.app,self.h._visual_selection,object(),
            self.surface,self.task,self.scope,object(),1,time.monotonic()+60,True,True,None,
            False,True,"recording",False)

    def wait(self,predicate):
        end=time.monotonic()+2
        while time.monotonic()<end:
            if predicate():return
            time.sleep(.01)
        self.fail("original local scope did not settle")

    def call(self,kind,**extra):
        return self.lane.command(self.h,{"kind":kind,**self.base,**extra})

    def claim(self):
        rec,withdrawn,fence=visual_progress.begin_linked(self.app,self.task)
        self.screen.effect_gate=fence
        self.record,self.withdrawn=rec,withdrawn

    def adapter(self):
        return TakeoverScopeProjection(self.h,self.lane,self.attempt,self.scope,self.screen,
            read_parent=lambda:self.parent,
            source_current=lambda:self.open and self.backend.surface.return_value==self.surface,
            source_closed=lambda:self.closed)

    def change_parent(self,**changes):
        self.parent=replace(self.parent,version=self.parent.version+1,**changes)

    def tearDown(self):
        self.backend.grab.assert_not_called()
        self.backend.send.assert_not_called()
        self.api_block.assert_not_called()

    def test_used_scope_not_enough_without_actual_claim(self):
        self.assertEqual(self.scope.phase,"accepted")
        with self.assertRaises(PermissionError):self.adapter()
        self.claim()
        self.assertTrue(self.record("waiting_model",live=True))
        p=self.adapter()
        self.assertEqual(p.read_state().phase,"waiting")
        self.assertIs(p.read_state().task,self.task)
        self.assertEqual(p.read_state().turn,visual_progress.witness(
            self.app,self.app.path,project=self.task.project).view.serial)

    def test_no_text_only_fixture_or_unapproved_parent_projection(self):
        self.claim()
        real=self.plat.destination
        self.plat.destination=self.scope.destination=LoopbackReceiver(12345)
        with self.assertRaises(PermissionError):self.adapter()
        self.plat.destination=self.scope.destination=real
        self.change_parent(authorized=False)
        with self.assertRaises(PermissionError):self.adapter()

    def test_after_scope_discard_old_gestures_cannot_resume_or_stop(self):
        self.claim();p=self.adapter();state=p.read_state()
        self.assertTrue(p.validates(TakeoverAction(state,"stop_operation")))
        self.assertTrue(p.validates(TakeoverAction(state,"temporary_mute")))
        self.assertEqual(self.call("dsh_scope_discard",scopeId=self.scope_id),{})
        self.assertIsNone(p.read_state())
        self.assertFalse(p.validates(TakeoverAction(state,"stop_operation")))
        self.assertIsNone(p.read_notice())

    def test_owner_source_and_stale_serial_gates(self):
        self.claim();p=self.adapter();state=p.read_state()
        self.change_parent(microphone="muted",release_known=True,capture_epoch=object())
        muted=p.read_state()
        self.assertEqual(muted.serial,state.serial+1)
        self.assertFalse(p.validates(TakeoverAction(state,"temporary_mute")))
        self.assertTrue(p.validates(TakeoverAction(muted,"resume_microphone")))
        self.assertTrue(p.validates(TakeoverAction(muted,"stop_operation")))
        self.open=False
        self.assertIsNone(p.read_state())
        self.assertFalse(p.validates(TakeoverAction(muted,"stop_operation")))
        self.open=True
        self.assertIsNone(p.read_state())  # a lost source cannot resurrect the old surface
        self.assertFalse(p.validates(TakeoverAction(muted,"stop_operation")))
        self.change_parent(display_owner=object())
        self.assertIsNone(p.read_state())

    def test_changed_display_cannot_reanimate(self):
        self.claim();p=self.adapter()
        first=p.read_state();self.assertIsNotNone(first)
        self.change_parent(display_owner=object())
        self.assertIsNone(p.read_state())
        self.assertFalse(p.validates(TakeoverAction(first,"stop_operation")))
        self.change_parent(display_owner=first.display_owner)
        self.assertIsNone(p.read_state())

    def test_unknown_mic_release_never_resume_but_stop_remains(self):
        self.claim();p=self.adapter()
        self.change_parent(microphone="muted",release_known=None,capture_epoch=object())
        state=p.read_state()
        self.assertIsNotNone(state)
        self.assertTrue(p.validates(TakeoverAction(state,"stop_operation")))
        self.assertFalse(p.validates(TakeoverAction(state,"resume_microphone")))
        self.assertFalse(p.validates(TakeoverAction(state,None)))

    def test_actual_terminal_claim_and_confirmed_source_close_gate_notice(self):
        self.claim();p=self.adapter()
        self.change_parent(microphone="muted",release_known=True,capture_epoch=object())
        original=p.read_state()
        self.change_parent(operation_active=False,end_confirmed=True,ended_task=self.task)
        self.assertIsNone(p.read_state())
        self.assertFalse(p.finish())  # a parent claim or requested stop alone isn't a terminal ledger
        self.assertIsNone(p.read_notice())
        self.assertTrue(self.record("needs_user"))  # actual original terminal record, not verified task success
        self.assertFalse(p.finish())  # still lacks exact original source close
        self.open=False;self.closed=True
        self.assertFalse(p.finish())  # original input Scope is still live
        self.assertEqual(self.call("dsh_scope_discard",scopeId=self.scope_id),{})
        self.assertTrue(p.finish())
        notice=p.read_notice()
        self.assertIsNotNone(notice)
        self.assertTrue(can_resume(notice))
        self.assertFalse(p.validates(TakeoverAction(original,"resume_microphone")))
        self.assertTrue(p.validates(ResumeMicrophone(notice)))
        # Only a real user gesture may request this; the projection itself
        # never reopens a microphone or resumes an actual operation.
        self.change_parent(microphone="recording",release_known=False,capture_epoch=object())
        self.assertIsNone(p.read_notice())
        self.assertFalse(p.validates(ResumeMicrophone(notice)))

    def test_expired_private_page_and_same_task_changed_target_hide(self):
        self.claim();p=self.adapter()
        state=p.read_state()
        self.assertIsNotNone(state)
        self.backend.surface.return_value=replace(self.surface,owner=8,generation=32)
        self.assertIsNone(p.read_state())
        self.assertFalse(p.validates(TakeoverAction(state,"stop_operation")))
        self.backend.surface.return_value=self.surface
        self.scope.page_until=time.monotonic()-1
        self.assertIsNone(p.read_state())

    def test_real_host_revised_task_retires_projection(self):
        self.claim();p=self.adapter();state=p.read_state()
        self.assertIsNotNone(state)
        with self.h.lock:
            self.assertTrue(self.h._ask_dsh_locked("虚构改口新目标",revise=self.task,source="voice",fresh=True))
        self.wait(lambda:self.h.phase=="done")
        self.assertEqual(self.h._dsh_task.task_id,self.task.task_id)
        self.assertEqual(self.h._dsh_task.revision,self.task.revision+1)
        self.assertIsNone(p.read_state())
        self.assertFalse(p.validates(TakeoverAction(state,"stop_operation")))
        self.assertFalse(p.validates(TakeoverAction(None,"stop_operation")))

    def test_parent_deadline_may_shorten_never_extend(self):
        self.claim();p=self.adapter()
        deadline=self.parent.deadline
        self.change_parent(deadline=deadline-5)
        state=p.read_state();self.assertIsNotNone(state)
        self.assertEqual(state.deadline,deadline-5)
        self.change_parent(deadline=deadline-3)
        self.assertIsNone(p.read_state())
        self.assertFalse(p.validates(TakeoverAction(state,"stop_operation")))

    def test_durable_stop_veto_hides_before_scope_worker_notices(self):
        self.claim();p=self.adapter();state=p.read_state()
        self.assertTrue(visual_progress.request_stop(self.app,state.turn,project=self.task.project))
        self.assertTrue(self.withdrawn())
        self.assertFalse(self.scope.stop.is_set())  # actual worker has not yet consumed the veto
        self.assertIsNone(p.read_state())
        self.assertFalse(p.validates(TakeoverAction(state,"stop_operation")))

    def test_busy_writer_stop_marker_hides_before_worker_notices(self):
        self.claim();p=self.adapter();state=p.read_state()
        with sqlite3.connect(self.app.path,timeout=0) as writer:
            writer.execute("BEGIN IMMEDIATE")
            self.assertTrue(visual_progress.request_stop(self.app,state.turn,project=self.task.project))
            self.assertTrue(self.withdrawn())
            self.assertIsNone(p.read_state())
        self.assertFalse(p.validates(TakeoverAction(state,"stop_operation")))

    def test_terminal_committed_after_witness_cannot_emit_old_active_view(self):
        self.claim();p=self.adapter();state=p.read_state()
        original=visual_progress.witness
        def stale(*a,**kw):
            stamp=original(*a,**kw)
            self.assertTrue(self.record("needs_user"))
            return stamp
        with patch.object(visual_progress,"witness",side_effect=stale):
            self.assertIsNone(p.read_state())
        self.assertIsNone(p.read_state())
        self.assertFalse(p.validates(TakeoverAction(state,"stop_operation")))

    def test_contradictory_source_close_and_unknown_are_not_operation_end(self):
        self.claim();p=self.adapter();state=p.read_state()
        self.change_parent(operation_active=False,end_confirmed=True,ended_task=self.task,
                           microphone="muted",release_known=True)
        self.assertTrue(self.record("needs_user"))
        self.assertEqual(self.call("dsh_scope_discard",scopeId=self.scope_id),{})
        self.closed=True
        self.assertTrue(self.open)  # source still reported current
        self.assertFalse(p.finish())
        self.assertIsNone(p.read_notice())
        self.open=None  # unknown is not a negative witness
        self.assertFalse(p.finish())
        self.open=False
        self.assertTrue(p.finish())
        notice=p.read_notice();self.assertIsNotNone(notice)
        self.open=True  # contradictory owner after actual finish also retires old strip
        self.assertIsNone(p.read_notice())
        self.open=False
        self.assertFalse(p.validates(ResumeMicrophone(notice)))

    def test_linked_fence_read_proof_binds_exact_task_run_and_has_no_reserve(self):
        self.claim()
        actual=self.screen.effect_gate
        stamp=visual_progress.witness(self.app,self.app.path,project=self.task.project)
        # The bound proof cannot be borrowed by an equal-looking copy or
        # a stale nonce/serial; no permission is conferred by it.
        self.assertFalse(actual.matches_linked_stamp(self.app,replace(self.task),stamp,active=True))
        self.assertFalse(actual.matches_linked_stamp(self.app,self.task,
            replace(stamp,view=replace(stamp.view,serial=stamp.view.serial+1)),active=True))
        self.assertFalse(actual.matches_linked_stamp(self.app,self.task,
            replace(stamp,view=replace(stamp.view,run="1"*32)),active=True))
        def unrelated_gate():raise AssertionError("must not acquire a write fence")
        unrelated_gate.reserve=lambda: self.fail("must not reserve")
        self.screen.effect_gate=unrelated_gate
        with self.assertRaises(PermissionError):self.adapter()
        self.screen.effect_gate=actual
        with patch.object(actual,"reserve",side_effect=AssertionError("must not reserve")) as reserve:
            self.assertIsNotNone(self.adapter().read_state())
            reserve.assert_not_called()
        self.assertEqual(visual_progress.witness(self.app,self.app.path,project=self.task.project),stamp)

    def test_projection_retire_no_scope_or_device_action(self):
        self.claim();p=self.adapter()
        self.assertIsNotNone(p.read_state())
        p.retire()
        self.assertIsNone(p.read_state())
        self.assertFalse(self.scope.stop.is_set())
        self.assertFalse(self.attempt.stop.is_set())
        self.assertIsNone(p.read_notice())

if __name__=="__main__":unittest.main()
