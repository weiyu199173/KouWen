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

    def make(self,mode='control',**options):
        def decide(m,text,task):
            # This explicitly synthetic label is NOT natural-language
            # understanding or provider authorization.
            return {'虚构任务甲':'task','换成虚构目标乙':'revise','这是普通问句':'chat'}.get(text,'clarify')
        def allows(m,k,text,t):
            return (m,k,text) in {('control','task','虚构任务甲'),('control','revise','换成虚构目标乙'),('chat','chat','这是普通问句')}
        def current(source,ordinal):
            return self.live and source is self.source and (ordinal is None or ordinal==self.latest)
        def stop():
            self.stops+=1;self.live=False
        session=ContinuousFixtureSession(self.h,mode=mode,authorized=True,decide=decide,allows=allows,
            source_current=current,start_source=lambda deadline:self.starts.append(deadline) or True,stop_source=stop,release_known=lambda:True,standby_source=lambda src:self.standbys.append(src) or True,
            attend_source=lambda src:self.attended.append(src) or True,**options)
        self.addCleanup(lambda:(session.withdraw(),session.join(3)))
        self.assertFalse(session.capture_view()['active'])
        self.assertFalse(session.on_open(self.source,time.monotonic()+20))
        self.assertFalse(self.h.command(dict(kind='voice_capture',enabled=True,captureRevision=0)))
        self.assertTrue(self.h.command(dict(kind='voice_capture',enabled=True,captureRevision=1)))
        self.assertEqual(len(self.starts),1)
        self.assertFalse(session.on_open(object(),self.starts[0]))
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

    def test_idle_bare_wake_same_source_two_cycles_and_never_ends_admitted_task(self):
        offset=[0.]
        def clock():return time.monotonic()+offset[0]
        def idle(source,confirm):
            if not confirm():return False
            self.standbys.append(source);return True
        s=self.make(idle_seconds=5.,idle_standby_source=idle,clock=clock)
        self.wake(s,1)
        self.assertEqual(s.view()['acousticWakes'],1)
        self.assertIsNone(self.h._dsh_task)
        offset[0]+=6
        self.wait(lambda:s.view()['idleReturns']==1)
        self.assertFalse(s.view()['awake']);self.assertTrue(s.view()['listening'])
        self.assertTrue(s.view()['controlAuthorized'])
        self.assertEqual(len(self.starts),1);self.assertEqual(self.stops,0)
        self.assertFalse(s.on_final(self.source,1,1.9,2.8,'迟到的正文'))
        self.wake(s,2,'虚构任务甲')
        task=self.completed(1)
        self.assertEqual(s.view()['acousticWakes'],2)
        offset[0]+=6
        time.sleep(.15)
        self.assertTrue(s.view()['awake']);self.assertIs(self.h._dsh_task,task)
        self.assertEqual(s.view()['idleReturns'],1)
        self.assertEqual(len(self.server.calls),1)

    def test_idle_cas_loses_to_new_real_onset_and_does_not_retire_source(self):
        offset=[0.]
        waiting,release=Event(),Event()
        def idle(source,confirm):
            waiting.set();release.wait(3)
            return confirm()
        s=self.make(idle_seconds=5.,idle_standby_source=idle,clock=lambda:time.monotonic()+offset[0])
        self.addCleanup(release.set)
        self.wake(s,1)
        offset[0]+=6
        self.assertTrue(waiting.wait(3))
        self.speak(s,2,'虚构任务甲')
        release.set()
        task=self.completed(1)
        self.assertIs(self.h._dsh_task,task)
        self.assertEqual(s.view()['idleReturns'],0)
        self.assertTrue(s.view()['awake']);self.assertEqual(self.stops,0)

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
        acoustic_only=decide_wake('你好口问，打开虚构应用',AcousticWake('你好叩问',.1,.6,1.0))
        self.assertEqual(acoustic_only.source,'acoustic_followup')
        self.assertIsNone(acoustic_only.command)
        self.assertFalse(session.on_wake(self.source,1,1.9,2.8,acoustic_only))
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

    def test_same_locked_turn_structured_candidate_and_bad_format_not_action(self):
        self.server.answer=lambda _:('{"kind":"task","message":"虚构意图建议"}' if len(self.server.calls)==1
                                      else '{"kind":"revise","message":"错误","scope":"everything"}')
        session=ContinuousFixtureSession(self.h,mode='control',authorized=True,decide=None,
            allows=lambda m,k,t,p:m=='control' and k=='interpret',
            source_current=lambda s,u:s is self.source and (u is None or u==self.latest) and self.live,
            start_source=lambda deadline:self.starts.append(deadline) or True,
            stop_source=lambda:setattr(self,'live',False),release_known=lambda:True)
        self.addCleanup(lambda:(session.withdraw(),session.join(3)))
        self.assertTrue(self.h.command(dict(kind='voice_capture',enabled=True,captureRevision=1)))
        self.assertTrue(session.on_open(self.source,self.starts[0]))
        self.wake(session,1,'虚构任务甲')
        first=self.completed(1)
        self.assertEqual(session.view()['status'],'proposal')
        self.assertIn('未执行、未授予电脑权限',self.h.snapshot()['detail'])
        self.assertIn('xukong.voice.intent.v1',json.dumps(self.server.calls[0],ensure_ascii=False))
        self.speak(session,2,'换成虚构目标乙')
        self.wait(lambda:len(self.server.calls)==2 and self.h.snapshot().get('replySource')=='dsh_text_failed')
        second=self.h._dsh_task
        self.assertEqual(second.task_id,first.task_id);self.assertEqual(second.revision,first.revision+1)
        self.assertEqual(second.goal,'换成虚构目标乙') # model cannot rewrite user goal
        self.assertEqual(session.view()['status'],'clarify')
        self.assertIn('没有执行',self.h.snapshot()['detail'])
        self.assertNotIn('everything',self.h.snapshot()['detail'])
        self.assertIsNone(self.h._pet_preview._platform)
        self.assertEqual(len(self.server.calls),2)

    @unittest.skipUnless(__import__('os').environ.get('XK_POINT_ASR_MODEL'),'fixed public offline ASR asset optional')
    def test_actual_single_continuous_capture_public_asr_same_sdk_twice(self):
        """Real source + timed 44.1 scripted driver + real public ASR, real SDK
        127. Wake acoustic result and intent responses explicitly synthetic.
        No real mic, KWS fixture evidence not actual user/wake proof.
        """
        from array import array
        import hashlib
        import os
        import sys
        import wave
        from desktop.voice.continuous import ContinuousSpeechSource
        from desktop.voice.test_continuous import Driver
        from desktop.voice.local_asr import LocalASR
        from desktop.voice.controller import FOLLOW_SILENT_END
        model=Path(os.environ['XK_POINT_ASR_MODEL'])
        p=model/'test_wavs'/'0.wav'
        self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),
            '668bf8df51a10027b84d5d8816a1ce11ae93545538dc05cfe2aa6811d399c250')
        with wave.open(str(p)) as f:
            self.assertEqual((f.getframerate(),f.getnchannels(),f.getsampwidth()),(16000,1,2))
            raw=f.readframes(f.getnframes())
        original=array('h');original.frombytes(raw)
        if sys.byteorder!='little':original.byteswap()
        native=array('h')
        for i in range(len(original)*44100//16000):
            j,r=divmod(i*16000,44100)
            native.append(round((original[j]*(44100-r)+original[min(j+1,len(original)-1)]*r)/44100))
        pcm=native.tobytes();step=1323*2
        asr=LocalASR(model);asr.validate();expected=asr.decode_pcm16(raw)
        self.assertTrue(expected)
        driver=Driver(self,rate=44100);sources=[];source_events=[];decoded=[]
        self.server.answer=lambda _:('{"kind":"task","message":"虚构候选"}' if len(self.server.calls)==1
                                     else '{"kind":"revise","message":"虚构修改候选"}')
        # Explicit isolated setup: the mock acoustic hit is not a generated
        # natural-language wake. All subsequent public-file ASR is actual.
        def decode(audio):
            if not decoded:
                decoded.append('fixture_wake')
                return '你好，叩问'
            text=asr.decode_pcm16(audio);decoded.append(text);return text
        session=ContinuousFixtureSession(self.h,mode='control',authorized=True,decide=None,
            allows=lambda m,k,t,p:m=='control' and k=='interpret',
            source_current=lambda s,u:sources[0].current(s,u),
            start_source=lambda deadline:sources[0].start(authorized=True,seconds=30,deadline=deadline),
            stop_source=lambda:sources[0].stop(),join_source=lambda timeout:sources[0].join(timeout),
            release_known=lambda:sources[0].release_known,
            standby_source=lambda token:sources[0].standby(token),attend_source=lambda token:sources[0].attend(token))
        def event(kind,fn):
            def call(*args):
                result=fn(*args);source_events.append((kind,result));return result
            return call
        source=ContinuousSpeechSource(decode=decode,detect_wake=lambda _:AcousticWake('你好叩问',.14,.75,.93),
            on_open=event('open',session.on_open),on_onset=event('onset',session.on_onset),
            on_wake=event('wake',session.on_wake),on_final=event('final',session.on_final),
            on_incomplete=event('incomplete',session.on_incomplete),on_retire=event('retire',session.on_retire))
        sources.append(source)
        def close():
            session.withdraw();session.join(3);source.stop();source.join(3)
        self.addCleanup(close)
        def wait_live(fn,seconds=8):
            end=time.monotonic()+seconds
            while time.monotonic()<end:
                if fn():return
                driver.push(bytes(step));time.sleep(.025)
            self.fail('combined source + original Host not settled: '+str(session.view()['status']))
        self.assertEqual(driver.device.names(),[])
        self.assertTrue(self.h.command(dict(kind='voice_capture',enabled=True,captureRevision=1)))
        wait_live(lambda:session.view()['status']=='standby')
        driver.utterance(2500,voiced=10,quiet=FOLLOW_SILENT_END+6)
        wait_live(lambda:session.view()['awake'])
        self.assertEqual(len(self.server.calls),0) # wake only
        for n in (1,2):
            for i in range(0,len(pcm),step):driver.push(pcm[i:i+step].ljust(step,b"\0"))
            for _ in range(FOLLOW_SILENT_END+6):driver.push(bytes(step))
            wait_live(lambda:len(self.server.calls)==n and session.view()['status']=='proposal',10)
            task=self.h._dsh_task
            if n==1:first=task
            else:
                self.assertEqual(task.task_id,first.task_id);self.assertEqual(task.revision,first.revision+1)
        self.assertEqual(decoded,['fixture_wake',expected,expected])
        self.assertEqual(len(self.server.calls),2)
        self.assertEqual(driver.device.names().count('open'),1)
        self.assertFalse(driver.device.closed)
        self.assertTrue(self.h.command(dict(kind='dsh_stop',taskId=task.task_id,revision=task.revision)))
        self.assertTrue(session.view()['controlAuthorized'])
        self.assertEqual(session.capture_view()['stage'],'wake')
        self.assertFalse(driver.device.closed)
        self.assertTrue(self.h.command(dict(kind='voice_capture',enabled=False,captureRevision=session.capture_view()['captureRevision'])))
        self.assertTrue(session.shutdown_confirmed(3))
        self.assertFalse(session.view()['controlAuthorized'])
        self.assertEqual(driver.device.names().count('close'),1)
        self.assertEqual(len(self.server.calls),2)
        self.assertTrue(all(ok is True for kind,ok in source_events if kind!='retire'))

    def test_exit_between_host_request_and_source_token_never_opens(self):
        from desktop.voice.continuous import ContinuousSpeechSource
        from desktop.voice.test_continuous import Driver
        driver=Driver(self)
        source_ref=[];entered,resume=Event(),Event();outcomes=[];observed=[]
        def start(deadline):
            entered.set()
            if not resume.wait(2):raise AssertionError('fixture release missing')
            return source_ref[0].start(authorized=True,seconds=30,deadline=deadline)
        session=ContinuousFixtureSession(self.h,mode='control',authorized=True,decide=None,
            allows=lambda *_:True,source_current=lambda s,u:source_ref[0].current(s,u),
            start_source=start,stop_source=lambda:source_ref[0].stop(),
            release_known=lambda:source_ref[0].release_known,join_source=lambda timeout:source_ref[0].join(timeout))
        def opened(source,deadline):
            observed.append('open')
            return session.on_open(source,deadline)
        source=ContinuousSpeechSource(decode=lambda _: 'fixture',on_open=opened,on_onset=session.on_onset,
            on_final=session.on_final,on_retire=session.on_retire,on_incomplete=session.on_incomplete)
        source_ref.append(source)
        self.addCleanup(lambda:(resume.set(),session.withdraw(),session.join(2),source.join(2)))
        t=Thread(target=lambda:outcomes.append(self.h.command(dict(kind='voice_capture',enabled=True,captureRevision=1))))
        t.start()
        try:
            self.assertTrue(entered.wait(1))
            self.assertTrue(self.h.command(dict(kind='voice_capture',enabled=False,captureRevision=session.capture_view()['captureRevision'])))
            self.assertFalse(session.view()['controlAuthorized'])
            resume.set();t.join(2)
            self.assertEqual(outcomes,[False])
            self.assertTrue(session.shutdown_confirmed(2))
            self.assertEqual(driver.device.names(),[])
            self.assertEqual(observed,[])
            self.assertFalse(session.on_open(object(),time.monotonic()+1))
            self.assertEqual(len(self.server.calls),0)
        finally:
            resume.set();t.join(2)
