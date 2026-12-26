"""Local synthetic target and OS API doubles; never touches a real desktop."""
import ctypes as c
from dataclasses import replace
from unittest import TestCase
from unittest.mock import Mock
from threading import Event, Thread

from PIL import Image

from desktop.control.readback import TargetScope
from . import macos, windows
from .native import ForegroundScreen, Surface
from .pet_scope import BoundScreen, review_target


class NativeScope(TestCase):
    target = Surface(42, 8, 6, 1, 123, 777)
    click = dict(action="click", x=2, y=2)

    def setUp(self):
        self.backend = Mock()
        self.backend.surface.return_value = self.target
        self.backend.grab.return_value = Image.new("RGB", (16, 12))
        self.backend.ready.return_value = True
        self.screen = ForegroundScreen(self.backend)
        self.frame = self.screen.capture()

    def test_local_review_retains_scope_not_input_permit(self):
        frame = self.frame
        self.assertEqual(frame.target_scope, TargetScope(123, 1, 8, 6, 777))
        self.assertEqual((frame.width, frame.height), (16, 12))
        current = self.screen.capture_for_review(frame, lambda: True)
        self.assertIsNotNone(current)
        self.assertIsNot(current, frame)
        self.assertTrue(frame.matches(current))
        self.assertTrue(self.screen.review_capture_is_current(current))
        self.assertFalse(self.screen.review_target_is_current(current))
        self.assertFalse(self.screen.apply(current, self.click, lambda: False))
        self.backend.surface.return_value = replace(self.target, owner=124)
        self.assertFalse(self.screen.review_capture_is_current(current))
        self.backend.surface.return_value = self.target
        self.assertFalse(self.screen.review_capture_is_current(current))  # drift retired this view
        self.backend.send.assert_not_called()

    def test_known_change_before_review_never_reads_replacement_pixels(self):
        for delta in (dict(owner=124), dict(display=2), dict(focus=43), dict(generation=778),
                      dict(width=16, height=12), dict(generation=None), dict(display=True),
                      dict(focus=42.), dict(owner=True), dict(width=8.), dict(generation=777.)):
            with self.subTest(delta=delta):
                self.backend.surface.return_value = replace(self.target, **delta)
                self.assertIsNone(self.screen.capture_for_review(self.frame, lambda: True))
        self.backend.grab.assert_called_once_with(self.target)
        self.backend.send.assert_not_called()

    def test_missing_malformed_stopped_review_does_not_grab(self):
        for previous, active in ((None, True), (replace(self.frame, target_scope=None), True),
                                 (replace(self.frame, target_scope={"owner": 123}), True),
                                 (replace(self.frame, width=16.), True), (self.frame, False)):
            self.assertIsNone(self.screen.capture_for_review(previous, lambda: active))
        self.backend.grab.assert_called_once()
        self.assertIsNone(self.screen.frame)

    def test_changed_during_grab_or_encoding_and_changed_pixel_scale_not_exposed(self):
        for seq in ([self.target, replace(self.target, owner=124)],
                    [self.target, self.target, replace(self.target, generation=778)]):
            self.backend.surface.side_effect = seq
            self.assertIsNone(self.screen.capture_for_review(self.frame, lambda: True))
            self.assertIsNone(self.screen.frame)
        self.backend.surface.side_effect = None
        self.backend.grab.return_value = Image.new("RGB", (24, 18))
        self.assertIsNone(self.screen.capture_for_review(self.frame, lambda: True))
        self.assertFalse(self.screen.review_target_is_current(self.frame))
        self.backend.send.assert_not_called()

    def test_drift_at_apply_recapture_or_last_ready_vetoes_input(self):
        # Just after initial admit, before recapture: refuse replacement without a grab.
        self.backend.surface.side_effect = [self.target, replace(self.target, display=2)]
        self.assertFalse(self.screen.apply(self.frame, self.click, lambda: False))
        self.backend.grab.assert_called_once()
        self.backend.surface.side_effect = None
        frame = self.screen.capture()

        def change(*_):
            self.backend.surface.return_value = replace(self.target, owner=124)
            return True
        self.backend.ready.side_effect = change
        self.assertFalse(self.screen.apply(frame, self.click, lambda: False))
        self.backend.send.assert_not_called()

    def test_malformed_fresh_sample_has_no_permit_and_never_grabs(self):
        for surface in (None, object(), replace(self.target, display=-1),
                        replace(self.target, owner=0), replace(self.target, generation=True)):
            self.backend.surface.return_value = surface
            with self.assertRaises(ValueError):
                self.screen.capture()
            self.assertIsNone(self.screen.frame)
        self.backend.grab.assert_called_once()


class BoundSourceEpoch(TestCase):
    """Actual private BoundScreen + ForegroundScreen, fictional pixels only."""
    target = Surface(42, 8, 6, 1, 123, 777)

    def setUp(self):
        self.backend = Mock()
        self.backend.surface.return_value = self.target
        self.backend.grab.return_value = Image.new("RGB", (16, 12))
        self.active = True
        self.backend.ready.return_value = True
        self.present = Mock(return_value=True)
        self.owner = Mock(return_value=True)
        self.screen = self.new_source()

    def new_source(self):
        return BoundScreen(ForegroundScreen(self.backend), self.target,
                           lambda: self.active, True, self.present,
                           self.owner, lambda: None)

    def no_revival(self, frame):
        self.backend.surface.return_value = self.target
        self.active = True
        grabs = self.backend.grab.call_count
        samples = self.backend.surface.call_count
        checks = self.present.call_count, self.owner.call_count
        self.assertIsNone(self.screen.frame)
        self.assertFalse(self.screen.current())
        self.assertFalse(self.screen.review_target_is_current(frame))
        self.assertFalse(self.screen.review_capture_is_current(frame))
        self.assertIsNone(self.screen.capture_for_review(frame, lambda: True))
        with self.assertRaises(PermissionError):
            self.screen.capture()
        self.assertFalse(self.screen.apply(frame, dict(action="click", x=2, y=2), lambda: False))
        self.assertEqual(self.backend.grab.call_count, grabs)
        self.assertEqual(self.backend.surface.call_count, samples)
        self.assertEqual((self.present.call_count, self.owner.call_count), checks)
        self.assertIsNone(self.screen.raw.frame)
        self.assertIsNone(self.screen.raw._review_frame)
        self.backend.send.assert_not_called()

    def test_observed_generation_change_never_reexposes_old_or_new_frame(self):
        frame = self.screen.capture()
        self.assertTrue(self.screen.review_target_is_current(frame))
        self.backend.surface.return_value = replace(self.target, generation=778)
        self.assertFalse(self.screen.review_target_is_current(frame))
        self.no_revival(frame)
        # A separate genuine source incarnation can still start; the old
        # source does not become valid even for the same window and owner IDs.
        successor = self.new_source()
        new = successor.capture()
        self.assertTrue(successor.review_target_is_current(new))
        self.assertFalse(self.screen.review_target_is_current(new))
        self.assertFalse(self.screen.review_target_is_current(frame))

    def test_review_capture_is_retired_on_owner_loss(self):
        frame = self.screen.capture()
        review = self.screen.capture_for_review(frame, lambda: True)
        self.assertTrue(self.screen.review_capture_is_current(review))
        self.backend.surface.return_value = replace(self.target, owner=124)
        self.assertFalse(self.screen.review_capture_is_current(review))
        self.no_revival(review)
        self.assertIsNone(self.screen.raw._review_frame)

    def test_inner_native_recheck_observes_change_then_same_ids_return(self):
        frame = self.screen.capture()
        self.backend.surface.side_effect = [self.target, replace(self.target, focus=43)]
        self.assertFalse(self.screen.review_target_is_current(frame))
        self.backend.surface.side_effect = None
        self.no_revival(frame)

    def test_native_grab_failure_does_not_reopen_source(self):
        def changed(_):
            self.backend.surface.return_value = replace(self.target, generation=778)
            return Image.new("RGB", (16, 12))
        self.backend.grab.side_effect = changed
        with self.assertRaises(RuntimeError):
            self.screen.capture()
        self.backend.grab.side_effect = None
        self.no_revival(None)

    def test_failed_original_readback_retires_frame_slot(self):
        frame = self.screen.capture()
        def changed(_):
            self.backend.surface.return_value = replace(self.target, generation=778)
            return Image.new("RGB", (16, 12))
        self.backend.grab.side_effect = changed
        self.assertIsNone(self.screen.capture_for_review(frame, lambda: True))
        self.backend.grab.side_effect = None
        self.no_revival(frame)

    def test_inflight_grab_cannot_publish_after_observed_stop(self):
        entered, release = Event(), Event()
        results = []
        def blocked(_):
            entered.set()
            if not release.wait(2):
                raise RuntimeError("fictional grab wait expired")
            return Image.new("RGB", (16, 12))
        self.backend.grab.side_effect = blocked
        def capture():
            try:
                results.append(self.screen.capture())
            except Exception as exc:
                results.append(type(exc))
        worker = Thread(target=capture, daemon=True)
        worker.start()
        try:
            self.assertTrue(entered.wait(2))
            self.active = False
            self.assertFalse(self.screen.current())
            self.active = True  # old activity returning is not a new grant
        finally:
            release.set()
            worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(len(results), 1)
        self.assertIn(results[0], (PermissionError, RuntimeError))
        self.backend.grab.side_effect = None
        self.no_revival(None)

    def test_unknown_owner_sample_retires_without_replacing_exception(self):
        frame = self.screen.capture()
        self.backend.surface.side_effect = OSError("fictional missing owner")
        with self.assertRaises(OSError):
            self.screen.current()
        self.backend.surface.side_effect = None
        self.no_revival(frame)

    def test_normal_fresh_capture_does_not_retire_source_for_old_argument(self):
        first = self.screen.capture()
        second = self.screen.capture()
        self.assertIsNot(first, second)
        self.assertFalse(self.screen.review_target_is_current(first))
        self.assertTrue(self.screen.review_target_is_current(second))
        self.assertTrue(self.screen.current())
        self.assertIsNotNone(self.screen.capture())


class PlatformScope(TestCase):
    def win(self):
        win = windows.Windows.__new__(windows.Windows)
        win.api = u = Mock()
        win.kernel = k = Mock()
        u.GetForegroundWindow.return_value = 42
        u.GetSystemMetrics.side_effect = lambda n: {80: 1, 0: 8, 1: 6}[n]

        def owner(hwnd, ptr):
            c.cast(ptr, c.POINTER(windows.w.DWORD)).contents.value = 123
            return 1
        def times(handle, start, *_):
            t = c.cast(start, c.POINTER(windows.w.FILETIME)).contents
            t.dwHighDateTime, t.dwLowDateTime = 1, 9
            return 1
        u.GetWindowThreadProcessId.side_effect = owner
        u.MonitorFromWindow.return_value = 123456
        k.OpenProcess.return_value = 99
        k.GetProcessTimes.side_effect = times
        return win

    def test_windows_uses_actual_monitor_and_process_start_releases_handle(self):
        win = self.win()
        self.assertEqual(win.surface(), Surface(42, 8, 6, 123456, 123, (1 << 32) + 9))
        win.api.MonitorFromWindow.assert_called_once_with(42, 0)
        win.kernel.OpenProcess.assert_called_once_with(0x1000, False, 123)
        win.kernel.CloseHandle.assert_called_once_with(99)
        win.kernel.GetProcessTimes.side_effect = None
        win.kernel.GetProcessTimes.return_value = 0
        with self.assertRaises(RuntimeError):
            win.surface()
        self.assertEqual(win.kernel.CloseHandle.call_count, 2)

    def test_windows_unavailable_monitor_or_process_does_not_fall_back(self):
        win = self.win()
        win.api.MonitorFromWindow.return_value = 0
        with self.assertRaises(RuntimeError):
            win.surface()
        win.kernel.OpenProcess.assert_not_called()
        win.api.MonitorFromWindow.return_value = 14
        win.kernel.OpenProcess.return_value = None
        with self.assertRaises(RuntimeError):
            win.surface()
        win.kernel.OpenProcess.assert_called_once_with(0x1000, False, 123)
        win.kernel.GetProcessTimes.assert_not_called()

    def mac(self):
        mac = macos.Mac.__new__(macos.Mac)
        mac.app, mac.q = Mock(), Mock()
        q = mac.q
        q.kCGWindowNumber, q.kCGWindowOwnerPID, q.kCGWindowLayer = "id", "owner", "layer"
        mac.windows = lambda: [dict(id=42, owner=123, layer=0)]
        mac.app.NSScreen.screens.return_value = [object()]
        q.CGMainDisplayID.return_value = 14
        sz = q.CGDisplayBounds.return_value.size
        sz.width, sz.height = 8., 6.
        front = mac.app.NSWorkspace.sharedWorkspace.return_value.frontmostApplication.return_value
        front.processIdentifier.return_value = 123
        front.launchDate.return_value.timeIntervalSince1970.return_value = 1000.25
        return mac

    def test_selection_rechecks_windows_and_mac_without_pixels_or_input(self):
        for backend in (self.win(), self.mac()):
            with self.subTest(driver=type(backend).__name__):
                backend.grab = Mock(side_effect=AssertionError)
                backend.send = Mock(side_effect=AssertionError)
                screen = ForegroundScreen(backend)
                self.assertEqual(review_target(screen, lambda: True), backend.surface())
                if isinstance(backend, windows.Windows):
                    backend.api.GetForegroundWindow.side_effect = [42, 43]
                else:
                    backend.q.CGMainDisplayID.side_effect = [14, 15]
                with self.assertRaises(PermissionError):
                    review_target(screen, lambda: True)
                backend.grab.assert_not_called()
                backend.send.assert_not_called()

    def test_selection_stops_between_samples(self):
        backend = self.win()
        checks = iter([True, False])
        with self.assertRaises(PermissionError):
            review_target(ForegroundScreen(backend), lambda: next(checks))
        backend.api.GetForegroundWindow.assert_called_once()
        backend.kernel.CloseHandle.assert_called_once_with(99)

    def test_mac_observes_single_display_owner_generation_requires_launch_date(self):
        mac = self.mac()
        q = mac.q
        front = mac.app.NSWorkspace.sharedWorkspace.return_value.frontmostApplication.return_value
        self.assertEqual(mac.surface(), Surface(42, 8, 6, 14, 123, 1_000_250_000))
        front.launchDate.return_value = None
        with self.assertRaises(RuntimeError):
            mac.surface()
        q.CGMainDisplayID.return_value = 0
        with self.assertRaises(RuntimeError):
            mac.surface()
