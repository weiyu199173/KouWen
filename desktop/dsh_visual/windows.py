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
            ("MonitorFromWindow", w.HANDLE, [w.HWND, w.DWORD]),
            ("GetWindowThreadProcessId", w.DWORD, [w.HWND, c.POINTER(w.DWORD)]),
            ("GetAsyncKeyState", c.c_short, [c.c_int]),
            ("GetClipCursor", w.BOOL, [c.POINTER(w.RECT)]),
            ("SendInput", w.UINT, [w.UINT, c.POINTER(Input), c.c_int]),
            ("SetThreadDpiAwarenessContext", w.HANDLE, [w.HANDLE]),
        ]:
            fn = getattr(u, name)
            fn.restype, fn.argtypes = result, args
        self.kernel = kernel = c.WinDLL("kernel32", use_last_error=True)
        for name, result, args in [
            ("OpenProcess", w.HANDLE, [w.DWORD, w.BOOL, w.DWORD]),
            ("GetProcessTimes", w.BOOL, [w.HANDLE] + [c.POINTER(w.FILETIME)] * 4),
            ("CloseHandle", w.BOOL, [w.HANDLE]),
        ]:
            fn = getattr(kernel, name)
            fn.restype, fn.argtypes = result, args
        if not u.SetThreadDpiAwarenessContext(-4):
            raise RuntimeError("Per-monitor DPI unavailable")

    def _process_start(self, pid):
        # PID alone can be reused. Query only foreground process timing; no
        # memory access, elevation, retries with broader rights, or fallback.
        kernel = self.kernel
        handle = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            raise RuntimeError("Process instance unavailable")
        try:
            times = [w.FILETIME() for _ in range(4)]  # creation, exit, kernel, user
            if not kernel.GetProcessTimes(handle, *(c.byref(t) for t in times)):
                raise RuntimeError("Process instance unavailable")
            start = (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime
            if not start:
                raise RuntimeError("Process instance unavailable")
            return start
        finally:
            kernel.CloseHandle(handle)

    def surface(self):
        u = self.api
        hwnd = u.GetForegroundWindow()
        pid = w.DWORD()
        if (u.GetSystemMetrics(80) != 1 or not hwnd or
                not u.GetWindowThreadProcessId(hwnd, c.byref(pid))):
            raise RuntimeError("Requires a single screen and foreground window")
        # MONITOR_DEFAULTTONULL: never substitute the primary monitor when the
        # foreground window doesn't intersect the single captured display.
        monitor = u.MonitorFromWindow(hwnd, 0)
        if not monitor or not pid.value:
            raise RuntimeError("Foreground display or owner unavailable")
        return Surface(hwnd, u.GetSystemMetrics(0), u.GetSystemMetrics(1), monitor,
                       pid.value, self._process_start(pid.value))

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

    def ready_scroll(self, target, point):
        # A clipped pointer could send the wheel somewhere other than the reviewed pixel.
        # Allow at least two 16-bit absolute units per pixel to keep the centre mapping exact.
        if (point is None or max(target.width, target.height) > 32768
                or not self.ready(target, point)):
            return False
        clip = w.RECT()
        return bool(self.api.GetClipCursor(c.byref(clip))
                    and clip.left <= point[0] < clip.right and clip.top <= point[1] < clip.bottom)

    def scroll(self, target, point, wheel):
        # Freefall (MIT, Copyright (c) 2026 Freefall contributors), 67d3757,
        # clients/windows/src/{keys.rs,win/input.rs}: foreground wheel via SendInput.
        # One bounded notch, never a background window message or a simulated click.
        if type(wheel) is not int or wheel not in (-1, 1):
            raise ValueError("Invalid wheel direction")
        move = self._move(target, point)
        tick = Input(0, Data(mouse=Mouse(0, 0, (wheel * 120) & 0xffffffff, 0x0800)))
        if self.api.SendInput(2, (Input * 2)(move, tick), c.sizeof(Input)) != 2:
            # No key/button to release. If only the move was accepted, don't send the wheel again.
            raise RuntimeError("Partial wheel SendInput")

    @staticmethod
    def _move(target, point):
        x, y = point
        return Input(0, Data(mouse=Mouse((2*x+1)*32768//target.width,
                                        (2*y+1)*32768//target.height, 0, 0x8001)))

    def send(self, target, point, key):
        if point is None:
            code = KEYS[key]
            flags = 1 if 37 <= code <= 40 else 0
            events = [Input(1, Data(key=Keyboard(code, 0, flags | f))) for f in (0, 2)]
        else:
            # Send absolute move, down, up as one serialized system input batch.
            events = [self._move(target, point),
                      Input(0, Data(mouse=Mouse(0, 0, 0, 2))),
                      Input(0, Data(mouse=Mouse(0, 0, 0, 4)))]
        n = len(events)
        sent = self.api.SendInput(n, (Input*n)(*events), c.sizeof(Input))
        if sent != n:
            if sent == n-1:
                self.api.SendInput(1, c.pointer(events[-1]), c.sizeof(Input))
            raise RuntimeError("Partial SendInput")
