"""Offline G13 fixture: relate a separate report to one exact version, never run samples."""
from dataclasses import dataclass, replace
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import unittest

from . import xieyue_source as scanner

NOW = 200
MAX_AGE = 60
REQUIRED = frozenset({"linux-cpython312-import-smoke", "linux-cpython312-roundtrip"})
REV = "a" * 40  # Synthetic immutable version identifiers, not actual Git commits.
OTHER = "b" * 40
SOURCE = b'raise RuntimeError("g13-fixture-do-not-import")\ndef size():\n    return 2\n'


@dataclass(frozen=True)
class Selection:
    project: str
    revision: str
    scanned_tree: str
    suite: str


@dataclass(frozen=True)
class Report:
    selection: Selection
    observed_at: int
    checks: tuple[tuple[str, str], ...]


def correlate(selection, report, *, admitted, now):
    """Admitted means independent origin was reviewed; the report cannot set it."""
    def status(label, passed=0, failed=0):
        return {"report_link": label, "passed": passed, "failed": failed,
                "runtime_compatibility": "unverified"}

    if report is None:
        return status("missing")
    if admitted is not True:
        return status("origin_unverified")
    if type(report) is not Report or type(report.selection) is not Selection:
        return status("unsupported_shape")
    for item in (selection, report.selection):
        if (type(item.revision) is not str or not re.fullmatch(r"[0-9a-f]{40}", item.revision)
                or type(item.scanned_tree) is not str or not re.fullmatch(r"[0-9a-f]{64}", item.scanned_tree)):
            return status("unsupported_shape")
    if selection.project != report.selection.project:
        return status("different_project")
    if selection.revision != report.selection.revision:
        return status("different_revision")
    if selection.scanned_tree != report.selection.scanned_tree:
        return status("different_scanned_tree")
    if selection.suite != report.selection.suite:
        return status("different_suite")
    if type(now) is not int or type(report.observed_at) is not int or report.observed_at > now:
        return status("time_unverified")
    if now - report.observed_at >= MAX_AGE:
        return status("expired")
    if type(report.checks) is not tuple:
        return status("unsupported_shape")
    results = {}
    for check in report.checks:
        if (type(check) is not tuple or len(check) != 2 or type(check[0]) is not str
                or check[0] in results or type(check[1]) is not str
                or check[1] not in ("pass", "fail", "skip")):
            return status("unsupported_shape")
        results[check[0]] = check[1]
    if set(results) != REQUIRED or "skip" in results.values():
        return status("coverage_incomplete")
    failed = sum(value == "fail" for value in results.values())
    return status("matching_report", len(results) - failed, failed)


def matrix(root):
    old, new = root / "old", root / "new"
    old.mkdir()
    new.mkdir()
    (old / "panel.py").write_bytes(SOURCE)
    (new / "renamed.py").write_bytes(SOURCE)
    static = scanner.compare(old, new, confirmed=True)
    content = static["content_evidence"]
    select = Selection("fixture-project", REV, content["before"], "fixture-regression-v1")
    renamed = replace(select, revision=OTHER, scanned_tree=content["after"])
    checks = tuple((name, "pass") for name in sorted(REQUIRED))
    report = Report(select, NOW - 5, checks)
    conditions = {
        "matching": (select, report, True),
        "missing": (select, None, False),
        "origin_unknown": (select, report, False),
        "same_scan_other_version": (replace(select, revision=OTHER), report, True),
        "same_version_wrong_tree": (replace(select, scanned_tree=renamed.scanned_tree), report, True),
        "same_bytes_renamed_old_report": (renamed, report, True),
        "wrong_suite": (select, replace(report, selection=replace(select, suite="another-suite")), True),
        "wrong_project": (select, replace(report, selection=replace(select, project="neighbor")), True),
        "outdated_on_exact_boundary": (select, replace(report, observed_at=NOW-MAX_AGE), True),
        "future_stamp": (select, replace(report, observed_at=NOW+1), True),
        "duplicate_check": (select, replace(report, checks=checks + checks[:1]), True),
        "missing_check": (select, replace(report, checks=checks[:1]), True),
        "skipped_check": (select, replace(report, checks=(checks[0], (checks[1][0], "skip"))), True),
        "matching_includes_failure": (select, replace(report, checks=(checks[0], (checks[1][0], "fail"))), True),
    }
    return {
        "static": {"added": static["added"], "removed": static["removed"],
                   "different_content_tree": content["before"] != content["after"],
                   "runtime_verified": static["runtime_verified"]},
        "report": {case: correlate(s, r, admitted=a, now=NOW)
                   for case, (s, r, a) in conditions.items()},
    }


@unittest.skipUnless(scanner._supported(), "secure source directory walk unavailable")
class ReportLinkFixture(unittest.TestCase):
    def test_expired_absent_and_wrong_version_are_not_observations(self):
        with TemporaryDirectory() as d:
            got = matrix(Path(d))
        self.assertEqual(got["static"], {
            "removed": ["panel.py"], "added": ["renamed.py"],
            "different_content_tree": True, "runtime_verified": False})
        expected = {
            "matching": ("matching_report", 2, 0), "missing": ("missing", 0, 0),
            "origin_unknown": ("origin_unverified", 0, 0),
            "same_scan_other_version": ("different_revision", 0, 0),
            "same_version_wrong_tree": ("different_scanned_tree", 0, 0),
            "same_bytes_renamed_old_report": ("different_revision", 0, 0),
            "wrong_suite": ("different_suite", 0, 0), "wrong_project": ("different_project", 0, 0),
            "outdated_on_exact_boundary": ("expired", 0, 0),
            "future_stamp": ("time_unverified", 0, 0),
            "duplicate_check": ("unsupported_shape", 0, 0),
            "missing_check": ("coverage_incomplete", 0, 0),
            "skipped_check": ("coverage_incomplete", 0, 0),
            "matching_includes_failure": ("matching_report", 1, 1),
        }
        self.assertEqual(set(got["report"]), set(expected))
        for name, want in expected.items():
            with self.subTest(name=name):
                result = got["report"][name]
                self.assertEqual(tuple(result[key] for key in ("report_link", "passed", "failed")), want)
                self.assertEqual(result["runtime_compatibility"], "unverified")


if __name__ == "__main__":
    if sys.argv[1:] == ["--evidence"]:
        with TemporaryDirectory() as d:
            print(json.dumps(matrix(Path(d)), ensure_ascii=False, sort_keys=True))
    else:
        unittest.main()
