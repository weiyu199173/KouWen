import os
from pathlib import Path
import tempfile
import unittest

from desktop.scheduler import Scheduler


class SchedulerProfileTest(unittest.TestCase):
    def test_reopened_transaction_rejects_a_wrong_scope_restored_to_the_old_path(self):
        for project, run in (("laboratory-B", "session-A"), ("laboratory-A", "session-B"),
                             ("laboratory-B", "session-B")):
            with self.subTest(project=project, run=run):
                self._assert_replacement_refused(project, run)

    def _assert_replacement_refused(self, project, run):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'current.db'
            external_path = Path(work) / 'backup-for-another-project.db'
            chosen = Scheduler(path, project_id="laboratory-A", run_id="session-A")
            other = Scheduler(external_path, project_id=project, run_id=run)
            task = chosen.create(kind="monitor", sources=["source-A"], now=10, period=10, expires=50)
            foreign = other.create(kind="monitor", sources=["source-B"], now=10, period=10, expires=50)
            # Local owner restores the wrong test backup while a worker remains open.
            expected = external_path.read_bytes()
            os.replace(external_path, path)
            task_id = task["taskId"]
            operations = {
                "snapshot": lambda: chosen.snapshot(now=13),
                "history": lambda: chosen.history(foreign["taskId"]),
                "receipt": lambda: chosen.receipt(run_id="session-A", task_id=task_id,
                                                 operation_id="local-op", now=13),
                "tick": lambda: chosen.tick(run_id="session-A", now=13),
                "control": lambda: chosen.control(run_id="session-A", task_id=foreign["taskId"],
                                                  operation_id="local-op", action="stop",
                                                  expected_revision=1, now=13),
                "create": lambda: chosen.create(kind="monitor", sources=["source-A"], now=13,
                                               period=10, expires=50),
            }
            for name, operation in operations.items():
                with self.subTest(name=name):
                    with self.assertRaisesRegex(ValueError, "wrong scheduler project or run"):
                        operation()
            self.assertEqual(path.read_bytes(), expected)
            self.assertEqual(Scheduler(path, project_id=project, run_id=run)
                             .snapshot(now=13)[0]["taskId"], foreign["taskId"])

    def test_missing_database_is_not_recreated_by_existing_worker(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'current.db'
            chosen = Scheduler(path, project_id="lab", run_id="run")
            path.rename(Path(work) / 'moved.db')
            with self.assertRaisesRegex(ValueError, "scheduler database is unavailable"):
                chosen.snapshot(now=13)
            self.assertFalse(path.exists())
