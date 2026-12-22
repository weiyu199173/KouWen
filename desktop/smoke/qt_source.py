"""Standalone immutable Qt WebEngine source QA. Not the assistant or a writer.

Usage: python -m desktop.smoke.qt_source --confirm-source-only --dataset atlas
Add --observe-native-foreground for a read-only, same-widget Windows diagnostic.
Neither mode grants effect authority or certifies an interactive release.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import secrets
import sys
import threading
import time

from ..execution.editor_draft import canonical_text
from ..execution.workflow_browser import _DATA, _FIXTURES, _INSTALL, _READ
from ..execution.workflow_source_owner import NativeForeground
from ..execution.workflow_guard import Loss
from .qt_notepad_turn import EngineeringTurn, FixtureSample
from ..native.workflow_qt_foreground import QtFixtureScope, bind_qt_source
from ..grounding.order_pet_preview import OwnedNativePreviewSource


_SCHEME = b"xk-qa-fixture"
_URL = "xk-qa-fixture:/records"
_LABELS = {"atlas": ["目标", "测段号", "曝光"], "seeds": ["名称", "库位", "备用袋"]}
_FLAGS = "--disable-background-networking --disable-extensions --disable-component-update --disable-sync --no-proxy-server"
_UNSAFE_ENV = ("QTWEBENGINE_REMOTE_DEBUGGING", "QTWEBENGINE_DISABLE_SANDBOX",
               "QTWEBENGINE_CHROMIUM_FLAGS", "QTWEBENGINEPROCESS_PATH")
_DEADLINE_MS = 2500


def _packet(dataset, nonce):
    name, digest, _ = _DATA[dataset]
    source = _FIXTURES / name
    if source.is_symlink() or not source.is_file() or source.stat().st_size > 8192:
        raise RuntimeError("canonical packaged QA fixture unavailable")
    raw = source.read_bytes()
    if (sha256(raw).hexdigest() != digest or raw.count(b"</head>") != 1
            or raw.count(b'<section aria-labelledby="scratch">') != 1):
        raise RuntimeError("canonical packaged QA fixture changed")
    # The fixture rows/styles are not reconstructed. Only the QA transport
    # nonce and an inert scratch section are added to the verified bytes.
    raw = raw.replace(b'<section aria-labelledby="scratch">', b'<section inert aria-labelledby="scratch">', 1)
    return raw.replace(b"</head>", f'<meta name="xk-fixture-instance" content="{nonce}"></head>'.encode(), 1)


def _script(code, **args):
    # Both code bodies and argument keys are in-repo constants. Values are
    # fixed URL/dataset/row text and a newly minted local nonce, not page input.
    return "(" + code + ")(" + json.dumps(args, ensure_ascii=True, separators=(",", ":")) + ")"


def _projection(answer, dataset, row):
    if type(answer) is not str or not 1 <= len(answer) <= 4096:
        return None
    try:
        answer = json.loads(answer)
    except ValueError:
        return None
    if type(answer) is not dict or set(answer) != {"tags", "vals", "docFocus"}:
        return None
    tags, values, focus = (answer[n] for n in ("tags", "vals", "docFocus"))
    if (type(tags) is not list or tags != _LABELS[dataset] or type(values) is not list or len(values) != 3
            or any(type(s) is not str or not s or len(s) > 96 or "\r" in s or "\n" in s for s in values)
            or values[0] != _DATA[dataset][2][row] or type(focus) is not bool):
        return None
    body = "\n".join(f"{k}：{v}" for k, v in zip(tags, values))
    try:
        return (body, focus) if canonical_text(body) == body else None
    except (TypeError, ValueError):
        return None


class _Lease:
    """Three exact allow checks; interceptor does no Qt calls under this lock."""
    def __init__(self):
        self._lock = threading.Lock()
        self._state = 0

    def _advance(self, expected, allowed):
        with self._lock:
            if self._state != expected or not allowed:
                self._state = -1
                return False
            self._state += 1
            return True

    def allow_navigation(self, url, main):
        return self._advance(0, url == _URL and main is True)

    def allow_request(self, url, method, main):
        # No favicon, stylesheet resources, network or file requests; denied
        # auxiliary requests are harmless and need not revoke the actual doc.
        if main is not True:
            return False
        return self._advance(1, url == _URL and method == b"GET")

    def serve(self, url, method):
        return self._advance(2, url == _URL and method == b"GET")

    @property
    def consumed(self):
        with self._lock:
            return self._state == 3

    def revoke(self):
        with self._lock:
            self._state = -1


class _NativeDiagnostic:
    """It reports a pair of current samples, never an execution checkpoint."""
    def __init__(self, widget, nonce, bind, on_loss=None, *, console_current=None):
        self._widget = widget
        self._scope = QtFixtureScope("qt-" + nonce)
        self._bind = bind
        self._attempted = False
        self._witness = None
        self._loss = threading.Event()
        self._on_loss = on_loss
        self._console_current = console_current

    def _notice(self, _reason):
        # A trusted witness calls this with its own lock held. Do not enter
        # Qt, its witness, or the DOM here.
        self._loss.set()
        if self._on_loss is not None:
            self._on_loss(_reason if type(_reason) is Loss else Loss.SOURCE_LOST)

    def invalidate(self):
        self._notice(Loss.SOURCE_LOST)
        if self._witness is not None:
            self._witness.invalidate()

    def focus_lost(self, *, allow_unbound=False):
        # The second top-level may defocus the first during startup. An
        # unarmed preview has no witness or ticket to revoke. The first
        # actual read must still bind while focused and pass both checks.
        if allow_unbound and not self._attempted and self._witness is None and not self._loss.is_set():
            return
        self.invalidate()

    def console_still_current(self, *, armed_only=False):
        # Qt thread only. Leaving the local console can make a matching
        # foreground HWND insufficient; never cache this as a future grant.
        if self._loss.is_set():
            return False
        if self._console_current is None or armed_only and not self._attempted:
            return True
        try:
            if self._console_current() is True:
                return True
        except (RuntimeError,OSError,TypeError,AttributeError,ValueError):
            pass
        if self._attempted:
            self.invalidate()
        return False

    def _sample(self):
        w = self._witness
        if self._loss.is_set() or w is None or not self.console_still_current():
            return None
        try:
            if w.matches_widget(self._widget):
                p = w.sample(self._scope)
                if (type(p) is NativeForeground and p.browser_window == self._scope.window
                        and p.active and w.matches_widget(self._widget)
                        and self.console_still_current() and not self._loss.is_set()):
                    return p
        except Exception:
            pass
        self.invalidate()
        return None

    def before_dom(self):
        if not self._attempted and not self._loss.is_set():
            if not self.console_still_current():
                return None  # Unarmed B may later explicitly bind in an eligible session.
            self._attempted = True
            try:
                self._witness = self._bind(self._widget, self._scope, self._notice)
            except Exception:
                return None
        return self._sample()

    def after_dom(self, before, document_focused):
        if (before is not None and document_focused is True and before == self._sample()
                and not self._loss.is_set()):
            return "observed-read-only"
        if self._witness is not None:
            self.invalidate()
            return "lost-or-unconfirmed"
        return "unavailable"


class _PreviewBridge:
    """Trusted opt-in same-process projection; carries no source text or handles."""
    def __init__(self, host):
        self._host = host
        self._source = OwnedNativePreviewSource()
        self._pending = None

    def lose(self, _reason=None):
        self._source.revoke()

    def source_live(self):
        # Thread-safe lifetime flag only; never queries QWidget off its thread.
        return self._source.live

    def begin_read(self):
        return self._host.owned_fixture_read_fence()

    def before_read(self, before, dataset, row, read_fence):
        self._pending = None
        if type(before) is NativeForeground and before.active is True:
            self._pending = self._host.prepare_owned_fixture_candidate(self._source, dataset, row, read_fence)
        return self._pending

    def after_read(self, ticket, confirmed):
        if ticket is None or ticket is not self._pending:
            return False
        self._pending = None
        if confirmed is not True:
            self.lose()
            return False
        return self._host.commit_owned_fixture_candidate(self._source, ticket)


_VOICE_FOREGROUND_UNAVAILABLE = "未能确认本窗原生前台与输入桌面。麦克风未开启，请检查专用测试窗口。"


def _begin_owned_voice(voice_qa, owner, source_preview, native, can_use):
    """Called by the explicit local button, not timer/poll or page script."""
    if not can_use():
        return None
    # Bind (if needed) and take one fresh foreground sample on the Qt thread.
    # This proof is not retained or reused for a later candidate read.
    foreground = native.before_dom()
    if (type(foreground) is not NativeForeground or foreground.active is not True
            or not can_use()):
        return None
    return voice_qa.start(owner, source_live=source_preview.source_live)


def _poll_owned_preview_console(native, voice_qa, owner):
    if not native.console_still_current(armed_only=True) and voice_qa is not None:
        voice_qa.stop(owner)


def _stop_owned_preview_scope(host, scope, evidence):
    receipt = host.order_preview_command({"kind":"stop","scope":scope})
    if evidence is not None:
        evidence.stop_receipt(scope,receipt)
    return receipt


def _runtime():
    from PySide6 import QtCore as C, QtWidgets as W, QtWebEngineCore as E, QtWebEngineWidgets as V
    return C, W, E, V


def _register_scheme(E):
    scheme = E.QWebEngineUrlScheme(_SCHEME)
    scheme.setSyntax(E.QWebEngineUrlScheme.Syntax.Path)
    # Do not enable local file access, fetch, workers, CSP bypass or CORS.
    scheme.setFlags(E.QWebEngineUrlScheme.Flag.NoAccessAllowed)
    E.QWebEngineUrlScheme.registerScheme(scheme)


def _create_window(qt, dataset, row, *, once=False, emit=print, observe_native=False,
                   _bind_native=bind_qt_source, engineering=False, _editor_factory=None,
                   _clock=time.monotonic, _preview_host=None, _voice_qa=None, _console_current=None, _evidence=None):
    if _preview_host is not None and (engineering or once or not observe_native or not callable(_console_current)):
        raise ValueError("native candidate preview needs standalone ordinary-console read-only witness")
    if _preview_host is None and (_console_current is not None or _evidence is not None):
        raise ValueError("the console and evidence checks belong to the dedicated two-window QA")
    if _voice_qa is not None and _preview_host is None:
        raise ValueError("microphone QA requires the two owned read-only windows")
    source_preview = _PreviewBridge(_preview_host) if _preview_host is not None else None
    voice_owner = object()
    C, W, E, V = qt
    nonce = secrets.token_hex(18)
    packet = _packet(dataset, nonce)
    lease = _Lease()
    url = C.QUrl(_URL)
    world = E.QWebEngineScript.ScriptWorldId.ApplicationWorld.value
    state = {"installed": False, "pending": None, "first": {}, "failed": False, "completed": False,
             "selected": row, "working": None, "next_explicit": None}
    native = handoff = None
    widget_loss = {getattr(C.QEvent.Type, k) for k in ("Hide", "Close", "WinIdChange", "ParentAboutToChange")}

    def revoke():
        if _voice_qa is not None:
            _voice_qa.stop(voice_owner)
        if source_preview is not None:
            source_preview.lose()
        lease.revoke()
        state["failed"] = True
        state["pending"] = None
        if native is not None:
            native.invalidate()
        if handoff is not None:
            handoff.latch(Loss.SOURCE_LOST)

    class Intercept(E.QWebEngineUrlRequestInterceptor):
        def interceptRequest(self, info):
            resource_main = info.resourceType() == E.QWebEngineUrlRequestInfo.ResourceType.ResourceTypeMainFrame
            info.block(not lease.allow_request(bytes(info.requestUrl().toEncoded()).decode("ascii"),
                                               bytes(info.requestMethod()), resource_main))

    class Fixture(E.QWebEngineUrlSchemeHandler):
        def requestStarted(self, job):
            if not lease.serve(bytes(job.requestUrl().toEncoded()).decode("ascii"), bytes(job.requestMethod())):
                job.fail(E.QWebEngineUrlRequestJob.Error.RequestDenied)
                return
            out = C.QBuffer(job)
            out.setData(packet)
            if out.open(C.QIODevice.OpenModeFlag.ReadOnly):
                job.reply(b"text/html; charset=utf-8", out)
            else:
                revoke()
                job.fail(E.QWebEngineUrlRequestJob.Error.RequestFailed)

    class Page(E.QWebEnginePage):
        def acceptNavigationRequest(self, addr, _kind, main):
            allowed = lease.allow_navigation(bytes(addr.toEncoded()).decode("ascii"), main)
            if not allowed:
                revoke()
            return allowed

        def createWindow(self, _kind):
            revoke()
            return None

        def chooseFiles(self, *_args):
            return []

    class Window(W.QWidget):
        identity = None
        def event(self, event):
            if self.identity is not None:
                if event.type() in widget_loss:
                    revoke()
                elif native is not None and event.type() == C.QEvent.Type.WindowDeactivate:
                    if _voice_qa is not None:
                        _voice_qa.stop(voice_owner)
                    native.focus_lost(allow_unbound=source_preview is not None)
            return super().event(event)

    window = Window()
    if engineering:
        class Bridge(C.QObject):
            probe = C.Signal()
            changed = C.Signal()
        bridge = Bridge(window)
        # Headless/once is never a writing approval mode even for tests.
        editor = _editor_factory if not once else None
        handoff = EngineeringTurn(sample_requested=bridge.probe.emit,changed=bridge.changed.emit,
                                  editor_factory=editor,clock=_clock)
        window._qa_turn = handoff
    if observe_native or engineering:
        native = _NativeDiagnostic(window, nonce, _bind_native,
                                   source_preview.lose if source_preview else handoff.latch if handoff else None,
                                   console_current=_console_current)
    window.setWindowTitle("虚空叩问 · 合成记录 QA（仅读取）")
    window.resize(800, 640)
    layout = W.QVBoxLayout(window)
    description = ("工程验收：可改选或撤回合成草稿。只在明确批准后写入新建、未保存的记事本。已开始的任务不会自动改写为另一条。"
                   if engineering and _editor_factory is not None and not once else
                   ("仅诊断此窗口的原生前台。先点合成资料区域，再读取；不执行任何动作。" if native is not None
                    else "仅显示合成资料。未验证原生前台和交互桌面，不执行任何动作。"))
    note = W.QLabel(description, window)
    note.setTextFormat(C.Qt.TextFormat.PlainText)
    layout.addWidget(note)
    result = W.QLabel("", window)
    result.setTextFormat(C.Qt.TextFormat.PlainText)
    result.setWordWrap(True)
    provider = W.QPushButton("从此页面读取指定记录", window)
    provider.setObjectName("xk-qa-read")
    if native is not None:
        # A read click should not steal focus from this detached source view.
        provider.setFocusPolicy(C.Qt.FocusPolicy.NoFocus)
    provider.setEnabled(False)
    layout.addWidget(provider)
    layout.addWidget(result)
    if _voice_qa is not None:
        voice_help = W.QLabel("只测试本机麦克风：主动开启时先核对本窗原生前台和输入桌面。"
                             "成功后最多 20 秒，失焦或关闭本窗即停止。"
                             "不会传出或保存语音、转录，不创建任务。换窗后需要重新开启。", window)
        voice_help.setWordWrap(True)
        voice_help.setTextFormat(C.Qt.TextFormat.PlainText)
        voice_state = W.QLabel("", window)
        voice_state.setTextFormat(C.Qt.TextFormat.PlainText)
        voice_start = W.QPushButton("开启本窗麦克风（最多 20 秒）", window)
        voice_stop = W.QPushButton("停止本窗麦克风", window)
        for widget in (voice_help, voice_state, voice_start, voice_stop):
            layout.addWidget(widget)
        foreground_notice = None
        def can_use_voice():
            return (window.isActiveWindow() and state["installed"] and not state["failed"]
                    and source_preview.source_live() and same_surface())
        def refresh_voice():
            allowed = can_use_voice()
            _, can_stop, _ = _voice_qa.controls(voice_owner)
            if not allowed or (can_stop and native._sample() is None):
                _voice_qa.stop(voice_owner)
            can_start, can_stop, message = _voice_qa.controls(voice_owner)
            voice_start.setEnabled(can_use_voice() and can_start)
            voice_stop.setEnabled(can_stop)
            voice_state.setText(foreground_notice or message)
        def begin_voice():
            # Neither page script nor recognized text can use this control.
            nonlocal foreground_notice
            accepted = _begin_owned_voice(_voice_qa, voice_owner, source_preview, native, can_use_voice)
            foreground_notice = _VOICE_FOREGROUND_UNAVAILABLE if accepted is None else None
            refresh_voice()
        def stop_voice():
            nonlocal foreground_notice
            foreground_notice = None
            _voice_qa.stop(voice_owner)
            refresh_voice()
        voice_start.clicked.connect(begin_voice)
        voice_stop.clicked.connect(stop_voice)
        voice_start.setEnabled(False)
        voice_stop.setEnabled(False)
        voice_status_timer = window._qa_voice_status_timer = C.QTimer(window)
        voice_status_timer.setInterval(100)
        voice_status_timer.timeout.connect(refresh_voice)
        voice_status_timer.start()
    if source_preview is not None:
        status = W.QLabel("", window)
        status.setTextFormat(C.Qt.TextFormat.PlainText)
        layout.addWidget(status)
        stop_candidate = W.QPushButton("停止当前只读候选同步", window)
        layout.addWidget(stop_candidate)
        displayed_scope = None

        def refresh_candidate():
            nonlocal displayed_scope
            _poll_owned_preview_console(native,_voice_qa,voice_owner)
            snap = _preview_host.snapshot()
            displayed_scope = snap["orderPreviewScope"]
            info = snap.get("orderPreview")
            text = ("共同只读候选：" + info["candidateId"] + "（合成记录，未执行）"
                    if info is not None else "没有可显示的只读候选")
            if status.text() != text:
                status.setText(text)
            stop_candidate.setEnabled(displayed_scope is not None)
            if _evidence is not None:
                _evidence.observe(snap,_preview_host.timeline)

        def stop_current_candidate():
            if displayed_scope is not None:
                _stop_owned_preview_scope(_preview_host,displayed_scope,_evidence)
                refresh_candidate()

        timer = C.QTimer(window)
        timer.setInterval(100)
        timer.timeout.connect(refresh_candidate)
        timer.start()
        stop_candidate.clicked.connect(stop_current_candidate)
        refresh_candidate()
    if handoff is not None:
        preview = W.QLabel("",window)
        preview.setTextFormat(C.Qt.TextFormat.PlainText)
        layout.addWidget(preview)
        progress = W.QLabel("",window)
        layout.addWidget(progress)
        buttons = W.QHBoxLayout()
        layout.addLayout(buttons)
        switch = W.QPushButton("",window)
        switch.setObjectName("xk-qa-switch")
        withdraw = W.QPushButton("撤回待确认草稿",window)
        withdraw.setObjectName("xk-qa-withdraw")
        selection = W.QLabel("",window)
        selection.setObjectName("xk-qa-selection")
        selection.setTextFormat(C.Qt.TextFormat.PlainText)
        selection.setWordWrap(True)
        layout.addWidget(selection)
        for control in (switch, withdraw):
            control.setFocusPolicy(C.Qt.FocusPolicy.NoFocus)
            buttons.addWidget(control)
        approve = W.QPushButton("批准这一份合成草稿",window)
        ready = W.QPushButton("仅检查一次是否就绪",window)
        show = W.QPushButton("请求显示已核对草稿",window)
        stop = W.QPushButton("停止后续操作",window)
        for button,name in ((approve,"approve"),(ready,"ready"),(show,"show"),(stop,"stop")):
            button.setObjectName("xk-qa-"+name)
            button.setFocusPolicy(C.Qt.FocusPolicy.NoFocus)
            buttons.addWidget(button)

        def other_row():
            return state["next_explicit"] or next(k for k in _DATA[dataset][2] if k != state["selected"])

        def update_handoff():
            status = handoff.view()
            if status.phase == "read-only":
                progress.setText("仅读取：尚未完成 Windows 原生验收。可用 --guarded-notepad --preflight 查看前置条件。")
            else:
                detail = status.phase + ("；停止/失效请求已记录，已开始操作不作回退承诺"
                                          if status.loss is not None else "")
                progress.setText("工程状态：" + detail)
            provider.setEnabled(state["installed"] and state["pending"] is None and not status.busy and not state["failed"])
            switch.setText("改选：" + _DATA[dataset][2][other_row()])
            # A second explicit choice remains possible after the stopped
            # turn, but this window may only preview it, not issue a second
            # native approval while the earlier effect needs reconciliation.
            switch.setEnabled(state["installed"] and not state["failed"] and not once)
            withdraw.setEnabled(state["installed"] and not state["failed"] and
                                (status.busy or status.phase == "preview" or state["pending"] is not None))
            for button, enabled in ((approve,status.phase=="preview" and state["pending"] is None), (ready,status.phase=="awaiting-readiness"),
                                    (show,status.phase=="verified-hidden"), (stop,status.busy)):
                button.setEnabled(enabled and (button is stop or status.loss is None))

        def replace_approval(token, exact=None, selected=None):
            nonlocal approve
            old = approve
            old.setEnabled(False)
            old.hide()
            old.setObjectName("")
            buttons.removeWidget(old)
            old.deleteLater()
            approve = W.QPushButton("批准这一份合成草稿",window)
            approve.setObjectName("xk-qa-approve")
            approve.setFocusPolicy(C.Qt.FocusPolicy.NoFocus)
            approve.setEnabled(False)
            buttons.insertWidget(2,approve)
            if token is not None:
                # Each button owns one preview identity; a late event from a
                # replaced control cannot approve the current label/record.
                def local_approval():
                    if (state["failed"] or state["pending"] is not None
                            or state["selected"] != selected or not same_surface()):
                        return
                    if preview.text() != exact:
                        handoff.withdraw_preview()
                        replace_approval(None)
                        update_handoff()
                        return
                    state["working"] = selected
                    handoff.approve(preview.text(),preview_id=token)
                    update_handoff()
                approve.clicked.connect(local_approval)

        def clear_preview():
            # Cancel ownership of queued old source callbacks; an eventual
            # answer may not restore a withdrawn or superseded preview.
            state["pending"] = None
            handoff.withdraw_preview()
            preview.clear()
            result.clear()
            replace_approval(None)

        def change_record():
            new = other_row()
            busy = handoff.view().busy
            clear_preview()
            if busy:
                state["next_explicit"] = new
                selection.setText("已请求停止上一任务。旧写入可能已提交，结果待核对；未改选或执行新记录。"
                                  "待旧任务结束后，再单击改选，只能预览；如需写入必须另开验收。")
                update_handoff()
                return
            state["selected"],state["next_explicit"] = new,None
            update_handoff()
            read()

        def withdraw_record():
            busy = handoff.view().busy
            clear_preview()
            if busy:
                selection.setText("已请求停止上一任务。旧写入可能已提交，结果待核对；不会执行任何新记录。")
            else:
                selection.setText("草稿已撤回，旧批准按钮失效。")
            update_handoff()

        bridge.changed.connect(update_handoff,C.Qt.ConnectionType.QueuedConnection)
        switch.clicked.connect(change_record)
        withdraw.clicked.connect(withdraw_record)
        ready.clicked.connect(lambda:handoff.action("readiness"))
        show.clicked.connect(lambda:handoff.action("show"))
        stop.clicked.connect(handoff.stop)
        update_handoff()

    # Explicit profile, never the application's default profile or any path.
    profile = E.QWebEngineProfile(window)
    if not profile.isOffTheRecord():
        raise RuntimeError("isolated memory-only QA profile unavailable")
    attribute = E.QWebEngineSettings.WebAttribute
    for key in ("JavascriptEnabled", "JavascriptCanOpenWindows", "JavascriptCanAccessClipboard", "JavascriptCanPaste",
                "LocalContentCanAccessRemoteUrls", "LocalContentCanAccessFileUrls", "DnsPrefetchEnabled",
                "PluginsEnabled", "HyperlinkAuditingEnabled", "ErrorPageEnabled", "ScreenCaptureEnabled"):
        profile.settings().setAttribute(getattr(attribute, key), False)
    profile.setHttpCacheType(E.QWebEngineProfile.HttpCacheType.NoCache)
    profile.setPersistentCookiesPolicy(E.QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies)
    profile.setSpellCheckEnabled(False)
    interceptor, server = Intercept(profile), Fixture(profile)
    profile.setUrlRequestInterceptor(interceptor)
    profile.installUrlSchemeHandler(_SCHEME, server)
    profile.downloadRequested.connect(lambda item: item.cancel())

    view = V.QWebEngineView(window)
    view.setContextMenuPolicy(C.Qt.ContextMenuPolicy.NoContextMenu)
    page = Page(profile, view)
    view.setPage(page)
    page.permissionRequested.connect(lambda permission: permission.deny())
    page.newWindowRequested.connect(lambda _request: revoke())
    page.renderProcessTerminated.connect(lambda *_: revoke())
    page.urlChanged.connect(lambda loc: revoke() if loc != url else None)
    page.fullScreenRequested.connect(lambda request:request.reject())
    layout.addWidget(view, 1)
    # Keep the Python objects alive on exactly this standalone window.
    window._qa_refs = (profile, interceptor, server, page, view)

    def same_surface():
        # This is only Qt ownership, not OS foreground or input desktop proof.
        # Calling effectiveWinId() does not create a replacement native window.
        if state["failed"]:
            return False
        try:
            handle = window.windowHandle()
            return (not state["failed"] and lease.consumed and window.isVisible() and window.isWindow()
                    and window.parentWidget() is None and handle is not None and window.identity is not None
                    and handle is window.identity[0] and int(window.effectiveWinId()) == window.identity[1]
                    and view.window() is window and view.page() is page and page.profile() is profile
                    and page.url() == url and view.url() == url)
        except RuntimeError:
            return False

    def finish_error():
        revoke()
        provider.setEnabled(False)
        result.setText("未找到有效的同窗记录。请重新启动专用 QA 窗口。")
        if once:
            W.QApplication.instance().exit(3)

    def expired(ticket):
        if state["pending"] is ticket:
            finish_error()

    def read(request=None):
        selected = state["selected"] if request is None else state["working"]
        if selected not in _DATA[dataset][2]:
            finish_error()
            return
        if state["pending"] is not None:
            if request is not None:
                handoff.deliver(request,None)
            return
        if not state["installed"] or not same_surface():
            finish_error()
            return
        ticket = state["pending"] = object()
        provider.setEnabled(False)
        if handoff is not None and request is None:
            update_handoff()
        deadline = _clock() + _DEADLINE_MS / 1000
        C.QTimer.singleShot(_DEADLINE_MS, lambda: expired(ticket))
        read_fence = source_preview.begin_read() if source_preview else None
        before = native.before_dom() if native is not None else None
        native_ticket = source_preview.before_read(before, dataset, selected, read_fence) if source_preview else None
        if state["pending"] is not ticket or _clock() >= deadline or not same_surface():
            finish_error()
            return

        def observed(value):
            if state["pending"] is not ticket:
                return
            state["pending"] = None
            reading = _projection(value, dataset, selected) if _clock() < deadline and same_surface() else None
            if reading is None or state["first"].get(selected,reading[0]) != reading[0]:
                finish_error()
                return
            body, document_focused = reading
            observed_native = native.after_dom(before, document_focused) if native is not None else None
            if _clock() >= deadline or not same_surface():
                finish_error()
                return
            matched_native = observed_native == "observed-read-only"
            if source_preview is not None:
                source_preview.after_read(native_ticket, matched_native)
                refresh_candidate()
            if handoff is not None:
                sample = (FixtureSample(body,before.browser_window,before.native_generation,
                                        before.foreground_epoch,_clock()) if matched_native else None)
                if request is not None:
                    handoff.deliver(request,sample)
                    return
                preview.setText(body)
                token = handoff.preview(sample)
                replace_approval(token,body,selected)
            state["first"][selected] = body
            state["completed"] = True
            receipt = {"dataset":dataset, "row":selected, "record":body, "source":"owned-qt-fixture-dom",
                       "nativeForeground":matched_native, "activeInputDesktopVerified":matched_native,
                       "effectAuthority":False}
            if observed_native is not None:
                receipt["nativeObservation"] = observed_native
            result.setText(body if observed_native is None else body + "\n" + {
                "observed-read-only": "仅此时观察到同窗原生前台与输入桌面。没有执行权限。",
                "unavailable": "原生验证不可用；这里只显示本窗口的合成记录。",
                "lost-or-unconfirmed": "原生验证失效；这里只显示本窗口的合成记录。",
            }[observed_native])
            provider.setEnabled(True)
            if handoff is not None:
                update_handoff()
            emit(json.dumps(receipt, ensure_ascii=True))
            if once:
                W.QApplication.instance().exit(0)

        shell = _script(_READ, url=_URL, nonce=nonce, kind=dataset, key=_DATA[dataset][2][selected])
        # PySide 6.8's JavaScript callback reliably transports a JSON string,
        # not a Chromium object. The parser is bounded and exact-field only.
        page.runJavaScript("JSON.stringify(" + shell + ");", world, observed)

    def loaded_ok(ok):
        if not ok or state["installed"] or state["pending"] is not None or not same_surface():
            finish_error()
            return
        ticket = state["pending"] = object()
        install_deadline = _clock() + _DEADLINE_MS / 1000
        C.QTimer.singleShot(_DEADLINE_MS, lambda: expired(ticket))

        def installed(ready):
            if state["pending"] is not ticket:
                return
            state["pending"] = None
            if ready is not True or not (_clock() < install_deadline) or not same_surface():
                finish_error()
                return
            state["installed"] = True
            provider.setEnabled(True)
            if handoff is not None:
                update_handoff()
            if once:
                read()

        page.runJavaScript(_script(_INSTALL, url=_URL, nonce=nonce), world, installed)

    page.loadFinished.connect(loaded_ok)
    provider.clicked.connect(lambda:read())
    if handoff is not None:
        def probe_for_worker():
            request = handoff.pending_probe()
            if request is not None:
                read(request)
        bridge.probe.connect(probe_for_worker,C.Qt.ConnectionType.QueuedConnection)
    window.destroyed.connect(lambda *_:revoke())
    # Window is created here, and only this same view is ever observed.
    window.show()
    handle = window.windowHandle()
    if handle is None or not int(window.effectiveWinId()):
        raise RuntimeError("Qt did not give the dedicated source its own native window identity")
    window.identity = (handle, int(window.effectiveWinId()))
    view.setUrl(url)
    if once:
        C.QTimer.singleShot(_DEADLINE_MS * 3, lambda:finish_error() if not state["completed"] else None)
    return window


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--confirm-source-only", action="store_true", required=True)
    p.add_argument("--dataset", choices=tuple(_DATA))
    p.add_argument("--preflight", action="store_true",
                   help="report read-only prerequisites for --guarded-notepad or --two-window-preview; exit")
    p.add_argument("--row")
    p.add_argument("--guarded-notepad", action="store_true",
                   help="engineering QA controls; read-only until a separately qualified native host is registered")
    p.add_argument("--observe-native-foreground", action="store_true",
                   help="diagnose the exact owned Windows Qt window; never authorizes effects")
    p.add_argument("--once", action="store_true", help="render/read once for explicit QA; never authorizes effects")
    p.add_argument("--two-window-preview", action="store_true",
                   help="Win10 QA; two owned windows sharing one in-process read-only candidate lane")
    p.add_argument("--voice-model-dir", type=Path,
                   help="optional pinned local model for the two-window QA; click to enable microphone")
    p.add_argument("--evidence-json", action="store_true",
                   help="emit only a bounded observation sequence after owned two-window QA")
    p.add_argument("--pet-observer", action="store_true",
                   help="with two owned windows, show the actual pet as a passive read-only observer")
    args = p.parse_args(argv)
    if args.pet_observer and (not args.two_window_preview or args.preflight
                              or args.voice_model_dir is not None or args.evidence_json):
        p.error("--pet-observer needs interactive --two-window-preview without voice or evidence-json")
    if args.evidence_json and (not args.two_window_preview or args.preflight):
        p.error("--evidence-json needs interactive --two-window-preview, without --preflight")
    if args.voice_model_dir is not None and not args.two_window_preview:
        p.error("--voice-model-dir is only for the two owned read-only QA windows")
    console_current = None
    if args.two_window_preview:
        if (args.guarded_notepad or args.observe_native_foreground or args.once
                or args.dataset is not None or args.row is not None):
            p.error("--two-window-preview already specifies both read-only native windows")
        if args.preflight:
            from ..native.qa_preflight import owned_preview_preflight
            report = owned_preview_preflight(args.voice_model_dir)
            print(json.dumps(report, ensure_ascii=True))
            return 0 if report["prerequisitesObserved"] else 2
        from ..native.qa_preflight import bind_owned_preview_console
        console_current = bind_owned_preview_console()
        if console_current is None:
            print("NOT RUN: two-window preview requires a supported Windows client, "
                  "ordinary account and active local input console.", file=sys.stderr)
            return 2
    if args.preflight:
        if (not args.guarded_notepad or args.dataset is not None or args.row is not None
                or args.once or args.observe_native_foreground):
            p.error("--preflight needs --guarded-notepad without a fixture or window mode")
        if any(os.environ.get(k) for k in _UNSAFE_ENV):
            p.error("untrusted Qt WebEngine debugging, sandbox or executable overrides are not allowed")
        from ..native.qa_preflight import engineering_preflight
        print(json.dumps(engineering_preflight(), ensure_ascii=True))
        return 0
    if args.dataset is None and not args.two_window_preview:
        p.error("--dataset is required when opening the fixture")
    dataset = args.dataset
    row = (args.row if args.row is not None else next(iter(_DATA[dataset][2]))) if dataset else None
    if dataset is not None and row not in _DATA[dataset][2]:
        p.error("row must be in the selected canonical fixture")
    if any(os.environ.get(k) for k in _UNSAFE_ENV):
        p.error("untrusted Qt WebEngine debugging, sandbox or executable overrides are not allowed")
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = _FLAGS
    voice_qa = evidence = pet = None
    try:
        qt = _runtime()
        _register_scheme(qt[2])
        if args.pet_observer:
            from . import qt_pet_observer
            qt_pet_observer.register(qt[2])
        app = qt[1].QApplication(["Xukong QA fixture"])
        if args.two_window_preview:
            if app.platformName() != "windows" or not console_current():
                print("NOT RUN: native Qt and an ordinary active local input console are required.",file=sys.stderr)
                return 2
            from types import SimpleNamespace
            from ..host import Host
            # No server, network/browser launch, assistant or execution worker.
            def deny_effect(*_args, **_kwargs):
                raise RuntimeError("This owned-window QA never executes operations.")
            host = Host(SimpleNamespace(due=lambda: []), executor=deny_effect, draft_executor=deny_effect,
                        timeline=True, native_fixture_preview=True)
            if args.evidence_json:
                from .qt_owned_evidence import OwnedPreviewEvidence
                evidence = OwnedPreviewEvidence(voice_requested=args.voice_model_dir is not None)
            if args.voice_model_dir is not None:
                from .qt_voice_qa import OwnedVoiceQA
                voice_qa = OwnedVoiceQA(host.timeline, args.voice_model_dir)
                app.aboutToQuit.connect(voice_qa.close)
            windows = []
            for dataset in _DATA:
                windows.append(_create_window(qt, dataset, next(iter(_DATA[dataset][2])),
                    observe_native=True, _preview_host=host, _voice_qa=voice_qa,
                    _console_current=console_current, _evidence=evidence, emit=lambda _receipt: None))
            if args.pet_observer:
                pet = qt_pet_observer.open_observer(qt, host.snapshot)
        else:
            windows = [_create_window(qt, dataset, row, once=args.once,
                       observe_native=args.observe_native_foreground, engineering=args.guarded_notepad)]
        code = app.exec()
        if voice_qa is not None:
            voice_qa.close()
        # Queue child teardown in the GUI thread before Python starts shutting
        # down. Keep the named local alive until app output is decided.
        deferred = qt[0].QEvent.Type.DeferredDelete.value
        if pet is not None:
            qt_pet_observer.close_observer(qt, pet)
            pet = None
        for window in windows:
            window._qa_refs[-1].deleteLater()  # destroy page/view before their owned profile
        qt[0].QCoreApplication.sendPostedEvents(None, deferred)
        for window in windows:
            window.close()
            window.deleteLater()
        qt[0].QCoreApplication.sendPostedEvents(None, deferred)
        if evidence is not None and code == 0:
            report = evidence.report()
            print(json.dumps(report, ensure_ascii=True))
            return 0 if report["readOnlySequenceObserved"] else 4
        return code
    except (ImportError, RuntimeError, AttributeError) as exc:
        diagnostic = "Qt source QA unavailable"
        if not args.evidence_json:
            diagnostic += f": {type(exc).__name__}: {exc}"
        print(diagnostic, file=sys.stderr)
        return 3
    finally:
        if pet is not None:
            qt_pet_observer.close_observer(qt, pet)
        if voice_qa is not None:
            # Outside the Qt event loop and after signal/revocation. Never
            # wait for microphone release or recognition in a GUI callback.
            thread = voice_qa.close()
            if thread is not None:
                thread.join(1.0)
            if (thread is not None and thread.is_alive()) or voice_qa.release_uncertain():
                print("未确认麦克风已经释放。请检查专用测试机的系统麦克风状态。", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
