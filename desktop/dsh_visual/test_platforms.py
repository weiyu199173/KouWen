"""Protocol tests only. No desktop, permission, focus or ABI claims."""
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import contextmanager
from unittest import TestCase
from unittest.mock import Mock, patch

from . import macos, windows
from .native import Surface
from .windows_release import WindowsReleaseFence
from .__main__ import main


def fixture_windows(case,root=None):
    if root is None:
        tmp=TemporaryDirectory();case.addCleanup(tmp.cleanup)
        root=Path(tmp.name)/".xukong-blackhole"
    win=windows.Windows.__new__(windows.Windows)
    win.api=Mock()
    win._release_fence=WindowsReleaseFence(root)
    return win


@contextmanager
def admitted_windows(case,win,action):
    with win.input_guard() as owned:
        case.assertTrue(owned)
        with win.native_reservation(action) as reserved:
            case.assertTrue(reserved)
            yield


class PlatformContract(TestCase):
    target = Surface(45, 1000, 500, 1, 22)

    def test_windows_serializes_pointer_and_releases_partial(self):
        win=fixture_windows(self)
        win.api.SendInput.side_effect = [2, 1]
        with admitted_windows(self,win,"click"), self.assertRaises(RuntimeError):
            win.send(self.target, (999, 499), None)
        batch, recovery = win.api.SendInput.call_args_list
        self.assertEqual([v.data.mouse.flags for v in batch.args[1]], [0x8001, 2, 4])
        self.assertEqual(recovery.args[1][0].data.mouse.flags, 4)
        self.assertEqual(batch.args[1][0].data.mouse.dx, 65503)

    def test_windows_foreground_and_modifier_veto(self):
        win=fixture_windows(self)
        win.api.GetAsyncKeyState.return_value = 0
        win.api.GetAncestor.return_value = 89
        self.assertFalse(win.ready(self.target, (10, 20)))
        win.api.GetAncestor.return_value = 45
        self.assertTrue(win.ready(self.target, (10, 20)))
        win.api.GetAsyncKeyState.return_value = 0x8000
        self.assertFalse(win.ready(self.target, None))
        win.api.SendInput.assert_not_called()

    def test_mac_posts_up_after_error(self):
        mac = macos.Mac.__new__(macos.Mac)
        mac.q = Mock()
        mac.q.CGEventCreateKeyboardEvent.side_effect = ["down", "up"]
        mac.q.CGEventPost.side_effect = [OSError(), None]
        with self.assertRaises(OSError):
            mac.send(self.target, None, "Tab")
        self.assertEqual([c.args[1] for c in mac.q.CGEventPost.call_args_list], ["down", "up"])

    def test_mac_permission_and_overlay_veto(self):
        mac = macos.Mac.__new__(macos.Mac)
        mac.q = q = Mock()
        q.CGPreflightPostEventAccess.return_value = False
        self.assertFalse(mac.ready(self.target, None))
        q.CGPreflightPostEventAccess.return_value = True
        q.CGEventSourceButtonState.return_value = q.CGEventSourceKeyState.return_value = False
        q.kCGWindowBounds, q.kCGWindowNumber, q.kCGWindowOwnerPID = "rect", "id", "pid"
        rect = dict(X=0, Y=0, Width=1000, Height=500)
        mac.windows = lambda: [dict(rect=rect, id=46, pid=self.target.owner), dict(rect=rect, id=45, pid=self.target.owner)]
        self.assertFalse(mac.ready(self.target, (10, 20)))
        mac.windows = lambda: [dict(rect=rect, id=45, pid=self.target.owner)]
        self.assertTrue(mac.ready(self.target, (10, 20)))

    @patch("desktop.dsh_visual.__main__.open_screen")
    def test_no_capture_without_mode_or_credential(self, screen):
        with patch.dict("os.environ", {"DEEPSEEK_API_KEY": ""}), patch("sys.stderr"):
            for argv in ([], ["--allow-input", "--probe"], ["--upload-screen-to-files"]):
                with self.assertRaises(SystemExit):
                    main(argv)
        screen.assert_not_called()
