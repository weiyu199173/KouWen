"""ed4f7a4 G11: a user's visible number list is a one-use local observation."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch

from .memory_list_review_fixture import MemoryListReview
from .session import Assistant
from .test_session import Capture


BETA = "虚构主题：欧泊轮渡"
ALPHA = "虚构主题：石英合唱"
GAMMA = "虚构主题：星炉博物馆"


class GatedWriter(Assistant):
    """Pause the tested caller immediately before its true SQLite write lock."""
    lock_requested = release = None

    @contextmanager
    def _db(self):
        with super()._db() as real:
            outer = self

            class Gate:
                def execute(self, sql, *args):
                    if sql == "BEGIN IMMEDIATE" and outer.lock_requested is not None:
                        outer.lock_requested.set()
                        if not outer.release.wait(5):
                            raise RuntimeError("test gate timed out")
                    return real.execute(sql, *args)

            if self.lock_requested is None:
                yield real
            else:
                yield Gate()


def confirmed(window, action):
    menu = window.open()
    proposal = window.propose(menu.ticket, action)
    return window.confirm(proposal, confirmed=True)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TrustedMemoryListTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "state.db"
        self.app = Assistant(self.path, local_model=Capture())
        with patch("desktop.assistant.session.time_ns",return_value=1760000000000000000):
            for text in (ALPHA, BETA, GAMMA):
                self.app.handle("记住：" + text)

    def rows(self):
        with self.app._db() as db:
            return db.execute("SELECT id, body FROM notes ORDER BY id").fetchall()

    def test_first_visible_row_shift_never_redirects_pending_edit_or_delete(self):
        one = MemoryListReview(self.app)
        two = MemoryListReview(Assistant(self.path))
        initial = one.open()
        self.assertEqual(initial.text, self.app.handle("查看记忆")["text"])
        old = one.propose(initial.ticket, "把第 2 条记忆改成：欧泊改为蓝色标牌")
        change = confirmed(two, "删除记忆1")
        self.assertEqual(change["kind"], "forgotten")
        rejected = one.confirm(old, confirmed=True)
        self.assertEqual(rejected["kind"], "stale")
        self.assertIn("重新查看", rejected["text"])
        self.assertEqual(self.rows(), [(2, BETA), (3, GAMMA)])
        rechecked = one.open()
        self.assertTrue(rechecked.text.startswith("2. 来源：明确本机保存 · 本机记录：2025-10-09 08:53:20.000 UTC · 观察修订：1 · 首次保存：同最近记录\n   内容：" + BETA))
        self.assertEqual(one.confirm(one.propose(rechecked.ticket, "把第 2 条记忆改成：欧泊改为蓝色标牌"),
                                     confirmed=True)["kind"], "memory")
        self.assertEqual(self.rows(), [(2, "欧泊改为蓝色标牌"), (3, GAMMA)])
        another = one.open()
        old_delete = one.propose(another.ticket, "删除记忆2")
        self.assertEqual(confirmed(two, "把第 2 条记忆改成：欧泊蓝绿色标牌")["kind"], "memory")
        self.assertEqual(one.confirm(old_delete, confirmed=True)["kind"], "stale")
        self.assertEqual(self.rows()[0], (2, "欧泊蓝绿色标牌"))

    def test_later_writer_commits_before_compare_under_real_transaction(self):
        gated = GatedWriter(self.path)
        window = MemoryListReview(gated)
        visible = window.open()
        proposal = window.propose(visible.ticket, "把第 2 条记忆改成：欧泊改为蓝色标牌")
        gated.lock_requested, gated.release = Event(), Event()
        with ThreadPoolExecutor(max_workers=1) as pool:
            work = pool.submit(window.confirm, proposal, confirmed=True)
            try:
                self.assertTrue(gated.lock_requested.wait(5))
                self.assertEqual(self.app.handle("删除记忆1")["kind"], "forgotten")
            finally:
                gated.release.set()
            self.assertEqual(work.result(timeout=10)["kind"], "stale")
        self.assertEqual(self.rows(), [(2, BETA), (3, GAMMA)])

    def test_same_text_aba_and_both_insertion_paths_are_detected(self):
        window = MemoryListReview(self.app)
        edit = window.propose(window.open().ticket, "删除记忆1")
        self.app.handle("把第1条记忆改成：新的主题")
        self.app.handle("把第1条记忆改成：" + ALPHA)
        self.assertEqual(window.confirm(edit, confirmed=True)["kind"], "stale")
        shown = window.open()
        next_edit = window.propose(shown.ticket, "删除记忆2")
        self.app.handle("记住：虚构插入条目")
        self.assertEqual(window.confirm(next_edit, confirmed=True)["kind"], "stale")
        self.assertEqual(self.rows()[:2], [(1, ALPHA), (2, BETA)])
        # Retain the independent rows-digest defense: an out-of-band change
        # in this disposable SQLite fixture deliberately has no epoch update.
        # Ordinary explicit remember now advances the epoch as well.
        stale = window.propose(window.open().ticket, "删除记忆2")
        with self.app._db() as db:
            epoch = db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone()
            db.execute("INSERT INTO notes(body) VALUES(?)", ("虚构外部插入条目",))
            self.assertEqual(db.execute("SELECT epoch FROM chat_epoch WHERE k=1").fetchone(), epoch)
        self.assertEqual(window.confirm(stale, confirmed=True)["kind"], "stale")
        self.assertEqual(self.rows()[:2], [(1, ALPHA), (2, BETA)])

    def test_other_profile_new_session_newer_review_and_unconfirmed_proposal_cannot_mutate(self):
        one = MemoryListReview(self.app)
        view = one.open()
        proposal = one.propose(view.ticket, "删除记忆1")
        another_store = Assistant(self.path.with_name("second.db"))
        with patch("desktop.assistant.session.time_ns",return_value=1760000000000000000):
            for text in (ALPHA, BETA, GAMMA):
                another_store.handle("记住：" + text)
        other = MemoryListReview(another_store)
        other.open()
        reopened = MemoryListReview(Assistant(self.path))
        reopened.open()
        self.assertEqual(other.confirm(proposal, confirmed=True)["kind"], "stale")
        self.assertEqual(reopened.confirm(proposal, confirmed=True)["kind"], "stale")
        self.assertEqual(one.confirm(proposal)["kind"], "clarify")
        one.open()
        self.assertEqual(one.confirm(proposal, confirmed=True)["kind"], "stale")
        self.assertEqual(another_store.handle("查看记忆")["text"], self.app.handle("查看记忆")["text"])
        self.assertEqual(len(self.rows()), 3)

    def test_read_only_preview_and_conservative_unrelated_context_invalidation(self):
        window = MemoryListReview(self.app)
        before = digest(self.path)
        shown = window.open()
        self.assertEqual(window.propose(shown.ticket, "明早九点提醒我核对样表"), None)
        self.assertEqual(window.propose(shown.ticket, "记住：不应提前落库"), None)
        proposal = window.propose(shown.ticket, "把第1条记忆改成：不同主题")
        self.assertEqual(window.confirm(proposal)["kind"], "clarify")
        self.assertEqual(before, digest(self.path))
        # Old chat epoch also advances on a completely unrelated local turn.
        self.assertEqual(self.app.handle("合成的无关天气对话")["kind"], "chat")
        self.assertEqual(window.confirm(proposal, confirmed=True)["kind"], "stale")
        self.assertEqual(self.rows(), [(1, ALPHA), (2, BETA), (3, GAMMA)])

    def test_consumed_expired_or_closed_local_review_is_not_reusable(self):
        now = [10]
        window = MemoryListReview(self.app, clock=lambda: now[0])
        expired = window.propose(window.open().ticket, "删除记忆1")
        now[0] += 120
        self.assertEqual(window.confirm(expired, confirmed=True)["kind"], "stale")
        closed = window.propose(window.open().ticket, "删除记忆1")
        window.clear()
        self.assertEqual(window.confirm(closed, confirmed=True)["kind"], "stale")
        valid = window.propose(window.open().ticket, "删除记忆1")
        self.assertEqual(window.confirm(valid, confirmed=True)["kind"], "forgotten")
        self.assertEqual(window.confirm(valid, confirmed=True)["kind"], "stale")
