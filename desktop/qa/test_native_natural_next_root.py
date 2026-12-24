"""Next-root lifecycle on the original Host and actual locked DSH SDK.

The explicit ordered source marks and acoustic decisions are trusted test
signals, NOT recorded speech, an ASR/KWS measurement or a real microphone.
All model and web-search exchanges terminate at a private synthetic TLS
receiver; no real provider, screen, filesystem tool or system input.
"""
from http.server import ThreadingHTTPServer
from pathlib import Path
import shutil
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Event,Thread
from unittest.mock import patch
import time
import unittest

from desktop.assistant import Assistant,delegation
from desktop.assistant.continuous_voice import ContinuousFixtureSession
from desktop.assistant.dsh import DshGateway
from desktop.assistant.natural_dsh import NaturalDshAccess
from desktop.assistant.public_search_wire import LocalSearchTLS
from desktop.assistant.test_dsh import SDK
from desktop.host import Host
from desktop.qa.test_native_continuous_dsh import PublicUpstream,UPSTREAM_KEY,QUERIES,URLS
from desktop.voice.continuous import OrderedSpeechMark
from desktop.voice.kws_policy import AcousticWake,decide_wake
from desktop.voice.mic import SequenceScope


@unittest.skipUnless(SDK.is_dir() and shutil.which('openssl') and shutil.which('node'),
                     'locked SDK and private TLS fixture required')
class NextRoot(unittest.TestCase):
    def setUp(self):
        path=Path(self.enterContext(TemporaryDirectory()));cert=path/'qa.crt';key=path/'qa.key'
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1',
                        '-addext','subjectAltName=IP:127.0.0.1','-keyout',str(key),'-out',str(cert)],
                       capture_output=True,check=True,timeout=10)
        srv=self.srv=self.enterContext(ThreadingHTTPServer(('127.0.0.1',0),PublicUpstream))
        context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);context.load_cert_chain(cert,key)
        srv.socket=context.wrap_socket(srv.socket,server_side=True)
        srv.model_calls=[];srv.search_calls=[];srv.denied=0
        srv.a_wait=Event();srv.a_release=Event()
        srv.hold_search=False;srv.search_wait=Event();srv.search_release=Event()
        thread=Thread(target=srv.serve_forever,args=(.03,),daemon=True);thread.start()
        self.addCleanup(lambda:(srv.a_release.set(),srv.search_release.set(),srv.shutdown(),thread.join(2)))
        tls=LocalSearchTLS(srv.server_port,ssl.create_default_context(cafile=str(cert)))
        self.access=self.enterContext(NaturalDshAccess(UPSTREAM_KEY,deadline=time.monotonic()+150,fixture=tls,
                          search_allowed=True,max_turns=3,allow_new_roots=True))
        self.h=Host(Assistant(path/'next-root.sqlite3'),
              dsh=DshGateway('offline-fixture',fixture_port=self.access.port,native_text_only=True,natural_access=self.access),
              dsh_text_only=True)
        self.addCleanup(self.h.begin_shutdown)
        self.source=object();self.scope=SequenceScope(object(),0,44100)
        self.live=True;self.latest=0;self.opened=0;self.closed=0;self.standbys=[];self.request_until=None
        def start(until):
            self.opened+=1;self.request_until=until;return self.source
        def stop():
            self.closed+=1;self.live=False
        def standby(source):
            self.assertIs(source,self.source);self.standbys.append(source);return True
        def idle(source,confirm):
            if not confirm():return False
            return standby(source)
        self.session=ContinuousFixtureSession(self.h,mode='chat',authorized=True,decide=None,
            allows=lambda mode,kind,text,task:mode=='chat' and kind=='chat',
            source_current=lambda source,u:self.live and source is self.source and (u is None or u==self.latest),
            ordered_scope_current=lambda source,scope:self.live and source is self.source and scope is self.scope,
            start_source=start,stop_source=stop,join_source=lambda timeout:True,release_known=lambda:not self.live,
            standby_source=standby,idle_seconds=1.,idle_standby_source=idle,
            evidence='ordered_pcm',kws_ready=True,natural_dsh=True,capture_seconds=90)
        self.addCleanup(lambda:(self.session.withdraw(),self.session.join(3)))
        self.assertTrue(self.h.command(dict(kind='voice_capture',enabled=True,captureRevision=1)))
        self.assertEqual(self.opened,1)
        self.assertTrue(self.session.on_open(self.source,self.request_until))

    def wait(self,fn,seconds=12):
        until=time.monotonic()+seconds
        while time.monotonic()<until:
            if fn():return
            time.sleep(.02)
        self.fail(str(dict(status=self.session.view()['status'],report=self.access.report(),
                           calls=[(k,s) for k,s,_ in self.srv.model_calls])))

    def marks(self):
        self.latest+=1
        return (self.latest,OrderedSpeechMark(self.scope,self.latest*20-2),
                OrderedSpeechMark(self.scope,self.latest*20),
                OrderedSpeechMark(self.scope,self.latest*20+8))

    def wake(self,text=None):
        n,start,onset,end=self.marks()
        self.assertTrue(self.session.on_onset(self.source,n,onset))
        decision=decide_wake('你好叩问'+('，'+text if text else ''),AcousticWake('你好叩问',.1,.6,1.))
        self.assertEqual(decision.source,'agreement')
        self.assertEqual(decision.command,text)
        self.assertTrue(self.session.on_wake(self.source,n,start,end,decision))
        return n,start,end

    def speak(self,text,*,expect=True):
        n,start,onset,end=self.marks()
        self.assertTrue(self.session.on_onset(self.source,n,onset))
        accepted=self.session.on_final(self.source,n,start,end,text)
        if expect:self.assertTrue(accepted)
        return n,start,end

    def terminal(self,number):
        self.wait(lambda:self.session.view()['naturalReplies']==number and not self.session.view()['awake'])
        return self.h._dsh_task

    def close(self):
        self.assertTrue(self.h.command(dict(kind='voice_capture',enabled=False,captureRevision=self.session.capture_view()['captureRevision'])))
        self.assertTrue(self.session.shutdown_confirmed(3))
        self.assertEqual((self.opened,self.closed),(1,1))
        self.h.begin_shutdown()
        self.assertTrue(self.h.dsh.natural_shutdown_confirmed(3))

    def test_completed_root_then_real_event_wake_new_root_active_correction_and_total_budget(self):
        self.wake();self.speak('写一个日落短剧')
        a=self.terminal(1);a_token=self.access._active.token
        self.assertEqual(a.revision,1)
        self.assertIs(self.h._dsh_task,a)
        # A backup click does not mint the post-terminal acoustic wake
        # witness. Raw standalone final/old token during standby are rejected.
        self.assertFalse(self.session.attend(self.session.capture_view()['captureRevision']))
        self.assertIsNone(self.access.context(a_token))
        # Binding is not a wire event: no implicit same-root continuation
        # after sealing, nor arbitrarily selected root or forged proof.
        for scope,proof in (((a.task_id,2),None),(("f"*32,1),None),(("f"*32,1),object())):
            with self.assertRaises(ValueError):
                self.access.bind('伪造的新目标',scope,'a'*24,lambda:True,successor=proof)
        self.assertEqual(self.access.report()['bound_turns'],1)
        self.assertFalse(self.session.on_final(self.source,self.latest,
                       OrderedSpeechMark(self.scope,self.latest*20-2),OrderedSpeechMark(self.scope,self.latest*20+8),'迟到的话'))
        n,old_start,old_end=self.wake()
        self.wait(lambda:self.session.view()['idleReturns']==1)
        self.assertIs(self.h._dsh_task,a);self.assertFalse(self.session.view()['awake'])
        self.assertFalse(self.session.on_wake(self.source,n,old_start,old_end,
                       decide_wake('你好叩问',AcousticWake('你好叩问',.1,.6,1.))))
        self.assertEqual(len(self.srv.model_calls),1)
        # Stop while only fresh-wake attention is open does not withdraw an
        # already complete prior root or spend any model call.
        self.wake('停止')
        self.wait(lambda:not self.session.view()['awake'])
        self.assertIs(self.h._dsh_task,a)
        self.assertEqual(self.h.snapshot()['replySource'],'dsh_text_reply')
        self.assertEqual(len(self.srv.model_calls),1)
        self.wake();self.speak('第一颗人造卫星的发射资料')
        self.wait(self.srv.a_wait.is_set)
        b=self.h._dsh_task;token_b=self.access._active.token
        self.assertNotEqual(b.task_id,a.task_id);self.assertEqual(b.revision,1)
        self.assertEqual(self.srv.model_calls[-1][2],b.goal)  # no old root context
        # Real model request pending longer than injected idle threshold:
        # ordinary silence cannot separate a root or cancel a live turn.
        time.sleep(1.15);self.assertTrue(self.session.view()['awake']);self.assertIs(self.h._dsh_task,b)
        self.speak('改成中国首次载人航天资料')
        c=self.terminal(2)
        self.assertEqual((c.task_id,c.revision),(b.task_id,2))
        self.assertIn(URLS['B'],self.h.snapshot()['detail']);self.assertNotIn(URLS['A'],self.h.snapshot()['detail'])
        self.srv.a_release.set()
        self.assertIsNone(self.access.context(token_b));self.assertIsNone(self.access.context(a_token))
        # The completed previous root stays a complete historical record,
        # not a newly manufactured "stopped" state.
        history=self.h.snapshot()['dshTaskHistory']['records']
        self.assertTrue(any(row['taskId']==a.task_id and row['status']=='reply' for row in history))
        self.assertEqual(self.access.report()['bound_turns'],3)
        self.assertEqual(self.access.report()['messages_attempted'],5)
        self.assertEqual(self.access.report()['search_attempted'],2)
        self.wake('再写一个日落短剧')
        self.wait(lambda:self.session.view()['status']=='batch_exhausted')
        self.assertIs(self.h._dsh_task,c)
        self.assertEqual(self.access.report()['bound_turns'],3)
        self.assertEqual(self.access.report()['messages_attempted'],5)
        self.assertEqual(self.access.report()['search_attempted'],2)
        self.assertFalse(self.session.view()['controlAuthorized'])
        self.close()

    def test_confirmed_stop_keeps_source_and_new_wake_admits_fresh_root_no_stale_stop(self):
        self.srv.hold_search=True
        self.wake();self.speak('第一颗人造卫星的发射资料')
        self.wait(self.srv.search_wait.is_set)
        a=self.h._dsh_task;old_token=self.access._active.token
        self.assertTrue(self.h.command(dict(kind='dsh_stop',taskId=a.task_id,revision=a.revision)))
        self.assertIsNone(self.h._dsh_task);self.assertFalse(self.session.view()['awake'])
        self.assertEqual((self.opened,self.closed),(1,0))
        self.assertFalse(self.session.attend(self.session.capture_view()['captureRevision']))
        self.wake('写一个日落短剧')
        b=self.terminal(1)
        self.assertNotEqual(b.task_id,a.task_id);self.assertEqual(b.revision,1)
        self.assertIsNone(self.access.context(old_token))
        self.srv.search_release.set()
        self.assertFalse(self.h.command(dict(kind='dsh_stop',taskId=a.task_id,revision=a.revision)))
        self.assertIs(self.h._dsh_task,b)
        # A second terminal→new acoustic wake→new root; budget is still the
        # original 3 attempted user turns, including the interrupted one.
        self.wake();self.speak('再写一个日落短剧')
        c=self.terminal(2)
        self.assertNotIn(c.task_id,(a.task_id,b.task_id));self.assertEqual(c.revision,1)
        self.assertEqual(self.access.report()['bound_turns'],3)
        self.assertEqual(self.access.report()['messages_attempted'],3)
        self.assertEqual(self.access.report()['search_attempted'],1)
        self.assertEqual(self.access.report()['search_validated'],0)
        self.assertNotIn(URLS['A'],self.h.snapshot()['detail'])
        self.assertEqual(self.srv.denied,0)
        self.close()

    def test_fresh_wake_does_not_replace_or_close_an_independent_local_owner(self):
        self.wake();self.speak('写一个日落短剧')
        a=self.terminal(1)
        h=self.h
        with h.lock:
            independent=delegation.start(h.assistant,h.dsh_project,'独立本机任务',source='text')
            h._reset_dsh_task(a)
            h._dsh_detach_locked()
            h._dsh_task=independent;h._dsh_profile=h.assistant;h._dsh_paused=False
            h.phase='done';h.detail='独立本机任务'
        self.wake();self.speak('写一个日落短剧',expect=False)
        self.wait(lambda:self.session.view()['status']=='pause_unconfirmed')
        self.assertEqual(self.access.report()['bound_turns'],1)
        self.assertTrue(self.session.withdraw());self.assertTrue(self.session.shutdown_confirmed(3))
        self.assertIs(h._dsh_task,independent);self.assertTrue(delegation.current(h.assistant,independent))


    def test_database_predecessor_cas_never_overwrites_other_host_race(self):
        self.wake();self.speak('写一个日落短剧')
        a=self.terminal(1)
        second=Assistant(self.h.assistant.path);other=[]
        start=delegation.start
        def race(app,project,text,**kwargs):
            if 'expected_predecessor' in kwargs:
                other.append(start(second,project,'另一个Host的独立任务'))
            return start(app,project,text,**kwargs)
        with patch.object(delegation,'start',side_effect=race):
            self.wake();self.speak('写另一个日落短剧')
            self.wait(lambda:self.session.view()['status']=='unconfirmed')
        self.assertEqual(len(other),1)
        self.addCleanup(lambda:delegation.revoke(second,other[0]))
        self.assertTrue(delegation.current(second,other[0]))
        self.assertEqual(self.access.report()['bound_turns'],1)
        self.assertEqual(self.access.report()['messages_attempted'],1)
        self.assertTrue(self.session.withdraw());self.assertTrue(self.session.shutdown_confirmed(3))
        self.assertTrue(delegation.current(second,other[0]))

    def test_new_onset_before_real_standby_cas_keeps_the_same_completed_root(self):
        entered,release=Event(),Event()
        self.addCleanup(release.set)
        original=self.session._idle_standby_source
        def hold_first(source,confirm):
            if not entered.is_set():
                entered.set();self.assertTrue(release.wait(4))
            return original(source,confirm)
        self.session._idle_standby_source=hold_first
        self.wake();self.speak('写一个日落短剧')
        self.assertTrue(entered.wait(8))
        first=self.h._dsh_task
        self.assertEqual(self.h.snapshot()['replySource'],'dsh_text_reply')
        self.assertTrue(self.session.view()['awake'])
        self.assertIsNone(self.session._next_root)
        self.speak('改成中国首次载人航天资料')
        release.set()
        second=self.terminal(2)
        self.assertEqual((second.task_id,second.revision),(first.task_id,2))
        self.assertEqual(self.access.report()['bound_turns'],2)
        self.assertEqual(self.access.report()['messages_attempted'],3)
        self.assertEqual(self.access.report()['search_attempted'],1)
        self.assertEqual(self.access._active.root_epoch,1)
        self.close()
