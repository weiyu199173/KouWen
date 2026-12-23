"""Narrow 2.5 QA boundary: one newly created synthetic X11 window on private Xvfb.

No production provider, display/XID/user coordinates from a CLI, or shared-screen capture.
The only input is one button-1 click with an exact local pixel target; there is no keyboard,
clipboard, arbitrary window lookup, activation, fallback, or retry. The transport is a
test fixture, not a Linux Wayland driver or an expansion of Platform.open().
"""
from dataclasses import dataclass
from threading import RLock

from desktop.dsh_visual.native import ForegroundScreen, Surface


@dataclass(frozen=True)
class Witness:
    surface: Surface
    origin: tuple[int, int]

    def check(self):
        if (type(self.surface) is not Surface or self.surface.generation is None
                or type(self.origin) is not tuple or len(self.origin) != 2
                or any(type(v) is not int or v < 0 for v in self.origin)):
            raise ValueError('unbound owned window')
        self.surface.witness()


class OwnedBoundary:
    """Only a fixture's original incarnation may be observed or receive one click.

    Native transport owns its display and window, and reports foreground/geometry
    samples plus observed retirement events. The original ForegroundScreen checks
    fresh pixels and consumes the reviewed Frame before crossing this boundary.
    """
    def __init__(self, native):
        self.native = native
        self.lock = RLock()
        self.retired = False
        self.attempted = False
        self.grabs = 0
        self.initial = native.sample()
        self.initial.check()

    def _current(self):
        if self.retired:
            raise PermissionError('owned window retired')
        try:
            witness = self.native.sample()
            witness.check()
            if witness != self.initial:
                raise PermissionError('owned window changed')
        except Exception:
            self.retired = True
            raise
        return witness

    def surface(self):
        with self.lock:
            return self._current().surface

    def grab(self, target):
        with self.lock:
            if self._current().surface != target:
                raise PermissionError('not the original owned window')
            try:
                image = self.native.pixels()
                self.grabs += 1
                if image.size != (target.width, target.height):
                    raise PermissionError('pixel map changed')
                self._current()
                return image
            except Exception:
                self.retired = True
                raise

    @staticmethod
    def _point(target, point):
        return (type(point) is tuple and len(point) == 2 and
                all(type(v) is int for v in point) and
                0 <= point[0] < target.width and 0 <= point[1] < target.height)

    def ready(self, target, point):
        with self.lock:
            try:
                return (self._current().surface == target and not self.attempted
                        and self._point(target, point))
            except Exception:
                return False

    def send(self, target, point, key):
        with self.lock:
            if key is not None or not self.ready(target, point):
                raise PermissionError('not the original admitted click')
            self.attempted = True
            try:
                self.native.click(self.initial, point)
                self._current()
            except Exception:
                # ForegroundScreen treats exceptions after entering send as unknown,
                # so an uncertain native receipt cannot authorize another click.
                self.retired = True
                raise

    def open(self):
        self.surface()
        return ForegroundScreen(self)
