#!/usr/bin/env python3
"""Offline unit tests for model-source routing and strict byte checks."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT/"scripts"/"fetch_model.py"
MODELS = json.loads((ROOT/"packaging"/"model-catalog.json").read_text(encoding="utf-8"))
FAKE_WEIGHT = b"GGUF-QA-MOCK-FOR-HASH-CHECK"
FAKE_LICENSE = b"PREP-TEST-ONLY"

class ModelPrepTest(unittest.TestCase):
    def prepare(self, key, bad=""):
        src = MODELS[key]
        item = {**src, "bytes":len(FAKE_WEIGHT), "sha256":hashlib.sha256(FAKE_WEIGHT).hexdigest(),
                "license_sha256":hashlib.sha256(FAKE_LICENSE).hexdigest()}
        license_prefix = "https://huggingface.co/{}/resolve/{}/".format(
            item.get("license_repository", item["repository"]),
            item.get("license_revision", item["revision"]))
        weight_url = "https://huggingface.co/{}/resolve/{}/{}?download=true".format(
            item["repository"], item["revision"], item["file"])
        def get(url, timeout):
            if url == weight_url: return io.BytesIO(b"invalid" if bad=="weight" else FAKE_WEIGHT)
            if url == license_prefix+"LICENSE": return io.BytesIO(b"invalid" if bad=="license" else FAKE_LICENSE)
            self.fail("unexpected URL")
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        bundle = Path(work.name)
        (bundle/"void").touch()
        with patch.object(sys, "argv", [str(SCRIPT),key,str(bundle)]), patch("urllib.request.urlopen", get), \
             patch("json.loads",return_value={key:item}), contextlib.redirect_stdout(io.StringIO()):
            if bad:
                with self.assertRaises(ValueError):
                    runpy.run_path(str(SCRIPT), run_name="__main__")
                self.assertFalse((bundle/"models/model.gguf").exists())
                self.assertFalse((bundle/"licenses/model.txt").exists())
            else:
                runpy.run_path(str(SCRIPT), run_name="__main__")
                self.assertEqual((bundle/"models/model.gguf").read_bytes(),FAKE_WEIGHT)
                self.assertEqual((bundle/"licenses/model.txt").read_bytes(),FAKE_LICENSE)
        if not bad:
            self.assertEqual(json.loads((bundle/"models/model-source.json").read_text()),item)
    def test_mocked_downloads(self):
        for k in MODELS:
            with self.subTest(k=k): self.prepare(k)
    def test_bad_weight(self): self.prepare("balanced", "weight")
    def test_bad_license(self): self.prepare("balanced", "license")
    def test_pin(self):
        for k,m in MODELS.items():
            self.assertRegex(m["sha256"],r"^[0-9a-f]{64}$")
            self.assertRegex(m["license_sha256"],r"^[0-9a-f]{64}$")
            self.assertRegex(m["revision"],r"^[0-9a-f]{40}$")
            self.assertGreater(m["bytes"],0)
            if k=="balanced": self.assertEqual(m.get("license_repository"),"Qwen/Qwen3.5-2B")
if __name__=="__main__": unittest.main()
