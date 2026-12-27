"""Offline static candidate checks; no Actions, devices, or network."""
from pathlib import Path
import unittest
from computer_engine.ci.verify_workflow import verify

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
    def test_no_automatic_trigger(self):
        with self.assertRaises(ValueError):verify(self.source.replace("  workflow_dispatch:","  push:\n  workflow_dispatch:"))
    def test_no_actual_desktop(self):
        with self.assertRaises(ValueError):verify(self.source.replace("test --locked","test --locked --live",1))
