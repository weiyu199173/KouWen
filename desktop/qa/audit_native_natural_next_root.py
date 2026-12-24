"""Independent actual Host/locked DSH/local TLS natural multi-root contract.

Only explicitly synthetic ordered marks/wake agreements (no Capture, ASR/KWS
or mic). Actual SDK and official web_search plugin are unchanged. Fixed fake
provider in this QA file is not a production classifier. No true provider,
user profile, screen or device input.
"""
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread,Event
from unittest.mock import patch
import hashlib,http.client,json,os,re,socket,ssl,subprocess,sys,time,unittest

from desktop.assistant import Assistant,delegation
from desktop.assistant.continuous_voice import ContinuousFixtureSession
from desktop.assistant.dsh import DshGateway
from desktop.assistant.natural_dsh import NaturalDshAccess
from desktop.assistant.public_search_wire import LocalSearchTLS,MODEL_PATH
from desktop.assistant.test_public_search_wire import KEY,stream
from desktop.host import Host
from desktop.voice.continuous import OrderedSpeechMark
from desktop.voice.kws_policy import AcousticWake,decide_wake
from desktop.voice.mic import SequenceScope

GOALS=dict(A='虚构公开月球南极研究说明',B='虚构公开珊瑚保护说明',
           B2='改成虚构公开红树林保护说明',C='虚构公开候鸟保护说明',D='虚构预算外任务')
QUERIES={k:'公开合成查询 '+k for k in GOALS}
URLS={k:'https://example.org/synthetic-qa-'+k for k in GOALS}

class Upstream(BaseHTTPRequestHandler):
    def log_message(self,*_):pass
    def do_GET(self):self.server.denied+=1;self.send_error(405)
    def do_POST(self):
        s=self.server
        try:
            obj=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            if self.path=='/anthropic/v1/messages':
                assert self.headers.get('x-api-key')==KEY
                assert self.headers.get('x-deepseek-harness-session-id') is None
                assert obj['max_tokens']==1024 and obj['thinking']=={'type':'disabled'}
                assert [x['name'] for x in obj['tools']]==['web_search']
                goal=obj['messages'][0]['content'][0]['text'];assert goal.startswith('用户目标\n')
                text=goal[5:];original=None
                if text.startswith('{'):
                    both=json.loads(text);assert set(both)=={'原始目标（仅供理解，不再执行）','当前有效目标'}
                    original,text=both['原始目标（仅供理解，不再执行）'],both['当前有效目标']
                label=next(k for k,v in GOALS.items() if v==text)
                assert (original==GOALS['B']) if label=='B2' else (original is None)
                stage=len(obj['messages']);s.model.append((label,stage));ct='text/event-stream'
                if label=='A' and s.mode=='complete':
                    assert stage==1;raw=stream(text='虚构创作答复 A')
                elif stage==1:
                    raw=stream(QUERIES[label])
                else:
                    assert stage==3 and URLS[label] in json.dumps(obj['messages'][-1],ensure_ascii=False)
                    if s.mode=='stop' and label=='A':
                        s.held.set();s.release.wait(5)
                    raw=stream(text='仅本机合成来源：'+URLS[label])
            elif self.path=='/v1/tools/search':
                assert self.headers.get('Authorization')=='Bearer '+KEY
                assert set(obj)=={'query','count','need_content'} and obj['count']==3 and obj['need_content'] is False
                label=next(k for k,v in QUERIES.items() if v==obj['query'])
                s.search.append(label);ct='application/json'
                if s.mode=='complete' and label=='B':s.held.set();s.release.wait(5)
                raw=json.dumps({'results':[{'url':URLS[label],'title':'合成来源 '+label,'snippet':'合成独立接口校验','summary':'仅本机虚构事实','date':'2026-12-24T00:00:00+00:00'}]},ensure_ascii=False).encode()
            else:raise ValueError('forbidden route')
            self.send_response(200);self.send_header('Content-Type',ct);self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
        except (BrokenPipeError,ConnectionResetError):pass
        except (ValueError,AssertionError,KeyError,StopIteration):
            s.denied+=1
            try:self.send_error(409)
            except OSError:pass

class Audit(unittest.TestCase):
    def wait(self,fn,seconds=15):
        until=time.monotonic()+seconds
        while time.monotonic()<until:
            val=fn()
            if val:return val
            time.sleep(.025)
        self.fail(str({'state':self.session.view()['status'],'wire':self.access.report(),'stages':self.up.model,'search':self.up.search,'denied':self.up.denied}))
    def setUp(self):
        self.mode=os.environ.get('XK_MULTI_ROOT_MODE','complete')
        self.assertIn(self.mode,('complete','stop'))
        path=Path(self.enterContext(TemporaryDirectory()))
        cert,key=path/'fixture.crt',path/'fixture.key'
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1',
          '-addext','subjectAltName=IP:127.0.0.1','-keyout',str(key),'-out',str(cert)],capture_output=True,check=True,timeout=10)
        connect=socket.socket.connect
        def self_connect(sock,address):
            if isinstance(address,tuple) and address[0]=='127.0.0.1':return connect(sock,address)
            raise AssertionError('QA parent permits only 127.0.0.1 TCP')
        self.enterContext(patch.object(socket.socket,'connect',self_connect))
        self.up=self.enterContext(ThreadingHTTPServer(('127.0.0.1',0),Upstream))
        sslctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);sslctx.load_cert_chain(cert,key)
        self.up.socket=sslctx.wrap_socket(self.up.socket,server_side=True)
        self.up.mode=self.mode;self.up.model=[];self.up.search=[];self.up.held=Event();self.up.release=Event();self.up.denied=0
        t=Thread(target=self.up.serve_forever,args=(.025,),daemon=True);t.start()
        self.addCleanup(lambda:(self.up.release.set(),self.up.shutdown(),t.join(2)))
        self.access=self.enterContext(NaturalDshAccess(KEY,deadline=time.monotonic()+150,
             fixture=LocalSearchTLS(self.up.server_port,ssl.create_default_context(cafile=str(cert))),search_allowed=True,max_turns=3,allow_new_roots=True))
        node=os.environ.get('XK_QA_NODE_ROOT')
        self.gateway=DshGateway('offline-fixture',fixture_port=self.access.port,native_text_only=True,natural_access=self.access,
                                **({'runtime_root':Path(node)} if node else {}))
        self.core=Host(Assistant(path/'fiction.sqlite3'),dsh=self.gateway,dsh_text_only=True)
        self.addCleanup(self.core.begin_shutdown)
        self.source=object();self.scope=SequenceScope(object(),0,44100)
        self.latest=0;self.live=True;self.starts=[];self.stops=0;self.standbys=0;self.observations=[]
        def stop():
            self.live=False;self.stops+=1;return True
        def idle(token,confirm):
            if token is not self.source or not self.live or confirm() is not True:return False
            self.standbys+=1;return True
        def standby(token):
            if token is not self.source or not self.live:return False
            self.standbys+=1;return True
        self.session=ContinuousFixtureSession(self.core,mode='chat',authorized=True,evidence='ordered_pcm',
          natural_dsh=True,decide=None,allows=lambda mode,kind,text,task:mode=='chat' and kind=='chat',
          source_current=lambda token,ordinal:self.live and token is self.source and (ordinal is None or ordinal==self.latest),
          ordered_scope_current=lambda token,scope:self.live and token is self.source and scope is self.scope,
          start_source=lambda until:self.starts.append(until) or True,stop_source=stop,join_source=lambda timeout:True,
          release_known=lambda:not self.live,idle_seconds=1.,idle_standby_source=idle,standby_source=standby,
          local_acoustic_attention=True,kws_ready=True,capture_seconds=90,
          diagnostic_view=lambda:dict(validFrames=120,voicedFrames=30,quietFrames=90,decodeStarted=1,decodeAccepted=1,
            segments=1,maxConsecutiveQuiet=30,onsets=1,incompleteCount=0,gatePending=False,readerStage='ready'))
        self.addCleanup(lambda:(self.session.withdraw(),self.session.join(3)))
        self.assertTrue(self.core.command(dict(kind='voice_capture',enabled=True,captureRevision=1)))
        self.assertTrue(self.session.on_open(self.source,self.starts[0]))
        self.capture_revision=self.session.capture_view()['captureRevision']
        self.assertEqual(len(self.starts),1)
        self.assertFalse(self.session.view()['controlAuthorized'])
        self.assertFalse(self.core._pet_preview.enabled)
        self.assertNotIn('sounddevice',sys.modules)
    def note(self):
        state=self.core.snapshot();self.observations.append(state);return state
    def marks(self):
        self.latest+=1;n=self.latest
        start=OrderedSpeechMark(self.scope,n*20)
        end=OrderedSpeechMark(self.scope,n*20+8)
        self.assertTrue(self.session.on_onset(self.source,n,start))
        return n,start,end
    def wake(self,label=None):
        self.assertFalse(self.session.view()['awake'])
        n,start,end=self.marks()
        # Explicit synthesized *witness*, not actual acoustic recognition.
        # Do not run Capture or LocalKWS on this assetless cloud.
        txt='你好，叩问'+('，'+GOALS[label] if label else '')
        decision=decide_wake(txt,AcousticWake('你好叩问',.1,.6,1.0))
        self.assertEqual(decision.source,'agreement')
        self.assertTrue(self.session.on_wake(self.source,n,start,end,decision))
        self.assertEqual(self.session.capture_view()['captureRevision'],self.capture_revision)
        return n,start,end
    def speech(self,label):
        n,start,end=self.marks()
        self.assertTrue(self.session.on_final(self.source,n,start,end,GOALS[label]))
        return n,start,end
    def terminal(self,label,kind='search'):
        q=self.wait(lambda:self.core._dsh_task if self.core._dsh_task is not None and self.core._dsh_task.goal==GOALS[label] and
          self.core.snapshot().get('replySource')=='dsh_text_reply' and self.core.snapshot().get('dshNaturalTurn',{}).get('resultKind')==kind else None)
        s=self.note()
        self.assertEqual(s['dshTask']['taskId'],q.task_id)
        self.wait(lambda:self.session.view()['status']=='standby' and not self.session.view()['awake'])
        self.note()
        return q,s
    def old_ticket(self,t):
        self.assertIsNotNone(t);self.assertIsNone(self.access.context(t.token))
        before=self.access.report().copy()
        c=http.client.HTTPConnection('127.0.0.1',self.access.port,timeout=3)
        try:
            c.request('POST',MODEL_PATH,body=b'{}',headers={'Content-Type':'application/json','x-api-key':t.token})
            result=c.getresponse();self.assertEqual(result.status,403);result.read()
        finally:c.close()
        self.assertEqual(before,self.access.report())
        self.assertFalse(self.access.admit(t))
    def forged_next_root(self):
        report=self.access.report()
        with self.assertRaises(ValueError):
            self.access.bind(GOALS["D"],("9"*32,1),"f"*24,lambda:True)
        self.assertEqual(self.access.report(),report)
    def history(self,*roots):
        records=self.core.snapshot()['dshTaskHistory']['records']
        self.assertTrue(set(roots)<=set(r['taskId'] for r in records))
        return records
    def test_new_root_total_batch(self):
        n,start,end=self.marks()
        self.assertFalse(self.session.on_final(self.source,n,start,end,'不得发送环境谈话'))
        self.assertTrue(self.session.on_incomplete(self.source,n,'standby'))
        self.assertEqual(self.up.model,[])
        self.wake();self.wait(lambda:self.session.view()['idleReturns']==1)
        self.assertIsNone(self.core._dsh_task)
        if self.mode=='complete':
            self.wake('A');a,sa=self.terminal('A','text');old_a=self.access._active
            self.assertEqual((a.revision,len(self.up.model),len(self.up.search)),(1,1,0))
            self.forged_next_root()
            self.assertFalse(self.core.command(dict(kind='voice_attention',captureRevision=self.capture_revision)))
            self.wake('B');self.assertTrue(self.up.held.wait(15));held_at=time.monotonic()
            b=self.core._dsh_task;self.assertEqual(b.revision,1);self.assertNotEqual(a.task_id,b.task_id)
            self.forged_next_root()
            sb=self.note();old_b=self.access._active;self.old_ticket(old_a)
            # Same task intentionally stays awake beyond no-task idle.
            time.sleep(1.15);self.assertTrue(self.session.view()['awake']);self.assertIs(self.core._dsh_task,b)
            self.assertEqual(self.session.view()['idleReturns'],1)
            self.speech('B2')
            revised=self.wait(lambda:self.core._dsh_task if self.core._dsh_task and self.core._dsh_task.revision==2 else None)
            self.assertEqual(revised.task_id,b.task_id);self.old_ticket(old_b)
            self.assertLess(time.monotonic()-held_at,3.)
            self.up.release.set()
            last,ss=self.terminal('B2')
            self.assertEqual((last.task_id,last.revision),(b.task_id,2));self.assertIn(URLS['B2'],ss['detail']);self.assertEqual(set(re.findall(r'https?://[^\s)\]<>，。！？]+',ss['detail'])),{URLS['B2']})
            records=self.history(a.task_id,b.task_id)
            self.assertTrue(any(r['taskId']==a.task_id and r['status']=='reply' for r in records))
            last_label='B2';used=(4,2,4,1)
        else:
            self.wake('A');self.assertTrue(self.up.held.wait(15));held_at=time.monotonic()
            a=self.core._dsh_task;self.note();old_a=self.access._active
            self.assertIn(('A',3),self.up.model)
            self.assertTrue(self.core.command(dict(kind='dsh_stop',taskId=a.task_id,revision=a.revision)))
            self.wait(lambda:not self.session.view()['awake'])
            self.assertIsNone(self.core._dsh_task);self.assertEqual(self.stops,0);self.old_ticket(old_a)
            self.note()
            self.forged_next_root()
            self.assertFalse(self.core.command(dict(kind='voice_attention',captureRevision=self.capture_revision)))
            self.wake('B')
            b=self.wait(lambda:self.core._dsh_task if self.core._dsh_task and self.core._dsh_task.task_id!=a.task_id else None)
            self.assertEqual(b.revision,1)
            self.assertLess(time.monotonic()-held_at,3.)
            self.up.release.set()
            b,sb=self.terminal('B')
            self.assertNotIn(URLS['A'],sb['detail']);self.old_ticket(old_a)
            self.wake('C');last,ss=self.terminal('C')
            self.assertNotIn(last.task_id,(a.task_id,b.task_id));self.assertEqual(last.revision,1)
            records=self.history(a.task_id,b.task_id,last.task_id)
            self.assertTrue(any(r['taskId']==a.task_id and r['status']=='withdrawn' for r in records))
            self.assertTrue(any(r['taskId']==b.task_id and r['status']=='reply' for r in records))
            last_label='C';used=(6,3,5,3)
        r=self.access.report()
        self.assertEqual((r['messages_attempted'],r['search_attempted'],r['messages_validated'],r['search_validated']),used)
        self.assertEqual(r['bound_turns'],3)
        self.assertEqual(self.up.denied,0);self.assertEqual(self.stops,0)
        # Fourth complete sentence is not another trial. It must not revive any
        # old capability, get a fourth user turn or reset wire budget.
        self.wake('D')
        self.wait(lambda:self.session.view()['status']=='batch_exhausted')
        # No pending task. The real same-source local idle transition follows
        # the brief exhausted feedback; do not assert simultaneous UI state.
        self.wait(lambda:not self.session.view()['awake'] and self.session.view()['status']=='standby',seconds=3)
        self.assertTrue(self.session.view()['listening'])
        time.sleep(.35)
        self.assertEqual(self.access.report(),r)
        self.assertNotIn(('D',1),self.up.model);self.assertNotIn('D',self.up.search)
        self.assertFalse(self.session.view()['controlAuthorized'])
        self.assertEqual(self.session.capture_view()['captureRevision'],self.capture_revision)
        self.assertTrue(self.core.command(dict(kind='voice_capture',enabled=False,captureRevision=self.capture_revision)))
        self.assertTrue(self.session.shutdown_confirmed(3));self.assertEqual(self.stops,1)
        self.core.begin_shutdown();self.assertTrue(self.gateway.natural_shutdown_confirmed(3))
        self.assertNotIn('sounddevice',sys.modules)
        fixtures=os.environ.get('XK_QA_SNAPSHOTS')
        if fixtures:
            Path(fixtures).write_text(json.dumps(self.observations,ensure_ascii=False))
        print(json.dumps(dict(mode=self.mode,root_count=len(set(r['taskId'] for r in records)),budget=r,
          one_source_start_stop=[len(self.starts),self.stops],stale_tokens_rejected=True,
          worker_group_inactive=True,actualASR=0,actualKWS=0,actualDevice=0,actualProvider=0),sort_keys=True))

if __name__=='__main__':
    unittest.main(verbosity=2)
