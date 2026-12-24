"""Actual original private Scope lifetime and Stop gates, all devices mocked."""
from contextlib import nullcontext
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import Mock,patch

from desktop.assistant import Assistant
from desktop.dsh_visual.native import ForegroundScreen,Surface
from desktop.dsh_visual.pet_scope import Platform,ScopeAccess,live_locked
from desktop.dsh_visual.scope_relay import LoopbackReceiver
from desktop.dsh_visual import test_point_sources as point_fixture
from desktop.host import Host
from desktop.test_dsh_delegation_flow import Gateway


class _VoiceAttempt:
    def wait(self,predicate,seconds=3.):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            if predicate():return
            time.sleep(.01)
        self.fail("original attempt/scope did not settle")

    def call(self,kind,**kw):
        return self.lane.command(self.host,dict(kind=kind,**(self.ids|kw)))

    def preview(self,task):
        self.lane=self.host._pet_preview
        self.ids=dict(taskId=task.task_id,revision=task.revision)
        offer=self.call("dsh_preview_prepare")
        self.assertIsNotNone(offer)
        self.ids["offerId"]=offer["previewOffer"]["offerId"]
        self.assertEqual(self.call("dsh_preview_start"),{})
        self.wait(lambda:self.lane.attempt.status=="awaiting_permissions")
        self.attempt=self.lane.attempt

    def bind_voice(self):
        with self.host.lock:
            self.assertTrue(self.host._ask_dsh_locked("虚构语音目标",source="voice",fresh=True))
        self.wait(lambda:self.host.phase=="done")
        self.task=self.host._dsh_task
        self.preview(self.task)

    def prepared(self,mode):
        reply=self.call("dsh_scope_prepare",mode=mode)
        self.assertIsNotNone(reply)
        scope=self.attempt.scope
        self.wait(lambda:scope.phase!="selecting")
        self.assertEqual(scope.phase,"offered")
        return scope,reply["permissionScope"]["scopeId"]

    def grant_without_runner(self,token):
        # The genuine private grant transaction is exercised; the original
        # worker is deliberately held before any source/model/input.
        with patch("desktop.dsh_visual.pet_scope.launch") as launch:
            before=time.monotonic()
            result=self.call("dsh_scope_grant",scopeId=token)
            after=time.monotonic()
            self.assertEqual(result,{})
            launch.assert_called_once()
        return before,after


class ExactScopeVeto(_VoiceAttempt,unittest.TestCase):
    def setUp(self):
        root=Path(self.enterContext(TemporaryDirectory()))
        self.app=Assistant(root/"state.sqlite3")
        self.backend=Mock();self.backend.surface.return_value=Surface(42,80,60,1,5,31)
        self.platform=Platform()
        self.platform.focus_delay=0
        self.platform.open=lambda:ForegroundScreen(self.backend)
        self.platform.screen_lease=nullcontext
        self.platform.destination=LoopbackReceiver(12345)  # never contacted
        self.host=Host(self.app,dsh=Gateway(),dsh_project_name="fictional",
                       scope_access=ScopeAccess(self.platform,frozenset({"local","input"})))
        self.addCleanup(self.host.begin_shutdown)
        self.bind_voice()

    def tearDown(self):
        self.backend.grab.assert_not_called()
        self.backend.send.assert_not_called()

    def test_cap_is_exact_once_and_never_creates_offer_scope_or_grant(self):
        deadline=time.monotonic()+10
        for invalid in (None,True,"10",float("nan"),float("inf"),10**1000,time.monotonic()-1):
            self.assertIsNone(self.lane.bind_scope_veto(self.host,self.task,invalid))
        self.assertIsNone(self.lane.bind_scope_veto(self.host,replace(self.task),deadline))
        self.assertIsNone(self.lane.command(self.host,{"kind":"bind_scope_veto",
            "taskId":self.task.task_id,"revision":self.task.revision,"deadline":deadline}))
        self.assertIsNone(self.attempt.scope)
        veto=self.lane.bind_scope_veto(self.host,self.task,deadline)
        self.assertTrue(callable(veto))
        self.assertEqual(self.attempt.scope_veto_until,deadline)
        self.assertFalse(self.attempt.stop.is_set())
        self.assertIsNone(self.attempt.scope)
        self.assertIsNone(self.call("dsh_scope_grant",scopeId="0"*32))
        self.assertIsNone(self.lane.bind_scope_veto(self.host,self.task,deadline+1))
        self.assertIsNone(self.lane.bind_scope_veto(self.host,self.task,deadline-1))
        self.assertEqual(self.attempt.scope_veto_until,deadline)

    def test_scope_mode_change_grant_and_real_expiry_keep_earliest_cap(self):
        deadline=time.monotonic()+2.
        self.assertTrue(callable(self.lane.bind_scope_veto(self.host,self.task,deadline)))
        local,old=self.prepared("local")
        self.assertEqual(local.deadline,deadline)
        s,token=self.prepared("input")
        self.assertTrue(local.stop.is_set())
        self.assertEqual(s.scope_veto_until,deadline)
        self.assertEqual(s.deadline,deadline)
        self.assertIsNone(self.call("dsh_scope_grant",scopeId=old))
        self.assertIsNone(self.call("dsh_scope_grant",scopeId="0"*32))
        self.assertIsNone(self.call("dsh_scope_step",scopeId=token,actionId="0"*32,accept=True))
        self.grant_without_runner(token)
        self.assertEqual(s.active_until,deadline)
        self.assertLessEqual(s.page_until,deadline)
        with self.host.lock:self.assertTrue(live_locked(self.lane,self.host,self.attempt,s))
        self.wait(lambda:time.monotonic()>=deadline+.01)
        with self.host.lock:self.assertFalse(live_locked(self.lane,self.host,self.attempt,s))
        self.assertTrue(self.call("dsh_scope_read",scopeId=token)["permissionScope"]["phase"]=="expired")
        self.assertIsNone(self.call("dsh_scope_prepare",mode="input"))
        self.assertIsNone(self.call("dsh_scope_grant",scopeId=token))

    def test_final_followup_veto_after_initial_gate_never_launches(self):
        veto=self.lane.bind_scope_veto(self.host,self.task,time.monotonic()+10)
        self.assertTrue(callable(veto))
        s,token=self.prepared("input")
        def late(*_):
            veto()  # trusted parent latches original attempt during final check
            return True
        with patch("desktop.assistant.delegation.allow_followup",side_effect=late), \
             patch("desktop.dsh_visual.pet_scope.launch") as launch:
            self.assertIsNone(self.call("dsh_scope_grant",scopeId=token))
            launch.assert_not_called()
        self.assertTrue(self.attempt.stop.is_set())
        self.assertTrue(s.stop.is_set())
        self.assertFalse(s.used)

    def test_no_cap_original_90_seconds_and_existing_scope_cannot_be_rebound(self):
        s,token=self.prepared("input")
        self.assertIsNone(self.lane.bind_scope_veto(self.host,self.task,time.monotonic()+5))
        self.assertIsNone(s.scope_veto_until)
        before,after=self.grant_without_runner(token)
        self.assertLessEqual(before+90,s.active_until)
        self.assertLessEqual(s.active_until,after+90)
        self.assertIsNone(self.attempt.scope_veto_until)

    def test_long_parent_cap_cannot_extend_original_offer_or_90_seconds(self):
        deadline=time.monotonic()+180
        self.assertTrue(callable(self.lane.bind_scope_veto(self.host,self.task,deadline)))
        s,token=self.prepared("input")
        self.assertLessEqual(s.deadline,self.attempt.deadline)
        self.assertLess(s.deadline,deadline)
        before,after=self.grant_without_runner(token)
        self.assertLessEqual(before+90,s.active_until)
        self.assertLessEqual(s.active_until,after+90)
        self.assertLess(s.active_until,deadline)

    def test_changed_or_unknown_cap_never_discloses_old_private_scope(self):
        deadline=time.monotonic()+10
        self.assertTrue(callable(self.lane.bind_scope_veto(self.host,self.task,deadline)))
        s,token=self.prepared("input")
        with self.host.lock:
            # Explicit adversarial in-process mismatch, not a new wire route.
            s.image="fictional-old-frame"
            s.action_proof="1"*32
            self.attempt.scope_veto_until=float("nan")
        reply=self.call("dsh_scope_read",scopeId=token)["permissionScope"]
        self.assertEqual(reply["phase"],"cancelled")
        self.assertIsNone(reply["image"]);self.assertIsNone(reply["actionId"])
        self.assertTrue(s.stop.is_set())
        self.assertIsNone(self.call("dsh_scope_grant",scopeId=token))
        self.assertIsNone(self.call("dsh_scope_prepare",mode="input"))

    def test_old_attempt_veto_does_not_touch_actual_successor_revision(self):
        old_attempt=self.attempt;old_task=self.task
        veto=self.lane.bind_scope_veto(self.host,old_task,time.monotonic()+10)
        self.assertTrue(callable(veto))
        with self.host.lock:
            self.assertTrue(self.host._ask_dsh_locked("另一个虚构目标",revise=old_task,source="voice",fresh=True))
        self.wait(lambda:self.host.phase=="done")
        self.task=self.host._dsh_task
        self.assertEqual(self.task.task_id,old_task.task_id)
        self.assertEqual(self.task.revision,old_task.revision+1)
        self.preview(self.task)
        veto()
        self.assertTrue(old_attempt.stop.is_set())
        self.assertFalse(self.attempt.stop.is_set())
        self.assertIsNone(self.attempt.scope_veto_until)
        self.assertIsNone(self.lane.bind_scope_veto(self.host,old_task,time.monotonic()+10))
        s,token=self.prepared("input")
        self.assertFalse(s.stop.is_set())
        self.assertEqual(self.task.revision,old_task.revision+1)


class PointCeiling(_VoiceAttempt,unittest.TestCase):
    # Original PointSlot/PointFeed + scripted microphone and owned board,
    # never a real device. The original grant worker is never launched.
    setup_app=point_fixture.PointHost.setup_app
    setUp=point_fixture.PointHost.setUp
    prepare_source=point_fixture.PointHost.prepare_source

    def point(self,cap):
        self.bind_voice()
        if cap is not None:
            deadline=time.monotonic()+cap
            self.assertTrue(callable(self.lane.bind_scope_veto(self.host,self.task,deadline)))
        else:deadline=None
        self.prepare_source()
        s,token=self.prepared("point")
        before,after=self.grant_without_runner(token)
        self.assertEqual(s.scope_veto_until,deadline)
        if cap is None or cap>15:
            self.assertLessEqual(before+15,s.active_until)
            self.assertLessEqual(s.active_until,after+15)
        else:self.assertEqual(s.active_until,deadline)
        self.platform.open.assert_not_called()
        self.platform.screen_lease.assert_not_called()

    def test_default_point_still_15_seconds(self):self.point(None)
    def test_long_parent_cap_cannot_extend_point_15_seconds(self):self.point(25)
    def test_short_parent_cap_narrows_point_without_new_capture(self):self.point(5)


if __name__=="__main__":unittest.main()
