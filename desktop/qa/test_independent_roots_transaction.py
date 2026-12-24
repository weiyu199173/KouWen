"""Original Host, real temporary SQLite and owned worker-group / TLS substitutes.

No production FIFO caller, real ASR/KWS, SDK, API, screen, input or actual user.
Phase 1 tests only registration and activation CAS; Host publication/queue
drain and session attention are intentionally the later independent slice.
"""
from dataclasses import replace
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
from threading import Event
import unittest
from unittest.mock import patch

from desktop.assistant import Assistant,delegation
from desktop.assistant import test_natural_host_prebind_gap_independent as prebind
from desktop.assistant.independent_roots import IndependentRootFIFO
from desktop.assistant.public_search_wire import MODEL_PATH,_dump
from desktop.assistant.test_public_search_wire import wire_body
from desktop.qa import test_native_natural_next_root as existing


@unittest.skipUnless(shutil.which('openssl'),'owned TLS test needs openssl')
class IndependentRoots(unittest.TestCase):
    marks=existing.NextRoot.marks
    wake=existing.NextRoot.wake
    speak=existing.NextRoot.speak
    wait=existing.NextRoot.wait

    def setUp(self):
        existing.NextRoot.setUp(self)
        self.g=self.h.dsh;self.app=self.h.assistant
        self.entered,self.release,self.done=Event(),Event(),Event()
        self.addCleanup(self.release.set)
        def exchange(owner,request_id,content,admit,*,current,on_progress,**kw):
            try:
                self.assertTrue(current());self.assertTrue(admit())
                # One actual independently validated TLS model receipt before
                # holding the SDK substitute. No real provider or Node.
                t=self.access._active
                self.access._relay._request(MODEL_PATH,t.token,_dump(wire_body(content['goal'])))
                self.entered.set();self.assertTrue(self.release.wait(8))
                return "合成模型创作：落日的短剧。"
            finally:self.done.set()
        self.enterContext(patch.object(self.g,"_exchange",side_effect=exchange))
        self.wake("写一个日落短剧")
        self.wait(self.entered.is_set)
        self.wait(lambda:self.session.view()["naturalAcceptedTurns"]==1)
        self.a=self.h._dsh_task;self.old_ticket=self.access._active
        with self.h.lock:self.fifo=IndependentRootFIFO(self.h,self.session,self.a)
        self.addCleanup(self.close_fifo)

    def close_fifo(self):
        with self.h.lock:self.fifo.close()
        self.release.set()
        self.done.wait(2)
        self.g.reset()
        self.g.natural_shutdown_confirmed(3)

    def rows(self):
        with sqlite3.connect(self.app.path) as db:
            return (delegation._row(db),db.execute("SELECT * FROM dsh_host_life").fetchall(),
                    db.execute("SELECT ordinal,task_id,state FROM dsh_independent_fifo ORDER BY ordinal").fetchall())

    def add(self,goal):
        with self.h.lock:return self.fifo.register(goal)

    def activate(self,t):
        with self.h.lock:return self.fifo.activate(t,self.a)

    def finish_a(self):
        self.release.set();self.wait(self.done.is_set)
        self.wait(lambda:self.session.view()["naturalReplies"]==1)
        self.assertEqual(self.h.snapshot()["replySource"],"dsh_text_reply")
        self.assertIs(self.h._dsh_task,self.a)

    def assert_wire(self,n=1):
        r=self.access.report()
        self.assertEqual((r["bound_turns"],r["messages_attempted"],r["messages_validated"],r["search_attempted"]),(1,n,n,0))
        self.assertEqual(len(self.srv.model_calls),n)
        self.assertEqual(self.srv.denied,0)

    def real_owned_group(self):
        # Same original previously verified parent+child drain fixture,
        # strictly purpose-created own group, not any user/actual SDK process.
        p=subprocess.Popen([sys.executable,"-c",
            'import subprocess,sys; c=subprocess.Popen([sys.executable,"-c","import time; time.sleep(30)"]); print(c.pid,flush=True); sys.stdin.read()'],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,start_new_session=True)
        pid=int(p.stdout.readline())
        self.assertEqual(os.getpgid(pid),p.pid)
        with self.g._guard:
            self.assertIsNone(self.g._process);self.g._process=p;self.g._scope=(self.a.task_id,1)
        return p,pid

    def test_actual_fifo_does_not_replace_active_before_terminal_or_group_release(self):
        before=self.rows();b=self.add("帮我安排虚构读书计划");c=self.add("再整理虚构学习清单")
        self.assertIsNotNone(b);self.assertIsNotNone(c)
        self.assertEqual((b.ordinal,c.ordinal,self.fifo.accepted),(2,3,3))
        self.assertEqual(self.rows()[:2],before[:2])  # both singleton rows remain A
        for t in (b,c):
            self.assertNotEqual(t.task.task_id,self.a.task_id)
            self.assertFalse(delegation.current(self.app,t.task))
            self.assertIsNone(delegation.state(self.app,t.task))
        with self.h.lock:
            self.assertEqual(self.fifo.pending(),(b,c))
            self.assertIsNone(self.fifo.register("不得接受第四轮"))
            self.assertIsNone(self.fifo.activate(b,self.a))
            self.assertFalse(self.fifo.closed)
        self.assertIs(self.h._dsh_task,self.a)
        self.assertTrue(delegation.current(self.app,self.a))
        self.assert_wire()
        process,pid=self.real_owned_group()
        self.finish_a()
        # Only the real existing private-group reset/drain, not a fabricated
        # "done" string or timeout flag, can clear the predecessor worker.
        self.assertFalse(self.g.natural_shutdown_confirmed(0))
        self.g.reset_task(self.a.task_id,1)
        self.assertTrue(self.g.natural_shutdown_confirmed(3))
        self.assertIsNotNone(process.returncode)
        try:state=Path(f"/proc/{pid}/stat").read_bytes().rsplit(b")",1)[1].split()[0]
        except FileNotFoundError:state=b"X"
        self.assertIn(state,(b"Z",b"X"))
        with self.h.lock:
            self.assertIsNone(self.fifo.activate(c,self.a))  # valid non-head rejected
            self.assertIsNone(self.fifo.activate(replace(b),self.a)) # equal-value unknown ticket
            task=self.fifo.activate(b,self.a)
            self.assertIs(task,b.task)
            # This slice does NOT publish the successor to the Host. The
            # next adapter must retain this same Host lock when doing so.
            self.assertIs(self.h._dsh_task,self.a)
            self.assertEqual((task.task_id,task.revision),(b.task.task_id,1))
            self.assertTrue(delegation.current(self.app,task))
            self.assertFalse(delegation.current(self.app,self.a))
            self.assertEqual(self.rows()[0][:2],(b.task.task_id,1))
            self.assertEqual(self.rows()[1][0][1],b.task.task_id)
            self.assertEqual(self.rows()[2],[(1,self.a.task_id,"ended"),(2,b.task.task_id,"active"),(3,c.task.task_id,"pending")])
            self.assertIsNone(self.fifo.activate(b,self.a))
            self.assertFalse(delegation.revoke(self.app,self.a)) # old exact stop can't revoke B
            self.assertTrue(delegation.current(self.app,b.task))
        self.assertIsNone(self.access.context(self.old_ticket.token));self.assert_wire()
        self.assertTrue(delegation.revoke(self.app,b.task)) # retire fixture-only prepared B

    def test_pending_cancel_no_refund_and_confirmed_stop_can_activate_next_identity(self):
        b,c=self.add("虚构第二目标"),self.add("虚构第三目标")
        self.assertIsNotNone(b);self.assertIsNotNone(c)
        with self.h.lock:
            self.assertTrue(self.fifo.cancel(b))
            self.assertFalse(self.fifo.cancel(b))
            self.assertEqual(self.fifo.accepted,3)
            self.assertIsNone(self.fifo.register("不得接受第四目标"))
            self.assertEqual(self.fifo.pending(),(c,))
            confirmed=self.h.command(dict(kind="dsh_stop",taskId=self.a.task_id,revision=1))
            self.assertTrue(confirmed)
            self.assertTrue(self.fifo.confirm_stop(self.a,confirmed))
        self.release.set();self.wait(self.done.is_set)
        self.assertTrue(self.g.natural_shutdown_confirmed(3))
        self.assertIsNone(self.h._dsh_task)
        new=self.activate(c)
        self.assertIs(new,c.task);self.assertEqual(new.revision,1)
        self.assertEqual(self.rows()[2],[(1,self.a.task_id,"stopped"),(2,b.task.task_id,"cancelled"),(3,c.task.task_id,"active")])
        self.assertEqual(self.fifo.accepted,3);self.assert_wire()
        self.assertTrue(delegation.revoke(self.app,new))

    def test_actual_unknown_stop_does_not_activate_or_retry(self):
        b=self.add("虚构未派发新目标")
        self.assertIsNotNone(b)
        with patch.object(delegation,"revoke",return_value=False) as revoke:
            with self.h.lock:
                confirmed=self.h.command(dict(kind="dsh_stop",taskId=self.a.task_id,revision=1))
                self.assertFalse(confirmed)
                self.assertFalse(self.fifo.confirm_stop(self.a,confirmed))
                self.assertTrue(self.fifo.closed)
                self.assertIsNone(self.fifo.activate(b,self.a))
            self.assertTrue(self.session.shutdown_confirmed(3))
            self.release.set();self.wait(self.done.is_set)
            self.assertEqual(revoke.call_count,1)
        self.assertEqual(self.h.phase,"error");self.assertIs(self.h._dsh_task,self.a)
        self.assertEqual(self.rows()[0][:2],(self.a.task_id,1))
        self.assertEqual(self.fifo.accepted,2);self.assert_wire()

    def test_unknown_group_attempt_is_closed_even_after_later_exit(self):
        b=self.add("虚构下一目标");self.finish_a()
        self.g.reset_task(self.a.task_id,1)
        unknown=object();evt=Event();evt.set()
        with self.g._guard:self.g._draining[unknown]=evt
        self.addCleanup(self.g._draining.clear)
        before=self.rows()
        with patch("desktop.assistant.independent_roots.host_life.Owner") as mint:
            self.assertIsNone(self.activate(b));self.assertTrue(self.fifo.closed)
            mint.assert_not_called()
        self.g._draining.clear()
        self.assertTrue(self.g.natural_shutdown_confirmed(0))
        self.assertIsNone(self.activate(b));self.assertEqual(self.rows(),before)
        self.assertEqual(self.fifo.accepted,2);self.assert_wire()

    def test_observed_selection_change_and_replacement_are_not_recoverable(self):
        b=self.add("虚构等待的目标");self.assertIsNotNone(b)
        saved=self.h.dsh_project
        self.h.dsh_project="另一个虚构项目"
        self.h.dsh_project=saved
        with self.h.lock:
            self.assertIsNone(self.fifo.pending())
            self.assertTrue(self.fifo.closed)
            self.assertIsNone(self.fifo.register("不得复活"))
            self.assertIsNone(self.fifo.activate(b,self.a))
        self.release.set();self.wait(self.done.is_set)
        self.assertEqual(self.fifo.accepted,2);self.assert_wire()

    def test_reservation_writer_busy_is_not_accepted_or_retried(self):
        before=self.rows()
        with sqlite3.connect(self.app.path,timeout=0) as writer:
            writer.execute("BEGIN IMMEDIATE")
            self.assertIsNone(self.add("忙时不得接受"))
        self.assertEqual(self.fifo.accepted,1)
        self.assertTrue(self.fifo.closed)
        self.assertIsNone(self.add("不自动重试"))
        self.assertEqual(self.rows(),before);self.assert_wire()

    def test_replaced_singleton_by_another_host_is_not_adopted(self):
        b=self.add("虚构等待的目标");self.assertIsNotNone(b)
        peer=Assistant(self.app.path)
        task=delegation.start(peer,None,"另一个真实本机独立所有者")
        self.addCleanup(delegation.revoke,peer,task)
        with self.h.lock:
            self.assertIsNone(self.fifo.pending());self.assertTrue(self.fifo.closed)
            self.assertIsNone(self.fifo.activate(b,self.a))
        self.assertTrue(delegation.current(peer,task))
        self.assertFalse(delegation.current(peer,b.task))
        self.assert_wire()

    def test_observed_inode_change_cannot_recover_old_generation(self):
        b=self.add("虚构等待的目标");self.assertIsNotNone(b)
        original=self.app.path;backup=original.with_suffix(".held")
        original.rename(backup)
        try:
            shutil.copyfile(backup,original)
            with self.h.lock:
                self.assertIsNone(self.fifo.pending());self.assertTrue(self.fifo.closed)
        finally:
            original.unlink(missing_ok=True);backup.rename(original)
        with self.h.lock:
            self.assertIsNone(self.fifo.pending())
            self.assertIsNone(self.fifo.activate(b,self.a))
            self.assertIsNone(self.fifo.register("恢复原文件也不复活"))
        self.assertEqual(self.fifo.accepted,2);self.assert_wire()

    def test_legacy_voice_revision_interleaving_cannot_adopt_fifo(self):
        b=self.add("虚构等待的独立目标");self.assertIsNotNone(b)
        # Phase 1 has no real speech/intent router. The ordinary original
        # fake natural-mode correction is intentionally not changed here.
        # If it supersedes A, the old FIFO is permanently non-current.
        self.speak("写另一个日落短剧")
        self.release.set()
        self.wait(lambda:self.h._dsh_task is not None and self.h._dsh_task.revision==2)
        with self.h.lock:
            self.assertIsNone(self.fifo.pending());self.assertTrue(self.fifo.closed)
            self.assertIsNone(self.fifo.activate(b,self.a))
        self.assertFalse(delegation.current(self.app,b.task))
        self.assertEqual(self.fifo.accepted,2)


    def test_real_mode_cannot_construct_even_with_original_local_owner(self):
        # The fixture identity cannot silently become a real capability.
        # Temporarily model the real flag while preserving actual owner;
        # no real configuration, credential or transport is constructed.
        with self.h.lock,patch.object(self.access,"real",True),patch.object(self.session,"_independent_fifo",None):
            with self.assertRaises(ValueError):
                IndependentRootFIFO(self.h,self.session,self.a)
        self.assertFalse(self.fifo.closed);self.assert_wire()


if __name__=="__main__":unittest.main()
