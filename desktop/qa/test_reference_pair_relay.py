"""Real localhost dual-image transport tests, with independently sourced synthetic images."""
from email import policy
from email.parser import BytesParser
import base64
from hashlib import sha256
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
import time
from types import SimpleNamespace
import unittest

from PIL import Image
from desktop.control.loop import Frame
from desktop.dsh_visual.native import Surface
from desktop.dsh_visual.reference_evidence import Bounds, ReferenceWindow
from desktop.dsh_visual.scope_relay import FILES,MESSAGES,decode,dump
from .reference_pair_relay import ApprovedPair,PairRelay,RecordedSource,ROLE


def png(color):
    data=io.BytesIO()
    Image.new('RGBA',(8,8),color).save(data,'PNG')
    return data.getvalue()


def pixels(data):
    with Image.open(io.BytesIO(data),formats=('PNG','WEBP')) as im:
        return sha256(im.convert('RGBA').tobytes()).hexdigest()


class Fixture:
    def __init__(self, equal=False):
        self.live=True
        # Explicit synthetic producer clock; no microphone/screenshot or device.
        self.base=time.monotonic_ns()-500_000_000
        self.now=self.base
        self.surface=Surface(55,8,8,1,77,1)
        self.refs=ReferenceWindow(SimpleNamespace(task_id='fictional-task',revision=1),self.surface,
                                  live=lambda:self.live,clock=lambda:self.now)
        self.source=RecordedSource(self.refs)
        self.now=self.base+300_000_000
        self.data=(png('red'),png('red' if equal else 'blue'))
        def span(a,b):
            return Bounds(self.base+a*1_000_000,self.base+b*1_000_000)
        self.refs.speech(self.refs.origin,1,1,span(10,20),span(80,90))
        self.refs.pointer(self.refs.origin,span(25,26),1,1)
        self.refs.pointer(self.refs.origin,span(50,51),3,2)
        for (a,b),data in zip(((30,40),(100,110)),self.data):
            stamp=(self.base+(a+b)*500_000)/1_000_000_000
            frame=Frame(data,8,8,self.surface.focus,stamp,target_scope=self.surface.witness())
            self.source.record(frame,span(a,b))

    def approval(self,port,dual=True):
        return ApprovedPair(self.source,1,1,'虚构指认只观察',port,lambda:self.live and dual)


class _Sink(BaseHTTPRequestHandler):
    def log_message(self,*_):pass

    def send(self,status,ctype,body):
        self.send_response(status);self.send_header('Content-Type',ctype)
        self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)

    def do_POST(self):
        s=self.server
        raw=self.rfile.read(int(self.headers['Content-Length']))
        try:
            if self.path==FILES:
                form=BytesParser(policy=policy.default).parsebytes(
                    ('Content-Type: '+self.headers['Content-Type']+'\r\n\r\n').encode('ascii')+raw)
                f=next(x for x in form.iter_parts() if x.get_filename() is not None)
                data=f.get_payload(decode=True)
                assert f.get_content_type()=='image/png'
                digest=pixels(data)
                key='file_sink_'+str(len(s.files)+1)
                s.files.append(digest);s.references[key]=digest
                if s.after_file:s.after_file()
                if s.fallback:self.send(404,'application/json',b'{}')
                else:self.send(200,'application/json',dump(dict(id=key,type='file',mime_type='image/png',
                    size_bytes=len(data),created_at='2026-01-01T00:00:00Z')))
                return
            assert self.path==MESSAGES
            body=decode(raw)
            assert body['max_tokens']==1024 and body['stream'] is True and not body.get('tools')
            blocks=body['messages'][0]['content']
            assert len(blocks)==3 and blocks[0]['type']=='text'
            result=[]
            for item in blocks[1:]:
                src=item['source']
                result.append(s.references[src['file_id']] if src['type']=='file'
                              else pixels(base64.b64decode(src['data'],validate=True)))
            s.messages.append(tuple(result));s.prompts.append(blocks[0]['text'])
            events=[dict(type='message_start',message=dict(id='msg_fixture',model='deepseek-flash',
                       usage=dict(input_tokens=1,output_tokens=0))),
                    dict(type='content_block_start',index=0,content_block=dict(type='text',text='')),
                    dict(type='content_block_delta',index=0,delta=dict(type='text_delta',text='只观察')),
                    dict(type='content_block_stop',index=0),
                    dict(type='message_delta',delta=dict(stop_reason='end_turn'),usage=dict(output_tokens=1)),
                    dict(type='message_stop')]
            reply=b''.join(b'event: '+e['type'].encode()+b'\ndata: '+dump(e)+b'\n\n' for e in events)
            self.send(200,'text/event-stream',reply)
        except Exception as e:
            s.failed=type(e).__name__
            self.send(400,'application/json',b'{}')


class PairCases(unittest.TestCase):
    def setUp(self):
        self.sink=self.enterContext(ThreadingHTTPServer(('127.0.0.1',0),_Sink))
        self.sink.files=[];self.sink.messages=[];self.sink.prompts=[];self.sink.references={}
        self.sink.after_file=None;self.sink.failed=None;self.sink.fallback=True
        th=Thread(target=self.sink.serve_forever,kwargs={'poll_interval':.02},daemon=True);th.start()
        self.addCleanup(th.join,1);self.addCleanup(self.sink.shutdown)
        self.fixture=Fixture()

    def start(self):
        self.approved=self.fixture.approval(self.sink.server_port)
        self.relay=self.enterContext(PairRelay(self.approved))

    def post(self,path,raw,ctype):
        conn=HTTPConnection('127.0.0.1',self.relay.port,timeout=3)
        try:
            conn.request('POST',path,body=raw,headers={'x-api-key':self.relay.secret,'Content-Type':ctype})
            res=conn.getresponse();return res.status,res.read()
        finally:conn.close()

    def upload(self,data):
        parts=[
          b'Content-Disposition: form-data; name="expires_after[anchor]"\r\n\r\ncreated_at',
          b'Content-Disposition: form-data; name="expires_after[seconds]"\r\n\r\n604800',
          b'Content-Disposition: form-data; name="file"; filename="fictional.png"\r\nContent-Type: image/png\r\n\r\n'+data]
        return self.post(FILES,b'--x\r\n'+b'\r\n--x\r\n'.join(parts)+b'\r\n--x--\r\n','multipart/form-data; boundary=x')[0]

    def message(self,images):
        blocks=[dict(type='text',text=self.approved.prompt)]
        blocks += [dict(type='image',source=dict(type='base64',media_type='image/png',
                      data=base64.b64encode(data).decode('ascii'))) for data in images]
        return self.post(MESSAGES,dump(dict(model='deepseek-flash',stream=True,
                         messages=[dict(role='user',content=blocks)])),'application/json')[0]

    def assert_counts(self,f,m):
        self.assertEqual((len(self.sink.files),len(self.sink.messages)),(f,m))
        self.assertIsNone(self.sink.failed)

    def test_missing_dual_grant_and_same_pixels_no_receiver(self):
        with self.assertRaises(ValueError):self.fixture.approval(self.sink.server_port,dual=False)
        with self.assertRaises(ValueError):Fixture(equal=True).approval(self.sink.server_port)
        self.assert_counts(0,0)

    def test_reverse_upload_arrival_still_role_order(self):
        self.start();older,current=self.fixture.data
        self.assertEqual(self.upload(current),404)
        self.assertEqual(self.upload(older),404)
        self.assertEqual(self.message([older,current]),200)
        self.assert_counts(2,1)
        self.assertEqual(self.sink.files,[pixels(current),pixels(older)])
        self.assertEqual(self.sink.messages,[(pixels(older),pixels(current))])
        self.assertEqual(self.message([older,current]),403)
        self.assert_counts(2,1)

    def test_wrong_image_never_forwarded(self):
        self.start()
        self.assertEqual(self.upload(png('green')),403)
        self.assertEqual(self.upload(self.fixture.data[0]),403)
        self.assert_counts(0,0)

    def test_duplicate_role_cannot_spend_second_slot(self):
        self.start();older,current=self.fixture.data
        self.assertEqual(self.upload(older),404)
        self.assertEqual(self.upload(older),403)
        self.assertEqual(self.upload(current),403)
        self.assert_counts(1,0)

    def test_swapped_message_images_refused_after_both_files(self):
        self.start();older,current=self.fixture.data
        self.assertEqual(self.upload(older),404)
        self.assertEqual(self.upload(current),404)
        self.assertEqual(self.message([current,older]),403)
        self.assert_counts(2,0)

    def test_withdraw_after_actual_receiver_first_file(self):
        self.start()
        self.sink.after_file=lambda:setattr(self.fixture,'live',False)
        self.assertEqual(self.upload(self.fixture.data[0]),403)
        self.assertEqual(self.upload(self.fixture.data[1]),403)
        self.assertEqual(self.message(self.fixture.data),403)
        self.assert_counts(1,0)

    def test_retired_source_before_messages_does_not_reopen(self):
        self.start()
        for data in self.fixture.data:self.assertEqual(self.upload(data),404)
        self.fixture.source.close()
        self.assertEqual(self.message(self.fixture.data),403)
        self.assert_counts(2,0)


@unittest.skipUnless(os.environ.get('KW_PAIR_LOCKED_SDK')=='1',
                     'explicit locked SDK pair test not requested')
class LockedSDK(unittest.TestCase):
    def run_pair(self,fallback,withdraw=False):
        case=PairCases()
        # Use the same source and independent receiving test, not a mock HTTP result.
        self.addCleanup(case.doCleanups)
        case.setUp();case.sink.fallback=fallback;case.start()
        if withdraw:
            case.sink.after_file=lambda:setattr(case.fixture,'live',False)
        root=Path(__file__).resolve().parents[2]
        package=root/'packages/xk-agent'
        self.assertTrue((package/'node_modules/@deepseek-ai/dsh').is_dir(),'locked SDK unavailable')
        cfg=dict(port=case.relay.port,secret=case.relay.secret,prompt=case.approved.prompt,
                 expected=[dict(role=r,ordinal=o,pngSha256=d.source_sha256)
                           for r,o,d in zip(ROLE,case.approved.ordinals,case.approved.expected)],
                 samples=[dict(role=r,ordinal=o,png=base64.b64encode(b).decode('ascii'))
                          for r,o,b in zip(ROLE,case.approved.ordinals,case.fixture.data)])
        with TemporaryDirectory() as td:
            here=Path(td)
            opts=here/'connection.json'
            opts.write_text(json.dumps(cfg));opts.chmod(0o600)
            env=dict(HOME=td,TMPDIR=td,LANG='C.UTF-8',PATH=os.environ['PATH'])
            result=subprocess.run(['node',str(package/'test/qa-pair-receiver.mjs'),str(opts)],
                                  env=env,cwd=td,capture_output=True,text=True,timeout=40)
            if withdraw:
                self.assertNotEqual(result.returncode,0,'retired pair cannot produce a successful fixture reply')
            else:
                self.assertEqual(result.returncode,0,result.stderr[-1500:])
        if withdraw:
            case.assert_counts(1,0)
            self.assertIn(case.sink.files[0],tuple(map(pixels,case.fixture.data)))
            print('strict pair real locked SDK / actual first receiver File then withdrawal: 1 File, 0 Messages')
            return
        case.assert_counts(2,1)
        expected=tuple(map(pixels,case.fixture.data))
        self.assertEqual(case.sink.messages,[expected])
        self.assertEqual(case.sink.prompts,[case.approved.prompt])
        self.assertCountEqual(case.sink.files,expected)
        print('strict pair real locked SDK / fallback=',fallback,'independent Files=2 Messages=1')

    def test_files_reference(self):
        self.run_pair(False)

    def test_404_inline(self):
        self.run_pair(True)

    def test_first_actual_file_then_withdrawal(self):
        self.run_pair(False,withdraw=True)
