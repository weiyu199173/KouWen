"""Windows-only, manually armed native evidence from two first-party QA windows.

Does not enumerate windows, move the mouse, change focus, take screenshots,
or expose an action/Host preview. Any unknown visibility is non-authorizing.
"""
import argparse
import ctypes as c
from ctypes import wintypes as w
from dataclasses import dataclass
import json
import os
import sys
from time import monotonic_ns
from uuid import uuid4

TITLE = "Xukong - owned native QA (same title)"
RECORDS = {"A":(("QA-813", "406"), ("QA-318", "460")),
           "B":(("QA-318", "460"), ("QA-813", "406"))}
WM_DESTROY = 0x0002
WM_ACTIVATE = 0x0006
WM_PAINT = 0x000F
WM_WINDOWPOSCHANGED = 0x0047
WM_CANCELMODE = 0x001F
WM_NCDESTROY = 0x0082
WM_KEYDOWN = 0x0100
WM_MOUSEMOVE = 0x0200
WM_DPICHANGED = 0x02E0

POINT = w.POINT
RECT = w.RECT
HWND = w.HWND
P = c.POINTER
PTR = c.c_void_p
WP = c.c_size_t
LP = c.c_ssize_t
PMV2 = PTR(-4)


class Message(c.Structure):
    _fields_ = [
        ("hwnd", HWND), ("message", w.UINT), ("wparam", WP), ("lparam", LP),
        ("time", w.DWORD), ("point", POINT), ("private", w.DWORD),
    ]


class InputSource(c.Structure):
    _fields_ = [("device", c.c_int), ("origin", c.c_int)]


class Paint(c.Structure):
    _fields_ = [
        ("dc", w.HDC), ("erase", w.BOOL), ("rect", RECT), ("restore", w.BOOL),
        ("inc_update", w.BOOL), ("reserved", c.c_byte * 32),
    ]


def decode_mouse(lparam):
    return c.c_int16(lparam & 0xFFFF).value, c.c_int16((lparam >> 16) & 0xFFFF).value


def pixel(dip, dpi):
    if dpi not in (96,120):
        raise ValueError("only independently measured 100/125 percent")
    return (dip * dpi + 48) // 96


def contains(rect, xy):
    x, y = xy
    l, t, r, b = rect
    return l <= x < r and t <= y < b


def rows_for(size, dpi):
    width, height = size
    left, right = pixel(20,dpi), width - pixel(20,dpi)
    if right-left < pixel(200,dpi):
        return ()
    return tuple(
        (left, top, right, bottom)
        for y in (82,140)
        if (top := pixel(y,dpi)) < (bottom := pixel(y+42,dpi)) <= height
    )


@dataclass(frozen=True)
class Window:
    handle: int
    slot: str
    generation: int


@dataclass(frozen=True)
class Geometry:
    dpi: int
    origin: tuple
    size: tuple
    outer: tuple


class Win32:
    def __init__(self):
        self.user = c.WinDLL("user32", use_last_error=True)
        self.kernel = c.WinDLL("kernel32", use_last_error=True)
        self.gdi = c.WinDLL("gdi32", use_last_error=True)
        self.proc_type = c.WINFUNCTYPE(LP, HWND, w.UINT, WP, LP)
        callback_type = self.proc_type

        class WndClass(c.Structure):
            _fields_ = [
                ("style", w.UINT), ("proc", callback_type), ("class_extra", c.c_int),
                ("window_extra", c.c_int), ("instance", PTR), ("icon", PTR),
                ("cursor", PTR), ("background", PTR), ("menu", w.LPCWSTR), ("name", w.LPCWSTR),
            ]
        self.WndClass = WndClass
        u, k, g = self.user, self.kernel, self.gdi

        def bind(lib, name, result, *args):
            fn = getattr(lib,name)
            fn.restype, fn.argtypes = result, args
            return fn

        self.set_dpi = bind(u, "SetProcessDpiAwarenessContext", w.BOOL, PTR)
        self.thread_dpi = bind(u, "GetThreadDpiAwarenessContext", PTR)
        self.window_dpi = bind(u, "GetWindowDpiAwarenessContext", PTR, HWND)
        self.same_dpi = bind(u, "AreDpiAwarenessContextsEqual", w.BOOL, PTR, PTR)
        self.get_dpi = bind(u, "GetDpiForWindow", w.UINT, HWND)
        self.foreground = bind(u, "GetForegroundWindow", HWND)
        self.window_thread_process = bind(u, "GetWindowThreadProcessId", w.DWORD, HWND, P(w.DWORD))
        self.current_thread = bind(k, "GetCurrentThreadId", w.DWORD)
        self.instance = bind(k, "GetModuleHandleW", PTR, w.LPCWSTR)
        self.client = bind(u, "GetClientRect", w.BOOL, HWND, P(RECT))
        self.outer = bind(u, "GetWindowRect", w.BOOL, HWND, P(RECT))
        self.screen = bind(u, "ClientToScreen", w.BOOL, HWND, P(POINT))
        self.visible = bind(u, "IsWindowVisible", w.BOOL, HWND)
        self.iconic = bind(u, "IsIconic", w.BOOL, HWND)
        self.input = bind(u, "GetCurrentInputMessageSource", w.BOOL, P(InputSource))
        self.register = bind(u, "RegisterClassW", w.ATOM, P(WndClass))
        self.cursor = bind(u, "LoadCursorW", PTR, PTR, PTR)
        self.create = bind(u, "CreateWindowExW", HWND, w.DWORD,w.LPCWSTR,w.LPCWSTR,w.DWORD,
                           c.c_int,c.c_int,c.c_int,c.c_int,HWND,PTR,PTR,PTR)
        self.place = bind(u, "SetWindowPos", w.BOOL, HWND,HWND,c.c_int,c.c_int,c.c_int,c.c_int,w.UINT)
        self.destroy = bind(u, "DestroyWindow", w.BOOL, HWND)
        self.proc = bind(u, "DefWindowProcW", LP, HWND,w.UINT,WP,LP)
        self.next = bind(u, "GetMessageW", c.c_int, P(Message),HWND,w.UINT,w.UINT)
        self.translate = bind(u, "TranslateMessage", w.BOOL, P(Message))
        self.dispatch = bind(u, "DispatchMessageW", LP, P(Message))
        self.quit = bind(u, "PostQuitMessage", None, c.c_int)
        self.paint = bind(u, "BeginPaint", w.HDC, HWND,P(Paint))
        self.endpaint = bind(u, "EndPaint", w.BOOL, HWND,P(Paint))
        self.invalidate = bind(u, "InvalidateRect", w.BOOL, HWND,P(RECT),w.BOOL)
        self.text = bind(g, "TextOutW", w.BOOL, w.HDC,c.c_int,c.c_int,w.LPCWSTR,c.c_int)
        self.rectangle = bind(g, "Rectangle", w.BOOL, w.HDC,c.c_int,c.c_int,c.c_int,c.c_int)

    def in_per_monitor_v2(self):
        return self.same_dpi(self.thread_dpi(), PMV2) != 0

    def input_kind(self, device):
        src = InputSource()
        # IMO_HARDWARE can include UIAccess injection. Not a physical-input proof.
        return bool(self.input(c.byref(src))) and (src.device,src.origin) == (device,1)


class Experiment:
    def __init__(self, api, expect_dpi):
        self.api = api
        self.expect_dpi = expect_dpi
        self.thread = api.current_thread()
        self.process = os.getpid()
        self.instance = api.instance(None)
        self.run_id = uuid4().hex
        self.class_name = "XkOwnedNativeQA-" + self.run_id
        self.by_handle = {}
        self.window_gen = self.epoch = self.input_seq = 0
        self.armed = None
        self.last = None
        self.failed = False
        self.receipts = 0
        self.dpis = set()
        self.handles_seen = set()
        self.winproc = api.proc_type(self.callback)
        wc = api.WndClass()
        wc.proc = self.winproc
        wc.instance = self.instance
        wc.cursor = api.cursor(None, PTR(32512))  # IDC_ARROW, a system cursor resource only.
        wc.background = PTR(6)  # COLOR_WINDOW + 1, for our own client paint.
        wc.name = self.class_name
        if not self.instance or not wc.cursor or not api.register(c.byref(wc)):
            raise RuntimeError("register-window-class")

    def emit(self, kind, **data):
        print(json.dumps({"event":kind,"run":self.run_id,**data},sort_keys=True),flush=True)

    def open(self, slot):
        a = self.api
        x = 70 if slot == "A" else 570
        h = a.create(0,self.class_name,TITLE,0x00CF0000,x,100,470,300,None,None,self.instance,None)
        if not h or h in self.by_handle:
            raise RuntimeError("create-owned-window")
        self.window_gen += 1
        win = Window(h,slot,self.window_gen)
        self.by_handle[h] = win
        self.handles_seen.add((slot, win.generation))
        self.emit("owned-window",slot=slot,generation=win.generation,hwnd=hex(h),pid=self.process,thread=self.thread)
        # Show only our own top-level window without activate, z-order, move or size changes.
        if not a.place(h,None,0,0,0,0,0x40|0x10|0x4|0x2|0x1):
            raise RuntimeError("show-owned-window")

    def revoke(self, reason):
        was_armed = self.armed is not None
        self.armed, self.last = None, None
        self.epoch += 1
        if was_armed:
            self.emit("revoked",epoch=self.epoch,reason=reason)

    def owned(self, win):
        if self.by_handle.get(win.handle) is not win:
            return False
        actual = w.DWORD()
        return (self.api.window_thread_process(win.handle,c.byref(actual)) == self.thread
                and actual.value == self.process)

    def measure(self, win):
        a, h = self.api, win.handle
        if (not self.owned(win) or not a.visible(h) or a.iconic(h) or
                not a.in_per_monitor_v2() or not a.same_dpi(a.window_dpi(h),PMV2)):
            return None
        dpi = a.get_dpi(h)
        if dpi not in (96,120):
            return None
        client, outer = RECT(), RECT()
        if not a.client(h,c.byref(client)) or not a.outer(h,c.byref(outer)):
            return None
        l, t, r, b = client.left, client.top, client.right, client.bottom
        p0, p1 = POINT(l,t), POINT(r,b)
        if (l != 0 or t != 0 or r <= 0 or b <= 0 or not a.screen(h,c.byref(p0)) or
                not a.screen(h,c.byref(p1)) or (p1.x-p0.x,p1.y-p0.y) != (r,b)):
            return None
        box = (outer.left,outer.top,outer.right,outer.bottom)
        if not (box[0] <= p0.x < p1.x <= box[2] and box[1] <= p0.y < p1.y <= box[3]):
            return None
        return Geometry(dpi,(p0.x,p0.y),(r,b),box)

    def witness(self, win):
        if len(self.by_handle) != 2 or self.api.foreground() != win.handle:
            return None
        others = tuple(w for w in self.by_handle.values() if w is not win)
        if len(others) != 1:
            return None
        own, sibling = self.measure(win), self.measure(others[0])
        if (own is None or sibling is None or own.dpi != self.expect_dpi or
                self.api.foreground() != win.handle or not self.owned(win) or not self.owned(others[0])):
            return None
        return own, sibling

    def propose(self, win, xy):
        if self.armed is None:
            return
        armed, epoch, started = self.armed
        at = monotonic_ns()
        if win is not armed or epoch != self.epoch or not 0 <= at-started < 30_000_000_000:
            self.revoke("different-source-or-expired")
            return
        before = self.witness(win)
        after = self.witness(win)
        if before is None or before != after or self.epoch != epoch:
            self.revoke("identity-geometry-dpi-unavailable-or-changed")
            return
        geom, sibling = after
        sx, sy = geom.origin[0]+xy[0], geom.origin[1]+xy[1]
        if not contains((0,0,*geom.size),xy):
            return  # Never record an out-of-client coordinate.
        point = POINT(*xy)
        if not self.api.screen(win.handle,c.byref(point)) or (point.x,point.y) != (sx,sy):
            self.revoke("client-screen-map-mismatch")
            return
        # Final synchronous endpoint recheck: not an event completeness assertion.
        if self.witness(win) != after or self.epoch != epoch:
            self.revoke("identity-geometry-changed")
            return
        overlap = contains(sibling.outer,(sx,sy))
        rows = rows_for(geom.size,geom.dpi)
        matches = [] if overlap else [i for i, row in enumerate(rows) if contains(row,xy)]
        fixture_row = matches[0] if len(matches) == 1 else None
        key = win.generation, epoch, geom, sibling, overlap, fixture_row
        if key == self.last:
            return
        self.last = key
        self.input_seq += 1
        self.receipts += 1
        self.dpis.add(geom.dpi)
        self.emit("owned-native-pointer",slot=win.slot,generation=win.generation,hwnd=hex(win.handle),
                  epoch=epoch,seen=self.input_seq,received_monotonic_ns=at,
                  inspected_monotonic_ns=monotonic_ns(),dpi=geom.dpi,
                  coordinate_space="physical-px",client_origin=geom.origin,
                  client_size=geom.size,client_point=xy,screen_point=(sx,sy),
                  sibling_frame_intersects_point=overlap,
                  synthetic_row=RECORDS[win.slot][fixture_row][0] if fixture_row is not None else None,
                  visual_occlusion="unknown",preview_available=False,actions_enabled=False)

    def draw(self, win):
        a = self.api
        paint = Paint()
        dc = a.paint(win.handle,c.byref(paint))
        if not dc:
            return
        try:
            g = self.measure(win)
            # Even if geometry is unknown, show instructions; do not fabricate rows.
            dpi = g.dpi if g else 96
            lines = [
                f"Owned fixture {win.slot} / creation {win.generation}",
                "Manual focus only. F8 arm (30 s), F9 revoke, F6 recreate missing.",
                f"Expected native DPI {self.expect_dpi}. Evidence only; no actions.",
            ]
            for i, line in enumerate(lines):
                a.text(dc,pixel(20,dpi),pixel(12+20*i,dpi),line,len(line))
            for box, (code, amount) in zip(rows_for(g.size,dpi) if g else (),RECORDS[win.slot]):
                a.rectangle(dc,*box)
                line = f"Fictional Cedar Store       {code}       CNY {amount}"
                a.text(dc,box[0]+pixel(10,dpi),box[1]+pixel(12,dpi),line,len(line))
        finally:
            a.endpaint(win.handle,c.byref(paint))

    def callback(self, hwnd, msg, wp, lp):
        win = self.by_handle.get(hwnd)
        try:
            if win is not None:
                if msg == WM_DESTROY:
                    self.revoke("owned-window-destroy")
                elif msg == WM_NCDESTROY:
                    del self.by_handle[hwnd]
                    self.emit("owned-window-closed",slot=win.slot,generation=win.generation)
                    if not self.by_handle:
                        self.api.quit(int(self.failed))
                elif msg in (WM_ACTIVATE,WM_WINDOWPOSCHANGED,WM_CANCELMODE,WM_DPICHANGED):
                    self.revoke("known-focus-dpi-geometry-or-cancel-event")
                    if msg == WM_DPICHANGED:
                        self.api.invalidate(hwnd,None,True)
                elif msg == WM_PAINT:
                    self.draw(win)
                    return 0
                elif msg == WM_KEYDOWN and not (lp & (1 << 30)) and wp in (0x75,0x77,0x78):
                    if not self.api.input_kind(1) or self.api.foreground() != hwnd or not self.owned(win):
                        return 0
                    if wp == 0x78:  # F9
                        self.revoke("manual")
                    elif wp == 0x75 and len(self.by_handle) == 1:  # F6
                        self.open("B" if win.slot == "A" else "A")
                    elif wp == 0x77:  # F8
                        self.revoke("new-manual-arm")
                        if self.witness(win) is None:
                            g = self.measure(win)
                            self.emit("arm-unavailable",slot=win.slot,expected_dpi=self.expect_dpi,
                                      own_measured_dpi=g.dpi if g else None)
                        else:
                            self.armed = (win,self.epoch,monotonic_ns())
                            self.emit("armed",slot=win.slot,generation=win.generation,epoch=self.epoch)
                    return 0
                elif msg == WM_MOUSEMOVE and self.armed is not None:
                    if wp & 0x73 or not self.api.input_kind(2):
                        self.revoke("mouse-source-unknown-or-buttons-held")
                    else:
                        self.propose(win,decode_mouse(lp))
        except Exception:
            # ctypes callbacks must not silently swallow an exception and continue observing.
            self.failed = True
            self.armed = None
            self.api.quit(1)
            return 0
        return self.api.proc(hwnd,msg,wp,lp)

    def run(self):
        a = self.api
        try:
            self.open("A")
            self.open("B")
            msg = Message()
            while True:
                status = a.next(c.byref(msg),None,0,0)
                if status <= 0:
                    if status < 0:
                        self.failed = True
                    break
                a.translate(c.byref(msg))
                a.dispatch(c.byref(msg))
        finally:
            self.armed = None
            for hwnd in tuple(self.by_handle):
                a.destroy(hwnd)  # Only the two registered first-party windows.
        self.emit("done",recorded_geometry=self.receipts,dpi_values=sorted(self.dpis),
                  inspected_generations=sorted(self.handles_seen),native_pass=False,
                  fixture_error=self.failed)
        return 1 if self.failed else 3 if self.receipts == 0 else 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--qa-owned-windows",action="store_true")
    p.add_argument("--ack-isolated-session",action="store_true")
    p.add_argument("--expect-dpi",type=int,choices=(96,120))
    opt = p.parse_args(argv)
    if not (opt.qa_owned_windows and opt.ack_isolated_session and opt.expect_dpi):
        p.error("requires both explicit engineering flags and --expect-dpi 96 or 120")
    if sys.platform != "win32" or sys.getwindowsversion().build < 17763:
        print("NOT RUN: requires a dedicated Windows 10 1809+ desktop session.",file=sys.stderr)
        return 2
    try:
        api = Win32()
        api.set_dpi(PMV2)  # If a manifest already fixed it, exact context still must agree.
        if not api.in_per_monitor_v2():
            print("NOT RUN: Per-Monitor V2 DPI context unavailable.",file=sys.stderr)
            return 2
        return Experiment(api,opt.expect_dpi).run()
    except (AttributeError,OSError,RuntimeError):
        print("NOT RUN or interrupted: Windows QA entry failed before useful output.",file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
