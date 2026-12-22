from dataclasses import replace
from unittest import TestCase
from unittest.mock import Mock

from desktop.dsh_visual.native import ForegroundScreen, Surface
from desktop.qa.check_native_scope import check


class NativeIdentityCheck(TestCase):
    def test_only_a_real_window_change_counts_as_changed(self):
        first = Surface(42, 800, 600, 1, 12, 123)
        for mode, delta, expected in (
            ('same', {}, True), ('same', {'generation': 456}, False),
            ('changed', {}, False), ('changed', {'focus': 43}, True),
            ('changed', {'focus': 43, 'display': 2}, False),
            ('changed', {'focus': 43, 'width': 900}, False),
        ):
            with self.subTest(mode=mode, delta=delta):
                backend = Mock()
                backend.surface.side_effect = [first] * 2 + [replace(first, **delta)] * 2
                platform = Mock()
                platform.open.side_effect = lambda: ForegroundScreen(backend)
                self.assertEqual(check(platform, mode, lambda _: None), expected)
                backend.grab.assert_not_called()
                backend.send.assert_not_called()
