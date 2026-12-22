"""Startup-only checks: no operational Windows/macOS evidence."""
import builtins
import contextlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from desktop import host
from desktop.native import macos_overlay, qa_platform, windows_overlay


class LauncherStartupTest(unittest.TestCase):
    @unittest.skipUnless(sys.platform.startswith("linux"), "actual unsupported-platform CLI")
    def test_real_unsupported_native_cli_has_no_app_side_effects(self):
        with tempfile.TemporaryDirectory() as temp:
            profile = Path(temp) / "new-profile"
            args = ["--native", "--profile", str(profile), "--managed-model", str(profile/"model"),
                    "--managed-engine", str(profile/"engine"), "--voice-model-dir", str(profile/"voice"),
                    "--print-local-url"]
            root = Path(host.__file__).resolve().parents[1]
            result = subprocess.run([sys.executable, "-B", "-m", "desktop.host", *args],
                                    cwd=root, text=True, capture_output=True, timeout=15)
            self.assertEqual(result.returncode, 2, result)
            self.assertIn("原生浮窗开发入口仅提供 macOS 与 Windows 适配。", result.stderr)
            self.assertEqual(result.stdout, "")
            self.assertFalse(profile.exists())
            # Execute the same argparse/entry point, fail the process if any
            # profile SQLite, model module, bind, request, or launch is attempted.
            script = """
import runpy, sys
forbidden = {"sqlite3.connect", "socket.bind", "socket.connect", "subprocess.Popen"}
def watch(event, args):
    if event in forbidden or (event == "import" and args[0] == "desktop.assistant.runtime"):
        raise AssertionError("Unexpected event: " + event)
sys.addaudithook(watch)
runpy.run_module("desktop.host", run_name="__main__", alter_sys=True)
"""
            audited = subprocess.run([sys.executable, "-B", "-c", script, *args],
                                     cwd=root, text=True, capture_output=True, timeout=15)
            self.assertEqual(audited.returncode, 2, audited)
            self.assertIn("原生浮窗开发入口仅提供 macOS 与 Windows 适配。", audited.stderr)
            self.assertEqual(audited.stdout, "")
            self.assertFalse(profile.exists())

    def test_missing_dependency_cannot_open_profile_endpoint_or_browser(self):
        argv = ["host", "--native", "--local-endpoint", "http://127.0.0.1:1234", "--local-model", "none"]
        with (patch.object(sys, "argv", argv),
              patch.object(sys, "platform", "win32"),
              patch.object(windows_overlay, "prepare_startup", side_effect=RuntimeError("缺少 Qt")),
              patch.object(host.Path, "home") as home,
              patch.object(host, "Assistant") as assistant,
              patch.object(host, "ChatEndpoint") as endpoint,
              patch.object(host, "make_server") as sock,
              patch.object(host.webbrowser, "open") as browser,
              contextlib.redirect_stderr(io.StringIO()) as out):
            with self.assertRaisesRegex(SystemExit, "^2$"):
                host.main()
        self.assertIn("缺少 Qt", out.getvalue())
        for mock in (home, assistant, endpoint, sock, browser):
            mock.assert_not_called()

    def test_non_native_path_does_not_probe_native_dependencies(self):
        server = Mock(origin="http://127.0.0.1:1234", token="fake-for-test")
        server.__enter__ = Mock(return_value=server)
        server.__exit__ = Mock(return_value=False)
        with (patch.object(sys, "argv", ["host", "--no-browser", "--profile", "synthetic-profile"]),
              patch.object(host, "_prepare_native") as native,
              patch.object(host, "Assistant") as assistant,
              patch.object(host, "make_server", return_value=server),
              patch.object(host.webbrowser, "open") as browser,
              contextlib.redirect_stdout(io.StringIO()) as out):
            host.main()
        native.assert_not_called()
        assistant.assert_called_once_with(Path("synthetic-profile")/"state.sqlite3", local_model=None)
        server.serve_forever.assert_called_once()
        browser.assert_not_called()
        self.assertIn(server.origin, out.getvalue())



class LauncherAssetTest(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.web, self.profile = root / "resources", root / "new-profile"
        self.web.mkdir()
        self.enterContext(patch.object(host, "WEB", self.web))
        for name, mime in host.ASSETS.values():
            if mime.startswith("text/"):
                (self.web / name).write_text("synthetic starter asset", encoding="utf-8")

    def start(self, *args):
        out, err = io.StringIO(), io.StringIO()
        server = Mock(origin="http://127.0.0.1:1234", token="synthetic")
        server.__enter__ = Mock(return_value=server)
        server.__exit__ = Mock(return_value=False)
        with (patch.object(sys, "argv", ["host", "--no-browser", "--profile", str(self.profile), *args]),
              patch.object(host, "Assistant") as profile,
              patch.object(host, "make_server", return_value=server) as listen,
              patch.object(host.webbrowser, "open") as browser,
              contextlib.redirect_stdout(out), contextlib.redirect_stderr(err)):
            try:
                host.main()
            except SystemExit as exit:
                status = exit.code
            else:
                status = 0
        browser.assert_not_called()
        return status, out.getvalue(), err.getvalue(), profile, listen, server

    def assert_blocked(self, filename, *args):
        status, out, err, profile, listen, _server = self.start(*args)
        self.assertEqual(status, 2)
        self.assertEqual(out, "")
        self.assertIn(filename, err)
        self.assertNotIn(str(self.web), err)
        profile.assert_not_called()
        listen.assert_not_called()
        self.assertFalse(self.profile.exists())

    def test_missing_entry_or_empty_bridge_stops_before_profile_and_listener(self):
        page = self.web / "index.html"
        page.unlink()
        self.assert_blocked("index.html")
        page.write_bytes(b"synthetic")
        (self.web / "bridge.js").write_bytes(b"")
        self.assert_blocked("bridge.js")
        (self.web / "bridge.js").unlink()
        (self.web / "bridge.js").mkdir()
        self.assert_blocked("bridge.js")

    def test_optional_timeline_resources_only_block_when_requested(self):
        status, out, err, profile, listen, server = self.start()
        self.assertEqual((status, err), (0, ""))
        self.assertEqual(out, "http://127.0.0.1:1234/#synthetic\n")
        profile.assert_called_once()
        listen.assert_called_once()
        server.serve_forever.assert_called_once()  # no animation WebPs required for existing fallback
        self.assert_blocked("order-demo.js", "--timeline")
        for name, _mime in host.TIMELINE_ASSETS.values():
            (self.web / name).write_bytes(b"synthetic")
        status, _out, err, profile, listen, server = self.start("--timeline")
        self.assertEqual((status, err), (0, ""))
        profile.assert_called_once()
        self.assertTrue(listen.call_args.args[0].timeline)
        server.serve_forever.assert_called_once()

    def test_help_and_visual_dispatch_do_not_require_pet_files(self):
        (self.web / "index.html").unlink()
        status, out, _err, _profile, listen, _server = self.start("--help")
        self.assertEqual(status, 0)
        self.assertIn("--native", out)
        listen.assert_not_called()
        visual = Mock(return_value=0)
        with (patch.object(sys, "argv", ["host", "--visual", "--help"]),
              patch.dict(sys.modules, {"desktop.control.cli": SimpleNamespace(main=visual)}),
              patch.object(host, "make_server") as listen):
            with self.assertRaises(SystemExit) as exit:
                host.main()
            self.assertEqual(exit.exception.code, 0)
        visual.assert_called_once_with(["--help"])
        listen.assert_not_called()


class WindowsStartupMatrixTest(unittest.TestCase):
    def candidate(self, build, *, arch=True, active=True, env=None, missing=False):
        app = Mock()
        sentinel = object()
        dots = []
        with (patch.object(sys, "platform", "win32"),
              patch.object(sys, "getwindowsversion", create=True,
                           return_value=SimpleNamespace(platform_version=(10, 0, build))),
              patch.object(qa_platform, "windows_native_x64", return_value=arch),
              patch.object(windows_overlay, "_input_desktop_observed", return_value=active),
              patch.dict(os.environ, env or {}, clear=True),
              patch.object(windows_overlay, "prepare_dpi", side_effect=lambda: dots.append("dpi")),
              patch.object(windows_overlay, "_load_qt",
                           return_value=sentinel, side_effect=RuntimeError("Qt / WebEngine") if missing else None) as qt,
              patch.object(windows_overlay, "_run", app)):
            try:
                prepare = windows_overlay.prepare_startup()
            except RuntimeError as exc:
                app.assert_not_called()
                return str(exc), qt.call_count, dots
            app.assert_not_called()
            prepare("synthetic-server")
            app.assert_called_once_with("synthetic-server", qt=sentinel)
            return "ready", qt.call_count, dots

    def test_candidate_build_floor_no_win10_only_ceiling(self):
        for old in (10240, 17134, 17762):
            self.assertEqual(self.candidate(old), ("当前 Qt 原生浮窗候选要求 Windows 10 1809（17763）或更新版本。", 0, []))
        # Runtime checks, not native compatibility certifications.
        for build in (17763, 19045, 22631, 26100):
            self.assertEqual(self.candidate(build), ("ready", 1, ["dpi"]))
        self.assertEqual(self.candidate(19045, env={"QT_QPA_PLATFORM":"windows:darkmode=0"}),
                         ("ready", 1, ["dpi"]))

    def test_wrong_arch_no_input_and_headless_requests_short_circuit_qt(self):
        for inputs, reason in (({"arch": False}, "x64"), ({"active": False}, "接收输入"),
                               ({"env":{"QT_QPA_PLATFORM":"offscreen"}}, "图形后端"),
                               ({"env":{"QT_QPA_PLATFORM":"windows;offscreen"}}, "图形后端"),
                               ({"env":{"QTWEBENGINEPROCESS_PATH":"redacted"}}, "调试或安全")):
            result, qt, calls = self.candidate(19045, **inputs)
            self.assertIn(reason, result)
            self.assertNotIn("redacted", result)
            self.assertEqual((qt, calls), (0, []))
        self.assertEqual(self.candidate(19045, missing=True), ("Qt / WebEngine", 1, ["dpi"]))

    def test_existing_core_app_rejected_without_dpi_or_webengine_load(self):
        core = SimpleNamespace(QCoreApplication=SimpleNamespace(instance=lambda: object()))
        with (patch.object(sys, "platform", "win32"),
              patch.object(sys, "getwindowsversion", create=True,
                           return_value=SimpleNamespace(platform_version=(10,0,19045))),
              patch.object(qa_platform, "windows_native_x64", return_value=True),
              patch.object(windows_overlay, "_input_desktop_observed", return_value=True),
              patch.dict(sys.modules, {"PySide6.QtCore":core}),
              patch.dict(os.environ, clear=True),
              patch.object(windows_overlay, "prepare_dpi") as dpi,
              patch.object(windows_overlay, "_load_qt") as qt):
            with self.assertRaisesRegex(RuntimeError, "已有 Qt 实例"):
                windows_overlay.prepare_startup()
        dpi.assert_not_called()
        qt.assert_not_called()

    def test_dependency_loader_reports_failure_without_raw_path(self):
        original = builtins.__import__
        def importing(name, *args, **kwargs):
            if name.startswith("PySide6"):
                raise OSError("/fake-private-path/runtime")
            return original(name, *args, **kwargs)
        with patch.object(builtins, "__import__", side_effect=importing):
            with self.assertRaisesRegex(RuntimeError, "Qt / WebEngine") as err:
                windows_overlay._load_qt()
        self.assertNotIn("fake-private-path", str(err.exception))


class MacStartupMatrixTest(unittest.TestCase):
    def fake_foundation(self, major):
        term = SimpleNamespace(majorVersion=major)
        return SimpleNamespace(NSProcessInfo=SimpleNamespace(
            processInfo=lambda: SimpleNamespace(operatingSystemVersion=lambda: term)))

    def test_mac13_rejected_before_appkit_and_webkit_import(self):
        original = builtins.__import__
        paths = []
        def importing(name, *args, **kwargs):
            if name in {"Foundation", "AppKit", "WebKit", "objc"}:
                paths.append(name)
            return original(name, *args, **kwargs)
        with (patch.object(sys, "platform", "darwin"),
              patch.dict(sys.modules, {"Foundation":self.fake_foundation(13)}),
              patch.object(builtins, "__import__", side_effect=importing)):
            with self.assertRaisesRegex(RuntimeError, "macOS 14"):
                macos_overlay.prepare_startup()
        self.assertEqual(paths, ["Foundation"])

    def test_mac14_and_newer_preload_no_window_or_server(self):
        appkit = SimpleNamespace(NSPanel=Mock(), NSApplication=Mock())
        webkit = SimpleNamespace(WKWebsiteDataStore=Mock(), WKWebView=Mock())
        objc = SimpleNamespace(protocolNamed=Mock())
        for major in (14, 15, 26):
            foundation = self.fake_foundation(major)
            with (patch.object(sys, "platform", "darwin"),
                  patch.dict(sys.modules, {"Foundation":foundation, "AppKit":appkit, "WebKit":webkit, "objc":objc}),
                  patch.object(macos_overlay, "_run") as run):
                prepare = macos_overlay.prepare_startup()
                run.assert_not_called()
                prepare("synthetic-server")
                run.assert_called_once_with("synthetic-server", A=appkit, F=foundation, W=webkit, objc=objc)
        for item in (appkit.NSPanel, appkit.NSApplication, webkit.WKWebsiteDataStore, webkit.WKWebView, objc.protocolNamed):
            item.assert_not_called()

    def test_macos_foundation_dll_failure_is_fixed_message(self):
        def importing(name, *args, **kwargs):
            raise OSError("/fake-private-path/Foundation")
        with patch.object(sys, "platform", "darwin"):
            # Preload threading before tripping only the Foundation import.
            original = builtins.__import__
            def selective(name, *args, **kwargs):
                return importing(name) if name=="Foundation" else original(name,*args,**kwargs)
            with patch.object(builtins, "__import__", side_effect=selective):
                with self.assertRaisesRegex(RuntimeError, "Foundation") as err:
                    macos_overlay.prepare_startup()
        self.assertNotIn("fake-private-path", str(err.exception))
