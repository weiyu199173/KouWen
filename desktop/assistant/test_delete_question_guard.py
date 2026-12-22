"""Destructive local command checks against synthetic temporary records."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from .session import Assistant
from .test_session import Capture


class DeleteQuestionGuardTests(unittest.TestCase):
    commands = ("取消提醒1", "取消提醒第 1条", "取消提醒第1条",
                "清除最近对话", "清除对话", "忘掉最近对话",
                "忘掉上次结果", "删除上次结果")
    marks = ("？", "?", "?!", "？。")

    def app(self, folder):
        assistant = Assistant(Path(folder)/"synthetic.sqlite", local_model=Capture(), external_model=Capture(True))
        with assistant._db() as db:
            db.execute("INSERT INTO notes(body) VALUES(?)",("测试记忆",))
            db.execute("INSERT INTO recent(role,body) VALUES(?,?)",("user","测试对话"))
            db.execute("INSERT INTO results(k,body) VALUES(1,?)",("合成已核对结果",))
            db.execute("INSERT INTO reminders(at,body) VALUES(?,?)",(2000000000,"测试事项"))
        return assistant

    def read(self, app):
        with app._db() as db:
            return {table:db.execute("SELECT * FROM "+table).fetchall()
                    for table in ("notes","recent","results","reminders","chat_epoch")}

    def test_questions_preserve_every_table_and_stay_local(self):
        with TemporaryDirectory() as folder:
            app=self.app(folder)
            before=self.read(app)
            for command in self.commands:
                for mark in self.marks:
                    with self.subTest(command=command,mark=mark):
                        self.assertEqual(app.handle(command+mark,allow_cloud=True)["kind"],"clarify")
                        self.assertEqual(self.read(app),before)
            self.assertEqual(app.external_model.messages,[])
            self.assertEqual(app.local_model.messages,[])

    def test_clear_commands_still_affect_only_the_intended_records(self):
        for command in self.commands:
            for ending in ("","！"):
                with self.subTest(command=command,ending=ending), TemporaryDirectory() as folder:
                    app=self.app(folder)
                    before=self.read(app)
                    reply=app.handle(command+ending)
                    after=self.read(app)
                    if command.startswith("取消"):
                        self.assertEqual(reply["kind"],"cancelled")
                        self.assertEqual(after,{**before,"reminders":[]})
                    else:
                        self.assertEqual(reply["kind"],"forgotten")
                        expected={**before,"recent":[],"chat_epoch":[(1,before["chat_epoch"][0][1]+1)]}
                        if "上次结果" in command:expected["results"]=[]
                        self.assertEqual(after,expected)

    def test_ordinary_questions_keep_original_text(self):
        with TemporaryDirectory() as folder:
            app=self.app(folder)
            for question in ("怎样清除对话？","如何删除上次结果？","刚才的结果怎么核对？","最近说过什么？"):
                self.assertEqual(app.handle(question)["kind"],"chat")
                user=[m for m in app.local_model.messages[-1] if m["role"]=="user"]
                self.assertEqual(user[-1]["content"],question)
            self.assertEqual(app.external_model.messages,[])
