"""The real pet/Host/SDK with fake pixels, input and a strictly localhost receiver."""
import json
import threading
import unittest
from contextlib import nullcontext
from http.server import ThreadingHTTPServer
from unittest.mock import Mock
from PIL import Image
from desktop.assistant.test_dsh import Messages, SDK
from desktop.dsh_visual import test_pet_handoff as handoff
from desktop.dsh_visual.native import ForegroundScreen,Surface
from desktop.dsh_visual.scope_relay import LoopbackReceiver


class Receiver(Messages):
    def do_POST(self):
        n=int(self.headers['Content-Length'])
        if self.path=='/v1/messages':
            self.server.seen.append((self.path,dict(self.headers)))
            return super().do_POST()
        data=self.rfile.read(n)
        self.server.seen.append((self.path,dict(self.headers)))
        self.server.files.append(data)
        if getattr(self.server,'after_files',None):self.server.after_files()
        self.send_response(self.server.file_status)
        self.send_header('Content-Type','application/json');self.end_headers()
        from email import policy
        from email.parser import BytesParser
        parts=BytesParser(policy=policy.default).parsebytes(('Content-Type: '+self.headers['Content-Type']+'\r\n\r\n').encode()+data)
        image=next(p for p in parts.iter_parts() if p.get_filename() is not None)
        self.wfile.write(json.dumps(dict(id='file_synthetic',type='file',filename='frame.webp',
            mime_type=image.get_content_type(),size_bytes=len(image.get_payload(decode=True)),created_at='2026-01-01T00:00:00Z')).encode())


class PetScope(unittest.TestCase):
    setup_app=handoff.PetHandoff.setup_app
    pages=handoff.PetHandoff.pages
    def setUp(self):
        self.api=self.enterContext(ThreadingHTTPServer(('127.0.0.1',0),Receiver))
        self.api.seen=[];self.api.calls=[];self.api.files=[];self.api.file_status=200;self.api.hold=False
        self.api.answer=lambda _:json.dumps(dict(action='key',key='Tab',evidence='white',expected='change'))
        serving=threading.Thread(target=self.api.serve_forever,daemon=True);serving.start()
        self.addCleanup(serving.join,2);self.addCleanup(self.api.shutdown)
        self.io=Mock();self.io.surface.return_value=Surface(55,32,16,1,8,32)
        self.io.grab.side_effect=lambda _:Image.new('RGB',(32,16),'white')
        self.io.ready.return_value=True
        from desktop.dsh_visual.pet_scope import Platform, ScopeAccess
        p=Platform()
        p.focus_delay=0;p.open=lambda:ForegroundScreen(self.io);p.screen_lease=nullcontext
        p.destination=LoopbackReceiver(self.api.server_port)
        modes = getattr(self, 'modes', frozenset({'local', 'send', 'input'}))
        self.setup_app(ScopeAccess(p, modes) if modes else None)

    def test_local_reads_original_frame_no_network_no_model_claim_no_input(self):
        from desktop.assistant import delegation
        self.pages('awaiting_permissions','scope-local')
        self.assertEqual(self.io.grab.call_count,1);self.assertEqual(self.api.seen,[])
        self.assertTrue(delegation.allow_followup(self.app,self.host._dsh_task))
        self.io.send.assert_not_called()

    def net(self,mode,status):
        self.api.file_status=status
        self.pages('awaiting_permissions','scope-'+mode)
        self.assertEqual([p for p,_ in self.api.seen],['/v1/files','/v1/messages'])
        msg=self.api.calls[0]
        blocks=msg['messages'][0]['content']
        self.assertEqual([b['type'] for b in blocks],['text','image'])
        self.assertIn('用户合成的清单',blocks[0]['text']);self.assertNotIn('Normalized copy',str(msg))
        self.assertEqual(blocks[1]['source']['type'],'file' if status==200 else 'base64')
        self.assertEqual(self.io.send.call_count,int(mode=='input'))
    @unittest.skipUnless(SDK.is_dir(),'locked local SDK not installed')
    def test_send_only_to_exact_receiver_file_reference_no_input(self):
        self.net('send',200)
    @unittest.skipUnless(SDK.is_dir(),'locked local SDK not installed')
    def test_inline_same_host_same_image_input_only_after_separate_gesture(self):
        self.net('input',404)

    def bind(self):
        import time
        self.host.command(dict(kind='text',text='DSH 本地合成测试'))
        self.wait(lambda:self.host.snapshot().get('dshPreview',{}).get('status')=='ready')
        task=self.host._dsh_task
        self.watch_token=None
        self.ids=dict(taskId=task.task_id,revision=task.revision)
        pre=self.call('dsh_preview_prepare')
        self.ids['offerId']=pre['previewOffer']['offerId']
        self.assertEqual(self.call('dsh_preview_start'),{})
        self.wait(lambda:self.host.snapshot().get('dshPreview',{}).get('status')=='awaiting_permissions')
    def call(self,kind,**kwargs):
        return self.host._pet_preview.command(self.host,dict(kind=kind,**(self.ids|kwargs)))
    def wait(self,f):
        import time
        deadline=time.monotonic()+7
        while time.monotonic()<deadline:
            if f():return
            time.sleep(.12)
        self.fail('condition did not settle; phase='+str(getattr(getattr(self.host._pet_preview.attempt,'scope',None),'phase',None))+' reads/writes/input='+str(self.counters()))
    def prepared(self,mode):
        reply=self.call('dsh_scope_prepare',mode=mode)['permissionScope']
        self.wait(lambda:self.call('dsh_scope_read')['permissionScope']['phase']=='offered')
        self.watch_token=reply['scopeId']
        return reply['scopeId']
    def watching(self):
        done=threading.Event()
        def poll():
            while not done.wait(.21):
                token=self.watch_token
                scope=self.call('dsh_scope_read',scopeId=token) if token else None
                if not done.is_set() and scope and (nonce:=scope['permissionScope']['presenceId']):
                    self.call('dsh_scope_presence',scopeId=token,presenceId=nonce)
        th=threading.Thread(target=poll,daemon=True);th.start()
        self.addCleanup(th.join,1);self.addCleanup(done.set)
        return done
    def wait_for_terminal(self, *phases):
        # Avoid competing with the worker's ledger writes while observing
        # completion. Still require a successful original API read afterwards.
        scope = self.host._pet_preview.attempt.scope
        self.wait(lambda: scope.phase in phases)
        self.assertIs(self.host._pet_preview.attempt.scope, scope)
        result = self.call('dsh_scope_read')
        self.assertIsNotNone(result)
        self.assertIn(result['permissionScope']['phase'], phases)

    def test_unstable_foreground_never_offered_for_consent(self):
        from dataclasses import replace
        self.bind()
        original = self.io.surface.return_value
        for delta in (dict(focus=56), dict(owner=9), dict(generation=33),
                      dict(display=2), dict(width=64), dict(height=32)):
            with self.subTest(delta=delta):
                self.io.surface.side_effect = [original, replace(original, **delta)]
                result = self.call('dsh_scope_prepare', mode='local')['permissionScope']
                self.wait(lambda: self.host._pet_preview.attempt.scope.phase != 'selecting')
                detail = self.call('dsh_scope_read', scopeId=result['scopeId'])['permissionScope']
                self.assertEqual(detail['phase'], 'unavailable')
                self.assertIsNone(detail['target'])
                self.assertIsNone(self.call('dsh_scope_grant', scopeId=result['scopeId']))
                self.assertEqual(self.counters(), (0, 0, 0))

    def test_revocation_during_first_sample_stops_selection(self):
        self.bind()
        sampled = threading.Event()
        def withdraw():
            self.call('dsh_preview_cancel')
            sampled.set()
            return self.io.surface.return_value
        self.io.surface.side_effect = withdraw
        self.call('dsh_scope_prepare', mode='local')
        self.assertTrue(sampled.wait(2))
        scope = self.host._pet_preview.attempt.scope
        self.assertTrue(scope.stop.is_set())
        self.assertIsNone(scope.surface)
        self.assertEqual(self.counters(), (0, 0, 0))

    def test_preparing_a_scope_does_not_extend_initial_review(self):
        import time
        self.bind()
        attempt = self.host._pet_preview.attempt
        attempt.deadline = time.monotonic() + 10
        self.prepared('local')
        self.assertLessEqual(attempt.scope.deadline, attempt.deadline)
        attempt.deadline = time.monotonic() - 1
        self.assertIsNone(self.call('dsh_scope_grant', scopeId=self.watch_token))
        self.assertTrue(attempt.scope.stop.is_set())
        self.assertEqual(self.host.snapshot()['dshPreview']['status'], 'expired')
        self.assertEqual(self.counters(), (0, 0, 0))

    def test_granted_local_scope_uses_its_own_lifetime(self):
        import time
        self.bind()
        token = self.prepared('local')
        self.watching()
        self.assertEqual(self.call('dsh_scope_grant', scopeId=token), {})
        self.host._pet_preview.attempt.deadline = time.monotonic() - 1
        self.wait_for_terminal('local_viewed')
        self.assertEqual(self.counters(), (1, 0, 0))

    def test_expiry_during_final_followup_check_cannot_start_provider(self):
        import time
        from unittest.mock import patch
        self.bind()
        token = self.prepared('local')
        scope = self.host._pet_preview.attempt.scope
        def expire(*_):
            scope.deadline = time.monotonic() - 1
            return True
        with patch('desktop.assistant.delegation.allow_followup', side_effect=expire):
            self.assertIsNone(self.call('dsh_scope_grant', scopeId=token))
        self.assertFalse(scope.used)
        self.assertTrue(scope.stop.is_set())
        self.assertEqual(self.counters(), (0, 0, 0))

    def check_interrupted_read(self, cancel):
        from unittest.mock import patch
        self.bind()
        self.prepared('local')
        waiting, release = threading.Event(), threading.Event()
        replies = []

        def wait_for_read(*_):
            waiting.set()
            return release.wait(3)

        with patch('desktop.assistant.delegation.projection_ready', side_effect=wait_for_read):
            reader = threading.Thread(target=lambda: replies.append(self.call('dsh_scope_read')))
            reader.start()
            try:
                self.assertTrue(waiting.wait(2))
                if cancel:
                    self.assertEqual(self.call('dsh_preview_cancel'), {})
                else:
                    self.assertIsNotNone(self.call('dsh_scope_prepare', mode='input'))
                self.assertTrue(reader.is_alive())
            finally:
                release.set()
                reader.join(2)
        self.assertEqual(replies, [None])
        self.assertEqual(self.counters(), (0, 0, 0))

    def test_cancel_during_status_read(self):
        self.check_interrupted_read(True)

    def test_mode_switch_during_status_read(self):
        self.check_interrupted_read(False)

    def test_projection_during_brief_ledger_write(self):
        import sqlite3
        from contextlib import closing
        self.bind()
        token = self.prepared('local')
        with closing(sqlite3.connect(self.app.path, check_same_thread=False)) as db:
            db.execute("BEGIN EXCLUSIVE")
            release = threading.Timer(.005, db.rollback)
            release.start()
            try:
                state = self.call('dsh_scope_read', scopeId=token)
            finally:
                release.join()
            self.assertIsNotNone(state)
            self.assertEqual(state['permissionScope']['phase'], 'offered')
            db.execute("BEGIN EXCLUSIVE")
            self.assertIsNone(self.call('dsh_scope_read', scopeId=token))
            self.assertIsNone(self.call('dsh_scope_grant', scopeId=token))
            self.assertEqual(self.call('dsh_preview_cancel'), {})
        self.assertEqual(self.counters(), (0, 0, 0))

    def test_unavailable_task_read_cannot_grant_or_expose_scope(self):
        from unittest.mock import patch
        self.bind()
        token = self.prepared('input')
        with patch('desktop.assistant.delegation.current', return_value=False):
            self.assertIsNone(self.call('dsh_scope_read', scopeId=token))
            self.assertIsNone(self.call('dsh_scope_grant', scopeId=token))
        self.assertFalse(self.host._pet_preview.attempt.scope.used)
        self.assertEqual(self.counters(), (0, 0, 0))

    def counters(self):
        return self.io.grab.call_count,len(self.api.seen),self.io.send.call_count

    def test_original_association_is_not_permission_and_modes_cannot_be_widened(self):
        self.bind()
        self.assertIsNone(self.call('dsh_scope_grant',scopeId=self.ids['offerId']))
        self.assertIsNone(self.call('dsh_scope_prepare',mode='local',allowInput=True))
        self.assertIsNone(self.call('dsh_scope_prepare',mode='window'))
        self.assertIsNone(self.call('dsh_scope_prepare',mode='local',offerId='0'*32))
        ticket=self.prepared('local')
        self.assertIsNone(self.call('dsh_scope_grant',scopeId=ticket,deadline=99999))
        self.assertIsNone(self.call('dsh_scope_grant',scopeId=ticket,revision=2))
        self.assertEqual(self.counters(),(0,0,0))

    def test_replaced_receiver_source_generation_or_expiry_never_releases_pixels(self):
        from dataclasses import replace
        import time
        self.bind()
        old=self.prepared('input')
        self.host._pet_preview._platform.destination=LoopbackReceiver(self.api.server_port)
        self.assertIsNone(self.call('dsh_scope_grant',scopeId=old))
        old=self.prepared('local')
        self.host._pet_preview.attempt.scope.deadline=time.monotonic()-1
        self.assertIsNone(self.call('dsh_scope_grant',scopeId=old))
        new=self.prepared('local')
        self.assertIsNone(self.call('dsh_scope_grant',scopeId=old))
        self.watching()
        self.io.surface.return_value=replace(self.io.surface.return_value,generation=33)
        self.assertEqual(self.call('dsh_scope_grant',scopeId=new),{})
        self.wait(lambda:self.call('dsh_scope_read')['permissionScope']['phase']=='unavailable')
        self.assertEqual(self.counters(),(0,0,0))

    def test_missing_remote_or_unknown_target_never_opens_capture(self):
        from dataclasses import replace
        self.bind()
        self.host._pet_preview._platform.destination=None
        self.assertIsNotNone(self.call('dsh_scope_prepare',mode='input'))
        self.wait(lambda:self.call('dsh_scope_read')['permissionScope']['phase']=='unavailable')
        self.io.surface.return_value=replace(self.io.surface.return_value,generation=None)
        self.assertIsNotNone(self.call('dsh_scope_prepare',mode='local'))
        self.wait(lambda:self.call('dsh_scope_read')['permissionScope']['phase']=='unavailable')
        self.assertEqual(self.counters(),(0,0,0))

    @unittest.skipUnless(SDK.is_dir(),'locked local SDK not installed')
    def test_input_grant_is_not_step_approval_and_refusal_never_returns_input(self):
        self.bind();token=self.prepared('input');self.watching()
        self.assertEqual(self.call('dsh_scope_grant',scopeId=token),{})
        self.assertIsNone(self.call('dsh_scope_grant',scopeId=token))
        self.assertIsNone(self.call('dsh_scope_step',scopeId=token,actionId=token,accept=True))
        self.wait(lambda:self.host._pet_preview.attempt.scope.phase=='step')
        action=self.call('dsh_scope_read',scopeId=token)['permissionScope']['actionId']
        self.assertEqual(self.call('dsh_scope_step',scopeId=token,actionId=action,accept=False),{})
        self.assertIsNone(self.call('dsh_scope_step',scopeId=token,actionId=action,accept=True))
        self.wait_for_terminal('finished')
        self.assertEqual(len(self.api.seen),2);self.io.send.assert_not_called()

    @unittest.skipUnless(SDK.is_dir(),'locked local SDK not installed')
    def test_actual_files_already_read_then_owner_cancel_means_no_messages_or_input(self):
        import time
        self.bind();token=self.prepared('input');self.watching()
        ended=threading.Event()
        def withdraw():
            if self.call('dsh_preview_cancel')=={}:ended.set()
        self.api.after_files=withdraw
        self.assertEqual(self.call('dsh_scope_grant',scopeId=token),{})
        self.assertTrue(ended.wait(8))
        time.sleep(.7)
        self.assertEqual([path for path,_ in self.api.seen],['/v1/files'])
        self.assertIsNone(self.call('dsh_scope_grant',scopeId=token));self.io.send.assert_not_called()

    @unittest.skipUnless(SDK.is_dir(),'locked local SDK not installed')
    def test_actual_files_received_then_target_owner_replaced_means_no_messages(self):
        from dataclasses import replace
        self.bind();token=self.prepared('send');self.watching();ended=threading.Event()
        def move():
            self.io.surface.return_value=replace(self.io.surface.return_value,owner=99)
            ended.set()
        self.api.after_files=move
        self.assertEqual(self.call('dsh_scope_grant',scopeId=token),{})
        self.assertTrue(ended.wait(8))
        self.wait_for_terminal('finished', 'unavailable')
        self.assertEqual([path for path,_ in self.api.seen],['/v1/files'])
        self.io.send.assert_not_called()

    def test_lost_page_after_grant_never_opens_capture_or_sends(self):
        self.bind();token=self.prepared('local')
        self.assertEqual(self.call('dsh_scope_grant',scopeId=token),{})
        # No page, no challenge response. Reading a stale scope must not renew it.
        self.wait_for_terminal('disconnected')
        self.assertEqual(self.counters(),(0,0,0))

    @unittest.skipUnless(SDK.is_dir(),'locked local SDK not installed')
    def test_lost_page_after_files_no_new_messages_even_with_fresh_grant(self):
        self.bind();token=self.prepared('input');end_watch=self.watching()
        self.api.after_files=end_watch.set
        self.assertEqual(self.call('dsh_scope_grant',scopeId=token),{})
        self.wait_for_terminal('disconnected')
        self.assertEqual([path for path,_ in self.api.seen],['/v1/files'])
        self.io.send.assert_not_called()

    @unittest.skipUnless(SDK.is_dir(),'locked local SDK not installed')
    def test_unknown_input_then_page_dies_no_new_local_review_capture(self):
        import sqlite3,time
        self.bind();token=self.prepared('input');end_watch=self.watching();attempted=threading.Event();counts=[]
        def uncertain(*_):
            counts.append(self.counters());end_watch.set();attempted.set()
            raise OSError('synthetic unconfirmed post')
        self.io.send.side_effect=uncertain
        self.assertEqual(self.call('dsh_scope_grant',scopeId=token),{})
        self.wait(lambda:self.host._pet_preview.attempt.scope.phase=='step')
        action=self.call('dsh_scope_read',scopeId=token)['permissionScope']['actionId']
        self.assertEqual(self.call('dsh_scope_step',scopeId=token,actionId=action,accept=True),{})
        self.assertTrue(attempted.wait(3))
        # This page was killed: it cannot issue further private reads, including while
        # the device receipt transaction is committing. Observe the worker externally.
        self.wait(lambda:self.host._pet_preview.attempt.scope.phase=='disconnected')
        time.sleep(.2)
        self.assertEqual(self.counters(),counts[0])
        self.assertEqual(counts[0][1:],(2,1))
        with sqlite3.connect(self.app.path) as db:
            self.assertEqual(db.execute('SELECT state FROM visual_input_receipt').fetchall(),[('unknown',)])

    @unittest.skipUnless(SDK.is_dir(),'locked local SDK not installed')
    def test_receipt_commit_locked_keeps_intent_and_explicit_unknown_without_reissue(self):
        import sqlite3,time
        self.bind();token=self.prepared('input');end_watch=self.watching();attempted=threading.Event();counts=[]
        reader=sqlite3.connect(self.app.path,check_same_thread=False,timeout=0)
        self.addCleanup(reader.close)
        def hold_reader(*_):
            reader.execute('BEGIN')
            reader.execute('SELECT state FROM visual_input_receipt').fetchall()
            counts.append(self.counters());end_watch.set();attempted.set()
            raise OSError('uncertain simulated submission')
        self.io.send.side_effect=hold_reader
        self.assertEqual(self.call('dsh_scope_grant',scopeId=token),{})
        self.wait(lambda:self.host._pet_preview.attempt.scope.phase=='step')
        action=self.call('dsh_scope_read',scopeId=token)['permissionScope']['actionId']
        self.assertEqual(self.call('dsh_scope_step',scopeId=token,actionId=action,accept=True),{})
        self.assertTrue(attempted.wait(3))
        self.wait(lambda:self.host._pet_preview.attempt.scope.uncertain_input)
        self.assertEqual(reader.execute('SELECT state FROM visual_input_receipt').fetchall(),[('intent',)])
        reader.rollback()
        self.wait(lambda:self.host._pet_preview.attempt.scope.phase=='disconnected')
        view=self.call('dsh_scope_read')['permissionScope']
        self.assertTrue(view['uncertainInput']);self.assertIsNone(view['image']);self.assertIsNone(view['actionId'])
        self.assertEqual(self.counters(),counts[0]);self.assertEqual(counts[0][1:],(2,1))
        self.assertEqual(reader.execute('SELECT state FROM visual_input_receipt').fetchall(),[('intent',)])
