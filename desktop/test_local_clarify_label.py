"""Real local Host and Assistant reminder text, no devices or provider."""
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
import json
import sys
import unittest

from desktop.assistant import Assistant
from desktop.host import Host

PROMPTS=("五分钟后提醒我", "空下来提醒我核对虚构清单", "取消提醒1？")

def wait(core):
    limit=monotonic()+2
    while monotonic()<limit:
        state=core.snapshot()
        if state["phase"] not in ("thinking","acting","stopping"):
            return state
        sleep(.005)
    raise AssertionError("failed to complete fictional fixture")

def submit(core,text):
    if not core.command({"kind":"text","text":text}):
        raise AssertionError("fictional command rejected")
    return wait(core)

class ChatFixture:
    def complete(self, _context, *, cloud_consent):
        assert cloud_consent is False
        return "请补充提醒事项。这句话是虚构聊天内容。"

def calc(*_, **__):
    return {"status":"verified","result":7,"evidence":"native-calculator-display"}

def draft(text, **_):
    return {"status":"verified","app":"Notepad","length":len(text.encode("utf-16-le"))//2,
       "sent":True, "openSubmitted":True, "launched":True, "stopRequested":False, "stopConfirmed":False,
       "submittedCount":1,"evidence":"native-editor-readback","freshEmptyVerified":True}

def count(assistant):
    with assistant._db() as conn:
        return conn.execute("SELECT COUNT(*) FROM reminders").fetchone()[0]

class LocalClarifyTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.assistant=Assistant(Path(tmp.name)/"state.sqlite3")
        self.core=Host(self.assistant,executor=calc)

    def test_original_clarifications_are_typed_and_do_not_write_reminders(self):
        for prompt in PROMPTS:
            with self.subTest(prompt=prompt):
                s=submit(self.core,prompt)
                self.assertEqual(s["phase"],"done","request settled, not itself a task")
                self.assertEqual(s["replySource"],"local_clarification")
                self.assertFalse(s["receiptCurrent"])
                self.assertIsNone(s["taskId"])
                self.assertEqual(count(self.assistant),0)

    def test_explicit_reminder_and_chat_with_similar_copy_are_not_clarifications(self):
        made=submit(self.core,"五分钟后提醒我核对虚构清单")
        self.assertIsNone(made["replySource"])
        self.assertIn("已设置",made["detail"])
        self.assertEqual(count(self.assistant),1)
        question=submit(self.core,"取消提醒1？")
        self.assertEqual(question["replySource"],"local_clarification")
        self.assertEqual(count(self.assistant),1)
        self.assistant.local_model=ChatFixture()
        talk=submit(self.core,"请聊一聊海面变化")
        self.assertIn("请补充提醒事项",talk["detail"])
        self.assertNotEqual(talk["replySource"],"local_clarification")
        self.assertEqual(count(self.assistant),1)

    def test_pending_approval_and_verified_completion_remain_distinct(self):
        submit(self.core,PROMPTS[0])
        pending=submit(self.core,"算 3+4")
        self.assertEqual(pending["phase"],"awaiting_approval")
        tid=pending["taskId"]
        self.assertIsNone(pending["replySource"])
        self.assertFalse(self.core.command({"kind":"text","text":PROMPTS[0]}))
        self.assertEqual(self.core.snapshot()["taskId"],tid)
        self.assertTrue(self.core.approve(tid))
        verified=wait(self.core)
        self.assertTrue(verified["receiptCurrent"])
        self.assertEqual(verified["receipt"]["status"],"verified")
        self.assertIsNone(verified["replySource"])
        clarification=submit(self.core,PROMPTS[0])
        self.assertEqual(clarification["replySource"],"local_clarification")
        self.assertFalse(clarification["receiptCurrent"])
        self.assertEqual(clarification["receipt"],verified["receipt"])
        self.assertEqual(count(self.assistant),0)

def fixture(combined=False):
    with TemporaryDirectory() as tmp:
        assistant=Assistant(Path(tmp)/"state.sqlite3")
        core=Host(assistant,executor=calc,draft_executor=draft,enable_draft=True)
        states={}
        states["clarifications"]=[submit(core,prompt) for prompt in PROMPTS]
        assert count(assistant)==0
        states["explicit"]=submit(core,"五分钟后提醒我核对虚构清单")
        states["pending"]=submit(core,"算 3+4")
        assert core.approve(states["pending"]["taskId"])
        states["verified"]=wait(core)
        assistant.local_model=ChatFixture()
        states["chat"]=submit(core,"请聊一聊海面变化")
        if combined:
            p=submit(core,"在系统编辑器里写未保存草稿：虚构文字")
            assert core.approve(p["taskId"])
            assert wait(core)["receipt"]["status"]=="verified"
            states["editor_reference"]=submit(core,"十分钟后提醒我核对刚才的结果")
            assert count(assistant)==1
        print(json.dumps(states,ensure_ascii=False))

if __name__=="__main__":
    if sys.argv[1:] in (["--fixture"],["--fixture","--combined"]):
        fixture("--combined" in sys.argv)
    else:
        unittest.main()
