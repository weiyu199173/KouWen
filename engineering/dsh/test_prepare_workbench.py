import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import warnings
import zipfile

import prepare_workbench as p

IMAGE = "deepseek-harness-0.4.0-rc.1-linux-x86_64-unsigned.AppImage"
BYTES = b"fictional unsigned bytes"
SOURCE = (
    f"upstream={p.UPSTREAM}\nvis_patch_sha256={p.VIS_PATCH}\n"
    f"local_candidate_commit={'a'*40}\nproduct={p.PRODUCT}\nmode=unsigned-local-engineering\n"
)

class Verify(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.z = self.root / "artifact.zip"
        self.dest = self.root / "workbench"

    def make(self, *, data=BYTES, source=SOURCE, extra=None, forged=False):
        with zipfile.ZipFile(self.z, "w") as z:
            z.writestr(IMAGE, data)
            z.writestr("BUILD-SOURCE.txt", source)
            for alg in ("sha256", "sha512"):
                h = hashlib.new(alg, data if not forged else b"different").hexdigest()
                z.writestr(alg.upper()+"SUMS", f"{h}  {IMAGE}\n")
            if extra is not None:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    z.writestr(extra, b"no")

    def invoke(self):
        return p.check_zip(self.z, self.dest, _zip_bytes=self.z.stat().st_size,
                           _zip_sha256=p.digest(self.z, "sha256"))

    def test_exact_payload_and_candidate_identity(self):
        self.make()
        lock = self.invoke()
        self.assertEqual((self.dest/IMAGE).read_bytes(), BYTES)
        self.assertEqual(lock["appimage"]["sha256"], hashlib.sha256(BYTES).hexdigest())
        self.assertEqual(lock["identity"], p.BUILD_ID)
        self.assertFalse(lock["official_appimage"])
        self.assertFalse(lock["executed"])

    def test_real_default_pin_rejects_fixture(self):
        self.make()
        with self.assertRaisesRegex(ValueError, "ZIP byte length mismatch"):
            p.check_zip(self.z, self.dest)
        self.assertFalse(self.dest.exists())

    def test_outer_hash_rejected(self):
        self.make()
        with self.assertRaisesRegex(ValueError, "ZIP SHA256 mismatch"):
            p.check_zip(self.z, self.dest, _zip_bytes=self.z.stat().st_size, _zip_sha256="0"*64)
        self.assertFalse(self.dest.exists())

    def test_wrong_source_rejected(self):
        self.make(source=SOURCE.replace(p.UPSTREAM, "0"*40))
        with self.assertRaisesRegex(ValueError, "provenance"):
            self.invoke()

    def test_forged_image_receipts_rejected(self):
        self.make(forged=True)
        with self.assertRaisesRegex(ValueError, "Independent AppImage"):
            self.invoke()

    def test_extra_nested_or_duplicate_member_rejected(self):
        for extra in ("../outside", IMAGE):
            self.make(extra=extra)
            with self.assertRaisesRegex(ValueError, "exactly one"):
                self.invoke()
        self.assertFalse((self.root.parent/"outside").exists())

if __name__ == "__main__":
    unittest.main()
