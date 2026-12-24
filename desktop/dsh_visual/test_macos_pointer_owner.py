"""Software-only regression for the actual Mac foreground pointer gate.

No Quartz, AppKit, ScreenCaptureKit, permission request or device is opened.
The synthetic WindowServer records are contradictory on purpose; this does
not claim a real macOS version reuses a CGWindowID within a session.
"""
from dataclasses import replace
from unittest import TestCase
from unittest.mock import Mock

from PIL import Image

from .macos import Mac
from .native import ForegroundScreen, Surface


class BridgedInteger(int):
    # PyObjC OC_PythonLong is an int subclass, not necessarily exact type int.
    # This pure Python stand-in checks the integer contract, not the real ABI.
    pass


class MacPointerOwner(TestCase):
    target = Surface(45, 100, 50, 1, 22, 100)

    def setUp(self):
        self.mac = Mac.__new__(Mac)
        self.mac.q = q = Mock()
        q.CGPreflightPostEventAccess.return_value = True
        q.CGEventSourceButtonState.return_value = False
        q.CGEventSourceKeyState.return_value = False
        q.kCGWindowBounds, q.kCGWindowNumber, q.kCGWindowOwnerPID = "rect", "id", "pid"
        self.rect = dict(X=0, Y=0, Width=100, Height=50)
        self.records = [self.record()]
        self.mac.windows = lambda: self.records
        self.mac.surface = lambda: self.target
        self.mac.grab = lambda _: Image.new("RGB", (100, 50))

    def record(self, **changes):
        return dict(rect=self.rect, id=self.target.focus, pid=self.target.owner) | changes

    def assertPointer(self, allowed, target=None):
        target = target or self.target
        self.assertIs(self.mac.ready(target, (10, 20)), allowed)
        self.assertIs(self.mac.ready_scroll(target, (10, 20)), allowed)

    def test_exact_first_hit_requires_same_window_and_owner(self):
        self.assertPointer(True)
        self.records = [self.record(id=BridgedInteger(45), pid=BridgedInteger(22))]
        self.assertPointer(True)
        self.records = [self.record(id=46)]
        self.assertPointer(False)
        self.records = [self.record(pid=23)]
        self.assertPointer(False)
        # First hit vetoes even if a later record has the expected owner.
        self.records = [self.record(pid=23), self.record()]
        self.assertPointer(False)
        # A window that does not cover the selected point is not a hit.
        self.records = [self.record(pid=23, rect=dict(X=50, Y=0, Width=50, Height=50)),
                        self.record()]
        self.assertPointer(True)
        self.mac.q.CGEventPost.assert_not_called()

    def test_missing_or_non_integral_hit_identity_rejects(self):
        for field, bad in (("id", None), ("id", 45.0), ("id", "45"),
                           ("id", True), ("pid", None), ("pid", 22.0),
                           ("pid", "22"), ("pid", False)):
            with self.subTest(field=field, bad=bad):
                self.records = [self.record(**{field:bad})]
                self.assertPointer(False)
        for missing in ("id", "pid"):
            with self.subTest(missing=missing):
                record = self.record()
                del record[missing]
                self.records = [record]
                self.assertPointer(False)
        # A Boolean must not masquerade as an integer process ID.
        self.records = [self.record(pid=True)]
        self.assertPointer(False, replace(self.target, owner=1))
        self.mac.q.CGEventPost.assert_not_called()

    def test_real_shared_apply_vetoes_wrong_owner_even_if_surface_samples_match(self):
        self.records = [self.record(pid=23)]
        for action in ("click", "scroll_up", "scroll_down"):
            with self.subTest(action=action):
                self.mac.q.reset_mock()
                screen = ForegroundScreen(self.mac)
                frame = screen.capture()
                self.assertFalse(screen.apply(
                    frame, dict(action=action, x=10, y=20), lambda: False))
                self.mac.q.CGEventPost.assert_not_called()
                self.mac.q.CGEventCreateMouseEvent.assert_not_called()
                self.mac.q.CGEventCreateScrollWheelEvent2.assert_not_called()
                self.assertFalse(screen.apply(
                    frame, dict(action=action, x=10, y=20), lambda: False))
