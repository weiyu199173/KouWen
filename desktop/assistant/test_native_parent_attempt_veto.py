"""Original Host and explicit private metadata/Scope gates, with mock native facts.

These tests can only establish veto wiring. No actual native consent, device,
model/network, source worker activation, raw pixels or system input.
"""
from contextlib import nullcontext
from dataclasses import replace
import gc
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread,current_thread
import time
import unittest
from unittest.mock import Mock,patch
import weakref

from desktop.assistant import Assistant,delegation
from desktop.assistant import native_parent_risk as risk
from desktop.dsh_visual.native import ForegroundScreen,Surface
from desktop.dsh_visual.pet_scope import Platform,ScopeAccess,live_locked
from desktop.dsh_visual.scope_relay import LoopbackReceiver
from desktop.dsh_visual.test_scope_lifetime_veto import _VoiceAttempt
from desktop.host import Host
from desktop.test_dsh_delegation_flow import Gateway


class ParentAttemptVeto(_VoiceAttempt,unittest.TestCase):
    def setUp(self):
        self.folder=Path(self.enterContext(TemporaryDirectory()))
        self.app=Assistant(self.folder/'fictional.sqlite3')
        self.gateway=Gateway()
        self.platform=Platform()
        self.platform.destination=LoopbackReceiver(17043)
        self.platform.focus_delay=0
        self.backend=Mock()
        self.backend.surface.return_value=Surface(42,80,60,1,5,31)
        self.platform.open=Mock(side_effect=lambda:ForegroundScreen(self.backend))
        self.platform.screen_lease=Mock(side_effect=AssertionError("no source lease"))
        self.model=self.enterContext(patch.object(LoopbackReceiver,"model",side_effect=AssertionError("no provider")))
        self.host=Host(self.app,dsh=self.gateway,dsh_project_name='fictional',
                       scope_access=ScopeAccess(self.platform,frozenset({'local','input'})))
        self.addCleanup(self.host.begin_shutdown)
        self.addCleanup(self.no_devices)
        self.owner=risk.NativeRiskOwner(object(),object(),object(),'虚构自有工作区')
        self.native_thread=current_thread()
        def read_owner():
            if current_thread() is not self.native_thread:raise AssertionError('worker touched native owner')
            return self.owner
        self.owner_read=Mock(side_effect=read_owner)
        self.shown=None
        self.slot=risk.ParentRiskConfirmation(self.host,self.owner,read_owner=self.owner_read,read_displayed=lambda:self.shown)
        now=time.monotonic()
        self.cap=now+60.
        self.shown=self.slot.prepare(self.owner,cap_until=self.cap,confirm_until=now+15.)
        self.assertIsNotNone(self.shown)
        self.fact=self.slot.confirm_from_native_gesture(self.owner,self.shown)
        self.assertIsNotNone(self.fact)
        self.shown=None

    def no_devices(self):
        self.backend.grab.assert_not_called()
        self.backend.send.assert_not_called()
        self.platform.screen_lease.assert_not_called()
        self.model.assert_not_called()

    def bind(self):
        return self.slot.bind_attempt_veto(self.owner,self.fact,self.task)

    def test_binds_only_existing_exact_native_voice_attempt_never_creates_grant(self):
        self.assertFalse(self.slot.bind_attempt_veto(self.owner,self.fact,object()))
        self.assertIsNone(self.host._pet_preview.attempt)
        with self.host.lock:
            self.assertTrue(self.host._ask_dsh_locked('虚构完整目标',source='voice',fresh=True))
        self.wait(lambda:self.host.phase=='done')
        self.task=self.host._dsh_task
        self.assertFalse(self.bind()) # no original explicit metadata attempt
        self.lane=self.host._pet_preview
        self.ids=dict(taskId=self.task.task_id,revision=self.task.revision)
        offered=self.call('dsh_preview_prepare')
        self.ids['offerId']=offered['previewOffer']['offerId']
        self.assertFalse(self.bind()) # original Start not accepted yet
        self.assertEqual(self.call('dsh_preview_start'),{})
        self.wait(lambda:self.lane.attempt.status=='awaiting_permissions')
        self.attempt=self.lane.attempt
        self.assertIsNone(self.attempt.scope)
        self.assertFalse(self.slot.bind_attempt_veto(replace(self.owner),self.fact,self.task))
        self.assertFalse(self.slot.bind_attempt_veto(self.owner,replace(self.fact),self.task))
        self.assertFalse(self.slot.bind_attempt_veto(self.owner,self.fact,replace(self.task)))
        result=[]
        th=Thread(target=lambda:result.append(self.bind()));th.start();th.join(1)
        self.assertEqual(result,[False])
        self.assertTrue(self.bind())
        self.assertIsNone(self.attempt.scope)
        self.assertEqual(self.attempt.scope_veto_until,self.cap)
        self.assertFalse(self.bind())
        self.assertFalse(self.attempt.stop.is_set())
        self.assertIsNone(self.call('dsh_scope_grant',scopeId='a'*32))
        self.assertIsNone(self.call('dsh_scope_step',scopeId='a'*32,actionId='b'*32,accept=True))
        self.assertFalse(self.host.command(dict(kind='parent_risk_bind',taskId=self.task.task_id,revision=self.task.revision)))
        self.platform.open.assert_not_called()
        self.assertEqual(len(self.gateway.calls),1)

    def test_typed_and_already_prepared_scope_cannot_bind(self):
        with self.host.lock:self.assertTrue(self.host._ask_dsh_locked('独立虚构文字目标',source='text'))
        self.wait(lambda:self.host.phase=='done')
        self.task=self.host._dsh_task
        self.preview(self.task)
        self.assertFalse(self.bind())
        self.assertIsNone(self.attempt.scope_veto_until)
        self.assertTrue(self.host.command(dict(kind='dsh_stop',taskId=self.task.task_id,revision=self.task.revision)))
        self.bind_voice()
        s,_=self.prepared('input')
        self.assertFalse(self.bind())
        self.assertIsNone(s.scope_veto_until)
        self.assertIsNone(self.attempt.parent_veto_check)
        self.assertFalse(s.used)

    def test_live_guard_original_deadline_private_grant_and_late_withdraw(self):
        self.bind_voice();self.assertTrue(self.bind())
        s,token=self.prepared('input')
        self.assertIs(s.parent_veto_check,self.attempt.parent_veto_check)
        self.assertEqual(s.scope_veto_until,self.cap)
        self.assertLessEqual(s.deadline,self.attempt.deadline)
        self.assertLess(s.deadline,self.cap)
        self.assertFalse(s.used)
        self.assertIsNone(self.call('dsh_scope_grant',scopeId='0'*32))
        self.assertIsNone(self.call('dsh_scope_step',scopeId=token,actionId='0'*32,accept=True))
        initial_reads=self.owner_read.call_count
        result=[]
        def live_other_thread():
            with self.host.lock:
                result.append(live_locked(self.lane,self.host,self.attempt,s))
        th=Thread(target=live_other_thread);th.start();th.join(1)
        self.assertEqual(result,[True]);self.assertEqual(self.owner_read.call_count,initial_reads)

        def late(*_):
            th=Thread(target=self.slot.withdraw);th.start();th.join(1)
            self.assertFalse(th.is_alive())
            return True
        with patch("desktop.assistant.delegation.allow_followup",side_effect=late),              patch("desktop.dsh_visual.pet_scope.launch") as launch:
            self.assertIsNone(self.call('dsh_scope_grant',scopeId=token))
            launch.assert_not_called()
        self.assertTrue(self.slot.withdrawn)
        self.assertTrue(self.attempt.stop.is_set())
        self.assertTrue(s.stop.is_set())
        self.assertFalse(s.used)
        self.assertIsNone(self.call('dsh_scope_read',scopeId=token))
        self.assertIsNone(self.call('dsh_scope_prepare',mode='input'))

    def test_withdraw_racing_setter_publication_cannot_miss_exact_latch(self):
        self.bind_voice()
        real=self.lane.bind_scope_veto
        def race(*args,**kwargs):
            setter=real(*args,**kwargs)
            self.assertTrue(callable(setter))
            self.assertIsNone(self.slot._attempt_veto)
            worker=Thread(target=self.slot.withdraw)
            worker.start();worker.join(1)
            self.assertFalse(worker.is_alive())
            return setter
        with patch.object(self.lane,'bind_scope_veto',side_effect=race):
            self.assertFalse(self.bind())
        self.assertTrue(self.slot.withdrawn)
        self.assertTrue(self.attempt.stop.is_set())
        self.assertIsNone(self.attempt.scope)
        self.assertIsNone(self.call('dsh_scope_prepare',mode='input'))
        self.assertFalse(self.attempt.can_review_again())
        self.platform.open.assert_not_called()

    def test_receiver_replacement_detected_at_prepare_and_cannot_revive(self):
        self.bind_voice();self.assertTrue(self.bind())
        old=self.platform.destination
        self.platform.destination=LoopbackReceiver(old.port)
        self.assertIsNone(self.call('dsh_scope_prepare',mode='input'))
        self.assertTrue(self.attempt.stop.is_set())
        self.assertTrue(self.slot.withdrawn)
        self.platform.destination=old
        self.assertIsNone(self.call('dsh_scope_prepare',mode='input'))
        self.assertIsNone(self.call('dsh_preview_prepare',offerId=None))
        self.assertIsNone(self.lane.command(self.host,dict(kind='dsh_preview_prepare',taskId=self.task.task_id,revision=self.task.revision)))
        self.assertFalse(self.bind())
        self.platform.open.assert_not_called()

    def test_observed_profile_file_change_before_scope_cannot_restore_veto(self):
        self.bind_voice();self.assertTrue(self.bind())
        path=self.app.path
        moved=self.folder/'prior-fictional.sqlite3'
        path.rename(moved)
        try:
            path.symlink_to(moved)
            # The original private route must observe the danger before it
            # returns for failed delegation currentness. No native capture.
            self.assertIsNone(self.call('dsh_scope_prepare',mode='input'))
            self.assertTrue(self.attempt.stop.is_set())
            self.assertTrue(self.slot.withdrawn)
        finally:
            if path.is_symlink():path.unlink()
            moved.rename(path)
        self.assertIsNone(self.call('dsh_scope_prepare',mode='input'))
        self.platform.open.assert_not_called()

    def test_cap_expiry_veto_and_no_reoffer_even_after_restored_clock(self):
        self.bind_voice();self.assertTrue(self.bind())
        s,token=self.prepared('input')
        self.grant_without_runner(token)
        self.assertLessEqual(s.active_until,self.cap)
        self.assertLessEqual(s.page_until,self.cap)
        with patch.object(risk,'monotonic',return_value=self.cap):
            self.assertIsNone(self.call('dsh_scope_read',scopeId=token))
        self.assertTrue(self.slot.withdrawn)
        self.assertTrue(self.attempt.stop.is_set())
        self.assertTrue(s.stop.is_set())
        self.assertIsNone(self.call('dsh_scope_prepare',mode='input'))
        self.assertIsNone(self.lane.command(self.host,dict(kind='dsh_preview_prepare',taskId=self.task.task_id,revision=self.task.revision)))
        self.assertIsNone(self.slot.read_current(self.owner,self.fact))

    def test_stop_old_exact_attempt_does_not_withdraw_fact_or_touch_successor(self):
        self.bind_voice();self.assertTrue(self.bind())
        old_attempt,old_task=self.attempt,self.task
        self.assertTrue(self.host.command(dict(kind='dsh_stop',taskId=old_task.task_id,revision=old_task.revision)))
        self.assertTrue(old_attempt.stop.is_set())
        self.assertIs(self.slot.read_current(self.owner,self.fact),self.fact)
        self.assertFalse(self.slot.withdrawn)
        self.bind_voice()
        self.assertIsNot(self.attempt,old_attempt)
        self.assertIsNot(self.task,old_task)
        self.assertFalse(self.bind())  # this *particular* binding is spent
        with self.host.lock:
            worker=Thread(target=self.slot.withdraw);worker.start();worker.join(1)
            self.assertFalse(worker.is_alive())
        self.assertTrue(self.slot.withdrawn)
        self.assertTrue(old_attempt.stop.is_set())
        self.assertFalse(self.attempt.stop.is_set())
        self.assertIsNone(self.attempt.scope_veto_until)

    def test_bound_slot_disappears_only_veto_without_native_thread_callback(self):
        self.bind_voice();self.assertTrue(self.bind())
        ref=weakref.ref(self.slot);self.slot=None
        gc.collect()
        self.assertIsNone(ref())
        reads=self.owner_read.call_count
        self.assertIsNone(self.call('dsh_scope_prepare',mode='input'))
        self.assertTrue(self.attempt.stop.is_set())
        self.assertEqual(self.owner_read.call_count,reads)
        self.platform.open.assert_not_called()

    def test_withdraw_after_actual_binding_before_any_scope_does_not_wait(self):
        self.bind_voice();self.assertTrue(self.bind())
        with self.host.lock:
            worker=Thread(target=self.slot.withdraw);worker.start();worker.join(1)
            self.assertFalse(worker.is_alive())
            self.assertTrue(self.attempt.stop.is_set())
        self.assertIsNone(self.attempt.scope)
        self.assertIsNone(self.call('dsh_scope_prepare',mode='input'))
        self.assertIsNone(self.lane.command(self.host,dict(kind='dsh_preview_prepare',taskId=self.task.task_id,revision=self.task.revision)))
        self.platform.open.assert_not_called()

    def test_expiry_before_scope_and_platform_early_exit_each_irrevocable(self):
        self.bind_voice();self.assertTrue(self.bind())
        self.lane._platform=None
        try:self.assertIsNone(self.call('dsh_scope_prepare',mode='input'))
        finally:self.lane._platform=self.platform
        self.assertTrue(self.slot.withdrawn)
        self.assertTrue(self.attempt.stop.is_set())
        self.assertFalse(self.bind())
        self.assertIsNone(self.call('dsh_scope_prepare',mode='input'))
        # New separate mock-native slot, actual new task, original explicit
        # attempt. It is not a revival or a replacement of the old fact.
        self.assertTrue(self.host.command(dict(kind='dsh_stop',taskId=self.task.task_id,revision=self.task.revision)))
        self.slot=risk.ParentRiskConfirmation(self.host,self.owner,read_owner=self.owner_read,read_displayed=lambda:self.shown)
        now=time.monotonic();self.cap=now+60.
        self.shown=self.slot.prepare(self.owner,cap_until=self.cap,confirm_until=now+15.)
        self.fact=self.slot.confirm_from_native_gesture(self.owner,self.shown)
        self.bind_voice();self.assertTrue(self.bind())
        with patch.object(risk,'monotonic',return_value=self.cap):
            self.assertIsNone(self.call('dsh_scope_prepare',mode='input'))
        self.assertTrue(self.slot.withdrawn)
        self.assertTrue(self.attempt.stop.is_set())
        self.assertIsNone(self.attempt.scope)
        self.assertIsNone(self.call('dsh_scope_prepare',mode='input'))
        self.platform.open.assert_not_called()

    def test_project_selection_roundtrip_before_binding_rejects_old_fact(self):
        self.host.dsh_project='another-fictional'
        self.host.dsh_project='fictional'
        self.bind_voice()
        self.assertFalse(self.bind())
        self.assertTrue(self.slot.withdrawn)
        self.assertIsNone(self.attempt.scope_veto_until)
        self.assertIsNone(self.attempt.parent_veto_check)
        self.assertFalse(self.attempt.stop.is_set())  # no attachment to veto
        self.platform.open.assert_not_called()
