"""Independent SQLite compatibility/ownership contract for fake voice Team.

Temporary synthetic profile only. Old table and sanitized seed rows represent
the exact legacy schema, NOT actual real-provider history. Actual delegation,
task_history.begin/append/list_recent/SQLite migration run against candidate.
No SDK, model, microphone, GUI, user data or OS execution.
"""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from desktop.assistant import Assistant, delegation, task_history


SOURCE = "dsh_voice_team_fixture"
OLD = "dsh_local_fixture"
REAL = "deepseek_team"
EPOCH = "1" * 32
OLD_ID = "2" * 32
REAL_ID = "3" * 32


def tree(task_id, revision, turn, source=SOURCE, count=1, complete=True):
    ev = []
    children = []
    tasks = []

    def event(stage, **fields):
        ev.append(dict(sequence=len(ev) + 1, stage=stage, **fields))

    event("root_received")
    event("root_step")
    for i in range(1, count + 1):
        child = f"child-{i}"
        task = f"task-{i}"
        children.append(dict(id=child, state="settled" if complete else "working",
                             taskIds=[task]))
        tasks.append(dict(teamTaskId=task, teamTaskRevision=3 if complete else 2,
                          status="completed" if complete else "in_progress",
                          ownerId=child, blockedBy=[], ready=False))
        event("task_pending", teamTaskId=task, teamTaskRevision=1)
        event("child_created", childId=child)
        event("child_working", childId=child)
        event("task_working", teamTaskId=task, teamTaskRevision=2)
        if complete:
            event("task_completed", teamTaskId=task, teamTaskRevision=3)
            event("child_settled", childId=child)
    if complete:
        if count:
            event("root_review")
        event("root_complete")
    return dict(schema=1, source=source, taskId=task_id, revision=revision, turn=turn,
                status=("team-complete" if source == REAL else "fixture-complete") if complete else "observing",
                root=dict(id="lead", state="settled" if complete else "working"),
                children=children, teamTasks=tasks, events=ev, projectionIncomplete=False)


REPLY = ["accepted", "handoff", "reply"]
WAIT = ["accepted", "handoff"]


class IndependentVoiceTeamHistory(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(TemporaryDirectory(prefix="kw-voice-team-ledger-")))
        self.app = Assistant(folder / "synthetic.sqlite3")
        self.addCleanup(self.close_owner, self.app)

    @staticmethod
    def close_owner(app):
        owner = getattr(app, "_dsh_live_creator", None)
        if owner:
            owner.close()

    def seed_old(self):
        # EXACT old table shape with no team_source column. Synthetic rows
        # already normalized by the previous projection, one strict 2/2 local
        # fixture and one real-source-shaped 1/1. No real provider was called.
        with sqlite3.connect(self.app.path) as db:
            db.execute("""CREATE TABLE observed_dsh_epoch(scope TEXT PRIMARY KEY, epoch TEXT NOT NULL)""")
            db.execute("""CREATE TABLE observed_dsh_turn(
                ordinal INTEGER PRIMARY KEY AUTOINCREMENT, local_no INTEGER NOT NULL, scope TEXT NOT NULL, epoch TEXT NOT NULL,
                task_id TEXT NOT NULL, revision INTEGER NOT NULL, turn INTEGER NOT NULL,
                kind TEXT NOT NULL, receiver TEXT NOT NULL, status TEXT NOT NULL,
                text_events TEXT NOT NULL, team_state TEXT, observed_at INTEGER NOT NULL,
                UNIQUE(scope,epoch,task_id,revision,turn))""")
            db.execute("CREATE INDEX observed_dsh_by_scope ON observed_dsh_turn(scope,epoch,ordinal DESC)")
            db.execute("INSERT INTO observed_dsh_epoch VALUES (?,?)", ("", EPOCH))
            for no, task_id, source, receiver, count in (
                (1, OLD_ID, OLD, "local_fixture", 2), (2, REAL_ID, REAL, "deepseek", 1)):
                value = tree(task_id, 1, no, source, count)
                db.execute("""INSERT INTO observed_dsh_turn(local_no,scope,epoch,task_id,revision,turn,
                    kind,receiver,status,text_events,team_state,observed_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (no,"",EPOCH,task_id,1,no,"team",receiver,"reply",json.dumps(REPLY),
                     json.dumps(value),1700000000+no))

    def columns(self):
        with sqlite3.connect(self.app.path) as db:
            return {r[1] for r in db.execute("PRAGMA table_info(observed_dsh_turn)")}

    def start(self, source="voice"):
        return delegation.start(self.app, None, "SYNTHETIC_PRIVATE_GOAL", source=source)

    def begin(self, task, turn, **overrides):
        config = dict(kind="team", receiver="local_fixture", team_source=SOURCE)
        config.update(overrides)
        return task_history.begin(self.app, task, turn, **config)

    def test_original_read_only_schema_then_migrate_mix_all_sources_and_two_revisions(self):
        self.seed_old()
        before = task_history.list_recent(self.app, None)
        self.assertIsNotNone(before)
        self.assertEqual([r["team"]["source"] for r in before["records"]], [REAL, OLD])
        self.assertTrue(all("teamSource" not in r for r in before["records"]))
        self.assertNotIn("team_source", self.columns(), "read-only old history must not perform migration")
        a = self.start()
        one = self.begin(a, 3)
        self.assertIsNotNone(one)
        self.assertIn("team_source", self.columns())
        direct = tree(a.task_id, a.revision, 3, count=0)
        self.assertTrue(task_history.append(self.app, one, REPLY, direct))
        b = delegation.revise(self.app, a, "SYNTHETIC_PRIVATE_REVISION", source="voice")
        two = self.begin(b, 4)
        self.assertIsNotNone(two)
        collab = tree(b.task_id, b.revision, 4)
        self.assertTrue(task_history.append(self.app, two, REPLY, collab))
        self.assertFalse(task_history.append(self.app, one, REPLY, direct))
        self.assertFalse(task_history.stopped(self.app, one))
        self.close_owner(self.app)
        reopened = Assistant(self.app.path)
        result = task_history.list_recent(reopened, None)
        self.assertIsNotNone(result)
        rows = result["records"]
        self.assertEqual([r["team"]["source"] for r in rows], [SOURCE, SOURCE, REAL, OLD])
        self.assertEqual([r["ordinal"] for r in rows], [4,3,2,1])
        self.assertEqual([(r["taskId"],r["revision"],r["turn"]) for r in rows[:2]],
                         [(a.task_id,2,4),(a.task_id,1,3)])
        self.assertEqual([r["teamSource"] for r in rows[:2]], [SOURCE,SOURCE])
        self.assertTrue(all("teamSource" not in r for r in rows[2:]))
        self.assertEqual(rows[2:], before["records"])
        self.assertEqual(rows[1]["team"]["children"], [])
        self.assertEqual(rows[1]["team"]["teamTasks"], [])
        self.assertEqual(rows[0]["team"]["teamTasks"][0]["ownerId"], "child-1")
        self.assertEqual(rows[0]["team"]["teamTasks"][0]["teamTaskRevision"], 3)
        self.assertNotIn("SYNTHETIC_PRIVATE_", json.dumps(result))
        self.assertIsNone(delegation.latest(reopened, None))

    def test_explicit_new_marker_required_and_fake_terminal_or_forged_ticket_never_writes(self):
        a = self.start()
        # Fixture source marker cannot become true-provider, ordinary text,
        # or an unknown/legacy explicit marker.
        for args in (dict(receiver="deepseek"),dict(kind="text"),
                     dict(team_source="dsh_local_fixture"),dict(team_source="unknown"),
                     dict(team_source=True)):
            self.assertIsNone(self.begin(a, 1, **args))
        # An old marker-free admission cannot reinterpret a zero-child new
        # projection as valid old strict Team history.
        old = task_history.begin(self.app, a, 1, kind="team", receiver="local_fixture")
        self.assertIsNotNone(old)
        self.assertFalse(task_history.append(self.app, old, REPLY, tree(a.task_id,a.revision,1,count=0)))
        new = self.begin(a,2)
        self.assertIsNotNone(new)
        good = tree(a.task_id,a.revision,2)
        bad = []
        x=deepcopy(good);x["source"]=OLD;bad.append(x)
        x=deepcopy(good);x["revision"]=2;bad.append(x)
        x=deepcopy(good);x["turn"]=1;bad.append(x)
        x=deepcopy(good);x["children"][0]["taskIds"]=[];x["teamTasks"][0]["ownerId"]="lead";bad.append(x)
        x=tree(a.task_id,a.revision,2,count=0);x["events"].insert(2,dict(stage="root_review",sequence=3));x["events"][-1]["sequence"]=4;bad.append(x)
        for x in bad:
            self.assertFalse(task_history.append(self.app,new,REPLY,x))
        self.assertFalse(task_history.append(self.app,new,REPLY,None))
        # Forging a marker on the immutable ticket must not access the
        # stored row with a different exact source binding.
        fake=replace(new, team_source=None)
        old_lookalike=tree(a.task_id,a.revision,2,source=OLD,count=2)
        self.assertFalse(task_history.append(self.app,fake,REPLY,old_lookalike))
        self.assertTrue(task_history.append(self.app,new,REPLY,good))
        result = task_history.list_recent(self.app,None)
        self.assertIsNotNone(result)
        self.assertEqual(result["records"][0]["teamSource"],SOURCE)
        self.assertEqual(result["records"][0]["team"]["source"],SOURCE)
        self.assertEqual(result["records"][1]["status"],"observing")

    def test_invalid_persisted_source_binding_fails_closed_not_inferred(self):
        a=self.start()
        t=self.begin(a,1)
        self.assertIsNotNone(t)
        self.assertTrue(task_history.append(self.app,t,REPLY,tree(a.task_id,a.revision,1,count=0)))
        with sqlite3.connect(self.app.path) as db:
            db.execute("UPDATE observed_dsh_turn SET team_source=NULL")
        self.assertIsNone(task_history.list_recent(self.app,None))
        with sqlite3.connect(self.app.path) as db:
            db.execute("UPDATE observed_dsh_turn SET team_source=?", (SOURCE,))
        self.assertIsNotNone(task_history.list_recent(self.app,None))

    def test_new_persistent_source_is_not_a_label_for_unrelated_text_delegation(self):
        a=self.start(source="text")
        self.assertIsNone(self.begin(a,1))


if __name__ == "__main__":
    unittest.main()
