"""Re-run the earlier cases with the now-required foreground witness; no prod changes."""
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from experiments.p0_joint_gate import test_existing_boundaries as old
from experiments.p0_joint_gate.run_joint import MODULES


class ScopedBoundaries(old.AuthorizationBoundaries):
    def setUp(self):
        super().setUp()
        # Adapt ONLY the earlier fixture's three-argument test call: real product
        # code in ff73893+ requires a distinct fresh screen witness for a linked
        # task. Reuse its original _exchange and unchanged per-test assertions.
        target = SimpleNamespace(ask=lambda: True, current=lambda: True)
        self.enterContext(patch.object(type(self.model), '__call__',
            lambda model, goal, frame, history: model.decide_observed(goal, frame, history, target)))

    def test_missing_witness_cannot_admit_linked_image(self):
        def exchange(_owner, _nonce, _content, admit, **kw):
            self.assertFalse(admit())
            self.assertFalse(kw['before_write']())
            raise RuntimeError('withheld')
        with patch('desktop.dsh_visual.time', SimpleNamespace(monotonic=lambda: 101.0)), \
                patch.object(self.model, '_exchange', side_effect=exchange):
            with self.assertRaisesRegex(RuntimeError, 'withheld'):
                self.model.decide_observed(self.task.goal, self.frame, (), None)


if __name__ == '__main__':
    loader = unittest.defaultTestLoader
    suite = unittest.TestSuite([loader.loadTestsFromTestCase(ScopedBoundaries),
                                loader.loadTestsFromNames(MODULES[1:]),
                                loader.loadTestsFromName('desktop.dsh_visual.test_authorization_boundaries')])
    result = unittest.TextTestRunner().run(suite)
    sys.exit(not (result.wasSuccessful() and result.testsRun and not result.skipped))
