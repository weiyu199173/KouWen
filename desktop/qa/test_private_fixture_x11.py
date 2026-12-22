import os
from pathlib import PurePosixPath
import stat
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from desktop.qa import private_fixture_x11 as scope


class PrivateLaunchTests(unittest.TestCase):
    def setUp(self):
        self.authority = "/tmp/xvfb-test/Xauthority"
        self.launcher = "/usr/bin/xvfb-run"
        self.xvfb = "/usr/bin/Xvfb"
        self.records = {
            "/proc/10/cmdline": f"/bin/sh\0{self.launcher}\0-a\0".encode(),
            "/proc/11/status": b"PPid:\t10\n",
            "/proc/11/cmdline": f"{self.xvfb}\0:99\0-nolisten\0tcp\0-auth\0{self.authority}\0".encode(),
        }
        self.lock_pid = 11
        self.exe = {"/proc/11/exe": self.xvfb, "/proc/12/exe": "/usr/bin/python3"}
        self.uid = 1000
        self.extra_mode = 0
        self.extra_env = dict(DISPLAY=":99", XAUTHORITY=self.authority,
                              WAYLAND_DISPLAY="outer", DBUS_SESSION_BUS_ADDRESS="outer")

    def lookup(self):
        outer = self
        class FakePath(PurePosixPath):
            def read_bytes(self):
                try:
                    return outer.records[str(self)]
                except KeyError:
                    raise FileNotFoundError from None
            def read_text(self, encoding):
                return self.read_bytes().decode(encoding)
            def stat(self):
                uid = outer.uid
                mode = stat.S_IFDIR | 0o700 | outer.extra_mode
                return SimpleNamespace(st_uid=uid, st_mode=mode)
            def lstat(self):
                return SimpleNamespace(st_uid=outer.uid, st_mode=stat.S_IFREG | 0o644)
            def samefile(self, other):
                return outer.exe.get(str(self)) == other
        with (patch.object(scope, "Path", FakePath),
              patch.object(scope, "_display_lock_pid", return_value=self.lock_pid),
              patch.object(scope.os, "getuid", return_value=1000),
              patch.object(scope.os, "getppid", return_value=10),
              patch.object(scope.shutil, "which", side_effect=lambda name: f"/usr/bin/{name}"),
              patch.dict(os.environ, self.extra_env, clear=True)):
            return scope.require_private_xvfb()

    def test_live_display_and_xauth_must_match_launch(self):
        live = self.lookup()
        self.assertEqual((live.name, live.authority, live.server_pid), (":99", self.authority, 11))
        with (patch.object(scope, "require_private_xvfb", return_value=live),
              patch.dict(os.environ, self.extra_env, clear=True)):
            self.assertEqual(live.child_env(), {"DISPLAY": ":99", "XAUTHORITY": self.authority})

    def test_forged_or_ordinary_display_name_alone_cannot_pass(self):
        for display in (":1", "localhost:99", "/tmp/.X11-unix/X99", ""):
            with self.subTest(display=display):
                self.extra_env["DISPLAY"] = display
                with self.assertRaisesRegex(RuntimeError, "no display accessed"):
                    self.lookup()

    def test_refuse_fake_or_unisolated_server_and_wrong_authority(self):
        original = self.records["/proc/11/cmdline"]
        for args in (original.replace(b"-nolisten", b"-listen"), original+b"-ac\0",
                     original.replace(self.authority.encode(), b"/tmp/other-key")):
            with self.subTest(args=args):
                self.records["/proc/11/cmdline"] = args
                with self.assertRaises(RuntimeError):
                    self.lookup()
        self.records["/proc/11/cmdline"] = original
        self.exe["/proc/11/exe"] = "/usr/bin/Xorg"
        with self.assertRaises(RuntimeError):
            self.lookup()

    def test_refuse_unknown_launcher_group_readable_authority_directory_or_wrong_pid(self):
        key = "/proc/10/cmdline"
        original = self.records[key]
        self.records[key] = b"/bin/sh\0not-xvfb-run\0"
        with self.assertRaises(RuntimeError):
            self.lookup()
        self.records[key] = original
        self.extra_mode = 0o040
        with self.assertRaises(RuntimeError):
            self.lookup()
        self.extra_mode = 0
        self.lock_pid = 12
        with self.assertRaises(RuntimeError):
            self.lookup()
        self.lock_pid = 11
        self.records["/proc/11/status"] = b"PPid:\t42\n"
        with self.assertRaises(RuntimeError):
            self.lookup()

    def test_lock_pid_is_a_bounded_regular_owned_file_and_not_a_symlink(self):
        with (patch.object(scope.os, "open", return_value=9) as op,
              patch.object(scope.os, "fstat", return_value=SimpleNamespace(
                  st_uid=1000, st_mode=stat.S_IFREG | 0o444, st_size=11)),
              patch.object(scope.os, "read", return_value=b"         11\n") as read,
              patch.object(scope.os, "close") as close):
            self.assertEqual(scope._display_lock_pid(":99", 1000), 11)
            self.assertEqual(op.call_args.args[0], "/tmp/.X99-lock")
            self.assertTrue(op.call_args.args[1] & os.O_NOFOLLOW)
            read.assert_called_once_with(9, 32)
            close.assert_called_once_with(9)

    def test_unverified_start_does_not_import_xlib_or_make_a_work_directory(self):
        import builtins
        from desktop.qa import linux_record_trial

        with (patch.object(linux_record_trial, "require_private_xvfb",
                           side_effect=RuntimeError("private Xvfb launch not verified")),
              patch("tempfile.TemporaryDirectory") as directory,
              patch.object(builtins, "__import__", side_effect=AssertionError("GUI import attempted")) as imp):
            with self.assertRaisesRegex(RuntimeError, "private Xvfb launch not verified"):
                linux_record_trial._isolated_trial()
            imp.assert_not_called()
            directory.assert_not_called()

    def test_replaced_process_cannot_reuse_verified_scope(self):
        initial = self.lookup()
        with patch.object(scope, "require_private_xvfb",
                          return_value=scope.PrivateFixtureDisplay(initial.name, initial.authority, 13)):
            with self.assertRaisesRegex(RuntimeError, "changed during trial"):
                initial.child_env()

    def test_real_pillow_does_not_select_external_screenshot_on_named_X11_failure(self):
        from PIL import Image, ImageGrab
        if not getattr(Image.core, "HAVE_XCB", False):
            self.skipTest("Pillow is not built with XCB")
        live = self.lookup()
        with (patch.object(scope, "require_private_xvfb", return_value=live),
              patch.object(Image.core, "grabscreen_x11", side_effect=OSError("synthetic XCB failure")) as capture,
              patch.object(ImageGrab.shutil, "which") as find_program,
              patch.object(ImageGrab.subprocess, "call") as call_program):
            with self.assertRaisesRegex(OSError, "synthetic XCB failure"):
                live.grab((0, 0, 2, 2))
            capture.assert_called_once_with(":99")
            find_program.assert_not_called()
            call_program.assert_not_called()


if __name__ == "__main__":
    unittest.main()
