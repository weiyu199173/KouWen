"""One owned-test-editor receipt during its original profile archive; never opens a display."""
from contextlib import contextmanager, nullcontext
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event, Thread
import unittest
from unittest.mock import patch

from desktop.assistant import Assistant
from desktop.host import Host
from desktop.test_owned_x11_host import COMMAND, DIGITS, STAGES, http_command, verified


class PrivateArchiveTests(unittest.TestCase):
    def profile(self, name="profile"):
        parent = Path(self.enterContext(TemporaryDirectory()))
        return Assistant(parent / name / "state.sqlite3")

    def setup_editor(self, *, release=True):
        started, returned = Event(), Event()
        calls, callbacks = [], []

        def editor(text, *, approved, cancelled, on_event):
            calls.append((text, approved))
            callbacks.append(on_event)
            for stage in STAGES[:-1]:
                on_event({"stage":stage})
            started.set()
            if not returned.wait(3):
                raise AssertionError("test did not release fake editor")
            self.assertFalse(cancelled(), "archive test stops after exact readback")
            on_event({"stage":"readback"})
            return verified(text, releaseConfirmed=release)

        profile = self.profile()
        core = Host(profile, owned_x11_draft_executor=editor)
        def api(kind, **values):
            return http_command(core, {"kind":kind, **values})
        _, text = api("text", text=COMMAND+DIGITS)
        tid = text["reviewTaskId"]
        self.addCleanup(returned.set)
        self.assertEqual(api("approve",taskId=tid)[0],200)
        self.assertTrue(started.wait(2))
        return profile,core,tid,api,returned,calls,callbacks[0]

    @staticmethod
    def guard(profile):
        with profile._db() as db:
            return db.execute("SELECT generation,state FROM result_guard").fetchone()

    @staticmethod
    def result_count(profile):
        with profile._db() as db:
            return db.execute("SELECT count(*) FROM results").fetchone()[0]

    def await_exit(self, core):
        core._worker.join(3)
        self.assertFalse(core._worker.is_alive())
        return core.snapshot()

    def stop_before_release(self, core, tid, api, release):
        reply, done = [], Event()
        def request():
            try:
                status, body = api("stop",taskId=tid)
                state = core.snapshot()
                reply.append((status,body,state))
            finally:
                done.set()
        t = Thread(target=request,daemon=True)
        t.start()
        try:
            self.assertTrue(done.wait(.65),"scoped Stop waited behind the private archive")
            self.assertFalse(release.is_set(),"archive unexpectedly released before Stop")
            self.assertEqual(reply[0][:2],(200,{"ok":True}))
            state = reply[0][2]
            self.assertEqual((state["phase"],state["taskId"]),("stopping",tid))
            self.assertIsNone(state["receipt"])
            self.assertIn("不能撤销此前操作",state["detail"])
            self.assertEqual(api("text",text="排队算 3+4")[0],200)
            self.assertEqual(api("text",text="审阅下一项计算")[0],409)
            self.assertEqual(api("approve",taskId=tid)[0],409)
            self.assertEqual(core._calculator_queue.counts(),(1,0))
        finally:
            if t.is_alive():
                release.set()
                t.join(2)

    def test_late_stop_and_state_visible_while_archive_waits_then_separate_proof(self):
        profile,core,tid,api,returned,calls,callback=self.setup_editor()
        archive_started, release_archive = Event(), Event()
        persist = profile.record_editor_readback
        def delayed(generation, **kwargs):
            archive_started.set()
            if not release_archive.wait(3):
                raise AssertionError("test did not release archive")
            return persist(generation,**kwargs)
        with patch.object(profile,"record_editor_readback",delayed):
            try:
                returned.set()
                self.assertTrue(archive_started.wait(2))
                self.stop_before_release(core,tid,api,release_archive)
                callback({"stage":"target","screen_x":12,"screen_y":34,"control":"draft","space":"windows-uia-screen"})
                self.assertIsNone(core.pointer())
                self.assertEqual(self.guard(profile),(1,"unknown"))
            finally:
                release_archive.set()
                state = self.await_exit(core)
        self.assertEqual(state["receipt"]["status"],"verified")
        self.assertIs(state["receipt"]["archivedLocally"],True)
        self.assertIs(state["receipt"]["stopRequested"],True)
        self.assertIs(state["receipt"]["stopConfirmed"],False)
        self.assertIn("停止请求晚于已完成操作",state["detail"])
        self.assertEqual(self.guard(profile),(1,"editor"))
        self.assertEqual(self.result_count(profile),0)
        self.assertNotIn(DIGITS,str(state))
        self.assertEqual(calls,[(DIGITS,True)])
        self.assertEqual(core._calculator_queue.counts(),(1,0))

    def test_forget_generation_wins_but_same_turn_readback_is_not_replayed(self):
        profile,core,tid,api,returned,calls,_=self.setup_editor()
        archive_started, release_archive = Event(), Event()
        persist = profile.record_editor_readback
        def delayed(generation, **kwargs):
            archive_started.set()
            if not release_archive.wait(3):
                raise AssertionError("test did not release archive")
            return persist(generation,**kwargs)
        with patch.object(profile,"record_editor_readback",delayed):
            try:
                returned.set()
                self.assertTrue(archive_started.wait(2))
                with profile._db() as db:
                    db.execute("UPDATE result_guard SET generation=generation+1,state='history' WHERE k=1")
            finally:
                release_archive.set()
                state = self.await_exit(core)
        self.assertEqual(state["receipt"]["status"],"verified")
        self.assertIs(state["receipt"]["archivedLocally"],False)
        self.assertIn("本机读回凭据未归档",state["detail"])
        self.assertEqual(self.guard(profile),(2,"history"))
        self.assertEqual(self.result_count(profile),0)
        self.assertEqual(api("approve",taskId=tid)[0],409)
        self.assertEqual(calls,[(DIGITS,True)])

    def test_rebound_original_assistant_path_cannot_archive_into_other_profile(self):
        profile,core,tid,_,returned,calls,_=self.setup_editor()
        other = self.profile("different")
        other.begin_result_attempt()
        archive_started, release_archive = Event(), Event()
        persist = profile.record_editor_readback
        def delayed(generation, **kwargs):
            archive_started.set()
            if not release_archive.wait(3):
                raise AssertionError("test did not release archive")
            return persist(generation,**kwargs)
        old_path = profile.path
        try:
            with patch.object(profile,"record_editor_readback",delayed):
                try:
                    returned.set()
                    self.assertTrue(archive_started.wait(2))
                    with core.lock:
                        profile.path = other.path
                finally:
                    release_archive.set()
                    state = self.await_exit(core)
            self.assertIsNone(state["receipt"])
            self.assertIn("档案已变更",state["detail"])
            self.assertEqual(self.guard(other),(1,"unknown"))
            self.assertEqual(self.result_count(other),0)
        finally:
            profile.path = old_path
        self.assertEqual(self.guard(profile),(1,"unknown"))
        self.assertEqual(calls,[(DIGITS,True)])

    def test_unconfirmed_fixture_cleanup_never_enters_archive(self):
        profile,core,_,_,returned,calls,_=self.setup_editor(release=False)
        with patch.object(profile,"record_editor_readback") as archiving:
            returned.set()
            state=self.await_exit(core)
            archiving.assert_not_called()
        self.assertEqual(state["receipt"]["status"],"unverified")
        self.assertNotIn("archivedLocally",state["receipt"])
        self.assertEqual(self.guard(profile),(1,"unknown"))
        self.assertEqual(calls,[(DIGITS,True)])

    def test_actual_private_sqlite_writer_does_not_hold_host_stop_lock(self):
        profile,core,tid,api,returned,calls,_=self.setup_editor()
        if not profile.path.is_file():
            self.skipTest("actual temporary private file not available")
        archive_started, writer_released = Event(), Event()
        persist = profile.record_editor_readback
        writer = sqlite3.connect(profile.path, timeout=.5)
        writer.execute("BEGIN IMMEDIATE")
        def marked(generation, **kwargs):
            archive_started.set()
            return persist(generation,**kwargs)
        with patch.object(profile,"record_editor_readback",marked):
            try:
                returned.set()
                self.assertTrue(archive_started.wait(2))
                self.stop_before_release(core,tid,api,writer_released)
                self.assertEqual(self.guard(profile),(1,"unknown"))
            finally:
                writer.rollback()
                writer.close()
                writer_released.set()
                state = self.await_exit(core)
        self.assertTrue(state["receipt"]["archivedLocally"])
        self.assertEqual(self.guard(profile),(1,"editor"))
        self.assertEqual(calls,[(DIGITS,True)])

    def test_generic_readback_does_not_archive_in_rebound_path_even_with_same_generation(self):
        for kind in ("calculator","ordinary_draft"):
            with self.subTest(kind=kind):
                profile, other = self.profile(), self.profile("replacement")
                self.assertEqual(other.begin_result_attempt(),1)
                self.assertEqual(self.guard(other),(1,"unknown"))
                writes = []
                def calc(left, op, right, *, approved, cancelled, on_event):
                    self.assertEqual((left, op, right, approved, cancelled()),(3,"+",4,True,False))
                    writes.append((left,op,right))
                    return {"status":"verified","result":7,"evidence":"native-calculator-display"}
                def draft(text, *, approved, cancelled, on_event):
                    self.assertEqual((text,approved,cancelled()),("synthetic draft",True,False))
                    writes.append(text)
                    legacy = verified(text, app="Notepad", evidence="native-editor-readback")
                    legacy.pop("releaseConfirmed")
                    return legacy
                core = Host(profile,executor=calc,draft_executor=draft,enable_draft=True)
                name = "record_result" if kind == "calculator" else "record_editor_readback"
                command = "算 3+4" if kind == "calculator" else "在系统编辑器写未保存草稿：synthetic draft"
                status, pending = http_command(core,{"kind":"text","text":command})
                self.assertEqual(status,200)
                entered, resume = Event(), Event()
                persist = getattr(profile,name)
                def delayed(*values, **kwargs):
                    entered.set()
                    if not resume.wait(3):
                        raise AssertionError("test did not release generic archive")
                    return persist(*values,**kwargs)
                old = profile.path

                # Real file fixtures naturally route by Assistant.path; mirror
                # that property only for the headless memory-profile variant.
                @contextmanager
                def memory_path(*, expected_path=None):
                    path = profile.path
                    if expected_path is not None and path != expected_path:
                        raise ValueError("wrong private profile")
                    target = other if path == other.path else profile
                    with target.lock, target.db:
                        yield target.db
                routing = patch.object(profile,"_db",memory_path) if hasattr(profile,"db") else nullcontext()
                try:
                    with routing, patch.object(profile,name,delayed):
                        try:
                            self.assertEqual(http_command(core,{"kind":"approve","taskId":pending["reviewTaskId"]})[0],200)
                            self.assertTrue(entered.wait(2))
                            with core.lock:
                                profile.path = other.path
                        finally:
                            resume.set()
                            state = self.await_exit(core)
                    self.assertEqual(self.guard(other),(1,"unknown"))
                    self.assertEqual(self.result_count(other),0)
                    self.assertIsNone(state["receipt"])
                    self.assertIn("档案已变更",state["detail"])
                finally:
                    profile.path = old
                self.assertEqual(self.guard(profile),(1,"unknown"))
                self.assertEqual(self.result_count(profile),0)
                self.assertEqual(len(writes),1)

    def test_ordinary_editor_unbound_platform_receipt_keeps_existing_behavior(self):
        profile = self.profile()
        seen = []
        def editor(text, *, approved, cancelled, on_event):
            seen.append((text,approved,cancelled()))
            receipt = verified(text, app="Notepad", evidence="native-editor-readback")
            receipt.pop("releaseConfirmed")
            return receipt
        core=Host(profile,draft_executor=editor,enable_draft=True)
        _, pending = http_command(core,{"kind":"text","text":"在系统编辑器写未保存草稿：fictional"})
        self.assertEqual(http_command(core,{"kind":"approve","taskId":pending["reviewTaskId"]})[0],200)
        state = self.await_exit(core)
        self.assertEqual((state["receipt"]["status"],state["receipt"]["evidence"]),
                         ("verified","native-editor-readback"))
        self.assertNotIn("archivedLocally",state["receipt"])
        self.assertEqual(self.guard(profile),(1,"editor"))
        self.assertEqual(seen,[("fictional",True,False)])
        self.assertNotIn("fictional",str(state))

    def test_legacy_non_assistant_result_uses_existing_one_argument_callback(self):
        class Legacy:
            def __init__(self):
                self.persisted = []
            def due(self):
                return []
            def record_result(self, message):
                self.persisted.append(message)
        adapter = Legacy()
        core = Host(adapter,executor=lambda *args,**kw:{
            "status":"verified","result":7,"evidence":"native-calculator-display"})
        _, pending = http_command(core,{"kind":"text","text":"算 3+4"})
        self.assertEqual(http_command(core,{"kind":"approve","taskId":pending["reviewTaskId"]})[0],200)
        state = self.await_exit(core)
        self.assertEqual(state["receipt"]["status"],"verified")
        self.assertEqual(adapter.persisted,[state["detail"]])
        self.assertNotIn("未能保存",state["detail"])
