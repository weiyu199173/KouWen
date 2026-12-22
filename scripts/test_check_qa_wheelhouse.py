import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).with_name("check_qa_wheelhouse.py").resolve()


class WheelhouseTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="验收 QA ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.folder = self.root / "wheelhouse"
        self.folder.mkdir()

    def run_check(self, target, *options, script=SCRIPT):
        result = subprocess.run(
            [sys.executable, "-I", "-X", "utf8", script, "--target", target,
             "--wheelhouse", self.folder, *options],
            capture_output=True, cwd=self.root, text=True, encoding="utf-8",
            timeout=10,
        )
        self.assertNotIn(str(self.root), result.stdout + result.stderr)
        return result

    def test_empty_real_locks_are_not_ready_for_any_target(self):
        for target, arch, native_count in (
                ("windows-x64", "win_amd64", 8),
                ("macos14-intel", "macosx_14_0_x86_64", 10),
                ("macos14-arm64", "macosx_14_0_arm64", 10)):
            for extra in ((), ("--with-voice",)):
                with self.subTest(target=target, voice=bool(extra)):
                    result = self.run_check(target, *extra)
                    self.assertEqual(result.returncode, 1, result.stderr)
                    reply = json.loads(result.stdout)
                    self.assertEqual(reply["kind"], "source-qa-wheelhouse")
                    self.assertEqual(reply["target"], target)
                    self.assertEqual(reply["expectedCount"], native_count + (6 if extra else 0))
                    self.assertEqual(reply["verified"], [])
                    self.assertEqual(len(reply["missing"]), reply["expectedCount"])
                    if extra:
                        self.assertIn(f"numpy-2.3.5-cp312-cp312-{arch}.whl", reply["missing"])

    def synthetic(self):
        script = self.root / "scripts" / SCRIPT.name
        script.parent.mkdir()
        shutil.copyfile(SCRIPT, script)
        lock = self.root / "desktop" / "native" / "requirements-qa.lock"
        lock.parent.mkdir(parents=True)
        filename = "demo_bundle-1.0-cp312-cp312-win_amd64.whl"
        payload = b"not executable; only file hash is checked"
        digest = hashlib.sha256(payload).hexdigest()
        block = f'# {filename}\ndemo-bundle==1.0 ; sys_platform == "win32" \\\n    --hash=sha256:{digest}\n'
        lock.write_text(block, encoding="utf-8")
        return script, lock, filename, payload, block

    def test_real_cli_checks_bytes_and_ignores_unlisted_wheel(self):
        script, _, filename, payload, _ = self.synthetic()
        (self.folder / "demo_bundle-1.0-cp312-cp312-macosx_14_0_x86_64.whl").write_bytes(payload)
        result = self.run_check("windows-x64", script=script)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(json.loads(result.stdout)["missing"], [filename])
        target = self.folder / filename
        target.write_bytes(payload)
        result = self.run_check("windows-x64", script=script)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["verified"], [filename])
        target.write_bytes(b"corrupted")
        result = self.run_check("windows-x64", script=script)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(json.loads(result.stdout)["hashMismatch"], [filename])
        target.unlink()
        target.mkdir()
        result = self.run_check("windows-x64", script=script)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(json.loads(result.stdout)["unreadable"], [filename])

    def test_bad_lock_and_missing_directory_do_not_report_empty_success(self):
        script, lock, _, _, block = self.synthetic()
        for corrupted in ("", block * 2, block.replace("win32", "linux"),
                          block.replace("demo_bundle-", "../outside-"),
                          block.replace('sys_platform == "win32"', 'python_version == "3.12"')):
            lock.write_text(corrupted, encoding="utf-8")
            result = self.run_check("windows-x64", script=script)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
            self.assertIn("QA 锁文件", result.stderr)
        self.folder.rmdir()
        result = self.run_check("macos14-arm64")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("wheelhouse", result.stderr)


if __name__ == "__main__":
    unittest.main()
