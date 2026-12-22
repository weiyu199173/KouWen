"""Only Microsoft.WindowsCalculator package windows; no keyboard or coordinate input."""
import ctypes as C
from ctypes import wintypes as W
import subprocess
import time
from .calculator import Unsupported, Unverified

FAMILY = "Microsoft.WindowsCalculator_8wekyb3d8bbwe"
IDS = {"clear":"clearButton","+":"plusButton","-":"minusButton","*":"multiplyButton","/":"divideButton","=":"equalButton"}
IDS.update({str(i):f"num{i}Button" for i in range(10)})

class Native:
    def __init__(self):
        from pywinauto import Desktop
        import pythoncom
        self._com=pythoncom
        self._com.CoInitialize()
        self.desktop = Desktop(backend="uia")
        self.u = C.WinDLL("user32",use_last_error=True)
        self.k = C.WinDLL("kernel32",use_last_error=True)
        self.k.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD]
        self.k.OpenProcess.restype=W.HANDLE
        self.k.CloseHandle.argtypes=[W.HANDLE]
        self.k.GetPackageFamilyName.argtypes=[W.HANDLE,C.POINTER(W.UINT),W.LPWSTR]
        self.k.GetSystemDirectoryW.argtypes=[W.LPWSTR,W.UINT]
        self.enumcb=C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
        self.u.EnumWindows.argtypes=[self.enumcb,W.LPARAM]
        self.u.EnumChildWindows.argtypes=[W.HWND,self.enumcb,W.LPARAM]
        self.u.GetWindowThreadProcessId.argtypes=[W.HWND,C.POINTER(W.DWORD)]
        self.u.IsWindowVisible.argtypes=[W.HWND]
        self.u.GetClassNameW.argtypes=[W.HWND,W.LPWSTR,C.c_int]
        self.u.GetForegroundWindow.restype=W.HWND
        self.u.GetAncestor.argtypes=[W.HWND,W.UINT]
        self.u.GetAncestor.restype=W.HWND
    def close(self): self._com.CoUninitialize()
    def _pid(self, hwnd):
        n=W.DWORD()
        self.u.GetWindowThreadProcessId(hwnd,C.byref(n)); return n.value
    def _owned(self,pid):
        h=self.k.OpenProcess(0x1000,False,pid)
        if not h: return False
        try:
            n=W.UINT(256); name=C.create_unicode_buffer(256)
            return self.k.GetPackageFamilyName(h,C.byref(n),name)==0 and name.value.casefold()==FAMILY.casefold()
        finally: self.k.CloseHandle(h)
    def _windows(self):
        roots=[]
        @self.enumcb
        def root(h,_):
            if self.u.IsWindowVisible(h): roots.append(h)
            return True
        if not self.u.EnumWindows(root,0): raise Unverified("无法枚举计算器窗口。")
        candidates=[]
        for h in roots:
            if self._owned(self._pid(h)): candidates.append((h,h)); continue
            # Windows 10 sometimes hosts UWP in ApplicationFrameHost. Check children
            # by OS package identity, never read UIA data for other applications.
            name=C.create_unicode_buffer(128); self.u.GetClassNameW(h,name,128)
            if name.value!="ApplicationFrameWindow": continue
            @self.enumcb
            def child(ch,_):
                if self._owned(self._pid(ch)): candidates.append((h,ch))
                return True
            self.u.EnumChildWindows(h,child,0)
        return candidates
    def open_fresh(self,check):
        if self._windows(): raise Unsupported("已有计算器窗口；为保护当前算式，请手动关闭再试。")
        path=C.create_unicode_buffer(32768)
        n=self.k.GetSystemDirectoryW(path,len(path))
        if not 0<n<len(path): raise Unsupported("无法确定系统计算器路径。")
        check()
        subprocess.Popen([path.value+"\\calc.exe"],shell=False,close_fds=True)
        deadline=time.monotonic()+8
        while time.monotonic()<deadline:
            check(); windows=self._windows()
            if len(windows)>1: raise Unverified("计算器窗口不唯一。")
            if len(windows)==1:
                self.root_hwnd,self.hwnd=windows[0]
                self.pid=self._pid(self.hwnd)
                self.root=self.desktop.window(handle=self.hwnd).wrapper_object()
                return
            time.sleep(.1)
        raise Unsupported("未找到系统计算器的可验证窗口。")
    def _check(self):
        if self._pid(self.hwnd)!=self.pid or not self._owned(self.pid) or self.u.GetForegroundWindow()!=self.root_hwnd:
            raise Unverified("计算器窗口已变化或用户已切换应用。")
    def _find(self,id):
        self._check()
        elements=[e for e in self.root.descendants(process=self.pid) if e.element_info.automation_id==id]
        if len(elements)!=1: raise Unverified("计算器控件版本不匹配或控件不唯一。")
        el=elements[0]
        if el.element_info.process_id!=self.pid:
            raise Unverified("计算器控件的所属进程已变化。")
        return el
    def display(self): return self._find("CalculatorResults").window_text()
    def locate(self,key):
        el=self._find(IDS[key])
        if not el.is_enabled() or not el.is_visible(): raise Unverified("计算器按钮不可用。")
        r=el.rectangle()
        if r.width()<=0 or r.height()<=0: return {}
        from ..native.windows_projection import windows_point_space
        return {"screen_x":(r.left+r.right)/2,"screen_y":(r.top+r.bottom)/2,"space":windows_point_space()}
    def invoke(self,key):
        el=self._find(IDS[key])
        if not el.is_enabled() or not el.is_visible(): raise Unverified("计算器按钮不可用。")
        # UIA Invoke only. Never fall back to mouse / keyboard.
        el.iface_invoke.Invoke()

