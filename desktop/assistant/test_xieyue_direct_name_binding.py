"""Only parser input on owned temporary folders; the source samples never run."""
import ast
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from desktop.assistant import xieyue_source as scanner


OLD = "def measure(value): pass\n"
NEW = "def measure(value, *, units): pass\n"
BODY_ONLY = "source_fixture_not_for_display_361"
AMBIGUOUS = "ambiguous_public_definitions"
CHANGE_FIELDS = ("added_public_symbols", "removed_public_symbols", "added_call_shapes", "removed_call_shapes")


@unittest.skipUnless(scanner._supported(), "secure local source walk is unavailable")
class DirectNameBinding(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def write(self, version, filename, source):
        dest = self.root / version / filename
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(source, encoding="utf-8")
        return dest

    def compare(self, before="before", after="after"):
        return scanner.compare(self.root/before, self.root/after, confirmed=True)

    def test_direct_writes_or_delete_do_not_pass_as_unique_interfaces(self):
        changes = {
            "assignment": ("", f"measure = {BODY_ONLY!r}\n"),
            "binding_before_definition": (f"measure = {BODY_ONLY!r}\n", ""),
            "chained": ("", "other = measure = None\n"),
            "unpacked": ("", "(unrelated, [*middle, measure]) = (1, [2])\n"),
            "annotated_value": ("", "measure: TestAnnotation = None\n"),
            "augmented": ("", "measure += 1\n"),
            "import_alias": ("", "import fictional_provider_not_installed as measure\n"),
            "import_head": ("", "import measure.fictional_submodule_not_installed\n"),
            "from_name": ("", "from fictional_provider_not_installed import measure\n"),
            "from_alias": ("", "from fictional_provider_not_installed import item as measure\n"),
            "deleted": ("", "del (unrelated, measure)\n"),
        }
        if hasattr(ast, "TypeAlias"):
            changes["type_alias"] = ("", "type measure = int\n")
        for case, (head, tail) in changes.items():
            self.write("before", f"{case}.py", OLD)
            self.write("after", f"{case}.py", head+NEW+tail)
        for before,after in (("before","after"), ("after","before")):
            report = self.compare(before, after)
            self.assertEqual(report["status"], "static_version_difference")
            self.assertFalse(report["runtime_verified"])
            self.assertEqual(report["repetitions_per_version"], 2)
            self.assertNotEqual(report["content_evidence"]["before"], report["content_evidence"]["after"])
            self.assertEqual(len(report["changed"]),len(changes))
            self.assertNotIn(BODY_ONLY, json.dumps(report))
            self.assertNotIn("fictional_provider_not_installed", json.dumps(report))
            for row in report["changed"]:
                with self.subTest(order=before, file=row["path"]):
                    self.assertEqual(row["before_parse"], AMBIGUOUS if before=="after" else "parsed")
                    self.assertEqual(row["after_parse"], AMBIGUOUS if after=="after" else "parsed")
                    self.assertFalse(row["static_interfaces_comparable"])
                    self.assertTrue(all(row[key] is None for key in CHANGE_FIELDS))

    def test_nested_or_nonbinding_targets_do_not_mask_definite_declaration_shape_changes(self):
        variants = {
            "annotation_only": "measure: TestAnnotation\n",
            "attribute_write": "fixture.measure = None\ndel fixture.measure\n",
            "subscript_write": "local_entries['measure'] = None\n",
            "different_import_binding": "import fixture.measure\nfrom another import measure as clearly_other\n",
            "nested_function_body": "def local_tool():\n    measure = None\n",
            "nested_class_body": "class LocalHolder:\n    measure = None\n",
            "different_name": "other = measure\n",
        }
        for case, extra in variants.items():
            self.write("before", f"{case}.py", OLD+extra)
            self.write("after", f"{case}.py", NEW+extra)
        report = self.compare()
        self.assertFalse(report["runtime_verified"])
        for row in report["changed"]:
            with self.subTest(file=row["path"]):
                self.assertTrue(row["static_interfaces_comparable"])
                self.assertEqual(row["before_parse"],"parsed")
                self.assertEqual(row["after_parse"],"parsed")
                self.assertEqual(len(row["added_call_shapes"]), 1)
                self.assertEqual(row["added_call_shapes"][0][0],"function:measure")
                self.assertEqual(row["added_call_shapes"][0][1][-1],("keyword_only","units"))

    def test_cli_keeps_only_static_evidence_without_running_or_importing_source(self):
        # None of these deliberately harmless marker-bearing source files is run.
        marker = f"raise AssertionError({BODY_ONLY!r})\n"
        self.write("before", "atlas.py", marker + OLD)
        self.write("after", "atlas.py", marker + NEW + "measure = None\n")
        command = [sys.executable, "-B", "-m", "desktop.assistant.xieyue_source", "--confirm-source-access"]
        verified = subprocess.run(command + ["verify", str(self.root/"after")], check=True,
                                  capture_output=True, text=True, timeout=8)
        verified_report = json.loads(verified.stdout)
        row,=verified_report["snapshot"]["files"]
        self.assertEqual(row["path"],"atlas.py")
        self.assertEqual(row["public_symbols"],["function:measure"])
        self.assertEqual(row["public_call_shapes"],[])
        self.assertEqual(row["parse"],AMBIGUOUS)
        compared = subprocess.run(command + ["compare", str(self.root/"before"), str(self.root/"after")],
                                  check=True, capture_output=True, text=True, timeout=8)
        compared_report = json.loads(compared.stdout)
        self.assertFalse(compared_report["runtime_verified"])
        change, = compared_report["changed"]
        self.assertEqual(change["after_parse"], AMBIGUOUS)
        self.assertFalse(change["static_interfaces_comparable"])
        self.assertTrue(all(change[key] is None for key in CHANGE_FIELDS))
        for outcome in (verified,compared):
            self.assertEqual(outcome.stderr,"")
            self.assertNotIn(BODY_ONLY,outcome.stdout)
            self.assertNotIn(str(self.root),outcome.stdout)
