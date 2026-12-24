"""Independent original continuous voice request seam: actual locked SDK.

Trusted synthetic ordered PCM marks/wake, owned localhost model choices,
never physical user audio, ASR/KWS inference, real API, display or controller.
"""
import http.client
import json
from pathlib import Path
from threading import Thread
import shutil
import subprocess
import sys
import time

from desktop.assistant import delegation,task_history
from desktop.assistant.test_dsh import SDK
from desktop.host import make_server
from desktop.qa import test_native_voice_scope_request_host as fixture

FIRST='替虚构任务理解本机公开界面'
SECOND='改成安排虚构工具演练步骤'


class IndependentOriginalVoiceScopeRequest(fixture.ContinuousVoiceScopeRequest):

    def test_held_tool_voice_revision_and_unapproved_original_projection(self):
        self.assertTrue(SDK.is_dir() and shutil.which('node'),'official lock SDK unavailable')
        self.fixture(('hold_observe','operate'))
        from desktop.dsh_visual.pet_scope import Platform
        from unittest.mock import patch
        with patch.object(Platform,'open',side_effect=AssertionError('no native device')) as device, \
             patch('desktop.dsh_visual.__main__.open_screen',side_effect=AssertionError('no screen')) as screen:
            source=self.source
            capture_rev=self.session.capture_view()['captureRevision']
            self.wake(FIRST)
            old,new=self.servers
            self.assertTrue(old.held.wait(12),'real SDK observe tool did not reach held final model step')
            a=self.h._dsh_task;old_process=self.g._process;old_turn=self.session._turn
            sa=self.h.snapshot()
            self.assertEqual((a.source,a.goal,a.revision),('voice',FIRST,1))
            self.assertEqual((sa['dshTextTurn']['taskId'],sa['dshTextTurn']['revision'],
                sa['dshTextTurn']['turn'],sa['dshTextTurn']['status']),(a.task_id,1,1,'waiting'))
            self.assertNotIn('dshScopeRequest',sa);self.assertNotIn('dshPreview',sa)
            self.assertIsNone(self.h._pet_preview.attempt)
            self.assertIsNone(self.h._pet_preview._platform)
            self.assertEqual(self.access.report(),dict(boundTurns=1,reservedStreams=2,received=2))
            time.sleep(1.05)  # old modeled result still in flight, not idle attention
            self.assertTrue(self.session.view()['awake'])
            n,start,onset,end=self.marks()
            self.assertTrue(self.session.on_onset(source,n,onset))
            self.assertTrue(old_turn.veto.is_set())
            self.assertFalse(self.session.on_final(source,n-1,start,end,'旧迟到语段'))
            self.wait(lambda:self.h._dsh_paused and self.g.natural_shutdown_confirmed())
            self.assertIsInstance(old_process.returncode,int)
            self.assertEqual(len(new.calls),0)  # onset itself grants/sends nothing
            self.assertNotIn('dshScopeRequest',self.h.snapshot())
            self.assertTrue(self.session.on_final(source,n,start,end,SECOND))
            self.wait(lambda:self.session.view()['naturalReplies']==1 and not self.session.view()['awake']
                and self.h.snapshot().get('replySource')=='dsh_text_reply')
            b=self.h._dsh_task;sb=self.h.snapshot()
            self.assertEqual((b.task_id,b.revision,b.source,b.original_goal,b.goal),(a.task_id,2,'voice',FIRST,SECOND))
            self.assertFalse(delegation.current(self.app,a));self.assertTrue(delegation.current(self.app,b))
            self.assertEqual((sb['dshTextTurn']['taskId'],sb['dshTextTurn']['revision'],
                sb['dshTextTurn']['turn'],sb['dshTextTurn']['status']),(b.task_id,2,2,'reply'))
            self.assertEqual(sb['dshScopeRequest'],dict(taskId=b.task_id,revision=2,turn=2,
                need='operate',status='requested_not_authorized'))
            self.assertIn('尚未授权、读屏或执行',sb['detail'])
            self.assertNotIn('dshPreview',sb);self.assertFalse(sb['receiptCurrent'])
            self.assertIsNone(self.h._pet_preview.attempt);self.assertIsNone(self.h.task)
            self.assertIsNone(self.h._pet_preview._platform)
            self.assertFalse(self.h._pet_preview.enabled)
            old.release.set();time.sleep(.12)
            self.assertFalse(self.h.command(dict(kind='dsh_stop',taskId=a.task_id,revision=1)))
            self.assertEqual(self.h.snapshot()['dshScopeRequest'],sb['dshScopeRequest'])
            self.assertEqual(json.loads(new.calls[0][2].split('\n',1)[1]),
                {'原始目标（仅供理解，不再执行）':FIRST,'当前有效目标':SECOND})
            report=self.access.report().copy()
            self.assertEqual(report,dict(boundTurns=2,reservedStreams=4,received=4))
            self.assertEqual([[(m,n) for m,n,_ in s.calls] for s in self.servers],
                [[('hold_observe',1),('hold_observe',2)],[('operate',1),('operate',2)]])
            # Original private HTTP cannot bypass the voice-only route.
            web=self.enterContext(make_server(self.h))
            t=Thread(target=web.serve_forever,args=(.02,),daemon=True);t.start()
            self.addCleanup(t.join,2);self.addCleanup(web.shutdown)
            for kind in ('dsh_preview_prepare','dsh_scope_prepare'):
                c=http.client.HTTPConnection('127.0.0.1',web.server_port,timeout=3)
                try:
                    c.request('POST','/api/command',json.dumps(dict(kind=kind,taskId=b.task_id,revision=2)),
                        {'Content-Type':'application/json','Origin':web.origin,'X-Xukong-Key':web.token})
                    r=c.getresponse();r.read();self.assertEqual(r.status,409)
                finally:c.close()
            self.assertIsNone(self.h._pet_preview.attempt)
            self.assertEqual(self.access.report(),report)
            # Actual persisted observations, not synthesized proposal history.
            rows=task_history.list_recent(self.app,None)['records']
            self.assertEqual([(r['revision'],r['turn'],r['status']) for r in rows if r['taskId']==b.task_id][0],(2,2,'reply'))
            self.assertTrue(all(r['status']!='reply' for r in rows if r['taskId']==a.task_id and r['revision']==1))
            self.wake('第三个虚构目标未获此批许可')
            self.wait(lambda:self.session.view()['scopeRequestRejectedTurns']==1 and not self.session.view()['awake'])
            self.assertEqual(self.access.report(),report)
            self.assertEqual(self.h.snapshot()['dshScopeRequest'],sb['dshScopeRequest'])
            self.assertTrue(self.h.command(dict(kind='dsh_stop',taskId=b.task_id,revision=2)))
            ss=self.h.snapshot()
            self.assertNotIn('dshScopeRequest',ss);self.assertNotIn('dshPreview',ss)
            self.assertTrue(self.session.view()['listening'])
            self.assertFalse(self.session.view()['awake'])
            self.assertFalse(self.session.view()['controlAuthorized'])
            self.assertIs(self.session._source,source)
            self.assertEqual(self.session.capture_view()['captureRevision'],capture_rev)
            self.assertEqual((self.started,self.closed),(1,0))
            self.wake('停止后仍能待命再唤醒，批次不会重开')
            self.wait(lambda:self.session.view()['scopeRequestRejectedTurns']==2 and not self.session.view()['awake'])
            self.assertEqual(self.access.report(),report)
            self.assertEqual([s.errors for s in self.servers],[0,0])
            self.assertEqual([s.denied for s in self.servers],[0,0])
            self.assertTrue(self.g.natural_shutdown_confirmed())
            self.close()
            device.assert_not_called();screen.assert_not_called()
            self.assertNotIn('sounddevice',sys.modules)
            replay=Path(__file__).resolve().parents[1]/'pet/tests/replay_native_voice_scope_request_independent.cjs'
            rr=subprocess.run(['node',str(replay)],input=json.dumps([sa,sb,ss],ensure_ascii=False),
                capture_output=True,text=True,timeout=15)
            # Only aggregate fictional proof, no private tokens or state dumps.
            self.assertEqual(rr.returncode,0,rr.stderr)
            evidence=json.loads(rr.stdout)
            self.assertEqual(evidence['commands'],0)
            self.assertLessEqual(evidence['peak'],3)
            print('VOICE_SCOPE_INDEPENDENT:',[len(s.calls) for s in self.servers],report,evidence,flush=True)
