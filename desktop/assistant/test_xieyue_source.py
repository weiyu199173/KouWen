import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from desktop.assistant import xieyue_source as x


@unittest.skipUnless(x._supported(), "secure descriptor walk unavailable")
class SourceTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()

    def put(self, path, data):
        out = self.root / path
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(data, encoding="utf-8")
        return out

    def test_refuses_without_confirmation_before_opening(self):
        with patch.object(x, "_directory", side_effect=AssertionError("opened")):
            with self.assertRaisesRegex(x.AnalysisError, "source_access_not_confirmed"):
                x.snapshot(self.root)

    def test_static_inventory_never_executes_or_copies_source_body(self):
        self.put("one.py", 'raise RuntimeError("fixture-only-secret")\ndef public(): pass\ndef _hidden(): pass\nclass Demo: pass')
        self.put("broken.py", "def :")
        self.put(".env", "fixture-only-secret")
        self.put(".cache/hidden.py", "def ignored(): pass")
        report = x.reproduce(self.root, confirmed=True)
        self.assertEqual(report["runs"], 2)
        files = {item["path"]: item for item in report["snapshot"]["files"]}
        self.assertEqual(set(files), {"one.py", "broken.py"})
        self.assertEqual(files["one.py"]["public_symbols"], ("class:Demo", "function:public"))
        self.assertEqual(files["broken.py"]["parse"], "unparsed")
        self.assertNotIn("fixture-only-secret", json.dumps(report))

    def test_identical_trees_report_no_static_change(self):
        for side in ("old", "new"):
            self.put(side + "/demo.py", "def same(): pass")
        result = x.compare(self.root / "old", self.root / "new", confirmed=True)
        self.assertEqual(result["status"], "same_static_version")
        self.assertEqual(result["before"], result["after"])
        self.assertFalse(result["runtime_verified"])

    def test_compare_is_static_not_runtime_or_licence_claim(self):
        self.put("old/demo.py", "def old(): pass")
        self.put("old/gone.py", "pass")
        self.put("new/demo.py", "def new(): pass")
        self.put("new/add.py", "pass")
        result = x.compare(self.root / "old", self.root / "new", confirmed=True)
        self.assertEqual(result["added"], ["add.py"])
        self.assertEqual(result["removed"], ["gone.py"])
        self.assertEqual(result["changed"][0]["added_public_symbols"], ["function:new"])
        self.assertEqual(result["changed"][0]["removed_public_symbols"], ["function:old"])
        self.assertFalse(result["runtime_verified"])
        self.assertEqual(result["repetitions_per_version"], 2)

    def test_parameter_shapes_do_not_contain_defaults_annotations_or_comments(self):
        self.put("old/shape.py", "def run(x: Hidden = 'private-value', /, *, y=1): pass")
        self.put("new/shape.py", "def run(x: Other = 'other-secret', /, *, z=2): pass")
        self.put("old/comment.py", "def foo(x): pass\n# comment one")
        self.put("new/comment.py", "def foo(x): pass\n# comment two")
        self.put("old/unknown.py", "def former(): pass")
        self.put("new/unknown.py", "def :")
        report = x.compare(self.root / "old", self.root / "new", confirmed=True)
        files = {row["path"]: row for row in report["changed"]}
        self.assertEqual(files["shape.py"]["added_call_shapes"],
                         [("function:run", (("positional_only", "x"), ("keyword_only", "z")))])
        self.assertEqual(files["shape.py"]["removed_call_shapes"][0][1][-1], ("keyword_only", "y"))
        self.assertEqual(files["comment.py"]["added_call_shapes"], [])
        self.assertEqual(files["comment.py"]["removed_call_shapes"], [])
        self.assertFalse(files["unknown.py"]["static_interfaces_comparable"])
        self.assertIsNone(files["unknown.py"]["removed_public_symbols"])
        safe = json.dumps(report)
        self.assertNotIn("private-value", safe)
        self.assertNotIn("Other", safe)

    def test_reordered_public_definitions_keep_file_evidence_but_are_not_comparable(self):
        one = "def label(value): pass\n"
        two = "def label(value, unit): pass\n"
        self.put("old/demo.py", two + one)
        self.put("new/demo.py", one + two)
        report = x.compare(self.root / "old", self.root / "new", confirmed=True)
        self.assertFalse(report["runtime_verified"])
        self.assertEqual(report["repetitions_per_version"], 2)
        change, = report["changed"]
        self.assertEqual(change["path"], "demo.py")
        self.assertNotEqual(change["before_sha256"], change["after_sha256"])
        self.assertFalse(change["static_interfaces_comparable"])
        self.assertEqual(change["before_parse"], "ambiguous_public_definitions")
        self.assertEqual(change["after_parse"], "ambiguous_public_definitions")
        for key in ("added_public_symbols", "removed_public_symbols", "added_call_shapes", "removed_call_shapes"):
            self.assertIsNone(change[key])
        evidence, = x.snapshot(self.root / "new", confirmed=True).files
        self.assertEqual(evidence.public_symbols, ("function:label",))
        self.assertEqual(evidence.public_call_shapes, ())

    def test_repeated_public_names_include_classes_and_mixed_declaration_kinds(self):
        cases = (
            ("classes", "class Gauge: pass\n", "class Gauge: pass\nclass Gauge: pass\n"),
            ("mixed", "class Gauge: pass\n", "class Gauge: pass\ndef Gauge(): pass\n"),
            ("async", "def gauge(): pass\n", "def gauge(): pass\nasync def gauge(): pass\n"),
        )
        for name, unique, repeated in cases:
            self.put(f"unique/{name}.py", unique)
            self.put(f"repeated/{name}.py", repeated)
        for before, after in (("unique", "repeated"), ("repeated", "unique")):
            report = x.compare(self.root / before, self.root / after, confirmed=True)
            self.assertEqual(len(report["changed"]), len(cases))
            for change in report["changed"]:
                with self.subTest(before=before, path=change["path"]):
                    self.assertFalse(change["static_interfaces_comparable"])
                    state_field = "after_parse" if after == "repeated" else "before_parse"
                    self.assertEqual(change[state_field], "ambiguous_public_definitions")
                    self.assertIsNone(change["added_call_shapes"])
                    self.assertIsNone(change["removed_call_shapes"])

    def test_private_and_nested_names_do_not_make_public_top_level_diff_ambiguous(self):
        other_names = (
            "def _local(): pass\n"
            "def _local(value): pass\n"
            "class Category:\n"
            "    def label(self, detail): pass\n"
            "def parent():\n"
            "    def label(): pass\n"
        )
        self.put("old/demo.py", other_names + "def label(value): pass\n")
        self.put("new/demo.py", other_names + "def label(value, unit): pass\n")
        report = x.compare(self.root / "old", self.root / "new", confirmed=True)
        change, = report["changed"]
        self.assertTrue(change["static_interfaces_comparable"])
        self.assertEqual(change["before_parse"], "parsed")
        self.assertEqual(change["after_parse"], "parsed")
        self.assertEqual(change["removed_call_shapes"], [("function:label", (("positional_or_keyword", "value"),))])
        self.assertEqual(change["added_call_shapes"], [
            ("function:label", (("positional_or_keyword", "value"), ("positional_or_keyword", "unit"))),
        ])

    def test_new_content_between_passes_not_verified(self):
        out = self.put("demo.py", "def first(): pass")
        walk = x._snapshot_opened
        def race(*args, **kwargs):
            result = walk(*args, **kwargs)
            out.write_text("def second(): pass", encoding="utf-8")
            return result
        with patch.object(x, "_snapshot_opened", side_effect=race):
            with self.assertRaisesRegex(x.AnalysisError, "source_snapshot_not_reproducible"):
                x.reproduce(self.root, confirmed=True)

    def test_rejects_symlink_contents_and_via_root(self):
        src = self.put("safe/public.py", "def allowed(): pass")
        (self.root / "alias").symlink_to(src.parent, target_is_directory=True)
        with self.assertRaisesRegex(x.AnalysisError, "source_unreadable_or_unsafe"):
            x.snapshot(self.root / "alias", confirmed=True)
        (src.parent / "edge.py").symlink_to(src)
        with self.assertRaisesRegex(x.AnalysisError, "symlink_not_allowed"):
            x.snapshot(src.parent, confirmed=True)

    def test_budget_stops_instead_of_reporting_partial_verification(self):
        self.put("heavy.py", "x" * 20)
        with patch.object(x, "MAX_FILE", 10):
            with self.assertRaisesRegex(x.AnalysisError, "source_file_budget"):
                x.reproduce(self.root, confirmed=True)

    def test_cli_explicit_compare_and_report(self):
        self.put("before/a.py", "def foo(): pass")
        self.put("after/a.py", "def bar(): pass")
        cmd = [sys.executable, "-m", "desktop.assistant.xieyue_source"]
        args = ["compare", str(self.root / "before"), str(self.root / "after")]
        rejected = subprocess.run(cmd + args, capture_output=True, text=True, check=False)
        self.assertEqual(rejected.returncode, 2)
        self.assertEqual(json.loads(rejected.stdout)["reason"], "source_access_not_confirmed")
        result = subprocess.run(cmd + ["--confirm-source-access"] + args, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout)["changed"][0]["path"], "a.py")


class PlatformTests(unittest.TestCase):
    def test_unsupported_platform_has_no_fallback(self):
        with patch.object(x, "_supported", return_value=False):
            with self.assertRaisesRegex(x.AnalysisError, "secure_walk_unsupported"):
                x.snapshot("/unused/source", confirmed=True)


if __name__ == "__main__":
    unittest.main()
