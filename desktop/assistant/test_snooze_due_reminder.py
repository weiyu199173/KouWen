"""Synthetic due reminders in real SQLite; no native notifications or snooze route."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier, Event
import unittest
from unittest.mock import patch

from desktop.host import Host
from . import Assistant
from .test_host_reminder_dedup import DUE_AT, NOW, _host_command


class _SnapshotClock(Assistant):
    """Only the clock is injected into the current real Host read projection."""
    def __init__(self,path,clock):
        super().__init__(path)
        self.clock=clock

    def due(self,now=None):
        return super().due(self.clock if now is None else now)


class SnoozeDueReminderTests(unittest.TestCase):
    def setUp(self):
        work=TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.path=Path(work.name)/"state.sqlite3"
        self.due_at=int(DUE_AT.timestamp())

    def _add(self, text="明早九点提醒我核对星图", *, path=None):
        p=path or self.path
        self.assertIn("已设置",_host_command(p,text)["detail"])

    def _rows(self,path=None):
        with Assistant(path or self.path)._db() as db:
            return db.execute("SELECT id,at,body FROM reminders ORDER BY id").fetchall()

    def _snapshot(self,now=DUE_AT,path=None):
        return Host(_SnapshotClock(path or self.path,now)).snapshot()["reminder"]

    def test_from_real_host_due_projection_moves_same_row_by_five_minutes(self):
        self._add()
        shown=self._snapshot()
        self.assertEqual(shown,{"id":1,"at":self.due_at,"text":"核对星图"})
        a=Assistant(self.path)  # separate connection from the displayed state
        receipt=a.snooze_due_reminder(shown["id"],shown["at"],now=DUE_AT)
        self.assertEqual(receipt,{"id":1,"at":self.due_at+300,"previousAt":self.due_at})
        self.assertEqual(self._rows(),[(1,self.due_at+300,"核对星图")])
        self.assertIsNone(self._snapshot())
        self.assertIsNone(self._snapshot(DUE_AT+timedelta(seconds=299,microseconds=999_999)))
        shown_again=self._snapshot(DUE_AT+timedelta(minutes=5))
        self.assertEqual(shown_again,{**shown,"at":self.due_at+300})

    def test_stale_token_refused_even_when_same_id_is_due_again(self):
        self._add()
        old=self._snapshot()
        a=Assistant(self.path)
        self.assertIsNotNone(a.snooze_due_reminder(old["id"],old["at"],now=DUE_AT))
        second_time=DUE_AT+timedelta(minutes=5)
        newer=self._snapshot(second_time)
        self.assertEqual(newer["id"],old["id"])
        self.assertIsNone(a.snooze_due_reminder(old["id"],old["at"],now=second_time))
        self.assertEqual(self._snapshot(second_time),newer)
        changed=a.snooze_due_reminder(newer["id"],newer["at"],now=second_time)
        self.assertEqual(changed,{"id":1,"at":self.due_at+600,"previousAt":self.due_at+300})

    def test_future_missing_wrong_types_and_other_profile_never_change(self):
        self._add()
        second=self.path.parent/"other-profile"/"state.sqlite3"
        self._add("明早八点提醒我别的事项",path=second)
        a=Assistant(self.path)
        original=self._rows()
        other_rows=self._rows(second)
        foreign=self._snapshot(path=second)
        self.assertEqual(foreign["id"],1)  # same integer in a different profile
        self.assertIsNone(a.snooze_due_reminder(foreign["id"],foreign["at"],now=DUE_AT))
        self.assertIsNone(a.snooze_due_reminder(1,self.due_at,now=DUE_AT-timedelta(microseconds=200)))
        for rid,at in ((2,self.due_at),(1,self.due_at-1),(True,self.due_at),(1,True),(0,self.due_at),
                       (1,0),("1",self.due_at),(1,float(self.due_at)),(1<<63,self.due_at),(1,1<<63)):
            with self.subTest(rid=rid,at=at):
                self.assertIsNone(a.snooze_due_reminder(rid,at,now=DUE_AT))
        self.assertEqual(self._rows(),original)
        self.assertEqual(self._rows(second),other_rows)

    def test_duplicate_destination_never_merges_or_creates_and_other_body_is_distinct(self):
        self._add()
        self._add("明天09:05提醒我核对星图")
        a=Assistant(self.path)
        original=self._rows()
        self.assertIsNone(a.snooze_due_reminder(1,self.due_at,now=DUE_AT))
        self.assertEqual(self._rows(),original)
        self.assertIn("已取消",_host_command(self.path,"取消提醒2")["detail"])
        self._add("明天09:05提醒我提交封面")
        self.assertIsNotNone(a.snooze_due_reminder(1,self.due_at,now=DUE_AT))
        self.assertEqual(self._rows(),[(1,self.due_at+300,"核对星图"),(3,self.due_at+300,"提交封面")])

    def test_only_current_first_due_under_same_timestamp_and_oldest_time(self):
        self._add("明早九点提醒我第一个编号")
        self._add("明早九点提醒我第二个编号")
        self._add("明早八点提醒我第三个编号但时间更早")
        a=Assistant(self.path)
        before=self._rows()
        self.assertEqual(self._snapshot()["id"],3)
        self.assertIsNone(a.snooze_due_reminder(1,self.due_at,now=DUE_AT))
        self.assertIsNone(a.snooze_due_reminder(2,self.due_at,now=DUE_AT))
        self.assertEqual(self._rows(),before)
        self.assertTrue(a.ack_reminder(3,now=DUE_AT))
        self.assertEqual(self._snapshot()["id"],1)
        self.assertIsNone(a.snooze_due_reminder(2,self.due_at,now=DUE_AT))
        self.assertIsNotNone(a.snooze_due_reminder(1,self.due_at,now=DUE_AT))
        self.assertEqual(self._snapshot()["id"],2)

    def test_clock_backwards_or_new_target_within_one_second_does_not_write(self):
        self._add()
        a=Assistant(self.path)
        before=self._rows()
        for later in (DUE_AT-timedelta(milliseconds=2),DUE_AT+timedelta(seconds=299),
                      DUE_AT+timedelta(seconds=301)):
            with self.subTest(later=later):
                with patch("desktop.assistant.session._now",side_effect=(DUE_AT,later)) as clock:
                    self.assertIsNone(a.snooze_due_reminder(1,self.due_at))
                    self.assertEqual(clock.call_count,2)
                self.assertEqual(self._rows(),before)

    def test_wall_clock_is_sampled_after_waiting_for_sqlite_writer(self):
        self._add()
        a=Assistant(self.path)
        lock_holder=Assistant(self.path)
        attempted=Event()
        may_sample=Event()
        clock_samples=[]
        original_db=a._db

        @contextmanager
        def traced():
            with original_db() as db:
                db.set_trace_callback(lambda statement: attempted.set()
                                      if statement == "BEGIN IMMEDIATE" else None)
                yield db

        def sample(_now):
            clock_samples.append(may_sample.is_set())
            return DUE_AT+timedelta(seconds=42) if may_sample.is_set() else DUE_AT

        with patch.object(a,"_db",traced), patch("desktop.assistant.session._now",side_effect=sample):
            with ThreadPoolExecutor(max_workers=1) as pool:
                with lock_holder._db() as db:
                    db.execute("BEGIN IMMEDIATE")
                    worker=pool.submit(a.snooze_due_reminder,1,self.due_at)
                    self.assertTrue(attempted.wait(2))
                    self.assertEqual(clock_samples,[])
                    self.assertFalse(worker.done())
                    may_sample.set()
                result=worker.result(timeout=4)
        self.assertEqual(clock_samples,[True,True])
        self.assertEqual(result,{"id":1,"at":self.due_at+342,"previousAt":self.due_at})

    def test_genuinely_overdue_is_still_eligible_and_fractional_now_does_not_shorten(self):
        self._add()
        old_now=DUE_AT+timedelta(days=10,microseconds=900_000)
        shown=self._snapshot(old_now)
        self.assertEqual(shown["at"],self.due_at)
        a=Assistant(self.path)
        result=a.snooze_due_reminder(shown["id"],shown["at"],now=old_now)
        self.assertEqual(result["at"],int(old_now.timestamp())+301)
        self.assertGreaterEqual(result["at"]-old_now.timestamp(),300)
        self.assertLess(result["at"]-old_now.timestamp(),301)
        self.assertEqual(self._rows(),[(1,result["at"],"核对星图")])

    def test_simultaneous_approvals_only_one_first_due_revision_wins(self):
        self._add()
        seen=self._snapshot()
        gate=Barrier(4)
        def attempt(_index):
            a=Assistant(self.path)
            gate.wait(3)
            return a.snooze_due_reminder(seen["id"],seen["at"],now=DUE_AT)
        with ThreadPoolExecutor(max_workers=4) as pool:
            results=list(pool.map(attempt,range(4)))
        self.assertEqual([r for r in results if r is not None],
                         [{"id":1,"at":self.due_at+300,"previousAt":self.due_at}])
        self.assertEqual(self._rows(),[(1,self.due_at+300,"核对星图")])

    def test_concurrent_ack_and_snooze_cannot_both_win(self):
        self._add()
        seen=self._snapshot()
        gate=Barrier(2)
        def snooze():
            a=Assistant(self.path)
            gate.wait(3)
            return a.snooze_due_reminder(seen["id"],seen["at"],now=DUE_AT)
        def dismiss():
            a=Assistant(self.path)
            gate.wait(3)
            return a.ack_due_reminder(seen["id"],seen["at"],now=DUE_AT)
        with ThreadPoolExecutor(max_workers=2) as pool:
            first=pool.submit(snooze)
            second=pool.submit(dismiss)
            snoozed, acknowledged=first.result(timeout=5),second.result(timeout=5)
        self.assertNotEqual(snoozed is not None,acknowledged)
        if acknowledged:
            self.assertEqual(self._rows(),[])
        else:
            self.assertEqual(self._rows(),[(1,self.due_at+300,"核对星图")])
            self.assertFalse(Assistant(self.path).ack_reminder(1,now=DUE_AT))

    def test_ordinary_text_does_not_grant_snooze_or_dismiss(self):
        self._add()
        before=self._rows()
        for phrase in ("五分钟后再提醒","推迟五分钟","snooze 5 min"):
            detail=_host_command(self.path,phrase)["detail"]
            self.assertNotIn("已设置",detail)
            self.assertNotIn("已改期",detail)
            self.assertEqual(self._rows(),before)


if __name__=="__main__":
    unittest.main()
