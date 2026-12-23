"""Actual pinned local KWS/ASR, original Capture code and original locked
DSH SDK with explicitly synthetic driver, model and forecast receiver.
No actual microphone, weather network, key, screen or input.
"""
from array import array
from datetime import datetime, timezone
import hashlib
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread,Event
import time
import unittest
from urllib.parse import urlsplit,parse_qs

from desktop.assistant import Assistant
from desktop.assistant.dsh import DshGateway
from desktop.assistant.test_dsh import SDK
from desktop.assistant.weather_fixture import WeatherFixtureAccess,forecast_intent
from desktop.assistant.weather_readback import WeatherResponse
from desktop.host import Host
from desktop.qa.native_voice_weather import prepare_weather_session
from desktop.voice.local_asr import LocalASR
from desktop.voice.local_kws import LocalKWS
from desktop.voice.test_continuous import Driver

FIXED={
 'wake':('synthetic-nihao-kouwen-f.pcm16','e81712bb3bc526677561049eea6a04a939a3d41de22811763919b1ace80bd42d'),
 'A':('synthetic-forecast-beijing-plus3.pcm16','c871fd23b0c35598e6214a6b39a400d7788d347a246c543d1252e6a921d24e02'),
 'B':('synthetic-forecast-shanghai-plus1.pcm16','ad8fcf624a8a01edc1560a0742723eccb9a3176354b8e3590903b0150b701805')}
NOW=datetime(2026,12,23,23,48,tzinfo=timezone.utc)


def body_for(city):
    a=city=='beijing'
    return {"latitude":39.91 if a else 31.23,"longitude":116.4 if a else 121.47,
            "utc_offset_seconds":28800,"timezone":"Asia/Shanghai","daily_units":{
                "time":"iso8601","temperature_2m_min":"°C","temperature_2m_max":"°C","weather_code":"wmo code"},
            "daily":{"time":["2026-12-27" if a else "2026-12-25"],
                    "temperature_2m_min":[-1.2 if a else 8],"temperature_2m_max":[6 if a else 12],
                    "weather_code":[3]}}


def sse(res,blocks,index):
    tool=blocks[0]['type']=='tool_use'
    out=[{'type':'message_start','message':{'id':'msg_weather_'+str(index),'model':'deepseek-flash',
        'usage':{'input_tokens':3,'output_tokens':0}}}]
    for i,b in enumerate(blocks):
        out.extend([{'type':'content_block_start','index':i,'content_block':{**b,'input':{}} if tool else {'type':'text','text':''}},
            {'type':'content_block_delta','index':i,'delta':{'type':'input_json_delta','partial_json':json.dumps(b['input'])}
             if tool else {'type':'text_delta','text':b['text']}},
            {'type':'content_block_stop','index':i}])
    out.extend([{'type':'message_delta','delta':{'stop_reason':'tool_use' if tool else 'end_turn'},'usage':{'output_tokens':3}},
                {'type':'message_stop'}])
    res.send_response(200);res.send_header('Content-Type','text/event-stream');res.end_headers()
    for e in out:
        res.wfile.write(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n".encode())


class Model(BaseHTTPRequestHandler):
    def log_message(self,*_):pass
    def do_POST(self):
        try:
            assert self.path=='/v1/messages'
            body=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            assert body['model']=='deepseek-flash' and body['max_tokens']==1024 and body['thinking']['type']=='disabled'
            assert [t['name'] for t in body['tools']]==['weather_lookup']
            blocks=[b for m in body['messages'] for b in m['content']]
            prompt=next(b['text'] for b in blocks if b['type']=='text' and b['text'].startswith('用户目标\n'))[5:]
            # The fixture plays the model's actual *wire* tool reply. It is
            # not evidence that an external model understands natural speech.
            value=json.loads(prompt)['当前有效目标'] if prompt.startswith('{') else prompt
            a='北京' in value and '三天后' in value
            assert a or ('上海' in value and '明天' in value)
            city,day=('beijing',3) if a else ('shanghai',1)
            has_result=any(b['type']=='tool_result' for b in blocks)
            self.server.calls.append((city,2 if has_result else 1))
            if not has_result:
                reply=[{'type':'tool_use','name':'weather_lookup','input':{'city':city,'relativeDay':day},'id':'toolu_'+city}]
            else:
                raw=json.dumps([b for b in blocks if b['type']=='tool_result'],ensure_ascii=False)
                assert ('2026-12-27' if a else '2026-12-25') in raw
                assert ('上海' if a else '北京') not in raw
                assert 'fixture:open-meteo' in raw
                # A's actual tool result has already returned, but its
                # actual model-result stream is held through the correction.
                if a:
                    self.server.a_wait.set();self.server.a_release.wait(30)
                # Deliberately unsuitable prose to prove the Host projects
                # only the independent receipt, not fabricated temperature.
                reply=[{'type':'text','text':'虚构模型叙述 999°C（不作数据依据）'}]
            sse(self,reply,len(self.server.calls))
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception:
            self.server.denied+=1
            try:self.send_error(409)
            except OSError:pass


@unittest.skipUnless(SDK.is_dir() and os.environ.get('XK_POINT_ASR_MODEL') and
                     os.environ.get('XK_LOCAL_KWS_MODEL') and os.environ.get('XK_WEATHER_QA_PCM'),
                     'fixed locked SDK and public voice fixtures optional')
class VoiceWeather(unittest.TestCase):
    def test_one_mic_two_actual_wakes_idle_and_weather_correction_same_task(self):
        server=self.enterContext(ThreadingHTTPServer(('127.0.0.1',0),Model))
        server.calls=[];server.denied=0;server.a_wait=Event();server.a_release=Event()
        serve=Thread(target=server.serve_forever,args=(.03,),daemon=True);serve.start()
        self.addCleanup(lambda:(server.a_release.set(),server.shutdown(),serve.join(2)))
        reads=[]
        def transport(url,current):
            q=parse_qs(urlsplit(url).query)
            city='beijing' if q['latitude']==['39.9042'] else 'shanghai'
            assert current() is True
            assert q['start_date']==q['end_date']==['2026-12-27' if city=='beijing' else '2026-12-25']
            reads.append(city)
            return WeatherResponse(200,'application/json',json.dumps(body_for(city)).encode())
        access=WeatherFixtureAccess(transport,now=lambda:NOW);self.addCleanup(access.close)
        driver=Driver(self,rate=44100,ordered=True);driver.device.time=0
        core=Host(Assistant(Path(self.enterContext(TemporaryDirectory()))/'forecast.sqlite3'),
            dsh=DshGateway('offline-fixture',fixture_port=server.server_port,native_text_only=True,weather_fixture=access),
            dsh_text_only=True)
        self.addCleanup(core.begin_shutdown)
        session,src=prepare_weather_session(core,LocalASR(Path(os.environ['XK_POINT_ASR_MODEL'])),
                                              LocalKWS(Path(os.environ['XK_LOCAL_KWS_MODEL'])))
        self.addCleanup(lambda:(session.withdraw(),session.join(3),src.join(3)))
        def pcm(key):
            name,sha=FIXED[key];raw=(Path(os.environ['XK_WEATHER_QA_PCM'])/name).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),sha)
            sample=array('h');sample.frombytes(raw);converted=array('h')
            for i in range(len(sample)*44100//16000):
                j,r=divmod(i*16000,44100)
                converted.append(round((sample[j]*(44100-r)+sample[min(j+1,len(sample)-1)]*r)/44100))
            return converted.tobytes()
        samples={k:pcm(k) for k in FIXED}
        def wait(fn,seconds=13):
            end=time.monotonic()+seconds
            while time.monotonic()<end:
                if fn():return
                driver.push(driver.frame(0),missing=True);time.sleep(.03)
            self.fail(str({'state':session.view()['status'],'diagnostic':src.diagnostic_view(),
                           'calls':server.calls,'reads':reads,'denied':server.denied}))
        def feed(k):
            value=samples[k];step=1323*2
            for i in range(0,len(value),step):driver.push(value[i:i+step].ljust(step,b'\0'),missing=True)
        self.assertEqual(driver.device.names(),[])
        self.assertTrue(core.command(dict(kind='voice_capture',enabled=True,captureRevision=1)))
        wait(lambda:session.view()['sourceOpened'] and not src.diagnostic_view()['gatePending'])
        token,scope=src._token,src._scope
        feed('wake');wait(lambda:session.view()['targetWakes']==1)
        self.assertTrue(session.view()['awake']);self.assertEqual(server.calls,[])
        wait(lambda:session.view()['targetIdleReturns']==1)
        self.assertFalse(session.view()['awake']);self.assertTrue(src.current(token))
        feed('wake');wait(lambda:session.view()['targetWakes']==2)
        self.assertTrue(session.view()['awake']);self.assertEqual(server.calls,[])
        feed('A');wait(server.a_wait.is_set)
        a=core._dsh_task;self.assertIsNotNone(a);self.assertEqual(a.source,'voice')
        self.assertEqual(server.calls,[('beijing',1),('beijing',2)]);self.assertEqual(reads,['beijing'])
        # The *actual* A mock model is pending; silence exceeds idle timer.
        until=time.monotonic()+6
        wait(lambda:time.monotonic()>=until,7)
        self.assertTrue(session.view()['awake']);self.assertIs(core._dsh_task,a)
        self.assertIsNone(core.snapshot().get('replySource'))
        self.assertEqual(session.view()['idleReturns'],1)
        feed('B')
        wait(lambda:core._dsh_task is not None and core._dsh_task.revision==a.revision+1 and core.snapshot().get('replySource')=='dsh_text_reply')
        b=core._dsh_task;self.assertEqual(b.task_id,a.task_id)
        wait(lambda:not session.view()['awake'] and session.view()['status']=='standby')
        self.assertEqual(server.calls,[('beijing',1),('beijing',2),('shanghai',1),('shanghai',2)])
        self.assertEqual(reads,['beijing','shanghai'])
        self.assertEqual(access.counts(),dict(bound=2,reads=2,completed=1))
        self.assertIn('上海 2026-12-25',core.snapshot()['detail'])
        self.assertIn('最低 8 °C，最高 12 °C',core.snapshot()['detail'])
        self.assertNotIn('999',core.snapshot()['detail'])
        server.a_release.set()
        until=time.monotonic()+.5;wait(lambda:time.monotonic()>=until,2)
        self.assertIs(core._dsh_task,b);self.assertIn('上海 2026-12-25',core.snapshot()['detail'])
        self.assertEqual(server.denied,0);self.assertIs(src._scope,scope);self.assertTrue(src.current(token))
        self.assertEqual(src.diagnostic_view()['attentionAccepted'],0)
        self.assertEqual(driver.device.names().count('open'),1)
        self.assertFalse(session.view()['controlAuthorized'])
        self.assertFalse(core.command(dict(kind='text',text='DSH 查别的资料')))
        self.assertTrue(core.command(dict(kind='voice_capture',enabled=False,captureRevision=session.capture_view()['captureRevision'])))
        self.assertTrue(session.shutdown_confirmed(3));self.assertTrue(src.release_known)
        self.assertEqual(driver.device.names().count('close'),1)

class ScopeGrammar(unittest.TestCase):
    def test_exact_scope_pairs_only(self):
        self.assertEqual(forecast_intent('查询三天后北京的天气',revised=False),('beijing',3))
        self.assertEqual(forecast_intent('改成明天上海的天气',revised=True),('shanghai',1))
        for bad in ('明天北京天气','三天后上海天气','查询北京天气','删除三天后北京天气',
                    '查询三天后北京天气再打开应用','三天后北京上海天气','不要查询三天后北京天气'):
            self.assertIsNone(forecast_intent(bad,revised=False))
        for bad in ('三天后北京天气','改查北京天气','上海天气','不要明天上海天气'):
            self.assertIsNone(forecast_intent(bad,revised=True))
