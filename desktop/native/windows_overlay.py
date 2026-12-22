"""Windows host for the existing black-hole UI and same LocalHost/task state."""
from __future__ import annotations

import ctypes as C
from ctypes import wintypes as W
from functools import partial
from pathlib import Path
import math
import os
import sys
import threading
import time

from .windows_projection import (PHASES, STOPPABLE, PointerLease, exact_origin, prepare_dpi,
                                 shared_art, sprite, windows_point_space)

from .reminder_tray import ReminderTray
from .stop_projection import windows_labels

class Poll:
    """Fetch behind the UI thread so a SQLite query never blocks the stop affordance."""
    def __init__(self, core):
        self.core=core
        self.latest=None
        self.done=threading.Event()
        self.t=threading.Thread(target=self.watch,name="desktop-overlay-state",daemon=True)
        self.t.start()
    def watch(self):
        while not self.done.is_set():
            try:
                t=time.monotonic()
                s=self.core.snapshot(native=True)
                pointer=getattr(self.core,"pointer",lambda:None)()
                self.latest=(t,s,pointer)
            except Exception:
                self.latest=None
            self.done.wait(.10)
    def close(self):
        self.done.set()
        self.t.join(timeout=.25)

class Win:
    WS_EX_LAYERED=0x80000
    WS_EX_TRANSPARENT=0x20
    WS_EX_NOACTIVATE=0x8000000
    def __init__(self):
        self.u=C.WinDLL("user32",use_last_error=True)
        self.get=self.u.GetWindowLongW
        self.get.argtypes=[W.HWND,C.c_int]
        self.get.restype=W.LONG
        self.u.MonitorFromPoint.argtypes=[W.POINT,W.DWORD]
        self.u.MonitorFromPoint.restype=W.HANDLE
        self.u.SetWindowPos.argtypes=[W.HWND,W.HWND,C.c_int,C.c_int,C.c_int,C.c_int,W.UINT]
        self.u.SetWindowPos.restype=W.BOOL
        self.u.GetWindowRect.argtypes=[W.HWND,C.POINTER(W.RECT)]
        self.u.GetWindowRect.restype=W.BOOL
        self.u.SystemParametersInfoW.argtypes=[W.UINT,W.UINT,C.c_void_p,W.UINT]
        self.u.SystemParametersInfoW.restype=W.BOOL
    def animation(self):
        out=W.BOOL()
        return bool(self.u.SystemParametersInfoW(0x1042,0,C.byref(out),0) and out.value)
    def pet_safe(self, widget):
        style=self.get(int(widget.winId()),-20)
        required=self.WS_EX_LAYERED | self.WS_EX_NOACTIVATE
        return style & required == required
    def at(self, widget, x, y):
        r=W.RECT()
        return bool(self.u.GetWindowRect(int(widget.winId()),C.byref(r)) and r.left==x and r.top==y)
    def move_pointer(self, widget, x, y):
        if windows_point_space() != "windows-uia-physical": return False
        if not self.u.MonitorFromPoint(W.POINT(x,y),0): return False
        hwnd=int(widget.winId())
        style=self.get(hwnd,-20)
        required=self.WS_EX_LAYERED | self.WS_EX_TRANSPARENT | self.WS_EX_NOACTIVATE
        if style & required != required: return False
        # Physical Win32 coordinates on this PMv2 thread. Do not feed them to
        # QWidget.move(), whose Windows geometry is Qt's DPI-dependent DIP space.
        return bool(self.u.SetWindowPos(hwnd,C.c_void_p(-1),x,y,0,0,0x0001|0x0010))

def _input_desktop_observed():
    from .workflow_qt_foreground import _Win32Reader
    reader = _Win32Reader(C.WinDLL("user32", use_last_error=True))
    return reader._input_desktop(threading.get_native_id()) is not None


def _load_qt():
    failure = "缺少 Windows 原生窗所需的 Qt / WebEngine 运行时；请按项目说明安装。"
    try:
        from PySide6.QtCore import Qt,QByteArray,QPoint,QRectF,QSize,QTimer,QUrl
        from PySide6.QtWidgets import (QApplication,QGridLayout,QLabel,QMenu,QStyle,
                                      QSystemTrayIcon,QWidget)
        existing = QApplication.instance()
    except (ImportError, OSError, RuntimeError, AttributeError):
        raise RuntimeError(failure) from None
    if existing is not None:
        raise RuntimeError("已有 Qt 实例，无法独立初始化原生窗口。")
    # Never first-import WebEngine into a known live Qt application.
    try:
        from PySide6.QtGui import QColor,QIcon,QPainter,QPixmap
        from PySide6.QtSvg import QSvgRenderer
        from PySide6.QtWebEngineCore import (QWebEnginePage,QWebEngineProfile,QWebEngineSettings,
                                            QWebEngineUrlRequestInterceptor)
        from PySide6.QtWebEngineWidgets import QWebEngineView
    except (ImportError, OSError, RuntimeError, AttributeError):
        raise RuntimeError(failure) from None
    return ((Qt,QByteArray,QPoint,QRectF,QSize,QTimer,QUrl),
            (QColor,QIcon,QPainter,QPixmap,QSvgRenderer),
            (QWebEnginePage,QWebEngineProfile,QWebEngineSettings,QWebEngineUrlRequestInterceptor,QWebEngineView),
            (QApplication,QGridLayout,QLabel,QMenu,QStyle,QSystemTrayIcon,QWidget))


def prepare_startup():
    """Check the candidate runtime on the same startup thread, without a Qt app."""
    if sys.platform != "win32":
        raise RuntimeError("这个原生桌面窗口只用于 Windows。")
    if threading.current_thread() is not threading.main_thread():
        raise RuntimeError("Windows 原生窗口必须在主线程启动。")
    if any(os.getenv(k) for k in ("QTWEBENGINE_REMOTE_DEBUGGING", "QTWEBENGINE_DISABLE_SANDBOX",
                                  "QTWEBENGINE_CHROMIUM_FLAGS", "QTWEBENGINEPROCESS_PATH")):
        raise RuntimeError("请清除外部 Qt WebEngine 调试或安全覆盖配置后重启。")
    qpa = os.getenv("QT_QPA_PLATFORM", "")
    # Qt accepts plugin:options (e.g. windows:darkmode=0); do not
    # reject native plugin options or allow a headless fallback list.
    if qpa and (";" in qpa or qpa.partition(":")[0].lower() != "windows"):
        raise RuntimeError("原生浮窗要求 Windows 图形后端；请清除 QT_QPA_PLATFORM 覆盖配置。")

    from .qa_platform import windows_native_x64
    try:
        major, minor, build = sys.getwindowsversion().platform_version
        old_windows = (major, minor, build) < (10, 0, 17763)
    except (AttributeError, OSError, TypeError, ValueError):
        raise RuntimeError("无法确认本机 Windows 版本。") from None
    if old_windows:
        raise RuntimeError("当前 Qt 原生浮窗候选要求 Windows 10 1809（17763）或更新版本。")
    try:
        native_x64 = windows_native_x64()
    except (OSError, AttributeError, TypeError, ValueError):
        native_x64 = False
    if not native_x64:
        raise RuntimeError("当前 Qt 原生浮窗候选要求 Windows x64 与原生 x64 Python；其他架构未在此候选支持。")
    try:
        input_ready = _input_desktop_observed()
    except (OSError, AttributeError, RuntimeError, TypeError):
        input_ready = False
    if not input_ready:
        raise RuntimeError("未确认当前会话可接收输入的桌面；请在已解锁的 Windows 桌面启动。")

    # DPI awareness is a process-local setting and must precede Qt. The
    # check does not create a window/renderer or grant desktop control.
    existing_qt = sys.modules.get("PySide6.QtCore")
    if existing_qt is not None and existing_qt.QCoreApplication.instance() is not None:
        raise RuntimeError("已有 Qt 实例，无法独立初始化原生窗口。")
    prepare_dpi()
    return partial(_run, qt=_load_qt())


def run(server):
    """Run Qt on the main thread. Existing LocalHost HTTP service must already run."""
    return prepare_startup()(server)


def _run(server, *, qt):
    port=exact_origin(server.origin,server.token)
    ((Qt,QByteArray,QPoint,QRectF,QSize,QTimer,QUrl),
     (QColor,QIcon,QPainter,QPixmap,QSvgRenderer),
     (QWebEnginePage,QWebEngineProfile,QWebEngineSettings,QWebEngineUrlRequestInterceptor,QWebEngineView),
     (QApplication,QGridLayout,QLabel,QMenu,QStyle,QSystemTrayIcon,QWidget))=qt
    if QApplication.instance() is not None:
        raise RuntimeError("已有 Qt 实例，无法独立初始化原生窗口。")
    defs,ptr=shared_art((Path(__file__).parents[1]/"pet"/"web"/"index.html").read_text(encoding="utf8"))
    app=QApplication(["虚空叩问"])
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("虚空叩问")
    win=Win()
    poll=Poll(server.core)
    lease=PointerLease()
    F=Qt.WindowType
    A=Qt.WidgetAttribute
    now=time.monotonic
    calm=not win.animation()
    renderers={}
    def renderer(phase,blink=False,pointer=False):
        k=(phase,blink,pointer)
        if k not in renderers:
            r=QSvgRenderer(QByteArray(sprite(defs,ptr,phase,blink,pointer)))
            if not r.isValid(): raise RuntimeError("小黑洞形象资源无法载入。")
            renderers[k]=r
        return renderers[k]

    class Ball(QWidget):
        def __init__(self,pointer=False):
            super().__init__()
            self.pointer=pointer
            self.phase="idle"; self.shown_as_cursor=False; self.stop_hint=False; self.pulse=False
            self.chip="虚空叩问"; self.press=None
            flags=F.FramelessWindowHint|F.WindowStaysOnTopHint|F.Tool|F.WindowDoesNotAcceptFocus
            if pointer: flags |= F.WindowTransparentForInput
            self.setWindowFlags(flags)
            self.setAttribute(A.WA_TranslucentBackground)
            self.setAttribute(A.WA_ShowWithoutActivating)
            if pointer: self.setAttribute(A.WA_TransparentForMouseEvents)
            self.setFixedSize(50,48) if pointer else self.setFixedSize(124,106)
            self.setAccessibleName("虚空叩问助手光标" if pointer else "虚空叩问")
        def paintEvent(self,event):
            p=QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
            p.fillRect(self.rect(),Qt.GlobalColor.transparent)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
            t=now()
            if self.pointer:
                if self.pulse:
                    p.setPen(QColor(245,191,133,170)); p.drawEllipse(QRectF(1,1,16,16))
                renderer("acting",False,True).render(p,QRectF(0,0,50,48))
            else:
                if not self.shown_as_cursor:
                    y=0 if calm else 1.8*math.sin(t*1.1)
                    blink=not calm and t%6.1 < .13 and self.phase in {"idle","done","listening"}
                    renderer(self.phase,blink).render(p,QRectF(0,y,124,96))
                p.setPen(QColor("#95728c")); p.setBrush(QColor("#221a29"))
                chip=QRectF(9,79,106,25) if self.shown_as_cursor else QRectF(21,83,82,21)
                p.drawRoundedRect(chip,10,10)
                p.setPen(QColor("#ffe4bf"))
                p.drawText(chip,Qt.AlignmentFlag.AlignCenter,self.chip)
            p.end()
        def mousePressEvent(self,event):
            if not self.pointer and event.button()==Qt.MouseButton.LeftButton:
                self.press=(event.globalPosition().toPoint(),self.pos(),False)
                event.accept()
        def mouseMoveEvent(self,event):
            if self.press is None or self.stop_hint: return
            start,base,drag=self.press
            d=event.globalPosition().toPoint()-start
            if drag or d.manhattanLength()>=QApplication.startDragDistance():
                self.move(base+d)
                self.press=(start,base,True)
        def mouseReleaseEvent(self,event):
            if self.press is None or event.button()!=Qt.MouseButton.LeftButton: return
            _,__,drag=self.press
            self.press=None
            if drag:
                clamp_ball()
            elif self.stop_hint:
                stop_now()
            else:
                open_panel()
            event.accept()
        def contextMenuEvent(self,event):
            if not self.pointer:
                menu.exec(event.globalPos())

    class Filter(QWebEngineUrlRequestInterceptor):
        def interceptRequest(self,info):
            u=info.requestUrl()
            path=u.path()
            from desktop.host import ASSETS
            allowed=frozenset(ASSETS)|{"/api/state","/api/command","/favicon.ico"}
            info.block(u.scheme()!="http" or u.host()!="127.0.0.1" or u.port() != port or path not in allowed
                       or bool(u.userInfo()))
    class Page(QWebEnginePage):
        def acceptNavigationRequest(self,url,kind,isMainFrame):
            return bool(isMainFrame and url.scheme()=="http" and url.host()=="127.0.0.1"
                        and url.port()==port and url.path()=="/" and not url.query() and not url.userInfo())
        def createWindow(self,kind): return None
    class Panel(QWidget):
        def __init__(self):
            super().__init__(None,F.Tool)
            self.setWindowTitle("虚空叩问")
            self.resize(462,610)
            self.setMinimumSize(335,320)
            self.setStyleSheet("QWidget { background: #17121c; color: #ffefdb; }")
            self.layoutbox=QGridLayout(self); self.layoutbox.setContentsMargins(0,0,0,0)
            self.view=QWebEngineView(self)
            self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
            self.err=QLabel("本机对话未能打开。关闭窗口后可从虚空叩问重新尝试。",self)
            self.err.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.err.setWordWrap(True)
            self.layoutbox.addWidget(self.view,0,0)
            self.layoutbox.addWidget(self.err,0,0)
            self.err.hide()
            self.profile=QWebEngineProfile(self)
            self.profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.NoCache)
            filt=Filter(self.profile)
            self.profile.setUrlRequestInterceptor(filt)
            self.request_filter=filt
            self.profile.downloadRequested.connect(lambda item: item.cancel())
            self.page=Page(self.profile,self.view)
            self.page.permissionRequested.connect(lambda perm: perm.deny())
            self.page.fullScreenRequested.connect(lambda req: req.reject())
            settings=self.page.settings()
            for member in ("JavascriptCanOpenWindows","JavascriptCanAccessClipboard","JavascriptCanPaste",
                           "LocalContentCanAccessFileUrls","LocalContentCanAccessRemoteUrls",
                           "AllowRunningInsecureContent","FullScreenSupportEnabled","PdfViewerEnabled"):
                settings.setAttribute(getattr(QWebEngineSettings.WebAttribute,member),False)
            self.page.setBackgroundColor(QColor("#17121c"))
            self.view.setPage(self.page)
            self.view.loadFinished.connect(self.loaded)
            self.page.renderProcessTerminated.connect(lambda *args:self.loaded(False))
            self.ok=False
            self.loading=False
        def url(self):
            u=QUrl(server.origin+"/")
            u.setFragment(server.token)
            return u
        def loaded(self,ok):
            self.loading=False; self.ok=bool(ok)
            self.err.setVisible(not ok)
            self.view.setVisible(bool(ok))
            if ok and self.isVisible(): self.reveal()
        def reveal(self):
            # UI-only, triggered by clicking the pet/tray. Never approves a task.
            self.page.runJavaScript("if (document.querySelector('#panel')?.hidden) document.querySelector('#summon')?.click()")
        def open(self):
            if not self.ok and not self.loading:
                self.err.hide(); self.view.show()
                self.loading=True; self.view.load(self.url())
            if self.ok: self.reveal()
        def closeEvent(self,event):
            event.ignore(); self.hide(); update_visibility()
        def keyPressEvent(self,event):
            if event.key()==Qt.Key.Key_Escape:
                stop_now(); event.accept()
            else:
                super().keyPressEvent(event)

    ball=Ball()
    cursor=Ball(True)
    panel=None
    window_ok=True
    last_phase=None
    pointer_visible=False
    pointer_coord=None
    tray=QSystemTrayIcon(app)
    reminder_tray=ReminderTray(tray, QSystemTrayIcon.isSystemTrayAvailable)
    menu=QMenu()
    state_action=menu.addAction("状态：等待本机状态")
    state_action.setEnabled(False)
    opener=menu.addAction("打开虚空叩问")
    stopper=menu.addAction("停止当前任务")
    mute_action=menu.addAction("关闭本机麦克风")
    mute_action.setEnabled(False)
    menu.addSeparator()
    exit_action=menu.addAction("退出虚空叩问")
    ico=QPixmap(QSize(64,64)); ico.fill(Qt.GlobalColor.transparent)
    ip=QPainter(ico); renderer("idle").render(ip); ip.end()
    tray.setIcon(QIcon(ico))
    tray.setToolTip("虚空叩问")
    tray.setContextMenu(menu)

    def screen_for_ball():
        b=app.screenAt(ball.frameGeometry().center())
        return b or app.primaryScreen()
    def anchor():
        rect=screen_for_ball().availableGeometry()
        ball.move(rect.right()-ball.width()-14,rect.bottom()-ball.height()-14)
    def clamp_ball():
        rect=screen_for_ball().availableGeometry()
        ball.move(max(rect.left(),min(ball.x(),rect.right()-ball.width())),
                  max(rect.top(),min(ball.y(),rect.bottom()-ball.height())))
    def update_visibility():
        if window_ok and (panel is None or not panel.isVisible()): ball.show()
        else: ball.hide()
    def open_panel(*_):
        nonlocal panel
        if panel is None: panel=Panel()
        rect=screen_for_ball().availableGeometry()
        panel.resize(min(462,rect.width()),min(610,rect.height()))
        panel.move(max(rect.left(),min(ball.x()-panel.width()+ball.width(),rect.right()-panel.width())),
                   max(rect.top(),min(ball.y()-panel.height()-12,rect.bottom()-panel.height())))
        panel.open()
        panel.show();panel.raise_();panel.activateWindow()
        update_visibility()
    def stop_now(*_):
        # No prompts, JS/model or web process is on this path. No claims about
        # success here; the pet projects the subsequent verified task state.
        server.core.stop_current()
    def tick():
        nonlocal pointer_visible,pointer_coord,last_phase,window_ok
        item=poll.latest
        timestamp,state,record=item if item is not None else (0,{},None)
        if now()-timestamp>.9: state={"phase":"error"};record=None
        phase=state.get("phase","error")
        if not isinstance(phase,str) or phase not in PHASES:
            phase="error"
            state={"phase":"error"}
            record=None
        if phase=="acting" and last_phase!="acting" and panel and panel.isVisible():
            panel.hide(); update_visibility()
        last_phase=phase
        target=lease.get(state,record,now())
        # The cursor starts as hidden. Show without activation and immediately
        # position only when target metadata and true monitor space agree.
        if target is not None and (not pointer_visible or pointer_coord!=target or not win.at(cursor,*target[2:4])):
            x,y=target[2:4]
            if not pointer_visible: cursor.winId()
            pointer_visible=win.move_pointer(cursor,x,y)
            pointer_coord=target if pointer_visible else None
            cursor.pulse=target[4]=="invoked"
            if pointer_visible:
                if not cursor.isVisible():
                    cursor.show()
                    pointer_visible=win.move_pointer(cursor,x,y)
                cursor.update()
        if target is None or not pointer_visible:
            cursor.hide(); pointer_visible=False; pointer_coord=None
        ball.phase=phase
        reminder_tray.poll(state.get("dueReminderOccurrences", ()))
        ball.shown_as_cursor=pointer_visible
        ball.stop_hint=phase=="acting"
        mic=state.get("voice",{})
        hot=isinstance(mic,dict) and bool(mic.get("active"))
        status,chip,accessible,tooltip=windows_labels(state,PHASES[phase],floating_ok=window_ok)
        ball.chip=chip
        ball.setAccessibleName("虚空叩问："+accessible)
        ball.update()
        state_action.setText("状态："+status)
        stopper.setEnabled((phase in STOPPABLE and phase!="stopping") or phase=="error")
        mute_action.setEnabled(hot)
        if tray.toolTip() != tooltip:
            tray.setToolTip(tooltip)
    def exit_shell(*_):
        stop_now()
        app.quit()

    opener.triggered.connect(open_panel)
    stopper.triggered.connect(stop_now)
    mute_action.triggered.connect(lambda *_: server.core.mute_voice())
    exit_action.triggered.connect(exit_shell)
    tray.activated.connect(lambda reason:open_panel() if reason==QSystemTrayIcon.ActivationReason.Trigger else None)
    tray.messageClicked.connect(open_panel)
    if QSystemTrayIcon.isSystemTrayAvailable(): tray.show()
    app.screenAdded.connect(lambda screen:clamp_ball())
    app.screenRemoved.connect(lambda screen:anchor())
    anchor()
    ball.show()
    # Windows's hit testing on layered windows passes exactly zero-alpha pixels
    # to underlying apps. If Qt fails to produce the required surface, fail safe.
    app.processEvents()
    if not win.pet_safe(ball):
        window_ok=False
        ball.hide()
        if not tray.isVisible():
            poll.close()
            raise RuntimeError("本机未能创建安全的透明浮球窗口。")
        tray.setToolTip("虚空叩问 · 此系统的透明浮球不可用")
    timer=QTimer(app); timer.setInterval(65); timer.timeout.connect(tick); timer.start()
    try:
        return app.exec()
    finally:
        timer.stop(); poll.close(); cursor.hide(); ball.hide(); tray.hide()


