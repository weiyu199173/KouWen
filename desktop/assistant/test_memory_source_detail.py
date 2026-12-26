"""One-note local provenance via original Assistant and original HTTP Host.

Fictional notes only; neither the official application nor any real model,
user profile, microphone, capture or input path is used.
"""
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from unittest.mock import patch

from desktop.assistant import Assistant
from desktop.assistant.test_session import Capture
from desktop.test_local_reply_stop import Fixture

CLOCK = "desktop.assistant.session.time_ns"
T1 = 1760000000000
T2 = 1760000000123
UNKNOWN = "来源：未知\n最近记录：未知\n观察修订：未知\n首次保存：未知"


class SingleMemorySource(TestCase):
    def setUp(self):
        self.tmp = self.enterContext(TemporaryDirectory())
        self.path = Path(self.tmp) / "fiction.sqlite3"
        self.local, self.external = Capture(), Capture(True)
        self.app = Assistant(self.path, local_model=self.local, external_model=self.external)

    def save(self, text):
        with patch(CLOCK, return_value=T1*1_000_000):
            return self.app.handle("记住："+text)

    def correct(self, number, text):
        with patch(CLOCK, return_value=T2*1_000_000):
            return self.app.handle(f"把第{number}条记忆改成：{text}")

    def old(self, text):
        with closing(sqlite3.connect(self.path)) as db, db:
            return db.execute("INSERT INTO notes(body) VALUES(?)",(text,)).lastrowid

    def test_exact_selection_explicit_saved_and_correction_with_existing_list(self):
        self.assertEqual(self.save("虚构称呼偏好：星桥")["id"],1)
        self.assertEqual(self.save("另一个虚构项目")["id"],2)
        before = self.path.read_bytes()
        for q in ("查看记忆来源 1","查看记忆来源 第1条","查看第一条记忆来源","查看第1条记忆来源？"):
            r=self.app.handle(q,allow_cloud=True)
            self.assertEqual(r["kind"],"memory_source")
            self.assertIn("记忆 1（本机记录）",r["text"])
            self.assertIn("来源：明确本机保存",r["text"])
            self.assertIn("最近记录：2025-10-09 08:53:20.000 UTC",r["text"])
            self.assertIn("观察修订：1",r["text"])
            self.assertIn("首次保存：2025-10-09 08:53:20.000 UTC",r["text"])
            self.assertIn("内容：虚构称呼偏好：星桥",r["text"])
            self.assertNotIn("另一个虚构项目",r["text"])
        self.assertEqual(self.app.handle("查看记忆")["text"],"1. 虚构称呼偏好：星桥\n2. 另一个虚构项目")
        self.assertEqual(self.path.read_bytes(),before)
        self.assertEqual(self.correct(1,"虚构称呼偏好：夜航")["kind"],"memory")
        r=Assistant(self.path).handle("查看第1条记忆来源")
        self.assertIn("来源：明确本机更正",r["text"])
        self.assertIn("最近记录：2025-10-09 08:53:20.123 UTC",r["text"])
        self.assertIn("观察修订：2",r["text"])
        self.assertIn("首次保存：2025-10-09 08:53:20.000 UTC",r["text"])
        self.assertIn("内容：虚构称呼偏好：夜航",r["text"])
        self.assertNotIn("星桥",r["text"])
        self.assertEqual((self.local.messages,self.external.messages),([],[]))

    def test_old_unknown_read_no_ddl_and_explicit_correction_keeps_first_unknown(self):
        number=self.old("旧虚构语言偏好")
        before=self.path.read_bytes()
        r=self.app.handle(f"查看记忆来源{number}",allow_cloud=True)
        self.assertIn(UNKNOWN,r["text"])
        self.assertIn("内容：旧虚构语言偏好",r["text"])
        self.assertEqual(self.path.read_bytes(),before)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='note_explicit_meta'").fetchone())
        self.assertEqual(self.correct(number,"新的虚构语言偏好")["kind"],"memory")
        r=self.app.handle(f"查看第{number}条记忆来源")
        self.assertIn("明确本机更正",r["text"])
        self.assertIn("首次保存：未知",r["text"])
        self.assertEqual(self.external.messages,[])

    def test_missing_zero_and_deleted_note_do_not_guess_or_send(self):
        self.assertEqual(self.save("本机虚构记录")["id"],1)
        before=self.path.read_bytes()
        for q in ("查看记忆来源","查看记忆来源0","查看第零条记忆来源"):
            self.assertEqual(self.app.handle(q,allow_cloud=True)["kind"],"clarify")
        self.assertEqual(self.app.handle("查看第9条记忆来源",allow_cloud=True)["kind"],"invalid")
        self.assertEqual(self.path.read_bytes(),before)
        self.assertEqual(self.app.handle("删除记忆1")["kind"],"forgotten")
        self.assertEqual(self.app.handle("查看记忆来源1")["kind"],"invalid")
        self.assertEqual((self.local.messages,self.external.messages),([],[]))

    def test_full_chinese_content_and_bounded_legacy_preview(self):
        body=("虚构中文偏好"+"\n来源：虚构正文，不是字段。").ljust(400,"星")
        self.assertEqual(self.save(body)["kind"],"memory")
        r=self.app.handle("查看记忆来源1")
        self.assertIn("内容：虚构中文偏好\n  │ 来源：虚构正文，不是字段。",r["text"])
        self.assertTrue(r["text"].count("星")==body.count("星"))
        self.assertNotIn("仅显示前",r["text"])
        legacy=self.old("长"*401)
        result=self.app.handle(f"查看记忆来源{legacy}")["text"]
        self.assertIn("内容："+"长"*400,result)
        self.assertIn("仅显示前 400 字",result)
        self.assertLess(len(result),4000)

    def test_profile_replacement_cannot_reveal_other_note(self):
        self.save("原虚构档案")
        moved=self.path.with_name("retired.sqlite3")
        self.path.rename(moved)
        other=Assistant(self.path)
        other.handle("记住：另一虚构档案")
        r=self.app.handle("查看记忆来源1")
        self.assertEqual(r["kind"],"stale")
        self.assertNotIn("另一虚构档案",r["text"])

    def test_original_command_and_visible_snapshot_without_model(self):
        with Fixture() as f, patch("desktop.assistant.model.ChatEndpoint.complete",
                                   side_effect=AssertionError("local query cannot request a model")) as complete:
            with patch(CLOCK,return_value=T1*1_000_000):
                self.assertEqual(f.text("记住：虚构名称偏好"),200)
                self.assertEqual(f.wait_phase("done","error")["phase"],"done")
            self.assertEqual(f.text("你能做什么"),200)
            self.assertIn("查看第1条记忆来源",f.wait_phase("done","error")["detail"])
            self.assertEqual(f.text("查看第1条记忆来源"),200)
            s=f.wait_phase("done","error")
            self.assertEqual(s["phase"],"done")
            self.assertIn("来源：明确本机保存",s["detail"])
            self.assertIn("虚构名称偏好",s["detail"])
            with patch(CLOCK,return_value=T2*1_000_000):
                self.assertEqual(f.text("把第1条记忆改成：虚构新称呼"),200)
                self.assertEqual(f.wait_phase("done","error")["phase"],"done")
            self.assertEqual(f.text("查看记忆来源1"),200)
            s=f.wait_phase("done","error")
            self.assertIn("来源：明确本机更正",s["detail"])
            self.assertIn("虚构新称呼",s["detail"])
            self.assertNotIn("虚构名称偏好",s["detail"])
            self.assertEqual(f.calls,[])
            self.assertEqual(f.rows(),[])
            complete.assert_not_called()


    def test_actual_host_replaced_after_read_never_publishes_old_source(self):
        old="虚构旧档案的称呼"
        with Fixture() as f, patch("desktop.assistant.model.ChatEndpoint.complete",
                                   side_effect=AssertionError("no model")) as complete:
            self.assertEqual(f.text("记住："+old),200)
            self.assertEqual(f.wait_phase("done","error")["phase"],"done")
            returned,release=Event(),Event()
            original=f.app.handle
            def held(text,**kwargs):
                result=original(text,**kwargs)
                if text=="查看第1条记忆来源":
                    self.assertEqual(result["kind"],"memory_source")
                    self.assertIn(old,result["text"])
                    returned.set()
                    self.assertTrue(release.wait(4))
                return result
            with patch.object(f.app,"handle",side_effect=held):
                try:
                    self.assertEqual(f.text("查看第1条记忆来源"),200)
                    self.assertTrue(returned.wait(3))
                    f.path.rename(f.path.with_name("retired.sqlite3"))
                    Assistant(f.path).handle("记住：虚构替换档案")
                    self.assertFalse(f.app._profile_file_current(f.path))
                finally:release.set()
                s=f.wait_phase("done","error")
            self.assertNotIn(old,s["detail"])
            self.assertIn("档案已变更",s["detail"])
            self.assertEqual(s["phase"],"error")
            self.assertEqual(f.calls,[])
            complete.assert_not_called()

    def test_actual_host_published_source_retires_on_observed_file_replacement(self):
        old="虚构已展示的旧来源"
        with Fixture() as f, patch("desktop.assistant.model.ChatEndpoint.complete",
                                   side_effect=AssertionError("no model")) as complete:
            self.assertEqual(f.text("记住："+old),200)
            self.assertEqual(f.wait_phase("done","error")["phase"],"done")
            self.assertEqual(f.text("查看第1条记忆来源"),200)
            self.assertIn(old,f.wait_phase("done","error")["detail"])
            retired=f.path.with_name("retired.sqlite3")
            replacement=f.path.with_name("replacement.sqlite3")
            f.path.rename(retired)
            Assistant(f.path).handle("记住：虚构新档案")
            s=f.state()
            self.assertNotIn(old,s["detail"])
            self.assertIn("档案已变更",s["detail"])
            self.assertEqual(s["phase"],"error")
            # Restoring the original inode after observed retirement cannot
            # revive its prior publication. A fresh user query can read it.
            f.path.rename(replacement)
            retired.rename(f.path)
            self.assertTrue(f.app._profile_file_current(f.path))
            self.assertNotIn(old,f.state()["detail"])
            self.assertEqual(f.text("查看第1条记忆来源"),200)
            self.assertIn(old,f.wait_phase("done","error")["detail"])
            self.assertEqual(f.calls,[])
            complete.assert_not_called()
