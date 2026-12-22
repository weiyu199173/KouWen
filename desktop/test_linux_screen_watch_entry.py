"""Explicit Linux optical capture bootstrap; no screen or device required."""
from contextlib import redirect_stderr, redirect_stdout
from importlib.util import find_spec
import io
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from desktop import screen_watch


@unittest.skipUnless(find_spec("PIL"), "Pillow optional dependency")
class LinuxScreenWatchEntry(unittest.TestCase):
    def setUp(self):
        from PIL import ImageGrab
        self.imagegrab = ImageGrab
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.started = ("--profile", str(self.root), "--project", "lab", "--run", "run",
                        "--source", "QUAKE", "--box", "15", "20", "65", "80",
                        "--center", "31.2", "103.5", "--radius", "50", "--hours", "1")
        for target, value in (("sys.platform", "linux"),
                              ("desktop.screen_watch.shutil.which", Mock(return_value="tesseract")),
                              ("desktop.screen_watch.time.sleep", Mock(side_effect=RuntimeError("unexpected monitoring loop"))),
                              ("PIL.features.check_feature", Mock(return_value=True))):
            replace=patch(target, value)
            replace.start()
            self.addCleanup(replace.stop)

    def invoke(self, args):
        with patch.object(sys, "argv", ["screen_watch", *args]):
            return screen_watch.main()

    def test_preflight_is_configuration_only_and_never_captures(self):
        for env, ready, backend in [
            ({},False,"linux-display-absent"),
            ({"WAYLAND_DISPLAY":"not-for-output","DISPLAY":":111"},False,"linux-wayland-unsupported"),
            ({"XDG_SESSION_TYPE":"wayland","DISPLAY":":111"},False,"linux-wayland-unsupported"),
            ({"DISPLAY":"example.invalid:4"},False,"linux-nonlocal-display"),
            ({"DISPLAY":":111.0","XDG_SESSION_TYPE":"x11"},True,None),
        ]:
            with (self.subTest(env=env), patch.dict("os.environ",env,clear=True),
                  patch.object(self.imagegrab,"grab") as grab,
                  patch.object(screen_watch,"Watch") as watch,
                  redirect_stdout(io.StringIO()) as output):
                rc=self.invoke(["--preflight"])
                data=json.loads(output.getvalue())
                self.assertEqual(rc,0 if ready else 2)
                self.assertIs(data["configurationReady"],ready)
                self.assertFalse(data["captureValidated"])
                self.assertFalse(data["nativeWindowIdentityObserved"])
                if backend:
                    self.assertIn(backend,data["missing"])
                self.assertNotIn("not-for-output",output.getvalue())
                self.assertNotIn("example.invalid",output.getvalue())
                self.assertNotIn(":111",output.getvalue())
                grab.assert_not_called()
                watch.assert_not_called()
                self.assertEqual(list(self.root.iterdir()),[])

    def test_unsupported_or_unreachable_display_leaves_no_run(self):
        for env, want_calls, reason in [
            ({},0,"linux-display-absent"),
            ({"WAYLAND_DISPLAY":"test","DISPLAY":":112"},0,"linux-wayland-unsupported"),
            ({"DISPLAY":"example.invalid:3"},0,"linux-nonlocal-display"),
            ({"DISPLAY":":113"},1,"无法读取配置的本地 X11"),
        ]:
            with (self.subTest(env=env), patch.dict("os.environ",env,clear=True),
                  patch.object(self.imagegrab,"grab",side_effect=OSError("not echoed")) as grab,
                  redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as errors):
                with self.assertRaises(SystemExit) as caught:
                    self.invoke(self.started)
                self.assertEqual(caught.exception.code,2)
                self.assertEqual(grab.call_count,want_calls)
                self.assertIn(reason,errors.getvalue())
                self.assertNotIn("not echoed",errors.getvalue())
                self.assertEqual(list(self.root.iterdir()),[])

    def test_local_linux_start_pins_display_and_uses_fresh_sample(self):
        probe=Mock()
        fresh=Mock()
        with (patch.dict("os.environ",{"DISPLAY":":114.0"},clear=True),
              patch.object(self.imagegrab,"grab",side_effect=(probe,fresh)) as grab,
              patch.object(screen_watch,"Watch") as factory,
              redirect_stdout(io.StringIO())):
            watch=factory.return_value
            watch.monitor=watch.summary={}
            watch.end=9999999999
            def step(source,clock):
                self.assertIs(source(),fresh,"readiness probe must not become a ledger sample")
                raise KeyboardInterrupt()
            watch.step.side_effect=step
            with self.assertRaises(KeyboardInterrupt):
                self.invoke(self.started)
            self.assertEqual(len(grab.mock_calls),2)
            self.assertTrue(all(call.kwargs=={"bbox":(15,20,65,80),"xdisplay":":114.0"}
                                for call in grab.mock_calls))
            probe.close.assert_called_once_with()
            factory.assert_called_once()

    def test_real_pillow_does_not_launch_external_screen_tools_on_x11_failure(self):
        from PIL import Image
        if not hasattr(Image.core, "grabscreen_x11"):
            self.skipTest("Pillow built without XCB")
        with (patch.dict("os.environ", {"DISPLAY":":115"}, clear=True),
              patch.object(Image.core,"grabscreen_x11",side_effect=OSError("fixture unavailable")) as native,
              patch.object(screen_watch.shutil,"which",return_value="fixture") as which,
              patch.object(self.imagegrab.subprocess,"call") as external,
              redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught):
            self.invoke(self.started)
        self.assertEqual(caught.exception.code,2)
        native.assert_called_once_with(":115")
        which.assert_called_once_with("tesseract")
        external.assert_not_called()
        self.assertEqual(list(self.root.iterdir()),[])

    def test_invalid_scope_and_duplicate_run_are_blocked_before_linux_probe(self):
        with (patch.dict("os.environ", {"DISPLAY":":116"}, clear=True),
              patch.object(self.imagegrab,"grab") as grab, redirect_stderr(io.StringIO())):
            for name, value in [("--source","invalid label"),("--radius","nan"),("--interval","0")]:
                with self.subTest(name=name),self.assertRaises(SystemExit):
                    args=list(self.started)
                    if name in args:
                        at=args.index(name)
                        args[at+1]=value
                    else:
                        args.extend((name,value))
                    self.invoke(args)
            before=self.root/"watch-run.sqlite3"
            before.write_bytes(b"previous fixture")
            with self.assertRaises(SystemExit):
                self.invoke(self.started)
            self.assertEqual(before.read_bytes(),b"previous fixture")
            grab.assert_not_called()

    def test_existing_profile_from_another_project_is_not_probed(self):
        screen_watch.Watch(self.root, "other", "prior", "QUAKE", 1767247200, 3600, (31.2, 103.5), 50, 3)
        before = {p.name:p.read_bytes() for p in self.root.iterdir()}
        with (patch.dict("os.environ", {"DISPLAY":":116"}, clear=True),
              patch.object(self.imagegrab,"grab") as grab, redirect_stderr(io.StringIO()) as errors,
              self.assertRaises(SystemExit)):
            self.invoke(self.started)
        self.assertIn("匹配项目", errors.getvalue())
        grab.assert_not_called()
        self.assertEqual(before, {p.name:p.read_bytes() for p in self.root.iterdir()})
