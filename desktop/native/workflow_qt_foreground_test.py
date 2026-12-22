import ctypes
from ctypes import wintypes
import sys
import threading
from types import SimpleNamespace
import unittest

from ..execution.workflow import BrowserScope
from ..execution.workflow_guard import Loss, SourceCheckpoint, SourceHandoffGate, Stage
from .workflow_qt_foreground import (_GUI_AGE_LIMIT, _LOSS_EVENT_NAMES, _Win32Reader,
    _Witness, _install_qt_watch, bind_qt_source, ForegroundUnavailable, QtFixtureScope)


class _Clock:
    at = 1.0
    def __call__(self):
        return self.at


class _Reader:
    ok = True
    def __init__(self):
        self.calls = []
        self.enter = None
        self.release = None
    def good(self, *args):
        self.calls.append(args)
        if self.enter is not None:
            self.enter.set()
            if not self.release.wait(2):
                raise TimeoutError("test did not release native reader")
        if isinstance(self.ok, Exception):
            raise self.ok
        return self.ok


class _Signal:
    def __init__(self):
        self.callback = None
    def connect(self, callback):
        self.callback = callback
    def emit(self, *values):
        self.callback(*values)


class _Object:
    def __init__(self, parent):
        self.parent = parent


class _Timer(_Object):
    def __init__(self, parent):
        super().__init__(parent)
        self.timeout = _Signal()
        self.running = False
    def setInterval(self, ms):
        self.ms = ms
    def setTimerType(self, timer):
        self.kind = timer
    def start(self):
        self.running = True
    def stop(self):
        self.running = False


class _Widget:
    def __init__(self):
        self.destroyed = _Signal()
        self.visible = self.active = True
        self.minimized = False
        self.gui_thread = threading.get_ident()
    def installEventFilter(self, obj):
        self.filter = obj
    def isVisible(self):
        if threading.get_ident() != self.gui_thread:
            raise AssertionError("Qt called from native worker")
        return self.visible
    def isActiveWindow(self):
        return self.active
    def isMinimized(self):
        return self.minimized


class _Application:
    state = "active"
    def __init__(self):
        self.applicationStateChanged = _Signal()
        self.aboutToQuit = _Signal()
    def applicationState(self):
        return self.state


def _watch(witness):
    core = SimpleNamespace(
        QObject=_Object, QTimer=_Timer,
        QEvent=SimpleNamespace(Type=SimpleNamespace(**{n:n for n in _LOSS_EVENT_NAMES})),
        Qt=SimpleNamespace(ApplicationState=SimpleNamespace(ApplicationActive="active"),
                           TimerType=SimpleNamespace(PreciseTimer="precise")),
    )
    widget, app = _Widget(), _Application()
    return _install_qt_watch(widget, app, core, witness), widget, app


class WitnessTests(unittest.TestCase):
    def _new(self, *, latch=None, maintain_gui=True):
        clock, read, reasons = _Clock(), _Reader(), []
        scope = BrowserScope(8881, "owned")
        witness = _Witness(scope, 981, 45, 89, read, latch if latch else reasons.append, clock=clock)
        if maintain_gui:
            witness._gui_tick(True)
        return witness, scope, clock, read, reasons

    def test_exact_scope_and_new_random_generation(self):
        w, s, _, reader, _ = self._new()
        other, _, _, _, _ = self._new()
        self.assertIsNone(w.sample(BrowserScope(8881, "duplicate")))
        self.assertIsNone(w.sample(BrowserScope(8882, "owned")))
        self.assertEqual(reader.calls, [])
        self.assertEqual(w.sample(s).browser_window, "owned")
        self.assertEqual(w.sample(s).foreground_epoch, 1)
        self.assertEqual(reader.calls, [(981, 45, 89)] * 2)
        self.assertNotEqual(w.sample(s).native_generation, other.sample(s).native_generation)

    def test_fixture_scope_never_aliases_the_http_browser_scope(self):
        _, _, clock, reader, _ = self._new()
        scope = QtFixtureScope("qt-" + "f"*36)
        native = _Witness(scope, 981, 45, 89, reader, lambda _:None, clock=clock)
        native._gui_tick(True)
        self.assertIsNone(native.sample(BrowserScope(1,scope.window)))
        self.assertEqual(native.sample(scope).browser_window,scope.window)

    def test_matches_widget_never_reads_replacement_or_non_gui_thread(self):
        w, _, _, _, _ = self._new()
        handle = object()
        widget = SimpleNamespace(windowHandle=lambda:handle, effectiveWinId=lambda:981)
        w._qt_identity = (widget, handle, threading.get_ident())
        self.assertTrue(w.matches_widget(widget))
        wrong = SimpleNamespace(windowHandle=lambda:handle, effectiveWinId=lambda:981)
        self.assertFalse(w.matches_widget(wrong))
        result=[]
        worker=threading.Thread(target=lambda:result.append(w.matches_widget(widget)))
        worker.start(); worker.join(1)
        self.assertEqual(result,[False])
        widget.effectiveWinId = lambda:982
        self.assertFalse(w.matches_widget(widget))
        widget.effectiveWinId = lambda:981
        widget.windowHandle = lambda:object()
        self.assertFalse(w.matches_widget(widget))

    def test_foreground_loss_latches_and_return_never_rearms(self):
        w, s, _, reader, losses = self._new()
        reader.ok = False
        self.assertIsNone(w.sample(s))
        reader.ok = True
        w._gui_tick(True)
        self.assertIsNone(w.sample(s))
        self.assertEqual(reader.calls, [(981, 45, 89)])
        self.assertEqual(losses, [Loss.SOURCE_LOST])

    def test_native_exception_and_unknown_response_deny(self):
        for result, reason in ((OSError("unavailable"), Loss.OBSERVATION_UNAVAILABLE),
                               (1, Loss.SOURCE_LOST), (None, Loss.SOURCE_LOST)):
            with self.subTest(result=result):
                w, s, _, r, losses = self._new()
                r.ok = result
                self.assertIsNone(w.sample(s))
                self.assertEqual(losses, [reason])

    def test_no_initial_gui_observation_deny_without_native_query(self):
        w, s, _, reader, losses = self._new(maintain_gui=False)
        self.assertIsNone(w.sample(s))
        self.assertEqual(reader.calls, [])
        self.assertEqual(losses, [Loss.OBSERVATION_UNAVAILABLE])

    def test_fresh_timer_remains_authorized_but_expiry_latches(self):
        w, s, clk, _, losses = self._new()
        clk.at += .30
        w._gui_tick(True)
        clk.at += .30
        self.assertIsNotNone(w.sample(s))
        clk.at += _GUI_AGE_LIMIT
        self.assertIsNone(w.sample(s))
        self.assertEqual(losses, [Loss.OBSERVATION_UNAVAILABLE])

    def test_first_timer_after_stall_does_not_rearm(self):
        w, s, clk, r, losses = self._new()
        clk.at += _GUI_AGE_LIMIT * 2
        w._gui_tick(True)
        self.assertIsNone(w.sample(s))
        self.assertEqual(r.calls, [])
        self.assertEqual(losses, [Loss.OBSERVATION_UNAVAILABLE])

    def test_qt_events_all_revoke_without_consuming(self):
        for event in _LOSS_EVENT_NAMES:
            with self.subTest(event=event):
                w, s, _, r, reasons = self._new()
                watch, widget, _ = _watch(w)
                self.assertFalse(watch.eventFilter(_Widget(), SimpleNamespace(type=lambda:event)))
                self.assertIsNotNone(w.sample(s))
                self.assertFalse(watch.eventFilter(widget, SimpleNamespace(type=lambda:event)))
                self.assertIsNone(w.sample(s))
                self.assertEqual(r.calls, [(981, 45, 89)])
                self.assertEqual(reasons, [Loss.SOURCE_LOST])

    def test_destroyed_application_deactivation_and_gui_visibility_revoke(self):
        for kind in ("destroyed", "app", "quit", "minimized", "hidden", "inactive"):
            with self.subTest(kind=kind):
                w, s, _, _, reasons = self._new()
                watch, widget, app = _watch(w)
                self.assertIsNotNone(w.sample(s))
                if kind == "destroyed":
                    widget.destroyed.emit()
                elif kind == "app":
                    app.applicationStateChanged.emit("inactive")
                elif kind == "quit":
                    app.aboutToQuit.emit()
                else:
                    widget.minimized, widget.visible, widget.active = (
                        kind=="minimized", kind!="hidden", kind!="inactive")
                    watch.timer.timeout.emit()
                self.assertIsNone(w.sample(s))
                watch.timer.timeout.emit()
                self.assertFalse(watch.timer.running)
                self.assertEqual(reasons, [Loss.SOURCE_LOST])

    def test_destroy_event_revokes_real_gate_while_native_read_blocked(self):
        gate = SourceHandoffGate(SourceCheckpoint("source", 1, 1, 1, True))
        w, s, _, r, _ = self._new(latch=gate.latch_loss)
        watch, widget, app = _watch(w)
        r.enter, r.release = threading.Event(), threading.Event()
        result = []
        worker = threading.Thread(target=lambda:result.append(w.sample(s)), daemon=True)
        worker.start()
        try:
            self.assertTrue(r.enter.wait(1))
            watch.eventFilter(widget, SimpleNamespace(type=lambda:"WinIdChange"))
            self.assertIs(gate.state().loss, Loss.SOURCE_LOST)
            self.assertFalse(gate.checkpoint(Stage.LAUNCH, SourceCheckpoint("source", 1, 1, 2, True)))
        finally:
            r.release.set()
            worker.join(1)
        self.assertEqual(result, [None])

    def test_gui_stale_during_native_read_never_reuses_positive(self):
        w, s, clk, r, losses = self._new()
        r.enter, r.release = threading.Event(), threading.Event()
        result = []
        worker = threading.Thread(target=lambda:result.append(w.sample(s)), daemon=True)
        worker.start()
        try:
            self.assertTrue(r.enter.wait(1))
            clk.at += _GUI_AGE_LIMIT * 2
        finally:
            r.release.set()
            worker.join(1)
        self.assertEqual(result, [None])
        self.assertEqual(losses, [Loss.OBSERVATION_UNAVAILABLE])

    @unittest.skipIf(sys.platform == "win32", "no unowned HWND access on Windows")
    def test_non_windows_binding_rejects_before_touching_qt_or_user32(self):
        with self.assertRaises(ForegroundUnavailable):
            bind_qt_source(object(), BrowserScope(8881, "fake"), lambda loss:None)


class _CFunction:
    def __init__(self, name, calls, response):
        self.name, self.calls, self.response = name, calls, response
    def __call__(self, *args):
        self.calls.append((self.name,args[:1]))
        return self.response(*args)


class Win32ReadTests(unittest.TestCase):
    def _native(self, *, foreground=(100,100), root=100, owner_pid=51, owner_tid=21,
                visible=True, iconic=False, desktops=(801,801),
                desktop_reads=((True,1,4),(True,1,4))):
        it = iter(foreground)
        hs, observations = iter(desktops), iter(desktop_reads)
        calls = []
        def owner(_hwnd, destination):
            ctypes.cast(destination, ctypes.POINTER(wintypes.DWORD)).contents.value = owner_pid
            return owner_tid
        def info(hdesk, key, result, size, needed):
            self.assertIn(hdesk, desktops)
            self.assertEqual((key,size), (6,4))
            self.assertEqual(ctypes.cast(result, ctypes.POINTER(ctypes.c_int32)).contents.value, 0)
            self.assertEqual(ctypes.cast(needed, ctypes.POINTER(ctypes.c_uint32)).contents.value, 0)
            ok, value, length = next(observations)
            if value is not None:
                ctypes.cast(result, ctypes.POINTER(ctypes.c_int32)).contents.value = value
            if length is not None:
                ctypes.cast(needed, ctypes.POINTER(ctypes.c_uint32)).contents.value = length
            return ok
        ops = dict(GetThreadDesktop=lambda _tid:next(hs), GetUserObjectInformationW=info,
                   GetForegroundWindow=lambda:next(it), GetAncestor=lambda _hwnd,_flag:root,
                   GetWindowThreadProcessId=owner, IsWindowVisible=lambda _hwnd:visible,
                   IsIconic=lambda _hwnd:iconic)
        api = SimpleNamespace(**{n:_CFunction(n,calls,f) for n,f in ops.items()})
        return _Win32Reader(api), calls

    def test_checks_exact_bound_handle_process_thread_and_foreground_twice(self):
        r, calls = self._native()
        self.assertIs(r.good(100,51,21), True)
        self.assertEqual(calls, [
            ("GetThreadDesktop",(21,)), ("GetUserObjectInformationW",(801,)),
            ("GetForegroundWindow",()), ("GetAncestor",(100,)),
            ("GetWindowThreadProcessId",(100,)), ("IsWindowVisible",(100,)),
            ("IsIconic",(100,)), ("GetForegroundWindow",()),
            ("GetThreadDesktop",(21,)), ("GetUserObjectInformationW",(801,)),
        ])

    def test_foreign_or_null_foreground_never_inspected(self):
        for first in (None, 0, 999):
            r, calls = self._native(foreground=(first,))
            self.assertIs(r.good(100,51,21), False)
            self.assertEqual(calls, [("GetThreadDesktop",(21,)),
                                    ("GetUserObjectInformationW",(801,)), ("GetForegroundWindow",())])

    def test_child_recycled_different_pid_thread_unshown_minimized_or_late_switch(self):
        for changed in (
            {"root":99}, {"owner_pid":9}, {"owner_tid":8}, {"owner_tid":0},
            {"visible":False}, {"iconic":True}, {"foreground":(100,99)},
        ):
            with self.subTest(changed=changed):
                r, calls = self._native(**changed)
                self.assertIs(r.good(100,51,21), False)
                self.assertTrue(all(args in ((),(100,),(21,),(801,)) for _,args in calls))

    def test_null_invalid_or_inactive_desktop_short_circuits_before_reading_any_hwnd(self):
        bad_handle = (None,0,-1,ctypes.c_void_p(-1).value)
        for handle in bad_handle:
            with self.subTest(handle=handle):
                r, calls = self._native(desktops=(handle,))
                self.assertFalse(r.good(100,51,21))
                self.assertEqual(calls, [("GetThreadDesktop",(21,))])
        for outcome in ((True,0,4),(False,1,4),(True,1,8),(True,1,None),
                        (True,1,2),(True,None,4),(True,-1,4)):
            with self.subTest(outcome=outcome):
                r, calls = self._native(desktop_reads=(outcome,))
                self.assertFalse(r.good(100,51,21))
                self.assertEqual(calls, [("GetThreadDesktop",(21,)), ("GetUserObjectInformationW",(801,))])

    def test_second_desktop_check_must_still_be_true_and_unchanged(self):
        for change in ({"desktops":(801,802)},{ "desktops":(801,None)},
                       {"desktop_reads":((True,1,4),(True,0,4))},
                       {"desktop_reads":((True,1,4),(False,1,4))}):
            with self.subTest(change=change):
                r, calls = self._native(**change)
                self.assertFalse(r.good(100,51,21))
                self.assertEqual([args for name,args in calls if name=="GetThreadDesktop"], [(21,),(21,)])
                self.assertEqual(sum(name=="GetForegroundWindow" for name,_ in calls),2)

    def test_desktop_loss_latches_exact_witness_even_with_later_good_probe(self):
        r, calls = self._native(desktop_reads=((True,1,4),(True,0,4), (True,1,4),(True,1,4)))
        scope, losses = BrowserScope(8881,"owned"), []
        w = _Witness(scope,100,51,21,r,losses.append)
        w._gui_tick(True)
        self.assertIsNone(w.sample(scope))
        n = len(calls)
        w._gui_tick(True)
        self.assertIsNone(w.sample(scope))
        self.assertEqual(len(calls),n)
        self.assertEqual(losses,[Loss.SOURCE_LOST])


if __name__ == "__main__":
    unittest.main()
