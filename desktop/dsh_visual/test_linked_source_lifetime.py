"""Actual original private grant/linked ledger and mocked resource lifetime.

No real visual device, model/API, screen pixels for input, or system input.
The original worker and SQLite source claim are NOT replaced: only the
model and its supervised decision are mocked to end safely at needs_user.
"""
from contextlib import contextmanager
from dataclasses import replace
import threading
import unittest
from unittest.mock import Mock,patch

from desktop.assistant import visual_progress
from desktop.dsh_visual import test_pet_scope as fixture
from desktop.dsh_visual.native import ForegroundScreen
from desktop.dsh_visual.scope_relay import LoopbackReceiver


class LinkedSourceLifetimeTests(unittest.TestCase):
    setup_app=fixture.PetScope.setup_app
    setUp=fixture.PetScope.setUp
    call=fixture.PetScope.call
    wait=fixture.PetScope.wait
    prepared=fixture.PetScope.prepared
    watching=fixture.PetScope.watching
    counters=fixture.PetScope.counters

    def bind_voice(self):
        with self.host.lock:
            self.assertTrue(self.host._ask_dsh_locked("虚构语音操作目标",source="voice",fresh=True))
        self.wait(lambda:self.host.phase=="done")
        self.task=self.host._dsh_task
        self.watch_token=None
        self.ids=dict(taskId=self.task.task_id,revision=self.task.revision)
        offer=self.call("dsh_preview_prepare")
        self.ids["offerId"]=offer["previewOffer"]["offerId"]
        self.assertEqual(self.call("dsh_preview_start"),{})
        self.wait(lambda:self.host._pet_preview.attempt.status=="awaiting_permissions")
        self.attempt=self.host._pet_preview.attempt

    def arrange(self,failure=None):
        self.bind_voice()
        self.platform=self.host._pet_preview._platform
        self.body_entered=threading.Event();self.allow_body=threading.Event()
        self.raw_attempt=threading.Event();self.raw_return=threading.Event()
        self.lease_entered=threading.Event();self.lease_exiting=threading.Event()
        self.lease_return=threading.Event();self.allow_lease=threading.Event()
        count=0
        def owned_open():
            nonlocal count
            count+=1
            raw=ForegroundScreen(self.io)
            if count==2:  # first is the original identity-only selection
                original=raw.close
                def close():
                    self.raw_attempt.set()
                    original()
                    if failure=="raw_suppressed":raise OSError("scripted raw close error")
                    self.raw_return.set()
                raw.close=close
            return raw
        self.platform.open=owned_open

        @contextmanager
        def lease():
            self.lease_entered.set()
            try:
                try:yield
                except OSError:
                    if failure!="raw_suppressed":raise
                    # Outer context swallowing the inner failure must NOT
                    # become a positive resource close proof.
            finally:
                self.lease_exiting.set()
                if not self.allow_lease.wait(4):raise RuntimeError("fixture exit deadline")
                if failure=="lease":raise OSError("scripted lease exit error")
                self.lease_return.set()
        self.platform.screen_lease=lease

        def body(goal,screen,*args,**kw):
            self.screen=screen
            self.body_entered.set()
            if not self.allow_body.wait(4):raise RuntimeError("fixture body deadline")
            if failure=="body":raise RuntimeError("scripted body error")
            return "needs_user"  # no actual decide/input or verified effect

        self.model=Mock()
        self.enterContext(patch.object(LoopbackReceiver,"model",return_value=self.model))
        self.enterContext(patch("desktop.dsh_visual.__main__.supervised",side_effect=body))
        self.token=self.prepared("input")
        self.scope=self.attempt.scope
        self.assertIsNone(self.scope.linked_source_view(self.app,self.task))
        self.watching()
        self.addCleanup(self.allow_body.set);self.addCleanup(self.allow_lease.set)
        self.assertEqual(self.call("dsh_scope_grant",scopeId=self.token),{})
        self.assertTrue(self.body_entered.wait(3))
        self.assertTrue(self.lease_entered.is_set())

    def view(self):
        return self.scope.linked_source_view(self.app,self.task,screen=self.screen)

    def assert_claim(self):
        view=self.view();self.assertIsNotNone(view)
        stamp=visual_progress.witness(self.app,self.app.path,project=self.task.project)
        self.assertEqual(view.phase,"claimed")
        self.assertIs(view.context_closed,False)
        self.assertIs(view.scope_ref(),self.scope)
        self.assertIs(view.screen_ref(),self.screen)
        self.assertIs(view.fence,self.screen.effect_gate)
        self.assertIs(view.claim.app,self.app);self.assertIs(view.claim.task,self.task)
        self.assertEqual((view.claim.run,view.claim.serial,view.claim.link),
                         (stamp.view.run,stamp.view.serial,stamp.view.link))
        self.assertTrue(view.fence.matches_linked_stamp(self.app,self.task,stamp,active=True))
        self.assertIsNone(view.fence.linked_identity(self.app,replace(self.task)))
        self.assertIsNone(self.scope.linked_source_view(self.app,replace(self.task)))
        self.assertIsNone(replace(self.scope).linked_source_view(self.app,self.task))
        self.assertIsNone(self.scope.linked_source_view(self.app,self.task,screen=ForegroundScreen(self.io)))
        detail=self.call("dsh_scope_read",scopeId=self.token)["permissionScope"]
        for private in ("linkedSource","linked_source","claim","fence","screen_ref"):
            self.assertNotIn(private,detail)

    def closing(self):
        self.allow_body.set()
        self.assertTrue(self.lease_exiting.wait(3))
        self.assertTrue(self.raw_attempt.is_set())
        view=self.view()
        self.assertIsNotNone(view)
        self.assertEqual(view.phase,"closing")
        self.assertIsNone(view.context_closed)
        return visual_progress.witness(self.app,self.app.path,project=self.task.project)

    def completed(self):
        self.allow_lease.set()
        # The exact original worker updates metadata only after actual
        # nested context exit. It never interprets a terminal ledger alone.
        self.wait(lambda:self.view() is not None and self.view().phase in ("closed","unknown"))
        self.wait(lambda:self.scope.phase in ("finished","unavailable","cancelled","disconnected","expired"))
        self.model.decide_observed.assert_not_called()
        self.io.send.assert_not_called()
        self.io.grab.assert_not_called()
        self.assertEqual(self.api.seen,[])
        return self.view()

    def test_terminal_record_is_not_actual_source_close_and_normal_exit_is(self):
        self.arrange()
        self.assert_claim()
        stamp=self.closing()
        self.assertEqual(stamp.view.outcome,"needs_user")
        self.assertTrue(self.raw_return.is_set())
        self.assertFalse(self.lease_return.is_set())  # still owns software lease
        out=self.completed()
        self.assertEqual(out.phase,"closed")
        self.assertIs(out.context_closed,True)
        self.assertTrue(self.lease_return.is_set())
        # A real original successor is not the old claim, even after the
        # old context has retired normally.
        with self.host.lock:
            self.assertTrue(self.host._ask_dsh_locked("另一个虚构目标",revise=self.task,source="voice",fresh=True))
        self.wait(lambda:self.host.phase=="done")
        successor=self.host._dsh_task
        self.assertEqual(successor.task_id,self.task.task_id)
        self.assertEqual(successor.revision,self.task.revision+1)
        self.assertIsNone(self.scope.linked_source_view(self.app,successor))

    def test_outer_suppressed_raw_close_error_cannot_prove_closed(self):
        self.arrange("raw_suppressed")
        self.assert_claim()
        stamp=self.closing()
        self.assertEqual(stamp.view.outcome,"needs_user")
        self.assertFalse(self.raw_return.is_set())
        out=self.completed()
        self.assertTrue(self.lease_return.is_set())
        self.assertEqual(out.phase,"unknown")
        self.assertIsNone(out.context_closed)

    def test_actual_outer_lease_exit_error_never_proves_closed(self):
        self.arrange("lease")
        self.assert_claim();self.closing()
        self.assertTrue(self.raw_return.is_set())
        out=self.completed()
        self.assertFalse(self.lease_return.is_set())
        self.assertEqual(out.phase,"unknown")
        self.assertIsNone(out.context_closed)

    def test_abnormal_body_still_does_not_claim_normal_source_close(self):
        self.arrange("body")
        self.assert_claim();self.closing()
        out=self.completed()
        self.assertTrue(self.raw_return.is_set())
        self.assertTrue(self.lease_return.is_set())
        self.assertEqual(out.phase,"unknown")
        self.assertIsNone(out.context_closed)

    def test_actual_local_only_scope_does_not_create_linked_source_witness(self):
        self.bind_voice()
        token=self.prepared("local")
        s=self.attempt.scope
        self.assertIsNone(s.linked_source_view(self.app,self.task))
        self.watching()
        self.assertEqual(self.call("dsh_scope_grant",scopeId=token),{})
        self.wait(lambda:s.phase=="local_viewed")
        self.assertIsNone(s.linked_source_view(self.app,self.task))
        self.assertEqual(self.io.grab.call_count,1)  # explicitly mocked image
        self.assertEqual(self.api.seen,[])
        self.io.send.assert_not_called()


if __name__=="__main__":unittest.main()
