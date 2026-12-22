"""Interactive-like Host result queries over actual Assistant storage and fake local receipts."""
from pathlib import Path
import json
import sys
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic, sleep
import unittest

from desktop.assistant import Assistant
from desktop.host import Host

EARLIER = "从系统计算器读回：3 + 4 = 7。"
LOOKUPS = ("上次结果","上次的结果","上次的结果是什么","刚才的结果","刚才的结果是什么")


def settle(host):
    end = monotonic() + 2
    while monotonic() < end:
        view = host.snapshot()
        if view["phase"] not in ("acting","thinking","stopping"):
            return view
        sleep(.005)
    raise AssertionError("synthetic Host did not settle")


class Runner:
    def __init__(self):
        self.calls=[]
    def __call__(self, a, op, b, *, approved, cancelled, on_event):
        if approved is not True or cancelled():
            raise AssertionError("unapproved test call")
        self.calls.append((a,op,b))
        if a == 3:
            return {"status":"verified","result":7,"evidence":"native-calculator-display"}
        return {"status":"unverified","submitted":["clear","9","+","8","equals"]}


def submit(core, text):
    if not core.command({"kind":"text","text":text}):
        raise AssertionError("text command unexpectedly rejected")
    return settle(core)


def run_task(core, text):
    pending=submit(core,text)
    if pending["phase"] != "awaiting_approval" or not core.approve(pending["taskId"]):
        raise AssertionError("fixture task was not approved")
    return settle(core)


class LatestResultTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.assistant=Assistant(Path(temp.name)/"profile.sqlite3")
        self.runner=Runner()
        self.host=Host(self.assistant,executor=self.runner)

    def test_unknown_beats_earlier_success_for_exact_result_queries_only(self):
        self.assertIn(EARLIER,run_task(self.host,"算 3+4")["detail"])
        unknown=run_task(self.host,"算 9+8")
        self.assertEqual(unknown["receipt"]["status"],"unverified")
        # A non-result query is still normal and does not discard retained evidence.
        self.assertEqual(submit(self.host,"你能做什么")["phase"],"done")
        for cmd in sorted(LOOKUPS)+["刚才的结果!", "上次结果", "上次结果？！？"]:
            with self.subTest(cmd=cmd):
                current=submit(self.host," "+cmd+"？ ")
                self.assertEqual(current["phase"],"error")
                self.assertIn("最近一次系统操作的结果仍未确认",current["detail"])
                self.assertIn("请先到原应用核对",current["detail"])
                self.assertIn("不要重复执行",current["detail"])
                self.assertNotIn(EARLIER,current["detail"])
                self.assertEqual(current["receipt"],unknown["receipt"])
                self.assertFalse(current["receiptCurrent"])
                self.assertIsNone(current["taskId"])
        self.assertEqual(self.runner.calls,[(3,"+",4),(9,"+",8)])
        self.assertIn("仍未确认", self.assistant.handle("上次结果")["text"])

    def test_unverified_without_saved_history_is_not_no_work(self):
        run_task(self.host,"算 9+8")
        current=submit(self.host,"刚才的结果")
        self.assertIn("仍未确认",current["detail"])
        self.assertNotIn("还没有经过核对",current["detail"])
        self.assertEqual(len(self.runner.calls),1)

    def test_no_evidence_and_new_verified_result_follow_original_lookup(self):
        self.assertIn("还没有经过核对",submit(self.host,"上次结果")["detail"])
        run_task(self.host,"算 9+8")
        run_task(self.host,"算 3+4")
        state=submit(self.host,"上次结果")
        self.assertEqual((state["phase"],state["detail"]),("done",EARLIER))
        self.assertEqual(len(self.runner.calls),2)

    def test_failed_save_cannot_reveal_previous_success_as_latest(self):
        self.assistant.record_result("旧记录")
        def fail(_, **kwargs):
            raise OSError("unavailable")
        self.assistant.record_result = fail
        self.assertIn("未能保存", run_task(self.host, "算 3+4")["detail"])
        self.assertIn("未能保存", submit(self.host, "上次结果")["detail"])
        self.assertIn("未添加提醒", submit(self.host, "十分钟后提醒我核对这个结果")["detail"])

    def test_unknown_then_cancel_then_restart_cannot_quote_archive(self):
        run_task(self.host, "算 3+4")
        run_task(self.host, "算 9+8")
        pending = submit(self.host, "算 3+4")
        self.assertTrue(self.host.command({"kind":"stop", "taskId":pending["taskId"]}))
        app = Assistant(self.assistant.path)
        reopened = Host(app, executor=self.runner)
        self.assertFalse(reopened.approve(pending["taskId"]))
        self.assertIn("仍未确认", submit(reopened, "上次结果")["detail"])
        self.assertIn("未添加提醒", submit(reopened, "十分钟后提醒我核对这个结果")["detail"])
        self.assertEqual(len(self.runner.calls), 2)
        self.assertIn("没有待提醒", app.handle("查看提醒")["text"])
        run_task(reopened, "算 3+4")
        self.assertEqual(submit(self.host, "上次结果")["detail"], EARLIER)

    def test_guard_failure_prevents_execution(self):
        def fail(*, cancelled):
            raise OSError("disk full")
        self.assistant.begin_result_attempt = fail
        result = run_task(self.host, "算 3+4")
        self.assertEqual(result["receipt"]["status"], "not-started")
        self.assertEqual(self.runner.calls, [])

    def test_old_callback_cannot_clear_new_gap_or_restore_deleted_result(self):
        other = Assistant(self.assistant.path)
        first = self.assistant.begin_result_attempt()
        second = other.begin_result_attempt()
        with self.assertRaises(ValueError):
            self.assistant.record_result("晚到", generation=first)
        self.assertIn("仍未确认", other.handle("上次结果")["text"])
        other.handle("忘掉上次结果")
        with self.assertRaises(ValueError):
            other.record_result("晚到", generation=second)
        self.assertIn("还没有", other.handle("上次结果")["text"])

    def test_legacy_archive_is_labeled_and_not_implicitly_reused(self):
        self.assistant.record_result("旧记录")
        with self.assistant._db() as db:
            db.execute("DROP TABLE result_guard")
        upgraded = Assistant(self.assistant.path)
        self.assertIn("历史结果", upgraded.handle("上次结果")["text"])
        self.assertIn("未添加提醒", upgraded.handle("十分钟后提醒我核对这个结果")["text"])

    def test_working_or_awaiting_task_stays_in_original_flow(self):
        entered, release = Event(), Event()
        calls=[]
        def executor(*_, **__):
            calls.append("fixture")
            entered.set()
            if not release.wait(2):
                raise AssertionError("fixture not released")
            return {"status":"verified","result":7,"evidence":"native-calculator-display"}
        host=Host(self.assistant,executor=executor)
        card=submit(host,"算 3+4")
        tid=card["taskId"]
        self.assertEqual(card["phase"],"awaiting_approval")
        self.assertFalse(host.command({"kind":"text","text":"刚才的结果？"}))
        self.assertEqual(host.snapshot()["taskId"],tid)
        self.assertEqual(calls,[])
        try:
            self.assertTrue(host.approve(tid))
            self.assertTrue(entered.wait(2))
            self.assertFalse(host.command({"kind":"text","text":"上次结果"}))
            acting=host.snapshot()
            self.assertEqual((acting["phase"],acting["taskId"]),("acting",tid))
            self.assertEqual(calls,["fixture"])
        finally:
            release.set()
        self.assertEqual(settle(host)["receipt"]["status"],"verified")
        self.assertEqual(submit(host,"上次的结果是什么!?")["detail"],EARLIER)
        self.assertEqual(calls,["fixture"])


def fixture():
    with TemporaryDirectory() as tmp:
        assistant=Assistant(Path(tmp)/"profile.sqlite3")
        runner=Runner()
        core=Host(assistant,executor=runner)
        earlier=run_task(core,"算 3+4")
        unknown=run_task(core,"算 9+8")
        queried=submit(core,"刚才的结果？")
        print(json.dumps({"earlier":earlier, "unknown":unknown, "queried":queried,
                          "executorCalls":len(runner.calls)},ensure_ascii=False))


if __name__ == "__main__":
    if sys.argv[1:] == ["--fixture"]:
        fixture()
    else:
        unittest.main()
