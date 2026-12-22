"""Synthetic Win32 preflight contracts; no native apps, windows or microphone."""
import builtins
import ctypes as C
from ctypes import wintypes as W
import io
import json
import sys
from types import ModuleType, SimpleNamespace
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from . import qa_preflight as p, qa_platform
from ..smoke import qt_source


def _modules():
    def forbidden(*_a, **_k):
        raise AssertionError("preflight called COM or a typelib method")
    c=ModuleType("comtypes")
    for name in ("CoInitializeEx","CoUninitialize","CoCreateInstance","GUID"):
        setattr(c,name,forbidden)
    c.COINIT_MULTITHREADED=0
    c.CLSCTX_INPROC_SERVER=1
    u=ModuleType("comtypes.gen.UIAutomationClient")
    u.IUIAutomation2=u.IUIAutomationTextPattern=forbidden
    return {c.__name__:c,u.__name__:u}


class ReportTests(unittest.TestCase):
    def _ready(self, **kwargs):
        return p.engineering_preflight(**{
            "_platform":"win32","_os_name":lambda:"Windows",
            "_identity":lambda:{"os":"Windows","architecture":"amd64","version":"10.0.19045","product":"Professional"},
            "_windows":lambda:SimpleNamespace(ordinary_primary_token=lambda:True,active_console_input=lambda:True),
            "_qt":lambda:{"pyside":"6.8.3","qt":"6.8.3","webengine":"6.8.3","chromium":"130.0.6723.31",
                           "applicationPlatform":"not-started"},
            "_loaded":_modules(), "_environment":{}, **kwargs})

    def test_native_identity_disambiguates_server_and_x64_on_arm(self):
        for product_type,install,process_machine,native_machine,edition,arch in (
            (1,"Client",0,0x8664,"Professional","amd64"),
            (3,"Client",0,0x8664,"server-or-unknown","amd64"),
            (1,"Server Core",0,0x8664,"server-or-unknown","amd64"),
            (1,"Client",0x8664,0xaa64,"Professional","unsupported-or-emulated"),
        ):
            with self.subTest((product_type,install,process_machine,native_machine)):
                v=SimpleNamespace(platform_version=(10,0,19045),product_type=product_type)
                def wow(_proc,own,native):
                    C.cast(own,C.POINTER(C.c_ushort)).contents.value=process_machine
                    C.cast(native,C.POINTER(C.c_ushort)).contents.value=native_machine
                    return 1
                k=SimpleNamespace(GetCurrentProcess=lambda:10,IsWow64Process2=wow)
                import contextlib
                import sys
                def registry(_root,_key):
                    return contextlib.nullcontext(object())
                reg=SimpleNamespace(HKEY_LOCAL_MACHINE=1,OpenKey=registry,
                    QueryValueEx=lambda _,label:({"EditionID":"Professional","InstallationType":install}[label],1))
                with patch.object(qa_platform,"sys",SimpleNamespace(platform="win32",getwindowsversion=lambda:v)), \
                     patch.dict(sys.modules,{"winreg":reg}), patch.object(C,"WinDLL",return_value=k,create=True):
                    facts=qa_platform.windows_client_identity()
                self.assertEqual((facts["product"],facts["architecture"]),(edition,arch))

    def test_observed_all_prerequisites_is_never_effect_permission(self):
        report=self._ready()
        self.assertTrue(report["prerequisitesObserved"])
        self.assertEqual(report["missing"],[])
        self.assertFalse(report["nativeWritesEnabled"])
        self.assertFalse(report["nativeEditorObserved"])
        self.assertFalse(report["nativeForegroundObserved"])
        self.assertEqual(report["qtApplicationPlatform"],"not-started")
        self.assertTrue(report["checks"]["qtPlatformNotBlocked"])

    def test_wrong_client_server_emulation_or_newer_never_touches_windows_session(self):
        def fail():
            raise AssertionError("unsupported Windows should not inspect session")
        for os_name,arch,version,edition in (
            ("Windows","amd64","10.0.20348","server-or-unknown"),
            ("Windows","x86","10.0.19045","Core"),
            ("Windows","amd64","10.0.22631","Professional"),
            ("Windows","amd64","10.0.17134","Core"),
            ("Windows","unsupported-or-emulated","10.0.19045","Professional"),
        ):
            with self.subTest((os_name,arch,version,edition)):
                report=self._ready(_identity=lambda:dict(os=os_name,architecture=arch,version=version,product=edition),
                                   _windows=fail)
                self.assertFalse(report["checks"]["supportedWindows10Client"])
                self.assertFalse(report["nativeWritesEnabled"])

    def test_linux_without_preloaded_uia_reports_separate_missing_reasons(self):
        def fail():raise AssertionError("must not touch Win32 on Linux")
        report=self._ready(_platform="linux",_os_name=lambda:"Linux",_identity=fail,_windows=fail,_loaded={})
        self.assertIn("windows-client-required",report["missing"])
        self.assertIn("trusted-comtypes-not-preloaded",report["missing"])
        self.assertIn("trusted-uia-type-library-not-preloaded",report["missing"])
        self.assertTrue(report["checks"]["qtWebEngineRuntime"])
        self.assertFalse(report["prerequisitesObserved"])

    def test_invalid_qt_and_preloaded_symbols_cannot_be_success(self):
        loaded=_modules()
        loaded["comtypes"].COINIT_MULTITHREADED=1
        r=self._ready(_qt=lambda:{"pyside":"6.8.3","qt":"6.8.3","webengine":"6.9.0","chromium":"130.0.6723.31"},
                      _loaded=loaded)
        self.assertIn("pyside-qt-webengine-6-8-runtime-not-confirmed",r["missing"])
        self.assertIn("trusted-preloaded-uia-symbols-invalid",r["missing"])
        self.assertFalse(r["nativeWritesEnabled"])

    def test_compatible_qt_versions_do_not_qualify_offscreen_or_plugin_fallback(self):
        for value in ("offscreen","minimal","windows;offscreen","windows:fontengine=freetype"):
            with self.subTest(value=value):
                report=self._ready(_environment={"QT_QPA_PLATFORM":value})
                self.assertTrue(report["checks"]["qtWebEngineRuntime"])
                self.assertFalse(report["checks"]["qtPlatformNotBlocked"])
                self.assertIn("native-windows-qt-platform-required",report["missing"])
                self.assertFalse(report["prerequisitesObserved"])
                self.assertFalse(report["nativeWritesEnabled"])

    def test_live_non_windows_qt_backend_is_a_distinct_blocker(self):
        for backend, code in (
                ("not-windows","existing-qt-application-is-not-native-windows"),
                ("unrecognized-backend","qt-application-platform-not-confirmed")):
            with self.subTest(backend=backend):
                report=self._ready(_environment={"QT_QPA_PLATFORM":"windows"},
                    _qt=lambda:{"pyside":"6.8.3","qt":"6.8.3","webengine":"6.8.3","chromium":"130.0.6723.31",
                                "applicationPlatform":backend})
                self.assertTrue(report["checks"]["qtWebEngineRuntime"])
                self.assertFalse(report["checks"]["qtPlatformNotBlocked"])
                self.assertFalse(report["prerequisitesObserved"])
                self.assertFalse(report["nativeForegroundObserved"])
                self.assertIn(code,report["missing"])

    def test_external_plugin_or_renderer_override_never_imports_qt_or_echoes_path(self):
        for key, code in (
                ("QT_PLUGIN_PATH","qt-platform-plugin-search-overridden"),
                ("QT_QPA_PLATFORM_PLUGIN_PATH","qt-platform-plugin-search-overridden"),
                ("QTWEBENGINEPROCESS_PATH","qt-webengine-startup-overridden"),
                ("QTWEBENGINE_REMOTE_DEBUGGING","qt-webengine-startup-overridden")):
            with self.subTest(key=key):
                never_load=lambda:self.fail("Qt dependency must not be loaded with external overrides")
                report=self._ready(_qt=never_load,_environment={key:"private-install-path"})
                self.assertEqual(report["qtRuntime"],{})
                self.assertEqual(report["qtApplicationPlatform"],"not-checked")
                self.assertIn(code,report["missing"])
                self.assertFalse(report["checks"]["qtPlatformNotBlocked"])
                self.assertFalse(report["prerequisitesObserved"])
                self.assertFalse(report["nativeWritesEnabled"])
                self.assertNotIn("private-install-path",json.dumps(report))

    def test_live_qt_app_does_not_load_missing_webengine_after_startup(self):
        current=object()
        class ExistingApp:
            def thread(self):return current
            def platformName(self):return "offscreen"

        fake=ModuleType("PySide6")
        fake.__version__="6.8.3"
        fake.QtCore=SimpleNamespace(QCoreApplication=SimpleNamespace(instance=ExistingApp),
            QThread=SimpleNamespace(currentThread=lambda:current),qVersion=lambda:"6.8.3")
        fake.QtWidgets=SimpleNamespace(QApplication=ExistingApp)
        imp=builtins.__import__
        def monitored(name,*args,**kwargs):
            if name=="PySide6" and len(args)>=3 and any(
                    n.startswith("QtWebEngine") for n in args[2] or ()):
                self.fail("cannot import WebEngine after a QApplication exists")
            return imp(name,*args,**kwargs)
        with patch.dict(sys.modules,{"PySide6":fake}), patch.object(builtins,"__import__",monitored):
            sys.modules.pop("PySide6.QtWebEngineCore",None)
            sys.modules.pop("PySide6.QtWebEngineWidgets",None)
            report=self._ready(_qt=p._qt_versions)
        self.assertEqual(report["qtApplicationPlatform"],"not-windows")
        self.assertIn("existing-qt-application-is-not-native-windows",report["missing"])
        self.assertIn("qt-webengine-not-preloaded-in-live-application",report["missing"])
        self.assertFalse(report["prerequisitesObserved"])
        self.assertFalse(report["nativeWritesEnabled"])

    def test_live_qcore_or_other_gui_thread_cannot_claim_native_application(self):
        current=object()
        class PlainCore:
            def thread(self):return current
        class WidgetApp:
            def thread(self):return object()
            def platformName(self):
                raise AssertionError("wrong caller thread must not query Qt platformName")

        for app in (PlainCore(),WidgetApp()):
            with self.subTest(app=type(app).__name__):
                fake=ModuleType("PySide6")
                fake.__version__="6.8.3"
                fake.QtCore=SimpleNamespace(QCoreApplication=SimpleNamespace(instance=lambda:app),
                    QThread=SimpleNamespace(currentThread=lambda:current),qVersion=lambda:"6.8.3")
                fake.QtWidgets=SimpleNamespace(QApplication=WidgetApp)
                imp=builtins.__import__
                def monitored(name,*args,**kwargs):
                    if name=="PySide6" and len(args)>=3 and any(
                            n.startswith("QtWebEngine") for n in args[2] or ()):
                        self.fail("must not import a renderer through a live Qt application")
                    return imp(name,*args,**kwargs)
                with patch.dict(sys.modules,{"PySide6":fake}), patch.object(builtins,"__import__",monitored):
                    sys.modules.pop("PySide6.QtWebEngineCore",None)
                    sys.modules.pop("PySide6.QtWebEngineWidgets",None)
                    report=self._ready(_qt=p._qt_versions)
                self.assertEqual(report["qtApplicationPlatform"],"unknown")
                self.assertIn("qt-application-platform-not-confirmed",report["missing"])
                self.assertFalse(report["nativeForegroundObserved"])
                self.assertFalse(report["nativeWritesEnabled"])

    def test_existing_engineering_cli_preflight_exits_before_qt_window_or_registry(self):
        stdout=io.StringIO()
        with patch.object(qt_source,"_runtime",side_effect=AssertionError("cannot create Qt view")), \
             patch.object(p,"engineering_preflight",return_value=self._ready()) as collect, redirect_stdout(stdout):
            self.assertEqual(qt_source.main(["--confirm-source-only","--guarded-notepad","--preflight"]),0)
        collect.assert_called_once_with()
        self.assertFalse(json.loads(stdout.getvalue())["nativeWritesEnabled"])


class NativeProbeTests(unittest.TestCase):
    def test_only_same_current_interactive_console_accepted(self):
        for initial,connect,transport,hd,after,expected in (
            (5,0,0,(101,101),5,True),(5,4,0,(101,101),5,False),(5,0,2,(101,101),5,False),
            (None,0,0,(101,101),5,False),(5,0,0,(None,None),5,False),(5,0,0,(101,202),5,False),
            (5,0,0,(101,101),6,False),(5,None,0,(101,101),5,False),
        ):
            with self.subTest(case=(initial,connect,transport,hd,after)):
                api=p._LocalWin32.__new__(p._LocalWin32)
                consoles,desks=iter((initial,after)),iter(hd)
                api._own_console=lambda:next(consoles)
                api._own_wts_value=lambda field,ctype:{8:connect,16:transport}[field]
                api._input=lambda tid:next(desks)
                self.assertIs(api.active_console_input(),expected)

    def test_own_wts_query_uses_current_session_only_and_releases_buffer(self):
        api=p._LocalWin32.__new__(p._LocalWin32)
        value=C.c_uint16(0)
        frees=[]
        api._free=lambda pointer:frees.append(pointer.value)
        def query(server,session,field,result,returned):
            self.assertIsNone(server)
            self.assertEqual((session,field),(0xffffffff,16))
            C.cast(result,C.POINTER(W.HANDLE)).contents.value=C.addressof(value)
            C.cast(returned,C.POINTER(p._U32)).contents.value=C.sizeof(value)
            return 1
        api._query=query
        self.assertEqual(api._own_wts_value(16,C.c_uint16),0)
        self.assertIsNone(api._own_wts_value(16,p._U32))
        self.assertEqual(frees,[C.addressof(value)]*2)

    def test_normal_token_and_negative_admin_elevation_or_uiaccess(self):
        for type_,elevation,access,admin,error,expected in (
            (1,0,0,0,1008,True),(3,0,0,0,1008,False),(1,1,0,0,1008,False),
            (1,0,1,0,1008,False),(1,0,0,1,1008,False),(1,0,0,0,5,False),
        ):
            with self.subTest(case=(type_,elevation,access,admin,error)):
                a=p._LocalWin32.__new__(p._LocalWin32)
                a._thread=lambda:20
                a._current=lambda:30
                a._error=lambda:error
                a._thread_token=lambda thread,rights,as_self,dest:0
                closed=[]
                a._close=lambda h:closed.append(h.value)
                a._token_value=lambda token,field:{18:type_,20:elevation,26:access}[field]
                def open_process(process,rights,dest):
                    self.assertEqual((process,rights),(30,8))
                    C.cast(dest,C.POINTER(W.HANDLE)).contents.value=40
                    return 1
                def member(token,sid,dest):
                    self.assertIsNone(token)
                    C.cast(dest,C.POINTER(p._I32)).contents.value=admin
                    return 1
                a._process_token=open_process
                a._member=member
                a._sid=lambda key,domain,sid,size:key==26 and domain is None
                self.assertIs(a.ordinary_primary_token(),expected)
                self.assertEqual(closed,[40] if error==1008 else [])


if __name__=="__main__":
    unittest.main()
