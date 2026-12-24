"""Correcting one memory by number, with the same guards as delete."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from .session import Assistant
from .test_session import Capture


class MemoryEditTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "state.sqlite3"
        self.app = Assistant(self.path, local_model=Capture(), external_model=Capture(True))
        self.local, self.cloud = self.app.local_model, self.app.external_model

    def state(self):
        with self.app._db() as db:
            return (db.execute("SELECT id,body FROM notes ORDER BY id").fetchall(),
                    db.execute("SELECT role,body FROM recent ORDER BY id").fetchall(),
                    db.execute("SELECT epoch FROM chat_epoch").fetchone())

    @patch("desktop.assistant.session.time_ns",return_value=1760000000000000000)
    def test_correction_keeps_the_number_and_clears_quoted_context(self, _clock):
        self.app.handle("记住：项目代号是星桥")
        self.app.handle("记住：下周一交周报")
        self.app.handle("继续聊天")
        self.local.messages.clear()
        before = self.state()
        reply = self.app.handle("把第 1 条记忆改成：项目代号是夜航")
        self.assertEqual(reply["kind"], "memory")
        self.assertEqual(reply["id"], 1)
        self.assertEqual(self.state(), ([(1, "项目代号是夜航"), (2, "下周一交周报")], [],
                                        (before[2][0] + 1,)))
        self.assertEqual(self.local.messages, [])
        self.assertEqual(self.cloud.messages, [])
        self.assertEqual(self.app.handle("查看记忆")["text"],
            "1. 来源：明确本机更正 · 本机记录：2025-10-09 08:53:20.000 UTC · 观察修订：2 · 首次保存：2025-10-09 08:53:20.000 UTC\n   内容：项目代号是夜航\n"
            "2. 来源：明确本机保存 · 本机记录：2025-10-09 08:53:20.000 UTC · 观察修订：1 · 首次保存：同最近记录\n   内容：下周一交周报")

    def test_chinese_number_and_optional_punctuation_are_accepted(self):
        self.app.handle("记住：甲")
        for command in ("把第一条记忆改成：乙", "请帮我将第 1 条记忆改为：乙",
                        "把 1 条记忆更正为:乙", "把第1条记忆更新为：乙", "把第一条记忆换成：乙"):
            with self.subTest(command=command):
                self.assertEqual(self.app.handle(command)["kind"], "memory")
                self.assertEqual(self.state()[0], [(1, "乙")])
                self.assertEqual(self.state()[1], [])

    def test_question_shaped_or_unsafe_corrections_never_write(self):
        self.app.handle("记住：甲")
        self.app.handle("继续聊天")
        self.local.messages.clear()
        before = self.state()
        for cloud in (False, True):
            for command in ("把第 1 条记忆改成乙？", "把第一条记忆改成乙可以吗", "把第一条记忆改成乙好不好", "把第 1 条记忆改成？", "把第 1 条记忆改成：",
                            "更正记忆", "更正记忆1", "修改记忆：乙",
                            "把第 9 条记忆改成：乙", "把第 1 条记忆改成：\u200b"):
                with self.subTest(command=command, cloud=cloud):
                    self.assertEqual(self.app.handle(command, allow_cloud=cloud)["kind"],
                                     "invalid" if "9" in command else "clarify")
                    self.assertEqual(self.state(), before)
        self.assertEqual(self.local.messages, [])
        self.assertEqual(self.cloud.messages, [])

    def test_a_duplicate_body_or_an_unchanged_body_is_not_written(self):
        self.app.handle("记住：甲")
        self.app.handle("记住：乙")
        self.app.handle("继续聊天")
        before = self.state()
        self.assertEqual(self.app.handle("把第 1 条记忆改成：乙")["kind"], "invalid")
        self.assertEqual(self.state(), before)
        reply = self.app.handle("把第 1 条记忆改成：甲")
        self.assertEqual(reply["kind"], "memory")
        self.assertIn("没有改动", reply["text"])
        self.assertEqual(self.state(), before)

    @patch("desktop.assistant.session.time_ns",return_value=1760000000000000000)
    def test_a_correction_survives_a_restart_without_resurrection(self, _clock):
        self.app.handle("记住：甲")
        self.app.handle("把第 1 条记忆改成：乙")
        reopened = Assistant(self.path)
        self.assertEqual(reopened.handle("查看记忆")["text"],
            "1. 来源：明确本机更正 · 本机记录：2025-10-09 08:53:20.000 UTC · 观察修订：2 · 首次保存：2025-10-09 08:53:20.000 UTC\n   内容：乙")
        self.assertEqual(reopened.handle("把第 1 条记忆改成：丙")["kind"], "memory")
        self.assertEqual(Assistant(self.path).handle("查看记忆")["text"],
            "1. 来源：明确本机更正 · 本机记录：2025-10-09 08:53:20.000 UTC · 观察修订：3 · 首次保存：2025-10-09 08:53:20.000 UTC\n   内容：丙")

    def test_a_deleted_memory_cannot_be_corrected_back(self):
        self.app.handle("记住：甲")
        self.app.handle("删除记忆1")
        before = self.state()
        self.assertEqual(self.app.handle("把第 1 条记忆改成：乙")["kind"], "invalid")
        self.assertEqual(self.state(), before)


if __name__ == "__main__":
    unittest.main()
