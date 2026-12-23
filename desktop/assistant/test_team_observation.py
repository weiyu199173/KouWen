"""Schema-only tests, never a fake production task tree or model call."""
from copy import deepcopy
import unittest
from desktop.assistant.team_observation import normalize_team, advances_team

IDENTITY=("a"*32,2,3)


def example():
    task_id,revision,turn=IDENTITY
    return dict(schema=1,source="dsh_local_fixture",taskId=task_id,revision=revision,turn=turn,
        status="observing",root={"id":"lead","state":"working","title":"private producer prose"},
        children=[{"id":"child-1","state":"working","taskIds":["task-1"],"title":"not shown"}],
        teamTasks=[{"teamTaskId":"task-1","teamTaskRevision":2,"status":"in_progress","ownerId":"child-1",
                    "blockedBy":[],"ready":False,"title":"not shown"},
                   {"teamTaskId":"task-2","teamTaskRevision":1,"status":"pending","ownerId":None,
                    "blockedBy":["task-1"],"ready":False}],
        events=[{"sequence":1,"stage":"root_received","title":"not shown","summary":"no provider text","fixed":False},
                {"sequence":2,"stage":"task_pending","teamTaskId":"task-1","teamTaskRevision":1},
                {"sequence":3,"stage":"task_pending","teamTaskId":"task-2","teamTaskRevision":1},
                {"sequence":4,"stage":"child_created","childId":"child-1"},
                {"sequence":5,"stage":"task_working","teamTaskId":"task-1","teamTaskRevision":2}],
        projectionIncomplete=False)


class TeamObservationTest(unittest.TestCase):
    def test_exact_projection_drops_all_producer_titles_and_summaries(self):
        raw=example();clean=normalize_team(raw,*IDENTITY)
        self.assertIsNotNone(clean)
        self.assertNotIn("not shown",repr(clean));self.assertNotIn("private producer prose",repr(clean))
        self.assertEqual(clean["events"][-1],{"sequence":5,"stage":"task_working","teamTaskId":"task-1","teamTaskRevision":2})
        self.assertEqual(clean["teamTasks"][1]["blockedBy"],["task-1"])
        self.assertFalse(clean["teamTasks"][1]["ready"])
        self.assertEqual(clean["children"][0]["taskIds"],["task-1"])

    def test_malformed_cross_identity_false_done_and_bounded_events_refuse(self):
        edits=[
            lambda d:d.update(taskId="b"*32),lambda d:d.update(revision=3),lambda d:d.update(turn=4),
            lambda d:d.update(projectionIncomplete=True),lambda d:d.update(status="fixture-complete"),
            lambda d:d["events"].append({"sequence":6,"stage":"reasoning"}),
            lambda d:d["events"][-1].update(sequence=2),lambda d:d["events"][-1].update(teamTaskId="task-3"),
            lambda d:d["events"][-1].update(fixed=True),lambda d:d["events"][-1].update(text="synthetic unexpected"),
            lambda d:d["teamTasks"][1].update(ready=True),lambda d:d["teamTasks"][0].update(blockedBy=["task-2"]),
            lambda d:d["children"][0].update(taskIds=["task-3"]),
            lambda d:d["events"].extend([{"sequence":n,"stage":"root_step"} for n in range(6,50)])]
        for edit in edits:
            raw=example();edit(raw);self.assertIsNone(normalize_team(raw,*IDENTITY))

    def test_cumulative_scope_and_terminal_do_not_revive(self):
        old=normalize_team(example(),*IDENTITY)
        self.assertTrue(advances_team(old,old))
        raw=example()
        raw["events"].append({"sequence":6,"stage":"root_incomplete","fixed":True})
        raw["status"]="incomplete";raw["root"]["state"]="unconfirmed"
        failed=normalize_team(raw,*IDENTITY)
        self.assertIsNotNone(failed);self.assertTrue(advances_team(old,failed));self.assertFalse(advances_team(failed,old))
        altered=deepcopy(failed);altered["events"][0]["stage"]="root_step"
        self.assertFalse(advances_team(old,altered))
