"""Real Host/CLI/process lifetimes. Synthetic goals, model and foreground device only."""
from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest

from desktop.assistant import delegation, host_life, visual_progress
from desktop.assistant.session import Assistant
from desktop.dsh_visual import test_delegation as fixtures

OWNER = """
from desktop.assistant.session import Assistant
from desktop.host import Host
from pathlib import Path
import os,sys,time
class Gateway:
    def ask(self,owner,request_id,goal,admit,**scope):
        assert admit()
        return '虚构的建议'
    def reset(self): pass
h=Host(Assistant(Path(sys.argv[1])/'state.sqlite3'),dsh=Gateway(),dsh_project_name='项目甲')
assert h.command(dict(kind='text',text='DSH 虚构的确认目标'))
end=time.monotonic()+4
while h.snapshot()['phase']=='thinking' and time.monotonic()<end: time.sleep(.01)
assert h.snapshot()['phase']=='done'
print('ready',flush=True)
for line in sys.stdin:
    if line.strip()=='lock':
        with h.lock:
            print('locked',flush=True)
            assert sys.stdin.readline().strip()=='unlock'
        print('unlocked',flush=True)
    elif line.strip()=='close':
        h.begin_shutdown();print('closed',flush=True);break
    elif line.strip()=='failed-stop':
        from unittest.mock import patch
        task=h._dsh_task
        with patch('desktop.assistant.delegation._latch',side_effect=OSError('local store unavailable')):
            assert not h.command(dict(kind='dsh_stop',taskId=task.task_id,revision=task.revision))
        print('stop-unconfirmed',flush=True)
    elif line.strip()=='listen':
        assert h._bind_dsh_onset(lambda:True)
        print('paused',flush=True)
    elif line.strip()=='correct':
        task=h._dsh_task
        assert h.command(dict(kind='dsh_revise',taskId=task.task_id,revision=task.revision,text='新的虚构修订'))
        print('corrected',flush=True)
    elif line.strip()=='new':
        assert h.command(dict(kind='text',text='DSH 新任务 新的虚构目标'))
        print('new',flush=True)
os._exit(0)
"""


class OwnerLifetime(unittest.TestCase):
    def setUp(self):
        self.fx=fixtures.LinkedVisual()
        self.fx.setUp();self.addCleanup(self.fx.doCleanups)
        self.app=self.fx.app;self.path=self.app.path
        self.owner=self.spawn()
        self.target=delegation.latest(self.app,"项目甲")
        self.assertIsNotNone(self.target)
        self.fx.task=self.target

    def spawn(self):
        p=subprocess.Popen([sys.executable,"-B","-c",OWNER,str(self.path.parent)],
                           cwd=Path(__file__).resolve().parents[2],stdin=subprocess.PIPE,
                           stdout=subprocess.PIPE,text=True)
        def clean():
            if p.poll() is None: p.kill()
            p.wait(timeout=4)
            p.stdin.close();p.stdout.close()
        self.addCleanup(clean)
        self.assertEqual(p.stdout.readline().strip(),"ready")
        return p

    def lifecycle(self,cmd):
        self.owner.stdin.write(cmd+"\n");self.owner.stdin.flush()
        return self.owner.stdout.readline().strip()

    def kill(self):
        self.owner.kill();self.owner.wait(timeout=4)

    def scope(self):
        with closing(sqlite3.connect(self.path)) as db:
            return host_life.valid(db,self.path,self.target.task_id)

    def test_hard_death_while_reviewing_refuses_input_success_and_followup(self):
        self.fx.open_review.side_effect=lambda *_a,**_k: (self.kill() or True)
        self.assertNotEqual(self.fx.launch(),0)
        self.fx.io.send.assert_not_called()
        self.assertEqual(len(self.fx.requests),1)
        self.assertNotEqual(self.fx.outcome(),"user_verified")
        self.assertFalse(self.scope())
        self.assertFalse(delegation.current(self.app,self.target))
        self.fx.requests.clear()
        self.assertEqual(self.fx.launch(),1)
        self.assertEqual(self.fx.requests,[])

    def test_shutdown_stops_new_input_and_closes_original_hold(self):
        self.fx.open_review.side_effect=lambda *_a,**_k: self.lifecycle("close")=="closed"
        self.assertNotEqual(self.fx.launch(),0)
        self.fx.io.send.assert_not_called()
        self.assertFalse(self.scope())
        self.assertEqual(len(self.fx.requests),1)

    def test_host_dies_inside_submitted_driver_keeps_effect_and_never_verifies(self):
        self.fx.io.send.side_effect=lambda *_:self.kill()
        self.fx.launch()
        self.fx.io.send.assert_called_once()
        self.assertEqual(len(self.fx.requests),1)
        self.assertNotEqual(self.fx.outcome(),"user_verified")
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT state,goal_verified FROM visual_input_receipt WHERE task_id=?",
                                        (self.target.task_id,)).fetchall(),[("submitted",0)])
        self.assertIn("已提交本机输入系统",visual_progress.read(self.app,self.path,project="项目甲"))

    @unittest.skipUnless(hasattr(signal,"SIGSTOP"),"requires process suspension")
    def test_very_recent_pulse_cannot_authorize_post_after_quick_suspend(self):
        def approve(*_a,**_kw):
            os.kill(self.owner.pid,signal.SIGSTOP)
            self.assertTrue(self.scope())  # lock and TTL are STILL valid
            return True
        self.fx.open_review.side_effect=approve
        self.fx.launch()
        self.fx.io.send.assert_not_called()
        self.assertNotEqual(self.fx.outcome(),"user_verified")
        self.assertEqual(len(self.fx.requests),1)

    def test_live_process_with_stuck_host_command_lane_cannot_ack_new_action(self):
        def approve(*_a,**_kw):
            self.assertEqual(self.lifecycle("lock"),"locked")
            self.assertTrue(self.scope())
            return True
        self.fx.open_review.side_effect=approve
        try:self.fx.launch()
        finally:self.lifecycle("unlock")
        self.fx.io.send.assert_not_called()
        self.assertEqual(len(self.fx.requests),1)
        self.assertNotEqual(self.fx.outcome(),"user_verified")

    @unittest.skipUnless(hasattr(signal,"SIGSTOP"),"requires process suspension")
    def test_resuming_after_grace_cannot_rearm_a_missed_generation(self):
        os.kill(self.owner.pid,signal.SIGSTOP)
        time.sleep(host_life.TTL_NS/1e9+.15)
        self.assertFalse(self.scope())
        os.kill(self.owner.pid,signal.SIGCONT)
        time.sleep(host_life.PERIOD*3)
        self.assertFalse(self.scope())
        self.assertIsNone(delegation.latest(self.app,"项目甲"))
        with self.assertRaises(ValueError):delegation.revise(self.app,self.target,"迟到的更正")

    def test_new_host_and_old_schema_never_adopt_old_owner_or_delayed_confirmation(self):
        self.kill()
        other=self.spawn()
        newer=delegation.latest(self.app,"项目甲")
        self.assertIsNotNone(newer);self.assertNotEqual(newer.task_id,self.target.task_id)
        self.assertFalse(delegation.current(self.app,self.target))
        self.assertFalse(delegation.revoke(self.app,self.target))
        self.assertTrue(delegation.responsive(self.app,newer))
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("DROP TABLE dsh_host_life")
        self.assertIsNone(delegation.latest(self.app,"项目甲"))
        with self.assertRaises(ValueError):visual_progress.begin_linked(self.app,newer)

    def test_fresh_upload_and_final_success_require_the_owning_host_to_answer_now(self):
        rec,_,_=visual_progress.begin_linked(self.app,self.target)
        self.assertEqual(self.lifecycle("lock"),"locked")
        try:
            self.assertFalse(delegation.responsive(self.app,self.target))
            self.assertFalse(rec("user_verified"))
        finally:self.lifecycle("unlock")
        self.assertNotEqual(self.fx.outcome(),"user_verified")
        self.assertNotIn("当时用户对照画面核实",visual_progress.read(self.app,self.path,project="项目甲"))

    def test_repeated_attachment_and_independent_project_never_share_authority(self):
        _,retired,_=visual_progress.begin_linked(self.app,self.target)
        with self.assertRaises(ValueError):visual_progress.begin_linked(Assistant(self.path),self.target)
        self.assertIsNone(delegation.latest(self.app,"其他"))
        self.assertFalse(retired())
        self.assertTrue(self.lifecycle("new")=="new")
        self.assertTrue(retired())

    def test_locally_stopped_owner_does_not_delegate_even_if_shared_stop_failed(self):
        self.fx.open_review.side_effect=lambda *_a,**_kw: self.lifecycle('failed-stop')=='stop-unconfirmed'
        self.fx.launch()
        self.fx.io.send.assert_not_called()
        self.assertNotEqual(self.fx.outcome(),"user_verified")
        self.assertEqual(len(self.fx.requests),1)

    def test_database_revision_cannot_make_original_host_answer_for_it(self):
        # An independent app can retire an old version, never make its Host
        # believe it accepted a replacement that only exists in the DB.
        fresh=delegation.revise(self.app,self.target,'虚构的外部修订')
        self.fx.task=fresh
        self.assertNotEqual(self.fx.launch(),0)
        self.fx.io.send.assert_not_called()
        self.assertEqual(self.fx.requests,[])
        self.assertFalse(delegation.responsive(self.app,fresh))

    def test_paused_healthy_owner_survives_grace_for_an_explicit_same_task_correction(self):
        self.assertEqual(self.lifecycle('listen'),'paused')
        time.sleep(host_life.TTL_NS/1e9+.12)
        self.assertTrue(self.scope())
        self.assertFalse(delegation.responsive(self.app,self.target))
        self.assertEqual(self.lifecycle('correct'),'corrected')
        fresh=delegation.latest(self.app,'项目甲')
        self.assertEqual((fresh.task_id,fresh.revision),(self.target.task_id,self.target.revision+1))
        self.assertTrue(delegation.responsive(self.app,fresh))

    def test_two_real_cli_processes_do_not_both_claim_one_revision(self):
        # Exercise the same CLI. Only substitute unavailable display lease,
        # pixels/driver, local human and remote model (fixtures.launch).
        worker = """
import json,sys
from pathlib import Path
from types import SimpleNamespace
from desktop.dsh_visual.test_delegation import LinkedVisual
from desktop.assistant import delegation
from desktop.assistant.session import Assistant
fx=LinkedVisual();fx.setUp()
try:
    fx.app=Assistant(Path(sys.argv[1])/'state.sqlite3')
    fx.tmp=SimpleNamespace(name=sys.argv[1])
    fx.task=delegation.latest(fx.app,'项目甲')
    print('ready',flush=True)
    assert sys.stdin.readline().strip()=='go'
    rc=fx.launch()
    print(json.dumps([rc,fx.io.send.call_count,len(fx.requests)]),flush=True)
finally:
    fx.doCleanups()
"""
        children=[]
        try:
            for _ in range(2):
                children.append(subprocess.Popen([sys.executable,'-B','-c',worker,str(self.path.parent)],
                                cwd=Path(__file__).resolve().parents[2],stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE,text=True))
            for child in children:self.assertEqual(child.stdout.readline().strip(),'ready')
            for child in children:child.stdin.write('go\n');child.stdin.flush()
            results=[json.loads(child.stdout.readline()) for child in children]
            self.assertEqual(sum(r[1] for r in results),1)
            self.assertEqual(sum(r[2] for r in results),2)
            self.assertEqual(sum(r[0]==0 for r in results),1)
        finally:
            for child in children:
                if child.poll() is None:child.kill()
                child.wait(timeout=5);child.stdin.close();child.stdout.close()

    def test_original_profile_identity_bound_even_if_database_is_copied(self):
        clone=self.path.parent/'fake.sqlite3'
        shutil.copyfile(self.path,clone);clone.chmod(0o600)
        copy=Assistant(clone)
        self.assertIsNone(delegation.latest(copy,"项目甲"))
        self.assertFalse(delegation.current(copy,self.target))

    def test_human_takes_device_during_final_ack_native(self):
        from unittest.mock import patch
        actual=host_life.challenge
        def answer(*args,**kwargs):
            ok=actual(*args,**kwargs)
            if kwargs.get('final') and ok:self.fx.io.ready.return_value=False
            return ok
        with patch.object(host_life,'challenge',side_effect=answer):
            self.fx.launch()
        self.fx.io.send.assert_not_called()
        self.assertEqual(len(self.fx.requests),1)
        self.assertNotEqual(self.fx.outcome(),"user_verified")

    def test_human_takes_x11_key_or_pointer_during_final_ack(self):
        from unittest.mock import patch
        from desktop.dsh_visual.test_delegation import device
        _,revoked,fence=visual_progress.begin_linked(self.app,self.target)
        actual=host_life.challenge
        for condition in ('key','pointer'):
            with self.subTest(condition=condition):
                x=device([0]*32);x.effect_gate=fence
                def answer(*args,**kwargs):
                    ok=actual(*args,**kwargs)
                    if kwargs.get('final') and ok:
                        if condition=='key':x.db.query_keymap.return_value=[1]*32
                        else:x.root.query_pointer.return_value.mask=256
                    return ok
                with patch.object(host_life,'challenge',side_effect=answer):
                    self.assertFalse(x.apply(x.frame,{"action":"key","key":"Tab"},revoked))
                x.xtest.fake_input.assert_not_called()
                x.db.ungrab_server.assert_called_once()
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT state FROM visual_input_receipt").fetchall(),[("not_sent",)]*2)

    def test_x11_human_takes_over_after_motion_never_starts_press_or_releases_users_key(self):
        from unittest.mock import patch
        from desktop.control.loop import InputOutcomeUnknown
        from desktop.dsh_visual.test_delegation import device
        _,revoked,fence=visual_progress.begin_linked(self.app,self.target)
        x=device([0]*32);x.effect_gate=fence
        actual=host_life.challenge
        def answer(*args,**kwargs):
            ok=actual(*args,**kwargs)
            if kwargs.get('final') and ok and x.xtest.fake_input.called:
                x.db.query_keymap.return_value=[1]*32
            return ok
        with patch.object(host_life,'challenge',side_effect=answer), self.assertRaises(InputOutcomeUnknown):
            x.apply(x.frame,{"action":"click","x":3,"y":4},revoked)
        x.xtest.fake_input.assert_called_once_with(x.db,x.X.MotionNotify,x=3,y=4)
        x.db.ungrab_server.assert_called_once();x.db.sync.assert_called_once()
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT state FROM visual_input_receipt").fetchall(),[("unknown",)])

    @unittest.skipUnless(hasattr(signal,"SIGSTOP"),"requires process suspension")
    def test_owner_freezes_inside_last_native_ready_before_dispatch_cannot_post(self):
        def ready(*_):
            if self.fx.io.ready.call_count == 2:
                os.kill(self.owner.pid,signal.SIGSTOP)
            return True
        self.fx.io.ready.side_effect=ready
        self.fx.launch()
        self.fx.io.send.assert_not_called()
        self.assertEqual(len(self.fx.requests),1)
        self.assertNotEqual(self.fx.outcome(),"user_verified")

    @unittest.skipUnless(hasattr(signal,"SIGSTOP"),"requires process suspension")
    def test_owner_freezes_during_x11_final_keymap_before_first_event(self):
        from desktop.dsh_visual.test_delegation import device
        _,revoked,fence=visual_progress.begin_linked(self.app,self.target)
        x=device([0]*32);x.effect_gate=fence
        def keys():
            os.kill(self.owner.pid,signal.SIGSTOP)
            return [0]*32
        x.db.query_keymap.side_effect=keys
        self.assertFalse(x.apply(x.frame,{"action":"key","key":"Tab"},revoked))
        x.xtest.fake_input.assert_not_called()
        x.db.ungrab_server.assert_called_once();x.db.sync.assert_called_once()
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT state FROM visual_input_receipt").fetchall(),[("not_sent",)])

    def test_expired_final_owner_response_during_native_ready_blocks_post(self):
        def slow(*_):
            if self.fx.io.ready.call_count==2:
                # The owner is healthy, but this particular approval is old.
                import threading
                threading.Event().wait(.27)
            return True
        self.fx.io.ready.side_effect=slow
        self.fx.launch()
        self.fx.io.send.assert_not_called()
        self.assertNotEqual(self.fx.outcome(),"user_verified")


class BridgeLifetime(unittest.TestCase):
    def test_successor_waits_for_observed_direct_exit_not_close_signal(self):
        import json
        from desktop.assistant.dsh import DshGateway
        worker="""import sys,json,time
req=json.loads(sys.stdin.readline())
print(json.dumps({'id':req['id'],'kind':'suggestion','text':'fixture',
                  'taskId':req['taskId'],'revision':req['revision']}),flush=True)
time.sleep(20)
"""
        processes=[]
        def spawn():
            # reset sending EOF isn't enough; the fake first worker ignores it.
            if processes:self.assertIsInstance(processes[-1].poll(),int)
            p=subprocess.Popen([sys.executable,"-u","-c",worker],
                               stdin=subprocess.PIPE,stdout=subprocess.PIPE)
            processes.append(p);return p
        gateway=DshGateway("fictional")
        gateway._start=spawn
        self.addCleanup(gateway.reset)
        goal="a"*32
        for rev in (1,2):
            self.assertEqual(gateway.ask("local",str(rev),"fictional",lambda:True,
                             task_id=goal,revision=rev,current=lambda:True),"fixture")
        self.assertEqual(len(processes),2)
        gateway.reset()
        processes[-1].wait(timeout=3)

    def test_unobserved_worker_exit_cannot_spawn_successor(self):
        from unittest.mock import Mock
        from desktop.assistant.dsh import DshGateway
        p=Mock();p.wait.side_effect=subprocess.TimeoutExpired('fictional',1)
        p.kill.side_effect=PermissionError();p.poll.return_value=None
        g=DshGateway("fictional");g._process=p;g._start=Mock(side_effect=AssertionError("new worker"))
        g.reset()
        with self.assertRaises(RuntimeError):
            g.ask("local","r","fictional",lambda:True,task_id="a"*32,revision=1,current=lambda:True)
        g._start.assert_not_called()

    @unittest.skipUnless(shutil.which("node") and os.name=="posix","requires Node and POSIX pipe inheritance")
    def test_owner_process_eof_aborts_and_reaps_direct_node_even_if_sdk_cleanup_hangs(self):
        self._node_eof("return await new Promise(()=>{})")

    @unittest.skipUnless(shutil.which("node") and os.name=="posix","requires Node and POSIX pipe inheritance")
    def test_owner_process_eof_bounds_cleanup_even_after_sdk_returns_with_open_handle(self):
        self._node_eof("return await new Promise(resolve=>options.signal.addEventListener('abort',resolve,{once:true}))")

    def _node_eof(self, response):
        # Test owns Node so it can observe true wait/reap; a distinct owner
        # process is the sole writer of Node's stdin. No socket or API calls.
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)
            shutil.copyfile(Path(__file__).resolve().parents[2]/"packages/xk-agent/pet.ts",path/"pet.ts")
            (path/"package.json").write_text('{"type":"module"}')
            (path/"agent.ts").write_text("""
import {writeFileSync} from 'node:fs'
export class DshTurnFailure extends Error {}
export async function withSession(options, run) {
  setInterval(()=>{},300)  // intentionally retained even if the SDK returns
  await run(async()=>{writeFileSync('accepted','1'); RESPONSE})
}
""".replace('RESPONSE',response))
            r,w=os.pipe()
            p=subprocess.Popen([shutil.which("node"),str(path/"pet.ts")],cwd=path,stdin=r,
                               stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            os.close(r)
            owner=subprocess.Popen([sys.executable,"-u","-c",
                "import os,sys,time;os.write(int(sys.argv[1]),"+repr(b'{"id":"aaaaaaaaaaaaaaaaaaaaaaaa","goal":"fictional"}\n')+");time.sleep(20)",str(w)],
                pass_fds=(w,))
            os.close(w)
            try:
                end=time.monotonic()+3
                while not (path/"accepted").exists() and time.monotonic()<end:time.sleep(.02)
                self.assertTrue((path/"accepted").exists())
                owner.kill();owner.wait(timeout=3)
                out,err=p.communicate(timeout=4)
                self.assertIsInstance(p.returncode,int)
                self.assertEqual(out,b"")
            finally:
                for process in (owner,p):
                    if process.poll() is None:process.kill()
                    process.wait(timeout=3)
