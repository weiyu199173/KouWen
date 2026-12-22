"""Ordinary local Host entry and disk profiles; no network, model or device is invoked."""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

from desktop.assistant import Assistant, visual_progress as progress
from desktop.host import Host


def send(host, text):
    if not host.command({"kind": "text", "text": text}):
        raise AssertionError("local submission rejected")
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        result = host.snapshot(native=True)
        if result["phase"] != "thinking":
            return result
        time.sleep(.005)
    raise AssertionError("local reply did not settle")


class Continuation(unittest.TestCase):
    def setUp(self):
        self.tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(self.tmp)
        self.a, self.b = self.root / "alpha", self.root / "beta"
        self.note = "星图校样：核对第 2 项"
        self.other_note = "星图校样：核对第 3 项"

    def host(self, root):
        model, gateway, executor = Mock(cloud=False), Mock(), Mock()
        self.addCleanup(executor.assert_not_called)
        self.addCleanup(gateway.ask.assert_not_called)
        self.addCleanup(model.complete.assert_not_called)
        return Host(Assistant(root/"state.sqlite3", local_model=model), executor=executor, hermes=gateway)

    def assert_private(self, root):
        path = root / "state.sqlite3"
        with sqlite3.connect(path) as db:
            for table in ("notes", "recent", "reminders", "results"):
                self.assertEqual(db.execute(f"SELECT * FROM {table}").fetchall(), [])
        self.assertFalse(any(file.name.endswith(("-wal", "-journal")) for file in root.iterdir()))

    def test_live_checkpoint_cannot_become_a_note_or_undo_forgetting(self):
        finish = progress.begin(self.a)
        h = self.host(self.a)
        self.assertTrue(finish("waiting_model", live=True))
        self.assertIn("尚无结束回执", send(h, progress.QUERY)["detail"])
        self.assertIn("尚未保存", send(h, f"{progress.SAVE} 1：{self.note}")["detail"])
        self.assertTrue(finish("reading_back", live=True))
        send(h, progress.QUERY)
        self.assertIn("已忘掉", send(h, f"{progress.FORGET} 1")["detail"])
        self.assertFalse(finish("user_verified"))
        self.assertFalse(finish("reviewing", live=True))
        self.assertIn("没有主动保存", send(h, progress.QUERY)["detail"])

    def test_verified_unknown_and_next_item_across_actual_process_restart(self):
        for root, result, note in ((self.a, "unverified", self.note),
                                   (self.b, "user_verified", self.other_note)):
            self.assertTrue(progress.begin(root)(result))
            h = self.host(root)
            self.assertIn("没有修改", send(h, f"{progress.SAVE}？")["detail"])
            self.assertNotIn("已保存", send(h, f"{progress.SAVE} 1：{note}")["detail"])
            checked = send(h, progress.QUERY)
            self.assertIn("第 1 次", checked["detail"])
            self.assertNotIn("你录入的下一项", checked["detail"])
            saved = send(h, f"{progress.SAVE} 1：{note}")
            self.assertIn("未执行、未核实", saved["detail"])
            self.assertNotIn(note, saved["detail"])
            self.assert_private(root)
        code = """from pathlib import Path
import json, sys
from desktop.assistant import Assistant, visual_progress
from desktop.host import Host
from desktop.test_visual_continuation import send
print(json.dumps([send(Host(Assistant(Path(p)/"state.sqlite3")), visual_progress.QUERY)
                  for p in sys.argv[1:]],ensure_ascii=False))
"""
        proc = subprocess.run([sys.executable, "-c", code, str(self.a), str(self.b)],
                              capture_output=True, text=True, check=True, timeout=10)
        unknown, verified = json.loads(proc.stdout)
        self.assertIn("结果未核实", unknown["detail"])
        self.assertIn("当时用户对照画面核实", verified["detail"])
        for view, wanted, not_wanted in ((unknown, self.note, self.other_note),
                                          (verified, self.other_note, self.note)):
            self.assertIn("下一项（未执行、未核实）：" + wanted, view["detail"])
            self.assertNotIn(not_wanted, view["detail"])
            self.assertEqual(view["replySource"], "visual_progress")
            self.assertIsNone(view["taskId"])
            self.assertIsNone(view["receipt"])
            self.assertFalse(view["receiptCurrent"])

    def test_correction_forget_and_late_completion_do_not_resurrect_text(self):
        self.assertTrue(progress.begin(self.a)("unverified"))
        h = self.host(self.a)
        send(h, progress.QUERY)
        send(h, f"{progress.SAVE} 1：{self.note}")
        send(h, progress.QUERY)
        send(h, f"{progress.SAVE} 1：{self.other_note}")
        self.assertNotIn(self.note, send(h, progress.QUERY)["detail"])
        self.assertIn("已忘掉", send(h, f"{progress.FORGET} 1")["detail"])
        self.assertIn("没有主动保存", send(self.host(self.a), progress.QUERY)["detail"])
        self.assert_private(self.a)
        raw = (self.a / "state.sqlite3").read_bytes()
        self.assertNotIn(self.note.encode(), raw)
        self.assertNotIn(self.other_note.encode(), raw)
        late = progress.begin(self.a)
        self.assertIn("第 2 次", send(h, progress.QUERY)["detail"])
        self.assertIn("尚无结束回执", send(h, f"{progress.SAVE} 2：{self.note}")["detail"])
        send(h, progress.QUERY)
        self.assertIn("已忘掉", send(h, f"{progress.FORGET} 2")["detail"])
        self.assertFalse(late("user_verified"))
        self.assertIn("没有主动保存", send(self.host(self.a), progress.QUERY)["detail"])
        self.assertTrue(progress.begin(self.a)("user_verified"))
        self.assertIn("第 3 次", send(h, progress.QUERY)["detail"])

    def test_new_run_and_same_number_other_profile_retire_the_old_view(self):
        self.assertTrue(progress.begin(self.a)("unverified"))
        self.assertTrue(progress.begin(self.b)("unverified"))
        h = self.host(self.a)
        send(h, progress.QUERY)
        send(h, f"{progress.SAVE} 1：{self.note}")
        send(h, progress.QUERY)
        h.assistant = self.host(self.b).assistant
        self.assertNotIn("已保存", send(h, f"{progress.SAVE} 1：{self.other_note}")["detail"])
        self.assertNotIn("下一项（未执行", send(h, progress.QUERY)["detail"])
        h.assistant = self.host(self.a).assistant
        self.assertIn(self.note, send(h, progress.QUERY)["detail"])
        fresh = progress.begin(self.a)
        self.assertNotIn(self.note, h.snapshot()["detail"])
        self.assertNotIn("已忘掉", send(h, f"{progress.FORGET} 1")["detail"])
        self.assertTrue(fresh("unverified"))
        current = send(h, progress.QUERY)
        self.assertIn("第 2 次", current["detail"])
        self.assertNotIn(self.note, current["detail"])
        self.assertNotIn(self.note.encode(), (self.a/"state.sqlite3").read_bytes())

    def test_delayed_snapshot_hides_another_hosts_forgotten_record(self):
        self.assertTrue(progress.begin(self.a)("unverified"))
        h, editor = self.host(self.a), self.host(self.a)
        send(h, progress.QUERY)
        send(h, f"{progress.SAVE} 1：{self.note}")
        self.assertIn(self.note, send(h, progress.QUERY)["detail"])
        send(editor, progress.QUERY)
        sampled, resume = threading.Event(), threading.Event()
        old = progress.read
        answers = []

        def slow(*args, **kwargs):
            text = old(*args, **kwargs)
            if threading.current_thread().name == "old-view":
                sampled.set()
                if not resume.wait(2):
                    raise ValueError("test timeout")
            return text

        with patch.object(progress, "read", side_effect=slow):
            worker = threading.Thread(target=lambda: answers.append(h.snapshot()), name="old-view")
            worker.start()
            try:
                self.assertTrue(sampled.wait(2))
                self.assertIn("已忘掉", send(editor, f"{progress.FORGET} 1")["detail"])
            finally:
                resume.set()
                worker.join(2)
        self.assertEqual(len(answers), 1)
        self.assertNotIn(self.note, answers[0]["detail"])
        self.assertIsNone(answers[0]["replySource"])

    def test_legacy_profile_view_is_read_only_until_explicit_change(self):
        h = self.host(self.a)
        path = h.assistant.path
        with sqlite3.connect(path) as db:
            db.execute("CREATE TABLE visual_checkpoint(slot PRIMARY KEY,serial,nonce,outcome)")
            db.execute("INSERT INTO visual_checkpoint VALUES (1,12,'legacy','user_verified')")
            before = db.execute("PRAGMA table_info(visual_checkpoint)").fetchall()
        self.assertIn("第 12 次", send(h, progress.QUERY)["detail"])
        with sqlite3.connect(path) as db:
            self.assertEqual(db.execute("PRAGMA table_info(visual_checkpoint)").fetchall(), before)
        self.assertIn("已保存", send(h, f"{progress.SAVE} 12：{self.note}")["detail"])
        self.assertIn(self.note, send(h, progress.QUERY)["detail"])
        with sqlite3.connect(path) as db:
            self.assertEqual(db.execute("SELECT next_item FROM visual_checkpoint").fetchone(), (self.note,))

    def test_write_blocked_or_profile_swapped_before_commit_is_not_retried(self):
        for root in (self.a, self.b):
            self.assertTrue(progress.begin(root)("unverified"))
        h = self.host(self.a)
        send(h, progress.QUERY)
        with sqlite3.connect(h.assistant.path) as writer:
            writer.execute("BEGIN IMMEDIATE")
            self.assertIn("未自动重试", send(h, f"{progress.SAVE} 1：{self.note}")["detail"])
        view = send(h, progress.QUERY)
        self.assertNotIn(self.note, view["detail"])

        parked, release = threading.Event(), threading.Event()
        original = progress.mutate

        def delayed(*args, **kwargs):
            parked.set()
            if not release.wait(2):
                raise ValueError("test timeout")
            return original(*args, **kwargs)

        with patch.object(progress, "mutate", side_effect=delayed):
            self.assertTrue(h.command({"kind": "text", "text": f"{progress.SAVE} 1：{self.note}"}))
            try:
                self.assertTrue(parked.wait(2))
                other = self.host(self.b).assistant
                with h.lock:
                    h.assistant = other
            finally:
                release.set()
            deadline = time.monotonic() + 2
            while h.snapshot()["phase"] == "thinking" and time.monotonic() < deadline:
                time.sleep(.005)
        self.assertIn("档案已变更", h.snapshot()["detail"])
        for root in (self.a, self.b):
            self.assertNotIn(self.note, send(self.host(root), progress.QUERY)["detail"])

    def test_selected_note_never_enters_later_local_model_or_hermes_context(self):
        self.assertTrue(progress.begin(self.a)("unverified"))
        h = self.host(self.a)
        send(h, progress.QUERY)
        send(h, f"{progress.SAVE} 1：{self.note}")
        model = Mock(cloud=False)
        model.complete.return_value = "离线替身"
        gateway = Mock()
        reopened = Host(Assistant(self.a/"state.sqlite3", local_model=model), hermes=gateway)
        self.assertEqual(send(reopened, "解释颜色为什么不同")["detail"], "离线替身")
        model.complete.assert_called_once()
        serialized = json.dumps(model.complete.call_args.args[0], ensure_ascii=False)
        self.assertNotIn(self.note, serialized)
        gateway.ask.assert_not_called()
        self.assertIn(self.note, send(reopened, progress.QUERY)["detail"])

    def linked_hosts(self):
        from desktop.assistant import delegation
        h, peer = self.host(self.a), self.host(self.a)
        h.dsh_project = peer.dsh_project = "alpha"
        owner = h.assistant
        task = delegation.start(owner, "alpha", "synthetic task")
        finish, _, _ = progress.begin_linked(owner, task)
        self.assertTrue(finish("unverified"))
        return h, peer

    def test_queried_but_not_projected_witness_cannot_modify(self):
        h, other = self.linked_hosts()
        self.assertTrue(h.command({"kind":"text", "text":progress.QUERY}))
        # Wait for the read to finish, deliberately without requesting a snapshot.
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            with h.lock:
                if h.phase != "thinking":
                    self.assertEqual("done", h.phase)
                    break
            time.sleep(.005)
        else:
            self.fail("query did not settle")
        self.assertNotIn("已保存", send(h, f"{progress.SAVE} 1：{self.note}")["detail"])
        self.assertNotIn(self.note, send(other, progress.QUERY)["detail"])

    def test_two_same_project_hosts_only_newly_viewed_version_can_edit(self):
        h, peer = self.linked_hosts()
        for actor in (h, peer):
            self.assertIn("DSH 委托", send(actor, progress.QUERY)["detail"])
        self.assertIn("已保存", send(peer, f"{progress.SAVE} 1：{self.note}")["detail"])
        self.assertNotIn("已忘掉", send(h, f"{progress.FORGET} 1")["detail"])
        confirmed = send(h, progress.QUERY)["detail"]
        self.assertIn(self.note, confirmed)
        self.assertIn("DSH 委托", confirmed)
        # Back to the same name and inode must not revive an earlier view.
        h.dsh_project = "beta"
        h.dsh_project = "alpha"
        self.assertNotIn(self.note, h.snapshot()["detail"])
        self.assertNotIn("已忘掉", send(h, f"{progress.FORGET} 1")["detail"])
        self.assertIn(self.note, send(peer, progress.QUERY)["detail"])

    def test_project_round_trip_during_edit_gate_rejects_entire_write(self):
        from contextlib import contextmanager
        h, peer = self.linked_hosts()
        self.assertIn("DSH 委托", send(h, progress.QUERY)["detail"])
        entered, resume = threading.Event(), threading.Event()
        mutate = progress.mutate

        def delay_gate(app, path, stamp, text, gate, *, project):
            @contextmanager
            def parked():
                entered.set()
                if not resume.wait(2):
                    raise ValueError("test timeout")
                with gate():
                    yield
            return mutate(app, path, stamp, text, parked, project=project)

        with patch.object(progress, "mutate", side_effect=delay_gate):
            self.assertTrue(h.command({"kind":"text", "text":f"{progress.SAVE} 1：{self.note}"}))
            try:
                self.assertTrue(entered.wait(2))
                h.dsh_project = "beta"
                h.dsh_project = "alpha"
            finally:
                resume.set()
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline and h.snapshot()["phase"] == "thinking":
                time.sleep(.005)
        self.assertEqual("error", h.snapshot()["phase"])
        self.assertNotIn(self.note, send(peer, progress.QUERY)["detail"])

    def test_delayed_progress_snapshot_after_project_round_trip_is_redacted(self):
        h, peer = self.linked_hosts()
        send(peer, progress.QUERY)
        self.assertIn("已保存", send(peer, f"{progress.SAVE} 1：{self.note}")["detail"])
        self.assertIn(self.note, send(h, progress.QUERY)["detail"])
        observed, resume = threading.Event(), threading.Event()
        answers = []
        read = progress.read
        def parked(*args, **kwargs):
            body = read(*args, **kwargs)
            observed.set()
            if not resume.wait(2):
                raise ValueError("test timeout")
            return body
        with patch.object(progress, "read", side_effect=parked):
            worker = threading.Thread(target=lambda: answers.append(h.snapshot(native=True)))
            worker.start()
            try:
                self.assertTrue(observed.wait(2))
                h.dsh_project = "beta"
                h.dsh_project = "alpha"
            finally:
                resume.set()
                worker.join(2)
        self.assertEqual(1, len(answers))
        self.assertNotIn(self.note, answers[0]["detail"])
        self.assertIsNone(answers[0]["replySource"])
        self.assertEqual((), answers[0]["dueReminderOccurrences"])
