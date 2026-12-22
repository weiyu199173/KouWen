import re
import tempfile
import unittest
from pathlib import Path
from qualify_portable_chat import cite, inspect_linux_tree, surviving_linux_tree, staged, text

class Harness(unittest.TestCase):
    def test_answer_normalization_preserves_polarity(self):
        self.assertEqual(text("４２。"),"42")
        self.assertEqual(text("不允许。"),"不允许")
        self.assertIsNone(re.fullmatch("不允许",text("允许。")))
        self.assertIsNone(re.fullmatch("42",text("19+23=42")))

    def test_excerpt_is_quoted_and_independent(self):
        prompt=cite('地点叫"星火站"。','只输出地点')
        self.assertIn(r'\"星火站\"',prompt)
        self.assertTrue(prompt.endswith("问题：只输出地点"))

    def test_linux_sampler_checks_non_main_thread_children(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            for pid,start,rss in [(3,100,21),(9,200,75)]:
                d=root/str(pid)
                d.mkdir()
                (d/"status").write_text(f"VmRSS:	{rss} kB\n")
                (d/"stat").write_text(f"{pid} (name with parentheses ()) S "+" ".join("0" for _ in range(18))+" "+str(start))
            threads=root/"3"/"task"/"7"
            threads.mkdir(parents=True)
            (threads/"children").write_text("9 ")
            self.assertEqual(inspect_linux_tree(3,root),(96,{3:"100",9:"200"}))
            self.assertEqual(surviving_linux_tree({9:"200"},root),[9])
            self.assertEqual(surviving_linux_tree({9:"other"},root),[])

    def test_stage_relocated_bundle(self):
        import os
        suffix=".exe" if os.name=="nt" else ""
        with tempfile.TemporaryDirectory() as t:
            base=Path(t)
            bundle=base/"source"
            rt=bundle/"runtime"
            rt.mkdir(parents=True)
            (bundle/("void"+suffix)).write_bytes(b"app")
            (rt/("llama-server"+suffix)).write_bytes(b"engine")
            model=base/"model.gguf"
            model.write_bytes(b"model")
            target=base/"搬运 QA"
            target.mkdir()
            app=staged(bundle,model,target)
            self.assertEqual(app.read_bytes(),b"app")
            self.assertEqual((target/"models/model.gguf").read_bytes(),b"model")
            self.assertEqual((target/"runtime"/("llama-server"+suffix)).read_bytes(),b"engine")

if __name__=="__main__": unittest.main()
