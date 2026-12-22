"""Machine-readable G13 contrast using only Python bytes created by this fixture."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from . import xieyue_source as x


# If any sample were imported or executed, it would error. The marker must not
# occur in static receipts. The fixture invokes only the first-party scanner.
PREFIX = b'raise RuntimeError("g13-never-run-or-export-sample-text")\n'
ORIGINAL = b"def measure(value):\n    return value + 1\n"
CASES = {
    "comment-only": ("panel.py", "panel.py", ORIGINAL + b"# first wording\n", ORIGINAL + b"# revised wording\n"),
    "different-path-same-bytes": ("draft/panel.py", "review/panel.py", ORIGINAL, ORIGINAL),
    "public-call-shape": ("panel.py", "panel.py", ORIGINAL,
                          b"def measure(value, *, units):\n    return value + 1\n"),
    "same-shape-body-change": ("panel.py", "panel.py", ORIGINAL,
                               b"def measure(value):\n    return value + 2\n"),
}


def _write(root, name, payload):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(PREFIX + payload)
    return hashlib.sha256(PREFIX + payload).hexdigest()


def _matched_bytes(before, after, old_rows, new_rows):
    linked = []
    for old in before:
        sha = old_rows[old]["sha256"]
        left = [p for p in before if old_rows[p]["sha256"] == sha]
        right = [p for p in after if new_rows[p]["sha256"] == sha]
        if len(left) == len(right) == 1:
            # Byte equality between two path entries is NOT a rename or runtime claim.
            linked.append({"before": left[0], "after": right[0], "sha256": sha})
    return linked


def _project(report, before, after):
    for label, receipt in (("before", before), ("after", after)):
        if (report[label] != receipt["snapshot"]["tree_sha256"]
                or report["content_evidence"]["format"] != receipt["content_evidence"]["format"]
                or report["content_evidence"][label] != receipt["content_evidence"]["tree"]):
            raise AssertionError("static comparison does not match version evidence")
    if report["runtime_verified"] is not False:
        raise AssertionError("static scanner did not maintain runtime boundary")
    old_rows, new_rows = ({row["path"]: row for row in side["snapshot"]["files"]}
                          for side in (before, after))
    shapes = ["added_public_symbols", "removed_public_symbols", "added_call_shapes", "removed_call_shapes"]
    paths_added, paths_removed = report["added"], report["removed"]
    if paths_added or paths_removed:
        # Compare never aligns interfaces between two different relative paths.
        static = "path-set-changed_no_cross_path_interface_comparison"
    elif any(not row["static_interfaces_comparable"] for row in report["changed"]):
        static = "not_comparable"
    elif any(row[key] for row in report["changed"] for key in shapes):
        static = "observed_public_interface_difference"
    else:
        static = "no_observed_public_interface_difference"
    return {
        "path": {"added": paths_added, "removed": paths_removed,
                 "unique_same_byte_pairs": _matched_bytes(paths_removed, paths_added, old_rows, new_rows)},
        "bytes": {"fingerprint": report["content_evidence"],
                  "shared_paths_changed": [{k: row[k] for k in ("path", "before_sha256", "after_sha256")}
                                           for row in report["changed"]]},
        "static_public_interface": {"status": static,
            "shared_path_diff": [{"path": row["path"], **{k: row[k] for k in shapes}}
                                 for row in report["changed"]]},
        "runtime": {"status": "runtime_unverified", "observation_count": 0},
    }


def evidence(root):
    matrix = {}
    for name, (old, new, a, b) in CASES.items():
        left, right = root / name / "before", root / name / "after"
        sha_left, sha_right = _write(left, old, a), _write(right, new, b)
        args = [sys.executable, "-m", "desktop.assistant.xieyue_source",
                "--confirm-source-access", "compare", str(left), str(right)]
        result = subprocess.run(args, check=True, capture_output=True, encoding="utf-8", timeout=15)
        comparison = json.loads(result.stdout)
        if "g13-never-run-or-export-sample-text" in result.stdout + result.stderr:
            raise AssertionError("sample source escaped the static scanner")
        before, after = (x.reproduce(side, confirmed=True) for side in (left, right))
        if (before["snapshot"]["files"][0]["sha256"], after["snapshot"]["files"][0]["sha256"]) != (
                sha_left, sha_right):
            raise AssertionError("raw-byte evidence does not match the two synthetic source files")
        matrix[name] = _project(comparison, before, after)
    return matrix


@unittest.skipUnless(x._supported(), "secure descriptor walk unavailable")
class RuntimeBoundaryMatrix(unittest.TestCase):
    def test_four_projections_keep_static_and_runtime_evidence_separate(self):
        with TemporaryDirectory() as tmp:
            matrix = evidence(Path(tmp).resolve())
        for result in matrix.values():
            self.assertEqual(result["runtime"], {"status": "runtime_unverified", "observation_count": 0})
        self.assertEqual(matrix["comment-only"]["static_public_interface"],
                         matrix["same-shape-body-change"]["static_public_interface"])
        same_shape = matrix["same-shape-body-change"]
        self.assertEqual(same_shape["static_public_interface"]["status"],
                         "no_observed_public_interface_difference")
        changed, = same_shape["bytes"]["shared_paths_changed"]
        self.assertNotEqual(changed["before_sha256"], changed["after_sha256"])
        affected = matrix["different-path-same-bytes"]
        self.assertEqual(affected["static_public_interface"]["status"],
                         "path-set-changed_no_cross_path_interface_comparison")
        path = affected["path"]
        self.assertEqual((path["removed"], path["added"]), (["draft/panel.py"], ["review/panel.py"]))
        pair, = path["unique_same_byte_pairs"]
        self.assertEqual((pair["before"], pair["after"]), ("draft/panel.py", "review/panel.py"))
        self.assertEqual(matrix["public-call-shape"]["static_public_interface"]["status"],
                         "observed_public_interface_difference")


if __name__ == "__main__":
    if sys.argv[1:] == ["--evidence"]:
        with TemporaryDirectory() as tmp:
            print(json.dumps(evidence(Path(tmp).resolve()), indent=2, ensure_ascii=False))
    else:
        unittest.main()
