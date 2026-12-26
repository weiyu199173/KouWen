"""Real original Freefall DeepSeek ASR over owned loopback, synthetic PCM."""
import asyncio,hashlib,io,json,os,socket,threading,time,unittest,wave
from email import policy
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from unittest.mock import patch
from importlib.util import find_spec
if find_spec('freefall') is None:raise unittest.SkipTest('locked original Freefall runtime not installed')
from freefall.config import Config
from freefall.providers._http import aclose_all
from .freefall_shared_speech import FreefallSharedUtterance,SpeechUnconfirmed,SpeechRetired

RATE=16000
VOICE=b'\x00\x10'*(RATE*30//1000)
QUIET=b'\x00\x00'*(RATE*30//1000)
class OriginalSpeechTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.posts=[];self.ext=[];self.entered=threading.Event();self.release=threading.Event();self.fail=False;self.hold=False
        self.text='[coughing] fictional request';self.current=True;self.sealed=False
        old=socket.socket.connect
        def connect(sock,addr):
            if sock.family==socket.AF_INET and addr[0]=='127.0.0.1' or sock.family==socket.AF_UNIX:return old(sock,addr)
            self.ext.append('outside');raise AssertionError('no external speech')
        p=patch.object(socket.socket,'connect',connect);p.start();self.addCleanup(p.stop)
        p=patch.dict(os.environ,{'KOUWEN_FIXTURE_ASR':'fixture-bearer'});p.start();self.addCleanup(p.stop)
        owner=self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_POST(self):
                body=self.rfile.read(int(self.headers['Content-Length']))
                assert self.path=='/v1/tools/asr' and self.headers['Authorization']=='Bearer fixture-bearer'
                m=BytesParser(policy=policy.default).parsebytes(b'Content-Type: '+self.headers['Content-Type'].encode()+b'\r\n\r\n'+body)
                parts=list(m.iter_parts());assert len(parts)==1 and parts[0].get_param('name',header='content-disposition')=='file'
                wav=parts[0].get_payload(decode=True)
                with wave.open(io.BytesIO(wav),'rb') as w:
                    assert (w.getframerate(),w.getnchannels(),w.getsampwidth())==(RATE,1,2)
                    pcm=w.readframes(w.getnframes())
                owner.posts.append((hashlib.sha256(wav).hexdigest(),pcm))
                owner.entered.set()
                if owner.hold:owner.release.wait(2)
                d=json.dumps({'text':owner.text}).encode()
                try:
                    self.send_response(503 if owner.fail else 200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(d)));self.end_headers();self.wfile.write(d)
                except (BrokenPipeError,ConnectionResetError):pass
        self.server=ThreadingHTTPServer(('127.0.0.1',0),Handler);self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
    async def asyncTearDown(self):
        self.release.set();await aclose_all()
        self.server.shutdown();self.server.server_close();self.thread.join(2)
        self.assertEqual(self.ext,[])
    def new(self,early='auto'):
        c=Config(provider='fake:demo',decider='local',stt='deepseek:asr',stt_early=early,
            key_envs={'deepseek':['KOUWEN_FIXTURE_ASR']},base_urls={'deepseek':f'http://127.0.0.1:{self.server.server_port}'})
        self.source=object()
        return FreefallSharedUtterance(c,self.source,RATE,current=lambda:self.current,seal_current=lambda:self.sealed)
    def phrase(self,u):
        for _ in range(6):u.feed(VOICE)
        for _ in range(12):u.feed(QUIET)
    async def wait_post(self):
        self.assertTrue(await asyncio.to_thread(self.entered.wait,2))
    async def test_real_auto_cloud_one_complete_transcript_no_preseal(self):
        u=self.new();self.phrase(u);await asyncio.sleep(.05);self.assertFalse(self.posts)
        with self.assertRaises(SpeechRetired):await u.seal()
        self.sealed=True;r=await u.seal()
        self.assertEqual(len(self.posts),1);self.assertIs(r.source,self.source);self.assertEqual(r.text,'fictional request')
        self.assertEqual(r.sent_wave_hash,r.full_wave_hash);self.assertEqual(r.sent_wave_hash,self.posts[0][0])
        with self.assertRaises(SpeechRetired):await u.seal()
    async def test_actual_explicit_early_result_and_soft_continuation(self):
        u=self.new('on');self.phrase(u);await self.wait_post()
        self.sealed=True;r=await u.seal()
        self.assertTrue(r.early_used);self.assertEqual(len(self.posts),1)
        self.entered.clear();self.sealed=False;u=self.new('on');self.phrase(u);await self.wait_post()
        u.feed(VOICE);u.feed(VOICE);self.sealed=True;r=await u.seal()
        self.assertEqual(len(self.posts),3);self.assertFalse(r.early_used)
        self.assertNotEqual(self.posts[-2][0],self.posts[-1][0])
    async def test_failed_early_same_utterance_is_not_reuploaded(self):
        self.fail=True;u=self.new('on');self.phrase(u);await self.wait_post()
        self.sealed=True
        with self.assertRaises(SpeechUnconfirmed):await u.seal()
        self.assertEqual(len(self.posts),1)
    async def test_native_cancel_actual_held_asr_no_final(self):
        self.hold=True;u=self.new();self.phrase(u);self.sealed=True
        t=asyncio.create_task(u.seal());await self.wait_post();self.current=False
        await asyncio.to_thread(u.request_cancel)
        with self.assertRaises((asyncio.CancelledError,SpeechRetired)):await t
        self.assertEqual(len(self.posts),1)

    async def test_actual_no_speech_over_cap_and_stop_word_preserve_original(self):
        from freefall.audio.stt import AudioTooLong
        u=self.new();u.feed(QUIET*20);self.sealed=True
        self.assertIsNone(await u.seal());self.assertFalse(self.posts)
        self.sealed=False;u=self.new()
        u.feed(b'\0\0'*(RATE*120+1));self.sealed=True
        with self.assertRaises(AudioTooLong):await u.seal()
        self.assertFalse(self.posts)
        self.sealed=False;self.text='停止';u=self.new();self.phrase(u);self.sealed=True
        r=await u.seal()
        self.assertTrue(r.stop_word);self.assertEqual(r.text,'停止');self.assertEqual(len(self.posts),1)
