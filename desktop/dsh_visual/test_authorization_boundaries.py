"""Existing entry points only. Synthetic targets, private pipes and temporary profiles."""
from contextlib import closing, nullcontext, redirect_stderr, redirect_stdout
from dataclasses import replace
import io
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

from desktop.assistant import delegation
from desktop.assistant.dsh import DshGateway
from desktop.dsh_visual import VisualModel, __main__ as cli
from desktop.dsh_visual import test_owner_lifetime as lifetime


# This child records only counts, never image data, goals, key values or IDs.
PIPE = """
import json,sys
from pathlib import Path
counts=Path(sys.argv[1])
for line in sys.stdin:
    req=json.loads(line)
    n=counts.read_text().count('image') if counts.exists() else 0
    with counts.open('a') as f:f.write(('image' if 'png' in req else 'text')+'\\n')
    answer=dict(action='key',key='Tab') if n==0 else dict(action='done')
    reply=dict(id=req['id'],kind='suggestion',text=json.dumps(dict(evidence='fiction',expected='review',**answer)))
    reply.update({k:req[k] for k in ('taskId','revision') if k in req})
    print(json.dumps(reply),flush=True)
"""


class VisualIngress(unittest.TestCase):
    def setUp(self):
        self.run_case=lifetime.OwnerLifetime()
        self.run_case.setUp();self.addCleanup(self.run_case.doCleanups)
        self.fx=self.run_case.fx
        self.root=self.fx.app.path.parent
        self.counts=self.root/'synthetic-count'
        self.children=[]
        def spawn(_):
            child=subprocess.Popen([sys.executable,'-u','-c',PIPE,str(self.counts)],
                                   stdin=subprocess.PIPE,stdout=subprocess.PIPE)
            self.children.append(child)
            return child
        self.start=self.enterContext(patch.object(DshGateway,'_start',new=spawn))
        def reap():
            for child in self.children:
                try:child.wait(timeout=3)
                except subprocess.TimeoutExpired:child.kill();child.wait(timeout=2)
        self.addCleanup(reap)

    def launch(self, *, link=True, profile=True, input=True, project='项目甲', answer=None):
        sink=io.StringIO()
        flags=['--upload-screen-to-files','--steps','3']
        if profile:flags+=['--progress-profile',str(self.root)]
        if link:flags+=['--delegation-project',project]
        if input:flags+=['--allow-input']
        answer=answer or ('确认此修订' if link else 'synthetic standalone')
        with (patch.dict(cli.os.environ,{'DEEPSEEK_API_KEY':'synthetic-fixture'}),
              patch.object(cli,'lease',return_value=nullcontext()),patch.object(cli,'open_screen',self.fx.open),
              patch.object(cli.time,'sleep',return_value=None),patch('desktop.control.cli.review',self.fx.open_review),
              patch('builtins.input',return_value=answer),redirect_stdout(sink),redirect_stderr(sink)):
            return cli.main(flags)

    def writes(self):
        return self.counts.read_text().splitlines() if self.counts.exists() else []

    def test_valid_linked_writes_only_two_reviewed_images_and_one_fake_action(self):
        self.assertEqual(self.launch(),0)
        self.assertEqual(self.writes(),['image','image'])
        self.fx.io.send.assert_called_once()

    def test_change_while_owner_responds_does_not_write_old_frame_or_touch_device(self):
        # Use the real linked CLI and private write(), not a mocked model
        # decision. Every target query must stay on the screen-owning thread.
        original=delegation.responsive
        access=[]
        current=self.fx.screen.review_target_is_current
        def inspected(frame):
            access.append(threading.get_ident())
            return current(frame)
        def answer(app,task):
            ok=original(app,task)
            if ok and threading.current_thread().name=='xk-visual-request':
                self.fx.io.surface.return_value=replace(self.fx.io.surface.return_value,owner=88)
            return ok
        with (patch.object(delegation,'responsive',side_effect=answer),
              patch.object(self.fx.screen,'review_target_is_current',side_effect=inspected)):
            self.launch()  # A locally stopped CLI may exit normally, not a goal-success receipt.
        self.assertNotEqual(self.fx.outcome(),'user_verified')
        self.assertEqual(set(access),{threading.get_ident()})
        self.assertEqual(self.writes(),[])
        self.fx.io.send.assert_not_called()

    def test_slow_screen_sample_cannot_extend_same_owner_approval(self):
        active=threading.Event()
        original=delegation.responsive
        def owner(app,task):
            ok=original(app,task)
            if threading.current_thread().name=='xk-visual-request':active.set()
            return ok
        observed=self.fx.screen.review_target_is_current
        def target(frame):
            if active.is_set():
                active.clear()
                threading.Event().wait(.09)  # exact target but previous owner response is old
            return observed(frame)
        with (patch.object(delegation,'responsive',side_effect=owner),
              patch.object(self.fx.screen,'review_target_is_current',side_effect=target)):
            self.launch()
        self.assertEqual(self.writes(),[]);self.fx.io.send.assert_not_called()
        self.assertNotEqual(self.fx.outcome(),'user_verified')

    def test_stopped_screen_owner_cannot_issue_delayed_send_even_if_same_visible_name(self):
        original=delegation.responsive
        def stop_on_admission(app,task):
            ok=original(app,task)
            if ok and threading.current_thread().name=='xk-visual-request':self.run_case.kill()
            return ok
        with patch.object(delegation,'responsive',side_effect=stop_on_admission):
            self.assertNotEqual(self.launch(),0)
        self.assertEqual(self.writes(),[]);self.fx.io.send.assert_not_called()

    def test_missing_consent_or_wrong_project_opens_no_target_or_worker(self):
        self.assertEqual(self.launch(answer='拒绝'),0)
        self.assertNotEqual(self.launch(project='其他'),0)
        self.assertEqual(self.children,[])
        self.fx.open.assert_not_called()
        self.assertEqual(self.writes(),[])

    def test_linked_preview_cannot_become_input_when_review_callback_accepts(self):
        self.launch(input=False)
        self.assertEqual(self.writes(),['image'])
        self.fx.io.send.assert_not_called()

    def test_unlinked_no_profile_does_not_borrow_host_or_write_receipts(self):
        self.run_case.kill()
        self.launch(link=False,profile=False,input=False)
        self.assertEqual(self.writes(),['image'])
        self.fx.io.send.assert_not_called()
        with closing(sqlite3.connect(self.fx.app.path)) as db:
            self.assertFalse(db.execute("SELECT 1 FROM sqlite_master WHERE name='visual_input_receipt'").fetchone())

    def test_unlinked_opt_in_keeps_its_own_scope_not_a_host_task(self):
        self.run_case.kill()
        self.assertEqual(self.launch(link=False,profile=True),0)
        self.assertEqual(self.writes(),['image','image'])
        with closing(sqlite3.connect(self.fx.app.path)) as db:
            self.assertEqual(db.execute('SELECT task_id,state FROM visual_input_receipt').fetchall(),[(None,'submitted')])

    def test_lost_frame_clock_or_missing_screen_owner_cannot_submit_scoped_image(self):
        frame=self.fx.screen.capture()
        model=VisualModel('fixture',lambda:False,task=self.run_case.target,
                          owner_check=lambda:delegation.responsive(self.fx.app,self.run_case.target))
        self.addCleanup(model.reset)
        for bad in (replace(frame,captured=time.monotonic()-31),replace(frame,captured=time.monotonic()+10),
                    replace(frame,clock_domain='foreign')):
            with self.subTest(clock=bad.clock_domain),self.assertRaises(ValueError):
                model(self.run_case.target.goal,bad,())
        self.assertEqual(self.children,[])
        with self.assertRaises(RuntimeError):model(self.run_case.target.goal,frame,())
        self.assertEqual(self.writes(),[])

    def test_late_evidence_cannot_be_reused_for_second_write(self):
        check=cli._FrameSendCheck()
        check.granted=True;check.asked=True;check.deadline=time.monotonic()-.001
        self.assertFalse(check.current());self.assertFalse(check.ask())


class WorkerAdmission(unittest.TestCase):
    def test_predecessor_exit_observed_immediately_also_rechecks_spawn_permission(self):
        g=DshGateway('offline-fixture')
        old=Mock(); retired=threading.Event()
        def exited():
            retired.set()     # boundary: the old child is already known gone
            return 0
        old.poll.side_effect=exited
        g._draining[old]=threading.Event()
        g._start=Mock(side_effect=AssertionError('stale empty worker'))
        admit=Mock(side_effect=AssertionError('spent stale admission'))
        with self.assertRaises(RuntimeError):
            g.ask('owner','f'*24,'fiction',admit,task_id='a'*32,revision=1,
                  current=lambda:not retired.is_set())
        g._start.assert_not_called();admit.assert_not_called()
        self.assertIsNone(g._waiting)

    def test_exact_waiting_scope_cancellation_does_not_create_a_worker(self):
        for mode in ('scope','global','expired'):
            with self.subTest(mode=mode):
                g=DshGateway('fixture');g._start=Mock(side_effect=AssertionError('unexpected worker'))
                waiting=threading.Event();settled=threading.Event();end=threading.Event()
                original=Mock();original.poll.side_effect=lambda:0 if settled.is_set() else None
                class Wait:
                    def wait(self,timeout):waiting.set();return settled.wait(timeout)
                g._draining={original:Wait()}
                calls=[];valid=[True]
                def go():
                    try:g.ask('test','1','fiction',lambda:calls.append('admitted') or True,
                              task_id='a'*32,revision=1,current=lambda:valid[0])
                    except RuntimeError:calls.append('stopped')
                    finally:end.set()
                t=threading.Thread(target=go);t.start()
                try:
                    self.assertTrue(waiting.wait(2))
                    if mode=='scope':g.reset_task('a'*32,1)
                    elif mode=='global':g.reset()
                    else:valid[0]=False
                finally:settled.set();t.join(3)
                self.assertTrue(end.is_set());self.assertEqual(calls,['stopped']);g._start.assert_not_called()

    @unittest.skipUnless(shutil.which('node'),'requires Node')
    def test_empty_or_incomplete_private_bridge_never_imports_or_starts_sdk(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            shutil.copyfile(Path(__file__).resolve().parents[2]/'packages/xk-agent/pet.ts',root/'pet.ts')
            (root/'package.json').write_text('{"type":"module"}')
            (root/'agent.ts').write_text("import {writeFileSync} from 'node:fs';writeFileSync('imported','1');export async function withSession(){writeFileSync('started','1')} export class DshTurnFailure extends Error {}")
            for payload in (b'',b'{}\n'):
                p=subprocess.run([shutil.which('node'),str(root/'pet.ts')],cwd=root,input=payload,
                                 capture_output=True,timeout=4)
                self.assertFalse((root/'imported').exists());self.assertFalse((root/'started').exists())
                self.assertEqual(p.stdout,b'')

    def test_non_boolean_admission_never_writes_private_pipe(self):
        class Pipe:
            def __init__(self):self.stdin=Mock();self.stdout=Mock()
            def wait(self,timeout):return 0
            def poll(self):return None
        for fake in ('yes',1,object()):
            child=Pipe();g=DshGateway('fixture');g._start=lambda:child
            with self.assertRaises(RuntimeError):g.ask('owner','id','fiction',lambda:fake)
            child.stdin.write.assert_not_called()

class HostIngress(unittest.TestCase):
    def setUp(self):
        from desktop.test_dsh_delegation_host import UnifiedHostTests
        self.h=UnifiedHostTests();self.h.setUp();self.addCleanup(self.h.doCleanups)
        self.addCleanup(self.h.host.begin_shutdown)

    def test_scoped_envelope_cannot_be_reinterpreted_as_free_text(self):
        self.assertFalse(self.h.host.command(dict(kind='text',text='DSH 新任务 合成',taskId='a'*32,revision=1)))
        self.assertEqual(self.h.gateway.calls,[])
        self.assertIsNone(delegation.latest(self.h.profile,'合成'))
        self.assertFalse(self.h.host.command(dict(kind='text',text='清空计算队列',voiceDraftId='unclaimed')))

    def test_stale_old_revision_cannot_close_current_owner(self):
        old=self.h.submitted()
        task=delegation.latest(self.h.profile,'合成')
        from desktop.voice.test_controller import wait
        wait(lambda:self.h.host.phase=='done')
        self.assertTrue(self.h.host.command(dict(kind='dsh_revise',text='合成新目标',**old)))
        wait(lambda:self.h.host.phase=='done')
        fresh=delegation.latest(self.h.profile,'合成')
        self.assertFalse(delegation.revoke(self.h.profile,task))
        self.assertTrue(delegation.responsive(self.h.profile,fresh))
        self.assertEqual((fresh.task_id,fresh.revision),(task.task_id,task.revision+1))

    def test_reply_withdrawal_and_project_switch_retire_local_witness_even_if_shared_write_fails(self):
        from desktop.voice.test_controller import wait
        for mode in ('reply','project'):
            with self.subTest(mode=mode):
                self.h.gateway.hold(mode)
                self.h.submitted(mode)
                task=delegation.latest(self.h.profile,'合成')
                try:
                    with patch('desktop.assistant.delegation._latch',side_effect=OSError('temp fixture')):
                        if mode=='reply':
                            rid=self.h.gateway.calls[-1][-1]
                            self.h.host.command(dict(kind='stop',localReplyId=rid))
                        else:self.h.host.dsh_project='另一项'
                    self.assertFalse(delegation.current(self.h.profile,task))
                    self.assertFalse(delegation.responsive(self.h.profile,task))
                finally:self.h.gateway.release[mode].set()
                wait(lambda:self.h.host.phase not in ('thinking','stopping'))
                if mode=='reply':
                    self.h.host.command(dict(kind='text',text='结束 DSH 会话'))

    def test_actual_http_text_read_and_stale_control_do_not_dispatch_to_successor(self):
        from http.client import HTTPConnection
        from desktop.host import make_server
        from desktop.voice.test_controller import wait
        with make_server(self.h.host) as srv:
            t=threading.Thread(target=srv.serve_forever,kwargs={'poll_interval':.01},daemon=True);t.start()
            try:
                def post(body):
                    with closing(HTTPConnection('127.0.0.1',srv.server_port,timeout=2)) as c:
                        c.request('POST','/api/command',json.dumps(body),{
                            'X-Xukong-Key':srv.token,'Origin':srv.origin,'Content-Type':'application/json'})
                        response=c.getresponse();response.read();return response.status
                self.assertEqual(post(dict(kind='text',text='DSH 虚构初始目标')),200)
                wait(lambda:self.h.host.phase=='done')
                old=delegation.latest(self.h.profile,'合成')
                self.assertEqual(post(dict(kind='dsh_revise',taskId=old.task_id,revision=old.revision,text='虚构修订')),200)
                wait(lambda:self.h.host.phase=='done')
                self.assertEqual(post(dict(kind='dsh_stop',taskId=old.task_id,revision=old.revision)),409)
                self.assertEqual(post(dict(kind='text',text='查看看屏进度')),200)
                wait(lambda:self.h.host.phase=='done')
                self.assertEqual(len(self.h.gateway.calls),2)
                fresh=delegation.latest(self.h.profile,'合成')
                self.assertTrue(delegation.responsive(self.h.profile,fresh))
            finally:srv.shutdown();t.join(2)

if __name__=='__main__':unittest.main()
