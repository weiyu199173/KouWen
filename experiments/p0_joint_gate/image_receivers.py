"""Linux, offline, synthetic pixels: actual visual gateway + pinned SDK to two loopback receivers."""
import base64
from contextlib import contextmanager
from email.parser import BytesParser
from email import policy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
import time
import unittest
from unittest.mock import patch

from PIL import Image
from desktop.assistant import Assistant, delegation
from desktop.assistant.dsh import DshTurnFailure
from desktop.control.loop import Frame
from desktop.control.readback import TargetScope
from desktop.dsh_visual import VisualModel
from desktop.dsh_visual.__main__ import cancellable


# Only fake input: two distinguishable synthetic black/white patterns. Recording never touches disk.
def frame(inverse=False):
    img = Image.new('RGB', (32, 16), 'white' if inverse else 'black')
    img.paste('black' if inverse else 'white', (16, 0, 32, 16))
    out = io.BytesIO()
    img.save(out, 'PNG')
    return Frame(out.getvalue(), 32, 16, 42, time.monotonic(), target_scope=TargetScope(12, 1, 32, 16, 44))


def polarity(raw):  # Verify decoded position AND dimensions, not just an image block or a WebP header.
    with Image.open(io.BytesIO(raw), formats=['WEBP','PNG']) as img:
        assert img.size == (32, 16)
        gray = img.convert('L')
        left = gray.crop((0, 0, 16, 16)).getextrema()
        right = gray.crop((16, 0, 32, 16)).getextrema()
        inverse = left[0] > 245 and right[1] < 10
        assert inverse or (left[1] < 10 and right[0] > 245)
        return inverse


def sse(handler):
    handler.send_response(200)
    handler.send_header('content-type', 'text/event-stream')
    handler.end_headers()
    answer = json.dumps(dict(action='wait', evidence='synthetic', expected='review'))
    for e in [dict(type='message_start',message=dict(id='fake-msg',model='deepseek-flash',
             usage=dict(input_tokens=1,output_tokens=0))),
             dict(type='content_block_start',index=0,content_block=dict(type='text',text='')),
             dict(type='content_block_delta',index=0,delta=dict(type='text_delta',text=answer)),
             dict(type='content_block_stop',index=0),dict(type='message_delta',delta=dict(stop_reason='end_turn'),
                  usage=dict(output_tokens=1)),dict(type='message_stop')]:
        handler.wfile.write(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n".encode())


@contextmanager
def receiver(mode):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*_): pass
        def do_POST(self):
            r = self.server
            path = self.path.rsplit('/', 1)[-1]
            r.calls.append((self.command, path))
            if mode != 'sink':
                r.valid_routes.append(self.path in ('/v1/files','/v1/messages') and
                                      self.headers['Host'] == f'127.0.0.1:{r.server_port}')
            raw = self.rfile.read(int(self.headers['content-length']))
            if mode == 'sink':
                self.send_error(400)
                return
            if path == 'files':
                prefix = ('Content-Type: '+self.headers['content-type']+'\r\n\r\n').encode()
                part, = [v for v in BytesParser(policy=policy.default).parsebytes(prefix+raw).iter_parts()
                         if v.get_param('name', header='content-disposition') == 'file']
                mime=part.get_content_type()
                if mime not in ('image/png','image/webp'):raise ValueError('unexpected fixture MIME: '+mime)
                image = part.get_payload(decode=True)
                r.images.append(image)
                if mode == 'hold':
                    r.received.set()
                    if not r.release.wait(8):
                        return
                if mode in ('inline','hold'):
                    try: self.send_error(404)
                    except OSError: pass
                    finally: r.response_done.set()
                    return
                if mode == 'file_redirect':
                    self.send_response(307); self.send_header('Location',r.alternate);self.end_headers(); return
                buf = json.dumps(dict(type='file', id='file_synthetic_current', mime_type=mime,
                    size_bytes=len(image), created_at='2026-01-01T00:00:00Z',
                    filename=('dsh-synthetic.png' if mime=='image/png' else 'dsh-synthetic.webp'))).encode()
                self.send_response(200); self.send_header('content-type','application/json');self.end_headers()
                self.wfile.write(buf); return
            if path == 'messages':
                body=json.loads(raw);r.messages.append(body)
                if mode == 'msg_redirect':
                    self.send_response(307);self.send_header('Location',r.alternate);self.end_headers();return
                sse(self);return
            self.send_error(404)
        def do_GET(self): self.server.calls.append(('GET','unexpected')); self.send_error(405)
        def do_DELETE(self): self.server.calls.append(('DELETE','unexpected')); self.send_error(405)
    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as srv:
        srv.calls=[];srv.valid_routes=[];srv.images=[];srv.messages=[];srv.release=Event();srv.received=Event();srv.response_done=Event()
        th=Thread(target=srv.serve_forever,args=(.02,),daemon=True);th.start()
        try: yield srv
        finally:
            srv.release.set();srv.shutdown();th.join(2)


class ImageReceivers(unittest.TestCase):
    def setUp(self):
        # Product sanitizes the inherited worker environment; do not use any configured user's runtime.
        self.enterContext(patch.dict('os.environ', {'PATH': os.environ['PATH']}, clear=True))
        tmp=self.enterContext(TemporaryDirectory())
        self.app=Assistant(Path(tmp)/'synthetic.sqlite3')
        self.task=delegation.start(self.app,'fixture-project','FICTION_FIRST')
        self.addCleanup(self.app._dsh_live_creator.close)
        self.sink=self.enterContext(receiver('sink'))
        self.addCleanup(lambda:self.assertEqual(self.sink.calls,[]))

    def start(self,mode):
        srv=self.enterContext(receiver(mode))
        srv.alternate=f'http://127.0.0.1:{self.sink.server_port}/never-authorized'
        self.addCleanup(lambda:self.assertTrue(all(srv.valid_routes), 'unexpected path or receiver'))
        return srv

    def spawn(self,srv,task):
        model=VisualModel('offline-fixture',lambda:not delegation.current(self.app,task),
            fixture_port=srv.server_port,task=task,owner_check=lambda:delegation.responsive(self.app,task))
        self.addCleanup(model.reset)
        return model

    def call(self,model,task,img,*,screen=True,stop=None):
        # Real cancellable cross-thread foreground question, reply from a synthetic scope witness;
        # no OS capture, poll of physical input, or input dispatch method exists in this test.
        dec=cancellable(model,stop or Event(),lambda f: screen and f is img)
        return json.loads(dec(task.goal,img,()))

    def wire(self,srv,task,inverse,kind,index):
        self.assertIs(polarity(srv.images[index]),inverse)
        body=srv.messages[index]
        self.assertFalse(body.get('tools'))
        self.assertFalse({'dsh_session_log','dsh_plugin_packages'} & body.keys())
        user,=body['messages'];self.assertEqual(user['role'],'user')
        image,=[e['source'] for e in user['content'] if e['type']=='image']
        if kind=='inline':
            self.assertEqual(image['type'],'base64')
            self.assertEqual(base64.b64decode(image['data'],validate=True),srv.images[index])
        else:
            self.assertEqual(image,{'type':'file','file_id':'file_synthetic_current'})
        prompt,=[e['text'] for e in user['content'] if e['type']=='text' and 'FICTION_' in e['text']]
        ctx=json.loads(prompt.rsplit('\n',1)[-1]);self.assertNotIn(task.task_id,prompt)
        if task.revision==1:
            self.assertEqual(ctx['goal'],task.goal)
        else:
            self.assertNotIn('goal',ctx)
            self.assertEqual((ctx['originalGoal'],ctx['currentRevisionGoal']),(task.original_goal,task.goal))
        self.assertEqual(ctx['history'],[])

    def test_two_revisions_two_real_pixel_patterns_original_goal_is_context_only(self):
        s=self.start('inline');a=self.spawn(s,self.task)
        self.assertEqual(self.call(a,self.task,frame())['action'],'wait')
        self.wire(s,self.task,False,'inline',0)
        revised=delegation.revise(self.app,self.task,'FICTION_SECOND')
        self.assertEqual(revised.revision,2)
        with self.assertRaises((ValueError,RuntimeError)):
            self.call(a,self.task,frame())
        self.assertEqual(s.calls,[('POST','files'),('POST','messages')])
        b=self.spawn(s,revised)
        self.assertEqual(self.call(b,revised,frame(True))['action'],'wait')
        self.wire(s,revised,True,'inline',1)
        self.assertEqual(s.calls,[('POST','files'),('POST','messages')]*2)

    def test_files_upload_exact_current_pattern_and_reference_join(self):
        s=self.start('upload')
        self.assertEqual(self.call(self.spawn(s,self.task),self.task,frame(True))['action'],'wait')
        self.wire(s,self.task,True,'ref',0)
        self.assertEqual(s.calls,[('POST','files'),('POST','messages')])

    def test_messages_redirect_not_sent_to_alternate_or_replayed(self):
        s=self.start('msg_redirect')
        with self.assertRaises((ValueError,RuntimeError, DshTurnFailure)):
            self.call(self.spawn(s,self.task),self.task,frame())
        self.wire(s,self.task,False,'ref',0)
        self.assertEqual(s.calls,[('POST','files'),('POST','messages')])

    def test_files_redirect_does_not_forward_to_alternate(self):
        s=self.start('file_redirect')
        # The existing CLI asked for BOTH Files and Messages on the same destination.
        # A failed Files upload can still send inline pixels to its approved Messages route.
        result=self.call(self.spawn(s,self.task),self.task,frame(True))
        self.assertEqual(result['action'],'wait')
        self.wire(s,self.task,True,'inline',0)
        self.assertEqual(s.calls,[('POST','files'),('POST','messages')])

    def test_stop_during_upload_never_creates_new_authority_or_followup(self):
        s=self.start('hold');m=self.spawn(s,self.task);stop=Event()
        def cancel():
            if s.received.wait(4):stop.set()
        th=Thread(target=cancel,daemon=True);th.start()
        with self.assertRaises((ValueError,RuntimeError)):
            self.call(m,self.task,frame(),stop=stop)
        th.join(4);self.assertTrue(stop.is_set())
        self.assertEqual(s.calls,[('POST','files')])
        # Wait for the actual direct child to settle, not just the Python caller to return.
        end=time.monotonic()+4
        while m._draining and time.monotonic()<end:time.sleep(.01)
        self.assertFalse(m._draining)
        s.release.set()
        self.assertTrue(s.response_done.wait(2), 'first receiver did not finish the held response')
        time.sleep(.5)  # Local observation window only; not proof all SDK descendants exited.
        with self.assertRaises((ValueError,RuntimeError)):
            self.call(m,self.task,frame(),stop=stop)
        self.assertEqual(s.calls,[('POST','files')])

    def test_screen_witness_rejects_before_first_submission(self):
        s=self.start('inline')
        with self.assertRaises((ValueError,RuntimeError)):
            self.call(self.spawn(s,self.task),self.task,frame(),screen=False)
        self.assertEqual(s.calls,[])


if __name__=='__main__':unittest.main(verbosity=2)
