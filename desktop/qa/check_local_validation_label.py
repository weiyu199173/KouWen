"""Real local Host snapshots for the typed validation rejection projection.

No native executors, real providers, devices, permission changes or external writes.
"""
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic, sleep
import json
import sys
import unittest

from desktop.assistant import Assistant
from desktop.host import Host

MISSING_MEMORY = "把第 999 条记忆改成：项目代号是虚构灯塔"
MISSING_REMINDER = "把「虚构的不存在的清单」提醒改到明早九点"
CLARIFY = "五分钟后提醒我"
SCHEDULE = "五分钟后提醒我核对虚构灯塔清单"
NOW = datetime(2030, 2, 3, 18, tzinfo=timezone.utc)
SOURCE = "local_validation_rejection"


class Clocked(Assistant):
    def handle(self, text, **kwargs):
        return super().handle(text, now=NOW, **kwargs)

    def due(self, now=None):
        return super().due(NOW if now is None else now)


def no_action(*args, **kwargs):
    raise AssertionError("no native executor is allowed")


def send(core, text):
    assert core.command({"kind": "text", "text": text}) is True


def then(core, phases):
    deadline = monotonic() + 3
    while monotonic() < deadline:
        state = core.snapshot()
        if state["phase"] in phases:
            return state
        sleep(.002)
    raise AssertionError(f"no terminal state for {phases}")


def submit(core, text):
    send(core, text)
    return then(core, ("done", "error", "awaiting_approval", "paused"))


class FixedAnswer:
    def __init__(self, text, blocked=False):
        self.text = text
        self.entered = Event()
        self.release = Event()
        if not blocked:
            self.release.set()

    def complete(self, _messages, *, cloud_consent):
        assert cloud_consent is False, "test fixture, no external model"
        self.entered.set()
        if not self.release.wait(3):
            raise TimeoutError("test fixture was not released")
        return self.text


def records(assistant):
    with assistant._db() as db:
        return tuple(tuple(db.execute("SELECT * FROM " + table).fetchall())
                     for table in ("notes", "reminders", "recent", "results", "chat_epoch"))


def build():
    with TemporaryDirectory() as folder:
        path = Path(folder) / "profile.db"
        assistant = Clocked(path)
        both = Host(assistant, no_action, draft_executor=no_action)
        before = records(assistant)
        memory = submit(both, MISSING_MEMORY)
        missed_reminder = submit(both, MISSING_REMINDER)
        clarify = submit(both, CLARIFY)
        unsupported_division = submit(both, "算7÷2")
        zero_division = submit(both, "算7÷0")
        assert "目前只支持能整除的除法" in unsupported_division["detail"]
        assert "除数不能为 0" in zero_division["detail"]
        assert before == records(assistant), "no row or chat epoch changes from invalid/clarify"
        assert "未更正" in memory["detail"] and "未改期" in missed_reminder["detail"]
        assert memory["taskId"] is None and missed_reminder["taskId"] is None
        assert memory["receipt"] is None and missed_reminder["receipt"] is None
        created = submit(both, SCHEDULE)
        assert len(records(assistant)[1]) == 1 and "已设置" in created["detail"]

        # Real Assistant passes a local model's text through as a chat reply;
        # exact equality does not make the reply a local command rejection.
        provider = FixedAnswer(memory["detail"])
        assistant.local_model = provider
        chat = submit(both, "说说虚构灯塔的故事")
        assert provider.entered.is_set() and chat["detail"] == memory["detail"]

        # A real reset from a different Host on the same synthetic profile
        # invalidates a legitimately in-flight answer. It is not a local
        # validation refusal, and the fixed answer never leaks back.
        gated = FixedAnswer(memory["detail"], blocked=True)
        assistant.local_model = gated
        send(both, "再说说虚构灯塔")
        assert gated.entered.wait(3)
        waiting = both.snapshot()
        reset_core = Host(Clocked(path), no_action, draft_executor=no_action)
        try:
            reset = submit(reset_core, "清除最近对话")
            assert "已清除" in reset["detail"]
        finally:
            gated.release.set()
        stale = then(both, ("error", "done"))
        assert stale["detail"] == "对话资料已变更，先前的答复已丢弃。"
        assert records(assistant)[2] == (), "late chat must not reappear in recent turns"

        pending = submit(both, "算 3+4")
        assert pending["phase"] == "awaiting_approval"
        assert both.command({"kind": "stop", "taskId": pending["taskId"]})
        not_started = both.snapshot()
        assert not_started["receipt"]["status"] == "not-started"
        assert records(assistant)[3] == (), "no executed or verified native result"
        invalid_after_cancel = submit(both, MISSING_MEMORY)
        assert invalid_after_cancel["receipt"] == not_started["receipt"]
        assert invalid_after_cancel["receiptCurrent"] is False
        assert invalid_after_cancel["taskId"] is None

        # Isolated in-process executor returns only test metadata. It has
        # no authority and calls no app or device; check the existing
        # unverified receipt and its later read-only result query.
        attempts = []
        def unverified(*_, approved, **__):
            assert approved is True
            attempts.append("fictional unverified result")
            return {"status": "unverified", "submitted": []}

        evidence = Host(Clocked(Path(folder) / "evidence.db"), unverified, draft_executor=no_action)
        proposal = submit(evidence, "算 3+4")
        assert evidence.command({"kind": "approve", "taskId": proposal["taskId"]})
        no_result = then(evidence, ("error",))
        checked = submit(evidence, "上次结果")
        assert len(attempts) == 1
        assert no_result["receipt"]["status"] == "unverified"
        assert checked["receiptCurrent"] is False and "没有重新执行" in checked["detail"]
        return dict(memory=memory, missedReminder=missed_reminder, clarify=clarify,
                    created=created, chat=chat, waiting=waiting, reset=reset, stale=stale,
                    pending=pending, notStarted=not_started, afterCancel=invalid_after_cancel,
                    noResult=no_result, checked=checked, unsupportedDivision=unsupported_division,
                    zeroDivision=zero_division)


class ValidationLabelProof(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.f = build()

    def test_invalid_commands_are_accepted_as_text_but_do_not_claim_execution(self):
        for key in ("memory", "missedReminder", "afterCancel", "unsupportedDivision", "zeroDivision"):
            state = self.f[key]
            self.assertEqual(state["phase"], "done", "unchanged Host liveness phase")
            self.assertEqual(state["replySource"], SOURCE)
            self.assertIsNone(state["taskId"])
            self.assertFalse(state["receiptCurrent"])

    def test_model_cannot_choose_the_local_rejection_type_even_with_equal_words(self):
        self.assertEqual(self.f["chat"]["detail"], self.f["memory"]["detail"])
        self.assertEqual(self.f["chat"]["replySource"], "local_chat")
        self.assertEqual(self.f["clarify"]["replySource"], "local_clarification")
        self.assertIsNone(self.f["created"]["replySource"])

    def test_waiting_reset_and_discarded_reply_keep_their_original_state(self):
        self.assertEqual(self.f["waiting"]["phase"], "thinking")
        self.assertIsNone(self.f["waiting"]["replySource"])
        self.assertEqual(self.f["reset"]["phase"], "done")
        self.assertIsNone(self.f["reset"]["replySource"])
        self.assertEqual(self.f["stale"]["phase"], "error")
        self.assertIsNone(self.f["stale"]["replySource"])
        self.assertEqual(self.f["pending"]["phase"], "awaiting_approval")
        self.assertEqual(self.f["notStarted"]["phase"], "paused")
        for key in ("noResult", "checked"):
            self.assertEqual(self.f[key]["phase"], "error")
            self.assertIsNone(self.f[key]["replySource"])


if __name__ == "__main__":
    if sys.argv[1:] == ["--fixture"]:
        print(json.dumps(build(), ensure_ascii=False))
    else:
        unittest.main()
