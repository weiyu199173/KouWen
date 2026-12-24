"""Independent observed DSH pagination contract (no SDK, real API or device).

All rows are local fictional observations admitted by the original journal;
synthetic corruption / replacement are limited to a disposable profile.
"""
import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from desktop import host
from desktop.assistant import delegation, task_history
from desktop.assistant.session import Assistant


class IndependentHistoryPageTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"fictional.sqlite3"
        self.app = Assistant(self.path)
        self.core = None
        self.addCleanup(self.cleanup_owner)

    def cleanup_owner(self):
        if self.core is not None:
            self.core.begin_shutdown()
        owner = getattr(self.app, "_dsh_live_creator", None)
        if owner:
            owner.close()

    def seed(self, project, count):
        task = delegation.start(self.app, project, "private fictional goal")
        for turn in range(1, count + 1):
            ticket = task_history.begin(self.app, task, turn, kind="text",
                                        receiver="local_fixture")
            self.assertIsNotNone(ticket)
            self.assertTrue(task_history.append(self.app, ticket, ["accepted","reply"]))
        return task

    def setup_host(self, count):
        self.seed("B", 3)  # physical SQLite PK intentionally differs from A's local ordinal
        task = self.seed("A", count)
        self.core = host.Host(self.app, dsh_project_name="A")
        return task

    @staticmethod
    def payload(h, **changes):
        return dict({"kind":"dsh_history_page","scope":h["scope"],"cursor":h["cursor"]},
                    **changes)

    @staticmethod
    def ordinals(page):
        return [r["ordinal"] for r in page["records"]]

    def durable_rows(self):
        with sqlite3.connect(self.path) as db:
            return (db.execute("SELECT * FROM observed_dsh_turn ORDER BY ordinal").fetchall(),
                    db.execute("SELECT * FROM observed_dsh_epoch ORDER BY scope").fetchall())

    def test_exact_keyset_all_three_pages_nonexecution_and_one_use(self):
        task = self.setup_host(45)
        before = self.durable_rows()
        latest_live = delegation.latest(self.app,"A")
        first = self.core.snapshot()["dshTaskHistory"]
        self.assertEqual(self.ordinals(first), list(range(45,25,-1)))
        self.assertEqual(first["cursor"],self.core.snapshot()["dshTaskHistory"]["cursor"])
        for bad in (dict(self.payload(first), rawOrdinal=26),
                    self.payload(first,scope="f"*32),self.payload(first,cursor="f"*32),
                    self.payload(first,cursor=26),self.payload(first,kind="dsh_stop")):
            self.assertIsNone(self.core.task_history_page(bad))
        second=self.core.task_history_page(self.payload(first))
        self.assertEqual(self.ordinals(second),list(range(25,5,-1)))
        self.assertIsNone(self.core.task_history_page(self.payload(first)))
        third=self.core.task_history_page(self.payload(second))
        self.assertEqual(self.ordinals(third),list(range(5,0,-1)))
        self.assertFalse(third["hasMore"])
        self.assertNotIn("cursor",third)
        self.assertIsNone(self.core.task_history_page(self.payload(second)))
        for page in (first,second,third):
            self.assertEqual(page["scope"],first["scope"])
            self.assertEqual(set(page)-{"cursor"},{"schema","scope","records","hasMore"})
            for row in page["records"]:
                self.assertEqual(row["taskId"],task.task_id)
                self.assertEqual(row["receiver"],"local_fixture")
            self.assertNotIn("private fictional goal",json.dumps(page))
        self.assertEqual(self.durable_rows(),before)
        self.assertEqual(delegation.latest(self.app,"A"),latest_live)

    def test_new_insert_invalidates_old_latest_and_new_keyset_is_complete(self):
        self.setup_host(25)
        first=self.core.snapshot()["dshTaskHistory"]
        task=delegation.latest(self.app,"A")
        self.assertIsNotNone(task)
        ticket=task_history.begin(self.app,task,26,kind="text",receiver="local_fixture")
        self.assertIsNotNone(ticket)
        advanced=self.core.snapshot()["dshTaskHistory"]
        self.assertEqual(advanced["scope"],first["scope"])
        self.assertNotEqual(advanced["cursor"],first["cursor"])
        self.assertIsNone(self.core.task_history_page(self.payload(first)))
        older=self.core.task_history_page(self.payload(advanced))
        self.assertEqual(self.ordinals(advanced)+self.ordinals(older),list(range(26,0,-1)))

    def test_switch_during_read_and_external_forget_reject_old_cursor(self):
        self.setup_host(25)
        first=self.core.snapshot()["dshTaskHistory"]
        read=task_history.list_before
        fresh=[]
        def switch(*args,**kw):
            result=read(*args,**kw)
            self.core.dsh_project="B"
            self.core.dsh_project="A"
            fresh.append(self.core.snapshot()["dshTaskHistory"])
            return result
        with patch.object(task_history,"list_before",side_effect=switch):
            self.assertIsNone(self.core.task_history_page(self.payload(first)))
        self.assertNotEqual(fresh[0]["scope"],first["scope"])
        self.assertIsNotNone(self.core.task_history_page(self.payload(fresh[0])))
        current=self.core.snapshot()["dshTaskHistory"]
        self.assertTrue(task_history.forget(self.app,"A"))
        self.assertIsNone(self.core.task_history_page(self.payload(current)))
        self.assertEqual(self.core.snapshot()["dshTaskHistory"]["records"],[])
        self.assertEqual(len(task_history.list_recent(self.app,"B")["records"]),3)

    def test_invalid_older_row_denies_whole_page_and_missing_anchor(self):
        self.setup_host(25)
        first=self.core.snapshot()["dshTaskHistory"]
        internal=task_history.list_recent(self.app,"A")
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE observed_dsh_turn SET status='reply',text_events='[\"accepted\"]' WHERE scope='project:A' AND local_no=4")
        self.assertIsNone(self.core.task_history_page(self.payload(first)))
        with sqlite3.connect(self.path) as db:
            db.execute("DELETE FROM observed_dsh_turn WHERE ordinal=?",(internal["_before"],))
        self.assertIsNone(task_history.list_before(self.app,"A",epoch=internal["_epoch"],before=internal["_before"]))

    def test_observed_profile_replacement_retires_both_pending_view_slots(self):
        self.setup_host(45)
        first=self.core.snapshot()["dshTaskHistory"]
        older=self.core.task_history_page(self.payload(first))
        latest=self.core.snapshot()["dshTaskHistory"]
        archived=self.path.with_suffix(".fixture-original")
        self.path.rename(archived)
        try:
            Assistant(self.path)
            self.assertIsNone(self.core.task_history_page(self.payload(older)))
        finally:
            self.path.unlink(missing_ok=True)
            archived.rename(self.path)
        # Once a read has observed the replacement, an unused cursor from the
        # old view cannot revive by restoring the exact old inode.
        self.assertIsNone(self.core.task_history_page(self.payload(latest)))
        refreshed=self.core.snapshot()["dshTaskHistory"]
        self.assertNotEqual(refreshed["scope"],latest["scope"])
        self.assertIsNotNone(self.core.task_history_page(self.payload(refreshed)))


if __name__=="__main__":
    unittest.main()
