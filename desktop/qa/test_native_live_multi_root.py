"""Explicit live-mode contracts with mock transport and trusted synthetic source.

No real credential, API, audio, GUI, screen, input, Node, or external network.
The otherwise-real relay mode is exercised only with an injected HTTPS mock.
"""
from contextlib import redirect_stderr
from io import BytesIO,StringIO
import json
from pathlib import Path
import ssl
from tempfile import TemporaryDirectory
from threading import Event,Thread
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch

from desktop.assistant import Assistant
from desktop.assistant.dsh import DshGateway
from desktop.assistant.natural_dsh import NaturalDshAccess
from desktop.assistant.public_search_wire import (
    MODEL_PATH, SEARCH_PATH, LocalSearchTLS, PublicSearchRelay,
    PublicSearchUnavailable, _dump, _sources,
)
from desktop.assistant.test_public_search_wire import KEY,MOON,QUERY,stream,wire_body
from desktop.assistant.continuous_voice import ContinuousFixtureSession
from desktop.host import Host
from desktop.qa import native_continuous_dsh as native
from desktop.qa import test_native_natural_next_root as next_root_fixture
from desktop.voice.mic import SequenceScope


SYNTHETIC_KEY='fictional-contract-not-a-provider-key'
ROOTS=['1'*32,'2'*32,'3'*32,'4'*32]
REQS=['1'*24,'2'*24,'3'*24,'4'*24]


def access(**kwargs):
    return NaturalDshAccess(SYNTHETIC_KEY,deadline=time.monotonic()+60,**kwargs)


def explicit():
    a=access(confirmed=True,allow_new_roots=True,confirmed_new_roots=True,search_allowed=True)
    a._relay.port=12345  # structural fake only: no server, socket or Node
    return a


class Response(BytesIO):
    status=200
    def __init__(self,body,ct):
        super().__init__(body)
        self.headers={'Content-Type':ct,'Content-Length':str(len(body))}
    def getheader(self,key,default=None):return self.headers.get(key,default)


class Contract(unittest.TestCase):
    def setUp(self):
        self.network=self.enterContext(patch('socket.socket',side_effect=AssertionError('test forbids sockets')))
        self.https=self.enterContext(patch('desktop.assistant.public_search_wire.HTTPSConnection',
                                          side_effect=AssertionError('no real transport')))

    def test_real_requires_both_explicit_confirmations_and_fixture_cannot_claim_them(self):
        for options in ({}, {'confirmed':True,'allow_new_roots':True},
                        {'confirmed':True,'confirmed_new_roots':True},
                        {'allow_new_roots':True,'confirmed_new_roots':True},
                        {'confirmed':True,'allow_new_roots':True,'confirmed_new_roots':1}):
            with self.subTest(options=options):
                with self.assertRaises((ValueError,PublicSearchUnavailable)):access(**options)
                with self.assertRaises(PublicSearchUnavailable):
                    PublicSearchRelay(SYNTHETIC_KEY,lambda _:None,deadline=time.monotonic()+60,**options)
        single=access(confirmed=True)
        self.assertTrue(single.real);self.assertFalse(single.allow_new_roots)
        self.assertTrue(explicit().confirmed_new_roots)
        fixture=LocalSearchTLS(12345,ssl.create_default_context())
        for ctor in (lambda **kw:NaturalDshAccess(KEY,deadline=time.monotonic()+60,**kw),
                     lambda **kw:PublicSearchRelay(KEY,lambda _:None,deadline=time.monotonic()+60,**kw)):
            with self.assertRaises((ValueError,PublicSearchUnavailable)):
                ctor(fixture=fixture,allow_new_roots=True,confirmed_new_roots=True)
            ctor(fixture=fixture,allow_new_roots=True)  # isolated old test mode
        self.https.assert_not_called()

    def test_real_mode_fixed_wire_shared_three_root_budget_no_old_credentials_or_context(self):
        a=explicit();calls=[]
        def transport(host,port,**kwargs):
            self.assertEqual((host,port),('api.deepseek.com',443))
            self.assertTrue(kwargs['context'].check_hostname)
            self.assertEqual(kwargs['context'].verify_mode,ssl.CERT_REQUIRED)
            c=Mock()
            def request(method,path,*,body,headers):
                self.assertEqual(method,'POST')
                data=json.loads(body);calls.append((path,data,headers))
                if path=='/anthropic/v1/messages':
                    self.assertEqual(headers['x-api-key'],SYNTHETIC_KEY)
                    self.assertNotIn('Authorization',headers)
                    first=len(data['messages'])==1
                    c.getresponse.return_value=Response(stream(QUERY) if first else stream(text=MOON['url']),'text/event-stream')
                else:
                    self.assertEqual(path,'/v1/tools/search')
                    self.assertEqual(headers['Authorization'],'Bearer '+SYNTHETIC_KEY)
                    self.assertEqual(data,dict(query=QUERY,count=3,need_content=False))
                    c.getresponse.return_value=Response(_dump({'results':[MOON]}),'application/json')
                self.assertNotIn('PRIVATE SDK METADATA',body.decode())
                self.assertNotIn('kw-search-',body.decode())
                self.assertNotIn(SYNTHETIC_KEY,body.decode())
            c.request.side_effect=request
            return c
        self.https.side_effect=transport
        proof=None;old=[]
        for i in range(3):
            goal=f'公开主题{i}'
            t=a.bind(goal,(ROOTS[i],1),REQS[i],lambda:True,successor=proof)
            self.assertTrue(a.admit(t));self.assertEqual(t.root_epoch,i+1)
            for token in old:
                self.assertIsNone(a.context(token))
                with self.assertRaises(PublicSearchUnavailable):a._relay._request(MODEL_PATH,token,_dump(wire_body(goal)))
            a._relay._request(MODEL_PATH,t.token,_dump(wire_body(goal)))
            raw,_,_,_=a._relay._request(SEARCH_PATH,t.token,_dump(dict(query=QUERY,count=3,need_content=False)))
            _,_,rendered=_sources(raw,3)
            assistant=[dict(type='tool_use',id='toolu_fixture',name='web_search',input=dict(queries=[QUERY]))]
            a._relay._request(MODEL_PATH,t.token,_dump(wire_body(goal,assistant=assistant,result=rendered)))
            self.assertIn(MOON['url'],a.complete(t,MOON['url']))
            self.assertEqual(calls[-3][1]['messages'][0]['content'][0]['text'],'用户目标\n'+goal)
            a.finish(t)
            self.assertTrue(a.observation_current((ROOTS[i],1),REQS[i],terminal=True))
            proof=a.seal_root((ROOTS[i],1));old.append(t.token)
        self.assertEqual(a.report()['messages_attempted'],6)
        self.assertEqual(a.report()['search_attempted'],3)
        self.assertEqual(a.report()['bound_turns'],3)
        with self.assertRaises(ValueError):a.bind('第四目标',(ROOTS[3],1),REQS[3],lambda:True,successor=proof)
        self.assertEqual(len(calls),9)
        self.network.assert_not_called()

    def test_bound_without_wire_request_identity_never_reused_and_late_terminal_denied(self):
        a=explicit();t=a.bind('第一目标',(ROOTS[0],1),REQS[0],lambda:True)
        self.assertTrue(a.admit(t));self.assertTrue(a.observation_current((ROOTS[0],1),REQS[0]))
        a.revoke();a.finish(t)
        self.assertFalse(a.observation_current((ROOTS[0],1),REQS[0],terminal=True))
        proof=a.seal_root((ROOTS[0],1))
        self.assertIsNotNone(proof)
        with self.assertRaises(ValueError):
            a.bind('旧 request ID',(ROOTS[1],1),REQS[0],lambda:True,successor=proof)
        new=a.bind('新目标',(ROOTS[1],1),REQS[1],lambda:True,successor=proof)
        self.assertTrue(a.admit(new));a.complete(new,'本机合成文字');a.finish(new)
        self.assertTrue(a.observation_current((ROOTS[1],1),REQS[1],terminal=True))
        a.revoke((ROOTS[0],1),request_id=REQS[0])
        self.assertTrue(a.observation_current((ROOTS[1],1),REQS[1],terminal=True))
        a.revoke((ROOTS[1],1),request_id=REQS[1])
        self.assertFalse(a.observation_current((ROOTS[1],1),REQS[1],terminal=True))
        self.assertEqual(a.report()['bound_turns'],2)
        self.https.assert_not_called()

    def test_close_latches_before_another_root_can_be_sealed_or_admitted(self):
        a=explicit();t=a.bind('旧目标',(ROOTS[0],1),REQS[0],lambda:True)
        self.assertTrue(a.admit(t))
        entered,release=Event(),Event()
        old_revoke=a.revoke
        def pause_revoke(*args,**kw):
            old_revoke(*args,**kw);entered.set();release.wait(3)
        def pause_relay(*args):
            entered.set();release.wait(3)
        with patch.object(a,'revoke',side_effect=pause_revoke),patch.object(a._relay,'__exit__',side_effect=pause_relay):
            thread=Thread(target=a.__exit__,args=(None,None,None),daemon=True);thread.start()
            try:
                self.assertTrue(entered.wait(2))
                proof=a.seal_root((ROOTS[0],1))
                self.assertIsNone(proof)
                with self.assertRaises(ValueError):
                    a.bind('关闭中不可接纳',(ROOTS[1],1),REQS[1],lambda:True,successor=proof)
            finally:release.set();thread.join(3)
        self.assertFalse(thread.is_alive());self.assertIsNone(a.context(t.token))
        self.assertEqual(a.report()['bound_turns'],1);self.https.assert_not_called()

    def test_unknown_real_mode_transport_spends_attempt_and_never_retries(self):
        a=explicit();t=a.bind('完整公开话题',(ROOTS[0],1),REQS[0],lambda:True)
        self.assertTrue(a.admit(t));self.https.side_effect=OSError('synthetic unknown connection')
        body=_dump(wire_body(t.goal))
        for _ in range(2):
            with self.assertRaises(PublicSearchUnavailable):a._relay._request(MODEL_PATH,t.token,body)
        self.assertEqual(self.https.call_count,1)
        self.assertEqual(a.report()['messages_attempted'],1)
        self.assertEqual(a.report()['messages_validated'],0)

    def test_native_masked_dialog_requires_extra_choice_and_cli_modes_conflict(self):
        for multi,response,chosen,expected in ((True,1,False,None),(True,0,True,None),
                                               (True,1,True,SYNTHETIC_KEY),(False,1,False,SYNTHETIC_KEY)):
            with self.subTest(multi=multi,response=response,chosen=chosen):
                gtk=Mock();gtk.STYLE_PROVIDER_PRIORITY_USER=800;gtk.DialogFlags.MODAL=1;gtk.ResponseType=SimpleNamespace(OK=1,CANCEL=0)
                gtk.Dialog.return_value.run.return_value=response
                gtk.CheckButton.return_value.get_active.return_value=chosen
                gtk.Entry.return_value.get_text.return_value=SYNTHETIC_KEY
                self.assertEqual(native._key_dialog(gtk,multi_roots=multi),expected)
                gtk.Entry.return_value.set_visibility.assert_called_once_with(False)
                gtk.Entry.return_value.set_text.assert_called_once_with('')
                gtk.Dialog.return_value.destroy.assert_called_once()
                if multi:gtk.CheckButton.return_value.set_active.assert_called_once_with(False)
                else:gtk.CheckButton.assert_not_called()
                if expected is None:gtk.Entry.return_value.get_text.assert_not_called()
        import sys
        with patch.object(sys,'argv',['kw','--model-dir','a','--wake-model-dir','b',
                                     '--confirmed-live-preview','--confirmed-live-multi-root-preview']),redirect_stderr(StringIO()):
            with self.assertRaises(SystemExit) as err:native.main()
            self.assertEqual(err.exception.code,2)
        self.https.assert_not_called()


class HostContract(unittest.TestCase):
    # Reuse the existing exact synthetic ordered-source/wake event helpers,
    # not the actual SDK test's TLS/model harness or any microphone.
    marks=next_root_fixture.NextRoot.marks
    wake=next_root_fixture.NextRoot.wake
    speak=next_root_fixture.NextRoot.speak

    def setUp(self):
        self.enterContext(patch('desktop.assistant.public_search_wire.HTTPSConnection',
                                side_effect=AssertionError('no real transport')))
        self.access=explicit()
        self.g=DshGateway('offline-fixture',fixture_port=self.access.port,native_text_only=True,natural_access=self.access)
        path=Path(self.enterContext(TemporaryDirectory()))/'mock-host.sqlite3'
        self.h=Host(Assistant(path),dsh=self.g,dsh_text_only=True)
        self.addCleanup(self.h.begin_shutdown)
        self.source=object();self.scope=SequenceScope(object(),0,44100)
        self.live=True;self.latest=0;self.opened=0;self.closed=0;self.request_until=None
        def start(until):
            self.opened+=1;self.request_until=until;return self.source
        def stop():self.closed+=1;self.live=False
        def idle(source,confirm):return confirm()
        self.session=ContinuousFixtureSession(self.h,mode='chat',authorized=True,decide=None,
            allows=lambda mode,kind,text,task:mode=='chat' and kind=='chat',
            source_current=lambda source,u:self.live and source is self.source and (u is None or u==self.latest),
            ordered_scope_current=lambda source,scope:self.live and source is self.source and scope is self.scope,
            start_source=start,stop_source=stop,join_source=lambda timeout:True,release_known=lambda:not self.live,
            standby_source=lambda s:s is self.source,idle_seconds=1.,idle_standby_source=idle,
            evidence='ordered_pcm',kws_ready=True,natural_dsh=True,capture_seconds=90)
        self.addCleanup(lambda:(self.session.withdraw(),self.session.join(3)))
        self.assertIn('尚未发送',self.session.capture_view()['hint'])
        self.assertTrue(self.h.command(dict(kind='voice_capture',enabled=True,captureRevision=1)))
        self.assertTrue(self.session.on_open(self.source,self.request_until))

    def wait(self,fn):
        until=time.monotonic()+4
        while time.monotonic()<until:
            if fn():return
            time.sleep(.015)
        self.fail(str(self.session.view()['status']))

    def test_host_accepts_three_then_rejects_fourth_even_before_any_wire_bind(self):
        held=Event();calls=[]
        self.addCleanup(held.set)
        def before_bind(*a,**kw):
            calls.append(kw['revision']);held.wait(5)
            raise RuntimeError('synthetic cancelled pre-bind')
        self.enterContext(patch.object(self.g,'ask',side_effect=before_bind))
        self.wake();self.speak('第一个完整目标')
        self.wait(lambda:self.session.view()['naturalAcceptedTurns']==1 and len(calls)==1)
        root=self.h._dsh_task.task_id
        for i in (2,3):
            self.speak('新的完整改口'+str(i))
            self.wait(lambda:self.session.view()['naturalAcceptedTurns']==i and len(calls)==i)
            self.assertEqual((self.h._dsh_task.task_id,self.h._dsh_task.revision),(root,i))
        self.speak('不应接受的第四轮')
        self.wait(lambda:self.session.view()['status']=='batch_exhausted')
        # Host acceptance now consumes before the private worker starts;
        # these three consumed tickets never enter the pipe or actual wire.
        self.assertEqual(calls,[1,2,3]);self.assertEqual(self.access.report()['bound_turns'],3)
        self.assertEqual(self.access.report()['messages_attempted'],0)
        self.assertEqual(self.access.report()['search_attempted'],0)
        self.assertEqual(self.h._dsh_task.revision,3)
        self.assertEqual(self.session.view()['naturalAcceptedTurns'],3)

    def test_explicit_multi_root_stop_then_fresh_wake_and_completion_share_single_source(self):
        entered,release=Event(),Event();self.addCleanup(release.set);calls=[]
        def exchange(owner,request_id,content,admit,*,current,on_progress,task_id,revision,**kw):
            self.assertTrue(current());self.assertTrue(admit())
            calls.append((task_id,revision,content['goal']))
            if len(calls)==1:
                entered.set();release.wait(5)
                return '已撤销旧任务的迟到答复'
            return '当轮合成模型答复'
        self.enterContext(patch.object(self.g,'_exchange',side_effect=exchange))
        self.wake('第一个任务')
        self.wait(entered.is_set);old=self.h._dsh_task
        old_ticket=self.access._active
        self.assertTrue(self.h.command(dict(kind='dsh_stop',taskId=old.task_id,revision=old.revision)))
        self.assertIsNone(self.h._dsh_task)
        self.assertEqual((self.opened,self.closed),(1,0))
        self.assertFalse(self.session.view()['awake'])
        self.assertFalse(self.session.attend(self.session.capture_view()['captureRevision']))
        self.wake('新的不同任务')
        self.wait(lambda:self.session.view()['naturalReplies']==1 and not self.session.view()['awake'])
        b=self.h._dsh_task
        self.assertNotEqual(b.task_id,old.task_id);self.assertEqual(b.revision,1)
        release.set()
        self.wake('第三个任务')
        self.wait(lambda:self.session.view()['naturalReplies']==2 and not self.session.view()['awake'])
        c=self.h._dsh_task
        self.assertNotIn(c.task_id,(b.task_id,old.task_id));self.assertEqual(c.revision,1)
        self.assertFalse(self.h.command(dict(kind='dsh_stop',taskId=old.task_id,revision=old.revision)))
        self.assertIsNone(self.access.context(old_ticket.token))
        self.assertNotIn('已撤销旧任务的迟到答复',self.h.snapshot()['detail'])
        self.assertEqual([v[2] for v in calls],['第一个任务','新的不同任务','第三个任务'])
        self.wake('不应接受的第四任务')
        self.wait(lambda:self.session.view()['status']=='batch_exhausted')
        self.assertIs(self.h._dsh_task,c)
        self.assertEqual(self.access.report()['bound_turns'],3)
        self.assertEqual(self.session.view()['naturalAcceptedTurns'],3)
        self.assertEqual((self.opened,self.closed),(1,0))

    def test_unconfirmed_previous_worker_group_blocks_new_spawn_and_admission(self):
        old=self.access.bind('旧任务',(ROOTS[0],1),REQS[0],lambda:True)
        self.assertTrue(self.access.admit(old));self.access.revoke();self.access.finish(old)
        proof=self.access.seal_root((ROOTS[0],1));self.assertIsNotNone(proof)
        group=object();unknown=Event();unknown.set()  # drain attempt done != known exit
        self.g._draining[group]=unknown
        self.addCleanup(self.g._draining.clear)
        admit=Mock(return_value=True)
        with patch.object(self.g,'_start') as spawn:
            with self.assertRaisesRegex(RuntimeError,'Previous worker exit unconfirmed'):
                self.g.ask(object(),REQS[1],'新任务',admit,task_id=ROOTS[1],revision=1,
                           current=lambda:True,natural_successor=proof)
        spawn.assert_not_called();admit.assert_not_called()
        self.assertEqual(self.access.report()['bound_turns'],2)
        self.assertEqual(self.access.report()['messages_attempted'],0)
        self.assertFalse(self.g.natural_shutdown_confirmed(.01))

    def test_failed_stop_standby_retires_source_no_new_successor_even_if_callback_throws(self):
        held=Event();self.addCleanup(held.set)
        def before_bind(*a,**kw):
            held.wait(5);raise RuntimeError('synthetic cancelled')
        self.enterContext(patch.object(self.g,'ask',side_effect=before_bind))
        self.wake('完整任务')
        self.wait(lambda:self.session.view()['naturalAcceptedTurns']==1)
        task=self.h._dsh_task
        self.session._standby_source=Mock(side_effect=RuntimeError('synthetic unknown standby'))
        self.assertTrue(self.h.command(dict(kind='dsh_stop',taskId=task.task_id,revision=task.revision)))
        self.assertTrue(self.session.shutdown_confirmed(3))
        self.assertIsNone(self.session._next_root);self.assertIsNone(self.session._new_root_wake)
        self.assertEqual((self.opened,self.closed),(1,1))

    def test_unconfirmed_stop_even_with_standby_true_retires_source_and_rejects_followup(self):
        held=Event();self.addCleanup(held.set)
        def before_bind(*a,**kw):
            held.wait(5);raise RuntimeError('synthetic cancelled')
        self.enterContext(patch.object(self.g,'ask',side_effect=before_bind))
        self.wake('完整任务');self.wait(lambda:self.session.view()['naturalAcceptedTurns']==1)
        task=self.h._dsh_task
        from desktop.assistant import delegation
        with patch.object(delegation,'revoke',return_value=False):
            self.assertFalse(self.h.command(dict(kind='dsh_stop',taskId=task.task_id,revision=task.revision)))
            self.assertFalse(self.session.view()['listening'])
            self.assertEqual((self.opened,self.closed),(1,1))
            self.assertIsNone(self.session._next_root)
            self.assertFalse(self.session.attend(self.session.capture_view()['captureRevision']))
            self.assertTrue(self.session.join(3))
        # The original Host accepted one complete utterance before the
        # unresolved Stop. Its local binding remains consumed, never sent.
        self.assertEqual(self.access.report()['bound_turns'],1)
        self.assertEqual(self.access.report()['messages_attempted'],0)
        self.assertEqual(self.access.report()['search_attempted'],0)

    def test_real_gateway_independent_revoke_vetoes_private_progress_and_reply(self):
        def exchange(owner,request_id,content,admit,*,current,on_progress,**kw):
            self.assertTrue(current());self.assertTrue(admit())
            self.access.revoke();self.assertFalse(current());on_progress('model_step')
            return '迟到的模型回答'
        progress=Mock()
        with patch.object(self.g,'_exchange',side_effect=exchange):
            with self.assertRaises(RuntimeError):
                self.g.ask(object(),REQS[0],'公开目标',lambda:True,task_id=ROOTS[0],revision=1,
                           current=lambda:True,on_progress=progress)
        progress.assert_not_called()

    def test_host_final_capability_revoked_after_gateway_complete_is_not_published(self):
        original=self.access.complete
        ready,go,revoked=Event(),Event(),Event()
        self.addCleanup(go.set)
        def late(ticket,answer):
            result=original(ticket,answer);self.access.revoke(ticket.scope[:2]);revoked.set();return result
        def exchange(owner,request_id,content,admit,*,current,on_progress,**kw):
            ready.set()
            # Wait until the original session has committed its own accepted
            # Host turn. Timing of the mock itself is not the revoke race.
            self.assertTrue(go.wait(4));self.assertTrue(current());self.assertTrue(admit());on_progress('model_step')
            return '不得显示为已完成的模型回复'
        self.enterContext(patch.object(self.access,'complete',side_effect=late))
        self.enterContext(patch.object(self.g,'_exchange',side_effect=exchange))
        self.wake('完整公开目标')
        self.wait(lambda:ready.is_set() and self.session.view()['naturalAcceptedTurns']==1)
        go.set();self.assertTrue(revoked.wait(4))
        self.wait(lambda:self.h.snapshot()['replySource']=='local_chat_cancelled')
        snap=self.h.snapshot()
        self.assertNotIn('不得显示为已完成的模型回复',snap['detail'])
        self.assertEqual(self.session.view()['naturalReplies'],0)


if __name__=='__main__':unittest.main()
