"""Win11 foreground-only prototype. No window messages, UIA or focus activation."""
import ctypes as c
from ctypes import wintypes as w

from .native import Surface

KEYS = dict(Tab=9, Left=37, Up=38, Right=39, Down=40, space=32, Escape=27, BackSpace=8)


class Mouse(c.Structure):
    _fields_ = [("dx", w.LONG), ("dy", w.LONG), ("data", w.DWORD), ("flags", w.DWORD),
                ("time", w.DWORD), ("extra", c.c_size_t)]


class Keyboard(c.Structure):
    _fields_ = [("vk", w.WORD), ("scan", w.WORD), ("flags", w.DWORD),
                ("time", w.DWORD), ("extra", c.c_size_t)]


class Data(c.Union):
    _fields_ = [("mouse", Mouse), ("key", Keyboard)]


class Input(c.Structure):
    _fields_ = [("kind", w.DWORD), ("data", Data)]


class Windows:
    def __init__(self):
        self.api = u = c.WinDLL("user32", use_last_error=True)
        for name, result, args in [
            ("GetForegroundWindow", w.HWND, []), ("WindowFromPoint", w.HWND, [w.POINT]),
            ("GetAncestor", w.HWND, [w.HWND, w.UINT]),
            ("GetWindowThreadProcessId", w.DWORD, [w.HWND, c.POINTER(w.DWORD)]),
            ("GetAsyncKeyState", c.c_short, [c.c_int]),
            ("SendInput", w.UINT, [w.UINT, c.POINTER(Input), c.c_int]),
            ("SetThreadDpiAwarenessContext", w.HANDLE, [w.HANDLE]),
        ]:
            fn = getattr(u, name)
            fn.restype, fn.argtypes = result, args
        if not u.SetThreadDpiAwarenessContext(-4):
            raise RuntimeError("Per-monitor DPI unavailable")

    def surface(self):
        u = self.api
        hwnd = u.GetForegroundWindow()
        pid = w.DWORD()
        if (u.GetSystemMetrics(80) != 1 or not hwnd or
                not u.GetWindowThreadProcessId(hwnd, c.byref(pid))):
            raise RuntimeError("Requires a single screen and foreground window")
        return Surface(hwnd, u.GetSystemMetrics(0), u.GetSystemMetrics(1), 0, pid.value)

    def grab(self, target):
        from PIL import ImageGrab
        image = ImageGrab.grab(include_layered_windows=True)
        if image.size != (target.width, target.height):
            raise RuntimeError("Screen geometry changed")
        return image

    def ready(self, target, point):
        u = self.api
        if any(u.GetAsyncKeyState(k) & 0x8000 for k in range(1, 255)):
            return False
        return point is None or u.GetAncestor(u.WindowFromPoint(w.POINT(*point)), 2) == target.focus

    def send(self, target, point, key):
        if point is None:
            code = KEYS[key]
            flags = 1 if 37 <= code <= 40 else 0
            events = [Input(1, Data(key=Keyboard(code, 0, flags | f))) for f in (0, 2)]
        else:
            # Send absolute move, down, up as one serialized system input batch.
            x, y = point
            events = [Input(0, Data(mouse=Mouse((2*x+1)*32768//target.width,
                                                (2*y+1)*32768//target.height, 0, 0x8001))),
                      Input(0, Data(mouse=Mouse(0, 0, 0, 2))),
                      Input(0, Data(mouse=Mouse(0, 0, 0, 4)))]
        n = len(events)
        sent = self.api.SendInput(n, (Input*n)(*events), c.sizeof(Input))
        if sent != n:
            if sent == n-1:
                self.api.SendInput(1, c.pointer(events[-1]), c.sizeof(Input))
            raise RuntimeError("Partial SendInput")
