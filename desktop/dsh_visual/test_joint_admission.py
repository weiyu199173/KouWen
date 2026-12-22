"""P0 joint gate: existing linked CLI / original Host / locked SDK / local recipient.
Only virtual frames, a virtual input counter, a fake key and a temporary profile.
"""
import base64
from contextlib import closing, nullcontext, redirect_stdout, redirect_stderr
from functools import partial
from http.server import ThreadingHTTPServer
import io
import json
import sqlite3
from threading import Thread
import unittest
from unittest.mock import patch

from PIL import Image
from desktop.assistant.test_dsh import Messages, SDK
from desktop.dsh_visual import VisualModel, __main__ as cli, test_owner_lifetime as lifetime


@unittest.skipUnless(SDK.is_dir(), "requires exact installed DSH lock for loopback")
class JointAdmission(unittest.TestCase):
    def exercise(self, mode):
        h=lifetime.OwnerLifetime()
        h.setUp()
        self.addCleanup(h.doCleanups)
        fx=h.fx
        colors=[]; errors=[]; routes=[]
        class Receiver(Messages):
            def do_POST(handler):
                routes.append(handler.path.rsplit('/',1)[-1])
                super().do_POST()
        server=ThreadingHTTPServer(('127.0.0.1',0),Receiver)
        server.calls=[];server.hold=False
        def answer(body):
            try:
                self.assertEqual(body.get('tools',[]),[])
                self.assertNotIn('dsh_session_log',body);self.assertNotIn('dsh_plugin_packages',body)
                self.assertEqual(len(body['messages']),1)
                content=body['messages'][0]['content']
                [source]=[block['source'] for block in content if block['type']=='image']
                self.assertEqual(source['type'],'base64')
                self.assertIn(source['media_type'],('image/png','image/webp'))
                with Image.open(io.BytesIO(base64.b64decode(source['data'],validate=True))) as img:
                    self.assertEqual(source['media_type'],Image.MIME[img.format])
                    self.assertEqual(img.size,(10,10))
                    pixels=list(img.convert('RGB').getdata())
                # Match *all* decoded pixels; allow small codec differences.
                target=(255,255,255) if not colors else (0,0,255)
                self.assertTrue(all(max(abs(a-b) for a,b in zip(pixel,target))<=8 for pixel in pixels))
                colors.append(target)
                [text]=[block['text'] for block in content if block['type']=='text'
                        and h.target.goal in block['text'] and 'historyPixelSize' in block['text']]
                data=json.loads(text.rsplit('\n',1)[1])
                self.assertEqual(data['goal'],h.target.goal)
                self.assertEqual(bool(data['history']),len(colors)>1)
                if mode=='revoke-after-receipt' and len(colors)==1:
                    self.assertEqual(h.lifecycle('close'),'closed')
                action=dict(action='key',key='Tab') if len(colors)==1 else dict(action='done')
                return json.dumps(dict(evidence='synthetic',expected='manual check',**action))
            except Exception as exc:
                errors.append(exc)
                return 'fixture evidence mismatch'
        server.answer=answer
        Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close);self.addCleanup(server.shutdown)
        flags=['--upload-screen-to-files','--allow-input','--steps','3','--progress-profile',
               str(fx.app.path.parent),'--delegation-project','项目乙' if mode=='wrong-project' else '项目甲']
        with (patch.dict(cli.os.environ,{'DEEPSEEK_API_KEY':'offline-fixture'},clear=False),
              patch.object(cli,'VisualModel',partial(VisualModel,fixture_port=server.server_port)),
              patch.object(cli,'lease',return_value=nullcontext()),patch.object(cli,'open_screen',fx.open),
              patch('desktop.control.cli.review',fx.open_review),patch('builtins.input',return_value='确认此修订'),
              redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO())):
            rc=cli.main(flags)
        if errors: raise errors[0]
        if mode=='wrong-project':
            self.assertNotEqual(rc,0);self.assertFalse(routes);fx.open.assert_not_called();fx.io.send.assert_not_called()
        elif mode=='revoke-after-receipt':
            # The original authorized upload cannot be unsent. No next turn,
            # device event or verified outcome can be inferred from the reply.
            self.assertEqual(routes,['files','messages'])
            self.assertEqual(len(colors),1);fx.io.send.assert_not_called()
            self.assertNotEqual(fx.outcome(),'user_verified')
        else:
            self.assertEqual(rc,0);fx.io.send.assert_called_once()
            self.assertEqual(routes,['files','messages','files','messages'])
            self.assertEqual(len(colors),2);self.assertEqual(fx.outcome(),'user_verified')
            with closing(sqlite3.connect(fx.app.path)) as db:
                self.assertEqual(db.execute('SELECT task_id, state FROM visual_input_receipt').fetchall(),
                                 [(h.target.task_id,'submitted')])

    def test_linked_original_and_readback_images_match_recipient_after_one_fixture_input(self):
        self.exercise('allowed')

    def test_revoke_during_actual_local_response_refuses_already_admitted_suggestion(self):
        self.exercise('revoke-after-receipt')

    def test_other_project_never_opens_screen_or_contacts_the_receiver(self):
        self.exercise('wrong-project')
