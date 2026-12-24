"""Original continuous Host + actual locked SDK request tool, owned 127 only.

Trusted synthetic ordered speech/wake and fictional model choices, never a
device, actual KWS/ASR inference, real model API or permission grant.
"""
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event,Thread
import json
import shutil
import time
import unittest

from desktop.assistant import Assistant,delegation,task_history
from desktop.assistant.continuous_voice import ContinuousFixtureSession
from desktop.assistant.dsh import DshGateway
from desktop.assistant.natural_team_fixture import NaturalScopeRequestFixtureAccess,NaturalTeamFixtureAccess
from desktop.assistant.test_dsh import SDK
from desktop.host import Host
from desktop.qa import test_dsh_desktop_scope_request as owned
from desktop.qa import test_native_voice_team_host as speech
from desktop.voice.continuous import OrderedSpeechMark
from desktop.voice.kws_policy import AcousticWake,decide_wake
from desktop.voice.mic import SequenceScope


class Receiver(owned.Receiver):
    def do_POST(self):
        if self.server.access.attempt(self.server) is not True:
            self.server.denied+=1;self.send_error(403);return
        super().do_POST()


@unittest.skipUnless(SDK.is_dir() and shutil.which('node'),'locked official SDK required')
class ContinuousVoiceScopeRequest(unittest.TestCase):
    marks=speech.ContinuousVoiceTeam.marks
    wake=speech.ContinuousVoiceTeam.wake
    wait=speech.ContinuousVoiceTeam.wait
    close=speech.ContinuousVoiceTeam.close

    def fixture(self,modes):
        receivers=[]
        for mode in modes:
            s=self.enterContext(ThreadingHTTPServer(('127.0.0.1',0),Receiver))
            s.modes=(mode,);s.roots={};s.steps={};s.calls=[];s.held=Event();s.release=Event()
            s.errors=s.disconnected=s.denied=0
            receivers.append(s)
        self.servers=tuple(receivers)
        self.access=NaturalScopeRequestFixtureAccess(self.servers,deadline=time.monotonic()+100)
        for s in self.servers:
            s.access=self.access
            t=Thread(target=s.serve_forever,args=(.02,),daemon=True);t.start()
            self.addCleanup(lambda s=s,t=t:(s.release.set(),s.shutdown(),t.join(2)))
        for bad in (dict(key='not-real'),dict(native_text_only=False),dict(fixture_port=self.servers[0].server_port),
                    dict(scope_request_fixture=True),dict(team_fixture=True),
                    dict(natural_scope_request_access=NaturalTeamFixtureAccess(self.servers,deadline=time.monotonic()+100))):
            with self.assertRaises(ValueError):
                DshGateway(**(dict(key='offline-fixture',native_text_only=True,natural_scope_request_access=self.access)|bad))
        self.g=DshGateway('offline-fixture',native_text_only=True,natural_scope_request_access=self.access)
        self.path=Path(self.enterContext(TemporaryDirectory()))/'voice-scope.sqlite3'
        self.app=Assistant(self.path)
        with self.assertRaises(ValueError):Host(self.app,dsh=self.g)
        self.h=Host(self.app,dsh=self.g,dsh_text_only=True)
        self.addCleanup(self.h.begin_shutdown)
        self.assertFalse(self.h.command(dict(kind='text',text='DSH typed route disabled')))
        with self.h.lock:self.assertFalse(self.h._ask_dsh_locked('typed route disabled'))
        self.source=object();self.scope=SequenceScope(object(),0,44100)
        self.live=True;self.latest=0;self.started=0;self.closed=0;self.until=None;self.standbys=[]
        def start(until):self.started+=1;self.until=until;return self.source
        def stop():self.closed+=1;self.live=False
        def standby(source):
            self.assertIs(source,self.source);self.standbys.append(source);return True
        opts=dict(mode='chat',authorized=True,decide=None,
            allows=lambda mode,kind,text,task:mode=='chat' and kind=='chat',
            source_current=lambda source,u:self.live and source is self.source and (u is None or u==self.latest),
            ordered_scope_current=lambda source,scope:self.live and source is self.source and scope is self.scope,
            start_source=start,stop_source=stop,join_source=lambda timeout:True,release_known=lambda:not self.live,
            standby_source=standby,idle_seconds=1.,idle_standby_source=lambda source,confirm:confirm() and standby(source),
            evidence='ordered_pcm',kws_ready=True,natural_scope_request=True,capture_seconds=90)
        for bad in ({'natural_scope_request':False},{'natural_team':True},{'natural_dsh':True},{'mode':'control'},
                    {'local_acoustic_attention':True},{'decide':lambda *_:'chat'},{'kws_ready':False}):
            with self.assertRaises(ValueError):ContinuousFixtureSession(self.h,**(opts|bad))
        self.session=ContinuousFixtureSession(self.h,**opts)
        self.addCleanup(lambda:(self.session.withdraw(),self.session.join(3)))
        self.assertTrue(self.h.command(dict(kind='voice_capture',enabled=True,captureRevision=1)))
        self.assertTrue(self.session.on_open(self.source,self.until))
        self.assertEqual(self.session.view()['scope'],'native_dsh_scope_request_fixture')
        self.assertFalse(self.session.view()['controlAuthorized'])
        self.assertFalse(self.h.command(dict(kind='text',text='DSH typed route disabled')))

    def terminal(self,n):
        self.wait(lambda:self.session.view()['naturalReplies']==n and not self.session.view()['awake'])
        state=self.h.snapshot();task=self.h._dsh_task
        self.assertTrue(state['dshNaturalScopeRequestFixture'])
        self.assertEqual(state['replySource'],'dsh_text_reply')
        self.assertEqual(state['dshTextTurn']['status'],'reply')
        self.assertEqual((state['dshTextTurn']['taskId'],state['dshTextTurn']['revision'],state['dshTextTurn']['turn']),
                         (task.task_id,task.revision,n))
        self.assertTrue(self.g.natural_shutdown_confirmed())
        self.assertNotIn('dshPreview',state);self.assertNotIn('dshTeamMode',state)
        self.assertFalse(state['receiptCurrent'])
        self.assertIsNone(self.h._pet_preview.attempt);self.assertIsNone(self.h._pet_preview._platform)
        self.assertFalse(self.h._pet_preview.enabled)
        self.assertEqual(self.h._pet_preview.modes,frozenset())
        self.assertIsNone(self.h.task)
        return task,state

    def test_real_optional_scope_request_same_root_third_refused(self):
        self.fixture(('direct','observe'))
        n,start,onset,end=self.marks()
        self.assertTrue(self.session.on_onset(self.source,n,onset))
        weak=decide_wake('你好口问，虚构任意目标',AcousticWake('你好叩问',.1,.6,1.))
        self.assertEqual(weak.source,'acoustic_followup')
        self.assertFalse(self.session.on_wake(self.source,n,start,end,weak))
        self.assertFalse(self.session.on_final(self.source,n,start,end,'待命的话未邀请'))
        self.assertTrue(self.session.on_incomplete(self.source,n,'standby'))
        self.wake()
        self.wait(lambda:self.session.view()['idleReturns']==1)
        self.assertEqual(self.access.report()['received'],0)
        goal='用简单语言解释光影'
        self.wake(goal)
        a,first=self.terminal(1)
        self.assertEqual((a.source,a.goal,a.revision),('voice',goal,1))
        self.assertNotIn('dshScopeRequest',first)
        self.assertEqual(self.servers[0].calls,[('direct',1,'用户目标\n'+goal)])
        correction='改成自然理解眼前界面'
        self.wake(correction)
        b,second=self.terminal(2)
        self.assertEqual((b.task_id,b.revision,b.goal,b.original_goal),(a.task_id,2,correction,goal))
        self.assertEqual(second['dshScopeRequest'],dict(taskId=b.task_id,revision=2,turn=2,
                         need='observe',status='requested_not_authorized'))
        self.assertIn('尚未授权、读屏或执行',second['detail'])
        self.assertEqual(json.loads(self.servers[1].calls[0][2].split('\n',1)[1]),
                         {'原始目标（仅供理解，不再执行）':goal,'当前有效目标':correction})
        report=self.access.report()
        self.assertEqual(report,dict(boundTurns=2,reservedStreams=4,received=3))
        self.assertFalse(self.h.command(dict(kind='dsh_stop',taskId=a.task_id,revision=1)))
        self.assertFalse(self.h.command(dict(kind='dsh_preview_prepare',taskId=b.task_id,revision=2)))
        self.wake('第三完整自然目标未获本轮模型授权')
        self.wait(lambda:self.session.view()['scopeRequestRejectedTurns']==1 and not self.session.view()['awake'])
        self.assertEqual(self.access.report(),report)
        self.assertEqual(self.h.snapshot()['dshScopeRequest'],second['dshScopeRequest'])
        self.assertEqual([s.denied for s in self.servers],[0,0]);self.assertEqual([s.errors for s in self.servers],[0,0])
        rows=task_history.list_recent(self.app,None)['records']
        self.assertEqual([(r['kind'],r['revision'],r['status']) for r in rows],[('text',2,'reply'),('text',1,'reply')])
        self.assertTrue(self.h.command(dict(kind='dsh_stop',taskId=b.task_id,revision=2)))
        self.assertNotIn('dshScopeRequest',self.h.snapshot())
        self.assertTrue(self.session.view()['listening'])
        self.assertFalse(self.session.view()['awake'])
        self.wake('Stop 后本机仍可唤醒，本批不提交')
        self.wait(lambda:self.session.view()['scopeRequestRejectedTurns']==2 and not self.session.view()['awake'])
        self.assertEqual(self.access.report(),report)
        print('VOICE_SCOPE_REQUEST real locked SDK fictional POST counts:',[len(s.calls) for s in self.servers],report,flush=True)
        self.close()

    def test_independent_predecessor_not_replaced(self):
        self.fixture(('observe','operate'))
        peer=Assistant(self.path)
        task=delegation.start(peer,None,'independent fictional task',source='text')
        self.addCleanup(peer._dsh_live_creator.close)
        self.wake('另一语音目标不能替换独立所有者')
        self.wait(lambda:self.session.view()['status']=='unconfirmed')
        self.assertIsNone(self.h._dsh_task);self.assertTrue(delegation.current(peer,task))
        self.assertEqual(self.access.report()['received'],0)
        self.close()
        self.assertTrue(delegation.current(peer,task))
