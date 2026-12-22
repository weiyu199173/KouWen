"""Offline input arbitration using the real X11 apply routine and fake replies."""
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, call

from desktop.control.loop import Frame
from desktop.control.x11 import X11


def device(keymap):
    x = X11.__new__(X11)
    x.X = SimpleNamespace(NONE=0, PointerRoot=1, LockMask=2, Mod2Mask=16,
                          KeyPress=2, KeyRelease=3, ButtonPress=4, ButtonRelease=5,
                          MotionNotify=6)
    x.db, x.root, x.XK, x.xtest = Mock(), Mock(), Mock(), Mock()
    x.root.query_pointer.return_value.mask = 0
    x.XK.string_to_keysym.return_value = 5
    x.db.keysym_to_keycode.return_value = 4
    x.db.keycode_to_keysym.return_value = 5
    x.db.query_keymap.return_value = keymap
    x.last = (10, 10, 24, 42, b"pixels")
    x._pixels = Mock(return_value=x.last)
    x.frame = Frame(b"frame", 10, 10, 42, time.monotonic())
    return x


class KeyboardBusy(unittest.TestCase):
    def test_any_held_key_blocks_keys_and_pointer_effects(self):
        key = dict(action="key", key="Tab")
        click = dict(action="click", x=1, y=1)
        scroll = dict(action="scroll_down", x=2, y=2)
        for action in (key, click, scroll):
            with self.subTest(action=action):
                x = device([0] * 10 + [1] + [0] * 21)
                self.assertFalse(x.apply(x.frame, action, lambda: False))
                x.xtest.fake_input.assert_not_called()
                x.db.query_keymap.assert_called_once_with()
                x.db.ungrab_server.assert_called_once_with()
                x.db.sync.assert_called_once_with()

    def test_unknown_state_cannot_authorize_input(self):
        for state in (None, [0] * 31, [0] * 31 + [False], bytes(32)):
            with self.subTest(state=state):
                x = device(state)
                self.assertFalse(x.apply(x.frame, {"action":"key", "key":"Tab"}, lambda: False))
                x.xtest.fake_input.assert_not_called()
                x.db.ungrab_server.assert_called_once_with()

    def test_idle_keyboard_allows_one_key_pair(self):
        x = device([0] * 32)
        self.assertTrue(x.apply(x.frame, {"action":"key", "key":"Tab"}, lambda: False))
        self.assertEqual(x.xtest.fake_input.call_args_list,
                         [call(x.db, x.X.KeyPress, 4), call(x.db, x.X.KeyRelease, 4)])
        self.assertIsNone(x.frame)

    def test_stop_arriving_during_keyboard_check_blocks_dispatch(self):
        x = device([0] * 32)
        stopped = False

        def keys():
            nonlocal stopped
            stopped = True
            return [0] * 32

        x.db.query_keymap.side_effect = keys
        self.assertFalse(x.apply(x.frame, {"action":"key", "key":"Tab"}, lambda: stopped))
        x.xtest.fake_input.assert_not_called()
        x.db.ungrab_server.assert_called_once_with()

    def test_wrong_frame_or_stopped_does_not_query_keys(self):
        x = device([0] * 32)
        self.assertFalse(x.apply(x.frame, {"action":"key", "key":"Tab"}, lambda: True))
        x.db.query_keymap.assert_not_called()
        self.assertFalse(x.apply(Frame(b"other", 10, 10, 42, 1),
                                 {"action":"key", "key":"Tab"}, lambda: False))
        x.db.query_keymap.assert_not_called()
        x.xtest.fake_input.assert_not_called()
