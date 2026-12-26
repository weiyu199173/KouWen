"""Actual original VoicePipeline decision via A's signed local model scope.

A synthetic owner returns two official structured probabilities over the
real upstream DeepSeek SSE path; no real account, native device or input.
The same original microphone and receipt gates must admit only a genuine
complete original partial and reconcile its one actual hard final.
"""
import hashlib,json,os,threading,time,unittest
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from . import test_freefall_early_production as early_fixture
from .freefall_voice_intent import original_intent_units
from .official_ordinary_voice import OriginalVoiceIntentReceipt,OrdinaryVoiceReceipt
from .official_desktop_link import _json,_mac
from desktop.voice.test_continuous import wait

class OriginalIntentFixture(unittest.TestCase):
    open=early_fixture.ProductionEarly.open
    say=early_fixture.ProductionEarly.say
    frames=early_fixture.ProductionEarly.frames
    def first_pause(self):
        # Original VoicePipeline.run schedules partials by its actual
        # one-second cadence, not by the earlier custom pause callback.
        for _ in range(45):
            self.frames(1,3500);time.sleep(.03)
        self.frames(9,0)
        self.assertTrue(wait(lambda:len(self.uploads)>=1))
        self.assertEqual(self.accepted,[])
        self.assertFalse(self.c._source._sealed)
    def setUp(self):
        self.intents=[];self.routed=[];self.reconciled=[];self.questions=[];self.question_names=[];self.decision_probability=.98;self.final_probability=.98;self.admission_case="accepted"
        self.model_hold=None
        self.intent_callbacks=dict(submit_provisional=self.admit,finish_provisional=self.reconcile)
        early_fixture.ProductionEarly.setUp(self)
        self.speech_text='请打开虚构设置窗口'
        self.model_stop=threading.Event()
        case=self;bearer='b'*64
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_POST(self):
                try:
                    assert self.path=='/chat/completions'
                    assert self.headers['Authorization']=='Bearer '+bearer
                    request=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                    assert request['model']=='deepseek-flash' and request['stream'] is True
                    assert request['thinking']=={'type':'disabled'}
                    payload=json.loads(request['messages'][-1]['content'])
                    names=[x['name'] for x in payload['questions']]
                    assert names in (['addressed_to_agent','intent_complete'],['addressed_to_agent'])
                    assert payload['text']==case.speech_text
                    case.questions.append(payload["text"]);case.question_names.append(names)
                    if case.model_hold is not None:case.model_hold.wait(2)
                    raw=json.loads((case.link.root/'speech-voice-decision-request.json').read_bytes())
                    answer=json.dumps({'answers':[{'name':n,'type':'predicate','probability':case.decision_probability if len(names)==2 else case.final_probability} for n in names]})
                    data=('data: '+json.dumps({'choices':[{'delta':{'content':answer}}]})+'\n\ndata: [DONE]\n\n').encode()
                    self.send_response(200);self.send_header('Content-Type','text/event-stream')
                    self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
                    nonce=raw['decisionNonce']
                    case.write('speech-voice-decision-result.json',dict(kind='speech-voice-decision-result',decisionNonce=nonce,
                           proof=_mac(case.link.secret,['kouwen-speech-voice-decision-result-v1',nonce])))
                except Exception:
                    try:self.send_response(403);self.end_headers()
                    except Exception:pass
        self.server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        self.server.daemon_threads=True
        self.t=threading.Thread(target=lambda:self.server.serve_forever(poll_interval=.03),daemon=True);self.t.start()
        self.addCleanup(self.close_model)
        seen=set()
        def pair():
            p=self.link.root/'speech-voice-decision-request.json'
            while not self.model_stop.wait(.003):
                try:r=json.loads(p.read_bytes())
                except (OSError,ValueError):continue
                nonce=r.get('decisionNonce')
                if nonce in seen:continue
                mac=r.pop('mac',None)
                if mac!=_mac(self.link.secret,['kouwen-speech-voice-decision-request-v1',*r.values()]):continue
                g=self.uploads[-1] if self.uploads else None
                if g is None or any(r[k]!=g[k] for k in ('nonce','requestId','epoch','ordinal','frames','audioHash')):continue
                if r.get('goalHash')!=hashlib.sha256(self.speech_text.encode()).hexdigest():continue
                seen.add(nonce);url=f'http://127.0.0.1:{self.server.server_port}'
                self.write('speech-voice-decision-ready.json',dict(kind='speech-voice-decision-ready',decisionNonce=nonce,
                    url=url,bearer=bearer,proof=_mac(self.link.secret,['kouwen-speech-voice-decision-ready-v1',nonce,url,bearer])))
        self.model_owner=threading.Thread(target=pair,daemon=True);self.model_owner.start()
    def write(self,name,data):
        path=self.link.root/name;tmp=self.link.root/(name+'.test-next')
        tmp.write_bytes(_json(data));tmp.chmod(0o600);os.replace(tmp,path)
    def close_model(self):
        self.model_stop.set();self.model_owner.join(1);self.server.shutdown();self.server.server_close();self.t.join(1)
    def admit(self,r):
        self.assertIs(type(r),OriginalVoiceIntentReceipt);self.assertTrue(r.current())
        if self.admission_case=="refused":return False
        if self.admission_case=="routing":self.routed.append(r);return True
        self.assertTrue(r.claim());self.assertFalse(r.claim())
        self.intents.append(r);return self.admission_case=="accepted"
    def reconcile(self,r,old):
        self.assertIs(type(r),OrdinaryVoiceReceipt);self.assertIs(old,self.intents[0])
        self.assertTrue(old.current());self.assertTrue(r.current());self.assertTrue(r.claim())
        self.assertEqual(old.admission,self.admission_case)
        self.reconciled.append((r,old));return True
    def test_actual_original_unspaced_chinese_complete_before_seal_reconcile_once(self):
        self.assertGreaterEqual(original_intent_units(self.speech_text),4)
        self.first_pause()
        self.assertTrue(wait(lambda:len(self.intents)==1))
        self.assertFalse(self.c._source._sealed);self.assertEqual(self.questions,[self.speech_text])
        self.frames(16,0);self.assertTrue(wait(lambda:len(self.reconciled)==1))
        self.assertEqual(self.accepted,[]);self.assertEqual(len({g["audioHash"] for g in self.uploads}),len(self.uploads))
        self.assertEqual(self.reconciled[0][0].text,self.speech_text)
    def test_actual_original_incomplete_not_admitted_until_final(self):
        self.decision_probability=.2;self.first_pause()
        self.assertTrue(wait(lambda:len(self.questions)==1))
        self.assertEqual(self.intents,[]);self.frames(16,0)
        self.assertTrue(wait(lambda:len(self.accepted)==1))
        self.assertEqual(self.intents,[]);self.assertEqual(self.reconciled,[])
        self.assertEqual(self.question_names,[["addressed_to_agent","intent_complete"],["addressed_to_agent"]])
    def test_actual_same_utterance_correction_after_early_intent(self):
        self.first_pause();self.assertTrue(wait(lambda:len(self.intents)==1))
        initial=len(self.uploads)
        self.speech_text='请改为关闭虚构设置窗口'
        self.frames(12,3000);self.frames(9,0)
        self.assertTrue(wait(lambda:len(self.uploads)>initial))
        self.frames(16,0);self.assertTrue(wait(lambda:len(self.reconciled)==1))
        r,prior=self.reconciled[0];self.assertEqual((r.epoch,r.ordinal),(prior.epoch,prior.ordinal))
        self.assertEqual(r.text,self.speech_text);self.assertNotEqual(r.text,prior.text)
        self.assertEqual(len(self.intents),1);self.assertEqual(self.accepted,[])
    def test_actual_original_partial_cadence_while_continuous_voice(self):
        for _ in range(45):
            self.frames(1,3500);time.sleep(.03)
        self.assertTrue(wait(lambda:len(self.intents)==1))
        self.assertFalse(self.c._source._sealed);self.assertEqual(self.stems,['speech-preview'])
        self.frames(25,0);self.assertTrue(wait(lambda:len(self.reconciled)==1))
        self.assertEqual(len(self.intents),1);self.assertEqual(self.accepted,[])
        self.assertEqual(len({g['audioHash'] for g in self.uploads}),len(self.uploads))

    def test_provisional_refused_before_claim_full_uses_normal_route(self):
        self.admission_case="refused";self.first_pause()
        self.assertTrue(wait(lambda:len(self.questions)==1));time.sleep(.05)
        self.frames(16,0);self.assertTrue(wait(lambda:len(self.accepted)==1))
        self.assertEqual(self.intents,[]);self.assertEqual(self.reconciled,[])
    def test_provisional_claim_unknown_full_reconciles_no_new_dispatch(self):
        self.admission_case="unknown";self.first_pause()
        self.assertTrue(wait(lambda:len(self.intents)==1 and self.intents[0].admission=="unknown"))
        self.frames(16,0);self.assertTrue(wait(lambda:len(self.reconciled)==1))
        self.assertEqual(self.accepted,[])
    def test_late_original_decider_after_mute_cannot_admit(self):
        self.model_hold=threading.Event();self.first_pause()
        self.assertTrue(wait(lambda:len(self.questions)==1))
        self.assertTrue(self.c.request_capture(False,self.c.capture_view()["captureRevision"]))
        self.model_hold.set()
        self.assertTrue(self.c.join(2));time.sleep(.05)
        self.assertEqual(self.intents,[]);self.assertEqual(self.reconciled,[]);self.assertEqual(self.accepted,[])

    def test_actual_async_root_routing_claims_before_native_seal(self):
        self.admission_case="routing";self.first_pause()
        self.assertTrue(wait(lambda:len(self.routed)==1 and self.routed[0].admission=="routing"))
        r=self.routed[0];self.assertTrue(r.current())
        self.assertTrue(r.claim());self.assertFalse(r.claim())
        self.assertEqual(r.admission,"accepted")
        self.intents.append(r);self.admission_case="accepted"
        self.frames(16,0);self.assertTrue(wait(lambda:len(self.reconciled)==1))
        self.assertEqual(self.accepted,[])
    def test_native_seal_retires_unclaimed_async_root_only_then_full_admission(self):
        self.admission_case="routing";self.first_pause()
        self.assertTrue(wait(lambda:len(self.routed)==1 and self.routed[0].admission=="routing"))
        r=self.routed[0];self.frames(16,0)
        self.assertTrue(wait(lambda:len(self.accepted)==1))
        self.assertFalse(r.current());self.assertFalse(r.claim())
        self.assertEqual(self.reconciled,[]);self.assertEqual(self.intents,[])

    def test_original_final_addressed_and_ignored_use_actual_one_question(self):
        # No partial cadence elapsed; actual native VAD hard end and signed
        # provider transcript alone are insufficient without original final
        # addressed-to-agent decision.
        self.final_probability=.2
        self.frames(10,3500);self.frames(26,0)
        self.assertTrue(wait(lambda:self.question_names==[['addressed_to_agent']]))
        time.sleep(.12)
        self.assertEqual(self.accepted,[]);self.assertEqual(self.intents,[])
        self.assertEqual(self.reconciled,[])
