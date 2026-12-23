import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from desktop.assistant import delegation,task_history,dsh_project
from desktop.assistant.session import Assistant
from desktop.assistant.test_team_observation import example


class TaskHistoryTest(TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.app=Assistant(Path(self.tmp.name)/"profile.sqlite3")
        self.addCleanup(self.close_owner,self.app)

    @staticmethod
    def close_owner(app):
        owner=getattr(app,"_dsh_live_creator",None)
        if owner:owner.close()

    def task(self,project=None,goal="fictional private goal"):
        return delegation.start(self.app,project,goal)

    @staticmethod
    def team(task,turn):
        s=example()
        s.update(taskId=task.task_id,revision=task.revision,turn=turn)
        return s

    def test_real_sqlite_restart_multiple_tasks_no_goal_or_authority(self):
        first=self.task()
        a=task_history.begin(self.app,first,1,kind="text",receiver="local_fixture")
        self.assertIsNotNone(a)
        self.assertTrue(task_history.append(self.app,a,["accepted","handoff","sdk_received","reply"]))
        # A successor is a true new foreground task; no task is re-executed.
        second=self.task(goal="different private goal")
        b=task_history.begin(self.app,second,2,kind="team",receiver="local_fixture")
        observed=self.team(second,2)
        self.assertTrue(task_history.append(self.app,b,["accepted","handoff"],observed))
        self.assertFalse(task_history.append(self.app,a,["accepted","handoff","failed"]))
        self.close_owner(self.app)
        reopened=Assistant(self.app.path)
        result=task_history.list_recent(reopened,None)
        self.assertEqual([r["taskId"] for r in result["records"]],[second.task_id,first.task_id])
        self.assertEqual([r["status"] for r in result["records"]],["observing","reply"])
        self.assertIsNone(delegation.latest(reopened,None))
        wire=json.dumps(result)
        for private in ("fictional private goal","different private goal","private producer prose","not shown","title","summary"):
            self.assertNotIn(private,wire)
        self.assertEqual(len(result["records"][0]["team"]["children"]),1)

    def test_project_isolation_and_replaced_profile_never_recognizes_old_ticket(self):
        old=self.task("first")
        ticket=task_history.begin(self.app,old,1,kind="text",receiver="deepseek")
        self.assertTrue(task_history.append(self.app,ticket,["accepted","reply"]))
        new=self.task("other")
        other=task_history.begin(self.app,new,2,kind="text",receiver="deepseek")
        self.assertTrue(task_history.append(self.app,other,["accepted","failed"]))
        self.assertEqual([r["taskId"] for r in task_history.list_recent(self.app,"first")["records"]],[old.task_id])
        self.assertEqual([r["taskId"] for r in task_history.list_recent(self.app,"other")["records"]],[new.task_id])
        self.assertEqual(task_history.list_recent(self.app,None)["records"],[])
        self.assertEqual(task_history.list_recent(self.app,"first")["records"][0]["ordinal"],1)
        self.assertEqual(task_history.list_recent(self.app,"other")["records"][0]["ordinal"],1)
        other_app=Assistant(Path(self.tmp.name)/"other.sqlite3")
        self.assertFalse(task_history.append(other_app,other,["accepted","failed"]))
        self.assertEqual(task_history.list_recent(other_app,"other")["records"],[])

    def test_forget_epoch_rejects_old_ticket_while_new_task_has_new_epoch(self):
        task=self.task("first")
        ticket=task_history.begin(self.app,task,1,kind="text",receiver="local_fixture")
        self.assertTrue(task_history.append(self.app,ticket,["accepted","handoff"]))
        self.assertTrue(task_history.view_current(self.app,"first",ticket.epoch))
        self.assertTrue(task_history.forget(self.app,"first"))
        self.assertFalse(task_history.view_current(self.app,"first",ticket.epoch))
        self.assertFalse(task_history.append(self.app,ticket,["accepted","handoff","reply"]))
        self.assertEqual(task_history.list_recent(self.app,"first")["records"],[])
        successor=self.task("first")
        renewed=task_history.begin(self.app,successor,2,kind="team",receiver="local_fixture")
        self.assertTrue(task_history.append(self.app,renewed,["accepted","handoff"],self.team(successor,2)))
        self.assertEqual([r["taskId"] for r in task_history.list_recent(self.app,"first")["records"]],[successor.task_id])

    def test_actual_local_revoke_is_historical_unknown_not_remote_stop_or_replay(self):
        task=self.task()
        ticket=task_history.begin(self.app,task,1,kind="text",receiver="deepseek")
        self.assertTrue(task_history.append(self.app,ticket,["accepted","handoff"]))
        self.assertFalse(task_history.stopped(self.app,ticket)) # no confirmed revoke yet
        self.assertTrue(delegation.revoke(self.app,task))
        self.assertTrue(task_history.stopped(self.app,ticket))
        self.assertFalse(task_history.append(self.app,ticket,["accepted","handoff","reply"]))
        reopened=Assistant(self.app.path)
        self.assertEqual(task_history.list_recent(reopened,None)["records"][0]["status"],"withdrawn")
        self.assertIsNone(delegation.latest(reopened,None))

    def test_team_static_false_complete_and_rewritten_event_rejected(self):
        task=self.task()
        ticket=task_history.begin(self.app,task,1,kind="team",receiver="local_fixture")
        observed=self.team(task,1)
        self.assertFalse(task_history.append(self.app,ticket,["accepted","reply"],observed))
        self.assertTrue(task_history.append(self.app,ticket,["accepted","handoff"],observed))
        observed["events"][0]["stage"]="root_step"
        self.assertFalse(task_history.append(self.app,ticket,["accepted","handoff"],observed))
        self.assertFalse(task_history.append(self.app,ticket,["accepted","reply"]))
        self.assertTrue(task_history.list_recent(self.app,None)["records"][0]["status"]=="observing")

    def test_query_is_bounded_no_automatic_deletion_and_corrupt_rows_deny(self):
        task=self.task()
        for turn in range(1,4):
            ticket=task_history.begin(self.app,task,turn,kind="text",receiver="deepseek")
            self.assertIsNotNone(ticket)
            self.assertTrue(task_history.append(self.app,ticket,["accepted","reply"]))
        limited=task_history.list_recent(self.app,None,limit=2)
        self.assertEqual([x["turn"] for x in limited["records"]],[3,2])
        self.assertTrue(limited["hasMore"])
        self.assertEqual(len(task_history.list_recent(self.app,None)["records"]),3)
        with sqlite3.connect(self.app.path) as db:
            db.execute("UPDATE observed_dsh_turn SET status='reply',text_events='[\"accepted\"]' WHERE turn=3")
        self.assertIsNone(task_history.list_recent(self.app,None))

    def test_named_progress_delete_preserves_history_until_explicit_project_forget(self):
        a=self.task("one");first=task_history.begin(self.app,a,1,kind="text",receiver="local_fixture")
        self.assertTrue(task_history.append(self.app,first,["accepted","reply"]))
        b=self.task("two");second=task_history.begin(self.app,b,2,kind="text",receiver="local_fixture")
        self.assertTrue(task_history.append(self.app,second,["accepted","reply"]))
        dsh_project.checkpoint(self.app.path,"one",dsh_project.SAVE,"fictional note")
        self.assertEqual(len(task_history.list_recent(self.app,"one")["records"]),1)
        # Existing named progress delete removes only the saved note. Explicit
        # history forget is different and uses the opened profile authority.
        dsh_project.checkpoint(self.app.path,"one",dsh_project.DELETE)
        self.assertIsNone(dsh_project.checkpoint(self.app.path,"one",dsh_project.VIEW))
        self.assertEqual(len(task_history.list_recent(self.app,"one")["records"]),1)
        self.assertTrue(task_history.view_current(self.app,"one",first.epoch))
        self.assertTrue(task_history.forget(self.app,"one"))
        self.assertFalse(task_history.view_current(self.app,"one",first.epoch))
        self.assertEqual(task_history.list_recent(self.app,"one")["records"],[])
        self.assertEqual(len(task_history.list_recent(self.app,"two")["records"]),1)

    def test_actual_host_late_project_a_b_a_read_never_reuses_old_history_selection(self):
        from desktop import host
        from unittest import mock
        task=self.task("A")
        ticket=task_history.begin(self.app,task,1,kind="text",receiver="local_fixture")
        self.assertTrue(task_history.append(self.app,ticket,["accepted","reply"]))
        core=host.Host(self.app,dsh_project_name="A")
        before=core.snapshot()["dshTaskHistory"]
        original=task_history.list_recent
        def changed(app,project):
            row=original(app,project)
            core.dsh_project="B";core.dsh_project="A"
            return row
        with mock.patch.object(task_history,"list_recent",side_effect=changed):
            self.assertNotIn("dshTaskHistory",core.snapshot())
        fresh=core.snapshot()["dshTaskHistory"]
        self.assertEqual(fresh["records"],before["records"])
        self.assertNotEqual(fresh["scope"],before["scope"])
        core.begin_shutdown()
