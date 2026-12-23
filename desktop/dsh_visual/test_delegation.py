"""Real local authority, CLI, visual policy and driver seam; no real pixels, network or OS input."""
from contextlib import closing, nullcontext, redirect_stderr, redirect_stdout
from dataclasses import replace
import io
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from PIL import Image

from desktop.assistant import delegation, visual_progress
from desktop.assistant.session import Assistant
from desktop.control.test_keyboard_busy import device
from desktop.dsh_visual import VisualModel, __main__ as cli
from desktop.dsh_visual.native import ForegroundScreen, Surface


class LinkedVisual(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.app = Assistant(Path(self.tmp.name) / "state.sqlite3")
        self.task = delegation.start(self.app, "项目甲", "在测试页核对清单")
        self.addCleanup(self.app._dsh_live_creator.close)
        self.io = Mock()
        self.io.surface.return_value = Surface(42, 10, 10, 1, 5)
        self.io.ready.return_value = True
        self.io.grab.side_effect = lambda _: Image.new("RGB", (10, 10),
                                                      "blue" if self.io.send.called else "white")
        self.screen = ForegroundScreen(self.io)
        self.open = Mock(return_value=self.screen)
        self.requests = []
        self.open_review = Mock(return_value=True)
        self.answer = lambda: "确认此修订"
        self.model_hook = None
        self.decisions = [dict(action="key", key="Tab"), dict(action="done")]
        self.stdout, self.stderr = io.StringIO(), io.StringIO()

    def launch(self, *, allow=True, project="项目甲"):
        def exchange(_owner, _id, content, admit, **metadata):
            self.assertTrue(admit())
            self.assertTrue(metadata["current"]())
            self.assertEqual((metadata["task_id"], metadata["revision"]), (self.task.task_id, self.task.revision))
            self.assertNotIn(self.task.task_id, content["goal"])
            self.requests.append(json.loads(content["goal"].rsplit("\n", 1)[1]))
            if self.model_hook:
                self.model_hook(metadata)
            return json.dumps(dict(evidence="合成界面", expected="核对", **self.decisions[len(self.requests)-1]))

        with (patch.dict(cli.os.environ, {"DEEPSEEK_API_KEY": "offline-fixture"}),
              patch.object(cli, "lease", return_value=nullcontext()),
              patch.object(cli, "open_screen", self.open),
              patch.object(cli.time, "sleep", return_value=None),
              patch.object(VisualModel, "_exchange", side_effect=exchange),
              patch("desktop.control.cli.review", self.open_review),
              patch("builtins.input", side_effect=lambda _: self.answer()),
              redirect_stdout(self.stdout), redirect_stderr(self.stderr)):
            return cli.main(["--progress-profile", self.tmp.name, "--delegation-project", project,
                             "--upload-screen-to-files", "--steps", "3", *(["--allow-input"] if allow else [])])

    def outcome(self):
        with closing(sqlite3.connect(self.app.path)) as db:
            return db.execute("SELECT outcome FROM visual_checkpoint WHERE slot=1").fetchone()[0]

    def revise(self):
        return delegation.revise(self.app, self.task, "改在当前测试页看标题", source="voice")

    def test_revised_goal_is_previewed_not_transcribed_and_goes_through_real_loop(self):
        self.task = self.revise()
        self.assertEqual(self.launch(), 0)
        self.assertEqual([r["currentRevisionGoal"] for r in self.requests], [self.task.goal]*2)
        self.assertTrue(all(r["originalGoal"] == self.task.original_goal for r in self.requests))
        self.assertIn(repr(self.task.original_goal), self.stdout.getvalue())
        self.assertIn(repr(self.task.goal), self.stdout.getvalue())
        self.io.send.assert_called_once()
        self.assertEqual(self.outcome(), "user_verified")

    def test_changed_native_owner_cannot_reach_model_or_success_in_same_delegation(self):
        # Same focus number, display dimensions and task; only the actual
        # target owner changes after the mocked OS dispatch. Neither its new
        # pixels nor its local identity may reach the model or persist.
        old = self.io.surface.return_value
        self.io.send.side_effect = lambda *_: setattr(
            self.io.surface, "return_value", replace(old, owner=773291))
        self.assertEqual(self.launch(), 1)
        self.assertEqual(len(self.requests), 1)
        self.open_review.assert_called_once()
        self.io.send.assert_called_once()
        self.assertEqual(self.outcome(), "readback_target_changed")
        self.assertIn("未核实", self.stdout.getvalue())
        self.assertIn("未核实前不要重复操作", self.stdout.getvalue())
        self.assertNotIn("773291", self.stdout.getvalue())
        self.assertNotIn("773291", str(self.requests))
        with closing(sqlite3.connect(self.app.path)) as db:
            dump = " ".join(db.iterdump())
        self.assertIn("readback_target_changed", dump)
        self.assertNotIn("773291", dump)

    def test_lost_native_owner_cannot_reach_model_or_success_in_same_delegation(self):
        old = self.io.surface.return_value
        self.io.send.side_effect = lambda *_: setattr(
            self.io.surface, "return_value", replace(old, owner=0))
        self.assertEqual(self.launch(), 1)
        self.assertEqual(len(self.requests), 1)
        self.open_review.assert_called_once()
        self.io.send.assert_called_once()
        self.assertEqual(self.outcome(), "readback_unavailable")
        self.assertIn("未核实", self.stdout.getvalue())
        self.assertIn("未核实前不要重复操作", self.stdout.getvalue())

    def test_initial_goal_preview_only_cannot_act_even_if_review_returns_true(self):
        self.assertEqual(self.launch(allow=False), 0)
        self.assertEqual(self.requests[0]["goal"], self.task.goal)
        self.assertNotIn("originalGoal", self.requests[0])
        self.io.send.assert_not_called()
        self.assertNotEqual(self.outcome(), "user_verified")

    def test_wrong_project_and_local_refusal_never_open_screen(self):
        self.assertEqual(self.launch(project="项目乙"), 1)
        self.answer = lambda: ""
        self.assertEqual(self.launch(), 0)
        self.open.assert_not_called()
        self.assertEqual(self.requests, [])

    def test_orphaned_previous_record_blocks_new_visual_start_and_explains_preservation(self):
        # Simulate the pre-fix writer rotating only the legacy checkpoint
        # nonce. No real screen, input, credentials or remote service.
        old = self.task
        with closing(sqlite3.connect(self.app.path)) as db, db:
            db.execute("CREATE TABLE visual_checkpoint(slot PRIMARY KEY, serial, nonce, outcome, next_item)")
            db.execute("INSERT INTO visual_checkpoint VALUES(1,1,?,'user_verified','fictional old note')", ("b"*32,))
            db.execute("CREATE TABLE visual_delegation(slot PRIMARY KEY, nonce, task_id, revision, project)")
            db.execute("INSERT INTO visual_delegation VALUES(1,?,?,?,?)", ("a"*32, old.task_id, old.revision, old.project))
        self.task = self.revise()
        self.assertEqual(self.launch(), 1)
        self.assertIn("归属无法核实", self.stderr.getvalue())
        self.assertIn("原记录已保留", self.stderr.getvalue())
        self.assertNotIn("fictional old note", self.stderr.getvalue())
        self.assertEqual(self.requests, [])
        self.io.send.assert_not_called()
        with closing(sqlite3.connect(self.app.path)) as db:
            self.assertEqual(db.execute("SELECT nonce,next_item FROM visual_checkpoint").fetchone(),
                             ("b"*32, "fictional old note"))

    def test_revise_at_explicit_consent_never_binds_successor(self):
        def change():
            self.revise()
            return "确认此修订"
        self.answer = change
        self.assertEqual(self.launch(), 1)
        self.open.assert_not_called()
        self.assertEqual(self.requests, [])

    def test_revise_at_model_wait_discards_reply_before_review(self):
        def late(meta):
            self.revise()
            self.assertFalse(meta["current"]())
        self.model_hook = late
        self.assertNotEqual(self.launch(), 0)
        self.open_review.assert_not_called()
        self.io.send.assert_not_called()
        self.assertEqual(self.outcome(), "interrupted")

    def test_revise_at_human_confirmation_discards_exact_proposal(self):
        self.open_review.side_effect = lambda *a, **k: bool(self.revise())
        self.assertNotEqual(self.launch(), 0)
        self.io.send.assert_not_called()
        self.assertEqual(self.outcome(), "interrupted")

    def test_pause_while_native_gate_holds_writer_prevents_submission(self):
        def ready(*_):
            if self.io.ready.call_count == 2:  # after acquiring the effect fence
                self.assertFalse(delegation.pause(self.app, self.task))  # busy, veto still latches
            return True
        self.io.ready.side_effect = ready
        self.assertNotEqual(self.launch(), 0)
        self.io.send.assert_not_called()
        self.assertFalse(delegation.current(self.app, self.task))
        self.assertEqual(self.outcome(), "interrupted")

    def test_new_revision_during_readback_never_routes_old_pixels_to_next_plan(self):
        def grab(_):
            if self.io.send.called:
                self.revise()
            return Image.new("RGB", (10, 10), "white")
        self.io.grab.side_effect = grab
        self.assertNotEqual(self.launch(), 0)
        self.io.send.assert_called_once()
        self.assertEqual(len(self.requests), 1)
        self.assertEqual(self.outcome(), "interrupted")

    def test_no_success_when_revised_after_loop_before_publishing(self):
        def late(*_, **__):
            self.revise()
            return "user_verified"
        with patch.object(cli, "supervised", side_effect=late):
            self.assertNotEqual(self.launch(), 0)
        self.assertNotIn("user_verified", self.stdout.getvalue())
        self.assertEqual(self.outcome(), "interrupted")

    def test_local_revision_button_never_rebinds_an_unreviewed_goal(self):
        def revise_ui(_, __, ___, ____, revoke, **kw):
            revoke()
            return False
        self.open_review.side_effect = revise_ui
        with patch("desktop.control.cli.replacement", side_effect=AssertionError("no replacement")) as edit:
            self.assertEqual(self.launch(), 0)
        edit.assert_not_called()
        self.io.send.assert_not_called()
        self.assertEqual(self.outcome(), "stopped")

    def test_oversized_combined_goal_rejected_before_prompt_or_capture(self):
        self.task = delegation.start(self.app, "项目甲", "甲"*1200)
        self.task = delegation.revise(self.app, self.task, "乙"*1000)
        self.answer = Mock(side_effect=AssertionError("no prompt"))
        self.assertEqual(self.launch(), 1)
        self.answer.assert_not_called()
        self.open.assert_not_called()
        self.assertEqual(self.requests, [])

    def test_repeat_launch_does_not_recapture_even_after_a_preview_only_run(self):
        self.assertEqual(self.launch(allow=False), 0)
        first_calls, first_grabs = len(self.requests), self.io.grab.call_count
        self.assertEqual(self.launch(), 1)
        self.assertEqual(len(self.requests), first_calls)
        self.assertEqual(self.io.grab.call_count, first_grabs)
        self.io.send.assert_not_called()

    def test_short_reader_at_linked_checkpoint_commit(self):
        import threading
        connect = sqlite3.connect

        def with_reader(operation):
            with closing(connect(self.app.path, check_same_thread=False)) as reader:
                reader.execute("BEGIN")
                reader.execute("SELECT count(*) FROM sqlite_master").fetchone()
                release = threading.Timer(.003, reader.rollback)

                def traced(*args, **kwargs):
                    db = connect(*args, **kwargs)
                    if "mode=rw" in str(args[0]):
                        checkpoint = False

                        def observe(sql):
                            nonlocal checkpoint
                            if "visual_checkpoint" in sql and sql.startswith(("INSERT", "UPDATE")):
                                checkpoint = True
                            if checkpoint and sql == "COMMIT":
                                release.start()

                        db.set_trace_callback(observe)
                    return db

                try:
                    with patch.object(sqlite3, "connect", traced):
                        result = operation()
                    self.assertIsNotNone(release.ident)
                    return result
                finally:
                    if release.ident is not None:
                        release.join()

        record, retired, _ = with_reader(lambda: visual_progress.begin_linked(self.app, self.task))
        self.assertTrue(with_reader(lambda: record("waiting_model", live=True)))
        self.assertFalse(retired())
        self.io.send.assert_not_called()

    def test_persistent_reader_rolls_back_linked_start(self):
        with closing(sqlite3.connect(self.app.path)) as reader:
            reader.execute("BEGIN")
            reader.execute("SELECT count(*) FROM sqlite_master").fetchone()
            with self.assertRaises(sqlite3.OperationalError) as error:
                visual_progress.begin_linked(self.app, self.task)
            self.assertEqual(error.exception.sqlite_errorcode, sqlite3.SQLITE_BUSY)
            self.assertFalse(visual_progress.claimed_in(reader, self.task))
        self.io.grab.assert_not_called()
        self.io.send.assert_not_called()

    def test_own_terminal_receipt_is_not_an_active_effect_gate(self):
        record, retired, gate = visual_progress.begin_linked(self.app, self.task)
        self.assertTrue(record("stopped"))
        self.assertTrue(retired())
        with gate() as admitted:
            self.assertFalse(admitted)
        self.assertFalse(record("user_verified"))
        self.assertEqual(self.outcome(), "stopped")

    def test_replaced_checkpoint_cannot_grant_next_operation(self):
        first, retired, gate = visual_progress.begin_linked(self.app, self.task)
        visual_progress.begin(Path(self.tmp.name), dsh=True)
        self.assertTrue(retired())
        with gate() as admitted:
            self.assertFalse(admitted)
        self.assertFalse(first("user_verified"))
        self.assertEqual(self.outcome(), "open")
        with closing(sqlite3.connect(self.app.path)) as db:
            self.assertTrue(visual_progress.claimed_in(db, self.task))
        with self.assertRaises(ValueError):
            visual_progress.begin_linked(self.app, self.task)  # standalone run does not clear the claim
        revised = self.revise()
        with closing(sqlite3.connect(self.app.path)) as db:
            self.assertFalse(visual_progress.claimed_in(db, revised))

    def test_numbered_stop_during_driver_write_only_latches_the_matching_visual_run(self):
        rec, retired, fence = visual_progress.begin_linked(self.app, self.task)
        with fence() as admitted:
            self.assertTrue(admitted)
            self.assertFalse(visual_progress.request_stop(self.app, 7, project=self.task.project))
            self.assertFalse(retired())
            self.assertTrue(visual_progress.request_stop(self.app, 1, project=self.task.project))
            self.assertTrue(retired())
        self.assertFalse(rec("user_verified"))
        self.assertEqual(self.outcome(), "interrupted")
        self.assertTrue(delegation.current(self.app, self.task))  # numbered veto is not a text-task cancellation
        with self.assertRaises(ValueError):
            visual_progress.begin_linked(self.app, self.task)
        _, successor, _ = visual_progress.begin_linked(self.app, self.revise())
        self.assertFalse(visual_progress.request_stop(self.app, 1, project=self.task.project))
        self.assertFalse(successor())

    def test_gate_covers_x11_flush_release_and_prevents_new_press_after_stop(self):
        _record, retired, fence = visual_progress.begin_linked(self.app, self.task)
        x = device([0]*32)
        x.effect_gate = fence
        def at_sync():
            self.assertFalse(delegation.revoke(self.app, self.task))  # writer still fenced, latch installed
        x.db.sync.side_effect = at_sync
        self.assertTrue(x.apply(x.frame, {"action": "key", "key": "Tab"}, retired))
        self.assertEqual(x.xtest.fake_input.call_count, 2)  # exactly one down/up
        self.assertTrue(retired())
        y = device([0]*32)
        y.effect_gate = fence
        self.assertFalse(y.apply(y.frame, {"action": "key", "key": "Tab"}, retired))
        y.xtest.fake_input.assert_not_called()


if __name__ == "__main__":
    unittest.main()
