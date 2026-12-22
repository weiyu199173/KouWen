"""Real Host/SQLite across windows and process restart; fictional local adapters only."""
from pathlib import Path
import json
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
import unittest

from desktop.assistant import Assistant
from desktop.host import Host
from desktop.test_latest_result_unknown import run_task, settle, submit


A_ANSWER = "对照验收：一条正等待写入的虚构旧答复 A-148"
GENERAL_ANSWER = "对照验收：与任何结果无关的虚构回复 C-249"
A_TASK = "算 3+4"
B_TASK = "算 9+8"
QUERY = "请用中文简短解释当前这份演示记录。"
OLD_RESULT = "从系统计算器读回：3 + 4 = 7。"


class LocalReply:
    cloud = False

    def __init__(self, text):
        self.text = text
        self.entered = Event()
        self.release = Event()
        self.calls = []

    def complete(self, messages, *, cloud_consent):
        assert cloud_consent is False
        self.calls.append(messages)
        self.entered.set()
        assert self.release.wait(3), "fixture scheduling barrier"
        return self.text


def calc(a, operation, b, *, approved, cancelled, on_event):
    assert approved is True and not cancelled() and operation == "+"
    return {"status": "verified", "result": a+b, "evidence": "native-calculator-display"}


class ResultContextPublication(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "fixture.sqlite3"
        self.model = LocalReply(A_ANSWER)
        self.profile = Assistant(self.path, local_model=self.model)
        self.text_host = Host(self.profile, executor=calc)
        self.task_host = Host(Assistant(self.path), executor=calc)
        self.read_host = Host(Assistant(self.path), executor=calc)
        self.addCleanup(self.model.release.set)

    def seed_known(self):
        settled = run_task(self.task_host, A_TASK)
        self.assertEqual((settled["receipt"]["status"], settled["detail"]), ("verified", OLD_RESULT))

    def start_chat(self, with_current_result=True):
        self.assertTrue(self.text_host.command({"kind":"text", "text":QUERY}))
        self.assertTrue(self.model.entered.wait(2))
        self.assertEqual(len(self.model.calls), 1)
        self.assertEqual(OLD_RESULT in str(self.model.calls[0]), with_current_result)
        st = self.text_host.snapshot()
        self.assertEqual(st["phase"], "thinking")
        self.assertIsNotNone(st["localReplyId"])

    def end_chat(self):
        self.model.release.set()
        return settle(self.text_host)

    def marker(self):
        with self.profile._db() as db:
            return db.execute("SELECT generation,state,body FROM result_guard LEFT JOIN results USING(k) WHERE k=1").fetchone()

    def recent(self):
        with self.profile._db() as db:
            return db.execute("SELECT role,body FROM recent ORDER BY id").fetchall()

    def restart(self, expected):
        code = """
import sys, json
from desktop.assistant import Assistant
from desktop.host import Host
from desktop.test_latest_result_unknown import submit
class Model:
    cloud = False
    frames = None
    def complete(self, messages, *, cloud_consent):
        assert cloud_consent is False
        self.frames = messages
        return "新进程中的固定回答"
def forbidden(*args, **kwargs): raise SystemExit("unexpected operation in read-only restart fixture")
model = Model()
host = Host(Assistant(sys.argv[1], local_model=model), executor=forbidden, draft_executor=forbidden, enable_draft=True)
r = submit(host, '上次结果')
assert r["taskId"] is None and not r["receiptCurrent"]
c = submit(host, '请解释这次固定验收的语境。')
assert c["taskId"] is None and c["replySource"] == "local_chat"
print(json.dumps({"result":r["detail"],"prompt":model.frames}, ensure_ascii=False))
"""
        done = subprocess.run([sys.executable, "-B", "-c", code, str(self.path)],
                              text=True, capture_output=True, check=True, timeout=8)
        response = json.loads(done.stdout)
        self.assertIn(expected, response["result"])
        self.assertNotIn(A_ANSWER, str(response["prompt"]))
        return response

    def assert_unsaved_stale_reply(self, st):
        with self.subTest(check="UI does not publish old derived text"):
            self.assertEqual(st["phase"], "error")
            self.assertIn("操作记录已变更", st["detail"])
            self.assertNotIn(A_ANSWER, st["detail"])
            self.assertIsNone(st["replySource"])
            self.assertIsNone(st["taskId"])
            self.assertFalse(st["receiptCurrent"])
        with self.subTest(check="no stale durable dialogue"):
            self.assertEqual(self.recent(), [])
        self.assertEqual(len(self.model.calls), 1, "no automatic retry")

    def test_result_becomes_unknown_in_another_host_before_chat_publication(self):
        self.seed_known()
        self.start_chat()
        entered, release = Event(), Event()

        def unknown(*_args, **kwargs):
            assert kwargs["approved"] is True and not kwargs["cancelled"]()
            entered.set()
            assert release.wait(3)
            return {"status":"unverified", "submitted":["clear"]}

        self.task_host.executor = unknown
        pending = submit(self.task_host, B_TASK)
        self.assertTrue(self.task_host.approve(pending["taskId"]))
        try:
            self.assertTrue(entered.wait(2))
            self.assertIn("仍未确认", submit(self.read_host, "上次结果")["detail"])
            self.assert_unsaved_stale_reply(self.end_chat())
        finally:
            release.set()
            self.task_host._worker.join(3)
        self.assertEqual(settle(self.task_host)["receipt"]["status"], "unverified")
        self.assertNotIn(OLD_RESULT, str(self.restart("仍未确认")["prompt"]))

    def test_same_result_text_after_a_new_explicit_operation_is_a_new_generation(self):
        self.seed_known()
        initial = self.marker()
        self.start_chat()
        self.assertEqual(run_task(self.task_host, A_TASK)["detail"], OLD_RESULT)
        newer = self.marker()
        self.assertNotEqual(newer[0], initial[0])
        self.assertEqual(newer[1:], initial[1:])
        self.assert_unsaved_stale_reply(self.end_chat())
        self.assertIn(OLD_RESULT, str(self.restart(OLD_RESULT)["prompt"]))

    def test_chat_without_a_saved_result_reference_is_not_blocked_by_another_new_result(self):
        self.model.text = GENERAL_ANSWER
        self.start_chat(with_current_result=False)
        self.assertEqual(run_task(self.task_host, A_TASK)["detail"], OLD_RESULT)
        done = self.end_chat()
        self.assertEqual((done["phase"], done["detail"]), ("done", GENERAL_ANSWER))
        self.assertEqual(self.recent(), [("user", QUERY), ("assistant", GENERAL_ANSWER)])
        self.assertIn(GENERAL_ANSWER, str(self.restart(OLD_RESULT)["prompt"]))

    def test_other_profile_does_not_discard_current_reply_or_leak_into_prompt(self):
        self.seed_known()
        initial = self.marker()
        self.start_chat()
        other = Host(Assistant(self.path.with_name("other.sqlite3")), executor=calc)
        unrelated = run_task(other, B_TASK)["detail"]
        done = self.end_chat()
        self.assertEqual((done["phase"], done["detail"]), ("done", A_ANSWER))
        self.assertEqual(self.marker(), initial)
        self.assertEqual(self.recent(), [("user", QUERY), ("assistant", A_ANSWER)])
        self.assertNotIn(unrelated, str(self.model.calls[0]))
