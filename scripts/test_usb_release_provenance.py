#!/usr/bin/env python3
"""Synthetic USB release gate checks, with no GitHub calls, engine, or model."""
import copy
import hashlib
import io
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

import usb_release_provenance as p

SHA = "1" * 40
TREE = "2" * 40
BUILD, RELEASE = 50001234567, 50001234568
TAG = "v0.1.0-preview.99"


def fixture():
    repo = {"id": p.REPO_ID, "full_name": p.REPO, "private": True}
    run = {"id": BUILD, "head_sha": SHA, "head_branch": "main", "status": "completed",
           "conclusion": "success", "event": "workflow_dispatch", "path": p.NATIVE_WORKFLOW,
           "name": p.NATIVE_NAME, "run_attempt": 1, "repository": repo, "head_repository": dict(repo)}
    jobs = {"total_count": 4, "jobs": []}
    artifacts = {"total_count": 4, "artifacts": []}
    for i, (key, host) in enumerate(p.HOSTS.items(), 1):
        jobs["jobs"].append({"id": i, "name": f"bundle ({key})", "run_id": BUILD,
                            "head_sha": SHA, "status": "completed", "conclusion": "success",
                            "labels": [host], "steps": [
                                {"name": p.NATIVE_STEP, "status": "completed", "conclusion": "success", "number": 11},
                                {"name": p.UPLOAD_STEP, "status": "completed", "conclusion": "success", "number": 12},
                            ]})
        artifacts["artifacts"].append({
            "id": 10 + i, "name": f"xukong-kouwen-{key}-engineering",
            "expired": False, "size_in_bytes": 21, "digest": "sha256:" + str(i) * 64,
            "workflow_run": {"id": BUILD, "repository_id": p.REPO_ID, "head_repository_id": p.REPO_ID,
                             "head_branch": "main", "head_sha": SHA},
        })
    return run, jobs, artifacts


def manifest(*records, dispatch=SHA, checkout=SHA, workflow_ref=None):
    return p.build_manifest(*records, dispatch, checkout, TREE,
                            workflow_ref or f"{p.REPO}/{p.RELEASE_WORKFLOW}@refs/heads/main",
                            BUILD, RELEASE, TAG)


def write_synthetic_archives(root, provenance, omit_exec=False):
    root.mkdir()
    for key, details in provenance["platforms"].items():
        path = root / f"{key}.zip"
        windows = key == "windows-x64"
        files = p.member_files(windows)
        data = b"synthetic non-executable file"
        with zipfile.ZipFile(path, "w") as z:
            if windows:
                for name in sorted(files):
                    z.writestr(name, data)
            else:
                raw = io.BytesIO()
                with tarfile.open(fileobj=raw, mode="w:gz") as tar:
                    for name in sorted(files):
                        member = tarfile.TarInfo(name)
                        member.size = len(data)
                        member.mode = 0o644 if omit_exec else 0o755
                        tar.addfile(member, io.BytesIO(data))
                z.writestr(f"{key}.tar.gz", raw.getvalue())
        contents = path.read_bytes()
        details["artifact"]["size_in_bytes"] = len(contents)
        details["artifact"]["sha256"] = hashlib.sha256(contents).hexdigest()


class ProvenanceTest(unittest.TestCase):
    def test_exact_match_is_stable_and_noncircular(self):
        records = fixture()
        expected = manifest(*records)
        records[1]["jobs"].reverse()
        records[2]["artifacts"].reverse()
        self.assertEqual(expected, manifest(*records))
        self.assertEqual(SHA, expected["source_commit"])
        self.assertEqual(TREE, expected["source_tree"])
        self.assertEqual(set(p.HOSTS), set(expected["platforms"]))
        with tempfile.TemporaryDirectory() as work:
            f = Path(work) / "manifest.json"
            p.write_manifest(f, expected)
            self.assertNotIn("final_zip_sha256", f.read_text(encoding="utf-8"))
            self.assertEqual(expected, p.read_json(f))
            with self.assertRaises(FileExistsError):
                p.write_manifest(f, expected)

    def test_historical_build_and_wrong_checkout_never_mix(self):
        historical = "3" * 40
        with self.assertRaisesRegex(ValueError, "exact release source"):
            manifest(*fixture(), dispatch=historical, checkout=historical)
        with self.assertRaisesRegex(ValueError, "checked-out source"):
            manifest(*fixture(), checkout=historical)
        with self.assertRaisesRegex(ValueError, "private release workflow"):
            manifest(*fixture(), workflow_ref=f"{p.REPO}/{p.RELEASE_WORKFLOW}@refs/heads/next")

    def test_fail_closed_on_native_job_and_artifact_metadata(self):
        valid = fixture()
        cases = [
            ((0, "run_attempt"), 2),
            ((0, "repository", "private"), False),
            ((0, "head_repository", "id"), p.REPO_ID + 1),
            ((0, "head_branch"), "next"),
            ((0, "event"), "pull_request"),
            ((0, "path"), ".github/workflows/other.yml"),
            ((1, "total_count"), 5),
            ((1, "jobs", 0, "id"), 2),
            ((1, "jobs", 0, "labels"), ["self-hosted", p.HOSTS["macos-apple-silicon"]]),
            ((1, "jobs", 0, "head_sha"), "3" * 40),
            ((1, "jobs", 0, "steps", 0, "conclusion"), "skipped"),
            ((1, "jobs", 0, "steps", 1, "number"), 9),
            ((2, "artifacts", 0, "id"), 12),
            ((2, "artifacts", 0, "expired"), True),
            ((2, "artifacts", 0, "digest"), None),
            ((2, "artifacts", 0, "size_in_bytes"), p.LIMIT + 1),
            ((2, "artifacts", 0, "workflow_run", "head_sha"), "3" * 40),
            ((2, "artifacts", 0, "workflow_run", "head_repository_id"), p.REPO_ID + 1),
        ]
        for path, changed in cases:
            with self.subTest(path=path):
                test = copy.deepcopy(valid)
                parent = test
                for item in path[:-1]:
                    parent = parent[item]
                parent[path[-1]] = changed
                with self.assertRaises((ValueError, TypeError)):
                    manifest(*test)

    def test_byte_exact_stage_and_wrong_archives(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            expected, archives = manifest(*fixture()), root / "raw"
            write_synthetic_archives(archives, expected)
            p.prepare_artifacts(expected, archives, root / "ok")
            for key in p.HOSTS:
                stage = root / "ok" / f"xukong-kouwen-{key}-engineering"
                self.assertTrue(stage.is_dir())
                self.assertTrue((stage / ("void.exe" if key == "windows-x64" else f"{key}.tar.gz")).is_file())
            with self.assertRaises(FileExistsError):
                p.prepare_artifacts(expected, archives, root / "ok")
            altered = archives / "macos-intel.zip"
            source = altered.read_bytes()
            altered.write_bytes(source[:-1] + bytes([source[-1] ^ 1]))
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                p.prepare_artifacts(expected, archives, root / "bad")
            altered.write_bytes(source[:-1])
            with self.assertRaisesRegex(ValueError, "size"):
                p.prepare_artifacts(expected, archives, root / "partial")

    def test_match_digest_is_not_enough_without_executable_layout(self):
        with tempfile.TemporaryDirectory() as work:
            expected = manifest(*fixture())
            root = Path(work)
            write_synthetic_archives(root / "raw", expected, omit_exec=True)
            with self.assertRaisesRegex(ValueError, "executable bit"):
                p.prepare_artifacts(expected, root / "raw", root / "bad")


if __name__ == "__main__":
    unittest.main()
