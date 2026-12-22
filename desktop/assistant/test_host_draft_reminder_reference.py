"""G12: known newer editor receipt must not make reminders quote an older result."""
from pathlib import Path
import json
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
import time
import unittest

from desktop.host import Host

from .test_host_reminder_dedup import _FixedClockAssistant


OLDER = "从系统计算器读回：2 + 4 = 6。"
DRAFT = "虚构草稿 F-071：这段正文不能自动存入档案"
PREFIX = "明早九点提醒我核对"


def settle(host):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        state = host.snapshot()
        if state["phase"] not in ("thinking", "acting"):
            return state
        time.sleep(.002)
    raise AssertionError("Host did not settle")


def send(host, text):
    if not host.command({"kind": "text", "text": text}):
        raise AssertionError("Host did not accept text")
    return settle(host)


def stage(host):
    review = send(host, "在系统编辑器写一份未保存草稿：" + DRAFT)
    if review["phase"] != "awaiting_approval":
        raise AssertionError("test did not enter native approval")
    return review["taskId"]


def make_editor(*, verified=True, started=None, release=None):
    def editor(body, *, approved, cancelled, on_event):
        if approved is not True or cancelled():
            raise AssertionError("fixture lost current explicit editor consent")
        if started is not None:
            started.set()
            if not release.wait(5):
                raise RuntimeError("fixture editor was not released")
        result = {"status": "verified" if verified else "unverified",
                  "app": "TextEdit", "length": len(body.encode("utf-16-le")) // 2,
                  "sent":True, "openSubmitted":True, "launched":True, "stopRequested":False, "stopConfirmed":False,
                  "submittedCount": 1, "freshEmptyVerified": True,
                  "evidence": "native-editor-readback"}
        return result  # only boundary substitution; no real editor is invoked
    return editor


def row_bodies(app):
    with app._db() as db:
        return [row[0] for row in db.execute("SELECT body FROM reminders ORDER BY id")]


def no_calls(*args, **kwargs):
    raise AssertionError("unexpected calculator/executor call in this fixture")


class GuardedDraftReferences(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.app = _FixedClockAssistant(Path(temp.name) / "profile.db")

    def host(self, editor=None, *, calc=no_calls):
        return Host(self.app, calc, draft_executor=editor or make_editor(), enable_draft=True)

    def approved(self, host):
        task = stage(host)
        self.assertTrue(host.command({"kind": "approve", "taskId": task}))
        return task, settle(host)

    def test_default_legacy_reference_and_explicit_reminder_remain_unchanged(self):
        self.app.record_result(OLDER)
        host = self.host()
        send(host, PREFIX + "这个结果")
        send(host, PREFIX + "虚构展签 F-071")
        self.assertEqual(row_bodies(self.app), ["核对" + OLDER, "核对虚构展签 F-071"])

    def test_verified_newer_editor_blocks_existing_pronouns_but_explicit_text_and_other_queries_work(self):
        self.app.record_result(OLDER)
        host = self.host()
        _, view = self.approved(host)
        self.assertEqual(view["receipt"]["status"], "verified")
        self.assertIn("虚空叩问没有执行保存操作", view["detail"])
        # Passing through one help/notice turn must not reset knowledge of the
        # last verified editor. Multiple ambiguous requests never write.
        send(host, "你能做什么")
        for marker in ("这个结果", "上次结果", "上次的结果", "刚才的结果"):
            with self.subTest(marker=marker):
                reply = send(host, PREFIX + marker)
                self.assertIn("请明确说要提醒哪件事", reply["detail"])
                self.assertIn("未添加提醒", reply["detail"])
                self.assertEqual(row_bodies(self.app), [])
        send(host, PREFIX + "虚构展签 F-071")
        self.assertEqual(row_bodies(self.app), ["核对虚构展签 F-071"])
        self.assertIn("虚构展签 F-071", send(host, "查看提醒")["detail"])
        self.assertIn("已核对编辑器草稿", send(host, "上次结果")["detail"])
        send(host, "把第 1 条提醒改到明早十点")
        self.assertEqual(row_bodies(self.app), ["核对虚构展签 F-071"])
        self.assertNotIn(DRAFT.encode(), self.app.path.read_bytes())
        self.assertEqual(self.app.handle("查看记忆")["kind"], "memory_list")

    def test_no_older_result_keeps_original_clarification(self):
        host = self.host()
        self.assertEqual(self.approved(host)[1]["receipt"]["status"], "verified")
        self.assertIn("目前没有经过核对的结果", send(host, PREFIX + "这个结果")["detail"])
        self.assertEqual(row_bodies(self.app), [])

    def test_unverified_editor_blocks_stale_reference_and_busy_does_not_accept_reminders(self):
        self.app.record_result(OLDER)
        started, release = Event(), Event()
        host = self.host(make_editor(verified=False, started=started, release=release))
        task = stage(host)
        self.assertFalse(host.command({"kind": "text", "text": PREFIX + "这个结果"}))
        self.assertTrue(host.command({"kind": "approve", "taskId": task}))
        try:
            self.assertTrue(started.wait(5))
            self.assertFalse(host.command({"kind": "text", "text": PREFIX + "这个结果"}))
            self.assertEqual(row_bodies(self.app), [])
        finally:
            release.set()
        self.assertEqual(settle(host)["receipt"]["status"], "unverified")
        self.assertIn("未添加提醒", send(host, PREFIX + "这个结果")["detail"])
        self.assertEqual(row_bodies(self.app), [])
        send(host, "你能做什么")
        new_task = stage(host)
        self.assertTrue(host.command({"kind": "stop", "taskId": new_task}))
        self.assertIn("仍未确认", send(host, "上次结果")["detail"])

    def test_new_compatible_verification_persists_and_restores_standard_reference(self):
        self.app.record_result(OLDER)
        def compatible(*args, **kwargs):
            if kwargs.get("approved") is not True:
                raise AssertionError("fixture was not explicitly approved")
            return {"status": "verified", "result": 9, "evidence": "native-calculator-display"}
        host = self.host(calc=compatible)
        self.assertEqual(self.approved(host)[1]["receipt"]["status"], "verified")
        self.assertIn("未添加提醒", send(host, PREFIX + "这个结果")["detail"])
        task = send(host, "算 4+5")
        self.assertTrue(host.command({"kind": "approve", "taskId": task["taskId"]}))
        self.assertEqual(settle(host)["receipt"]["status"], "verified")
        send(host, PREFIX + "这个结果")
        self.assertEqual(row_bodies(self.app), ["核对从系统计算器读回：4 + 5 = 9。"])

    def test_reopened_host_retains_guard_without_old_authority(self):
        self.app.record_result(OLDER)
        host = self.host()
        task, _ = self.approved(host)
        output = subprocess.run([sys.executable, "-m", "desktop.assistant.test_host_draft_reminder_reference",
                                 "--reopen", str(self.app.path), task], encoding="utf-8",
                                capture_output=True, check=True, timeout=10)
        result = json.loads(output.stdout)
        self.assertFalse(result["old_approve"])
        self.assertEqual(result["bodies"], [])


if __name__ == "__main__":
    if sys.argv[1:2] == ["--reopen"]:
        app = _FixedClockAssistant(Path(sys.argv[2]))
        h = Host(app, no_calls, draft_executor=no_calls, enable_draft=True)
        old = h.command({"kind": "approve", "taskId": sys.argv[3]})
        send(h, PREFIX + "这个结果")
        print(json.dumps({"old_approve": old, "bodies": row_bodies(app)}, ensure_ascii=False))
    else:
        unittest.main()
