"""Original single memory store capacity and minimum explicit retrieval."""
import hashlib,json,sqlite3
from .session import _memory_list_version
from .test_root_memory import MemoryHost

class Capacity(MemoryHost):
    def test_real_root_over_64_notes_long_fact_same_m0_and_no_cloud_recall(self):
        for n in range(70):
            self.assertEqual(self.app.handle("记住：虚构共用类别条目"+str(n))["kind"],"memory")
        fact="虚构长记忆标题："+("这段虚构资料需要完整保存，句子既有长度也有来源。" * 35)+"唯一尾巴"
        self.assertGreater(len(fact),400)
        self.command(fact+"，记住",dict(kind="remember",fact=fact))
        self.assertEqual(len(self.notes()),71)
        self.assertEqual(self.notes()[-1][1],fact)
        r=self.m0("find",query="虚构长记忆标题",reveal=True)
        self.assertEqual(r["fact"]["text"],fact);self.assertFalse(r["fact"]["truncated"])
        self.assertEqual(r["fact"]["source"],"explicit_local_save")
        self.command("查找记忆：虚构长记忆标题",dict(kind="recall",query="虚构长记忆标题"))
        self.assertIn("唯一尾巴",self.h.detail)
        broad=self.m0("find",query="共用类别",reveal=True)
        self.assertEqual(broad["matches"],70);self.assertEqual(len(broad["ids"]),5);self.assertNotIn("fact",broad)
        self.command("Ordinary unrelated conversation",dict(kind="reply",message="fictional answer"))
        self.assertNotIn("唯一尾巴",json.dumps(self.m.inputs[-1]["payload"],ensure_ascii=False))
        self.assertEqual(self.peers,[])
        page=self.app.handle("查看记忆")["text"]
        self.assertIn("查看记忆第2页",page)
        self.assertNotIn("虚构长记忆标题",page)
        self.assertIn("虚构长记忆标题",self.app.handle("查看记忆第2页")["text"])
        new=fact.replace("唯一尾巴","新唯一尾巴")
        r=self.m0("show",id=71)  # fresh explicit CAS after other dialogue
        self.assertEqual(self.m0("correct",id=71,body=new,stamp=r["stamp"]),{"status":"saved","id":71})
        got=self.m0("show",id=71)
        self.assertEqual(got["fact"]["text"],new)
        self.assertEqual(got["fact"]["source"],"explicit_local_correction")
        self.assertEqual(self.m0("forget",id=71,stamp=got["stamp"]),{"status":"deleted","id":71})
        self.assertEqual(len(self.notes()),70)

    def test_large_original_stream_digest_exact_and_stale_write_rejected(self):
        for n in range(72):self.app.handle("记住：虚构组"+str(n))
        old=self.notes()
        with sqlite3.connect(self.app.path) as db:
            ep=db.execute("SELECT epoch FROM chat_epoch").fetchone()[0]
            stamp=_memory_list_version(ep,db.execute("SELECT id,body FROM notes ORDER BY id"))
        expected=hashlib.sha256(json.dumps(old,ensure_ascii=True,separators=(",",":")).encode("ascii")).digest()
        self.assertEqual(stamp,(ep,expected))
        got=self.m0("show",id=71);self.app.handle("记住：虚构后来")
        self.assertEqual(self.m0("forget",id=71,stamp=got["stamp"]),{"status":"stale"})
        self.assertEqual(len(self.notes()),73)
