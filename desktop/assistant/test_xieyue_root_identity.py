"""Exact selected-source identity over two independently authorized Python fixtures."""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from desktop.assistant import xieyue_source as x


# Static Python only. Even the real CLI must never evaluate this fixture.
BODY = ('raise RuntimeError("fixture-only-body-sentinel")\n'
        'def compare_item(value="fixture-only-default-sentinel"):\n'
        '    return value\n')


@unittest.skipUnless(x._supported(), "secure descriptor walk unavailable")
class SourceRootIdentity(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def version(self, label, body=BODY):
        target = self.root / label
        target.mkdir()
        (target / "module.py").write_text(body, encoding="utf-8")
        return target

    def test_same_bytes_do_not_extend_the_original_directory_observation(self):
        selected = self.version("selected")
        second_owned_copy = self.version("alternate")
        initial = selected.stat().st_ino
        opened = []
        real = x._regular_bytes

        def review(which_dir, name):
            data = real(which_dir, name)
            opened.append(os.fstat(which_dir).st_ino)
            if len(opened) == 1:
                selected.rename(self.root / "parked")
                second_owned_copy.rename(selected)
            return data

        with patch.object(x, "_regular_bytes", side_effect=review):
            with self.assertRaisesRegex(x.AnalysisError, "^source_directory_identity_changed$"):
                x.reproduce(selected, confirmed=True)
        self.assertEqual(opened, [initial])

    def test_compare_pins_both_versions_before_scanning_and_checks_before_report(self):
        left = self.version("version-one")
        right = self.version("version-two")
        first_id = left.stat().st_ino
        opened = []
        real = x._regular_bytes

        def review(which_dir, name):
            data = real(which_dir, name)
            opened.append(os.fstat(which_dir).st_ino)
            if len(opened) == 1:
                parked = self.root / "parked"
                right.rename(parked)
                left.rename(right)
                parked.rename(left)
            return data

        with patch.object(x, "_regular_bytes", side_effect=review):
            with self.assertRaisesRegex(x.AnalysisError, "^source_directory_identity_changed$"):
                x.compare(left, right, confirmed=True)
        self.assertEqual(opened, [first_id])

    def test_comparison_without_literal_confirmation_does_not_open_either_selection(self):
        left = self.version("one")
        right = self.version("two")
        for confirmation in (False, None, 1, "yes"):
            with self.subTest(confirmation=confirmation), patch.object(
                    x, "_directory", side_effect=AssertionError("opened before explicit consent")):
                for entry, args in ((x.snapshot, (left,)), (x.reproduce, (left,)), (x.compare, (left, right))):
                    with self.assertRaisesRegex(x.AnalysisError, "^source_access_not_confirmed$"):
                        entry(*args, confirmed=confirmation)

    def test_cli_discards_whole_report_when_first_selection_is_lost_while_reading_second(self):
        left = self.version("left-owned")
        right = self.version("right-owned")
        first_id, second_id = left.stat().st_ino, right.stat().st_ino
        opened = []
        real = x._regular_bytes

        def review(which_dir, name):
            data = real(which_dir, name)
            held_identity = os.fstat(which_dir).st_ino
            opened.append(held_identity)
            if len(opened) == 3:
                self.assertEqual(held_identity, second_id)
                left.rename(self.root / "parked")
            return data

        stdout = StringIO()
        with patch.object(x, "_regular_bytes", side_effect=review), patch.object(
                sys, "argv", ["xieyue", "--confirm-source-access", "compare", str(left), str(right)]
        ), redirect_stdout(stdout):
            result = x.main()
        self.assertEqual(result, 2)
        self.assertEqual(json.loads(stdout.getvalue()),
                         {"status": "not_verified", "reason": "source_directory_identity_changed"})
        self.assertEqual(opened, [first_id, first_id, second_id, second_id])

    def test_unavailable_directory_identity_never_reads_selected_source(self):
        left = self.version("one")
        right = self.version("two")
        current_stat = x.os.fstat

        def no_identity(fd):
            actual = current_stat(fd)
            return SimpleNamespace(st_mode=actual.st_mode, st_ino=0)

        with patch.object(x.os, "fstat", side_effect=no_identity), patch.object(
                x, "_regular_bytes", side_effect=AssertionError("no selected source may be read")):
            with self.assertRaisesRegex(x.AnalysisError, "^source_directory_identity_unavailable$"):
                x.compare(left, right, confirmed=True)

    def test_stable_cli_comparison_has_no_source_body_or_directory_identity(self):
        left = self.version("left-owned")
        right = self.version("right-owned")
        cmd = [sys.executable, "-B", "-m", "desktop.assistant.xieyue_source",
               "--confirm-source-access", "compare", str(left), str(right)]
        p = subprocess.run(cmd, text=True, capture_output=True, timeout=5, check=True)
        self.assertFalse(p.stderr)
        self.assertNotIn("fixture-only-", p.stdout)
        self.assertNotIn(str(self.root), p.stdout)
        self.assertNotIn("st_ino", p.stdout)
        result = json.loads(p.stdout)
        self.assertEqual(result["status"], "same_static_version")
        self.assertEqual(result["changed"], [])
        self.assertFalse(result["runtime_verified"])
