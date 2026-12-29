import json
import tempfile
import unittest
from pathlib import Path

from desktop.assistant.quick_appearance import DEFAULT, normalize, read, write


class QuickAppearanceTests(unittest.TestCase):
    def test_defaults_save_restore_and_only_cosmetics(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"quick-appearance.json"
            self.assertEqual(read(p),DEFAULT)
            chosen={"orb":"white","panel":"dark","size":120,"rate":75}
            self.assertTrue(write(p,chosen))
            self.assertEqual(read(p),chosen)
            self.assertEqual(p.stat().st_mode & 0o777,0o600)
            self.assertFalse(write(p,{**chosen,"allowInput":True}))
            self.assertFalse(write(p,{**chosen,"rate":151}))
            self.assertEqual(read(p),chosen)
            self.assertTrue(write(p,DEFAULT))
            self.assertEqual(read(p),DEFAULT)

    def test_unsafe_file_is_not_replaced(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"quick-appearance.json";other=p.with_name("other")
            other.write_text(json.dumps(DEFAULT));other.chmod(0o600)
            p.symlink_to(other)
            self.assertIsNone(read(p));self.assertFalse(write(p,DEFAULT))
            self.assertTrue(p.is_symlink())
            p.unlink();p.write_text("bad");p.chmod(0o600)
            self.assertIsNone(read(p));self.assertFalse(write(p,DEFAULT))
            self.assertEqual(p.read_text(),"bad")
            self.assertIsNone(normalize({**DEFAULT,"size":True}))
