import json
from pathlib import Path
import unittest

from inventory_review import review


class InventoryCases(unittest.TestCase):
    def setUp(self):
        self.t = json.loads(Path(__file__).with_name("release_inventory.json").read_text(encoding="utf-8"))

    def staged(self,p):
        rows = []
        for role in self.t["commonRequiredRoles"]+self.t["platformRequiredRoles"][p]:
            path = "fixture/"+role
            rows.append(dict(path=path,role=role,component="fictional-"+role,version="test",
              sourceRef="synthetic-only",sourceURL="fixture:synthetic",sha256="a"*64,
              licenseExpression="LicenseRef-Synthetic",licenseTextPath="fixture/license-notice",
              noticePath="fixture/license-notice",redistributionReview="reviewed"))
        return rows,[r["path"] for r in rows]

    def test_complete_synthetic_sheet_is_not_approval(self):
        for p in self.t["platformRequiredRoles"]:
            rows, paths = self.staged(p)
            result = review(self.t,p,rows,paths)
            self.assertTrue(result["worksheetConsistent"])
            self.assertFalse(result["bytesVerified"])
            self.assertFalse(result["releaseApproved"])

    def test_independent_listing_exposes_missing_files_and_licenses(self):
        rows,paths = self.staged("windows")
        paths.remove("fixture/license-notice")
        paths.append("fixture/unlisted.dll")
        gaps = review(self.t,"windows",rows,paths)["gaps"]
        self.assertIn("unlisted: fixture/unlisted.dll",gaps)
        self.assertIn("not staged: fixture/license-notice",gaps)
        self.assertTrue(any(x.startswith("missing licenseTextPath:") for x in gaps))

    def test_weights_and_role_are_separate_from_library_rights(self):
        rows,paths = self.staged("macos")
        row = dict(rows[0],role="model-weight",path="fixture/weights.gguf",
                   redistributionReview="pending",licenseExpression="NOASSERTION")
        rows.append(row)
        paths.append(row["path"])
        gaps = review(self.t,"macos",rows,paths)["gaps"]
        self.assertIn("rights review outstanding: fixture/weights.gguf",gaps)

    def test_ambiguous_paths_or_unknown_classes_are_visible(self):
        rows,paths = self.staged("windows")
        rows.append(dict(rows[0],path="fixture/APPLICATION",role="unexplained"))
        paths.extend(["fixture/APPLICATION","../fixture","fixture/application"])
        gaps = review(self.t,"windows",rows,paths)["gaps"]
        self.assertIn("ambiguous case or Unicode normalization",gaps)
        self.assertIn("duplicate path",gaps)
        self.assertIn("invalid staged path",gaps)
        self.assertIn("unclassified artifact: fixture/APPLICATION",gaps)

    def test_blank_template_lists_exactly_the_missing_platform_roles(self):
        for p in self.t["platformRequiredRoles"]:
            out = review(self.t,p,[],[])
            self.assertEqual(len(out["gaps"]),len(self.t["commonRequiredRoles"])+
                             len(self.t["platformRequiredRoles"][p]))
            self.assertFalse(out["worksheetConsistent"])
            self.assertFalse(out["releaseApproved"])
