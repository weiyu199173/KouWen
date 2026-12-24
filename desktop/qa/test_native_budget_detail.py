"""Read-only current natural-batch detail on real Host HTTP and owned TLS.

The original SDK pipe/model source is a controlled substitute, not a locked
SDK rerun, real provider, microphone, desktop window or user archive.
"""
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Event,Thread
import time
import unittest
from unittest.mock import patch

from desktop.assistant import Assistant
from desktop.assistant.continuous_voice import ContinuousFixtureSession
from desktop.assistant.dsh import DshGateway
from desktop.assistant.natural_dsh import NaturalDshAccess
from desktop.assistant.public_search_wire import LocalSearchTLS,MODEL_PATH,SEARCH_PATH,_dump,_sources
from desktop.assistant.test_public_search_wire import Upstream,KEY,QUERY,MOON,wire_body
from desktop.host import Host,make_server
from desktop.qa.test_native_live_multi_root import explicit,ROOTS,REQS
from desktop.qa import test_native_natural_next_root as root_fixture
from desktop.voice.mic import SequenceScope


@unittest.skipUnless(shutil.which('openssl'),'owned TLS test requires openssl')
class BudgetDetail(unittest.TestCase):
    marks=root_fixture.NextRoot.marks
    wake=root_fixture.NextRoot.wake
    speak=root_fixture.NextRoot.speak

    def setUp(self):
        path=Path(self.enterContext(TemporaryDirectory()))
        cert,key=path/'fixture.crt',path/'fixture.key'
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1',
            '-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1',
            '-keyout',str(key),'-out',str(cert)],capture_output=True,check=True,timeout=10)
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain(cert,key)
        self.upstream=self.enterContext(ThreadingHTTPServer(('127.0.0.1',0),Upstream))
        self.upstream.socket=ctx.wrap_socket(self.upstream.socket,server_side=True)
        self.upstream.received=[];self.upstream.bad=0;self.upstream.query=None;self.upstream.sources=[MOON]
        self.upstream.tool='web_search';self.upstream.model_stop=None;self.upstream.override_model=None
        self.upstream.status=200;self.upstream.hold_model=False;self.upstream.waiting=Event();self.upstream.release=Event()
        t=Thread(target=self.upstream.serve_forever,args=(.02,),daemon=True);t.start()
        self.addCleanup(lambda:(self.upstream.release.set(),self.upstream.shutdown(),t.join(2)))
        tls=LocalSearchTLS(self.upstream.server_port,ssl.create_default_context(cafile=str(cert)))
        self.access=self.enterContext(NaturalDshAccess(KEY,deadline=time.monotonic()+60,fixture=tls,
                                      search_allowed=True,allow_new_roots=True))
        self.g=DshGateway('offline-fixture',fixture_port=self.access.port,native_text_only=True,natural_access=self.access)
        self.h=Host(Assistant(path/'fiction.sqlite3'),dsh=self.g,dsh_text_only=True)
        self.addCleanup(self.h.begin_shutdown)
        self.source=object();self.scope=SequenceScope(object(),0,44100)
        self.live=True;self.latest=0;self.opened=0;self.closed=0;self.request_until=None
        def start(until):
            self.opened+=1;self.request_until=until;return self.source
        def stop():self.closed+=1;self.live=False
        self.session=ContinuousFixtureSession(self.h,mode='chat',authorized=True,decide=None,
            allows=lambda mode,kind,text,task:mode=='chat' and kind=='chat',
            source_current=lambda source,u:self.live and source is self.source and (u is None or u==self.latest),
            ordered_scope_current=lambda source,scope:self.live and source is self.source and scope is self.scope,
            start_source=start,stop_source=stop,join_source=lambda timeout:True,release_known=lambda:not self.live,
            standby_source=lambda source:source is self.source,idle_seconds=1.,idle_standby_source=lambda source,confirm:confirm(),
            evidence='ordered_pcm',kws_ready=True,natural_dsh=True,capture_seconds=30)
        self.addCleanup(lambda:(self.session.withdraw(),self.session.join(3)))
        self.server=self.enterContext(make_server(self.h))
        t2=Thread(target=self.server.serve_forever,args=(.02,),daemon=True);t2.start()
        self.addCleanup(lambda:(self.server.shutdown(),t2.join(2)))
        self.assertEqual(self.http('POST','/api/command',dict(kind='voice_capture',enabled=True,captureRevision=1))[0],200)
        self.assertTrue(self.session.on_open(self.source,self.request_until))

    def http(self,method,path,body=None,*,authorized=True):
        headers={'Origin':self.server.origin,'Content-Type':'application/json'}
        if authorized:headers['X-Xukong-Key']=self.server.token
        c=HTTPConnection('127.0.0.1',self.server.server_port,timeout=3)
        try:
            c.request(method,path,body=json.dumps(body) if body is not None else None,headers=headers)
            r=c.getresponse();return r.status,json.loads(r.read())
        finally:c.close()

    def state(self):
        status,x=self.http('GET','/api/state');self.assertEqual(status,200);return x

    def wait(self,check):
        until=time.monotonic()+4
        while time.monotonic()<until:
            result=check()
            if result:return result
            time.sleep(.015)
        self.fail(str(self.session.view()['status']))

    def budget(self,state,*,messages,validated,search,search_validated,bound):
        x=state['dshNaturalBudget'];t=state['dshTextTurn']
        self.assertEqual((x['taskId'],x['revision'],x['turn']),(t['taskId'],t['revision'],t['turn']))
        self.assertEqual(x,dict(taskId=t['taskId'],revision=t['revision'],turn=t['turn'],
            service='fixture',model='deepseek-flash',maxOutputTokens=1024,reasoning='off',maxTurns=3,boundTurns=bound,acceptedTurns=bound,
            maxMessages=6,maxSearch=3,messagesAttempted=messages,messagesValidated=validated,
            searchAttempted=search,searchValidated=search_validated))
        self.assertEqual(state['continuousVoice']['naturalAcceptedTurns'],bound)
        self.assertNotIn(KEY,json.dumps(x));self.assertNotIn('kw-search-',json.dumps(x))
        return x

    def post_wire(self,ticket,path,body):
        c=HTTPConnection('127.0.0.1',self.access.port,timeout=5)
        headers={'Content-Type':'application/json'}
        headers['Authorization' if path==SEARCH_PATH else 'x-api-key']=('Bearer ' if path==SEARCH_PATH else '')+ticket.token
        try:
            c.request('POST',path,body=_dump(body),headers=headers)
            r=c.getresponse();status,raw=r.status,r.read()
            if status!=200:raise RuntimeError('fixture wire denied')
            return raw
        finally:c.close()

    def exchange(self,owner,request_id,content,admit,*,current,on_progress,**kwargs):
        # Only the SDK pipe is replaced. Real admission, private HTTP,
        # independent TLS receiver and actual relay parser stay unchanged.
        self.assertTrue(current());self.assertTrue(admit())
        ticket=self.access._active
        goal=content['goal']
        on_progress('handoff');on_progress('sdk_received');on_progress('model_step')
        self.post_wire(ticket,MODEL_PATH,wire_body(goal))
        if self.upstream.query is not None:
            raw=self.post_wire(ticket,SEARCH_PATH,dict(query=QUERY,count=3,need_content=False))
            _,_,rendered=_sources(raw,3)
            tool=[dict(type='tool_use',id='toolu_fixture',name='web_search',input=dict(queries=[QUERY]))]
            self.post_wire(ticket,MODEL_PATH,wire_body(goal,assistant=tool,result=rendered))
        on_progress('text_formed')
        # The owned Upstream's actual fixed final text is not a cited source.
        return '合成答复'

    def test_original_private_http_bound_zero_inflight_actual_counts_and_retired_source(self):
        entered,send,done=Event(),Event(),Event();failures=[]
        self.addCleanup(send.set);self.addCleanup(self.upstream.release.set)
        def controlled(*a,**kw):
            entered.set();self.assertTrue(send.wait(4))
            try:return self.exchange(*a,**kw)
            except RuntimeError as e:failures.append(str(e));raise
            finally:done.set()
        self.enterContext(patch.object(self.g,'_exchange',side_effect=controlled))
        self.assertEqual(self.http('GET','/api/state',authorized=False)[0],404)
        self.upstream.hold_model=True
        self.wake('第一条本机虚构目标');self.wait(entered.is_set)
        first=self.wait(lambda:(s if (s:=self.state()).get('dshNaturalBudget') else None))
        self.budget(first,messages=0,validated=0,search=0,search_validated=0,bound=1)
        send.set();self.wait(self.upstream.waiting.is_set)
        self.budget(self.state(),messages=1,validated=0,search=0,search_validated=0,bound=1)
        self.upstream.release.set()
        self.wait(lambda:self.session.view()['naturalReplies']==1 and not self.session.view()['awake'])
        first=self.state();self.budget(first,messages=1,validated=1,search=0,search_validated=0,bound=1)
        self.assertEqual(first['dshNaturalTurn']['resultKind'],'text')
        self.upstream.hold_model=False;self.upstream.query=QUERY
        self.wake('另一项自然本机目标')
        self.wait(lambda:self.session.view()['naturalReplies']==2 and not self.session.view()['awake'])
        second=self.state();self.budget(second,messages=3,validated=3,search=1,search_validated=1,bound=2)
        self.assertNotEqual(first['dshTask']['taskId'],second['dshTask']['taskId'])
        self.assertEqual(second['dshNaturalTurn']['resultKind'],'unverified')
        self.assertEqual(len(self.upstream.received),4)
        # Old reply/ticket cannot masquerade as the new detail. Merely polling
        # state did not consume any model or Search attempt.
        self.assertIsNone(self.access.budget_observation((first['dshTask']['taskId'],1),'0'*24,terminal=True))
        self.assertEqual(self.upstream.bad,0)
        self.assertNotIn('dshNaturalBudget',second['dshTaskHistory'])
        self.assertNotIn('messagesAttempted',json.dumps(second['dshTaskHistory']))
        self.upstream.query=None;self.upstream.hold_model=True
        self.upstream.waiting.clear();self.upstream.release.clear();done.clear()
        self.wake('关闭前最后一个合成目标');self.wait(self.upstream.waiting.is_set)
        self.budget(self.state(),messages=4,validated=3,search=1,search_validated=1,bound=3)
        code,_=self.http('POST','/api/command',dict(kind='voice_capture',enabled=False,
                            captureRevision=self.session.capture_view()['captureRevision']))
        self.assertEqual(code,200);self.upstream.release.set()
        self.assertTrue(self.session.shutdown_confirmed(3))
        self.assertTrue(done.wait(4));self.assertEqual(failures,['fixture wire denied'])
        self.assertNotIn('dshNaturalBudget',self.state())
        self.assertEqual(self.access.report()['messages_validated'],3)
        self.assertEqual((self.opened,self.closed),(1,1));self.assertEqual(len(self.upstream.received),5)

    def test_committed_prebind_known_before_claim_and_failure_unknown_not_zero(self):
        held,release=Event(),Event();self.addCleanup(release.set)
        def before_bind(*a,**kw):
            held.set();release.wait(4);raise RuntimeError('synthetic pre-bind stop')
        self.enterContext(patch.object(self.g,'ask',side_effect=before_bind))
        self.wake('已接纳未领用本机目标');self.wait(held.is_set)
        s=self.state()
        self.assertEqual(s['dshTextTurn']['status'],'waiting')
        # The original Host consumes this complete goal before the worker.
        self.budget(s,messages=0,validated=0,search=0,search_validated=0,bound=1)
        self.assertFalse(self.access._active.worker_claimed)
        self.assertEqual(self.access.report()['messages_attempted'],0)
        release.set();self.wait(lambda:self.state().get('replySource')=='dsh_text_failed')
        self.assertNotIn('dshNaturalBudget',self.state())
        self.assertEqual(self.upstream.received,[])

    def test_acceptance_without_actual_reservation_does_not_invent_zero(self):
        self.enterContext(patch.object(self.access,'reserve_local',side_effect=ValueError('synthetic rejected reservation')))
        self.wake('已接纳但本机绑定未核实的目标')
        self.wait(lambda:self.state().get('replySource')=='dsh_text_failed')
        s=self.state()
        self.assertEqual(s['continuousVoice']['naturalAcceptedTurns'],1)
        self.assertEqual(self.access.report()['bound_turns'],0)
        self.assertNotIn('dshNaturalBudget',s)
        self.assertEqual(self.upstream.received,[])

    def test_source_closes_inside_host_snapshot_clears_sampled_meter(self):
        held,release=Event(),Event();self.addCleanup(release.set)
        def before_claim(*a,**kw):
            held.set();release.wait(4);raise RuntimeError('synthetic stopped before claim')
        self.enterContext(patch.object(self.g,'ask',side_effect=before_claim))
        self.wake('已接纳待显示的原目标');self.wait(held.is_set)
        self.budget(self.state(),messages=0,validated=0,search=0,search_validated=0,bound=1)
        actual=self.session.view
        def close_while_observing():
            self.session.withdraw()
            return actual()
        with patch.object(self.session,'view',side_effect=close_while_observing):
            s=self.state()
        self.assertFalse(s['continuousVoice']['listening'])
        self.assertNotIn('dshNaturalBudget',s)
        release.set()
        self.assertTrue(self.session.shutdown_confirmed(3))
        self.assertEqual(self.upstream.received,[])
        self.assertNotIn('dshNaturalBudget',self.state())


class RealModeMetadata(unittest.TestCase):
    def test_real_config_without_transport_exact_ticket_and_capability_close(self):
        with patch('desktop.assistant.public_search_wire.HTTPSConnection',side_effect=AssertionError('no real network')) as network:
            access=explicit()
            # A genuine real-mode *configuration*, synthetic key, no server.
            self.assertIsNone(access.budget_observation((ROOTS[0],1),REQS[0],terminal=False))
            t=access.bind('虚构本地目标',(ROOTS[0],1),REQS[0],lambda:True)
            v=access.budget_observation((ROOTS[0],1),REQS[0],terminal=False)
            self.assertEqual(v['service'],'real');self.assertEqual(v['messagesAttempted'],0)
            self.assertEqual(v['messagesValidated'],0);self.assertEqual(v['boundTurns'],1)
            self.assertIsNone(access.budget_observation((ROOTS[0],1),REQS[1],terminal=False))
            self.assertTrue(access.admit(t))
            access.revoke();self.assertIsNone(access.budget_observation((ROOTS[0],1),REQS[0],terminal=False))
            self.assertIsNone(access.budget_observation((ROOTS[0],1),REQS[0],terminal=True))
            access.__exit__(None,None,None);network.assert_not_called()


if __name__=='__main__':unittest.main()
