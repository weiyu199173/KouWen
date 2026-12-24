"""Independent original fixture profile replacement refusal.

No new owner implementation. Reuse C's original explicitly synthetic native
owner and actual temporary Host/profile. No real user gesture, device, model
or parent permission is created.
"""
import os
import shutil
import unittest


class IndependentNativeRiskProfile(unittest.TestCase):
    def test_same_path_profile_replace_retires_old_exact_risk_fact(self):
        from desktop.assistant.test_native_parent_risk import ParentRiskConfirmationTests
        source = ParentRiskConfirmationTests(
            methodName="test_only_exact_displayed_native_offer_yields_fact_without_grant")
        source.setUp()
        self.addCleanup(source.doCleanups)
        fact = source.confirm()
        original = source.app.path
        self.assertTrue(source.app._profile_file_current(original))
        # Actual same pathname but different underlying temporary SQLite file.
        # The Assistant object itself and owner generation remain unchanged.
        replacement = original.with_name("replacement-synthetic.sqlite3")
        shutil.copy2(original, replacement)
        os.replace(replacement, original)
        self.assertFalse(source.app._profile_file_current(original))
        self.assertIsNone(source.slot.read_current(source.native, fact))
        self.assertTrue(source.slot.withdrawn)
        self.assertIsNone(source.prepare())
        source.no_devices()


if __name__ == "__main__":
    unittest.main()
