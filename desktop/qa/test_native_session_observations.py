"""Synthetic DOM alternative to (not a replacement for) the Chromium/OS check."""
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from desktop.dsh_visual.native import ForegroundScreen, Surface
from desktop.dsh_visual.pet_scope import Platform
from desktop.dsh_visual import test_pet_handoff
from desktop.host import serve_native
from desktop.qa.native_scope_session import session


class NativeObservationHarness(unittest.TestCase):
    def exercise(self, mode):
        device = Mock()
        device.surface.return_value = Surface(43, 64, 48, 1, 12, 99)
        device.grab.side_effect = device.send.side_effect = AssertionError('real device path')
        with TemporaryDirectory() as tmp, \
                patch.object(Platform, 'open', side_effect=lambda _: ForegroundScreen(device)), \
                patch.object(Platform, 'screen_lease', side_effect=nullcontext), \
                patch.object(Platform, 'focus_delay', 0), session() as (server, counts):
            self.server, self.host, self.tmp = server, server.core, Path(tmp)
            serve_native(server, lambda _: test_pet_handoff.PetHandoff.pages(self, 'awaiting_permissions', mode))
        device.grab.assert_not_called()
        device.send.assert_not_called()
        report = counts.report()
        totals = report['totals']
        self.assertEqual(totals['files'], 1)
        self.assertEqual(totals['messages'], 1)
        self.assertEqual(totals['other_posts'], 0)
        self.assertEqual(totals['simulated_steps'], int(mode == 'scope-input'))
        self.assertGreaterEqual(totals['synthetic_frames'], 1)
        if mode == 'scope-input-revoke':
            self.assertEqual(totals['synthetic_frames'], 1)
        mark = report['boundaries']['accepted_cancel']
        self.assertGreaterEqual(mark['observed_after_ms'], 2000)
        self.assertEqual(mark['before'], mark['after'])
        self.assertEqual(mark['after'], mark['later'])
        self.assertEqual(mark['later'], totals)

    def test_one_simulated_step_after_explicit_consent(self):
        self.exercise('scope-input')

    def test_live_receivers_do_not_advance_after_revoke_at_step(self):
        self.exercise('scope-input-revoke')
