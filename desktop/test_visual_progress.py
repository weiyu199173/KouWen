"""CLI -> durable local pet snapshot. Display, decision model and human confirmation are doubles."""
import io
import json
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import ExitStack, closing, nullcontext, redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import Mock, patch

from desktop.assistant import Assistant, visual_progress
from desktop.control import cli
from desktop.control.loop import Frame
from desktop.control.request_wait import WaitDeadline
from desktop.host import Host, main


class VisualProgressTest(unittest.TestCase):
    def setUp(self):
        self.tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(self.tmp)
        self.path = self.root / "state.sqlite3"
        self.private = "synthetic-goal-MUST-NOT-PERSIST"

    def exercise(self, action="done", *, opted=True, accepted=True, empty=False, exception=None,
                 readback_focus=7, probe=lambda _: None, second=None):
        screen = Mock()
        screen.review_target_is_current.return_value = True
        screen.apply.return_value = True
        screen.frame = None
        model = Mock(metrics=None)

        def capture():
            probe(("capture", screen.capture.call_count))
            changed = bool(second and screen.capture.call_count > 1)
            return Frame(b"synthetic-screen-MUST-NOT-PERSIST" + bytes([changed]), 10, 10, 7 if screen.capture.call_count == 1 else readback_focus, time.monotonic())

        def decide(*_):
            probe(("model", model.call_count))
            if exception is not None:
                raise exception
            current = action if model.call_count == 1 else second
            choice = {"action": current, "evidence": "synthetic-private-evidence", "expected": "fictional"}
            if current == "key":
                choice["key"] = "Tab"
            return json.dumps(choice)

        def review(*args):
            probe(("review", args[1]["action"]))
            return accepted

        screen.capture.side_effect = capture
        model.side_effect = decide
        args = ["--visual"] + (["--progress-profile", self.tmp] if opted else []) + [
            "--local-port", "8000", "--model", "fixture", "--send-screen", "--allow-input",
            "--steps", "2" if second else "1"]
        with ExitStack() as stack:
            stack.enter_context(patch.object(sys,"argv",["desktop.host",*args]))
            stack.enter_context(patch.dict("os.environ",{"DISPLAY":":955"}))
            stack.enter_context(patch.object(cli.socket,"socket"))
            stack.enter_context(patch.object(cli,"X11",return_value=screen))
            stack.enter_context(patch.object(cli,"VisionModel",return_value=model))
            stack.enter_context(patch.object(cli,"review",side_effect=review))
            stack.enter_context(patch("builtins.input",return_value="" if empty else self.private))
            stack.enter_context(patch.object(cli.time,"sleep"))
            output=stack.enter_context(redirect_stdout(io.StringIO()))
            errors=stack.enter_context(redirect_stderr(io.StringIO()))
            with self.assertRaises(SystemExit) as rc:
                main()
        return rc.exception.code, screen, model, output.getvalue()+errors.getvalue()

    def query(self,root=None, *, return_snapshot=False):
        model = Mock(cloud=False)
        assistant = Assistant((root or self.root)/"state.sqlite3",local_model=model)
        gateway, executor = Mock(), Mock()
        host = Host(assistant, executor=executor, hermes=gateway)
        self.assertTrue(host.command({"kind":"text","text":visual_progress.QUERY}))
        end=time.monotonic()+2
        while time.monotonic()<end:
            s=host.snapshot()
            if s["phase"]!="thinking":
                break
            time.sleep(.005)
        self.assertEqual(s["phase"], "done",s)
        self.assertEqual(s["replySource"],"visual_progress")
        self.assertFalse(s["receiptCurrent"])
        self.assertIsNone(s["taskId"])
        self.assertIsNone(s["receipt"])
        executor.assert_not_called()
        gateway.ask.assert_not_called()
        self.assertEqual(model.mock_calls, [])
        return s if return_snapshot else s["detail"]

    def test_numbered_stop_cannot_cross_a_replaced_profile(self):
        host = Host(Assistant(self.path))
        visual_progress.begin(self.root, dsh=True)
        self.path.rename(self.root / "retired.sqlite3")
        _, replacement_veto = visual_progress.begin(self.root, dsh=True)
        command = {"kind": "text", "text": "停止 DSH 看屏 1"}
        self.assertTrue(host.command(command))  # consumption is not proof of stopping
        self.assertIn("未确认停止", host.detail)
        self.assertFalse(replacement_veto())
        reopened = Host(Assistant(self.path))
        self.assertTrue(reopened.command(command))
        self.assertIn("已请求停止", reopened.detail)
        self.assertTrue(replacement_veto())

    def test_numbered_stop_rechecks_profile_when_opening_the_writer(self):
        owner = Assistant(self.path)
        visual_progress.begin(self.root, dsh=True)
        other = self.root / "other"
        visual_progress.begin(other, dsh=True)
        connect = sqlite3.connect

        def swap_then_connect(*args, **kwargs):
            self.path.rename(self.root / "retired.sqlite3")
            (other / "state.sqlite3").replace(self.path)
            return connect(*args, **kwargs)

        with patch.object(visual_progress.sqlite3, "connect", side_effect=swap_then_connect):
            self.assertFalse(visual_progress.request_stop(owner, 1))
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("SELECT requested FROM dsh_visual_veto WHERE slot=1").fetchone(), (0,))

    def test_numbered_stop_rolls_back_if_owner_retires_after_update(self):
        host = Host(Assistant(self.path))
        _, revoked = visual_progress.begin(self.root, dsh=True)
        connect = sqlite3.connect

        class RetireOnUpdate(sqlite3.Connection):
            def execute(db, sql, *args):
                cursor = super().execute(sql, *args)
                if sql.startswith("UPDATE dsh_visual_veto"):
                    host.assistant.path = self.root / "new-owner.sqlite3"
                return cursor

        with patch.object(visual_progress.sqlite3, "connect",
                          side_effect=lambda *a, **kw: connect(*a, **kw, factory=RetireOnUpdate)):
            self.assertTrue(host.command({"kind": "text", "text": "停止 DSH 看屏 1"}))
        self.assertIn("未确认停止", host.detail)
        self.assertFalse(revoked())  # UPDATE was rolled back, not just reported as failed

    def test_missing_profile_does_not_get_recreated_by_stop(self):
        host = Host(Assistant(self.path))
        visual_progress.begin(self.root, dsh=True)
        self.path.rename(self.root / "retired.sqlite3")
        self.assertTrue(host.command({"kind": "text", "text": "停止 DSH 看屏 1"}))
        self.assertIn("未确认停止", host.detail)
        self.assertFalse(self.path.exists())

    def test_numbered_stop_refuses_busy_writer_without_wait_or_retry(self):
        host = Host(Assistant(self.path))
        _, revoked = visual_progress.begin(self.root, dsh=True)
        with closing(sqlite3.connect(self.path)) as holder:
            holder.execute("BEGIN IMMEDIATE")
            with patch.object(visual_progress.sqlite3, "connect", wraps=sqlite3.connect) as opened:
                self.assertTrue(host.command({"kind": "text", "text": "停止 DSH 看屏 1"}))
                opened.assert_called_once_with(self.path.as_uri()+"?mode=rw", uri=True, timeout=0)
        self.assertIn("未确认停止", host.detail)
        self.assertFalse(revoked())

    def test_restored_copy_does_not_reauthorize_prior_run_or_its_receipts(self):
        # A restored snapshot may carry the exact same serial AND private run nonce.
        # Only the profile instance that was opened owns that run.
        import shutil
        record, revoked = visual_progress.begin(self.root, dsh=True)
        self.assertFalse(revoked())
        self.assertTrue(record("reviewing", live=True))
        backup = self.root / "restored.sqlite3"
        shutil.copy2(self.path, backup)
        backup.replace(self.path)
        self.assertTrue(revoked())
        self.assertFalse(record("user_verified"))
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("SELECT outcome FROM visual_checkpoint WHERE slot=1").fetchone(), ("reviewing",))

    def test_real_entry_and_reopen_profile_no_raw_task_or_input_authority(self):
        rc, screen, model, output=self.exercise()
        self.assertEqual(rc,0,output)
        self.assertEqual(screen.capture.call_count,2)
        screen.apply.assert_not_called()
        self.assertEqual(model.call_args.args[0],self.private)
        result=self.query()
        self.assertIn("第 1 次",result)
        self.assertIn("用户对照画面核实",result)
        self.assertIn("重新授权并观察",result)
        with sqlite3.connect(self.path) as db:
            dump=" ".join(db.iterdump())
        for raw in (self.private,"synthetic-private-evidence","synthetic-screen", "fixture"):
            self.assertNotIn(raw,dump)
        self.assertIn("没有主动保存",self.query(self.root/"separate"))

    def query_in_pet_process(self):
        # Each interpreter constructs the ordinary Host from the same explicit SQLite profile.
        # The writer uses test doubles; the process boundary, profile file and Host query are real.
        script = """from pathlib import Path
from desktop.test_visual_progress import VisualProgressTest
import sys
case = VisualProgressTest()
case.root = Path(sys.argv[1])
print(case.query())
"""
        child = subprocess.run([sys.executable,"-c",script,self.tmp],capture_output=True,
                               text=True,check=True,timeout=10)
        return child.stdout

    def test_separate_reader_process_can_open_record_without_model_or_display(self):
        self.exercise(accepted=False)
        self.assertIn("第 1 次已记录的看屏任务：已停止", self.query_in_pet_process())

    def test_closed_or_lost_run_cannot_be_presented_as_success(self):
        self.exercise()
        rc,screen,_,_=self.exercise(accepted=False)
        self.assertEqual(rc,1)
        screen.apply.assert_not_called()
        self.assertIn("第 2 次已记录的看屏任务：已停止",self.query())
        rc,screen,_,_=self.exercise(exception=TimeoutError())
        self.assertEqual(rc,2)
        screen.apply.assert_not_called()
        self.assertIn("第 3 次已记录的看屏任务：尚无结束回执",self.query())

    def test_submitted_input_without_evidence_is_never_retried_by_pet_query(self):
        rc, screen, model, _=self.exercise(action="key")
        self.assertEqual(rc,1)
        screen.apply.assert_called_once()
        self.assertIn("输入结果未核实",self.query())
        self.assertIn("输入结果未核实",self.query())
        screen.apply.assert_called_once()
        model.assert_called_once()

    def test_last_step_focus_change_reaches_read_only_pet_with_no_target_or_input(self):
        rc, screen, model, output = self.exercise(action="key", readback_focus=773291)
        self.assertEqual(rc, 1)
        self.assertIn("readback_focus_changed", output)
        self.assertEqual(screen.capture.call_count, 2)
        self.assertIn("焦点指向不同窗口", self.query())
        self.assertIn("未核实前不要重复操作", self.query())
        with sqlite3.connect(self.path) as db:
            dump = " ".join(db.iterdump())
        self.assertIn("readback_focus_changed", dump)
        self.assertNotIn("773291", output)
        self.assertNotIn("773291", self.query())
        for private in (self.private, "synthetic-screen", "fictional", "Tab"):
            self.assertNotIn(private, dump)
        screen.apply.assert_called_once()
        model.assert_called_once()

    def test_integrated_veto_and_unknown_states_are_read_only(self):
        for status, label in (("stale_review", "核对前目标失效"),
                              ("readback_scope_unverified", "请先核实原窗口"),
                              ("input_outcome_unknown", "勿重复提交"),
                              ("readback_focus_changed", "焦点指向不同窗口"),
                              ("readback_geometry_changed", "桌面尺寸不同"),
                              ("readback_focus_unbound", "不能断言发生了切窗"),
                              ("readback_unavailable", "没有可用的新画面")):
            with self.subTest(status=status):
                finish = visual_progress.begin(self.root)
                self.assertTrue(finish(status))
                text = self.query()
                self.assertIn(label, text)
                self.assertNotIn("当时用户对照画面核实", text)

    def test_legacy_entry_ambiguous_ownership_does_not_capture_send_or_input(self):
        # The contract with begin(): a stored owner cannot safely be recovered.
        failure = visual_progress.UnresolvedVisualOwnership()
        failure.args = ("synthetic-private-note",)  # Never format exception details into the notice.
        with patch.object(visual_progress, "begin", side_effect=failure):
            rc, screen, model, output = self.exercise()
        self.assertEqual(rc, 2)
        self.assertIn("旧看屏记录归属无法核实，原记录已保留", output)
        self.assertNotIn("synthetic-private-note", output)
        screen.capture.assert_not_called()
        model.assert_not_called()
        screen.apply.assert_not_called()

    def test_no_opt_in_or_empty_goal_does_not_create_profile(self):
        self.exercise(opted=False)
        self.assertFalse(self.path.exists())
        rc,screen,model,_=self.exercise(empty=True)
        self.assertEqual(rc,0)
        screen.capture.assert_not_called()
        model.assert_not_called()
        self.assertFalse(self.path.exists())

    def test_actual_cli_projects_live_checkpoints_into_pet_before_it_finishes(self):
        seen = {}
        def probe(event):
            seen[event] = self.query_in_pet_process()

        rc, screen, model, _ = self.exercise(action="key", second="ask", probe=probe)
        self.assertEqual(rc, 1)
        self.assertIn("任务已启动", seen["capture", 1])
        self.assertIn("等待视觉模型回复", seen["model", 1])
        self.assertIn("准备或等待本机核对", seen["review", "key"])
        self.assertNotIn("未执行当前提议", seen["review", "key"])
        self.assertIn("已向本机输入系统提交操作，待读回", seen["capture", 2])
        self.assertIn("已看到新画面有变化，结果未核实", seen["model", 2])
        self.assertIn("需要用户澄清", self.query())
        for snapshot in seen.values():
            self.assertIn("原看屏终端按 Ctrl+C", snapshot)
            self.assertNotIn("从小黑洞发起", snapshot)
            self.assertIn("尚无结束回执", snapshot)
            self.assertIn("不能确认任务仍在运行", snapshot)
            self.assertNotIn("用户对照画面核实", snapshot)
        screen.apply.assert_called_once()
        self.assertEqual(model.call_count, 2)

    def test_ctrl_c_ends_local_wait_but_does_not_confirm_remote_stop(self):
        interrupted = []
        def probe(event):
            if event == ("model", 1):
                interrupted.append(self.query_in_pet_process())
                signal.raise_signal(signal.SIGINT)  # self, not a keyboard operation

        rc, screen, model, _ = self.exercise(action="key", probe=probe)
        self.assertEqual(rc, 130)
        self.assertIn("等待视觉模型回复", interrupted[0])
        snapshot = self.query()
        self.assertIn("本机已停止", snapshot)
        self.assertIn("可能仍在远端处理", snapshot)
        self.assertNotIn("用户对照画面核实", snapshot)
        screen.apply.assert_not_called()
        model.assert_called_once()

    def test_known_wait_expiry_is_not_presented_as_active_or_remote_cancelled(self):
        rc, screen, model, _ = self.exercise(action="key", exception=WaitDeadline())
        self.assertEqual(rc, 2)
        snapshot = self.query()
        self.assertIn("本机等待已到时限", snapshot)
        self.assertIn("可能仍在远端处理", snapshot)
        screen.apply.assert_not_called()
        model.assert_called_once()

    def test_late_old_cli_review_and_terminal_do_not_replace_new_run(self):
        new = []
        def probe(event):
            if event == ("model", 1):
                b = visual_progress.begin(self.root)
                self.assertTrue(b("waiting_model", live=True))
                new.append(b)
            elif event == ("review", "done"):
                status = self.query_in_pet_process()
                self.assertIn("第 2 次", status)
                self.assertIn("等待视觉模型回复", status)
                self.assertNotIn("等待本机核对", status)

        rc, screen, _, status = self.exercise(probe=probe)
        self.assertNotEqual(rc, 0)  # A superseded opted-in run cannot publish success.
        self.assertNotIn("user_verified", status)
        screen.apply.assert_not_called()
        self.assertIn("第 2 次", self.query())
        self.assertIn("等待视觉模型回复", self.query())
        self.assertTrue(new[0]("unverified"))
        self.assertFalse(new[0]("reviewing", live=True))
        self.assertIn("输入结果未核实", self.query())

    def test_busy_live_checkpoint_does_not_block_model_or_review(self):
        lock = None
        self.addCleanup(lambda: lock.close() if lock is not None else None)
        def probe(event):
            nonlocal lock
            if event == ("capture", 1):
                lock = sqlite3.connect(self.path)
                lock.execute("BEGIN IMMEDIATE")
            elif event == ("model", 1):
                row = lock.execute("SELECT outcome FROM visual_checkpoint").fetchone()
                self.assertEqual(row, ("open",))  # Missed this update; normal model path was reached.
                lock.close()
                lock = None

        rc, screen, model, _ = self.exercise(probe=probe)
        self.assertEqual(rc, 0)
        screen.apply.assert_not_called()
        model.assert_called_once()
        self.assertIn("用户对照画面核实", self.query())

    def test_delayed_finish_cannot_overwrite_newer_task_or_store_arbitrary_text(self):
        finish1=visual_progress.begin(self.root)
        finish2=visual_progress.begin(self.root)
        self.assertFalse(finish1("user_verified"))
        with self.assertRaises(ValueError):
            finish2("private text")
        with self.assertRaises(ValueError):
            finish2("private text", live=True)
        with self.assertRaises(ValueError):
            finish2("user_verified", live=True)
        self.assertTrue(finish2("unverified"))
        self.assertFalse(finish2("user_verified"))
        self.assertIn("输入结果未核实",self.query())


class ProjectReceiptTests(unittest.TestCase):
    """Local ledger tests. No screen, worker, real user data or model."""
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.app = Assistant(self.root / "state.sqlite3")
        self.path = self.app.path

    def linked(self):
        from desktop.assistant import delegation
        task = delegation.start(self.app, "alpha", "fictional goal")
        # This fixture created the live owner. Retire it before deleting the
        # temporary profile; the next independent CLI must own its signal timer.
        self.addCleanup(self.app._dsh_live_creator.close)
        record, revoked, gate = visual_progress.begin_linked(self.app, task)
        return task, record, revoked, gate

    def stamp(self, project="alpha"):
        return visual_progress.witness(self.app, self.path, project=project)

    def save(self, stamp, text, project="alpha"):
        return visual_progress.mutate(self.app, self.path, stamp, text, nullcontext, project=project)

    def test_roll_only_display_witness_preserve_claim_and_scope_after_every_edit(self):
        task, record, _, _ = self.linked()
        self.assertTrue(record("unverified"))
        def rows():
            with closing(sqlite3.connect(self.path)) as db:
                return (db.execute("SELECT serial,nonce FROM visual_checkpoint").fetchone(),
                        db.execute("SELECT * FROM visual_delegation").fetchone(),
                        db.execute("SELECT display FROM visual_view_owner").fetchone())
        first = rows()
        old = self.stamp()
        self.assertIn("已保存", self.save(old, f"{visual_progress.SAVE} 1：synthetic A"))
        second = rows()
        self.assertEqual(first[:2], second[:2])
        self.assertNotEqual(first[-1], second[-1])
        stamp = self.stamp()
        self.assertNotEqual(old, stamp)
        self.assertNotIn("已保存", self.save(old, f"{visual_progress.SAVE} 1：stale"))
        for wrong in ("beta", None):
            self.assertNotIn("synthetic", visual_progress.read(self.app, self.path, project=wrong))
            self.assertNotIn("已忘掉", self.save(stamp, f"{visual_progress.FORGET} 1", wrong))
            self.assertFalse(visual_progress.request_stop(self.app, 1, project=wrong))
        self.assertIn(f"{task.task_id[:8]} · 修订 1", visual_progress.read(self.app, self.path, stamp, project="alpha"))
        self.assertIn("已忘掉", self.save(stamp, f"{visual_progress.FORGET} 1"))
        self.assertFalse(record("user_verified"))
        self.assertEqual(rows()[:2], first[:2])
        with self.assertRaises(ValueError):
            visual_progress.begin_linked(self.app, task)
        with self.assertRaises(ValueError):
            visual_progress.read(self.app, self.path, stamp, project="alpha")

    def test_wrong_project_cannot_latch_numbered_stop_even_when_driver_holds_writer(self):
        _, record, retired, fence = self.linked()
        with fence() as admitted:
            self.assertTrue(admitted)
            for wrong in ("beta", None):
                self.assertFalse(visual_progress.request_stop(self.app, 1, project=wrong))
                self.assertFalse(retired())
            self.assertTrue(visual_progress.request_stop(self.app, 1, project="alpha"))
            self.assertTrue(retired())
        self.assertFalse(record("user_verified"))

    def test_post_edit_profile_invalidation_rolls_back_claim_display_and_body(self):
        _, record, _, _ = self.linked()
        self.assertTrue(record("unverified"))
        stamp = self.stamp()
        connect, valid = sqlite3.connect, True
        profile_current = self.app._profile_file_current
        class RetiredAfterWrite(sqlite3.Connection):
            def execute(db, sql, *args):
                nonlocal valid
                result = super().execute(sql, *args)
                if sql.startswith("UPDATE visual_view_owner SET display"):
                    valid = False
                return result
        with (patch.object(visual_progress.sqlite3, "connect", side_effect=lambda *a, **kw: connect(*a, **kw, factory=RetiredAfterWrite)),
              patch.object(self.app, "_profile_file_current", side_effect=lambda path: valid and profile_current(path))):
            with self.assertRaises(ValueError):
                self.save(stamp, f"{visual_progress.SAVE} 1：not committed")
        self.assertEqual(stamp, self.stamp())
        self.assertNotIn("not committed", visual_progress.read(self.app, self.path, project="alpha"))

    def test_projection_pins_committed_version_and_refuses_wal(self):
        _, record, _, _ = self.linked()
        self.assertTrue(record("unverified"))
        stamp = self.stamp()
        def publish():
            # Another connection cannot commit a forget during our short projection.
            with self.assertRaises(sqlite3.OperationalError):
                self.save(stamp, f"{visual_progress.FORGET} 1")
            return "current"
        self.assertEqual(visual_progress.with_current_view(self.app, self.path, stamp, publish, project="alpha"), "current")
        self.assertEqual(stamp, self.stamp())
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("PRAGMA journal_mode=wal").fetchone(), ("wal",))
        denied = Mock()
        with self.assertRaises(ValueError):
            visual_progress.with_current_view(self.app, self.path, stamp, denied, project="alpha")
        denied.assert_not_called()

    def test_detectable_mixed_writer_mismatch_quarantines_without_overwriting(self):
        from desktop.assistant import delegation
        task, record, _, _ = self.linked()
        self.assertTrue(record("unverified"))
        with closing(sqlite3.connect(self.path)) as db, db:
            # What the previous writer did to a terminal run on explicit SAVE.
            db.execute("UPDATE visual_checkpoint SET nonce=?,next_item=?", ("a"*32, "synthetic preserved"))
            original = db.execute("SELECT * FROM visual_checkpoint").fetchone()
        for p in ("alpha", "beta", None):
            self.assertNotIn("synthetic", visual_progress.read(self.app, self.path, project=p))
            self.assertFalse(visual_progress.request_stop(self.app, 1, project=p))
        with self.assertRaises(visual_progress.UnresolvedVisualOwnership):
            visual_progress.begin(self.root)
        successor = delegation.revise(self.app, task, "new fictional goal")
        with self.assertRaises(visual_progress.UnresolvedVisualOwnership):
            visual_progress.begin_linked(self.app, successor)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT * FROM visual_checkpoint").fetchone(), original)
            self.assertTrue(visual_progress.claimed_in(db, task))

    def test_stale_live_view_cannot_be_used_to_describe_or_save_new_terminal_version(self):
        _, record, _, _ = self.linked()
        live = self.stamp()
        self.assertTrue(record("unverified"))
        # A late request must refresh even when its *old* view was live.
        reply = self.save(live, f"{visual_progress.SAVE} 1：stale fictional note")
        self.assertIn("请重新查看", reply)
        self.assertNotIn("尚无结束回执", reply)
        self.assertNotIn("stale fictional note", visual_progress.read(self.app, self.path, project="alpha"))
        self.assertIn("已保存", self.save(self.stamp(), f"{visual_progress.SAVE} 1：current fictional note"))
