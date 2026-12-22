"""Opt-in Sonoma TextEdit metadata-only QA. The operator alone creates a draft."""
from __future__ import annotations

import argparse
import json
import math
import os
import platform
import sys
import threading

from ..execution.calculator import Unsupported, Unverified
from ..execution.native_textedit import Cocoa, NativeTextEdit, _EMPTY_SAMPLE_BUDGET, _MISSING, _UNSUPPORTED
from ..native.qa_platform import platform_facts

_FOREGROUND_S = 15
_MANUAL_NEW_S = 12
_SAMPLE_S = 2.5
_POLL_S = .075
_ALLOWED = frozenset(("AXWindows","AXFocusedWindow","AXFocusedUIElement","AXRole","AXSubrole",
                      "AXModal","AXMinimized","AXTitle","AXDocument","AXChildren"))
_DELEGATED = frozenset(("trusted","apps","valid","pid","same_app","same","owner","focused_empty",
                        "now","sleep"))
_CODES = frozenset(("platform-unavailable","accessibility-not-granted","foreground-unobserved",
                    "baseline-unverified","baseline-has-windows","new-window-missing",
                    "multiple-new-windows","new-window-unverified","cancelled"))


class ProbeRejected(RuntimeError):
    def __init__(self, code):
        self.code=code if code in _CODES else "new-window-unverified"
        super().__init__(self.code)


class _ReadOnlyAX:
    """Only the existing TextEdit metadata checks, without action or AXValue transport."""
    def __init__(self, api, *, front, console):
        self._api=api
        self._front=front
        self._console=console
        self._root=self._window=None

    def __getattr__(self, name):
        if name not in _DELEGATED:
            raise AttributeError(name)
        return getattr(self._api,name)

    def active(self, app):
        return (self._console() is True and self._api.active(app) is True
                and self._api.same_app(app,self._front()) is True)

    def root(self, pid):
        if self._root is not None:
            raise ProbeRejected("new-window-unverified")
        self._root=self._api.root(pid)
        if self._root is None or self._api.owner(self._root)!=pid:
            raise ProbeRejected("baseline-unverified")
        return self._root

    def bind_window(self, node):
        if self._window is not None or node is _MISSING or node is _UNSUPPORTED or node is None:
            raise ProbeRejected("new-window-unverified")
        self._window=node

    def attr(self, node, key):
        if key not in _ALLOWED:
            raise ProbeRejected("new-window-unverified")
        if key in ("AXWindows","AXFocusedWindow","AXFocusedUIElement"):
            if not self._api.same(node,self._root):
                raise ProbeRejected("new-window-unverified")
        elif self._window is None:
            raise ProbeRejected("baseline-unverified")
        elif key in ("AXTitle","AXDocument") and not self._api.same(node,self._window):
            raise ProbeRejected("new-window-unverified")
        if key!="AXWindows":
            return self._api.attr(node,key)
        raw=self._api.attr(node,key)
        if raw is _MISSING or raw is _UNSUPPORTED or isinstance(raw,(str,bytes,dict)):
            raise ProbeRejected("baseline-unverified" if self._window is None else "new-window-unverified")
        try:
            count=len(raw)
            if self._window is not None and (count!=1 or not self._api.same(raw[0],self._window)):
                raise ProbeRejected("new-window-unverified")
        except (TypeError,IndexError,KeyError):
            raise ProbeRejected("baseline-unverified" if self._window is None else "new-window-unverified") from None
        return raw


def _clock(port):
    now=port.now()
    if type(now) not in (int,float) or not math.isfinite(now) or now<0:
        raise ProbeRejected("new-window-unverified")
    return now


def observe_manual_new(port, on_baseline):
    """No native action. Keep all AX window/PID/area identities in this process."""
    if not port.trusted():
        raise ProbeRejected("accessibility-not-granted")  # AXIsProcessTrusted only, no options
    d=NativeTextEdit(port)
    d.check=d._within_budget
    d.deadline=_clock(port)+_FOREGROUND_S
    while _clock(port)<d.deadline:
        app=d._one()
        if app is not None and port.active(app):
            d.app=app
            d.pid=port.pid(app)
            if type(d.pid) is not int or d.pid<=0:
                raise ProbeRejected("baseline-unverified")
            d._within_budget()
            d.root=port.root(d.pid)
            d._within_budget()
            break
        port.sleep(_POLL_S)
    else:
        raise ProbeRejected("foreground-unobserved")

    # Before baseline is accepted, inspect only a window count from the
    # system app root. Never inspect metadata or children of a prior window.
    d.deadline=_clock(port)+_SAMPLE_S
    d._active()
    if len(d._get(d.root,"AXWindows"))!=0:
        raise ProbeRejected("baseline-has-windows")
    if d._focused() is not _MISSING:
        raise ProbeRejected("baseline-unverified")
    d._active()
    d._within_budget()
    if len(d._get(d.root,"AXWindows"))!=0:
        raise ProbeRejected("baseline-has-windows")
    d._active()
    d._within_budget()
    d.deadline=_clock(port)+_MANUAL_NEW_S
    on_baseline()

    while _clock(port)<d.deadline:
        # Unlike initial arming, any observed app/console loss after baseline
        # is final. Do not follow focus elsewhere or re-arm as it returns.
        d._active()
        current=d._get(d.root,"AXWindows")
        d._active()
        d._within_budget()
        if len(current)>1:
            raise ProbeRejected("multiple-new-windows")
        if len(current)==1:
            candidate=d._belongs(current[0])
            port.bind_window(candidate)
            d.deadline=min(d.deadline,_clock(port)+_SAMPLE_S)
            if not port.trusted():
                raise ProbeRejected("accessibility-not-granted")
            # Same production prewrite metadata checks, no open/write/read().
            # All later window-list observations must name this sole identity.
            area=d._scope(candidate,initial=True)
            if d._get(candidate,"AXMinimized") is not False:
                raise ProbeRejected("new-window-unverified")
            start=_clock(port)
            d._fresh_empty_boundary(candidate,area)
            d._get(d.root,"AXWindows")  # allowlist still contains this one window
            d._dispatch_boundary(window=candidate,area=area)
            if not 0<=_clock(port)-start<_EMPTY_SAMPLE_BUDGET:
                raise ProbeRejected("new-window-unverified")
            return
        port.sleep(_POLL_S)
    raise ProbeRejected("new-window-missing")


def _console_is_current():
    uid=os.getuid()
    return uid!=0 and os.geteuid()==uid and os.stat("/dev/console").st_uid==uid


def _live_port():
    if (sys.platform!="darwin" or threading.current_thread() is not threading.main_thread()
            or not sys.stdin.isatty() or not _console_is_current()):
        raise ProbeRejected("platform-unavailable")
    facts=platform_facts()
    if (facts.get("cell") not in ("macos14-arm64","macos14-x86_64")
            or facts.get("ordinary_user") is not True or facts.get("interactive") is not True
            or platform.machine().lower()!=facts.get("architecture")):
        raise ProbeRejected("platform-unavailable")
    api=Cocoa()
    workspace=api.ak.NSWorkspace.sharedWorkspace()
    return _ReadOnlyAX(api,front=workspace.frontmostApplication,console=_console_is_current)


def _report(state):
    # Fixed machine-readable fields, never exception strings, metadata
    # values, environment paths, PIDs, element tokens or document text.
    print(json.dumps({"status":state,"effectAuthority":False,"editorQualified":False},
                     separators=(",",":")),flush=True)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--confirm-isolated-read-only",action="store_true",required=True)
    p.parse_args(argv)
    try:
        port=_live_port()
    except KeyboardInterrupt:
        _report("cancelled")
        return 3
    except Exception:
        _report("platform-unavailable")
        return 3
    print("仅限专用验收会话。先把此终端放到屏幕一侧，然后手动切到无窗口的系统文本编辑；不要再切回终端。",file=sys.stderr,flush=True)

    def baseline():
        _report("baseline-no-windows")
        print("基线已确认。请在 12 秒内直接在前台文本编辑手动新建一份空白未保存文稿，不要输入或切窗。",file=sys.stderr,flush=True)

    try:
        observe_manual_new(port,baseline)
    except KeyboardInterrupt:
        _report("cancelled")
        return 3
    except ProbeRejected as exc:
        _report(exc.code)
        return 3
    except (Unsupported,Unverified,ImportError,OSError,TypeError,ValueError,RuntimeError,AttributeError):
        _report("new-window-unverified")
        return 3
    _report("metadata-observed")
    return 0


if __name__=="__main__":
    raise SystemExit(main())
