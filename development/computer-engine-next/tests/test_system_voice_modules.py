"""Offline fixtures for the exact Stage9 local speech adapter and text projection.
No system speech service, microphone, user profile, HTTP request, host or native device.
"""
import ast, hashlib, os, pathlib, sys, threading, time, types, unittest
from unittest.mock import patch
from computer_engine.runtime.system_voice_projection import SystemVoiceProjection
from computer_engine.runtime.system_speech import SystemSpeech, _system_client
from computer_engine.speech.pipeline import TtsState
from computer_engine.speech.upstream_transcript_echo import TranscriptEcho, clean_transcript, is_stop
ROOT=pathlib.Path(__file__).resolve().parents[1]
ENGINE=ROOT/'candidate' if (ROOT/'candidate').is_dir() else ROOT
REFERENCE=ROOT/'official' if (ROOT/'official').is_dir() else ROOT/'upstream/freefall'
REFERENCE_SRC=REFERENCE if (REFERENCE/'freefall').is_dir() else REFERENCE/'src'
WORDS='The little blue bird is flying through the green forest.'
class FakeSpeaker:
    BEGIN, END, CANCEL='begin','end','cancel'
    def __init__(self):
        self.calls=[];self.rates=[];self.cancels=0;self.closed=False;self.cv=threading.Condition()
    def set_rate(self,rate):self.rates.append(rate)
    def speak(self,text,callback,event_types):
        with self.cv:
            self.calls.append((text,callback,event_types));self.cv.notify_all()
    def cancel(self,*args,**kwargs):
        assert not args and not kwargs, 'only local client default cancellation'
        with self.cv:self.cancels+=1;self.cv.notify_all()
    def close(self):self.closed=True
    def wait(self,check,seconds=2):
        with self.cv:
            self.cv.wait_for(check,seconds)
            if not check():raise AssertionError('speaker fixture timed out')
    def callback(self,index,event):self.calls[index][1](event)
    def factory(self):return self,(self.BEGIN,self.END,self.CANCEL)
class ProjectionTest(unittest.TestCase):
    def test_actual_voice_receipt_only_and_keyboards_reset(self):
        p=SystemVoiceProjection();p.begin('owner');self.assertIsNone(p.issue('reply'))
        p.reserve();self.assertTrue(p.hold('first'));self.assertTrue(p.hold('another'));self.assertEqual(p.voice(p.epoch),'first')
        token=p.issue('reply');self.assertIsNotNone(token);self.assertFalse(p.state(token,'speaking'));self.assertTrue(p.state(token,TtsState(True,1)))
        p.typed();self.assertIsNone(p.issue('new keyboard reply'));self.assertFalse(p.state(token,TtsState(True,2)))
        self.assertTrue(p.state(token,TtsState(False,3)));self.assertFalse(p.state(token,TtsState(False,4)))
    def test_old_generation_and_cancel_reservation(self):
        p=SystemVoiceProjection();p.begin('a');e=p.epoch;p.reserve();p.hold('first');p.interrupt();self.assertIsNone(p.voice(e));self.assertFalse(p.hold('stale'))
        p.reserve();p.hold('new');self.assertEqual(p.voice(p.epoch),'new');token=p.issue('reply');p.begin('b');self.assertFalse(p.state(token,TtsState(True,1)))
        p.close();self.assertIsNone(p.issue('closed'))
    def test_short_bound_and_bounded_receipts(self):
        p=SystemVoiceProjection();p.begin('a');p.voice(p.epoch)
        for text in (None,'','  ','a'*97):self.assertIsNone(p.issue(text))
        tokens=[p.issue('short') for _ in range(16)];self.assertEqual(len(set(tokens)),16);self.assertIsNone(p.issue('over cap'))
        p.rejected(tokens[0]);self.assertIsNotNone(p.issue('slot restored'))
class SpeechTest(unittest.TestCase):
    def setUp(self):
        self.fake=FakeSpeaker();self.states=[];self.service=SystemSpeech(lambda g,s:self.states.append((g,s.speaking)),client_factory=self.fake.factory)
    def tearDown(self):self.assertTrue(self.service.close(2));self.assertTrue(not self.fake.calls or self.fake.closed)
    def say(self,text=WORDS,g='gen'):
        self.assertTrue(self.service.say(text,g));self.fake.wait(lambda:len(self.fake.calls)>=1)
    def test_submit_is_not_begin_end_and_echo_requires_actual_begin(self):
        self.say();self.assertEqual(self.states,[]);self.assertFalse(self.service.is_echo(WORDS));self.assertEqual(self.fake.rates,[15]);self.assertEqual(self.fake.calls[0][2],('begin','end','cancel'))
        self.fake.callback(0,'begin');self.assertEqual(self.states,[('gen',True)]);self.assertTrue(self.service.is_echo(WORDS));self.assertFalse(self.service.is_echo('stop'));self.assertFalse(self.service.is_echo('停止'))
        self.fake.callback(0,'begin');self.fake.callback(0,'end');self.fake.callback(0,'end');self.assertEqual(self.states,[('gen',True),('gen',False)])
    def test_unheard_cancellation_never_claims_speech(self):
        self.say();self.service.stop();self.fake.wait(lambda:self.fake.cancels>=1);self.assertEqual(self.states,[])
        self.fake.callback(0,'cancel');self.fake.callback(0,'begin');self.assertEqual(self.states,[]);self.assertFalse(self.service.is_echo(WORDS))
    def test_actual_stop_terminal_callback_only(self):
        self.say();self.fake.callback(0,'begin');self.service.stop();self.fake.wait(lambda:self.fake.cancels>=1);self.assertEqual(self.states,[('gen',True)])
        self.fake.callback(0,'cancel');self.assertEqual(self.states,[('gen',True),('gen',False)])
    def test_two_messages_and_short_text_bounds(self):
        for s in (None,'', ' '*10,'x'*97,'bad\x01control'):self.assertFalse(self.service.say(s,'gen'))
        self.say('first');self.assertTrue(self.service.say('second','gen'));self.fake.wait(lambda:len(self.fake.calls)==2)
        self.assertFalse(self.service.say('third','gen'));self.fake.callback(0,'begin');self.fake.callback(1,'begin');self.fake.callback(0,'end');self.assertEqual(self.states,[('gen',True)])
        self.fake.callback(1,'end');self.assertEqual(self.states,[('gen',True),('gen',False)]);self.assertTrue(self.service.say('after receipts','gen'))
    def test_broken_speaker_is_nonblocking_visual_only_fallback(self):
        bad=SystemSpeech(lambda *_:self.fail('unexpected speech state'),client_factory=lambda:(_ for _ in ()).throw(RuntimeError('no service')))
        try:
            self.assertTrue(bad.say('short','owner'));deadline=time.monotonic()+2
            while not bad._failed and time.monotonic()<deadline:threading.Event().wait(.01)
            self.assertTrue(bad._failed);self.assertFalse(bad.say('next','owner'))
        finally:self.assertTrue(bad.close(2))
    def test_default_system_connection_local_only_no_global_service_access(self):
        calls=[];mod=types.ModuleType('speechd');client=types.ModuleType('speechd.client');client.SSIPClient=lambda *a,**kw:calls.append((a,kw)) or object();client.CallbackType=types.SimpleNamespace(BEGIN=1,END=2,CANCEL=3)
        with patch.dict(sys.modules,{'speechd':mod,'speechd.client':client}),patch.dict(os.environ,{'SPEECHD_ADDRESS':'inet:example.invalid:6560','XDG_RUNTIME_DIR':'/run/user/mock'},clear=True):
            _,events=_system_client();self.assertEqual(events,(1,2,3));self.assertEqual(calls[-1][1]['address'],'unix:/run/user/mock/speech-dispatcher/speechd.sock')
            os.environ['SPEECHD_ADDRESS']='unix:/tmp/fixture.sock';_system_client();self.assertEqual(calls[-1][1]['address'],'unix:/tmp/fixture.sock')
    def test_unix_socket_syntax_is_posix_with_windows_path_interpreter(self):
        calls=[];mod=types.ModuleType('speechd');client=types.ModuleType('speechd.client');client.SSIPClient=lambda *a,**kw:calls.append(kw['address']) or object();client.CallbackType=types.SimpleNamespace(BEGIN=1,END=2,CANCEL=3)
        with patch.dict(sys.modules,{'speechd':mod,'speechd.client':client}),patch('computer_engine.runtime.system_speech.Path',pathlib.PureWindowsPath):
            with patch.dict(os.environ,{'XDG_RUNTIME_DIR':'/run/user/mock'},clear=True):
                _system_client();self.assertEqual(calls[-1],'unix:/run/user/mock/speech-dispatcher/speechd.sock')
            with patch.dict(os.environ,{'XDG_CACHE_HOME':'/home/fixture/.cache'},clear=True):
                _system_client();self.assertEqual(calls[-1],'unix:/home/fixture/.cache/speech-dispatcher/speechd.sock')
            with patch.dict(os.environ,{'SPEECHD_ADDRESS':'unix:/tmp/fixture.sock'},clear=True):
                _system_client();self.assertEqual(calls[-1],'unix:/tmp/fixture.sock')
            count=len(calls)
            for invalid in ('relative','C:\\Users\\fixture','//server/socket','/tmp/\\socket','/bad\npath'):
                with patch.dict(os.environ,{'SPEECHD_ADDRESS':'inet:example.invalid:6560','XDG_RUNTIME_DIR':invalid},clear=True),self.assertRaisesRegex(ValueError,'local Speech Dispatcher UNIX socket unavailable'):
                    _system_client()
            self.assertEqual(len(calls),count)

class UpstreamTextTest(unittest.TestCase):
    def test_fixed_upstream_selected_definitions_and_license(self):
        refs={REFERENCE_SRC/'freefall/audio/utterance.py':'50c26839ef8601adac9346ec96e94a1a562e6578abd0128a61c7df634f77973e',REFERENCE_SRC/'freefall/live/echo.py':'e10c21f13be96025a520dcfbd10e3f0e294a53775141e4d83f042a5fdaeb7d8a'}
        from collections import defaultdict
        def key(n):
            if isinstance(n,(ast.ClassDef,ast.FunctionDef)):return n.name
            if isinstance(n,ast.Assign):return ast.unparse(n.targets[0])
            if isinstance(n,ast.AnnAssign):return ast.unparse(n.target)
        defs=defaultdict(set)
        for f,h in refs.items():
            b=f.read_bytes();self.assertEqual(hashlib.sha256(b).hexdigest(),h)
            for n in ast.parse(b).body:
                if key(n):defs[key(n)].add(ast.dump(n))
        p=ENGINE/'computer_engine/speech/upstream_transcript_echo.py';text=p.read_text();license=(REFERENCE/'LICENSE').read_text()
        for line in license.splitlines():
            if line.strip():self.assertIn('# '+line,text)
        copied=[n for n in ast.parse(text).body if key(n)]
        self.assertEqual(len(copied),35)
        for n in copied:self.assertIn(ast.dump(n),defs[key(n)],key(n))
    def test_upstream_text_only_chinese_stop_freeform_and_echo_expiry(self):
        self.assertTrue(is_stop('停止'));self.assertEqual(clean_transcript('[noise] 你好'),'你好');e=TranscriptEcho();e.note(WORDS,1,played=True);self.assertEqual(e.verdict(WORDS,2),'echo');self.assertEqual(e.verdict('停止',2),'user');self.assertEqual(e.verdict('yes',2),'user');self.assertEqual(e.verdict(WORDS,12),'user')
if __name__=='__main__':unittest.main()
