"""G10: kill only an owned fixture child while its result transaction is open."""
from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import select
import signal
import sqlite3
import subprocess
import sys
import tempfile
from threading import Event
import unittest

from desktop.assistant import Assistant
from desktop.host import Host
from desktop.test_latest_result_unknown import EARLIER, Runner, run_task, submit

MODULE = "desktop.test_result_commit_crash"


class ResultCommitGate(Assistant):
    @contextmanager
    def _db(self, **keywords):
        with super()._db(**keywords) as db:
            saw_uncommitted_save = False

            def trace(sql):
                nonlocal saw_uncommitted_save
                if sql.lstrip().startswith("UPDATE result_guard SET state='saved'"):
                    saw_uncommitted_save = db.in_transaction
                elif (saw_uncommitted_save and db.in_transaction
                      and sql.lstrip().startswith("INSERT OR REPLACE INTO results")):
                    print('{"stage":"before-body","in_transaction":true}', flush=True)
                    Event().wait()  # parent must kill its fixture process, never release the writer

            db.set_trace_callback(trace)
            yield db


def crash_child(profile, effect):
    def calc(a, op, b, *, approved, cancelled, on_event):
        if approved is not True or cancelled() or (a, op, b) != (4, "+", 5):
            raise AssertionError("unapproved or wrong fixture action")
        with effect.open("ab") as file:
            file.write(b"synthetic-effect\n")
            file.flush()
            os.fsync(file.fileno())
        on_event({"stage": "submitted"})
        on_event({"stage": "readback"})
        return {"status": "verified", "evidence": "native-calculator-display", "result": 9}

    host = Host(ResultCommitGate(profile), executor=calc)
    preview = submit(host, "算4+5")
    if preview["phase"] != "awaiting_approval":
        raise AssertionError("missing fixture approval")
    ticket = preview["taskId"]
    print(json.dumps({"stage": "preview", "taskId": ticket}), flush=True)
    if sys.stdin.readline() != "approve_fixture\n":
        raise AssertionError("test did not confirm")
    if not host.command({"kind": "approve", "taskId": ticket}):
        raise AssertionError("Host refused fixture confirmation")
    Event().wait()


def reopen(profile):
    calls = []

    def recorder(*_, **__):
        calls.append("unexpected")
        raise AssertionError("query must not execute")

    host = Host(Assistant(profile), executor=recorder, draft_executor=recorder)
    confirmed = json.loads(sys.stdin.readline())
    current = submit(host, "上次结果")
    reminder = submit(host, "十分钟后提醒我核对这个结果")
    print(json.dumps({"reply": current["detail"], "phase": current["phase"],
                      "task": current["taskId"], "receipt": current["receipt"],
                      "reminder": reminder["detail"],
                      "old_approval": host.command({"kind": "approve", "taskId": confirmed}),
                      "new_executor_calls": calls}, ensure_ascii=False))


def observe_committed_database(path):
    # Read visibility from a separate connection, not the held write transaction.
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=2)) as db:
        outcome = db.execute("SELECT generation,state,body FROM result_guard LEFT JOIN results USING(k)").fetchone()
        return outcome, db.execute("SELECT count(*) FROM reminders").fetchone()[0]


def checkpoint(process):
    ready, _, _ = select.select([process.stdout], [], [], 5)
    if not ready:
        raise AssertionError("fixture did not arrive at the expected commit checkpoint")
    return json.loads(process.stdout.readline())


@unittest.skipUnless(os.name == "posix", "requires POSIX pipe selection and SIGKILL")
class ResultCommitCrashTests(unittest.TestCase):
    def test_kill_after_verified_fake_tool_before_result_commits(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            profile, effect = root / "profile.sqlite", root / "effect.txt"
            initial = Host(Assistant(profile), executor=Runner())
            self.assertEqual(run_task(initial, "算3+4")["receipt"]["status"], "verified")
            self.assertEqual(observe_committed_database(profile), ((1, "saved", EARLIER), 0))

            with subprocess.Popen([sys.executable, "-m", MODULE, "--crash", str(profile), str(effect)],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  text=True, encoding="utf-8") as child:
                try:
                    preview = checkpoint(child)
                    self.assertEqual(preview["stage"], "preview")
                    self.assertFalse(effect.exists())
                    self.assertEqual(observe_committed_database(profile), ((1, "saved", EARLIER), 0))
                    child.stdin.write("approve_fixture\n")
                    child.stdin.flush()
                    self.assertEqual(checkpoint(child), {"stage": "before-body", "in_transaction": True})
                    self.assertEqual(effect.read_bytes(), b"synthetic-effect\n")
                    self.assertEqual(observe_committed_database(profile), ((2, "unknown", EARLIER), 0))
                finally:
                    # Never touch an existing/user process. Kill the private PID we started above.
                    if child.poll() is None:
                        child.kill()
                    _, stderr = child.communicate(timeout=5)
                self.assertEqual(child.returncode, -signal.SIGKILL, stderr)

            reply = subprocess.run([sys.executable, "-m", MODULE, "--reopen", str(profile)],
                                   input=json.dumps(preview["taskId"]) + "\n", check=True,
                                   capture_output=True, encoding="utf-8", timeout=8)
            state = json.loads(reply.stdout)
            self.assertEqual(state["phase"], "error")
            self.assertIn("结果仍未确认", state["reply"])
            self.assertNotIn(EARLIER, state["reply"])
            self.assertIn("未添加提醒", state["reminder"])
            self.assertNotIn(EARLIER, state["reminder"])
            self.assertIsNone(state["task"])
            self.assertIsNone(state["receipt"])
            self.assertFalse(state["old_approval"])
            self.assertEqual(state["new_executor_calls"], [])
            self.assertEqual(observe_committed_database(profile), ((2, "unknown", EARLIER), 0))
            self.assertEqual(effect.read_bytes(), b"synthetic-effect\n")  # no replay


if __name__ == "__main__":
    if sys.argv[1:2] == ["--crash"]:
        crash_child(*map(Path, sys.argv[2:]))
    elif sys.argv[1:2] == ["--reopen"]:
        reopen(Path(sys.argv[2]))
    else:
        unittest.main()
