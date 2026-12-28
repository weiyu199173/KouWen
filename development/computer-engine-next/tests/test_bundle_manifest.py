import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from computer_engine.packaging.manifest import UPSTREAM, sha256, verify_bundle, create_manifest

class BundleManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "licenses").mkdir()
        upstream = {}
        for name, (commit, license_id) in UPSTREAM.items():
            relative = f"licenses/{name}.txt"
            (self.root / relative).write_text(license_id)
            upstream[name] = {"commit": commit, "license": license_id, "license_path": relative}
        (self.root / "candidate.bin").write_bytes(b"candidate")
        fixture_hashes = {name: sha256(self.root / src["license_path"]) for name, src in upstream.items()}
        p = patch("computer_engine.packaging.manifest.LICENSE_SHA256", fixture_hashes)
        p.start()
        self.addCleanup(p.stop)
        self.manifest = {"schema": 1, "target": "linux-x86_64", "evidence": "artifact-only",
                         "upstream": upstream, "files": self.files()}
    def files(self):
        return [{"path": p.relative_to(self.root).as_posix(), "sha256": sha256(p),
                 "bytes": p.stat().st_size} for p in self.root.rglob("*") if p.is_file()]
    def test_valid(self):
        result = verify_bundle(self.root, self.manifest)
        self.assertEqual(result["files"], 3)
        self.assertEqual(result["real_desktop_acceptance"], "not-tested")
    def test_tampered_file(self):
        (self.root / "candidate.bin").write_bytes(b"Candidate")
        with self.assertRaisesRegex(ValueError, "integrity mismatch"):
            verify_bundle(self.root, self.manifest)
    def test_missing_license(self):
        self.manifest["files"] = [row for row in self.manifest["files"] if "freefall" not in row["path"]]
        with self.assertRaisesRegex(ValueError, "license file missing"):
            verify_bundle(self.root, self.manifest)
    def test_substituted_license(self):
        (self.root / "licenses/freefall.txt").write_text("wrong license")
        self.manifest["files"] = self.files()
        with self.assertRaisesRegex(ValueError, "license text mismatch"):
            verify_bundle(self.root, self.manifest)
    def test_wrong_lock(self):
        self.manifest["upstream"]["freefall"]["commit"] = "0" * 40
        with self.assertRaisesRegex(ValueError, "wrong upstream"):
            verify_bundle(self.root, self.manifest)
    def test_unlisted_payload(self):
        (self.root / "extra").touch()
        with self.assertRaisesRegex(ValueError, "complete staging"):
            verify_bundle(self.root, self.manifest)
    def test_symlink(self):
        (self.root / "alias").symlink_to(self.root / "candidate.bin")
        self.manifest["files"] = self.files()
        with self.assertRaisesRegex(ValueError, "symlink"):
            verify_bundle(self.root, self.manifest)
    def test_traversal(self):
        self.manifest["files"][0]["path"] = "../outside"
        with self.assertRaisesRegex(ValueError, "non-canonical"):
            verify_bundle(self.root, self.manifest)
    def test_case_collision(self):
        row = copy.copy(self.manifest["files"][0])
        row["path"] = row["path"].upper()
        self.manifest["files"].append(row)
        with self.assertRaisesRegex(ValueError, "case-colliding"):
            verify_bundle(self.root, self.manifest)
    def test_invalid_evidence(self):
        self.manifest["evidence"] = "real-desktop-passed"
        with self.assertRaisesRegex(ValueError, "cannot certify"):
            verify_bundle(self.root, self.manifest)

    def test_create_manifest(self):
        candidate = create_manifest(self.root, "linux-x86_64")
        self.assertEqual(verify_bundle(self.root, candidate)["files"], 3)
        self.assertEqual(candidate, create_manifest(self.root, "linux-x86_64"))

    def test_create_with_wrong_license(self):
        (self.root / "licenses/freefall.txt").write_text("wrong license")
        with self.assertRaisesRegex(ValueError, "license text mismatch"):
            create_manifest(self.root, "linux-x86_64")

    def test_native_candidate_never_contains_old_offline_runtime_or_renamed_weights(self):
        for name,raw in (("runtime/llama-server",b"engine"),("runtime/LLAMA-SERVER.EXE",b"engine"),
                         ("platforms/linux-x64/void",b"go"),("VOID.EXE",b"go"),
                         ("packs/weights.GGUF",b"model"),("packs/renamed.dat",b"GGUF"+b"test"),
                         ("runtime/libllama.so.1",b"engine")):
            with self.subTest(path=name):
                bad=self.root/name;bad.parent.mkdir(parents=True,exist_ok=True);bad.write_bytes(raw)
                try:
                    # A perfect SHA does not qualify a retired payload.
                    self.manifest["files"]=self.files()
                    with self.assertRaisesRegex(ValueError,"retired"):
                        verify_bundle(self.root,self.manifest)
                    with self.assertRaisesRegex(ValueError,"retired"):
                        create_manifest(self.root,"linux-x86_64")
                finally:bad.unlink()
    def test_preserve_lightweight_vad_and_numerical_payloads(self):
        for name in ("voice/vad.onnx","runtime/onnxruntime.so","runtime/numpy/core.dat"):
            p=self.root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b"synthetic VAD")
        m=create_manifest(self.root,"linux-x86_64")
        self.assertEqual(verify_bundle(self.root,m)["files"],6)
