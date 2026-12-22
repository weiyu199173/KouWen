"""Read-only platform observation for native release qualification; no actions."""
import ctypes
import os
import platform
import sys
from dataclasses import dataclass
import re
import unicodedata

class EvidenceMissing(RuntimeError):
    pass

@dataclass(frozen=True)
class Reading:
    # Identity stays in memory and is never written to QA reports.
    identity: tuple[int, ...]
    value: int

def exact_integer(raw):
    if not isinstance(raw,str) or len(raw)>64:
        raise EvidenceMissing("计算器显示不可读。")
    s=unicodedata.normalize("NFKC",raw).strip().replace("−","-")
    m=re.fullmatch(r"(?:(?:Display is|显示为|顯示為|结果|結果) *[:：]? *)?(-?[0-9]{1,7})",s,re.I)
    if not m:
        raise EvidenceMissing("独立读取的计算器显示不是单一整数。")
    return int(m[1])

def classify(os_name,arch,version,*,interactive,ordinary,product=""):
    """Exact supported matrix cells; never turn newer/server into minimum-OS evidence."""
    if not interactive or not ordinary:
        raise EvidenceMissing("要求正常登录桌面和普通权限，不能用提升权限或无界面的会话。")
    if os_name=="Darwin" and version.startswith("14.") and arch in ("arm64","x86_64"):
        return "macos14-"+arch
    if os_name=="Windows":
        cell=windows_matrix_cell(arch,version,product)
        if cell is not None:return cell
    raise EvidenceMissing("不是本验收矩阵中的 macOS 14 Intel/Apple Silicon 或 Win10/11 Home/Pro x64 客户端。")

def windows_matrix_cell(architecture, version, edition):
    """Client identity only. No interactive or ordinary-user evidence."""
    if architecture not in ("amd64","x86_64") or edition not in (
            "Core","CoreN","CoreCountrySpecific","CoreSingleLanguage","Professional","ProfessionalN"):
        return None
    try:
        major,minor,build=map(int,version.split("."))
    except (AttributeError,ValueError):
        raise EvidenceMissing("Windows 客户端版本不可识别。") from None
    if (major,minor)!=(10,0):
        raise EvidenceMissing("Windows 客户端版本不可识别。")
    if 17763<=build<22000:return "windows10-"+edition+"-x64"
    if build>=22000:return "windows11-"+edition+"-x64"
    return None


def windows_client_identity():
    """Read Windows product type, edition and native process architecture only."""
    if sys.platform!="win32":
        raise EvidenceMissing("非 Windows 不能确认 Windows 客户端。")
    import winreg
    v=sys.getwindowsversion()
    version=".".join(map(str,v.platform_version))
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r"SOFTWARE\Microsoft\Windows NT\CurrentVersion") as k:
        edition=winreg.QueryValueEx(k,"EditionID")[0]
        install=winreg.QueryValueEx(k,"InstallationType")[0]
    product=edition if v.product_type==1 and install=="Client" and type(edition) is str else "server-or-unknown"
    arch="amd64" if windows_native_x64() else "unsupported-or-emulated"
    return {"os":"Windows","architecture":arch,"version":version,"product":product}


def windows_native_x64():
    """Query this own process, without registry/edition or other processes."""
    kernel=ctypes.WinDLL("kernel32",use_last_error=True)
    kernel.GetCurrentProcess.restype=ctypes.c_void_p
    kernel.IsWow64Process2.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_ushort),ctypes.POINTER(ctypes.c_ushort)]
    kernel.IsWow64Process2.restype=ctypes.c_int32
    own=ctypes.c_ushort()
    native=ctypes.c_ushort()
    return bool(kernel.IsWow64Process2(kernel.GetCurrentProcess(),ctypes.byref(own),ctypes.byref(native))
                and own.value==0 and native.value==0x8664)


def platform_facts():
    os_name=platform.system(); arch=platform.machine().lower()
    if os_name=="Darwin":
        version=platform.mac_ver()[0]
        try:
            interactive=os.stat("/dev/console").st_uid==os.getuid() and os.getuid()!=0
        except OSError:
            interactive=False
        # A translated x64 process on Apple Silicon is not an Intel machine.
        import subprocess
        native=subprocess.run(["/usr/sbin/sysctl","-n","hw.optional.arm64"],capture_output=True,text=True,timeout=2)
        if native.stdout.strip()=="1":
            arch="arm64"
        else:
            # Some Intel versions omit the optional value; require an explicit x86 CPU.
            cpu=subprocess.run(["/usr/sbin/sysctl","-n","hw.machine"],capture_output=True,text=True,timeout=2)
            if cpu.stdout.strip()!="x86_64":arch="unknown"
        product=""
        ordinary=os.geteuid()!=0
    elif os_name=="Windows":
        identity=windows_client_identity()
        arch,version,product=(identity[k] for k in ("architecture","version","product"))
        user=ctypes.WinDLL("user32",use_last_error=True)
        user.OpenInputDesktop.restype=ctypes.c_void_p
        user.GetThreadDesktop.restype=ctypes.c_void_p
        user.CloseDesktop.argtypes=[ctypes.c_void_p]
        hd=user.OpenInputDesktop(0,False,0x0001)
        interactive=bool(hd)
        if hd:user.CloseDesktop(hd)
        ordinary=not bool(ctypes.windll.shell32.IsUserAnAdmin())
    else:
        raise EvidenceMissing("Linux/非目标平台只运行验收工具单元测试，不能进行原生合格认定。")
    cell=classify(os_name,arch,version,interactive=interactive,ordinary=ordinary,product=product)
    return {"cell":cell,"os":os_name,"architecture":arch,"version":version,"product":product,
            "ordinary_user":ordinary,"interactive":interactive}

def read_native():
    if sys.platform=="darwin":return _read_mac()
    if sys.platform=="win32":return _read_win()
    raise EvidenceMissing("非目标平台没有计算器观察器。")

def _read_mac():
    import AppKit
    import ApplicationServices as ax
    if not ax.AXIsProcessTrusted():
        raise EvidenceMissing("独立观察器没有辅助功能权限；不会替你开启。")
    apps=AppKit.NSRunningApplication.runningApplicationsWithBundleIdentifier_("com.apple.calculator")
    if not apps:return None
    if len(apps)!=1:raise EvidenceMissing("系统计算器实例不唯一。")
    app=apps[0]
    if (app.bundleURL() is None or str(app.bundleURL().path())!="/System/Applications/Calculator.app"
            or app.isTerminated()):
        raise EvidenceMissing("无法确认系统计算器的来源。")
    pid=int(app.processIdentifier())
    root=ax.AXUIElementCreateApplication(pid)
    ax.AXUIElementSetMessagingTimeout(root,.7)
    def get(node,key):
        status,value=ax.AXUIElementCopyAttributeValue(node,key,None)
        return value if status==0 else None
    windows=get(root,"AXWindows") or []
    if len(windows)!=1:
        raise EvidenceMissing("系统计算器窗口不存在或不唯一。")
    stack=[windows[0]]; readings=[]; n=0
    names={"display","result","calculator display","lcd","main display","显示","显示屏","结果","顯示","結果"}
    while stack:
        n+=1
        if n>220:raise EvidenceMissing("计算器窗口结构不在观察器范围内。")
        node=stack.pop()
        if get(node,"AXRole") in ("AXStaticText","AXTextField","AXTextArea"):
            labels=[get(node,k) for k in ("AXIdentifier","AXDescription","AXTitle")]
            if any(str(label).strip().casefold() in names for label in labels):
                readings.append(get(node,"AXValue"))
        stack.extend(get(node,"AXChildren") or [])
    if len(readings)!=1:
        raise EvidenceMissing("未独立识别唯一的真实结果控件。")
    # No generic grabbing of entire window; stable process identity on macOS only.
    return Reading((pid,),exact_integer(str(readings[0])))

def _read_win():
    import ctypes as c
    from ctypes import wintypes as w
    import pythoncom
    from pywinauto import Desktop
    user=c.WinDLL("user32",use_last_error=True)
    kernel=c.WinDLL("kernel32",use_last_error=True)
    kernel.OpenProcess.argtypes=[w.DWORD,w.BOOL,w.DWORD]
    kernel.OpenProcess.restype=w.HANDLE
    kernel.GetPackageFamilyName.argtypes=[w.HANDLE,c.POINTER(w.UINT),w.LPWSTR]
    kernel.CloseHandle.argtypes=[w.HANDLE]
    user.GetWindowThreadProcessId.argtypes=[w.HWND,c.POINTER(w.DWORD)]
    user.IsWindowVisible.argtypes=[w.HWND]
    user.GetClassNameW.argtypes=[w.HWND,w.LPWSTR,c.c_int]
    cb=c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    user.EnumWindows.argtypes=[cb,w.LPARAM]
    user.EnumChildWindows.argtypes=[w.HWND,cb,w.LPARAM]
    def pid_for(hwnd):
        number=w.DWORD()
        user.GetWindowThreadProcessId(hwnd,c.byref(number))
        return number.value
    def is_calc(pid):
        h=kernel.OpenProcess(0x1000,False,pid)
        if not h:return False
        try:
            n=w.UINT(256); buf=c.create_unicode_buffer(256)
            return kernel.GetPackageFamilyName(h,c.byref(n),buf)==0 and buf.value.casefold()=="microsoft.windowscalculator_8wekyb3d8bbwe"
        finally:kernel.CloseHandle(h)
    roots=[]
    @cb
    def visit(hwnd,_):
        if user.IsWindowVisible(hwnd):roots.append(hwnd)
        return True
    if not user.EnumWindows(visit,0):raise EvidenceMissing("无法枚举系统计算器窗口。")
    windows={}
    for root in roots:
        pid=pid_for(root)
        if is_calc(pid):
            windows[(root,pid)]=root
            continue
        name=c.create_unicode_buffer(128); user.GetClassNameW(root,name,128)
        if name.value!="ApplicationFrameWindow":continue
        @cb
        def child(hwnd,_):
            n=pid_for(hwnd)
            if is_calc(n):
                windows.setdefault((root,n),hwnd)
            return True
        user.EnumChildWindows(root,child,0)
    if not windows:return None
    if len(windows)!=1:raise EvidenceMissing("系统计算器窗口不唯一。")
    (root,pid),hwnd=next(iter(windows.items()))
    pythoncom.CoInitialize()
    try:
        ui=Desktop(backend="uia").window(handle=hwnd).wrapper_object()
        matches=[el for el in ui.descendants(process=pid)
                 if el.element_info.automation_id=="CalculatorResults" and el.element_info.process_id==pid]
        if len(matches)!=1:raise EvidenceMissing("未独立识别唯一的真实计算器结果控件。")
        value=exact_integer(matches[0].window_text())
    finally:pythoncom.CoUninitialize()
    return Reading((root,pid),value)
