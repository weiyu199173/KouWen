"""Actual locked original DSH/tool APIs, pinned local KWS/ASR, original Capture
and Host. All speech is fixed public-model synthesized, driver is scripted,
upstream model and search produce expressly fictitious responses over owned
localhost TLS. Nothing reaches any external provider or real device.
"""
from array import array
import hashlib
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import ssl
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event,Thread
import time
import unittest

from desktop.assistant import Assistant
from desktop.assistant.dsh import DshGateway
from desktop.assistant.natural_dsh import NaturalDshAccess,query_allowed
from desktop.assistant.public_search_wire import LocalSearchTLS
from desktop.assistant.test_dsh import SDK
from desktop.host import Host
from desktop.qa.native_continuous_dsh import prepare_natural_session
from desktop.voice.local_asr import LocalASR
from desktop.voice.local_kws import LocalKWS
from desktop.voice.test_continuous import Driver

FIXED={
 'wake':('synthetic-nihao-kouwen-f.pcm16','e81712bb3bc526677561049eea6a04a939a3d41de22811763919b1ace80bd42d'),
 'creative':('synthetic-natural-creative.pcm16','297254bc27c22203bfeeae355b497e76b118486349a76b12aad8a723eee70518'),
 'A':('synthetic-public-first-satellite.pcm16','3090fb45b3cacfc90eaff0c1ee24394e85fb596b7ebe44a52c8da51449031d51'),
 'B':('synthetic-public-first-crewed-correction.pcm16','f3f56da97419aace0719d7d1b75e2a3336ec30cbfeab4ecfa7d57661ff10eec6')}
UPSTREAM_KEY='offline-fixture-upstream'
QUERIES={'A':'中国第一颗人造卫星公开发射资料','B':'中国首次载人航天公开发射资料'}
URLS={'A':'https://example.org/synthetic-satellite','B':'https://example.org/synthetic-crewed'}


def sse(text=None,query=None,kind='web_search',serial=1):
    tool=query is not None
    b={'type':'tool_use','name':kind,'id':f'toolu_public_{serial}','input':{}} if tool else {'type':'text','text':''}
    d={'type':'input_json_delta','partial_json':json.dumps({'queries':[query]},ensure_ascii=False)} if tool else {'type':'text_delta','text':text}
    out=[{'type':'message_start','message':{'id':f'msg_fixture_{serial}','model':'deepseek-flash','usage':{'input_tokens':3,'output_tokens':0}}},
         {'type':'content_block_start','index':0,'content_block':b},
         {'type':'content_block_delta','index':0,'delta':d},
         {'type':'content_block_stop','index':0},
         {'type':'message_delta','delta':{'stop_reason':'tool_use' if tool else 'end_turn'},'usage':{'output_tokens':3}},
         {'type':'message_stop'}]
    return ''.join(f"event: {e['type']}\ndata: {json.dumps(e,ensure_ascii=False)}\n\n" for e in out).encode()


class PublicUpstream(BaseHTTPRequestHandler):
    def log_message(self,*_):pass
    def do_POST(self):
        srv=self.server
        try:
            data=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            # Upstream *receives* the relay's synthetic fake key, never the
            # per-turn local SDK ticket, environment or SDK identity headers.
            assert self.headers.get('X-DeepSeek-Harness-Session-ID') is None
            ct='text/event-stream'
            if self.path=='/anthropic/v1/messages':
                assert self.headers.get('x-api-key')==UPSTREAM_KEY
                assert data['max_tokens']==1024 and data['thinking']=={'type':'disabled'}
                assert [t['name'] for t in data['tools']]==['web_search']
                prompt=data['messages'][0]['content'][0]['text']
                assert prompt.startswith('用户目标\n')
                goal=prompt[5:]
                if goal.startswith('{'):goal=json.loads(goal)['当前有效目标']
                # A documented synthetic *model* fixture chooses its tool,
                # not the Host. Test-only semantics based on real ASR output.
                if '日落' in goal:key='creative'
                elif '人造卫星' in goal:key='A'
                elif '载人航天' in goal:key='B'
                else:raise ValueError('unexpected public sample')
                stage=len(data['messages'])
                srv.model_calls.append((key,stage,goal))
                if key=='creative':
                    assert stage==1
                    raw=sse(text='合成模型创作：落日的短剧。',serial=len(srv.model_calls))
                elif stage==1:
                    raw=sse(query=QUERIES[key],serial=len(srv.model_calls))
                else:
                    assert stage==3 and URLS[key] in json.dumps(data['messages'][-1],ensure_ascii=False)
                    assert (URLS['A'] if key=='B' else URLS['B']) not in json.dumps(data['messages'][-1],ensure_ascii=False)
                    if key=='A':
                        srv.a_wait.set();srv.a_release.wait(25)
                    raw=sse(text='本机虚构来源的模型整理：'+URLS[key],serial=len(srv.model_calls))
            elif self.path=='/v1/tools/search':
                assert self.headers.get('Authorization')=='Bearer '+UPSTREAM_KEY
                assert set(data)=={'query','count','need_content'} and data['count']==3 and data['need_content'] is False
                key=next(k for k,v in QUERIES.items() if v==data['query'])
                srv.search_calls.append(key)
                if srv.hold_search:
                    srv.search_wait.set();srv.search_release.wait(25)
                ct='application/json'
                raw=json.dumps({'results':[{'url':URLS[key],'title':'公开合成资料 '+key,
                    'snippet':'仅作虚构接口查验','summary':'合成公开事实 '+key,
                    'date':'2026-12-24T00:00:00+00:00'}]},ensure_ascii=False).encode()
            else:raise ValueError('forbidden endpoint')
            self.send_response(200);self.send_header('Content-Type',ct);self.send_header('Content-Length',str(len(raw)));self.end_headers()
            self.wfile.write(raw)
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception:
            srv.denied+=1
            try:self.send_error(409)
            except OSError:pass


@unittest.skipUnless(SDK.is_dir() and shutil.which('openssl') and os.environ.get('XK_POINT_ASR_MODEL') and
                     os.environ.get('XK_LOCAL_KWS_MODEL') and os.environ.get('XK_PUBLIC_QA_PCM'),
                     'fixed public synthetic voice/model assets and official SDK/TLS required')
class NaturalVoice(unittest.TestCase):
    def fixture(self):
        # Only an independently generated self-owned loopback TLS endpoint.
        path=Path(self.enterContext(TemporaryDirectory()));cert=path/'qa.crt';key=path/'qa.key'
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1',
                        '-addext','subjectAltName=IP:127.0.0.1','-keyout',str(key),'-out',str(cert)],
                       capture_output=True,check=True,timeout=10)
        server=self.enterContext(ThreadingHTTPServer(('127.0.0.1',0),PublicUpstream))
        context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);context.load_cert_chain(cert,key)
        server.socket=context.wrap_socket(server.socket,server_side=True)
        server.model_calls=[];server.search_calls=[];server.denied=0;server.a_wait=Event();server.a_release=Event();server.hold_search=False;server.search_wait=Event();server.search_release=Event()
        thread=Thread(target=server.serve_forever,args=(.03,),daemon=True);thread.start()
        self.addCleanup(lambda:(server.a_release.set(),server.search_release.set(),server.shutdown(),thread.join(2)))
        tls=LocalSearchTLS(server.server_port,ssl.create_default_context(cafile=str(cert)))
        access=self.enterContext(NaturalDshAccess(UPSTREAM_KEY,deadline=time.monotonic()+150,fixture=tls,search_allowed=True,max_turns=3))
        driver=Driver(self,rate=44100,ordered=True);driver.device.time=0
        core=Host(Assistant(path/'natural.sqlite3'),
            dsh=DshGateway('offline-fixture',fixture_port=access.port,native_text_only=True,natural_access=access),
            dsh_text_only=True)
        self.addCleanup(core.begin_shutdown)
        session,src=prepare_natural_session(core,LocalASR(Path(os.environ['XK_POINT_ASR_MODEL'])),
                                              LocalKWS(Path(os.environ['XK_LOCAL_KWS_MODEL'])),idle_seconds=1.)
        self.addCleanup(lambda:(session.withdraw(),session.join(3),src.join(3)))
        return server,access,driver,core,session,src

    def test_original_voice_natural_creative_then_public_tools_and_same_root_correction(self):
        server,access,driver,core,session,src=self.fixture()
        samples={}
        for label,(name,sha) in FIXED.items():
            raw=(Path(os.environ['XK_PUBLIC_QA_PCM'])/name).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),sha)
            value=array('h');value.frombytes(raw);native=array('h')
            for i in range(len(value)*44100//16000):
                j,r=divmod(i*16000,44100)
                native.append(round((value[j]*(44100-r)+value[min(j+1,len(value)-1)]*r)/44100))
            samples[label]=native.tobytes()

        def wait(fn,seconds=14):
            end=time.monotonic()+seconds
            while time.monotonic()<end:
                if fn():return
                driver.push(driver.frame(0),missing=True);time.sleep(.03)
            self.fail(str({'state':session.view()['status'],'diagnostic':src.diagnostic_view(),
               'model_calls':[(k,s) for k,s,_ in server.model_calls], 'searches':server.search_calls,'denied':server.denied,
               'report':access.report()}))
        def feed(label):
            value=samples[label];step=1323*2
            for i in range(0,len(value),step):driver.push(value[i:i+step].ljust(step,b'\0'),missing=True)
        def terminal(revision):
            s=core.snapshot()
            return s.get('dshNaturalTurn',{}).get('revision')==revision and s.get('replySource')=='dsh_text_reply'
        self.assertEqual(driver.device.names(),[])
        self.assertTrue(core.command(dict(kind='voice_capture',enabled=True,captureRevision=1)))
        wait(lambda:session.view()['sourceOpened'] and not src.diagnostic_view()['gatePending'])
        token,scope=src._token,src._scope
        feed('wake');wait(lambda:session.view()['targetWakes']==1)
        wait(lambda:session.view()['targetIdleReturns']==1)
        self.assertFalse(session.view()['awake']);self.assertTrue(src.current(token))
        feed('wake');wait(lambda:session.view()['targetWakes']==2)
        feed('creative');wait(lambda:terminal(1))
        first=core._dsh_task
        self.assertEqual(server.model_calls,[('creative',1,first.goal)])
        self.assertEqual(server.search_calls,[])
        self.assertIn('合成模型创作',core.snapshot()['detail'])
        self.assertIn('未取得公开查询回执',core.snapshot()['detail'])
        self.assertEqual(core.snapshot()['dshNaturalTurn']['resultKind'],'text')
        wait(lambda:not session.view()['awake'])
        feed('wake');wait(lambda:session.view()['targetWakes']==3)
        feed('A');wait(server.a_wait.is_set)
        a=core._dsh_task
        self.assertEqual((a.task_id,a.revision),(first.task_id,2))
        self.assertEqual(server.model_calls[-1],('A',3,a.goal))
        self.assertEqual(server.search_calls,['A'])
        # The owned TLS fixture has its own 3s read timeout. The injected
        # synthetic attention limit is 1s (actual launcher stays 5s), so
        # prove still pending beyond idle without changing the transport.
        until=time.monotonic()+1.2;wait(lambda:time.monotonic()>=until,2)
        self.assertTrue(session.view()['awake']);self.assertIs(core._dsh_task,a)
        self.assertEqual(session.view()['idleReturns'],1)
        feed('B');wait(lambda:terminal(3))
        b=core._dsh_task
        self.assertEqual((b.task_id,b.revision),(first.task_id,3))
        self.assertEqual(server.model_calls[-1],('B',3,b.goal))
        self.assertEqual(server.search_calls,['A','B'])
        wait(lambda:not session.view()['awake'] and session.view()['status']=='standby')
        detail=core.snapshot()['detail']
        self.assertIn(URLS['B'],detail);self.assertNotIn(URLS['A'],detail)
        self.assertIn('实际查询：'+QUERIES['B'],detail)
        self.assertIn('本机合成 Search API 来源',detail)
        self.assertEqual(core.snapshot()['dshNaturalTurn']['resultKind'],'search')
        server.a_release.set()
        until=time.monotonic()+.5;wait(lambda:time.monotonic()>=until,2)
        self.assertIs(core._dsh_task,b);self.assertIn(URLS['B'],core.snapshot()['detail'])
        self.assertEqual(server.denied,0)
        self.assertEqual(access.report()['messages_attempted'],5)
        self.assertEqual(access.report()['search_attempted'],2)
        self.assertEqual(src.diagnostic_view()['attentionAccepted'],0)
        self.assertIs(src._scope,scope);self.assertTrue(src.current(token))
        self.assertEqual(driver.device.names().count('open'),1)
        self.assertFalse(session.view()['controlAuthorized'])
        self.assertFalse(core.command(dict(kind='text',text='DSH 不是这次语音')))
        self.assertTrue(core.command(dict(kind='voice_capture',enabled=False,captureRevision=session.capture_view()['captureRevision'])))
        self.assertTrue(session.shutdown_confirmed(3));self.assertTrue(src.release_known)
        self.assertEqual(driver.device.names().count('close'),1)
        core.begin_shutdown()
        self.assertTrue(core.dsh.natural_shutdown_confirmed())

    def test_actual_search_pending_stop_keeps_source_and_discards_late_response(self):
        server,access,driver,core,session,src=self.fixture()
        server.hold_search=True
        def wait(fn,seconds=14):
            until=time.monotonic()+seconds
            while time.monotonic()<until:
                if fn():return
                driver.push(driver.frame(0),missing=True);time.sleep(.03)
            self.fail(str({'status':session.view()['status'],'report':access.report()}))
        def feed(label):
            name,sha=FIXED[label]
            raw=(Path(os.environ['XK_PUBLIC_QA_PCM'])/name).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),sha)
            value=array('h');value.frombytes(raw);native=array('h')
            for i in range(len(value)*44100//16000):
                j,r=divmod(i*16000,44100)
                native.append(round((value[j]*(44100-r)+value[min(j+1,len(value)-1)]*r)/44100))
            data=native.tobytes();step=1323*2
            for i in range(0,len(data),step):driver.push(data[i:i+step].ljust(step,b'\0'),missing=True)
        self.assertTrue(core.command(dict(kind='voice_capture',enabled=True,captureRevision=1)))
        wait(lambda:session.view()['sourceOpened'] and not src.diagnostic_view()['gatePending'])
        token,scope=src._token,src._scope
        feed('wake');wait(lambda:session.view()['targetWakes']==1)
        feed('A');wait(server.search_wait.is_set)
        task=core._dsh_task
        self.assertEqual(access.report()['search_attempted'],1)
        self.assertTrue(core.command(dict(kind='dsh_stop',taskId=task.task_id,revision=task.revision)))
        server.search_release.set()
        wait(lambda:not session.view()['awake'])
        self.assertIsNone(core._dsh_task)
        self.assertTrue(src.current(token));self.assertIs(src._scope,scope)
        self.assertEqual(driver.device.names().count('open'),1)
        self.assertTrue(core.dsh.natural_shutdown_confirmed())
        self.assertEqual(access.report()['messages_attempted'],1)
        self.assertEqual(access.report()['search_attempted'],1)
        self.assertEqual(session.view()['naturalReplies'],0)
        self.assertNotIn(URLS['A'],core.snapshot()['detail'])
        self.assertTrue(core.command(dict(kind='voice_capture',enabled=False,captureRevision=session.capture_view()['captureRevision'])))
        self.assertTrue(session.shutdown_confirmed(3));self.assertTrue(src.release_known)
        self.assertEqual(driver.device.names().count('close'),1)

    def test_own_worker_parent_exits_before_child_still_retires_group(self):
        server,access,driver,core,session,src=self.fixture()
        # Purpose-created child in the same fresh group; no external processes.
        process=subprocess.Popen([sys.executable,'-c',
            'import subprocess,sys; p=subprocess.Popen([sys.executable,"-c","import time; time.sleep(30)"]); print(p.pid,flush=True); sys.stdin.read()'],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,start_new_session=True)
        pid=int(process.stdout.readline())
        self.assertEqual(os.getpgid(pid),process.pid)
        with core.dsh._guard:core.dsh._process=process
        core.dsh.reset()
        self.assertTrue(core.dsh.natural_shutdown_confirmed())
        self.assertIsNotNone(process.returncode)
        try:state=Path(f'/proc/{pid}/stat').read_bytes().rsplit(b")",1)[1].split()[0]
        except FileNotFoundError:state=b'X'
        self.assertIn(state,(b'Z',b'X'))

class SearchQueryOnly(unittest.TestCase):
    def test_query_permission_is_not_business_classifier(self):
        for text in ('北京未来天气','卢浮宫开放历史','帮助理解天文学','如何理解诗的形式'):
            self.assertTrue(query_allowed(text))
        for text in ('本机文件 /home/me/a','密码:secret987','访问 file:///tmp/private','我的邮箱 x@y.example'):
            self.assertFalse(query_allowed(text))
