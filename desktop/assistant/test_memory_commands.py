"""No devices or network: use fresh profiles and fake text providers."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from .session import Assistant
from .test_session import Capture


class MemoryCommandTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.app = Assistant(Path(temp.name) / "state.sqlite3",
                             local_model=Capture(), external_model=Capture(True))
        self.local, self.cloud = self.app.local_model, self.app.external_model

    def state(self):
        with self.app._db() as db:
            return (db.execute("SELECT id,body FROM notes ORDER BY id").fetchall(),
                    db.execute("SELECT role,body FROM recent ORDER BY id").fetchall(),
                    db.execute("SELECT epoch FROM chat_epoch").fetchone())

    def test_empty_and_question_shaped_writes_stay_local_without_writing(self):
        before = self.state()
        for cloud in (False, True):
            for command in ("记住", "请记住：", "记住：……", "记住：\u200b",
                            "记住了吗？", "记住了吗", "记住这件事了吗？",
                            "请帮我记住：没有扩大写入语法"):
                with self.subTest(command=command, cloud=cloud):
                    self.assertEqual(self.app.handle(command, allow_cloud=cloud)["kind"], "clarify")
                    self.assertEqual(self.state(), before)
        self.assertEqual(self.local.messages, [])
        self.assertEqual(self.cloud.messages, [])

    def test_delete_requires_unambiguous_number_and_does_not_clear_other_state(self):
        self.app.handle("记住：甲")
        self.app.handle("记住：乙")
        self.app.handle("继续聊天")
        self.local.messages.clear()
        before = self.state()
        for cloud in (False, True):
            for command in ("删除记忆1？", "请删除记忆1?!", "忘掉第1条？。", "删除记忆",
                            "删除记忆第一条", "删除记忆1和2", "忘记第1条和第2条",
                            "请帮我删除记忆：甲"):
                with self.subTest(command=command, cloud=cloud):
                    self.assertEqual(self.app.handle(command, allow_cloud=cloud)["kind"], "clarify")
                    self.assertEqual(self.state(), before)
        self.assertEqual(self.local.messages, [])
        self.assertEqual(self.cloud.messages, [])
        self.assertEqual(self.app.handle("删除记忆1")["kind"], "forgotten")
        self.assertEqual(self.state(), ([(2, "乙")], [], (before[2][0] + 1,)))

    def test_literal_questions_and_ordinary_chat_are_preserved(self):
        for body in ("截止日期是几号？", "🚀", "A：B"):
            self.assertEqual(self.app.handle("记住：" + body)["kind"], "memory")
        expected = [(1, "截止日期是几号？"), (2, "🚀"), (3, "A：B")]
        self.assertEqual(self.state()[0], expected)
        for question in ("忘记第1次登录时间怎么办？", "忘记2026年的会议时间怎么办？",
                         "忘记密码怎么办？", "删除记忆功能在哪里？", "如何删除记忆？"):
            self.assertEqual(self.app.handle(question)["kind"], "chat")
        self.assertEqual(len(self.local.messages), 5)
        self.assertEqual(self.cloud.messages, [])
        self.assertEqual(self.state()[0], expected)
