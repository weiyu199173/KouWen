"""Actual Python signed PCM reader and native output wrapper; fictional peer,
fake PortAudio device, no actual user mic/speaker, credentials or network."""
import json,os,socket,tempfile,threading,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from .official_desktop_link import _json,_mac
from .official_ordinary_link import OfficialOrdinaryLink
from .official_root_model import OfficialRootModelLink
from .official_clarification_tts import OfficialClarificationTtsLink,_KIND,_DOMAIN,_frame,_hash,_NativePcmOutput

class Output:
    def __init__(self,case):self.case=case;self.events=[];self.closed=False
    def begin(self,rate,current):
        self.case.assertTrue(current());self.case.assertEqual(rate,24000);self.events.append('begin');return True
    def write(self,data,current):
        self.case.assertTrue(current());self.events.append(data)
        if self.case.stop_after_pcm:self.case.stop.set()
        return True
    def release(self,drain):
        self.events.append(('release',drain));self.closed=self.case.known_output
        return self.closed
    def abort(self):self.events.append('abort')

class OfficialClarificationTtsTest(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve();self.secret='a'*64
        self.ordinary=OfficialOrdinaryLink(self.root,self.secret,object(),fixture=True);self.addCleanup(self.ordinary.close)
        self.model=OfficialRootModelLink(self.ordinary);self.enterContext(patch.object(self.model,'available',return_value=True))
        ready=self.root/(_KIND+'-ready.json');ready.write_bytes(_json(dict(kind=_KIND+'-ready',configured=True,
            proof=_mac(self.secret,[_DOMAIN+'-ready-v1',self.root.name,True]))));ready.chmod(0o600)
        self.text='虚构问题，请问哪一个？';self.request='b'*24;self.stop=threading.Event();self.stop_after_pcm=False;self.known_output=True
        self.foreign=False;self.bad_pcm=False;self.voice='tide';self.sent=[];self.gate_events=[];self.token=object();self.output=None
        self.open=False;self.progress=[];self.diag=[];self.work_receipt=None;self.user_current=True;self.retire_during_prepare=False;self.gate_denied=False
        def factory():self.output=Output(self);return self.output
        def gate_begin():
            self.gate_events.append('gate_begin')
            if self.gate_denied:return None
            self.open=True;return self.token
        def gate_end(token,known):
            self.assertIs(token,self.token);self.gate_events.append(('gate_end',known))
            if known:self.open=False
            return known
        self.guard=SimpleNamespace(begin_self_output=gate_begin,self_output_current=lambda t:self.open and t is self.token,end_self_output=gate_end)
        outer=self
        class Peer:
            def __init__(self,g):
                self.g=g;self.closed=False;self.buf=bytearray()
                fields=[v for k,v in g.items() if k!='mac']
                outer.assertEqual(g['mac'],_mac(outer.secret,[_DOMAIN+('-work-grant-v1' if outer.work_receipt else '-grant-v1'),*fields]))
                outer.assertEqual(set(g),{'kind','nonce','requestId','textHash','mac'}|({'receipt'} if outer.work_receipt else set()))
                if outer.work_receipt:outer.assertEqual(g['receipt'],outer.work_receipt)
                outer.assertEqual(g['textHash'],_hash(outer.text.encode()))
                self.push(_frame(outer.secret,g,'local-ready'))
            def push(self,row,pcm=b''):self.buf.extend(_json(row)+b'\n'+pcm)
            def recv(self,n):
                # Deliberate fragmented mixed control+PCM read.
                k=min(n,7,len(self.buf))
                b=bytes(self.buf[:k]);del self.buf[:k];return b
            def settimeout(self,*_):pass
            def sendall(self,data):
                row=json.loads(data);outer.sent.append(row['kind']);g=self.g
                outer.assertNotIn(outer.text, data.decode())
                if row['kind']==_KIND+'-start':
                    outer.assertFalse(outer.open);outer.assertEqual(outer.gate_events,[]);outer.assertEqual(row,_frame(outer.secret,g,'start'))
                    if outer.retire_during_prepare:outer.user_current=False
                    v=outer.voice;self.push(_frame(outer.secret,g,'begin',dict(sampleRate=24000,channels=1,encoding='pcm-s16le',voice=v),24000,1,'pcm-s16le',v))
                elif row['kind']==_KIND+'-begin-ack':
                    outer.assertTrue(outer.open);outer.assertEqual(outer.gate_events,['gate_begin'])
                    outer.assertEqual(outer.output.events,['begin']);outer.assertEqual(row,_frame(outer.secret,g,'begin-ack',None,24000,outer.voice))
                    pcm=b'\x01\x00\x02\x00';h=_hash(pcm)
                    self.push(_frame(outer.secret,g,'pcm',dict(seq=1,bytes=len(pcm),hash=h),1,len(pcm),h),b'\x00'*4 if outer.bad_pcm else pcm)
                elif row['kind']==_KIND+'-pcm-ack':
                    self.push(_frame(outer.secret,g,'end',{'seq':1},1))
                elif row['kind']==_KIND+'-end-ack':
                    outer.assertTrue(outer.output.closed);self.push(_frame(outer.secret,g,'result',{'status':'stream_ended'},'stream_ended'))
                else:raise AssertionError('unexpected fixture wire')
            def shutdown(self,*_):self.closed=True
            def close(self):self.closed=True
        class Listener:
            def bind(self,path):Path(path).touch()
            def listen(self,*_):pass
            def settimeout(self,*_):pass
            def accept(self):return Peer(json.loads((outer.root/(_KIND+'-grant.json')).read_text())),None
            def close(self):pass
        self.enterContext(patch.object(self.ordinary,'_same_peer',side_effect=lambda peer:not self.foreign and not peer.closed))
        self.enterContext(patch('desktop.assistant.official_clarification_tts.socket.socket',side_effect=lambda *_:Listener()))
        self.link=OfficialClarificationTtsLink(self.model,output_factory=factory)
    def run_link(self):
        return self.link.run(self.request,self.text,lambda:self.user_current,self.stop,self.guard,progress=self.progress.append,diagnostic=self.diag.append,receipt=self.work_receipt)
    def assert_paths_gone(self):
        self.assertFalse((self.root/(_KIND+'.sock')).exists());self.assertFalse((self.root/(_KIND+'-grant.json')).exists())
    def test_actual_signed_reader_gate_physical_sink_then_exact_blocks_and_drain(self):
        self.voice='stella'
        self.assertTrue(self.link.available());self.assertIsNone(self.output)
        self.assertEqual(self.run_link(),{'kind':'clarification-tts','status':'stream_ended'})
        self.assertEqual(self.output.events,['begin',b'\x01\x00\x02\x00',('release',True)])
        self.assertEqual(self.gate_events,['gate_begin',('gate_end',True)]);self.assertEqual(self.progress,['pcm_submitted'])
        self.assertEqual(self.diag,['local_admitted','peer_verified','preparing','sink_starting','sink_started','pcm_submitted','speaker_drained','stream_ended'])
        self.assertEqual(self.run_link()['status'],'not_admitted');self.assertEqual(self.diag[-1],'not_admitted')
        self.assert_paths_gone()
    def test_foreign_peer_and_bad_pcm_never_play_unverified_bytes(self):
        self.foreign=True
        self.assertEqual(self.run_link()['status'],'unknown');self.assertIsNone(self.output);self.assertEqual(self.sent,[])
        self.assertEqual(self.diag,['local_admitted','unknown']);self.diag.clear()
        self.assert_paths_gone()
        self.request='c'*24;self.foreign=False;self.bad_pcm=True
        self.assertEqual(self.run_link()['status'],'unknown')
        self.assertEqual(self.output.events,['begin','abort',('release',False)])
        self.assertEqual(self.gate_events[-1],('gate_end',True));self.assertEqual(self.progress,[]);self.assert_paths_gone()
        self.assertEqual(self.diag,['local_admitted','peer_verified','preparing','sink_starting','sink_started','unknown'])
    def test_new_input_while_peer_preparing_does_not_suppress_mic_or_play_old_question(self):
        self.retire_during_prepare=True
        self.assertEqual(self.run_link()['status'],'withdrawn')
        self.assertEqual(self.gate_events,[]);self.assertIsNone(self.output)
        self.assertEqual(self.sent,[_KIND+'-start']);self.assertEqual(self.progress,[]);self.assert_paths_gone()
        self.assertEqual(self.diag,['local_admitted','peer_verified','preparing','withdrawn'])
    def test_validated_begin_without_actual_self_output_gate_never_acks_synthesis(self):
        self.gate_denied=True
        self.assertEqual(self.run_link()['status'],'not_admitted')
        self.assertEqual(self.gate_events,['gate_begin']);self.assertFalse(self.open);self.assertIsNone(self.output)
        self.assertEqual(self.sent,[_KIND+'-start']);self.assertEqual(self.progress,[]);self.assert_paths_gone()
        self.assertEqual(self.diag,['local_admitted','peer_verified','preparing','sink_starting','not_admitted'])
    def test_exact_work_receipt_fixed_phrase_uses_distinct_grant_and_no_raw_text(self):
        from .official_clarification_tts import WORK_SPEECH_TEXT
        self.work_receipt=dict(rootRequestId='e'*24,taskId='f'*32,revision=2,status='visual_no_input')
        self.text=WORK_SPEECH_TEXT['visual_no_input']
        self.assertEqual(self.run_link()['status'],'stream_ended')
        self.assertEqual(self.output.events,['begin',b'\x01\x00\x02\x00',('release',True)])
        self.assert_paths_gone()
        self.request='c'*24;self.text='fictional arbitrary phrase'
        self.assertEqual(self.run_link()['status'],'not_admitted')
        self.assertEqual(len(self.link._spent),1)
    def test_stop_interrupts_audio_and_unknown_release_keeps_self_output_gate(self):
        self.stop_after_pcm=True;self.known_output=False
        self.assertEqual(self.run_link()['status'],'withdrawn')
        self.assertIn('abort',self.output.events);self.assertEqual(self.gate_events[-1],('gate_end',False))
        self.assertTrue(self.open);self.assertNotIn(_KIND+'-pcm-ack',self.sent);self.assert_paths_gone()
        self.assertEqual(self.diag,['local_admitted','peer_verified','preparing','sink_starting','sink_started','output_release_unknown','withdrawn'])


class NativeOutputTest(unittest.TestCase):
    def test_actual_raw_output_wrapper_mono16_and_known_drain_or_abort(self):
        calls=[]
        class Stream:
            def __init__(self,**kwargs):calls.append(kwargs);self.active=False
            def start(self):self.active=True;calls.append('start')
            def write(self,b):calls.append(b);return False
            def stop(self):self.active=False;calls.append('stop')
            def abort(self):self.active=False;calls.append('abort')
            def close(self):calls.append('close')
        with patch('desktop.assistant.official_clarification_tts.importlib.import_module',return_value=SimpleNamespace(RawOutputStream=Stream)):
            out=_NativePcmOutput();self.assertTrue(out.begin(24000,lambda:True));self.assertTrue(out.write(b'\x01\x00',lambda:True));self.assertTrue(out.release(True))
            self.assertEqual(calls[0],dict(samplerate=24000,channels=1,dtype='int16',blocksize=0,latency='high'))
            self.assertEqual(calls[1:],['start',b'\x01\x00','stop','close'])
            calls.clear();out=_NativePcmOutput();self.assertTrue(out.begin(24000,lambda:True));out.abort()
            self.assertFalse(out.write(b'\x01\x00',lambda:True));self.assertTrue(out.release(False));self.assertEqual(calls[1:],['close'])


    def test_prebuffer_before_native_start_then_larger_exact_data_and_underflow(self):
        calls=[]
        class Stream:
            def __init__(self,**kwargs):calls.append('prepared');self.active=False
            def start(self):self.active=True;calls.append('start')
            def write(self,b):calls.append(bytes(b));return True
            def stop(self):self.active=False;calls.append('stop')
            def abort(self):self.active=False;calls.append('abort')
            def close(self):calls.append('close')
        with patch('desktop.assistant.official_clarification_tts.importlib.import_module',return_value=SimpleNamespace(RawOutputStream=Stream)):
            out=_NativePcmOutput();self.assertTrue(out.begin(24000,lambda:True))
            self.assertEqual(calls,['prepared']) # waiting on cloud is silent, no starving stream
            first=b'\x01\x00'*3840;second=b'\x02\x00'*3840
            self.assertTrue(out.write(first,lambda:True));self.assertEqual(calls,['prepared']);self.assertEqual(out.pcm_written,0)
            self.assertTrue(out.write(second,lambda:True));self.assertEqual(calls,['prepared','start',first+second])
            self.assertTrue(out.release(True))
            self.assertEqual(calls[-2:],['stop','close'])
            self.assertEqual(out.metrics()['underflows'],1)
            self.assertEqual(out.metrics()['expectedMs'],320)

    def test_abort_discards_prebuffer_without_playing_or_repeating(self):
        calls=[]
        class Stream:
            def __init__(self,**kwargs):calls.append('prepared')
            def start(self):calls.append('start')
            def write(self,b):calls.append(b)
            def stop(self):calls.append('stop')
            def abort(self):calls.append('abort')
            def close(self):calls.append('close')
        with patch('desktop.assistant.official_clarification_tts.importlib.import_module',return_value=SimpleNamespace(RawOutputStream=Stream)):
            out=_NativePcmOutput();self.assertTrue(out.begin(24000,lambda:True));self.assertTrue(out.write(b'\x01\x00'*3200,lambda:True))
            out.abort();self.assertTrue(out.release(False));self.assertEqual(calls,['prepared','close']);self.assertEqual(out.pcm_written,0)
