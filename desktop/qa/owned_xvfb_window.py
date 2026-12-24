"""Actual native transport for the private-window 2.5 QA only.

Every window is created here on a verified xvfb-run instance, never selected by
a caller. Only its XComposite backing pixmap is sampled. XTEST is a real local
X input path on that isolated server, not a mock callback. The fictional app
changes a painted result ONLY upon receiving its own native button events.
"""
import ctypes as C
import os
from threading import RLock
from time import monotonic_ns

from PIL import Image
from desktop.dsh_visual.native import Surface
from .owned_window_readback import Witness
from .private_fixture_x11 import require_private_xvfb

WIDTH, HEIGHT = 240, 148
ORIGIN = (40, 40)
BUTTON = (18, 32, 146, 45)
MARK = (184, 99, 32, 32)
BEFORE, AFTER = 0xA33A36, 0x26995B

P, I, U, L = C.c_void_p, C.c_int, C.c_uint, C.c_ulong


class _Button(C.Structure):
    _fields_ = [
        ('type', I), ('serial', L), ('send_event', I), ('display', P),
        ('window', L), ('root', L), ('subwindow', L), ('time', L),
        ('x', I), ('y', I), ('x_root', I), ('y_root', I), ('state', U),
        ('button', U), ('same_screen', I),
    ]


class _Event(C.Union):
    _fields_ = [('type', I), ('button', _Button), ('pad', C.c_long * 24)]


def _bind(lib, name, result, *args):
    f = getattr(lib, name)
    f.restype, f.argtypes = result, args
    return f


def _inside(rect, point):
    x, y, w, h = rect
    return x <= point[0] < x + w and y <= point[1] < y + h


class Window:
    """Standalone QA process only; no inherited or caller-supplied native window."""
    def __init__(self, *, unchanged=False, observation_only=False):
        self.private = require_private_xvfb()  # before loading/connecting anything X11
        if type(observation_only) is not bool:
            raise ValueError('invalid observation fixture mode')
        self.observation_only = observation_only
        self.lock = RLock()
        self.target = self.other = self.gc = self.d = None
        self.errors = []
        self.armed = self.retired = self.pressed = self.closed = False
        self.clicks = self.presses = self.releases = self.posts = self.grabs = 0
        self.color = BEFORE
        self.unchanged = unchanged
        self.generation = monotonic_ns()
        self.x = C.CDLL('libX11.so.6')
        self.co = C.CDLL('libXcomposite.so.1')
        self.xt = None if observation_only else C.CDLL('libXtst.so.6')
        q = lambda name, ret, *args: _bind(self.x, name, ret, *args)
        if q('XInitThreads', I)() != 1:
            raise RuntimeError('Xlib thread initialization failed')
        self.open = q('XOpenDisplay', P, C.c_char_p)
        self.close_display = q('XCloseDisplay', I, P)
        self.sync = q('XSync', I, P, I)
        self.root_of = q('XDefaultRootWindow', L, P)
        self.screen_of = q('XDefaultScreen', I, P)
        self.depth = q('XDefaultDepth', I, P, I)
        self.create = q('XCreateSimpleWindow', L, P, L, I, I, U, U, U, L, L)
        self.destroy = q('XDestroyWindow', I, P, L)
        self.map = q('XMapWindow', I, P, L)
        self.move = q('XMoveWindow', I, P, L, I, I)
        self.select = q('XSelectInput', I, P, L, C.c_long)
        self.name = q('XStoreName', I, P, L, C.c_char_p)
        self.setfocus = q('XSetInputFocus', I, P, L, I, L)
        self.getfocus = q('XGetInputFocus', I, P, C.POINTER(L), C.POINTER(I))
        self.geometry = q('XGetGeometry', I, P, L, C.POINTER(L), C.POINTER(I),
                          C.POINTER(I), C.POINTER(U), C.POINTER(U), C.POINTER(U), C.POINTER(U))
        self.translate = q('XTranslateCoordinates', I, P, L, L, I, I,
                           C.POINTER(I), C.POINTER(I), C.POINTER(L))
        self.query_pointer = q('XQueryPointer', I, P, L, C.POINTER(L), C.POINTER(L),
                               C.POINTER(I), C.POINTER(I), C.POINTER(I), C.POINTER(I), C.POINTER(U))
        self.make_gc = q('XCreateGC', P, P, L, L, P)
        self.free_gc = q('XFreeGC', I, P, P)
        self.ink = q('XSetForeground', I, P, P, L)
        self.fill = q('XFillRectangle', I, P, L, P, I, I, U, U)
        self.pending = q('XPending', I, P)
        self.next = q('XNextEvent', I, P, C.POINTER(_Event))
        self.get_image = q('XGetImage', P, P, L, I, I, U, U, L, I)
        self.pixel = q('XGetPixel', L, P, I, I)
        self.free_image = q('XDestroyImage', I, P)
        self.free_pixmap = q('XFreePixmap', I, P, L)
        self.set_error = q('XSetErrorHandler', P, P)
        self.redirect = _bind(self.co, 'XCompositeRedirectWindow', None, P, L, I)
        self.named = _bind(self.co, 'XCompositeNameWindowPixmap', L, P, L)
        self.composite = _bind(self.co, 'XCompositeQueryExtension', I, P, C.POINTER(I), C.POINTER(I))
        if not observation_only:
            self.motion = _bind(self.xt, 'XTestFakeMotionEvent', I, P, I, I, I, L)
            self.button = _bind(self.xt, 'XTestFakeButtonEvent', I, P, U, I, L)
        self.callback = C.CFUNCTYPE(I, P, P)(lambda *_: self.errors.append(True) or 0)
        self.old_error = self.set_error(C.cast(self.callback, P))
        try:
            self.d = self.open(self.private.name.encode('ascii'))
            if not self.d:
                raise RuntimeError('private display unavailable')
            self.root = self.root_of(self.d)
            self.screen = self.screen_of(self.d)
            if (self.depth(self.d, self.screen) != 24 or
                    not self.composite(self.d, C.byref(I()), C.byref(I()))):
                raise RuntimeError('private 24bit Composite display required')
            self.target = self.create(self.d, self.root, *ORIGIN, WIDTH, HEIGHT, 0, 0, 0x182B3C)
            if self.target <= 1:
                raise RuntimeError('could not create owned fixture')
            self.name(self.d, self.target, b'KouWen QA - fictional owned window')
            self.select(self.d, self.target, (1<<2)|(1<<3)|(1<<15)|(1<<17)|(1<<21))
            self.redirect(self.d, self.target, 0)  # CompositeRedirectAutomatic
            self.map(self.d, self.target)
            self.setfocus(self.d, self.target, 1, 0)  # only our new private QA window
            self.gc = self.make_gc(self.d, self.target, 0, None)
            if not self.gc:
                raise RuntimeError('owned fixture drawing unavailable')
            self._paint()
            self._sync()
            self._events()  # drain creation/exposure before arming
            self.armed = True
            self.sample()
        except BaseException:
            self.close()
            raise

    def _sync(self):
        self.sync(self.d, 0)
        if self.errors:
            self.retired = True
            raise RuntimeError('X server reported an uncertain operation')

    def _events(self):
        self._sync()
        while self.pending(self.d):
            e = _Event()
            self.next(self.d, C.byref(e))
            if e.type in (10, 17, 18, 21, 22) and self.armed:
                # Focus loss, destruction, unmap, reparent, configure permanently
                # retire this incarnation, even if geometry later returns.
                self.retired = True
            if e.type == 12:
                self._paint()
            if e.type in (4, 5):
                b = e.button
                if b.send_event or b.window != self.target or b.button != 1:
                    self.retired = True
                elif e.type == 4:
                    self.presses += 1
                    self.pressed = _inside(BUTTON, (b.x, b.y))
                else:
                    self.releases += 1
                    if self.pressed and _inside(BUTTON, (b.x, b.y)):
                        self.clicks += 1
                        if not self.unchanged:
                            self.color = AFTER
                        self._paint()
                    self.pressed = False
        self._sync()

    def _paint(self):
        for color, rect in ((0x182B3C, (0, 0, WIDTH, HEIGHT)),
                            (0xD5EAF6, BUTTON), (self.color, MARK)):
            self.ink(self.d, self.gc, color)
            self.fill(self.d, self.target, self.gc, *rect)

    def sample(self):
        with self.lock:
            self.private._check_current()
            if self.retired or not self.target or not self.d:
                raise PermissionError('owned fixture retired')
            self._events()
            focus, revert = L(), I()
            self.getfocus(self.d, C.byref(focus), C.byref(revert))
            root, gx, gy, w, h, border, depth = L(), I(), I(), U(), U(), U(), U()
            x, y, child = I(), I(), L()
            if (self.retired or focus.value != self.target or
                    not self.geometry(self.d, self.target, *(C.byref(v) for v in
                                                           (root,gx,gy,w,h,border,depth))) or
                    not self.translate(self.d,self.target,self.root,0,0,C.byref(x),C.byref(y),C.byref(child)) or
                    root.value != self.root or border.value != 0 or depth.value != 24 or
                    (w.value,h.value) != (WIDTH,HEIGHT) or (x.value,y.value) != ORIGIN):
                self.retired = True
                raise PermissionError('owned foreground changed')
            self._sync()
            return Witness(Surface(self.target, WIDTH, HEIGHT, self.root, os.getpid(), self.generation), ORIGIN)

    def pixels(self):
        with self.lock:
            self.sample()
            pixmap = self.named(self.d, self.target)
            self._sync()
            if not pixmap:
                raise RuntimeError('owned backing unavailable')
            image = None
            try:
                image = self.get_image(self.d, pixmap, 0, 0, WIDTH, HEIGHT, L(-1).value, 2)
                self._sync()
                if not image:
                    raise RuntimeError('owned image unavailable')
                data = bytearray()
                for y in range(HEIGHT):
                    for x in range(WIDTH):
                        data.extend((self.pixel(image,x,y)&0xffffff).to_bytes(3,'big'))
                self.grabs += 1
                self.sample()
                return Image.frombytes('RGB',(WIDTH,HEIGHT),bytes(data))
            finally:
                if image:
                    self.free_image(image)
                self.free_pixmap(self.d, pixmap)
                self._sync()

    def click(self, witness, point):
        if self.observation_only:
            raise PermissionError('observation-only fixture; no native input')
        with self.lock:
            if self.posts or self.sample() != witness or not (0 <= point[0] < WIDTH and 0 <= point[1] < HEIGHT):
                raise PermissionError('retired or out-of-range click')
            # One attempt, including failures after pointer motion. No reissue.
            self.posts += 1
            x, y = ORIGIN[0]+point[0], ORIGIN[1]+point[1]
            if not self.motion(self.d, self.screen, x, y, 0):
                raise RuntimeError('private motion refused')
            self._sync()
            root, child, rx, ry, wx, wy, mask = L(), L(), I(), I(), I(), I(), U()
            if (self.sample() != witness or not self.query_pointer(self.d,self.root,
                     *(C.byref(v) for v in (root,child,rx,ry,wx,wy,mask))) or
                    child.value != self.target or (rx.value,ry.value) != (x,y) or mask.value):
                raise PermissionError('private pointer not at original target')
            try:
                if not self.button(self.d, 1, 1, 0):
                    raise RuntimeError('private button down refused')
            finally:
                if not self.button(self.d, 1, 0, 0):
                    raise RuntimeError('private button up refused')
            self._sync()
            self._events()

    def switch_away_and_back(self):
        """Negative test only; creates another own window, no unrelated app."""
        with self.lock:
            self.sample()
            self.other = self.create(self.d, self.root, 350, 40, 90, 80, 0, 0, 0x121212)
            self.map(self.d,self.other)
            self.setfocus(self.d,self.other,1,0)
            self._sync()
            self.setfocus(self.d,self.target,1,0)
            self._sync()

    def close(self):
        with self.lock:
            if self.closed:
                return
            self.closed=self.retired=True
            if self.d:
                if self.gc:self.free_gc(self.d,self.gc)
                for xid in (self.target,self.other):
                    if xid:self.destroy(self.d,xid)
                self.sync(self.d,0)
                self.close_display(self.d)
                self.d=None
            self.set_error(self.old_error)

    def __enter__(self):
        return self

    def __exit__(self,*_):
        self.close()
