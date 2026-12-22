"""No device or provider: actual linked CLI, SQLite, native adapter, abrupt process exit."""
from contextlib import closing, nullcontext
from pathlib import Path
import sqlite3
import subprocess
import sys
import unittest
from desktop.assistant import delegation, visual_progress
from desktop.assistant.session import Assistant
from desktop.dsh_visual import test_delegation as fixtures
from desktop.control.test_keyboard_busy import device

# A fresh Python executable actually dies inside the fake device or in a
# post-submission capture. No finally/EXIT hooks/SQLite writer commit survive.
CRASH = """
import os, sys
from pathlib import Path
from types import SimpleNamespace
from desktop.assistant import delegation
from desktop.assistant.session import Assistant
from desktop.dsh_visual.test_delegation import LinkedVisual
root, cut = Path(sys.argv[1]), sys.argv[2]
case = LinkedVisual(); case.setUp()
case.tmp = SimpleNamespace(name=str(root)); case.app = Assistant(root/'state.sqlite3')
case.task = delegation.latest(case.app,'项目甲')
def post(*_):
    with (root/'fictional-device-count').open('ab',buffering=0) as fp:
        fp.write(b'1'); os.fsync(fp.fileno())
    if cut=='post': os._exit(73)
case.io.send.side_effect=post
grab=case.io.grab.side_effect
def capture(*args):
    if cut=='readback' and case.io.send.called: os._exit(74)
    return grab(*args)
case.io.grab.side_effect=capture
case.launch(); sys.exit(6)
"""


class DurableReceipts(unittest.TestCase):
    def setUp(self):
        self.fx = fixtures.LinkedVisual()
        self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)
        self.app, self.task = self.fx.app, self.fx.task
        self.path = self.app.path

    def read(self, p="项目甲"):
        return visual_progress.read(self.app, self.path, project=p)

    def query_db(self, sql, args=()):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute(sql, args).fetchall()

    def crash(self, cut):
        return subprocess.run([sys.executable,"-B","-c",CRASH,str(self.path.parent),cut],
                              cwd=Path(__file__).resolve().parents[2],timeout=20).returncode

    def test_exit_in_driver_then_reopen_read_and_veto_same_or_revised_task(self):
        self.assertEqual(self.crash("post"),73)
        self.app = Assistant(self.path)
        self.assertIn("可能已投递",self.read())
        self.assertNotIn("未执行当前提议",self.read())
        self.assertNotIn(self.task.task_id[:8],self.read("项目乙"))
        self.assertEqual(self.fx.launch(),1)
        self.fx.io.grab.assert_not_called()
        self.fx.io.send.assert_not_called()
        self.assertEqual(self.fx.requests,[])
        self.fx.task = self.fx.revise()
        self.assertEqual(self.fx.launch(),1)
        self.fx.io.send.assert_not_called()
        self.assertEqual(self.fx.outcome(),"pending_previous_input")
        self.assertIn("修订 1",self.read())
        self.assertNotIn("当时用户另行核实",self.read())
        self.assertEqual((self.path.parent/'fictional-device-count').read_bytes(),b'1')

    def test_exit_before_fresh_frame_retains_submission_not_verification(self):
        self.assertEqual(self.crash("readback"),74)
        self.assertEqual(self.query_db("SELECT step,state,goal_verified FROM visual_input_receipt"),
                         [(1,"submitted",0)])
        self.assertIn("已提交本机输入系统",self.read())
        self.assertNotIn("当时用户另行核实",self.read())

    def test_complete_flow_keeps_human_goal_distinct_from_input_result(self):
        self.assertEqual(self.fx.launch(),0)
        self.assertEqual(self.query_db("SELECT step,state,goal_verified FROM visual_input_receipt"),
                         [(1,"submitted",1)])
        self.assertIn("不等于逐笔效果已证实",self.read())
        self.assertEqual(self.query_db("SELECT COUNT(*) FROM visual_input_hold"),[(0,)])
        data = str(self.query_db("SELECT * FROM visual_input_receipt"))
        for private in ("Tab","fictional","合成界面",self.task.goal):
            self.assertNotIn(private,data)

    def test_late_receipt_belongs_to_old_run_not_successor_and_consumed_once(self):
        record,revoked,fence=visual_progress.begin_linked(self.app,self.task)
        finish=fence.reserve()
        self.fx.task=self.fx.revise()
        newer,*_=visual_progress.begin_linked(self.app,self.fx.task)
        finish("submitted")
        with self.assertRaises(ValueError): finish("unknown")
        self.assertFalse(record("user_verified"))
        self.assertEqual(self.query_db("SELECT revision,state,goal_verified FROM visual_input_receipt"),
                         [(1,"submitted",0)])
        self.assertNotIn("user_verified",self.fx.outcome())
        self.assertTrue(newer("stopped"))

    def test_intent_without_receipt_never_becomes_goal_verified(self):
        rec,_,fence=visual_progress.begin_linked(self.app,self.task)
        fence.reserve()
        self.assertFalse(rec("user_verified"))
        self.assertNotEqual(self.fx.outcome(),"user_verified")
        self.assertIn("回执缺失",self.read())

    def test_scope_or_busy_before_intent_causes_zero_posts(self):
        rec,_,fence=visual_progress.begin_linked(self.app,self.task)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("BEGIN IMMEDIATE")
            with self.assertRaises(sqlite3.OperationalError): fence.reserve()
        self.assertEqual(self.query_db("SELECT count(*) FROM visual_input_receipt"),[(0,)])
        self.assertTrue(rec("stopped"))
        self.assertIsNone(fence.reserve())

    def test_before_and_partial_device_submission_not_conflated(self):
        # Second ready() is inside the existing final writer fence.
        self.fx.io.ready.side_effect=lambda *_: self.fx.io.ready.call_count!=2
        self.assertEqual(self.fx.launch(),1)
        self.fx.io.send.assert_not_called()
        self.assertEqual(self.query_db("SELECT state FROM visual_input_receipt"),[("not_sent",)])
        self.fx.task=self.fx.revise()
        self.fx.io.ready.side_effect=None
        self.fx.io.send.side_effect=RuntimeError("fictional partial")
        self.fx.requests.clear()
        self.assertEqual(self.fx.launch(),1)
        self.fx.io.send.assert_called_once()
        self.assertEqual(self.query_db("SELECT state FROM visual_input_receipt ORDER BY serial"),
                         [("not_sent",),("unknown",)])
        self.assertNotIn("fictional partial",self.read())

    def test_explicit_forget_erases_only_displayed_scope_and_not_replay_veto(self):
        self.assertEqual(self.crash("post"),73)
        self.fx.task=self.fx.revise()
        _,_,newgate=visual_progress.begin_linked(self.app,self.fx.task)
        stamp=visual_progress.witness(self.app,self.path,project=self.task.project)
        msg=f"{visual_progress.FORGET} 1"
        self.assertNotIn("已忘掉",visual_progress.mutate(self.app,self.path,stamp,msg,nullcontext,project="其他"))
        self.assertIn("已忘掉",visual_progress.mutate(self.app,self.path,stamp,msg,nullcontext,project=self.task.project))
        self.assertNotIn("回执缺失",self.read())
        self.assertEqual(self.query_db("SELECT count(*) FROM visual_input_hold"),[(1,)])
        from desktop.control.effect_boundary import PendingPreviousInput
        with self.assertRaises(PendingPreviousInput): newgate.reserve()

    def test_legacy_reviewing_migrates_as_unknown_never_as_zero_deliveries(self):
        rec,_,_=visual_progress.begin_linked(self.app,self.task)
        self.assertTrue(rec("reviewing",live=True))
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("DROP TABLE visual_input_receipt")
            db.execute("DROP TABLE visual_input_hold")
        self.assertNotIn("未执行当前提议",self.read())
        new=delegation.revise(self.app,self.task,"新的虚构目标")
        _,_,newgate=visual_progress.begin_linked(self.app,new)
        self.assertIn("旧格式只有阶段",self.read())
        self.assertNotIn("旧格式",self.read("其他"))
        from desktop.control.effect_boundary import PendingPreviousInput
        with self.assertRaises(PendingPreviousInput): newgate.reserve()

    def test_x11_partial_motion_unknown_without_new_press(self):
        rec,retired,fence=visual_progress.begin_linked(self.app,self.task)
        x=device([0]*32);x.effect_gate=fence
        moved=False
        def fake(*_a,**_kw):
            nonlocal moved
            moved=True
        x.xtest.fake_input.side_effect=fake
        from desktop.control.loop import InputOutcomeUnknown
        with self.assertRaises(InputOutcomeUnknown):
            x.apply(x.frame,{"action":"click","x":2,"y":2},lambda:moved)
        x.xtest.fake_input.assert_called_once()
        self.assertEqual(self.query_db("SELECT state FROM visual_input_receipt"),[("unknown",)])

    def test_revoke_between_committed_intent_and_original_device_gate(self):
        from desktop.assistant.visual_effects import Journal
        from unittest.mock import patch
        old=Journal.reserve
        def racing(journal):
            finish=old(journal)
            self.assertIn("可能已投递",self.read())
            self.assertTrue(delegation.pause(self.app,self.task))
            return finish
        with patch.object(Journal,"reserve",racing):
            self.fx.launch()
        self.fx.io.send.assert_not_called()
        self.assertEqual(self.query_db("SELECT state FROM visual_input_receipt"),[("not_sent",)])

    def test_default_project_is_not_wildcard_and_receipts_are_one_shot(self):
        default=delegation.start(self.app,None,"虚构目标")
        r,_,gate=visual_progress.begin_linked(self.app,default)
        f=gate.reserve()
        self.assertNotIn("回执缺失",self.read())
        self.assertIn("回执缺失",self.read(None))
        f("submitted")
        with self.assertRaises(ValueError):f("not_sent")
        with self.assertRaises(ValueError): visual_progress.begin_linked(self.app,default)

    def test_explicit_second_attempt_cannot_change_first_or_shadow_it_when_declined(self):
        rec,_,gate=visual_progress.begin_linked(self.app,self.task)
        a=gate.reserve();a("submitted")
        b=gate.reserve()
        self.assertIn("#1",self.read());self.assertIn("#2",self.read())
        with self.assertRaises(ValueError): a("unknown")
        self.assertFalse(rec("user_verified"))
        b("not_sent")
        self.assertTrue(rec("stopped"))
        self.assertEqual(self.query_db("SELECT step,state,goal_verified FROM visual_input_receipt ORDER BY step"),
                         [(1,"submitted",0),(2,"not_sent",0)])

    def test_verified_goal_and_facts_publish_atomically_or_not_at_all(self):
        rec,_,gate=visual_progress.begin_linked(self.app,self.task)
        gate.reserve()("submitted")
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("""CREATE TRIGGER fixture_full BEFORE UPDATE OF goal_verified ON visual_input_receipt
                          BEGIN SELECT RAISE(ABORT,'fictional write error'); END""")
        with self.assertRaises(sqlite3.IntegrityError): rec("user_verified")
        self.assertNotEqual(self.fx.outcome(),"user_verified")
        self.assertEqual(self.query_db("SELECT goal_verified FROM visual_input_receipt"),[(0,)])

    def test_compatibility_write_in_newer_db_not_mistaken_for_tracked_run(self):
        rec,_,_=visual_progress.begin_linked(self.app,self.task)
        self.assertTrue(rec("reviewing",live=True))
        # A writer using the previous schema can leave a valid old owner row
        # alongside modern tables without ever creating an input receipt.
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("UPDATE visual_input_writer SET run=?",("a"*32,))
        self.assertIn("旧版仅有阶段记录",self.read())
        rev=delegation.revise(self.app,self.task,"虚构修订")
        visual_progress.begin_linked(self.app,rev)
        self.assertIn("旧格式只有阶段",self.read())

    def test_host_in_reopened_process_reports_posted_count_without_touching_device(self):
        import subprocess, sys
        self.assertEqual(self.crash("post"),73)
        check="""import sys,time
from pathlib import Path
from desktop.host import Host
from desktop.assistant.session import Assistant
from desktop.assistant.visual_progress import QUERY
h=Host(Assistant(Path(sys.argv[1])/'state.sqlite3'),dsh_project_name='项目甲')
assert h.command({'kind':'text','text':QUERY})
until=time.monotonic()+3
while time.monotonic()<until:
    s=h.snapshot()
    if s['phase']=='done' and s['replySource']=='visual_progress':
        print(s['detail']);break
    time.sleep(.01)
else: raise AssertionError('no scoped status')
h.begin_shutdown()"""
        out=subprocess.run([sys.executable,"-B","-c",check,str(self.path.parent)],capture_output=True,
                           text=True,check=True,timeout=12).stdout
        self.assertIn("回执缺失",out)
        self.assertNotIn("未执行当前提议",out)
        self.assertEqual((self.path.parent/'fictional-device-count').read_bytes(),b'1')

    def test_standalone_numbered_stop_cannot_persist_verified_goal(self):
        finish,revoked=visual_progress.begin(self.path.parent,dsh=True)
        self.assertTrue(visual_progress.request_stop(self.app,1))
        self.assertTrue(revoked())
        self.assertFalse(finish("user_verified"))
        self.assertNotEqual(self.fx.outcome(),"user_verified")

    def test_keyboard_interrupt_in_x11_press_or_sync_keeps_unknown(self):
        for cut in ("press","sync"):
            task=delegation.start(self.app,"项目甲","新的虚构输入")
            rec,retired,fence=visual_progress.begin_linked(self.app,task)
            x=device([0]*32);x.effect_gate=fence
            if cut=="press":
                x.xtest.fake_input.side_effect=lambda *args: (
                    (_ for _ in ()).throw(KeyboardInterrupt()) if args[1]==x.X.KeyPress else None)
            else:
                x.db.sync.side_effect=KeyboardInterrupt()
            with self.assertRaises(KeyboardInterrupt):
                x.apply(x.frame,{"action":"key","key":"Tab"},retired)
            self.assertEqual(self.query_db("SELECT state FROM visual_input_receipt WHERE task_id=?", (task.task_id,)),[("unknown",)])

    def test_old_round_addressable_beyond_summary_without_deleting_newer_receipts(self):
        from desktop.host import Host
        import time
        for i in range(26):
            task=delegation.start(self.app,"项目甲",f"虚构的独立目标 {i}")
            _,_,f=visual_progress.begin_linked(self.app,task)
            f.reserve()("unknown")
        self.assertNotIn("第 1 轮 #",self.read())
        host=Host(Assistant(self.path),dsh_project_name="项目甲")
        self.addCleanup(host.begin_shutdown)
        def ask(cmd):
            self.assertTrue(host.command({"kind":"text","text":cmd}))
            end=time.monotonic()+2
            while time.monotonic()<end:
                snap=host.snapshot()
                if snap["phase"]!="thinking": return snap["detail"]
                time.sleep(.005)
            self.fail("no local reply")
        line=ask("查看看屏进度 1")
        self.assertIn("第 1 轮 #1",line);self.assertNotIn("第 2 轮",line)
        self.assertIn("已忘掉",ask("忘掉看屏进度 1"))
        self.assertEqual(self.query_db("SELECT min(serial),count(*) FROM visual_input_receipt"),[(2,25)])
        self.assertNotIn("#1",ask("查看看屏进度 1"))
        other=visual_progress.witness(self.app,self.path,project=None,requested=2)
        self.assertNotIn("修订",visual_progress.read(self.app,self.path,other,project=None))

    def test_x11_reservation_and_final_receipt_are_outside_server_grab(self):
        rec,retired,fence=visual_progress.begin_linked(self.app,self.task)
        x=device([0]*32);x.effect_gate=fence
        reserve=fence.reserve
        def tracked():
            x.db.grab_server.assert_not_called()
            finish=reserve()
            def settled(state):
                x.db.ungrab_server.assert_called_once()
                x.db.sync.assert_called_once()
                finish(state)
            return settled
        fence.reserve=tracked
        self.assertTrue(x.apply(x.frame,{"action":"key","key":"Tab"},retired))
        self.assertEqual(self.query_db("SELECT state FROM visual_input_receipt"),[("submitted",)])

    def test_receipt_write_contention_after_device_return_preserves_unknown_boundary(self):
        from desktop.assistant.visual_effects import Journal
        from unittest.mock import patch
        original=Journal.reserve
        def competing(journal):
            finish=original(journal)
            def settle(state):
                with closing(sqlite3.connect(self.path)) as db:
                    db.execute("BEGIN IMMEDIATE")
                    finish(state)
            return settle
        with patch.object(Journal,"reserve",competing):
            self.assertNotEqual(self.fx.launch(),0)
        self.fx.io.send.assert_called_once()
        self.assertEqual(self.query_db("SELECT state,goal_verified FROM visual_input_receipt"),[("intent",0)])
        self.assertIn("回执缺失",self.read())

    def test_standalone_cli_after_numbered_stop_prints_no_success(self):
        from desktop.dsh_visual import __main__ as cli
        from contextlib import redirect_stdout,redirect_stderr
        from unittest.mock import patch
        import io
        target=io.StringIO()
        def stop_at_receipt(*args,**kwargs):
            self.assertTrue(visual_progress.request_stop(self.app,1))
            return "user_verified"
        with (patch.dict(cli.os.environ,{"DEEPSEEK_API_KEY":"fixture"}),
              patch.object(cli,"lease",return_value=nullcontext()),
              patch.object(cli,"open_screen",return_value=self.fx.screen),
              patch.object(cli,"supervised",side_effect=stop_at_receipt),
              patch.object(cli.time,"sleep"),patch("builtins.input",return_value="虚构目标"),
              redirect_stdout(target),redirect_stderr(target)):
            rc=cli.main(["--progress-profile",str(self.path.parent),"--upload-screen-to-files"])
        self.assertNotEqual(rc,0)
        self.assertNotIn("user_verified",target.getvalue())
        self.assertNotEqual(self.fx.outcome(),"user_verified")

    def test_legacy_forgotten_progress_is_not_restored_or_used_as_permission(self):
        rec,_,_=visual_progress.begin_linked(self.app,self.task)
        self.assertTrue(rec("reviewing",live=True))
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("DROP TABLE visual_input_writer")
            db.execute("DROP TABLE visual_input_hold")
            db.execute("DROP TABLE visual_input_receipt")
        stamp=visual_progress.witness(self.app,self.path,project=self.task.project)
        result=visual_progress.mutate(self.app,self.path,stamp,"忘掉看屏进度 1",nullcontext,project=self.task.project)
        self.assertIn("已忘掉",result)
        self.fx.task=delegation.revise(self.app,self.task,"虚构的新修订")
        self.assertEqual(self.fx.launch(),1)
        self.fx.io.send.assert_not_called()
        self.assertEqual(self.fx.outcome(),"pending_previous_input")
        self.assertEqual(self.query_db("SELECT count(*) FROM visual_input_receipt"),[(0,)])
        self.assertNotIn("第 1 轮",self.read())
