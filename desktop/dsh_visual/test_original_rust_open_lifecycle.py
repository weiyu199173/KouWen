"""Actual inherited-pipe open failure handling with a fictional native peer.

No real device, desktop session, microphone, external provider, or OS grant.
The existing opaque release-marker implementation and owner bindings are real.
"""
import hashlib
import json
from pathlib import Path
import secrets
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from desktop.assistant import Assistant,delegation
from desktop.assistant.official_ordinary_link import OfficialOrdinaryLink
from desktop.assistant.official_root_model import OfficialRootModelLink
from desktop.assistant.freefall_provider_lease import OfficialFreefallProviderLink
from desktop.assistant.root_intent import RootIntent,RootProposal
from .official_desktop_vision import present_original_freefall_desktop
from .original_rust_portal import OriginalRustPortalCapability


class OriginalOpenLifecycleTest(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()));self.root.chmod(0o700)
        self.app=Assistant(self.root/'state.sqlite3')
        self.link=OfficialOrdinaryLink(self.root,'a'*64,object(),fixture=True)
        self.addCleanup(self.link.close)
        self.model=OfficialRootModelLink(self.link)
        self.enterContext(patch('desktop.dsh_visual.root_visual._native_environment',
            return_value=('unix:fictional',str(self.root))))
        self.enterContext(patch.object(OfficialFreefallProviderLink,'available',return_value=True))
        self.bind=self.enterContext(patch.object(OfficialFreefallProviderLink,'bind',
            side_effect=AssertionError('no provider may be bound for a failed native Open')))
        self.counter=self.root/'fixture-attempts'

    def control(self,reason,*,known=True,extra_closed_key=False):
        peer=self.root/'fictional-open-only-native'
        failure={'kind':'open_failed','reason':reason} if reason is not None else None
        closed=dict(kind='closed',opened=False,input_known=True,stream_joined=True,portal_closed=known)
        if extra_closed_key:closed['reason']='invalid-closed-shape'
        peer.write_text('#!/usr/bin/env python3\n'
            'import json,sys,pathlib\n'
            'def emit(obj):print(json.dumps(obj),flush=True)\n'
            f'counter=pathlib.Path({str(self.counter)!r})\n'
            'n=int(counter.read_text())+1 if counter.exists() else 1\n'
            'counter.write_text(str(n))\n'
            'emit(dict(kind="ready_for_open",actor="original-freefall-client",protocol=1))\n'
            'assert json.loads(sys.stdin.readline())["kind"]=="open"\n'
            'if n==1:\n'
            f'    failure={failure!r}\n'
            '    if failure is not None:emit(failure)\n'
            f'    emit({closed!r})\n'
            'else:\n'
            '    emit(dict(kind="opened",restore="disabled"))\n'
            '    assert json.loads(sys.stdin.readline())["kind"]=="close"\n'
            '    emit(dict(kind="closed",opened=True,input_known=True,stream_joined=True,portal_closed=True))\n')
        peer.chmod(0o700)
        v=present_original_freefall_desktop(self.app,self.model,executable=peer,
            sha256=hashlib.sha256(peer.read_bytes()).hexdigest(),review_action=lambda *_:False,
            owner_current=lambda:True,authorize_app_launch=lambda *_:False,
            confirm=lambda *_:False,on_event=lambda *_:False,original_portal_only=True)
        self.assertIs(type(v),OriginalRustPortalCapability)
        self.addCleanup(v.join,2);self.addCleanup(v.close)
        return v

    def task(self):
        # Actual in-process native owner solely for a fresh fictional request.
        goal='fictional new desktop request'
        intent=RootIntent(secrets.token_hex(12),goal,visual=True)
        proposal=RootProposal(intent,'visual',goal=goal)
        t=delegation.start_native_session(self.app,None,goal,source='text',
            expected_stamp=None,expected_chat_epoch=None,owner_current=lambda:True,
            owner_confirm=lambda:True,portal_original=True)
        return t,(intent,proposal),threading.Event()

    def fail_open(self,v):
        t,origin,stop=self.task()
        try:return v.run(self.app,t,stop,progress=lambda *_:True,origin=origin)
        finally:delegation.close_owned(self.app,t)

    def assert_known_no_input(self,v,r):
        self.assertEqual(r.status,'awaiting_permissions')
        self.assertIs(r.task_released,True);self.assertIs(r.uncertain_input,False)
        self.assertEqual(r.receipts,());self.assertIsNone(v.identity)
        self.assertTrue(v.guard.absent());self.assertTrue(v.available())
        self.assertEqual(v.permission_state(),dict(permission_active=False,operation_active=False,stop_pending=False))
        self.bind.assert_not_called()

    def test_known_picker_cancellation_reuses_same_configured_capability_for_new_open(self):
        v=self.control('picker_cancelled')
        r=self.fail_open(v);self.assert_known_no_input(v,r)
        self.assertEqual(v.setup_diagnostic()['reason'],'picker_cancelled')
        self.assertIn('取消',r.summary)
        for attempt in (2,3):
            t,origin,stop=self.task()
            try:
                # The explicit fresh request gets a new actual peer, not
                # an automatic retry. A normal explicit desktop withdrawal
                # also leaves the same configured capability reusable.
                v.active=(t,origin,stop)
                self.assertTrue(v._start_actor(t,stop,lambda *_:True))
                self.assertTrue(v.permission_state()['permission_active'])
                self.assertEqual(self.counter.read_text(),str(attempt))
                self.assertTrue(v.guard.current(v.identity))
                if attempt==2:
                    v.revoke_desktop_permission()
                    self.assertTrue(v.join(3))
                    end=time.monotonic()+1
                    while not v.available() and time.monotonic()<end:time.sleep(.01)
                    self.assertTrue(v.available())
                    self.assertEqual(self.counter.read_text(),'2') # no auto re-open
                else:
                    v.close();self.assertTrue(v.join(3))
                self.assertTrue(v.guard.absent())
                self.assertEqual(v.permission_state(),dict(permission_active=False,operation_active=False,stop_pending=False))
            finally:
                v.active=None;delegation.close_owned(self.app,t)

    def test_known_picker_timeout_is_not_unknown_release(self):
        v=self.control('picker_timeout')
        r=self.fail_open(v);self.assert_known_no_input(v,r)
        self.assertEqual(v.setup_diagnostic()['reason'],'picker_timeout')
        self.assertIn('超时',r.summary)

    def test_unknown_native_release_keeps_exact_marker_even_with_known_failure_reason(self):
        v=self.control('picker_cancelled',known=False)
        r=self.fail_open(v)
        self.assertEqual(v.setup_diagnostic()['reason'],'picker_cancelled')
        self.assertEqual(r.status,'input_outcome_unknown')
        self.assertFalse(r.task_released);self.assertTrue(r.uncertain_input)
        self.assertEqual(r.summary,'') # no claim of known termination
        identity=v.identity
        self.assertTrue(v.guard.current(identity));self.assertFalse(v.available())
        self.assertTrue(v.permission_state()['stop_pending'])
        self.assertFalse(v.join(.1));self.assertTrue(v.guard.current(identity))
        self.assertEqual(self.counter.read_text(),'1');self.bind.assert_not_called()

    def test_unknown_reason_does_not_taint_actual_known_close(self):
        v=self.control('future_unverified_reason')
        r=self.fail_open(v);self.assert_known_no_input(v,r)
        self.assertNotIn('future_unverified_reason',str(v.setup_diagnostic()))
        self.assertEqual(r.summary,'')

    def test_open_failure_event_cannot_substitute_for_malformed_closed(self):
        v=self.control('picker_cancelled',extra_closed_key=True)
        r=self.fail_open(v)
        self.assertFalse(r.task_released);self.assertTrue(r.uncertain_input)
        identity=v.identity;self.assertTrue(v.guard.current(identity));self.assertFalse(v.available())
        self.assertFalse(v.join(.1));self.bind.assert_not_called()
