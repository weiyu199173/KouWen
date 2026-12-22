"""Opt-in read-only Win10 foreground witness for one app-created QA QWidget.

Native foreground is not DOM focus. The trusted local host (not page/model/
HTTP/input) must create a dedicated source top-level and its BrowserScope,
then bind the already-visible, foreground widget from its own Qt GUI thread.
This module does not create a QA window, open a site, activate anything or
ship a production workflow. Never bind the pet or an existing user window.
A matching UOI_IO observation does not certify an active WTS connection,
secure-desktop/session transitions, or production Win10 behavior.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from dataclasses import dataclass, field
import os
import re
import secrets
import sys
import threading
import time

from ..execution.workflow import BrowserScope
from ..execution.workflow_guard import Loss
from ..execution.workflow_source_owner import NativeForeground


_GUI_TICK_MS = 100
_GUI_AGE_LIMIT = .45
_GA_ROOT = 2
_UOI_IO = 6
# Desktop observation uses Win32 fixed widths even when tests run on LP64.
_UOI_BOOL = ctypes.c_int32
_UOI_DWORD = ctypes.c_uint32
_INVALID_HANDLE = ctypes.c_void_p(-1).value
_LOSS_EVENT_NAMES = (
    "WindowDeactivate", "WinIdChange", "Hide", "HideToParent", "Close",
    "ParentAboutToChange", "ParentChange", "WindowStateChange", "WindowBlocked",
)


@dataclass(frozen=True, slots=True)
class QtFixtureScope:
    """Opaque same-fixture lifetime; deliberately no BrowserScope port or URL."""
    window: str = field(repr=False)

    def __post_init__(self):
        if type(self.window) is not str or not re.fullmatch(r"qt-[0-9a-f]{36}", self.window):
            raise ValueError("fixed Qt fixture nonce required")


_SCOPES = (BrowserScope, QtFixtureScope)


class ForegroundUnavailable(RuntimeError):
    """No trusted source is currently bound; do not enter the native workflow."""


class _Win32Reader:
    def __init__(self, user32):
        signatures = (
            ("GetThreadDesktop", (_UOI_DWORD,), wintypes.HDESK),
            ("GetUserObjectInformationW", (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
                                           _UOI_DWORD, ctypes.POINTER(_UOI_DWORD)), wintypes.BOOL),
            ("GetForegroundWindow", (), wintypes.HWND),
            ("GetAncestor", (wintypes.HWND, wintypes.UINT), wintypes.HWND),
            ("GetWindowThreadProcessId", (wintypes.HWND, ctypes.POINTER(wintypes.DWORD)), wintypes.DWORD),
            ("IsWindowVisible", (wintypes.HWND,), wintypes.BOOL),
            ("IsIconic", (wintypes.HWND,), wintypes.BOOL),
        )
        for name, argtypes, restype in signatures:
            f = getattr(user32, name)
            f.argtypes, f.restype = argtypes, restype
            setattr(self, "_" + name, f)

    def _input_desktop(self, tid: int) -> int | None:
        # GetThreadDesktop permits passing its borrowed handle to
        # GetUserObjectInformationW. Never open, close or switch desktops;
        # the handle is not retained beyond the current foreground probe.
        desktop = self._GetThreadDesktop(tid)
        if type(desktop) is not int or desktop <= 0 or desktop == _INVALID_HANDLE:
            return None
        receives_input, needed = _UOI_BOOL(0), _UOI_DWORD(0)
        size = ctypes.sizeof(receives_input)
        if (not self._GetUserObjectInformationW(desktop, _UOI_IO, ctypes.byref(receives_input),
                                              size, ctypes.byref(needed))
                or needed.value != size or receives_input.value != 1):
            return None
        return desktop

    def good(self, hwnd: int, pid: int, tid: int) -> bool:
        # tid is the original, trusted Qt GUI thread ID, not this reader's
        # thread and not metadata from a different foreground window.
        desktop = self._input_desktop(tid)
        if desktop is None:
            return False
        # Do not inspect any other HWND returned by a foreground comparison.
        if self._GetForegroundWindow() != hwnd:
            return False
        if self._GetAncestor(hwnd, _GA_ROOT) != hwnd:
            return False
        owner = wintypes.DWORD(0)
        if self._GetWindowThreadProcessId(hwnd, ctypes.byref(owner)) != tid or owner.value != pid:
            return False
        if not self._IsWindowVisible(hwnd) or self._IsIconic(hwnd):
            return False
        # Detect a foreground change during the identity/visibility checks.
        if self._GetForegroundWindow() != hwnd:
            return False
        # Probe again on the other side of the foreground/owner sample and
        # reject a changed association, even if both desktops returned TRUE.
        # A pair of samples is not an atomic guarantee about a later effect.
        return self._input_desktop(tid) == desktop


class _Witness:
    def __init__(self, scope, hwnd, pid, tid, reader, latch, *, clock=time.monotonic):
        if (type(scope) not in _SCOPES or not callable(latch)
                or any(type(n) is not int or n < 1 for n in (hwnd, pid, tid))):
            raise ValueError("trusted owned top-level binding required")
        self._scope = scope
        self._hwnd, self._pid, self._tid = hwnd, pid, tid
        self._reader, self._latch, self._clock = reader, latch, clock
        self._lock = threading.Lock()
        self._loss = None
        self._gui_at = None
        self._qt_watch = self._qt_identity = None
        # This object has exactly one lifetime / foreground epoch. Leaving
        # then returning cannot get another sample from this witness.
        self._proof = NativeForeground(scope.window, secrets.token_urlsafe(24), 1, True)

    @property
    def loss(self) -> Loss | None:
        with self._lock:
            return self._loss

    def _lose_locked(self, reason):
        if self._loss is not None:
            return
        # Trusted callback MUST synchronously latch observed loss in the source
        # owner/gate, cannot call the witness/Qt, and must not perform I/O.
        # Order: witness lock -> source lock -> gate lock. The witness is only
        # sampled OUTSIDE source/gate locks. No native call holds witness lock.
        try:
            self._latch(reason)
        finally:
            self._loss = reason

    def _lose(self, reason):
        with self._lock:
            self._lose_locked(reason)

    def invalidate(self):
        """Host closes/revokes this dedicated lifetime; permanently deny it."""
        self._lose(Loss.SOURCE_LOST)

    def _gui_tick(self, visible_active: bool):
        with self._lock:
            if self._loss is not None:
                return
            if visible_active is not True:
                self._lose_locked(Loss.SOURCE_LOST)
                return
            now = self._clock()
            # A later Qt tick cannot forgive a GUI stall that already exceeded
            # the finite freshness budget, even if no worker sampled the gap.
            if self._gui_at is not None and not 0 <= now - self._gui_at < _GUI_AGE_LIMIT:
                self._lose_locked(Loss.OBSERVATION_UNAVAILABLE)
            else:
                self._gui_at = now

    def _can_sample_locked(self):
        if self._loss is not None:
            return False
        if self._gui_at is None or not 0 <= self._clock() - self._gui_at < _GUI_AGE_LIMIT:
            self._lose_locked(Loss.OBSERVATION_UNAVAILABLE)
            return False
        return True

    def matches_widget(self, widget) -> bool:
        """GUI-thread-only: the original Qt object, surface and native HWND."""
        identity = self._qt_identity
        if identity is None or identity[0] is not widget or identity[2] != threading.get_ident():
            return False
        try:
            return (widget.windowHandle() is identity[1]
                    and int(widget.effectiveWinId()) == self._hwnd)
        except (RuntimeError, TypeError, ValueError):
            return False

    def sample(self, scope: BrowserScope | QtFixtureScope) -> NativeForeground | None:
        """Worker-safe helper; no Qt access, HWND input, or replay of stale proof."""
        if type(scope) not in _SCOPES or scope != self._scope:
            return None
        with self._lock:
            if not self._can_sample_locked():
                return None
        try:
            good = self._reader.good(self._hwnd, self._pid, self._tid)
        except Exception:
            self._lose(Loss.OBSERVATION_UNAVAILABLE)
            return None
        with self._lock:
            if not self._can_sample_locked():
                return None
            if good is not True:
                self._lose_locked(Loss.SOURCE_LOST)
                return None
            return self._proof


def _install_qt_watch(widget, application, QtCore, witness):
    losses = frozenset(getattr(QtCore.QEvent.Type, name) for name in _LOSS_EVENT_NAMES)
    active = QtCore.Qt.ApplicationState.ApplicationActive

    class Watch(QtCore.QObject):
        def __init__(self):
            super().__init__(widget)
            self.timer = QtCore.QTimer(self)
            self.timer.setInterval(_GUI_TICK_MS)
            self.timer.setTimerType(QtCore.Qt.TimerType.PreciseTimer)
            self.timer.timeout.connect(self.tick)
            widget.installEventFilter(self)
            widget.destroyed.connect(self.destroyed_widget)
            application.applicationStateChanged.connect(self.application_state)
            application.aboutToQuit.connect(witness.invalidate)

        def eventFilter(self, watched, event):
            if watched is widget and event.type() in losses:
                witness.invalidate()
            # Observe only; never eat/post Qt events.
            return False

        def destroyed_widget(self, *_):
            witness.invalidate()

        def application_state(self, state):
            if state != active:
                witness.invalidate()

        def tick(self):
            if witness.loss is not None:
                self.timer.stop()
                return
            try:
                still_active = (widget.isVisible() and widget.isActiveWindow()
                                and not widget.isMinimized() and application.applicationState() == active)
            except RuntimeError:  # the wrapped QWidget may already be gone
                still_active = False
            witness._gui_tick(still_active)

    watch = Watch()
    watch.tick()
    watch.timer.start()
    return watch


def bind_qt_source(widget, scope: BrowserScope | QtFixtureScope, latch_loss) -> _Witness:
    """Bind only a host-owned source QWidget; do not pass a handle or user window.

    Keep this object on the same dedicated QA source lifetime. For shutdown the
    owning host invalidates it before normal Qt widget teardown. Future DOM
    reader integration must separately prove that content belongs to this very
    widget; matching scope labels alone are not evidence of that connection.
    """
    if sys.platform != "win32" or sys.getwindowsversion().major != 10:
        raise ForegroundUnavailable("Win10-family native foreground witness unavailable")
    if type(scope) not in _SCOPES or not callable(latch_loss):
        raise ValueError("trusted local source scope and loss callback required")
    witness = None
    try:
        from PySide6 import QtCore, QtWidgets
        app = QtWidgets.QApplication.instance()
        if (not isinstance(app, QtWidgets.QApplication) or app.platformName() != "windows"
                or not isinstance(widget, QtWidgets.QWidget)
                or QtCore.QThread.currentThread() != app.thread() or widget.thread() != app.thread()
                or not widget.isWindow() or widget.window() is not widget or widget.parentWidget() is not None
                or not widget.isVisible() or not widget.isActiveWindow() or widget.isMinimized()
                or widget.windowHandle() is None):
            raise ForegroundUnavailable("one visible active unparented QA QWidget on its GUI thread required")
        # Visible and already Qt-native above; do not use effectiveWinId() or
        # winId() on a child/alien widget to obtain its parent or force creation.
        hwnd = int(widget.winId())
        reader = _Win32Reader(ctypes.WinDLL("user32", use_last_error=True))
        witness = _Witness(scope, hwnd, os.getpid(), threading.get_native_id(), reader, latch_loss)
        witness._qt_identity = (widget, widget.windowHandle(), threading.get_ident())
        witness._qt_watch = _install_qt_watch(widget, app, QtCore, witness)
        if not witness.matches_widget(widget) or witness.sample(scope) is None:
            raise ForegroundUnavailable("native foreground and input desktop not confirmed")
        return witness
    except ForegroundUnavailable:
        if witness is not None:
            witness.invalidate()
        raise
    except Exception as exc:
        if witness is not None:
            witness._lose(Loss.OBSERVATION_UNAVAILABLE)
        raise ForegroundUnavailable("native foreground observation unavailable") from exc
