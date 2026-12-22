"""Read-only prerequisites for the guarded Qt/Notepad engineering runner.

No window discovery, new window, editor, microphone, COM activation or
host provisioning. Reports are diagnostic; they never enable writes.
"""
from __future__ import annotations

import ctypes as C
from ctypes import wintypes as W
import platform
import os
import re
import sys
import threading

from .qa_platform import windows_client_identity, windows_matrix_cell
from .workflow_qt_foreground import _Win32Reader
from ..execution.workflow_notepad import _preloaded_uia_symbols


_U32, _I32 = C.c_uint32, C.c_int32
_PU32, _PI32 = C.POINTER(_U32), C.POINTER(_I32)
_PHANDLE = C.POINTER(W.HANDLE)
_CURRENT_SESSION = 0xffffffff
_WTS_CONNECT_STATE = 8
_WTS_CLIENT_PROTOCOL = 16
_WIN_BUILTIN_ADMINS = 26
_TOKEN_QUERY = 8
_TOKEN_ELEVATION_TYPE, _TOKEN_ELEVATION, _TOKEN_UI_ACCESS = 18,20,26
_ERROR_NO_TOKEN = 1008
_QT8 = re.compile(r"6\.8\.[0-9]+\Z")
_ENGINE_NUMBER = re.compile(r"[0-9]+(?:\.[0-9]+){2,4}\Z")
_BACKEND_VALUES = frozenset(("not-started","windows","not-windows","unknown"))
_PLUGIN_PATH_ENV = ("QT_PLUGIN_PATH","QT_QPA_PLATFORM_PLUGIN_PATH")
_WEBENGINE_OVERRIDE_ENV = ("QTWEBENGINE_REMOTE_DEBUGGING","QTWEBENGINE_DISABLE_SANDBOX",
                           "QTWEBENGINE_CHROMIUM_FLAGS","QTWEBENGINEPROCESS_PATH")
# Reparse point, offline, recall on open/data access (WinNT.h).
_NO_MODEL_ATTRIBUTES = 0x400 | 0x1000 | 0x40000 | 0x400000


def _api(dll, name, result, *args):
    fn = getattr(dll,name)
    fn.restype,fn.argtypes = result,args
    return fn


class _LocalWin32:
    """Only the caller's own primary token and current local session."""
    def __init__(self, kernel, advapi, wts, user, last_error):
        self._current = _api(kernel,"GetCurrentProcess",W.HANDLE)
        self._pid = _api(kernel,"GetCurrentProcessId",_U32)
        self._thread = _api(kernel,"GetCurrentThread",W.HANDLE)
        self._close = _api(kernel,"CloseHandle",_I32,W.HANDLE)
        self._session = _api(kernel,"ProcessIdToSessionId",_I32,_U32,_PU32)
        self._console = _api(kernel,"WTSGetActiveConsoleSessionId",_U32)
        self._query = _api(wts,"WTSQuerySessionInformationW",_I32,W.HANDLE,_U32,_I32,_PHANDLE,_PU32)
        self._free = _api(wts,"WTSFreeMemory",None,W.HANDLE)
        self._process_token = _api(advapi,"OpenProcessToken",_I32,W.HANDLE,_U32,_PHANDLE)
        self._thread_token = _api(advapi,"OpenThreadToken",_I32,W.HANDLE,_U32,_I32,_PHANDLE)
        self._info = _api(advapi,"GetTokenInformation",_I32,W.HANDLE,_I32,C.c_void_p,_U32,_PU32)
        self._sid = _api(advapi,"CreateWellKnownSid",_I32,_I32,C.c_void_p,C.c_void_p,_PU32)
        self._member = _api(advapi,"CheckTokenMembership",_I32,W.HANDLE,C.c_void_p,_PI32)
        self._input = _Win32Reader(user)._input_desktop
        self._error = last_error

    def _own_console(self):
        own_id = _U32(0)
        if not self._session(self._pid(),C.byref(own_id)):
            return None
        active_id = self._console()
        return own_id.value if own_id.value == active_id and 0 < active_id < _CURRENT_SESSION else None

    def _own_wts_value(self, field, ctype):
        # Fixed current session, local server only. Never query usernames,
        # identities, arbitrary server/session IDs or remote endpoints.
        mem,size = W.HANDLE(),_U32()
        ok = self._query(None,_CURRENT_SESSION,field,C.byref(mem),C.byref(size))
        try:
            if not ok or not mem.value or size.value != C.sizeof(ctype):
                return None
            return C.cast(mem,C.POINTER(ctype)).contents.value
        finally:
            if ok and mem.value:
                self._free(mem)

    def _token_value(self, token, field):
        value,length = _U32(),_U32()
        if (not self._info(token,field,C.byref(value),C.sizeof(value),C.byref(length))
                or length.value!=C.sizeof(value)):
            return None
        return value.value

    def ordinary_primary_token(self):
        impersonation=W.HANDLE()
        if self._thread_token(self._thread(),_TOKEN_QUERY,1,C.byref(impersonation)):
            if impersonation.value:self._close(impersonation)
            return False
        if self._error()!=_ERROR_NO_TOKEN:
            return False
        token=W.HANDLE()
        if not self._process_token(self._current(),_TOKEN_QUERY,C.byref(token)) or not token.value:
            return False
        try:
            if (self._token_value(token,_TOKEN_ELEVATION_TYPE)!=1
                    or self._token_value(token,_TOKEN_ELEVATION)!=0
                    or self._token_value(token,_TOKEN_UI_ACCESS)!=0):
                return False
            sid_size=_U32(68)  # SECURITY_MAX_SID_SIZE, not supplied by the caller
            sid=C.create_string_buffer(sid_size.value)
            if not self._sid(_WIN_BUILTIN_ADMINS,None,sid,C.byref(sid_size)) or not 0<sid_size.value<=len(sid):
                return False
            enabled=_I32(-1)
            # No impersonation token above; NULL checks the effective local
            # token. SID never leaves this process/report.
            return bool(self._member(None,sid,C.byref(enabled))) and enabled.value==0
        finally:
            self._close(token)

    def active_console_input(self):
        console=self._own_console()
        if console is None:
            return False
        # Borrowed handle only; query our own thread, never open/switch desktop.
        own_tid=threading.get_native_id()
        desktop=self._input(own_tid)
        if (desktop is None or self._own_wts_value(_WTS_CONNECT_STATE,_I32)!=0
                or self._own_wts_value(_WTS_CLIENT_PROTOCOL,C.c_uint16)!=0):
            return False
        return self._input(own_tid)==desktop and self._own_console()==console


def _local_win32():
    dll = lambda name:C.WinDLL(name,use_last_error=True)
    return _LocalWin32(dll("kernel32"),dll("advapi32"),dll("wtsapi32"),dll("user32"),C.get_last_error)


def _qt_versions():
    import PySide6
    from PySide6 import QtCore, QtWidgets
    # No QApplication/profile/view/web renderer created in this preflight.
    # platformName() on a live app is stronger than a version or a default
    # plugin name inferred before Qt starts. Never inspect any Qt window.
    app=QtCore.QCoreApplication.instance()
    if app is None:
        backend="not-started"
    elif (not isinstance(app,QtWidgets.QApplication)
          or QtCore.QThread.currentThread()!=app.thread()):
        backend="unknown"
    else:
        backend="windows" if app.platformName()=="windows" else "not-windows"
    found={"pyside":PySide6.__version__,"qt":QtCore.qVersion(),"applicationPlatform":backend}
    if app is None:
        try:
            from PySide6 import QtWebEngineCore, QtWebEngineWidgets
        except (ImportError,OSError,RuntimeError,AttributeError):
            return found
    else:
        # First WebEngine import can alter Qt startup attributes. The
        # read-only preflight only inspects modules already in this
        # process; presence does not prove when they were loaded.
        QtWebEngineCore=sys.modules.get("PySide6.QtWebEngineCore")
        QtWebEngineWidgets=sys.modules.get("PySide6.QtWebEngineWidgets")
        if QtWebEngineCore is None or QtWebEngineWidgets is None:
            return {**found,"needsQtWebEnginePreload":True}
    if callable(getattr(QtWebEngineWidgets,"QWebEngineView",None)):
        try:
            found.update(webengine=QtWebEngineCore.qWebEngineVersion(),
                         chromium=QtWebEngineCore.qWebEngineChromiumVersion())
        except (OSError,RuntimeError,AttributeError,TypeError):
            pass
    return found


def _supported_windows_client(facts, *, owned_preview):
    cell=windows_matrix_cell(facts["architecture"],facts["version"],facts["product"])
    return (facts["os"]=="Windows" and cell is not None
            and (owned_preview or cell.startswith("windows10-")))


def bind_owned_preview_console(*, _platform=sys.platform, _identity=windows_client_identity,
                               _windows=_local_win32, _environment=None):
    """Return a live local-console check for this dedicated QA entry, or deny.

    No QApplication, external window, model or input device is touched.
    Rechecking uses only the existing current-thread/current-session Win32 probes.
    """
    environment=os.environ if _environment is None else _environment
    if (_platform!="win32" or environment.get("QT_QPA_PLATFORM","") not in ("","windows")
            or any(k in environment for k in (*_PLUGIN_PATH_ENV,*_WEBENGINE_OVERRIDE_ENV))):
        return None
    try:
        if not _supported_windows_client(_identity(),owned_preview=True):
            return None
        local=_windows()
    except (KeyError,TypeError,RuntimeError,OSError,AttributeError,ValueError):
        return None

    def current():
        try:
            return (local.ordinary_primary_token() is True
                    and local.active_console_input() is True)
        except (TypeError,RuntimeError,OSError,AttributeError,ValueError):
            return False

    return current if current() else None


def _source_host_prerequisites(platform_key, os_name, identity, windows, qt_versions,
                               environment, *, owned_preview=False):
    """Shared observations; a Win11 Qt fixture is not a Win10 Notepad result."""
    missing=[]
    facts={"os":os_name(),"architecture":"unknown","version":"unknown","product":"unknown"}
    client=ordinary=interactive=False
    if platform_key!="win32":
        missing.append("windows-client-required")
    else:
        try:
            facts=identity()
            client=_supported_windows_client(facts,owned_preview=owned_preview)
        except (KeyError,TypeError,RuntimeError,OSError,AttributeError,ValueError):
            client=False
        if not client:
            missing.append("supported-native-x64-win10-11-home-pro-client-required" if owned_preview else
                           "supported-native-x64-win10-home-pro-client-required")
        else:
            try:
                machine=windows()
            except (OSError,RuntimeError,AttributeError):
                machine=None
            if machine is not None:
                try:
                    ordinary=machine.ordinary_primary_token() is True
                except Exception:
                    pass
                try:
                    interactive=machine.active_console_input() is True
                except Exception:
                    pass
    if not ordinary:
        missing.append("ordinary-non-elevated-no-uiaccess-token-not-confirmed")
    if not interactive:
        missing.append("own-active-local-console-with-input-not-confirmed")

    wrong_requested_backend=environment.get("QT_QPA_PLATFORM","") not in ("","windows")
    plugin_override=any(k in environment for k in _PLUGIN_PATH_ENV)
    webengine_override=any(k in environment for k in _WEBENGINE_OVERRIDE_ENV)
    if wrong_requested_backend:
        missing.append("native-windows-qt-platform-required")
    if plugin_override:
        missing.append("qt-platform-plugin-search-overridden")
    if webengine_override:
        missing.append("qt-webengine-startup-overridden")

    # Never import Qt modules to check runtime versions when this process's
    # plugin search / renderer options are externally redirected. Report
    # only fixed codes; do not echo environment paths or switches.
    qt={}
    backend="not-checked"
    needs_webengine_preload=False
    can_read_qt = not (plugin_override or webengine_override)
    if owned_preview:
        # Diagnose the platform first. Never touch Qt when the console or
        # account cannot be confirmed, or a non-native backend is requested.
        can_read_qt = can_read_qt and client and ordinary and interactive and not wrong_requested_backend
    if can_read_qt:
        backend="unknown"
        try:
            raw=qt_versions()
            qt={k:v for k,pat in (("pyside",_ENGINE_NUMBER),("qt",_ENGINE_NUMBER),
                                  ("webengine",_ENGINE_NUMBER),("chromium",_ENGINE_NUMBER))
                if type(v:=raw.get(k)) is str and pat.fullmatch(v)}
            status=raw.get("applicationPlatform")
            needs_webengine_preload=raw.get("needsQtWebEnginePreload") is True
            if type(status) is str and status in _BACKEND_VALUES:
                backend=status
        except (ImportError,OSError,RuntimeError,AttributeError,TypeError,ValueError):
            qt={}
        if backend=="not-windows":
            missing.append("existing-qt-application-is-not-native-windows")
        elif backend=="unknown":
            missing.append("qt-application-platform-not-confirmed")
    qt_ready=all(_QT8.fullmatch(qt.get(k,"")) for k in ("pyside","qt","webengine")) and "chromium" in qt
    if needs_webengine_preload:
        missing.append("qt-webengine-not-preloaded-in-live-application")
    elif not qt_ready and can_read_qt:
        missing.append("pyside-qt-webengine-6-8-runtime-not-confirmed")
    qt_platform_not_blocked=(backend in ("not-started","windows") and not wrong_requested_backend
                             and not plugin_override and not webengine_override)

    checks={"supportedWindowsClient":client,"ordinaryPrimaryToken":ordinary,
            "activeOwnConsoleInput":interactive,"qtWebEngineRuntime":qt_ready,
            "qtPlatformNotBlocked":qt_platform_not_blocked}
    return facts, qt, backend, checks, missing


def engineering_preflight(*, _platform=sys.platform, _os_name=platform.system,
                          _identity=windows_client_identity, _windows=_local_win32,
                          _qt=_qt_versions, _loaded=None, _environment=None):
    """Fixed inspection only; underscore dependencies are synthetic test seams."""
    loaded=sys.modules if _loaded is None else _loaded
    environment=dict(os.environ if _environment is None else _environment)
    facts, qt, backend, checks, missing = _source_host_prerequisites(
        _platform, _os_name, _identity, _windows, _qt, environment)
    checks = {"supportedWindows10Client":checks.pop("supportedWindowsClient"),**checks}
    c,u=loaded.get("comtypes"),loaded.get("comtypes.gen.UIAutomationClient")
    uia_ready=False
    if c is None or u is None:
        if c is None:missing.append("trusted-comtypes-not-preloaded")
        if u is None:missing.append("trusted-uia-type-library-not-preloaded")
    else:
        try:
            _preloaded_uia_symbols(c,u)
            uia_ready=True
        except (RuntimeError,TypeError,AttributeError):
            missing.append("trusted-preloaded-uia-symbols-invalid")
    return {"kind":"guarded-notepad-read-only-preflight", "platform":facts, "qtRuntime":qt,
            "qtApplicationPlatform":backend,
            "checks":{**checks,"preloadedUiaSymbols":uia_ready},
            "prerequisitesObserved":not missing, "missing":missing,
            "nativeWritesEnabled":False,"nativeEditorObserved":False,"nativeForegroundObserved":False,
            "qualification":"separate-authorized-interactive-win10-editor-test-still-required"}


def _known_resident_path(path):
    return (getattr(path.lstat(),"st_file_attributes",0) & _NO_MODEL_ATTRIBUTES) == 0


def _preview_model_preflight(model_dir):
    # The existing ASR verifier controls path and fixed assets. Do not
    # instantiate LocalASR, import a recognition engine, or open a device.
    from pathlib import Path
    from importlib.metadata import version
    from ..voice import local_asr

    storage = hashes = engine = False
    try:
        root = Path(model_dir).expanduser().absolute()
        local_asr._check_local_root(root)
        # A local drive alone does not rule out a cloud placeholder. Screen
        # known storage metadata for directories and both exact files before
        # opening even the first one; do not replace the existing SHA check.
        if (all(_known_resident_path(part) for part in (*reversed(root.parents),root))
                and not root.is_symlink() and root.is_dir()):
            storage = True
            paths = [(root / name,size,digest) for name,(size,digest) in local_asr.MODEL_FILES.items()]
            if all(_known_resident_path(path) for path,_,_ in paths):
                for path,size,digest in paths:
                    local_asr._local_file(path,size,digest)
                hashes = True
    except (OSError, RuntimeError, TypeError, ValueError):
        # Exception strings may embed a directory or filename.
        pass
    try:
        engine = (version("sherpa-onnx") == local_asr.ENGINE_VERSION and
                  bool(version("numpy")))
    except (OSError, RuntimeError, TypeError, ValueError, ImportError):
        pass
    return storage, hashes, engine


def owned_preview_preflight(model_dir=None, *, _platform=sys.platform, _os_name=platform.system,
                            _identity=windows_client_identity, _windows=_local_win32,
                            _qt=_qt_versions, _inspect_assets=_preview_model_preflight,
                            _environment=None):
    """Diagnostic only for the two-window QA; not an authority or a model load."""
    environment=dict(os.environ if _environment is None else _environment)
    facts, qt, backend, checks, missing = _source_host_prerequisites(
        _platform, _os_name, _identity, _windows, _qt, environment, owned_preview=True)
    if backend == "windows":
        # This command is specifically a pre-GUI check. Unlike the existing
        # guarded report, it cannot claim a ready preflight on an existing app.
        checks["qtPlatformNotBlocked"] = False
        missing.append("preview-preflight-requires-no-live-qt-application")
    storage = hashes = engine = None
    if model_dir is not None and all(checks.get(k) for k in
            ("supportedWindowsClient", "ordinaryPrimaryToken", "activeOwnConsoleInput")):
        storage, hashes, engine = _inspect_assets(model_dir)
        if storage is not True:
            missing.append("pinned-local-model-directory-not-confirmed")
        if hashes is not True:
            missing.append("pinned-model-file-hashes-not-confirmed")
        if engine is not True:
            missing.append("pinned-asr-package-metadata-not-confirmed")
    return {"kind":"owned-qt-two-window-read-only-preflight","platform":facts,
            "qtRuntime":qt,"qtApplicationPlatform":backend,"checks":checks,
            "voice":{"requested":model_dir is not None,"localModelDirectory":storage,
                     "fixedFileHashes":hashes,"asrPackageMetadata":engine},
            "prerequisitesObserved":not missing,"missing":missing,
            "nativeForegroundObserved":False,"guiInitialized":False,
            "microphoneChecked":False,"recognizerInitialized":False,"nativeWritesEnabled":False}
