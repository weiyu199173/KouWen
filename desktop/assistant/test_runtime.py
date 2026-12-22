import os, tempfile, unittest
from pathlib import Path
from .session import Assistant
from .runtime import ManagedLocalModel, _verify

class RuntimeTests(unittest.TestCase):
    def test_no_launch_unverified(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"untrusted"
            p.write_text("not a model")
            with self.assertRaises(ValueError):_verify(p,"0"*64)
            mgr=ManagedLocalModel(p,p)
            with self.assertRaises((RuntimeError,ValueError)):mgr.start()
            self.assertIsNone(mgr.proc);mgr.close()
    @unittest.skipUnless(os.environ.get("XK_TEST_ENGINE") and os.environ.get("XK_TEST_MODEL"),"requires pinned local artifacts")
    def test_real_local(self):
        mgr=ManagedLocalModel(os.environ["XK_TEST_ENGINE"],os.environ["XK_TEST_MODEL"])
        try:
            endpoint=mgr.start()
            child=mgr.proc
            with tempfile.TemporaryDirectory() as tmp:
                db=Path(tmp)/"assistant.db"
                Assistant(db).handle("记住：星图项目的颜色是靛蓝色")
                a=Assistant(db,local_model=endpoint)
                outcome=a.handle("星图项目的颜色是什么？请只说颜色。")
                self.assertEqual(outcome["source"],"local")
                self.assertIn("靛蓝",outcome["text"])
        finally:mgr.close()
        self.assertIsNotNone(child.poll())
