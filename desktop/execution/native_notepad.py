"""Windows 10 classic Notepad: one new hidden draft, confirmed before reveal."""
from __future__ import annotations

import ctypes as C
from ctypes import wintypes as W
from pathlib import PureWindowsPath
import subprocess
import sys
import time

from .calculator import Unsupported, Unverified
from .editor_draft import canonical_text

# Packaged/tabbed Windows 11 Notepad restores unsaved session content on disk.
# No app alias, UWP launch or fallback in this intentionally limited adapter.
CAPTIONS=frozenset({"Untitled - Notepad","无标题 - 记事本","未命名 - 記事本"})
MAX_SHOW_WAIT=.60
_MESSAGE_TIMEOUT_MS=420
_READBACK_BUDGET_S=2*_MESSAGE_TIMEOUT_MS/1000
WM_SETTEXT=0x000C
WM_GETTEXT=0x000D
WM_GETTEXTLENGTH=0x000E
EM_GETMODIFY=0x00B8
MAX_WIRE_UTF16=1024

def _units(text):
    return len(text.encode("utf-16-le"))//2

class _ProcessEntry(C.Structure):
    _fields_=[("dwSize",W.DWORD),("cntUsage",W.DWORD),("pid",W.DWORD),
              ("heapId",C.c_size_t),("moduleId",W.DWORD),("numThreads",W.DWORD),
              ("parentPid",W.DWORD),("basePriority",W.LONG),("flags",W.DWORD),
              ("executable",W.WCHAR*260)]

class _OSVersion(C.Structure):
    _fields_=[("size",W.DWORD),("major",W.DWORD),("minor",W.DWORD),("build",W.DWORD),
              ("platform",W.DWORD),("servicePack",W.WCHAR*128),("spMajor",W.WORD),
              ("spMinor",W.WORD),("suiteMask",W.WORD),("product",C.c_ubyte),
              ("reserved",C.c_ubyte)]

class _Win32:
    def __init__(self):
        self.u=C.WinDLL("user32",use_last_error=True)
        self.k=C.WinDLL("kernel32",use_last_error=True)
        self.n=C.WinDLL("ntdll",use_last_error=True)
        callback=self.callback=C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
        for lib,name,args,result in (
            (self.n,"RtlGetVersion",[C.POINTER(_OSVersion)],W.LONG),
            (self.k,"GetSystemDirectoryW",[W.LPWSTR,W.UINT],W.UINT),
            (self.k,"CreateToolhelp32Snapshot",[W.DWORD,W.DWORD],W.HANDLE),
            (self.k,"Process32FirstW",[W.HANDLE,C.POINTER(_ProcessEntry)],W.BOOL),
            (self.k,"Process32NextW",[W.HANDLE,C.POINTER(_ProcessEntry)],W.BOOL),
            (self.k,"CloseHandle",[W.HANDLE],W.BOOL),
            (self.k,"OpenProcess",[W.DWORD,W.BOOL,W.DWORD],W.HANDLE),
            (self.k,"QueryFullProcessImageNameW",[W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD)],W.BOOL),
            (self.k,"GetPackageFamilyName",[W.HANDLE,C.POINTER(W.UINT),W.LPWSTR],W.LONG),
            (self.u,"EnumWindows",[callback,W.LPARAM],W.BOOL),
            (self.u,"EnumChildWindows",[W.HWND,callback,W.LPARAM],W.BOOL),
            (self.u,"IsWindow",[W.HWND],W.BOOL),
            (self.u,"IsWindowVisible",[W.HWND],W.BOOL),
            (self.u,"IsWindowEnabled",[W.HWND],W.BOOL),
            (self.u,"IsWindowUnicode",[W.HWND],W.BOOL),
            (self.u,"GetWindowThreadProcessId",[W.HWND,C.POINTER(W.DWORD)],W.DWORD),
            (self.u,"GetClassNameW",[W.HWND,W.LPWSTR,C.c_int],C.c_int),
            (self.u,"GetWindowTextW",[W.HWND,W.LPWSTR,C.c_int],C.c_int),
            (self.u,"GetWindowLongW",[W.HWND,C.c_int],W.LONG),
            (self.u,"GetParent",[W.HWND],W.HWND),
            (self.u,"ShowWindowAsync",[W.HWND,C.c_int],W.BOOL),
            (self.u,"SendMessageTimeoutW",
                 [W.HWND,W.UINT,W.WPARAM,W.LPARAM,W.UINT,W.UINT,C.POINTER(C.c_size_t)],W.LPARAM),
        ):
            fn=getattr(lib,name);fn.argtypes=args;fn.restype=result
    def classic_supported(self):
        v=_OSVersion();v.size=C.sizeof(v)
        if self.n.RtlGetVersion(C.byref(v)) != 0: return False
        return v.major==10 and v.minor==0 and 10240<=v.build<22000 and v.product==1
    def path(self):
        target=C.create_unicode_buffer(32768)
        n=self.k.GetSystemDirectoryW(target,len(target))
        if not 0<n<len(target): raise Unsupported("无法核实记事本的系统路径。")
        folder=PureWindowsPath(target.value)
        if not folder.is_absolute() or len(folder.drive)!=2 or folder.drive[1]!=":":
            raise Unsupported("系统路径不是本机盘。")
        return str(folder/"notepad.exe")
    def notepad_pids(self):
        # Only a fixed image name is considered. Never read existing documents or
        # process command lines. Including other sessions errs toward refusal.
        h=self.k.CreateToolhelp32Snapshot(2,0)
        if h in (None,C.c_void_p(-1).value): raise Unverified("无法验证记事本进程是否唯一。")
        try:
            p=_ProcessEntry();p.dwSize=C.sizeof(p)
            if not self.k.Process32FirstW(h,C.byref(p)):
                raise Unverified("无法确认当前不存在记事本。")
            out=set()
            while True:
                if p.executable.casefold()=="notepad.exe": out.add(p.pid)
                if not self.k.Process32NextW(h,C.byref(p)):
                    if C.get_last_error()!=18: raise Unverified("进程枚举未完成。")
                    return out
        finally:
            self.k.CloseHandle(h)
    def launch(self,path):
        si=subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow=0  # SW_HIDE; subsequently required, not merely assumed
        return subprocess.Popen([path],executable=path,shell=False,close_fds=True,startupinfo=si)
    def own_process(self,child,path):
        if child.poll() is not None: return False
        h=self.k.OpenProcess(0x1000,False,child.pid)
        if not h: return False
        try:
            n=W.DWORD(32768);image=C.create_unicode_buffer(32768)
            cap=W.UINT()
            no_package=self.k.GetPackageFamilyName(h,C.byref(cap),None)==15700
            return bool(no_package and self.k.QueryFullProcessImageNameW(h,0,image,C.byref(n))
                        and PureWindowsPath(image.value)==PureWindowsPath(path)
                        and child.poll() is None)
        finally: self.k.CloseHandle(h)
    def _pid(self,h):
        p=W.DWORD()
        if not self.u.GetWindowThreadProcessId(h,C.byref(p)): return 0
        return p.value
    def _cls(self,h):
        b=C.create_unicode_buffer(128)
        return b.value.casefold() if self.u.GetClassNameW(h,b,len(b)) else ""
    def roots(self,pid):
        ids=[]
        @self.callback
        def each(w,_):
            ids.append(w)
            return True
        if not self.u.EnumWindows(each,0): raise Unverified("无法验证记事本窗口。")
        same=[w for w in ids if self._pid(w)==pid]
        roots=[w for w in same if self._cls(w)=="notepad"]
        if any(self.visible(w) and w not in roots for w in same):
            raise Unverified("出现非预期的记事本对话框。")
        return roots
    def edits(self,root,pid):
        ids=[]
        @self.callback
        def each(w,_):
            ids.append(w)
            return True
        self.u.EnumChildWindows(root,each,0)
        return [w for w in ids if (self._pid(w)==pid and self.u.GetParent(w)==root and
                                   self._cls(w)=="edit" and self.u.IsWindowUnicode(w))]
    def hidden_usable_edit(self,w):
        style=self.u.GetWindowLongW(w,-16)
        must=0x40000000|0x10000000|0x0004  # WS_CHILD | WS_VISIBLE intent | ES_MULTILINE
        forbid=0x0020|0x0800  # ES_PASSWORD | ES_READONLY
        return bool(self.u.IsWindow(w) and self.u.IsWindowEnabled(w) and style&must==must
                    and not(style&forbid) and not self.visible(w))
    def visible(self,w): return bool(self.u.IsWindowVisible(w))
    def caption(self,w):
        text=C.create_unicode_buffer(160)
        n=self.u.GetWindowTextW(w,text,len(text))
        return text.value if 0<n<len(text)-1 else ""
    def _message(self,w,kind,param1=0,param2=0,*,deadline=None):
        # Closed call set; Windows handles cross-process marshalling for these
        # standard messages. Timeout does NOT certify that the mutation failed.
        if kind not in (WM_GETTEXTLENGTH,EM_GETMODIFY,WM_SETTEXT,WM_GETTEXT):
            raise AssertionError("unexpected Notepad message")
        wait=_MESSAGE_TIMEOUT_MS
        if deadline is not None:
            wait=min(wait,int((deadline-time.monotonic())*1000))
            if wait<1: raise Unverified("核对草稿已超时，不会再读取。")
        result=C.c_size_t()
        ok=self.u.SendMessageTimeoutW(w,kind,param1,param2,0x23,wait,C.byref(result))
        if not ok: raise Unverified("记事本未返回明确的控件回执，不重试。")
        return result.value
    def empty_clean(self,w):
        return self._message(w,WM_GETTEXTLENGTH)==0 and self._message(w,EM_GETMODIFY)==0
    def set_text(self,w,text):
        buf=C.create_unicode_buffer(text)
        return self._message(w,WM_SETTEXT,0,C.addressof(buf))==1
    def text(self,w,length,*,deadline,before_value):
        if type(length) is not int or not 1<=length<=MAX_WIRE_UTF16:
            raise Unverified("记事本返回了意料之外的草稿长度。")
        n=self._message(w,WM_GETTEXTLENGTH,deadline=deadline)
        if n!=length:
            # Do not read an unknown replacement document.
            raise Unverified("刚创建的草稿不再符合预期长度。")
        # The length query can block. Never request characters if it was
        # followed by reveal, replacement, or loss of this exact hidden Edit.
        before_value()
        out=C.create_unicode_buffer(n+1)
        read=self._message(w,WM_GETTEXT,n+1,C.addressof(out),deadline=deadline)
        if read!=n or _units(out.value)!=n: raise Unverified("记事本未返回完整草稿。")
        return out.value
    def reveal(self,w): return bool(self.u.ShowWindowAsync(w,4))  # SW_SHOWNOACTIVATE

class NativeNotepad:
    def __init__(self):
        if sys.platform!="win32": raise Unsupported("这里只支持 Windows 原生记事本。")
        self._init(_Win32())
    def _init(self,api):
        self._api=api
        self.child=self.root=self.edit=self.initial=self.path=None
        self._wire=self._cancel_check=None
        self._attempted=False
        self._handed_off=False
        self._show_requested=False
    def open_fresh(self,check):
        if self.child is not None or not self._api.classic_supported():
            raise Unsupported("只对不带会话恢复的 Windows 10 经典记事本开放草稿。")
        self.path=self._api.path()
        self._cancel_check=check
        if self._api.notepad_pids():
            raise Unsupported("检测到已打开的记事本；没有接管它。")
        check()
        self.child=self._api.launch(self.path)
        limit=time.monotonic()+4
        while time.monotonic()<limit:
            check()
            if not self._api.own_process(self.child,self.path):
                raise Unsupported("系统没有启动可核验的经典记事本实例。")
            own=self._api.roots(self.child.pid)
            if len(own)>1: raise Unverified("记事本窗口不唯一。")
            if len(own)==1:
                self.root=own[0]
                if self._api.visible(self.root):
                    self._handed_off=True
                    raise Unsupported("该记事本没有提供隔离的空白草稿。")
                edits=self._api.edits(self.root,self.child.pid)
                if len(edits)>1: raise Unverified("记事本编辑控件不唯一。")
                if len(edits)==1:
                    self.edit=edits[0]
                    self.initial=self._api.caption(self.root)
                    if self.initial not in CAPTIONS:
                        raise Unsupported("不能确认记事本是受支持语言的未命名新文档。")
                    self._prove_hidden()
                    if not self._api.empty_clean(self.edit):
                        raise Unsupported("编辑器不是空白且未修改；内容未被读取或替换。")
                    check()
                    return
            time.sleep(.045)
        raise Unsupported("没有找到经典记事本窗口。")
    def _prove_root(self):
        if (self.child is None or self.root is None or not self._api.own_process(self.child,self.path)
                or self._api.notepad_pids()!={self.child.pid} or self._api.roots(self.child.pid)!=[self.root]):
            raise Unverified("无法核对仍在使用刚启动的唯一记事本。")
    def _prove_hidden(self):
        if self._handed_off or self._show_requested:
            raise Unverified("草稿已进入交接，不再读取编辑区。")
        self._prove_root()
        if self._api.visible(self.root):
            self._handed_off=True
            raise Unverified("隔离编辑器已可交互，没有继续写入。")
        cap=self._api.caption(self.root)
        if cap != self.initial and (not self._attempted or cap!="*"+self.initial):
            raise Unverified("记事本的未命名文档已变化。")
        if self._api.edits(self.root,self.child.pid)!=[self.edit] or not self._api.hidden_usable_edit(self.edit):
            raise Unverified("编辑控件不再符合约定的隔离范围。")
    def locate(self):
        # Workspace visual state is "preparing a note", not a mouse action.
        return {}
    def write(self,text):
        text=canonical_text(text)
        if text is None or self._attempted or self._handed_off:
            raise Unverified("不重复写入，或者草稿格式不符合要求。")
        self._prove_hidden()
        if not self._api.empty_clean(self.edit):
            raise Unverified("草稿区已改变，没有覆盖其中内容。")
        self._wire=text.replace("\n","\r\n")
        self._prove_hidden()
        self._cancel_check()
        if not self._api.empty_clean(self.edit) or self._api.visible(self.root):
            raise Unverified("临写入前窗口或草稿内容变化；没有覆盖。")
        self._cancel_check()
        self._attempted=True
        if not self._api.set_text(self.edit,self._wire):
            raise Unverified("未收到记事本写入回执。")
    def read(self):
        self._prove_hidden()
        if not self._attempted:
            if self._api.empty_clean(self.edit): return ""
            raise Unverified("草稿区不是空白。")
        deadline=time.monotonic()+_READBACK_BUDGET_S
        def still_hidden():
            self._prove_hidden()
            self._cancel_check()
            if time.monotonic()>=deadline: raise Unverified("核对草稿已超时，不会再读取。")
        for _ in range(2):
            # Two bounded observations are not a retry on mismatch. Both
            # must agree, share the previous transport budget, and precede
            # any visibility change or handoff to the user.
            still_hidden()
            written=self._api.text(self.edit,_units(self._wire),deadline=deadline,before_value=still_hidden)
            if written!=self._wire: raise Unverified("记事本实际显示的文本与草稿不一致。")
        still_hidden()
        self._reveal()
        return written.replace("\r\n","\n")
    def _prove_handoff(self):
        self._prove_root()
        if self.edit is not None and self._api.edits(self.root,self.child.pid)!=[self.edit]:
            raise Unverified("草稿编辑区在交接时已发生变化。")
    def _reveal(self):
        self._prove_handoff()
        if not self._api.visible(self.root):
            if self._show_requested:
                raise Unverified("已请求显示窗口，未重新尝试。")
            self._show_requested=True
            if not self._api.reveal(self.root):
                raise Unverified("没有收到显示草稿窗口的回执。")
        limit=time.monotonic()+MAX_SHOW_WAIT
        while not self._api.visible(self.root) and time.monotonic()<limit:
            time.sleep(.025)
        if not self._api.visible(self.root):
            raise Unverified("草稿窗口未能显示。")
        # Acknowledging visibility is not permission to read the user's
        # now-interactive text. Recheck the original Edit's identity only.
        self._prove_handoff()
        self._handed_off=True
    def close(self):
        # When nothing was sent, an already-created empty window may still be
        # surfaced. An ambiguous already-written surface is also handed off
        # whenever its exact process/window identity can still be proven.
        try:
            if self.child is not None and self.root is None:
                # Only a nonblocking check of the instance we already started.
                # A late window stays unknown; never restart or kill it.
                if self._api.own_process(self.child,self.path) and self._api.notepad_pids()=={self.child.pid}:
                    r=self._api.roots(self.child.pid)
                    if len(r)==1 and self._api.caption(r[0]) in CAPTIONS:
                        self.root=r[0]
            if self.root is not None and not self._handed_off and not self._show_requested:
                try:
                    title=self._api.caption(self.root)
                    if title in CAPTIONS or (self._attempted and title.startswith("*") and title[1:] in CAPTIONS):
                        self._reveal()
                except Unverified: pass
        finally:
            # Never close/kill the application, save the document, or touch files.
            self._wire=None
            self._cancel_check=None

