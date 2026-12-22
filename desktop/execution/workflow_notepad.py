"""Opt-in, read-only prototype for one host-attested hidden Win10 draft.

No default wiring. Neither this module nor its tests launch Notepad, write it,
reveal it, grant permissions, close it, or discover an editor. A future guarded
writer must supply trusted in-process attestation while its own new Notepad is
still hidden, then consume the observation before separately deciding to reveal.
"""
from __future__ import annotations

from contextlib import contextmanager
import ctypes as C
from ctypes import wintypes as W
from dataclasses import dataclass,field,replace
from hashlib import sha256
from pathlib import PureWindowsPath
import re
import secrets
import subprocess
import sys
import threading
import time
from types import ModuleType
import weakref

from .editor_draft import canonical_text
from .native_notepad import CAPTIONS, MAX_WIRE_UTF16, _OSVersion
from .workflow import EditorReading

_TOKEN = re.compile(r"editor-[0-9a-f]{40}\Z")
_TAG = "Notepad"
_LEASE_S = 2.5
_TEXT_CAP = MAX_WIRE_UTF16+1
_APP_MODEL_NO_PACKAGE = 15700
_WAIT_TIMEOUT = 258


@dataclass(frozen=True,slots=True)
class OwnedDraftAttestation:
    """Trusted host/writer only, never built from model, browser or API input.

    child is the actual retained Popen the authorized writer created; the HWNDs
    are the actual already-bound root and Edit. draft is the approved expected
    text, not provider output. The caller vouches for new/hidden/no existing
    user document and must bypass the old writer's auto-reveal paths.
    """
    child: subprocess.Popen = field(repr=False)
    root: int = field(repr=False)
    edit: int = field(repr=False)
    initial_caption: str = field(repr=False)
    draft: str = field(repr=False)


@dataclass(frozen=True,slots=True)
class _Binding:
    handle: int = field(repr=False)
    pid: int = field(repr=False)
    created: int = field(repr=False)
    root: int = field(repr=False)
    edit: int = field(repr=False)
    tid: int = field(repr=False)
    title: str = field(repr=False)
    runtime: tuple[int,...] = field(default=(),repr=False)
    prewrite_empty: bool = False


@dataclass(frozen=True,slots=True)
class _Lease:
    token: str = field(repr=False)
    binding: _Binding = field(repr=False)
    digest: bytes = field(repr=False)
    expires: float
    generation: object = field(repr=False)
    cancelled: object = field(repr=False)
    prewrite_empty: bool = False


@dataclass(frozen=True,slots=True)
class _UiaRuntime:
    initialize: object = field(repr=False)
    uninitialize: object = field(repr=False)
    create: object = field(repr=False)
    clsid: object = field(repr=False)
    automation: object = field(repr=False)
    text_pattern: object = field(repr=False)
    inproc: int
    mta: int


def _preloaded_uia_symbols(comtypes_module,uia_type_library):
    """Validate concrete preloaded symbols without creating any COM object."""
    if not isinstance(comtypes_module,ModuleType) or not isinstance(uia_type_library,ModuleType):
        raise RuntimeError("trusted preloaded COM and UIA modules are required")
    c,u=vars(comtypes_module),vars(uia_type_library)
    try:
        init,uninit,create,guid=(c[k] for k in ("CoInitializeEx","CoUninitialize","CoCreateInstance","GUID"))
        auto,text=(u[k] for k in ("IUIAutomation2","IUIAutomationTextPattern"))
        mta,inproc=c["COINIT_MULTITHREADED"],c["CLSCTX_INPROC_SERVER"]
    except KeyError:
        raise RuntimeError("trusted preloaded UIA symbols are unavailable") from None
    if (not all(callable(fn) for fn in (init,uninit,create,guid,auto,text))
            or type(mta) is not int or mta!=0 or type(inproc) is not int or inproc!=1):
        raise RuntimeError("invalid COM setup capabilities")
    return init,uninit,create,guid,auto,text,inproc,mta


def _preloaded_uia(comtypes_module,uia_type_library):
    """Capture only existing concrete symbols; never import or generate a typelib."""
    init,uninit,create,guid,auto,text,inproc,mta=_preloaded_uia_symbols(comtypes_module,uia_type_library)
    return _UiaRuntime(init,uninit,create,guid("{FF48DBA4-60EF-4201-AA87-54103EEF594E}"),
                       auto,text,inproc,mta)


class HiddenNotepadObserver:
    """Keep this scoped, private object per guarded host workflow.

    All verified identity lives in-process; neither a PID, HWND, expected body,
    nor the process handle appears in the capability or anywhere public.
    """
    def __init__(self,*,comtypes_module=None,uia_type_library=None):
        if sys.platform!="win32":
            raise RuntimeError("需要 Windows 原生观察器。")
        runtime=_preloaded_uia(comtypes_module,uia_type_library)
        self._initialize(_WindowsReadOnly(runtime))

    def _initialize(self, backend, *, clock=time.monotonic, timer=threading.Timer):
        self._backend=backend
        self._clock=clock
        self._timer_factory=timer
        self._lock=threading.Lock()
        self._generation=object()
        self._lease=None
        self._timer=None
        self._inflight=False
        self._used=weakref.WeakSet()

    @staticmethod
    def _valid_request(d,approved,cancelled):
        return (approved is True and type(d) is OwnedDraftAttestation and callable(cancelled)
                and type(d.root) is int and type(d.edit) is int and d.root!=d.edit
                and 0<d.root<(1<<(8*C.sizeof(C.c_void_p))) and 0<d.edit<(1<<(8*C.sizeof(C.c_void_p)))
                and type(d.initial_caption) is str and d.initial_caption in CAPTIONS)

    def _allowed(self,generation,cancelled,expires=None):
        if cancelled() or (expires is not None and self._clock()>=expires):
            return False
        with self._lock:
            return self._generation is generation

    def issue(self,attestation,*,approved=False,cancelled=lambda:False):
        """Standalone read-only observer; not a write authorization."""
        return self._offer(attestation,approved,cancelled,None)

    def prepare_empty(self,attestation,*,approved=False,cancelled,
                      prewrite_allowed):
        """Independently prove exact empty hidden TextPattern before a write.

        The returned lease binds the original UIA runtime and live process to
        post-write verification. It grants no native effect itself.
        """
        if not callable(prewrite_allowed):
            return None
        return self._offer(attestation,approved,cancelled,prewrite_allowed)

    def prepared(self,token):
        """No I/O; whether the prewrite lease is still pending and fresh."""
        if type(token) is not str or not _TOKEN.fullmatch(token):
            return False
        with self._lock:
            lease=self._lease
            if (lease is None or lease.prewrite_empty is not True
                    or not secrets.compare_digest(lease.token,token)):
                return False
        try:
            return self._allowed(lease.generation,lease.cancelled,lease.expires)
        except Exception:
            return False

    def _offer(self,attestation,approved,cancelled,prewrite_allowed):
        if not self._valid_request(attestation,approved,cancelled):
            return None
        value=canonical_text(attestation.draft)
        if value is None:
            return None
        hashed=sha256(value.encode("utf-16-le")).digest()
        held=None
        try:
            if cancelled() or (prewrite_allowed is not None and prewrite_allowed() is not True):
                return None
            with self._lock:
                if self._inflight or self._lease is not None or attestation.child in self._used:
                    return None
                self._used.add(attestation.child)  # no re-offer after failed identity or use
                self._inflight=True
                generation=self._generation
        except Exception:
            return None
        try:
            def allowed():
                return (self._allowed(generation,cancelled) and
                        (prewrite_allowed is None or prewrite_allowed() is True))
            if allowed():
                if prewrite_allowed is None:
                    held=self._backend.bind(attestation,allowed=allowed)
                else:
                    held=self._backend.bind_empty(attestation,allowed=allowed)
            if (held is None or (prewrite_allowed is not None and
                    (type(held) is not _Binding or held.prewrite_empty is not True)) or not allowed()):
                return None
            with self._lock:
                if self._generation is not generation or self._lease is not None:
                    return None
                token="editor-"+secrets.token_hex(20)
                lease=_Lease(token,held,hashed,self._clock()+_LEASE_S,generation,cancelled,
                             prewrite_empty=prewrite_allowed is not None)
                timer=self._timer_factory(_LEASE_S,self._expire,args=(token,))
                timer.daemon=True
                timer.start()
                # A timer worker acquiring this lock cannot see a partially issued lease.
                self._lease=lease
                self._timer=timer
                held=None
                return token
        except Exception:
            return None
        finally:
            if held is not None:
                self._safe_drop(held)
            with self._lock:
                self._inflight=False

    def _pop(self):
        # Only call under lock. Caller is the sole owner of a returned lease.
        lease,timer=self._lease,self._timer
        self._lease=self._timer=None
        if timer is not None:
            timer.cancel()
        return lease

    def _safe_drop(self,binding):
        try:self._backend.drop(binding)
        except Exception:pass

    def _expire(self,token):
        with self._lock:
            if self._lease is None or self._lease.token!=token:
                return
            lease=self._pop()
        self._safe_drop(lease.binding)

    def revoke(self):
        """Invalidate pending or in-flight output; never touches a native window."""
        with self._lock:
            self._generation=object()
            lease=self._pop()
        if lease is not None:self._safe_drop(lease.binding)

    def read_editor(self,app,token):
        """Independent text of that exact still-hidden fresh editor, or no proof."""
        if type(token) is not str or not _TOKEN.fullmatch(token): return None
        with self._lock:
            if self._lease is None or not secrets.compare_digest(self._lease.token,token):
                return None
            lease=self._pop()  # consume even on refusal, provider or content mismatch
            self._inflight=True
        try:
            allowed=lambda:self._allowed(lease.generation,lease.cancelled,lease.expires)
            if type(app) is not str or app!=_TAG or not allowed():
                return None
            raw=self._backend.read_bound_text(lease.binding,allowed=allowed)
            if type(raw) is not str or len(raw)>_TEXT_CAP or not allowed():
                return None
            shown=canonical_text(raw)
            if shown is None or not secrets.compare_digest(sha256(shown.encode("utf-16-le")).digest(),lease.digest):
                return None
            with self._lock:
                if self._generation is not lease.generation or self._clock()>=lease.expires:
                    return None
                return EditorReading(_TAG,lease.token,shown,True)
        except Exception:
            return None
        finally:
            self._safe_drop(lease.binding)
            with self._lock:
                self._inflight=False


class _WindowsReadOnly:
    """Exact handle checks and one UIA ElementFromHandle TextPattern read only."""
    def __init__(self,runtime):
        self._runtime=runtime
        self.k=C.WinDLL("kernel32",use_last_error=True)
        self.u=C.WinDLL("user32",use_last_error=True)
        self.n=C.WinDLL("ntdll",use_last_error=True)
        for dll,name,args,result in (
            (self.n,"RtlGetVersion",[C.POINTER(_OSVersion)],W.LONG),
            (self.k,"GetSystemDirectoryW",[W.LPWSTR,W.UINT],W.UINT),
            (self.k,"GetCurrentProcess",[],W.HANDLE),
            (self.k,"DuplicateHandle",[W.HANDLE,W.HANDLE,W.HANDLE,C.POINTER(W.HANDLE),
                                        W.DWORD,W.BOOL,W.DWORD],W.BOOL),
            (self.k,"CloseHandle",[W.HANDLE],W.BOOL),
            (self.k,"WaitForSingleObject",[W.HANDLE,W.DWORD],W.DWORD),
            (self.k,"GetProcessId",[W.HANDLE],W.DWORD),
            (self.k,"GetProcessTimes",[W.HANDLE,*([C.POINTER(W.FILETIME)]*4)],W.BOOL),
            (self.k,"QueryFullProcessImageNameW",[W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD)],W.BOOL),
            (self.k,"GetPackageFamilyName",[W.HANDLE,C.POINTER(W.UINT),W.LPWSTR],W.LONG),
            (self.u,"GetAncestor",[W.HWND,W.UINT],W.HWND),
            (self.u,"GetParent",[W.HWND],W.HWND),
            (self.u,"GetWindowThreadProcessId",[W.HWND,C.POINTER(W.DWORD)],W.DWORD),
            (self.u,"IsWindow",[W.HWND],W.BOOL),
            (self.u,"IsWindowEnabled",[W.HWND],W.BOOL),
            (self.u,"IsWindowUnicode",[W.HWND],W.BOOL),
            (self.u,"IsWindowVisible",[W.HWND],W.BOOL),
            (self.u,"GetClassNameW",[W.HWND,W.LPWSTR,C.c_int],C.c_int),
            (self.u,"GetWindowTextW",[W.HWND,W.LPWSTR,C.c_int],C.c_int),
            (self.u,"GetWindowLongW",[W.HWND,C.c_int],W.LONG),
        ):
            fn=getattr(dll,name);fn.argtypes=args;fn.restype=result

    def _system(self):
        p=C.create_unicode_buffer(32768)
        n=self.k.GetSystemDirectoryW(p,len(p))
        if not 0<n<len(p):return None
        d=PureWindowsPath(p.value)
        return d if d.is_absolute() and len(d.drive)==2 and d.drive.endswith(":") else None

    def _classic(self):
        v=_OSVersion();v.size=C.sizeof(v)
        return (self.n.RtlGetVersion(C.byref(v))==0 and v.major==10 and v.minor==0
                and 10240<=v.build<22000 and v.product==1)

    def _duplicate(self,child):
        if type(child) is not subprocess.Popen or child.poll() is not None:
            return None
        # Windows CPython retains this real handle until Popen closes it. Do
        # not reopen by PID (that could refer to another process generation).
        parent=self.k.GetCurrentProcess()
        duplicated=W.HANDLE()
        ok=self.k.DuplicateHandle(parent,int(child._handle),parent,C.byref(duplicated),
                                  0x1000|0x00100000,False,0)
        return duplicated.value if ok else None

    def _process(self,handle,pid):
        if self.k.GetProcessId(handle)!=pid or self.k.WaitForSingleObject(handle,0)!=_WAIT_TIMEOUT:
            return None
        times=[W.FILETIME() for _ in range(4)]
        if not self.k.GetProcessTimes(handle,*(C.byref(t) for t in times)):
            return None
        num=W.DWORD(32768);image=C.create_unicode_buffer(32768)
        cap=W.UINT(0);folder=self._system()
        if (folder is None or self.k.GetPackageFamilyName(handle,C.byref(cap),None)!=_APP_MODEL_NO_PACKAGE
                or not self.k.QueryFullProcessImageNameW(handle,0,image,C.byref(num))
                or PureWindowsPath(image.value)!=folder/"notepad.exe"
                or self.k.WaitForSingleObject(handle,0)!=_WAIT_TIMEOUT):
            return None
        created=(times[0].dwHighDateTime<<32)|times[0].dwLowDateTime
        return created if created else None

    def _owner(self,w,pid):
        actual=W.DWORD()
        tid=self.u.GetWindowThreadProcessId(w,C.byref(actual))
        return tid if tid and actual.value==pid else None

    def _name(self,w):
        b=C.create_unicode_buffer(32)
        n=self.u.GetClassNameW(w,b,len(b))
        return b.value.casefold() if 0<n<len(b)-1 else ""

    def _caption(self,w):
        b=C.create_unicode_buffer(160)
        n=self.u.GetWindowTextW(w,b,len(b))
        return b.value if 0<n<len(b)-1 else ""

    def _shape(self,pid,root,edit):
        # Identity checks precede every caption/control access. Direct handles
        # only; never enumerate apps, trees, dialogs or candidate windows.
        tid=self._owner(root,pid)
        if not tid or self._owner(edit,pid)!=tid:
            return None
        if (not self.u.IsWindow(root) or not self.u.IsWindow(edit)
                or self.u.GetAncestor(root,2)!=root or self.u.GetParent(edit)!=root
                or self.u.IsWindowVisible(root) or self.u.IsWindowVisible(edit)
                or not self.u.IsWindowEnabled(root) or not self.u.IsWindowEnabled(edit)
                or not self.u.IsWindowUnicode(edit) or self._name(root)!="notepad" or self._name(edit)!="edit"):
            return None
        flags=self.u.GetWindowLongW(edit,-16)
        if (flags&0x50000004)!=0x50000004 or flags&0x820:
            return None
        return tid,self._caption(root)

    def _matches(self,b,*,after_prewrite=False):
        if self._process(b.handle,b.pid)!=b.created:
            return False
        shape=self._shape(b.pid,b.root,b.edit)
        # Notepad may add its unsaved marker after this very draft was set.
        # Never allow it during the pristine empty observation.
        return (shape==(b.tid,b.title) or
                (after_prewrite and b.prewrite_empty and shape==(b.tid,"*"+b.title)))

    def bind(self,d,*,allowed):
        return self._bind(d,allowed=allowed,prove_empty=False)

    def bind_empty(self,d,*,allowed):
        return self._bind(d,allowed=allowed,prove_empty=True)

    def _bind(self,d,*,allowed,prove_empty):
        if not allowed() or not self._classic() or not allowed():return None
        handle=self._duplicate(d.child)
        if handle is None:return None
        keep=False
        try:
            pid=d.child.pid
            created=self._process(handle,pid)
            shape=self._shape(pid,d.root,d.edit) if created else None
            titles=(d.initial_caption,) if prove_empty else (d.initial_caption,"*"+d.initial_caption)
            if shape is None or shape[1] not in titles:
                return None
            b=_Binding(handle,pid,created,d.root,d.edit,*shape,prewrite_empty=prove_empty)
            runtime,body=self._uia(b,text=prove_empty,allowed=allowed)
            if (not runtime or (prove_empty and (type(body) is not str or body!=""))
                    or not self._matches(b) or not allowed()):
                return None
            keep=True
            return replace(b,runtime=runtime)
        finally:
            if not keep:self.k.CloseHandle(handle)

    def drop(self,b):
        self.k.CloseHandle(b.handle)

    @contextmanager
    def _uia_client(self):
        # Worker must not own the target window. Never set process-wide COM flags,
        # use an existing GUI apartment, or silently change thread apartment.
        if threading.current_thread() is threading.main_thread():
            raise RuntimeError("use a dedicated native observer worker")
        # Trusted host must load these dependencies before constructing this
        # observer. First comtypes import may initialize STA; no worker import,
        # type library codegen, or sys.coinit_flags changes happen here.
        rt=self._runtime
        rt.initialize(rt.mta)
        ui=None
        try:
            ui=rt.create(rt.clsid,interface=rt.automation,clsctx=rt.inproc)
            ui.AutoSetFocus=False
            ui.ConnectionTimeout=400
            ui.TransactionTimeout=700
            yield ui,rt.text_pattern
        finally:
            ui=None
            rt.uninitialize()

    def _uia_target(self,client,b):
        el=client.ElementFromHandle(b.edit)
        if (el is None or int(el.CurrentNativeWindowHandle)!=b.edit
                or int(el.CurrentProcessId)!=b.pid or str(el.CurrentClassName).casefold()!="edit"):
            return None,()
        ids=tuple(el.GetRuntimeId())
        if not 1<=len(ids)<=32 or any(type(i) is not int for i in ids):
            return None,()
        return el,ids

    def _uia(self,b,*,text,allowed,after_prewrite=False):
        current=lambda:self._matches(b,after_prewrite=after_prewrite)
        if not allowed() or not current():return (),None
        with self._uia_client() as (ui,text_pattern):
            el=ptr=pattern=doc=get_text=post_el=None
            try:
                if not current() or not allowed():return (),None
                el,runtime=self._uia_target(ui,b)
                if el is None or (b.runtime and runtime!=b.runtime) or not current() or not allowed():
                    return (),None
                if not text:return runtime,None
                ptr=el.GetCurrentPattern(10014)  # UIA_TextPatternId, not Value/Legacy/click
                pattern=ptr.QueryInterface(text_pattern)
                if not current() or not allowed():return (),None
                doc=pattern.DocumentRange
                get_text=doc.GetText
                # Last check immediately before the provider text call, after
                # COM setup, identity checks and all prior pattern/property work.
                if not current() or not allowed():return (),None
                value=get_text(_TEXT_CAP)
                # In-flight reads cannot be recalled: discard late output.
                if not allowed() or not current():return (),None
                post_el,after=self._uia_target(ui,b)
                return (runtime,value) if after==runtime and current() and allowed() else ((),None)
            finally:
                # Drop the borrowed interfaces before this COM apartment exits.
                post_el=get_text=doc=pattern=ptr=el=ui=None

    def read_bound_text(self,b,*,allowed):
        got,data=self._uia(b,text=True,allowed=allowed,after_prewrite=b.prewrite_empty)
        return data if got and got==b.runtime else None
