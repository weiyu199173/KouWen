"""Real in-tree counter process; no browser/OS/network target."""
from os import getpid
from threading import Event, Thread, get_ident
from time import monotonic, sleep
from unittest import TestCase

from .pointing_ipc_fixture import Delivery, OwnedCounterFixture, Queued
from .pointing_probe import Hit, OwnedPointer
from .workflow import BrowserScope
from .workflow_browser import DomProof


class Reader:
    def __init__(self):
        self.instance="qa-first-document"
        self.hit=Hit("owned-row","owned-revision",7,(0,0,30,20))
        self.armed=False

    def arm(self):
        self.armed=True
        return True

    def fixture_instance(self):
        return self.instance

    def read(self):
        return self.hit


def progress(trial, stop):
    for stage in ("queued","prechecked","before_commit","before_receipt"):
        trial.pause(stage)
        if stage==stop:
            return
        trial.advance()


class CounterIPC(TestCase):
    def pending(self, f, source=None):
        reader=source or Reader()
        self.assertTrue(f.grant(reader,observe=True,share=True))
        item=f.prepare()
        self.assertIsNotNone(item)
        job=f.queue(item)
        self.assertIsNotNone(job)
        return item,job

    def submit(self,f,job):
        with f.receiver(job) as trial:
            self.assertNotEqual(trial.pid,getpid())
            progress(trial,"before_receipt")
            trial.advance()
            return trial.outcome()

    def test_observation_does_not_implicitly_deliver_and_requires_identity(self):
        with OwnedCounterFixture() as f:
            reader=Reader()
            self.assertTrue(reader.arm())
            self.assertFalse(f.grant(reader,observe=True,share=False))
            self.assertFalse(f.grant(reader,observe=False,share=True))
            self.assertIsNone(f.prepare())
            reader.instance=None
            self.assertFalse(f.grant(reader,observe=True,share=True))
            self.assertIsNone(f.prepare())
            self.assertEqual(f.audit_count,0)
            with self.assertRaises(RuntimeError):
                with f.receiver(Queued("not an opaque job")):
                    self.fail("should not launch")

    def test_real_owned_pointer_api_through_first_party_page_double(self):
        class BrowserDouble:
            scope=BrowserScope(12345,"qa-"+"a"*24)
            _keys={"atlas-lake":"镜湖"}
            _owner=get_ident()
            shown=True
            armed=False

            def __init__(self):
                self._page=self

            def _watch_loss(self, listener):
                self.watch_loss=listener
                return self.shown

            def _assert_owner(self):
                assert self._owner==get_ident()

            def _current(self,scope,row):
                return scope is self.scope and row in self._keys and self.shown

            def evaluate(self,fn):
                if "Object.defineProperty" in fn:
                    self.armed=True
                    return True
                if "'off'" in fn:
                    self.armed=False
                    return True
                if self.armed:
                    return {"key":"镜湖","id":10,"bounds":[1,2,10,20],"age":13.}

            def read_dom(self,scope,row):
                assert self._current(scope,row)
                return DomProof(row,"dummy-revision","never exported",True)

        with OwnedCounterFixture() as f:
            browser=BrowserDouble()
            pointer=OwnedPointer(browser)
            self.assertTrue(f.grant(pointer,observe=True,share=True))
            item=f.prepare()
            self.assertIsNotNone(item)
            browser.shown=False  # Same artificial page, but ownership validity no longer proven.
            self.assertIsNone(pointer.fixture_instance())
            self.assertIsNone(f.queue(item))
            browser.shown=True
            self.assertTrue(f.grant(pointer,observe=True,share=True))
            job=f.queue(f.prepare())
            self.assertIsNotNone(job)
            self.assertIs(self.submit(f,job),Delivery.COMMITTED)
            f.revoke_delivery()
            self.assertTrue(browser.armed)  # Revoking delivery does not stop observation.
            pointer.stop_observing()
            self.assertFalse(browser.armed)
            self.assertEqual(f.audit_count,1)

    def test_missing_or_changed_source_during_queue_does_not_enter_process(self):
        with OwnedCounterFixture() as f:
            reader=Reader()
            self.assertTrue(f.grant(reader,observe=True,share=True))
            for identity in (None,"qa-different-document"):
                reader.instance="qa-first-document"
                ticket=f.prepare()
                self.assertIsNotNone(ticket)
                reader.instance=identity
                self.assertIsNone(f.queue(ticket))
            reader.instance="qa-first-document"
            reader.hit=Hit("owned-row","",7,(0,0,30,20))
            self.assertIsNone(f.prepare())
            self.assertEqual(f.audit_count,0)

    def test_revoke_can_win_during_owner_reread_without_stopping_observation(self):
        with OwnedCounterFixture() as f:
            reader=Reader()
            self.assertTrue(f.grant(reader,observe=True,share=True))
            ticket=f.prepare()
            entered,closed=Event(),Event()

            def slow_read():
                entered.set()
                assert closed.wait(2)
                return reader.hit

            def revoke():
                assert entered.wait(2)
                f.revoke_delivery()
                closed.set()

            reader.read=slow_read
            thread=Thread(target=revoke)
            thread.start()
            try:
                self.assertIsNone(f.queue(ticket))
                self.assertTrue(closed.is_set())
            finally:
                closed.set()
                thread.join(2)
            self.assertTrue(reader.armed)
            self.assertEqual(f.audit_count,0)

    def test_revoke_at_each_precommit_barrier_wins_and_old_job_cannot_use_new_grant(self):
        for stage in ("queued","prechecked","before_commit"):
            with self.subTest(stage=stage), OwnedCounterFixture() as f:
                reader=Reader()
                item,job=self.pending(f,reader)
                with f.receiver(job) as trial:
                    progress(trial,stage)
                    if stage!="queued":
                        self.assertIs(trial.prechecked,True)
                    f.revoke_delivery()
                    self.assertTrue(f.grant(reader,observe=True,share=True))
                    self.assertLess(monotonic(),item.deadline)  # no expiry explanation for this test
                    trial.advance()
                    if stage=="queued":
                        trial.pause("prechecked")
                        self.assertIs(trial.prechecked,False)
                        trial.advance()
                    if stage!="before_commit":
                        trial.pause("before_commit")
                        trial.advance()
                    trial.pause("before_receipt")
                    self.assertEqual(f.audit_count,0)
                    trial.advance()
                    self.assertIs(trial.outcome(),Delivery.REJECTED)
                self.assertEqual(f.audit_count,0)
                fresh=f.queue(f.prepare())
                self.assertIsNotNone(fresh)
                self.assertIs(self.submit(f,fresh),Delivery.COMMITTED)
                self.assertEqual(f.audit_count,1)

    def test_withdraw_after_commit_cannot_undo_it_or_say_never_delivered(self):
        with OwnedCounterFixture() as f:
            _,job=self.pending(f)
            with f.receiver(job) as trial:
                progress(trial,"before_receipt")
                self.assertEqual(f.audit_count,1)
                f.revoke_delivery()
                self.assertEqual(f.audit_count,1)
                trial.advance()
                self.assertIs(trial.outcome(),Delivery.COMMITTED)
            self.assertEqual(f.audit_count,1)

    def test_lost_receipt_is_unknown_no_automatic_repeat_and_restart_rejects_replay(self):
        with OwnedCounterFixture() as f:
            _,job=self.pending(f)
            with f.receiver(job) as trial:
                old_pid=trial.pid
                progress(trial,"before_receipt")
                self.assertEqual(f.audit_count,1)
                trial.crash()
                self.assertIs(trial.outcome(),Delivery.UNKNOWN)
            self.assertEqual(f.audit_count,1)  # no scheduler/retry after UNKNOWN
            # Explicit duplicate injection for QA only; restart from the same ledger.
            with f.receiver(job) as duplicate:
                self.assertNotEqual(old_pid,duplicate.pid)
                progress(duplicate,"before_receipt")
                self.assertEqual(f.audit_count,1)
                duplicate.advance()
                self.assertIs(duplicate.outcome(),Delivery.REJECTED)
            self.assertEqual(f.audit_count,1)

    def test_timeout_receipt_stays_unknown_even_if_late_ack_is_delivered(self):
        with OwnedCounterFixture() as f:
            _,job=self.pending(f)
            with f.receiver(job) as trial:
                progress(trial,"before_receipt")
                self.assertIs(trial.outcome(0),Delivery.UNKNOWN)
                trial.advance()
                self.assertTrue(trial._reports.poll(2))  # Late response really reached IPC.
                self.assertIs(trial.outcome(),Delivery.UNKNOWN)
            self.assertEqual(f.audit_count,1)

    def test_ticket_expiration_before_commit_is_rejected_separately(self):
        with OwnedCounterFixture() as f:
            item,job=self.pending(f)
            with f.receiver(job) as trial:
                progress(trial,"before_commit")
                sleep(max(0.,item.deadline-monotonic())+.005)
                trial.advance()
                trial.pause("before_receipt")
                trial.advance()
                self.assertIs(trial.outcome(),Delivery.REJECTED)
            self.assertEqual(f.audit_count,0)
