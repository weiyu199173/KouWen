"""First-run profile diagnostics against the real CLI with isolated POSIX HOME."""
import json
import os
from pathlib import Path
import select
import signal
import stat
import subprocess
import sys
import tempfile
import unittest
from urllib.request import ProxyHandler, Request, build_opener


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(os.name == "posix", "tests require POSIX permission bits and symlinks")
class ProfileStartupTest(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="private-qa-home-")))
        self.default = self.home / ".xukong-blackhole"
        self.args = [sys.executable, "-B", "-m", "desktop.host", "--no-browser"]
        self.common = dict(cwd=ROOT, env={**os.environ, "HOME": str(self.home)}, text=True)

    def assert_policy_refusal(self, *extra):
        result = subprocess.run(self.args + list(extra), capture_output=True, timeout=4, **self.common)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertIn("桌宠未启动", result.stderr)
        self.assertIn("没有自动改动已有档案或权限", result.stderr)
        for secret in ("Traceback", str(self.home), self.default.name, "fixture-original"):
            self.assertNotIn(secret, result.stderr)

    def assert_clean_start(self, profile, *extra):
        p = subprocess.Popen(self.args + list(extra), stdout=subprocess.PIPE, stderr=subprocess.PIPE, **self.common)
        try:
            self.assertTrue(select.select([p.stdout], [], [], 4)[0], "launcher failed to produce loopback URL")
            origin, key = p.stdout.readline().strip().split("/#", 1)
            self.assertRegex(origin, r"^http://127\.0\.0\.1:\d+$")
            self.assertRegex(key,r"^[A-Za-z0-9_-]{43}$")
            local = build_opener(ProxyHandler({}))
            with local.open(Request(origin + "/api/state", headers={"X-Xukong-Key": key}), timeout=2) as rsp:
                state = json.load(rsp)
            self.assertEqual((state["phase"], state["taskId"], state["receipt"]), ("idle", None, None))
            self.assertEqual(stat.S_IMODE(profile.stat().st_mode), 0o700)
            self.assertEqual(stat.S_IMODE((profile / "state.sqlite3").stat().st_mode), 0o600)
        finally:
            if p.poll() is None:
                p.send_signal(signal.SIGINT)
            p.communicate(timeout=4)

    def test_fresh_default_home_creates_private_profile(self):
        self.assert_clean_start(self.default)

    def test_public_default_is_rejected_but_new_private_profile_starts(self):
        self.default.mkdir()
        self.default.chmod(0o755)  # Model an existing path, not the CLI's normal mkdir.
        self.assert_policy_refusal()
        self.assertEqual(stat.S_IMODE(self.default.stat().st_mode), 0o755)
        self.assertEqual(list(self.default.iterdir()), [])
        alternative = self.home / "different-private-profile"
        self.assert_clean_start(alternative, "--profile", str(alternative))
        self.assertEqual(list(self.default.iterdir()), [])

    def test_preexisting_shared_database_bytes_and_metadata_are_untouched(self):
        self.default.mkdir(mode=0o700)
        db = self.default / "state.sqlite3"
        db.write_bytes(b"fixture-original")
        db.chmod(0o644)
        self.assert_policy_refusal()
        self.assertEqual(db.read_bytes(), b"fixture-original")
        self.assertEqual(stat.S_IMODE(db.stat().st_mode), 0o644)
        self.assertEqual([x.name for x in self.default.iterdir()], [db.name])

    def test_profile_and_database_links_are_rejected_without_following(self):
        target = self.home / "private-target"
        target.mkdir(mode=0o700)
        self.default.symlink_to(target, target_is_directory=True)
        self.assert_policy_refusal()
        self.assertTrue(self.default.is_symlink())
        self.assertEqual(list(target.iterdir()), [])
        alternate = self.home / "other-profile"
        alternate.mkdir(mode=0o700)
        real_db = target / "fixture-original"
        real_db.write_bytes(b"unchanged")
        linked = alternate / "state.sqlite3"
        linked.symlink_to(real_db)
        self.assert_policy_refusal("--profile", str(alternate))
        self.assertTrue(linked.is_symlink())
        self.assertEqual(real_db.read_bytes(), b"unchanged")

    def test_unrelated_filesystem_failure_is_not_relabelled_as_privacy_refusal(self):
        self.default.write_bytes(b"fixture-original")
        result = subprocess.run(self.args, capture_output=True, timeout=4, **self.common)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("本机档案须存放", result.stderr)
        self.assertIn("FileExistsError", result.stderr)
        self.assertEqual(self.default.read_bytes(), b"fixture-original")


if __name__ == "__main__":
    unittest.main()
