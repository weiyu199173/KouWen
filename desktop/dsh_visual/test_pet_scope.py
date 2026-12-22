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
        self.setup_app()
        self.api=self.enterContext(ThreadingHTTPServer(('127.0.0.1',0),Receiver))
        self.api.seen=[];self.api.calls=[];self.api.files=[];self.api.file_status=200;self.api.hold=False
        self.api.answer=lambda _:json.dumps(dict(action='key',key='Tab',evidence='white',expected='change'))
        serving=threading.Thread(target=self.api.serve_forever,daemon=True);serving.start()
        self.addCleanup(serving.join,2);self.addCleanup(self.api.shutdown)
        self.io=Mock();self.io.surface.return_value=Surface(55,32,16,1,8,32)
        self.io.grab.side_effect=lambda _:Image.new('RGB',(32,16),'white')
        self.io.ready.return_value=True
        p=self.host._pet_preview._platform
        p.focus_delay=0;p.open=lambda:ForegroundScreen(self.io);p.screen_lease=nullcontext
        p.destination=LoopbackReceiver(self.api.server_port)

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
