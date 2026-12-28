"""Offline static candidate checks; no Actions, devices, or network."""
from pathlib import Path
import unittest
from computer_engine.ci.verify_workflow import verify
from computer_engine.ci.glibc_check import required_glibc

ROOT=Path(__file__).resolve().parents[1]
NAME=".github/workflows/computer-engine-ci.yml"

class WorkflowPolicy(unittest.TestCase):
    def setUp(self):
        candidates=[ROOT/NAME,ROOT.parent.parent/NAME]
        self.source=next(p for p in candidates if p.is_file()).read_text(encoding="utf-8")
    def test_candidate(self):
        verify(self.source)
    def test_ref_mismatch(self):
        with self.assertRaises(ValueError):verify(self.source.replace("9c899c04a16f013cac4e5ec325580dcf4c4253e4","main"))
    def test_unpinned_action(self):
        with self.assertRaises(ValueError):verify(self.source.replace("3d3c42e5aac5ba805825da76410c181273ba90b1","v7"))
    def test_publication(self):
        with self.assertRaises(ValueError):verify(self.source.replace("echo '### Software", "git push\n          echo '### Software"))
    def test_no_unrestricted_trigger(self):
        for source in (self.source.replace("dev/computer-engine-rewrite-20261228","main"),self.source.replace("dev/stage9-windows-hosted-review","dev/**"),self.source.replace('paths: [".github/workflows/computer-engine-ci.yml"]','paths: ["**"]'),self.source.replace("  workflow_dispatch:","  pull_request:\n  workflow_dispatch:")):
            with self.assertRaises(ValueError):verify(source)
    def test_platform_selection_does_not_repeat_other_runners(self):
        for bad in (
            self.source.replace("github.event_name == 'push'","github.event_name == 'schedule'"),
            self.source.replace("options: [all, ubuntu-24.04, windows-2025, macos-15]",
                                "options: [all, ubuntu-24.04, windows-2025, macos-15, self-hosted]"),
            self.source.replace("fromJSON((github.event_name == 'push'", "fromJSON((github.event_name == 'pull_request'"),
        ):
            with self.assertRaises(ValueError):verify(bad)
    def test_glibc_actual_requirements(self):
        self.assertEqual(required_glibc("Version needs section '.gnu.version_r'\n Name: GLIBC_2.2.5\n Name: GLIBC_2.39"), (2,39))
    def test_glibc_packed_relocations_require_236(self):
        self.assertEqual(required_glibc("Version needs section x\n Name: GLIBC_2.34\n Name: GLIBC_ABI_DT_RELR"),(2,36))
    def test_glibc_rejects_invalid_or_too_new(self):
        for bad in ("Version needs section x\n Name: GLIBC_2.40","Version needs section x\n Name: GLIBC_PRIVATE","Version needs section x\n Name: GLIBC_ABI_UNKNOWN","Version needs section x\n Name: GLIBC_2.39.1","unrelated","Version needs section x"):
            with self.assertRaises(ValueError):required_glibc(bad)
    def test_no_actual_desktop(self):
        with self.assertRaises(ValueError):verify(self.source.replace("test --locked","test --locked --live",1))

    def test_windows_entry_is_bounded_and_not_removed(self):
        for bad in (
            self.source.replace("--lib --bin kouwen-native-owner-windows","--lib"),
            self.source.replace("python -m computer_engine.ci.windows_owner_entry","echo"),
            self.source.replace("python -m unittest discover -s tests -p 'test_system_voice_modules.py' -v","echo missing-ssip-regression"),
            self.source.replace("if: runner.os == 'Windows'", "if: always()"),
            self.source.replace("echo '### Software", "KOUWEN_WINDOWS_E2E_CLIPBOARD=1 echo '### Software"),
        ):
            with self.assertRaises(ValueError):verify(bad)
