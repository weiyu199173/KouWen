"""Fictional original profile. No provider, real personal data or device."""
from pathlib import Path
import sqlite3
import tempfile
import unittest
from .session import Assistant
from .official_memory import execute


class OfficialMemoryTest(unittest.TestCase):
    def setUp(self):
        self.folder=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.path=self.folder/"state.sqlite3"
        self.app=Assistant(self.path)
        info=self.path.stat()
        self.ident=[str(info.st_dev),str(info.st_ino)]

    def call(self,op,**kwargs):
        # Every call reopens the same existing original profile, as an
        # independent official Session/client process would.
        return execute({"profile":str(self.path),"identity":self.ident,"op":op,**kwargs})

    def test_real_original_database_across_explicit_sessions(self):
        first=self.call("remember",body="虚构星桥喜欢铜色")
        self.assertEqual(first,{"status":"saved","id":1})
        self.assertEqual(self.call("remember",body="虚构星桥喜欢铜色"),{"status":"unchanged"})
        self.assertIn("虚构星桥喜欢铜色",Assistant(self.path).handle("查看记忆")["text"])
        found=self.call("find",query="星桥",reveal=False)
        self.assertEqual(found["ids"],[1]);self.assertNotIn("fact",found)
        displayed=self.call("find",query="铜色",reveal=True)
        self.assertEqual(displayed["fact"],{"id":1,"text":"虚构星桥喜欢铜色",
            "truncated":False,"source":"explicit_local_save"})
        fixed=self.call("correct",id=1,body="虚构星桥喜欢暖金",stamp=displayed["stamp"])
        self.assertEqual(fixed,{"status":"saved","id":1})
        self.assertEqual(self.call("find",query="铜色",reveal=True)["status"],"missing")
        next_view=self.call("show",id=1)
        self.assertEqual(next_view["fact"]["text"],"虚构星桥喜欢暖金")
        self.assertEqual(next_view["fact"]["source"],"explicit_local_correction")
        self.assertEqual(self.call("forget",id=1,stamp=next_view["stamp"]),{"status":"deleted","id":1})
        self.assertEqual(self.call("show",id=1)["status"],"missing")
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM notes").fetchone()[0],0)
            self.assertEqual(db.execute("SELECT count(*) FROM note_explicit_meta").fetchone()[0],0)
            self.assertEqual(db.execute("SELECT epoch FROM chat_epoch").fetchone()[0],3)

    def test_exact_original_snapshot_cas_and_minimal_lookup(self):
        self.app.handle("记住：虚构一号星窗")
        self.app.handle("记住：虚构二号星窗")
        a=self.call("find",query="星窗",reveal=True)
        self.assertEqual(a["ids"],[1,2]);self.assertNotIn("fact",a)
        self.app.handle("把第1条记忆改成：虚构更正星窗")
        self.assertEqual(self.call("forget",id=1,stamp=a["stamp"]),{"status":"stale"})
        self.assertEqual(self.call("correct",id=2,body="虚构不可写",stamp=a["stamp"]),{"status":"stale"})
        self.assertIn("虚构更正星窗",self.app.handle("查看记忆")["text"])

    def test_selected_profile_replacement_never_rebinds_or_creates(self):
        self.app.handle("记住：虚构旧甲")
        before=self.call("find",query="旧甲",reveal=True)
        retired=self.path.with_name("retired.sqlite")
        self.path.rename(retired)
        replacement=Assistant(self.path)
        replacement.handle("记住：虚构新乙")
        self.assertEqual(self.call("find",query="旧甲",reveal=True),{"status":"unavailable"})
        self.assertEqual(self.call("forget",id=1,stamp=before["stamp"]),{"status":"unavailable"})
        self.assertIn("虚构新乙",replacement.handle("查看记忆")["text"])
        self.path.unlink()
        self.assertEqual(self.call("remember",body="虚构绝不创建"),{"status":"unavailable"})
        self.assertFalse(self.path.exists())

    def test_unknown_legacy_and_invalid_requests_stay_local(self):
        with sqlite3.connect(self.path) as db:db.execute("INSERT INTO notes(body) VALUES(?)",("虚构旧来源",))
        self.assertIsNone(self.call("show",id=1)["fact"]["source"])
        self.assertEqual(self.call("remember",body=""),{"status":"rejected"})
        self.assertEqual(self.call("forget",id=1,stamp=[0,"0"*64]),{"status":"stale"})
        self.assertEqual(self.call("find",query="虚构",reveal=False,unexpected=True),{"status":"rejected"})
        self.assertEqual(self.call("model",text="未知"),{"status":"rejected"})
        self.assertIn("虚构旧来源",self.app.handle("查看记忆")["text"])


if __name__=="__main__":unittest.main()
