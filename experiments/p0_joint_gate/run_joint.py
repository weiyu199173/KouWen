"""Explicit offline 1.8 subset at 6d421c2. A skip is a coverage gap, not a pass."""
import sys
import unittest

MODULES = (
    "experiments.p0_joint_gate.test_existing_boundaries",
    "desktop.test_dsh_delegation_flow",
    "desktop.test_dsh_delegation_host",
    "desktop.dsh_visual.test_delegation",
    "desktop.dsh_visual.test_durable_receipts",
    "desktop.test_visual_project_isolation",
    "desktop.dsh_visual.test_owner_lifetime",
    "desktop.dsh_visual.test_target_scope",
    "desktop.dsh_visual.test_platforms",
    "desktop.dsh_visual.test_scroll",
    "desktop.assistant.test_dsh_feedback",
)

if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromNames(MODULES)
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    if result.skipped:
        for name, why in result.skipped:
            print(f"NOT VERIFIED: {name}: {why}", file=sys.stderr)
    sys.exit(0 if result.wasSuccessful() and result.testsRun and not result.skipped else 1)
