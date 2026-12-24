"""Actual original Host and official locked SDK over two owned loopback receivers.

Trusted ordered source events/wake decision and synthetic model responses only:
no actual microphone, ASR/KWS inference, display, real provider or system action.
"""
from pathlib import Path
import json
import subprocess
from tempfile import TemporaryDirectory
import shutil
import time
import unittest

from desktop.assistant import Assistant,delegation,task_history
from desktop.assistant.continuous_voice import ContinuousFixtureSession
from desktop.assistant.test_dsh import SDK
from desktop.assistant.test_team_observation import example
from desktop.host import Host
from desktop.qa import test_natural_voice_team_gateway as owned
from desktop.voice.continuous import OrderedSpeechMark
from desktop.voice.kws_policy import AcousticWake,decide_wake
from desktop.voice.mic import SequenceScope


@unittest.skipUnless(SDK.is_dir() and shutil.which('node'),'locked official SDK required')
class ContinuousVoiceTeam(unittest.TestCase):
    def fixture(self,modes,*,history=False):
        owned.GatewayVoiceTeam.setup_fixture(self,modes)
        self.path=Path(self.enterContext(TemporaryDirectory()))/'voice-team.sqlite3'
        self.app=Assistant(self.path)
        self.old_history=None
        if history:
            first=delegation.start(self.app,None,'existing fictional strict Team observation')
            ticket=task_history.begin(self.app,first,1,kind='team',receiver='local_fixture')
            tree=example();tree.update(taskId=first.task_id,revision=first.revision,turn=1)
            self.assertTrue(task_history.append(self.app,ticket,['accepted','handoff'],tree))
            self.assertTrue(delegation.revoke(self.app,first))
            self.old_history=task_history.list_recent(self.app,None)
            self.assertEqual(self.old_history['records'][0]['team']['source'],'dsh_local_fixture')
        self.h=Host(self.app,dsh=self.g,dsh_text_only=True)
        self.addCleanup(self.h.begin_shutdown)
        self.assertFalse(self.h.command(dict(kind='text',text='DSH no configured voice session')))
        with self.h.lock:
            self.assertFalse(self.h._ask_dsh_locked('fake direct typed injection'))
        self.assertIsNone(self.h._dsh_task)
        self.source=object();self.scope=SequenceScope(object(),0,44100)
        self.live=True;self.latest=0;self.started=0;self.closed=0;self.until=None;self.standbys=[]
        def start(until):self.started+=1;self.until=until;return self.source
        def stop():self.closed+=1;self.live=False
        def standby(source):
            self.assertIs(source,self.source);self.standbys.append(source);return True
        options=dict(mode='chat',authorized=True,decide=None,
            allows=lambda mode,kind,text,task:mode=='chat' and kind=='chat',
            source_current=lambda source,u:self.live and source is self.source and (u is None or u==self.latest),
            ordered_scope_current=lambda source,scope:self.live and source is self.source and scope is self.scope,
            start_source=start,stop_source=stop,join_source=lambda timeout:True,release_known=lambda:not self.live,
            standby_source=standby,idle_seconds=1.,idle_standby_source=lambda source,confirm:confirm() and standby(source),
            evidence='ordered_pcm',kws_ready=True,natural_team=True,capture_seconds=90)
        for changed in ({'natural_team':False},{'natural_dsh':True},{'mode':'control'},{'local_acoustic_attention':True},
                        {'decide':lambda *_:'chat'},{'kws_ready':False}):
            with self.assertRaises(ValueError):ContinuousFixtureSession(self.h,**(options|changed))
        self.session=ContinuousFixtureSession(self.h,**options)
        self.addCleanup(lambda:(self.session.withdraw(),self.session.join(3)))
        self.assertTrue(self.h.command(dict(kind='voice_capture',enabled=True,captureRevision=1)))
        self.assertTrue(self.session.on_open(self.source,self.until))
        self.assertEqual(self.started,1)
        self.assertFalse(self.session.view()['controlAuthorized'])
        self.assertFalse(self.h.command(dict(kind='text',text='DSH direct typed injection')))
        self.assertFalse(self.h.command(dict(kind='text',text='清除 DSH 任务记录')))
        self.assertIsNone(self.h._pet_preview._platform)
        self.assertEqual(self.session.view()['scope'],'native_dsh_team_fixture')

    def wait(self,fn,seconds=12):
        until=time.monotonic()+seconds
        while time.monotonic()<until:
            if fn():return
            time.sleep(.02)
        self.fail(str(dict(status=self.session.view()['status'],report=self.access.report(),
                           calls=[len(s.calls) for s in self.servers],errors=[s.errors for s in self.servers],
                           phase=self.h.phase)))

    def marks(self):
        self.latest+=1;n=self.latest
        return n,OrderedSpeechMark(self.scope,n*20-2),OrderedSpeechMark(self.scope,n*20),OrderedSpeechMark(self.scope,n*20+8)

    def wake(self,text=None):
        n,start,onset,end=self.marks()
        self.assertTrue(self.session.on_onset(self.source,n,onset))
        decision=decide_wake('你好叩问'+('，'+text if text else ''),AcousticWake('你好叩问',.1,.6,1.))
        self.assertEqual((decision.source,decision.command),('agreement',text))
        self.assertTrue(self.session.on_wake(self.source,n,start,end,decision))
        return n,start,end

    def terminal(self,n):
        self.wait(lambda:self.session.view()['naturalReplies']==n and not self.session.view()['awake'])
        state=self.h.snapshot();task=self.h._dsh_task
        self.assertTrue(state['dshNaturalTeamFixture'])
        self.assertEqual(state['replySource'],'dsh_text_reply')
        tree=state['dshTeamTurn']
        self.assertEqual((tree['source'],tree['taskId'],tree['revision'],tree['status']),
                         ('dsh_voice_team_fixture',task.task_id,task.revision,'fixture-complete'))
        return task,tree

    def close(self):
        self.assertTrue(self.h.command(dict(kind='voice_capture',enabled=False,captureRevision=self.session.capture_view()['captureRevision'])))
        self.assertTrue(self.session.shutdown_confirmed(3))
        self.assertEqual((self.started,self.closed),(1,1))
        self.h.begin_shutdown()
        self.assertTrue(self.g.natural_shutdown_confirmed())

    def test_direct_then_optional_team_same_root_turn_and_mixed_history_dom(self):
        self.fixture(('direct','team'),history=True)
        n,start,onset,end=self.marks()
        self.assertTrue(self.session.on_onset(self.source,n,onset))
        weak=decide_wake('你好口问，虚构任意目标',AcousticWake('你好叩问',.1,.6,1.))
        self.assertEqual(weak.source,'acoustic_followup')
        self.assertFalse(self.session.on_wake(self.source,n,start,end,weak))
        self.assertFalse(self.session.on_final(self.source,n,start,end,'待命语段未授权'))
        self.assertTrue(self.session.on_incomplete(self.source,n,'standby'))
        self.wake()
        self.wait(lambda:self.session.view()['idleReturns']==1)
        self.assertEqual(self.access.report()['received'],0)
        self.assertFalse(self.session.view()['awake'])
        self.wake('用简单语言解释光影')
        a,direct=self.terminal(1)
        self.assertEqual((a.source,a.goal,a.revision),('voice','用简单语言解释光影',1))
        self.assertEqual(direct['children'],[]);self.assertEqual(direct['teamTasks'],[])
        self.assertEqual([e['stage'] for e in direct['events']],['root_received','root_step','root_complete'])
        self.assertEqual(len(self.servers[0].calls),1)
        self.assertIn(a.goal,self.servers[0].calls[0][2])
        direct_state=self.h.snapshot()
        self.wake('改成按步骤安排周末阅读')
        b,team=self.terminal(2)
        self.assertEqual((b.task_id,b.revision,b.goal),(a.task_id,2,'改成按步骤安排周末阅读'))
        self.assertEqual(b.original_goal,a.goal)
        self.assertEqual((len(team['children']),len(team['teamTasks'])),(1,1))
        self.assertEqual(team['children'][0]['state'],'settled')
        self.assertEqual((team['teamTasks'][0]['status'],team['teamTasks'][0]['ownerId'],team['teamTasks'][0]['teamTaskRevision']),
                         ('completed','child-1',3))
        self.assertIn('root_review',[e['stage'] for e in team['events']])
        self.assertEqual(team['events'][-1]['stage'],'root_complete')
        team_state=self.h.snapshot()
        self.assertIn(b.goal,self.servers[1].calls[0][2])
        self.assertIn(a.goal,self.servers[1].calls[0][2])
        self.assertEqual(self.access.report()['reservedStreams'],20)
        self.assertEqual(self.access.report()['received'],sum(len(s.calls) for s in self.servers))
        self.assertLessEqual(self.access.report()['received'],20)
        self.assertFalse(self.h.command(dict(kind='dsh_stop',taskId=a.task_id,revision=1)))
        report=self.access.report()
        self.wake('第三个完整目标不在该批')
        self.wait(lambda:self.session.view()['teamRejectedTurns']==1 and not self.session.view()['awake'])
        self.assertEqual(self.access.report(),report)
        self.assertIs(self.h._dsh_task,b)
        self.assertEqual(self.h.snapshot()['dshTeamTurn'],team)
        self.assertEqual(self.h.snapshot()['replySource'],'dsh_text_reply')
        persisted=task_history.list_recent(self.app,None)
        rows=persisted['records']
        self.assertEqual(persisted['_epoch'],self.old_history['_epoch'])
        self.assertEqual(rows[2:],self.old_history['records'])  # strict old source/facts byte-for-field unchanged
        self.assertEqual([(r['taskId'],r['revision'],r['status'],r['teamSource']) for r in rows[:2]],
                         [(b.task_id,2,'reply','dsh_voice_team_fixture'),(a.task_id,1,'reply','dsh_voice_team_fixture')])
        self.assertEqual([r['team'] for r in rows[:2]],[team,direct])
        self.assertEqual(self.h.snapshot()['dshTaskHistory']['records'],rows)
        self.assertEqual([s.errors for s in self.servers],[0,0])
        # Feed actual SDK/Host/SQLite snapshots directly to original shipped
        # pet scripts using its existing synthetic DOM projection harness.
        replay=Path(__file__).resolve().parents[1]/'pet/tests/replay_native_voice_team_host.cjs'
        run=subprocess.run(['node',str(replay)],input=json.dumps([direct_state,team_state],ensure_ascii=False),
                           text=True,capture_output=True,timeout=15)
        self.assertEqual(run.returncode,0,run.stdout+run.stderr)
        proof=json.loads(run.stdout)
        self.assertEqual(proof,dict(actualSnapshotReplay=True,visiblePeak=3,historyRows=3,domCommands=0))
        print('FAKE_TEAM_HOST_DIRECT_AND_TEAM actual local model POSTs:',[len(s.calls) for s in self.servers],proof,flush=True)
        self.close()
        self.assertEqual(task_history.list_recent(self.app,None),persisted)
        reopened=Assistant(self.path)
        self.assertEqual(task_history.list_recent(reopened,None),persisted)
        self.assertIsNone(delegation.latest(reopened,None))

    def test_first_voice_turn_cannot_replace_already_independent_profile_owner(self):
        self.fixture(('direct','team'))
        # Another trusted in-process owner starts a foreground delegation in
        # this same actual profile. It is not an external model request.
        peer=Assistant(self.path)
        task=delegation.start(peer,None,'independent fictional text delegation',source='text')
        self.addCleanup(peer._dsh_live_creator.close)
        self.wake('另一个语音目标不能接替该所有者')
        self.wait(lambda:self.session.view()['status']=='unconfirmed')
        self.assertIsNone(self.h._dsh_task)
        self.assertTrue(delegation.current(peer,task))
        self.assertEqual(self.access.report()['received'],0)
        self.close()
        self.assertTrue(delegation.current(peer,task))
