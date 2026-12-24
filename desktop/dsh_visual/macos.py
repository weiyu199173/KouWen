"""macOS 14+ ScreenCaptureKit display capture and foreground Quartz events."""
import io
import math
import operator
from threading import Event

from .native import Surface

KEYS = dict(Tab=48, Left=123, Up=126, Right=124, Down=125, space=49, Escape=53, BackSpace=51)


def receive(start):
    ready = Event()
    result = []

    def done(value, error):
        result.extend((value, error))
        ready.set()

    start(done)
    if not ready.wait(5) or result[1] is not None or result[0] is None:
        raise RuntimeError("ScreenCaptureKit could not capture")
    return result[0]


class Mac:
    def __init__(self):
        import AppKit
        import Quartz
        import ScreenCaptureKit
        self.app, self.q, self.sc = AppKit, Quartz, ScreenCaptureKit
        if not Quartz.CGPreflightScreenCaptureAccess():
            raise PermissionError("Screen Recording required")

    def windows(self):
        q = self.q
        options = q.kCGWindowListOptionOnScreenOnly | q.kCGWindowListExcludeDesktopElements
        return q.CGWindowListCopyWindowInfo(options, q.kCGNullWindowID) or ()

    def surface(self):
        q = self.q
        if len(self.app.NSScreen.screens()) != 1:
            raise RuntimeError("Requires one active screen")
        display = q.CGMainDisplayID()
        if not display:  # CGDirectDisplayID 0 is kCGNullDirectDisplay.
            raise RuntimeError("Foreground display unavailable")
        size = q.CGDisplayBounds(display).size
        front = self.app.NSWorkspace.sharedWorkspace().frontmostApplication()
        if front is None:
            raise RuntimeError("No frontmost application")
        owner = front.processIdentifier()
        # AppKit can omit launchDate (e.g. apps not launched by LaunchServices).
        # Never substitute PID, a wall-clock sample or a fixed generation.
        launched = front.launchDate()
        seconds = launched.timeIntervalSince1970() if launched is not None else None
        if type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds <= 0:
            raise RuntimeError("Application instance unavailable")
        start = int(seconds * 1_000_000)
        top = next((w for w in self.windows() if w[q.kCGWindowLayer] == 0), None)
        if not top or top[q.kCGWindowOwnerPID] != owner:
            raise RuntimeError("No stable top window")
        return Surface(int(top[q.kCGWindowNumber]), int(size.width), int(size.height), display, owner, start)

    def grab(self, target):
        from PIL import Image
        sc, app = self.sc, self.app
        content = receive(lambda cb: sc.SCShareableContent
                          .getShareableContentExcludingDesktopWindows_onScreenWindowsOnly_completionHandler_(
                              False, True, cb))
        display = next(d for d in content.displays() if d.displayID() == target.display)
        source = sc.SCContentFilter.alloc().initWithDisplay_excludingWindows_(display, [])
        config = sc.SCStreamConfiguration.alloc().init()
        config.setWidth_(target.width)
        config.setHeight_(target.height)
        config.setShowsCursor_(False)
        image = receive(lambda cb: sc.SCScreenshotManager
                        .captureImageWithFilter_configuration_completionHandler_(source, config, cb))
        bitmap = app.NSBitmapImageRep.alloc().initWithCGImage_(image)
        data = bitmap.representationUsingType_properties_(app.NSBitmapImageFileTypePNG, {})
        return Image.open(io.BytesIO(bytes(data)), formats=("PNG",))

    def ready(self, target, point):
        q = self.q
        state = q.kCGEventSourceStateCombinedSessionState
        if (not q.CGPreflightPostEventAccess()
                or any(q.CGEventSourceButtonState(state, i) for i in range(5))
                or any(q.CGEventSourceKeyState(state, i) for i in range(128))):
            return False
        if point is None:
            return True
        for window in self.windows():
            try:
                b = window[q.kCGWindowBounds]
                if (b["X"] <= point[0] < b["X"] + b["Width"]
                        and b["Y"] <= point[1] < b["Y"] + b["Height"]):
                    # Bind the actual first hit's owner as well as its window
                    # number. Independent before/after Surface samples do not
                    # supply a missing or contradictory owner for this hit.
                    # PyObjC CFNumber wrappers can be int subclasses.
                    focus, owner = window[q.kCGWindowNumber], window[q.kCGWindowOwnerPID]
                    return (isinstance(focus, int) and not isinstance(focus, bool)
                            and isinstance(owner, int) and not isinstance(owner, bool)
                            and operator.index(focus) == target.focus
                            and operator.index(owner) == target.owner)
            except (KeyError, TypeError, ValueError, OverflowError):
                return False  # Never skip a malformed candidate to find one behind it.
        return False

    def ready_scroll(self, target, point):
        return (point is not None and callable(getattr(self.q, "CGEventCreateScrollWheelEvent2", None))
                and self.ready(target, point))

    def scroll(self, target, point, wheel):
        # Freefall (MIT, Copyright (c) 2026 Freefall contributors), 67d3757,
        # app/Sources/FreefallClient/EventPoster.swift: line-unit wheel at the reviewed point.
        # One vertical tick only, through the same foreground HID path. No click or held input.
        if type(wheel) is not int or wheel not in (-1, 1):
            raise ValueError("Invalid wheel direction")
        q = self.q
        event = q.CGEventCreateScrollWheelEvent2(None, q.kCGScrollEventUnitLine, 1, wheel, 0, 0)
        if event is None:
            raise RuntimeError("Wheel event creation failed")
        q.CGEventSetLocation(event, point)
        q.CGEventPost(q.kCGHIDEventTap, event)

    def send(self, target, point, key):
        q = self.q
        if point is None:
            down, up = [q.CGEventCreateKeyboardEvent(None, KEYS[key], pressed) for pressed in (True, False)]
        else:
            down, up = [q.CGEventCreateMouseEvent(None, kind, point, q.kCGMouseButtonLeft)
                        for kind in (q.kCGEventLeftMouseDown, q.kCGEventLeftMouseUp)]
        if down is None or up is None:
            raise RuntimeError("Event creation failed")
        try:
            q.CGEventPost(q.kCGHIDEventTap, down)
        finally:
            q.CGEventPost(q.kCGHIDEventTap, up)
