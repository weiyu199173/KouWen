"""G13 version evidence from synthetic .py bytes; never run or import samples."""
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from desktop.assistant import xieyue_source as x


CASES = {
    "same.py": (b"def label(): pass\n", b"def label(): pass\n"),
    "comment.py": (b"def render(): pass\n# revised label A\n",
                   b"def render(): pass\n# revised label B\n"),
    "signature.py": (b"def units(value): pass\n", b"def units(value, locale): pass\n"),
    "duplicate.py": (b"def group(code): pass\ndef group(code, color): pass\n",
                     b"def group(code, color): pass\ndef group(code): pass\n"),
    "unparseable.py": (b"def sample(): pass\n", b"def :\n"),
}
GRAMMAR = (b'def ready(): pass\nmatch "fixture":\n    case "fixture": pass\n')


def write_pair(root):
    left, right = root / "v1", root / "v2"
    left.mkdir()
    right.mkdir()
    for path, (a, b) in CASES.items():
        (left / path).write_bytes(a)
        (right / path).write_bytes(b)
    return left, right


def grammar_report(root):
    path = root / "grammar"
    path.mkdir()
    (path / "example.py").write_bytes(GRAMMAR)
    original = x.ast.parse
    results = {}
    for version in (9, 10):
        def parse_with_grammar(*args, **kwargs):
            return original(*args, **kwargs, feature_version=(3, version))
        with patch.object(x.ast, "parse", side_effect=parse_with_grammar):
            report = x.reproduce(path, confirmed=True)
        snapshot = report["snapshot"]
        file, = snapshot["files"]
        results[str(version)] = dict(parse=file["parse"], file=file["sha256"],
                                     tree=snapshot["tree_sha256"],
                                     content=report.get("content_evidence"))
    return results


def run_matrix(root):
    left, right = write_pair(root)
    report = x.compare(left, right, confirmed=True)
    same = x.compare(left, left, confirmed=True)
    return {"versions": report, "same": same, "grammar_versions": grammar_report(root)}


@unittest.skipUnless(x._supported() and sys.version_info >= (3, 10),
                     "requires secure POSIX walk and match-syntax grammar fixture")
class ContentEvidenceTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def test_five_required_groups_and_exact_file_digests(self):
        result = run_matrix(self.root)
        report = result["versions"]
        same = result["same"]
        self.assertEqual(same["status"], "same_static_version")
        self.assertEqual(same["changed"], [])
        self.assertEqual(same["content_evidence"]["before"], same["content_evidence"]["after"])
        self.assertEqual(report["status"], "static_version_difference")
        self.assertFalse(report["runtime_verified"])
        self.assertEqual(report["repetitions_per_version"], 2)
        self.assertEqual(report["added"], [])
        self.assertEqual(report["removed"], [])
        self.assertNotEqual(report["content_evidence"]["before"], report["content_evidence"]["after"])
        changed = {row["path"]: row for row in report["changed"]}
        self.assertEqual(set(changed), set(CASES) - {"same.py"})
        for path, change in changed.items():
            with self.subTest(path=path):
                a, b = CASES[path]
                self.assertEqual(change["before_sha256"], hashlib.sha256(a).hexdigest())
                self.assertEqual(change["after_sha256"], hashlib.sha256(b).hexdigest())
        self.assertTrue(changed["comment.py"]["static_interfaces_comparable"])
        self.assertEqual(changed["comment.py"]["added_call_shapes"], [])
        self.assertTrue(changed["signature.py"]["static_interfaces_comparable"])
        self.assertEqual(changed["signature.py"]["added_call_shapes"],
                         [("function:units", (("positional_or_keyword", "value"),
                                              ("positional_or_keyword", "locale")))])
        self.assertEqual(changed["duplicate.py"]["after_parse"], "ambiguous_public_definitions")
        self.assertEqual(changed["unparseable.py"]["after_parse"], "unparsed")
        for case in ("duplicate.py", "unparseable.py"):
            self.assertFalse(changed[case]["static_interfaces_comparable"])
            self.assertIsNone(changed[case]["removed_public_symbols"])
            self.assertIsNone(changed[case]["removed_call_shapes"])

    def test_version_fingerprint_not_dependent_on_grammar_result(self):
        report = grammar_report(self.root)
        a, b = report["9"], report["10"]
        self.assertEqual((a["parse"], b["parse"]), ("unparsed", "parsed"))
        self.assertEqual(a["file"], b["file"])
        self.assertNotEqual(a["tree"], b["tree"])  # existing evidence changes
        self.assertEqual(a["content"], b["content"])
        self.assertEqual(a["content"], {
            "format": "xieyue-source-content-v1",
            "tree": "11812d07a9a172c014132e4872b75095d7d1cf2179d87a0f78d1402815875a7e",
        })

    def test_content_digest_tracks_paths_but_not_root_or_non_source(self):
        left, right = self.root / "left", self.root / "right"
        left.mkdir()
        right.mkdir()
        data = b"def tile(): pass\n"
        (left / "plain.py").write_bytes(data)
        (right / "plain.py").write_bytes(data)
        (right / "notes.txt").write_text("ignored")
        (left / ".hidden.py").write_bytes(b"not scanned")
        same = x.compare(left, right, confirmed=True)
        self.assertEqual(same["content_evidence"]["before"], same["content_evidence"]["after"])
        (right / "plain.py").rename(right / "moved.py")
        moved = x.compare(left, right, confirmed=True)
        self.assertNotEqual(moved["content_evidence"]["before"], moved["content_evidence"]["after"])
        self.assertEqual(moved["added"], ["moved.py"])
        self.assertEqual(moved["removed"], ["plain.py"])

    def test_fingerprint_of_exact_bytes_is_pinned_without_absolutepaths(self):
        left, right = write_pair(self.root)
        result = x.compare(left, right, confirmed=True)
        self.assertEqual(result["content_evidence"], {
            "format": "xieyue-source-content-v1",
            "before": "f023a2281dae88c6334730eb0276241ea8a56c01c2a79a96b4cc7bc304f7f1c0",
            "after": "49d934b79f7f64152db3b6975a3bbb387f8ea8673f2e81fd8f97a3d3a4dcaf9f",
        })
        self.assertNotIn(str(self.root), json.dumps(result))

    def test_no_additional_source_reads_and_refusal_stays_before_io(self):
        left, right = write_pair(self.root)
        original = x._regular_bytes
        with patch.object(x, "_regular_bytes", wraps=original) as reads:
            x.compare(left, right, confirmed=True)
            self.assertEqual(reads.call_count, len(CASES) * 4)
        with patch.object(x, "_regular_bytes", side_effect=AssertionError("read source")):
            with self.assertRaisesRegex(x.AnalysisError, "source_access_not_confirmed"):
                x.compare(left, right)


if __name__ == "__main__":
    if sys.argv[1:] == ["--matrix"]:
        with TemporaryDirectory() as temp:
            print(json.dumps(run_matrix(Path(temp).resolve()), ensure_ascii=True, indent=2))
    else:
        unittest.main()
