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
