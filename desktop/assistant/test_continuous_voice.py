"""Original Host/SQLite/locked SDK continuous events, strict 127 loopback.

Source events and intent verdicts are explicit fixtures (not real sound or a
semantic model). The next source integration feeds actual Capture and ASR.
No scope backend, input, real provider, user identity or device.
"""
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event,Thread
import json
import shutil
import time
import unittest

from desktop.assistant import Assistant,delegation
from desktop.assistant.dsh import DshGateway
from desktop.assistant.continuous_voice import ContinuousFixtureSession
from desktop.assistant.test_dsh import Messages,SDK
from desktop.host import Host
from desktop.voice.kws_policy import decide_wake,AcousticWake


@unittest.skipUnless(SDK.is_dir() and shutil.which('node'),'locked SDK installed')
class ContinuousHost(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.server=self.enterContext(ThreadingHTTPServer(('127.0.0.1',0),Messages))
        self.server.calls=[];self.server.hold=False;self.server.pending=Event();self.server.release=Event()
        self.server.answer=lambda body:'合成本机文字建议'
        t=Thread(target=self.server.serve_forever,args=(.01,),daemon=True);t.start()
        self.addCleanup(lambda:(self.server.release.set(),self.server.shutdown(),t.join(2)))
        self.gateway=DshGateway('offline-fixture',fixture_port=self.server.server_port,native_text_only=True)
        self.app=Assistant(self.root/'synthetic.sqlite3')
        self.h=Host(self.app,dsh=self.gateway,dsh_text_only=True,dsh_project_name='合成连续声源')
        self.addCleanup(self.h.begin_shutdown)
        self.source=object();self.latest=0;self.live=True;self.stops=0;self.starts=[];self.standbys=[];self.attended=[]

    def wait(self,fn,seconds=15):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            if fn():return
            time.sleep(.02)
        self.fail('original continuous fixture did not settle')

    def make(self,mode='control'):
        def decide(m,text,task):
            # This explicitly synthetic label is NOT natural-language
            # understanding or provider authorization.
            return {'虚构任务甲':'task','换成虚构目标乙':'revise','这是普通问句':'chat'}.get(text,'clarify')
        def allows(m,k,text,t):
            return (m,k,text) in {('control','task','虚构任务甲'),('control','revise','换成虚构目标乙'),('chat','chat','这是普通问句')}
        def current(source,ordinal):
            return self.live and source is self.source and ordinal==self.latest
        def stop():
            self.stops+=1;self.live=False
        session=ContinuousFixtureSession(self.h,mode=mode,authorized=True,decide=decide,allows=allows,
            source_current=current,start_source=lambda deadline:self.starts.append(deadline) or True,stop_source=stop,release_known=lambda:True,standby_source=lambda src:self.standbys.append(src) or True,
            attend_source=lambda src:self.attended.append(src) or True)
        self.addCleanup(lambda:(session.withdraw(),session.join(3)))
        self.assertFalse(session.capture_view()['active'])
        self.assertFalse(session.on_open(self.source,time.monotonic()+20))
        self.assertFalse(self.h.command(dict(kind='voice_capture',enabled=True,captureRevision=0)))
        self.assertTrue(self.h.command(dict(kind='voice_capture',enabled=True,captureRevision=1)))
        self.assertEqual(len(self.starts),1)
        self.assertTrue(session.on_open(self.source,self.starts[0]))
        self.assertFalse(session.on_open(object(),self.starts[0]))
        self.assertTrue(session.capture_view()['active'])
        self.assertEqual(session.capture_view()['stage'],'wake')
        return session

    def speak(self,s,n,text=None):
        self.latest=n
        self.assertTrue(s.on_onset(self.source,n,n*2.0))
        if text is not None:
            self.assertTrue(s.on_final(self.source,n,n*2.0-.1,n*2.0+.8,text))

    def wake(self,s,n,text=None,phrase='你好叩问'):
        self.latest=n
        self.assertTrue(s.on_onset(self.source,n,n*2.))
        transcript='你好，叩问'+('，'+text if text else '')
        verdict=decide_wake(transcript,AcousticWake(phrase,.1,.6,1.0))
        self.assertEqual(verdict.source,'agreement')
        self.assertTrue(s.on_wake(self.source,n,n*2.-.1,n*2.+.8,verdict))
        self.assertEqual(s.capture_view()['stage'],'instruction')

    def completed(self,n):
        self.wait(lambda:len(self.server.calls)==n and self.h.snapshot().get('replySource')=='dsh_text_reply')
        state=self.h.snapshot()
        self.assertEqual(state['dshTextTurn']['state'],'reply') if 'state' in state['dshTextTurn'] else None
        self.assertEqual([e['stage'] for e in state['dshTextTurn']['events']],
                         ['accepted','handoff','sdk_received','model_step','text_formed','reply'])
        return self.h._dsh_task

    def test_two_auto_utterances_same_root_then_exact_local_stop(self):
        session=self.make()
        self.assertFalse(self.h.command(dict(kind='text',text='DSH 注入')))
        self.wake(session,1,'虚构任务甲')
        a=self.completed(1);self.assertEqual(a.source,'voice')
        self.assertIsNone(self.h._voice_draft)
        self.speak(session,2,'换成虚构目标乙')
        b=self.completed(2)
        self.assertEqual(a.task_id,b.task_id);self.assertEqual(b.revision,a.revision+1)
        self.assertEqual(b.goal,'换成虚构目标乙')
        self.assertFalse(delegation.current(self.app,a))
        self.assertIn('当前有效目标',json.dumps(self.server.calls[1],ensure_ascii=False))
        self.assertFalse(session.on_final(self.source,2,3.9,4.8,'旧案重放'))
        self.assertFalse(session.on_final(object(),2,3.9,4.8,'伪源重放'))
        self.speak(session,3,'不要停止')  # no exact local Stop; clarify, not another model turn
        self.wait(lambda:session.view()['status']=='clarify')
        self.assertEqual(delegation.state(self.app,b),'paused');self.assertEqual(len(self.server.calls),2)
        self.speak(session,4,'立即停止。')
        self.wait(lambda:session.view()['status']=='stopped')
        self.assertIsNone(self.h._dsh_task);self.assertEqual(len(self.server.calls),2)
        self.assertTrue(session.view()['controlAuthorized'])
        self.assertEqual(session.capture_view()['stage'],'wake')
        self.assertEqual(self.stops,0);self.assertEqual(len(self.starts),1)
        # Task Stop returned the SAME microphone to local standby. A later
        # exact wake can admit a fresh task within the still-live grant.
        self.wake(session,5,'虚构任务甲')
        c=self.completed(3);self.assertNotEqual(c.task_id,a.task_id)
        self.assertEqual(len(self.starts),1)
        self.assertTrue(self.h.command(dict(kind='voice_capture',enabled=False,captureRevision=session.capture_view()['captureRevision'])))
        self.assertTrue(session.join())
        self.assertFalse(session.view()['controlAuthorized'])
        self.assertEqual(self.stops,1);self.assertIsNone(self.h._dsh_task)
        self.assertFalse(self.h.command(dict(kind='voice_capture',enabled=True,captureRevision=session.capture_view()['captureRevision'])))
        self.assertEqual(len(self.server.calls),3)

    def test_inflight_old_reply_veto_before_delayed_host_and_new_final(self):
        session=self.make()
        self.server.hold=True
        self.wake(session,1,'虚构任务甲')
        self.wait(lambda:len(self.server.calls)==1 and self.server.pending.is_set())
        first=self.h._dsh_task
        old=session._turn
        with self.h.lock: # deliberately hold Host, source onset must not wait
            self.speak(session,2)
            self.assertTrue(old.veto.is_set())
            self.assertFalse(session._live(old))
            self.assertIsNotNone(session._turn)
            self.assertFalse(session.on_final(self.source,1,1.9,2.8,'旧迟到'))
            self.assertEqual(session.view()['status'],'speech_onset')
        self.wait(lambda:delegation.state(self.app,first)=='paused')
        self.server.hold=False;self.server.release.set()
        self.assertTrue(session.on_final(self.source,2,3.9,4.8,'换成虚构目标乙'))
        second=self.completed(2)
        self.assertEqual(second.task_id,first.task_id);self.assertEqual(second.revision,first.revision+1)
        self.speak(session,3)
        self.assertTrue(session.on_incomplete(self.source,3,'short'))
        self.wait(lambda:delegation.state(self.app,second)=='paused')
        self.assertFalse(session.on_final(self.source,3,5.9,6.8,'旧丢弃末稿'))
        self.assertEqual(len(self.server.calls),2)
        self.assertTrue(session.withdraw());self.assertTrue(session.join())
        self.assertEqual(self.stops,1);self.assertIsNone(self.h._dsh_task)

    def test_chat_cannot_become_control(self):
        session=self.make('chat')
        self.wake(session,1,'虚构任务甲')
        self.wait(lambda:session.view()['status']=='clarify')
        self.assertIsNone(self.h._dsh_task);self.assertEqual(len(self.server.calls),0)
        self.speak(session,2,'这是普通问句')
        self.completed(1)
        self.assertIsNone(self.h._pet_preview._platform)
        self.assertTrue(self.h._dsh_text_only)
        self.assertEqual(self.h.snapshot()['continuousVoice']['mode'],'chat')


    def test_standby_never_submits_ambient_or_weak_wake_and_bare_wake_waits_next(self):
        session=self.make()
        self.latest=1
        self.assertTrue(session.on_onset(self.source,1,2.0))
        self.assertFalse(session.on_final(self.source,1,1.9,2.8,'虚构任务甲'))
        weak=decide_wake('你好叩问，虚构任务甲',None,require_acoustic=False)
        self.assertFalse(session.on_wake(self.source,1,1.9,2.8,weak))
        self.assertTrue(session.on_incomplete(self.source,1,'standby'))
        self.assertEqual(self.server.calls,[])
        self.wake(session,2)  # no tail, no model call
        self.assertIsNone(self.h._dsh_task)
        self.speak(session,3,'虚构任务甲')
        self.completed(1)
        self.assertEqual(len(self.starts),1)

    def test_original_float_stop_retains_grant_and_backup_attention_only_wakes(self):
        session=self.make()
        self.wake(session,1,'虚构任务甲')
        task=self.completed(1)
        self.assertTrue(self.h.command(dict(kind='dsh_stop',taskId=task.task_id,revision=task.revision)))
        self.assertTrue(session.view()['controlAuthorized'])
        self.assertEqual(session.capture_view()['stage'],'wake')
        self.assertTrue(self.h.command(dict(kind='voice_attention',captureRevision=session.capture_view()['captureRevision'])))
        self.assertEqual(self.attended,[self.source])
        self.assertEqual(len(self.server.calls),1)
        self.assertFalse(self.h.command(dict(kind='voice_attention',captureRevision=session.capture_view()['captureRevision'])))
        self.speak(session,2,'虚构任务甲')
        self.completed(2)
        self.assertFalse(self.h.command(dict(kind='continuous_control_revoke',revision=1)))
        self.assertTrue(self.h.command(dict(kind='voice_capture',enabled=False,captureRevision=session.capture_view()['captureRevision'])))
        self.assertTrue(session.join());self.assertFalse(session.view()['controlAuthorized'])
        self.assertEqual(self.stops,1)
