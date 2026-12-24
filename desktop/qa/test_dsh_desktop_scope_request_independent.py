"""Independent actual SDK + original Host/private localhost proposal seam.

Only A's owned synthetic receiver, synthetic goals and test-issued HTTP
gestures. Neither an HTTP token nor this test stands for real user gesture,
parent permission, screen, microphone, external provider or input.
"""
import http.client
import json
from threading import Thread
import time
from unittest.mock import patch

from desktop.assistant import delegation
from desktop.host import make_server
from desktop.qa import test_dsh_desktop_scope_request as fixture


class IndependentScopeProposalHost(fixture.OriginalScopeRequestHost):

    def test_private_manual_review_then_project_retirement_and_held_stop(self):
        self.setup_fixture(('operate','hold_observe'))
        self.h.dsh_project='fictional-a'
        web=self.enterContext(make_server(self.h))
        thread=Thread(target=web.serve_forever,args=(.02,),daemon=True)
        thread.start()
        self.addCleanup(thread.join,2)
        self.addCleanup(web.shutdown)

        def command(payload, *, authenticated=True, same_origin=True):
            # Do not print any private token, offer or response in assertions.
            headers={'Content-Type':'application/json'}
            if authenticated:headers['X-Xukong-Key']=web.token
            if same_origin:headers['Origin']=web.origin
            conn=http.client.HTTPConnection('127.0.0.1',web.server_port,timeout=4)
            try:
                conn.request('POST','/api/command',json.dumps(payload).encode(),headers)
                response=conn.getresponse()
                return response.status,json.loads(response.read())
            finally:conn.close()

        def status(payload,expected,**kwargs):
            code,body=command(payload,**kwargs)
            self.assertEqual(code,expected)
            if expected in (200,409):self.assertIs(body.get('ok'),expected==200)
            return body

        def scoped(kind,task,**kwargs):
            return dict(kind=kind,taskId=task.task_id,revision=task.revision,**kwargs)

        with patch('desktop.dsh_visual.pet_scope.Platform.open',side_effect=AssertionError('unexpected device')) as device, \
             patch('desktop.dsh_visual.__main__.open_screen',side_effect=AssertionError('unexpected screen')) as screen:
            # A tool request is settled metadata only. No implicit Attempt.
            status(dict(kind='text',text='DSH 本机虚构任意任务甲'),200)
            a,first=self.terminal(1)
            self.no_device(a,first)
            self.assertEqual(a['dshScopeRequest'],dict(taskId=first.task_id, revision=1,
                turn=1,need='operate',status='requested_not_authorized'))
            self.assertTrue(self.g.natural_shutdown_confirmed())
            self.assertEqual(self.h._pet_preview._fixture_source,None)
            calls=len(self.server.calls)
            self.assertEqual(calls,2)
            # Proposal metadata cannot stand in for the actual private-page offer.
            prepare=scoped('dsh_preview_prepare',first)
            status(prepare,404,authenticated=False)
            status(prepare,404,same_origin=False)
            status(dict(prepare,revision=2),409)
            status(dict(prepare,scopeRequest='operate'),409)
            status(scoped('dsh_preview_start',first,offerId='a'*32),409)
            for kind in ('prepare','read','grant','step','discard','presence'):
                status(scoped('dsh_scope_'+kind,first),409)
            self.assertIsNone(self.h._pet_preview.attempt)
            self.assertEqual(len(self.server.calls),calls)
            # An explicit synthetic private-page command can create only the
            # pre-existing local metadata-only Attempt. No device/Scope.
            offer=status(prepare,200).get('previewOffer')
            self.assertIsInstance(offer,dict)
            offer_id=offer.get('offerId')
            self.assertIsInstance(offer_id,str)
            self.assertEqual(len(offer_id),32)
            attempt=self.h._pet_preview.attempt
            self.assertIs(attempt.task,first)
            self.assertIsNone(attempt.scope)
            start=scoped('dsh_preview_start',first,offerId=offer_id)
            status(start,200)
            self.wait(lambda:self.h.snapshot().get('dshPreview',{}).get('status')=='awaiting_permissions',seconds=5)
            self.assertTrue(attempt.started and attempt.local_only)
            self.assertIsNone(attempt.scope)
            self.assertIsNone(self.h._pet_preview._platform)
            self.assertEqual(self.h._pet_preview.modes,frozenset())
            self.assertNotIn('scopeAvailable',self.h.snapshot()['dshPreview'])
            self.assertEqual(self.h.snapshot()['dshScopeRequest'],a['dshScopeRequest'])
            status(start,409)
            status(scoped('dsh_scope_prepare',first,offerId=offer_id),409)
            self.assertEqual(len(self.server.calls),calls)
            # Selection A->B->A retires the exact old Attempt and proposal;
            # old task and private offer cannot revive or consume another turn.
            self.h.dsh_project='fictional-b'
            self.h.dsh_project='fictional-a'
            self.assertTrue(attempt.stop.is_set())
            self.assertEqual(attempt.status,'cancelled')
            self.assertFalse(delegation.current(self.app,first))
            self.assertNotIn('dshScopeRequest',self.h.snapshot())
            status(start,409)
            status(prepare,409)
            status(scoped('dsh_stop',first),409)
            self.assertEqual(len(self.server.calls),calls)
            # Actual SDK tool executed and final model stream is held. Stop
            # before final terminal must never publish request/Attempt again.
            status(dict(kind='text',text='DSH 本机虚构另一任务乙'),200)
            self.wait(self.server.held.is_set)
            second=self.h._dsh_task
            process=self.g._process
            self.assertNotEqual(first.task_id,second.task_id)
            self.assertEqual(second.revision,1)
            self.assertNotIn('dshScopeRequest',self.h.snapshot())
            status(scoped('dsh_stop',first),409)
            status(scoped('dsh_preview_prepare',second),409)
            self.assertTrue(delegation.current(self.app,second))
            status(scoped('dsh_stop',second),200)
            self.server.release.set()
            self.wait(self.g.natural_shutdown_confirmed,seconds=5)
            time.sleep(.12)
            self.assertIsInstance(process.returncode,int)
            self.assertFalse(delegation.current(self.app,second))
            self.assertNotIn('dshScopeRequest',self.h.snapshot())
            self.assertNotIn('dshPreview',self.h.snapshot())
            self.assertTrue(self.h._pet_preview.attempt is None or self.h._pet_preview.attempt is attempt)
            self.assertIsNone(attempt.scope)
            status(scoped('dsh_preview_prepare',second),409)
            self.assertEqual([(m,n) for m,n,_ in self.server.calls],
                [('operate',1),('operate',2),('hold_observe',1),('hold_observe',2)])
            self.assertEqual(self.server.errors,0)
            device.assert_not_called()
            screen.assert_not_called()
