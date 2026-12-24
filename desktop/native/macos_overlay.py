"""macOS Engineering overlay. Main-thread run(server); never authorizes actions."""
from functools import partial
import json
import math
import re
import sys
from threading import Lock, Thread
import time
from urllib.parse import urlsplit

KEY = re.compile(r"[A-Za-z0-9_-]{43}")
ORIGIN = re.compile(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})")
FRAME_LIMIT = 32768


def local_origin(origin):
    m = ORIGIN.fullmatch(origin) if isinstance(origin, str) else None
    return bool(m and int(m[1]) <= 65535)


def local_page(url, origin):
    if not local_origin(origin) or not isinstance(url, str) or not url.startswith(origin + "/"):
        return False
    try:
        u = urlsplit(url)
    except ValueError:
        return False
    return (u.scheme == "http" and "http://" + u.netloc == origin and u.path == "/" and
            not u.query and (not u.fragment or bool(KEY.fullmatch(u.fragment))))


def number(value):
    return type(value) in (int, float) and -FRAME_LIMIT <= value <= FRAME_LIMIT and math.isfinite(value)


def validated_layout(message):
    """Web layout identifies interactive rectangles only. Pointer is never a hit region."""
    if not isinstance(message, str) or len(message) > 2200:
        return None
    try:
        d = json.loads(message)
    except ValueError:
        return None
    if not isinstance(d, dict) or set(d) not in ({"w", "h", "scale", "areas"},
                                               {"w", "h", "scale", "areas", "focus"}):
        return None
    w, h, scale, areas = (d[k] for k in ("w", "h", "scale", "areas"))
    if not (number(w) and number(h) and w >= 1 and h >= 1 and number(scale)
            and scale == 1 and isinstance(areas, list) and len(areas) <= 10):
        return None
    focus=d.get("focus",[])
    if (not isinstance(focus,list) or len(focus)>2 or
            any(type(i) is not int or not 0<=i<len(areas) for i in focus) or len(set(focus))!=len(focus)):
        return None
    out = []
    for b in areas:
        if not isinstance(b, list) or len(b) != 5 or not all(number(v) for v in b):
            return None
        left, top, right, bottom, radius = b
        if not (0 <= left < right <= w and 0 <= top < bottom <= h and
                0 <= radius <= min(right - left, bottom - top) / 2):
            return None
        out.append(tuple(b))
    return (w, h, tuple(out))


def hits(x, y, areas):
    for l, t, r, b, radius in areas:
        if l <= x < r and t <= y < b:
            a = max(l + radius, min(r - radius, x))
            c = max(t + radius, min(b - radius, y))
            if (x - a) ** 2 + (y - c) ** 2 <= radius ** 2:
                return True
    return False


def ax_to_viewport(screen_x, screen_y, primary_left, primary_top, frame):
    """AX screen points top down; Cocoa global points bottom up; WK CSS points top down."""
    if not all(number(i) for i in (screen_x, screen_y, primary_left, primary_top, *frame)):
        return None
    left, bottom, width, height = frame
    if width <= 0 or height <= 0:
        return None
    x, y = primary_left + screen_x - left, bottom + height - (primary_top - screen_y)
    return (x, y) if 0 <= x < width and 0 <= y < height else None


def corner_frame(visible):
    """Fit a bounded panel into lower-right usable desktop; never a full-display overlay."""
    l, b, w, h = visible
    margin = min(8, w / 4, h / 4)
    width, height = min(376, w - 2 * margin), min(494, h - 2 * margin)
    return l + w - margin - width, b + margin, width, height


def frame_values(rect):
    return (float(rect.origin.x), float(rect.origin.y), float(rect.size.width), float(rect.size.height))


_REMINDER_PERIOD = 1.0
_REMINDER_STALE = 3.0


def reminder_menu_state(mic_hot, due, loaded):
    """Labels are fixed and generic. A missing observation is not 'no reminder'."""
    title = "◉ 虚空叩问"
    if mic_hot is True:
        title += " · 麦克风"
    if due is True:
        title += " · 到点提醒"
    if loaded is not True:
        return title, ("到点提醒（界面暂不可用）" if due is True else "应用内提醒（界面暂不可用）"), False
    label = ("查看到点提醒" if due is True else
             "查看应用内提醒（状态暂不可读）" if due is not False else "查看应用内提醒")
    return title, label, True


def _start_reminder_probe(fn):
    Thread(target=fn,name="xukong-mac-reminder-hint",daemon=True).start()


class InAppReminderHint:
    """Bounded local presence-read worker; never AppKit, delivery or acknowledgment."""
    def __init__(self, read_due, *, clock=time.monotonic, start=_start_reminder_probe):
        self._read_due,self._clock,self._start=read_due,clock,start
        self._lock=Lock()
        self._when=self._value=None
        self._next=0.0
        self._running=self._closed=False

    def poll(self):
        now=self._clock()
        with self._lock:
            if self._closed:
                return None
            value=(self._value if self._when is not None and 0 <= now-self._when < _REMINDER_STALE else None)
            if self._running or now<self._next or not callable(self._read_due):
                return value
            self._running=True
            self._next=now+_REMINDER_PERIOD
        try:
            self._start(lambda:self._read(now))
        except RuntimeError:
            with self._lock:
                self._running=False
                self._when,self._value=None,None
        return value

    def _read(self, started):
        with self._lock:
            if self._closed:
                self._running=False
                return
        try:
            value=self._read_due()
        except Exception:
            value=None
        ready=self._clock()
        with self._lock:
            self._running=False
            if not self._closed:
                # Reject an old observation after a stalled DB read. The UI
                # reports unknown, not that there is nothing to acknowledge.
                self._when=ready
                self._value=(value if type(value) is bool and 0 <= ready-started < _REMINDER_STALE else None)

    def close(self):
        with self._lock:
            self._closed=True
            self._when,self._value=None,None


LAYOUT_BODY = r"""
  const rects = ['summon','panel','reminder','pet-keyboard','voice','pet-tasks','stop'];
  // Three separate visible brief cards. No rectangle for the transparent
  // dock or gaps between adjacent buttons/cards.
  const briefNodes=()=>Array.from(document.querySelectorAll('#task-briefs > .pet-brief')).slice(0,3);
  let scheduled = false, old = '', movingUntil=0;
  function layout() {
    scheduled = false;
    const w = innerWidth, h = innerHeight;
    const nodes=rects.map(id=>document.getElementById(id)).concat(briefNodes());
    const entries = nodes.flatMap(node => {
      if (!node || node.hidden || node.closest('[hidden]')) return [];
      const b = node.getBoundingClientRect();
      const l = Math.max(0, b.left), t = Math.max(0, b.top);
      const r = Math.min(w, b.right), end = Math.min(h, b.bottom);
      if (r <= l || end <= t) return [];
      const u = Math.min(r-l,end-t)/2;
      const radius = node.id==='summon' ? u : Math.min(u, ['panel','reminder'].includes(node.id)?20:14);
      return [{area:[l,t,r,end,radius],focus:['panel','pet-keyboard'].includes(node.id)}];
    });
    const areas=entries.map(e=>e.area);
    const focus=entries.flatMap((e,i)=>e.focus?[i]:[]);
    const row = JSON.stringify({w,h,scale:visualViewport?.scale ?? 1,areas,focus});
    if (row !== old) {
      window.webkit.messageHandlers.xukongOverlayLayout.postMessage(row);
      old = row;
    }
    if(performance.now()<movingUntil)sched();
  }
  function sched() { if (!scheduled) {scheduled = true; requestAnimationFrame(layout);} }
  // Re-read each short transform transition, not just its DOM attribute.
  // XShape follows the actual moving card; the gaps remain transparent.
  addEventListener('transitionrun',e=>{
    if(e.propertyName==='transform'&&e.target?.classList?.contains('pet-brief')){
      movingUntil=performance.now()+350;sched();
    }
  },true);
  addEventListener('transitionend',sched,true);
  addEventListener('transitioncancel',sched,true);
  addEventListener('resize',sched);
  addEventListener('xukong-overlay-reflow',()=>{old='';sched()});
  visualViewport?.addEventListener('resize',sched);
  const watch = new ResizeObserver(sched);
  for (const id of rects) {
    const node = document.getElementById(id);
    if (node) watch.observe(node);
  }
  // High-frequency portrait diagnostics never change an interaction box.
  // Ignore only these fields on the exact summon element. All visibility,
  // structure, style, geometry and true phase/pose changes still schedule.
  const portraitMetrics=new Set(['data-scene-position','data-orbit-angle','data-orbit-offset',
    'data-eye-track','data-eye-vector','data-eye-open','data-eye-gaze',
    'data-orbit-thickness','data-orbit-alpha','data-orbit-diameter']);
  const portrait=document.getElementById('summon');
  new MutationObserver(records=>{
    if(records.some(r=>r.type!=='attributes'||r.target!==portrait||!portraitMetrics.has(r.attributeName)))sched();
  }).observe(document.body,{attributes:true,childList:true,subtree:true});
  sched();

"""

SCRIPT = "(() => {\n  'use strict';\n" + LAYOUT_BODY + r"""
  function wrap() {
    const original = window.XukongPet;
    if (!original || window.__xukongMacPointer) return;
    let current = null, target = null;
    function merge(state) {
      const ok = state?.phase === 'acting' && target && target.taskId === state.taskId;
      return {...state, x: ok ? target.x : null, y: ok ? target.y : null};
    }
    window.__xukongMacPointer = next => {
      target = next;
      if (current) original.render(merge(current));
    };
    window.XukongPet = Object.freeze({...original,render(state) {
      if (!state || typeof state !== 'object') return false;
      if (!Object.hasOwn(state,'phase')) return original.render(state);
      current = state;
      return original.render(merge(state));
    }});
  }
  wrap();
  addEventListener('xukong-pet-ready',wrap,{once:true});
})();
"""


def prepare_startup():
    """Load required frameworks before the profile/server; create no GUI here."""
    if sys.platform != "darwin":
        raise RuntimeError("macOS 浮窗仅能在 macOS 14+ 上运行。")
    from threading import current_thread, main_thread
    if current_thread() is not main_thread():
        raise RuntimeError("macOS 浮窗必须在主线程启动。")
    try:
        import Foundation as F
        major = F.NSProcessInfo.processInfo().operatingSystemVersion().majorVersion
    except (ImportError, OSError, RuntimeError, AttributeError):
        raise RuntimeError("无法读取 macOS 系统版本或加载 Foundation；请按项目说明安装原生依赖。") from None
    if type(major) is not int or major < 14:
        raise RuntimeError("macOS 浮窗要求 macOS 14 或更新系统。")
    try:
        import AppKit as A
        import WebKit as W
        import objc
        panel, app = A.NSPanel, A.NSApplication
        web_view, store = W.WKWebView, W.WKWebsiteDataStore
        protocol = objc.protocolNamed
    except (ImportError, OSError, RuntimeError, AttributeError):
        raise RuntimeError("缺少 macOS 原生窗所需的 AppKit / WebKit；请按项目说明安装。") from None
    if not all(callable(x) for x in (panel, app, web_view, store, protocol)):
        raise RuntimeError("macOS 原生窗的 AppKit / WebKit 运行时不可用。")
    return partial(_run, A=A, F=F, W=W, objc=objc)


def run(server):
    """Run one menu-bar-owned overlay. Caller keeps the same-origin server alive."""
    return prepare_startup()(server)


def _run(server, *, A, F, W, objc):
    if not local_origin(server.origin) or not isinstance(server.token, str) or not KEY.fullmatch(server.token):
        raise RuntimeError("拒绝使用不符合约定的本机服务地址或凭证。")

    class XukongDesktopPetPanel(A.NSPanel):
        def canBecomeKeyWindow(self):
            return True

        def canBecomeMainWindow(self):
            return False

    class XukongDesktopPetDelegate(F.NSObject, protocols=[
            objc.protocolNamed("WKNavigationDelegate"), objc.protocolNamed("WKScriptMessageHandler")]):
        def webView_decidePolicyForNavigationAction_decisionHandler_(self, view, action, reply):
            frame = action.targetFrame()
            url = action.request().URL()
            ok = bool(frame and frame.isMainFrame() and url and
                      local_page(str(url.absoluteString()), server.origin))
            reply(W.WKNavigationActionPolicyAllow if ok else W.WKNavigationActionPolicyCancel)

        def userContentController_didReceiveScriptMessage_(self, manager, message):
            frame = message.frameInfo()
            request = frame.request()
            url = request.URL() if request is not None else None
            if (frame.isMainFrame() and url and
                    local_page(str(url.absoluteString()), server.origin)):
                body = message.body()
                controller.layout = validated_layout(body if isinstance(body, str) else str(body))
                if controller.layout is not None:
                    controller.loaded = True
                    controller.open_item.setEnabled_(True)
                    controller.sync_menu()
                    if not controller.hidden:
                        controller.window.orderFrontRegardless()
                controller.sync_input()

        def webViewWebContentProcessDidTerminate_(self, view):
            controller.go_passive("界面已中断；可用菜单停止任务。")

        def webView_didFailProvisionalNavigation_withError_(self, view, nav, err):
            controller.go_passive("界面加载失败；可用菜单停止任务。")

        def webView_didFailNavigation_withError_(self, view, nav, err):
            controller.go_passive("界面加载失败；可用菜单停止任务。")

    class XukongDesktopPetActions(F.NSObject):
        @objc.IBAction
        def openPet_(self, _):
            if not controller.loaded:
                return
            controller.show(True)
            controller.window.makeKeyWindow()
            controller.window.makeFirstResponder_(controller.web)
            controller.web.evaluateJavaScript_completionHandler_("window.XukongPet?.open?.()",None)

        @objc.IBAction
        def tasksPet_(self, _):
            if controller.loaded:
                controller.show(True)
                controller.window.makeKeyWindow()
                controller.web.evaluateJavaScript_completionHandler_("window.XukongPet?.openTasks?.()",None)

        @objc.IBAction
        def settingsPet_(self, _):
            if controller.loaded:
                controller.show(True)
                controller.window.makeKeyWindow()
                controller.web.evaluateJavaScript_completionHandler_("window.XukongPet?.openSettings?.()",None)

        @objc.IBAction
        def togglePet_(self, _):
            controller.show(controller.hidden)

        @objc.IBAction
        def stopPet_(self, _):
            controller.stop()

        @objc.IBAction
        def mutePet_(self, _):
            server.core.mute_voice()

        @objc.IBAction
        def exitPet_(self, _):
            controller.stop()
            A.NSApplication.sharedApplication().stop_(None)
            A.NSApplication.sharedApplication().postEvent_atStart_(
                A.NSEvent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_(
                    A.NSEventTypeApplicationDefined, (0, 0), 0, 0, 0, None, 0, 0, 0), False)

        @objc.signature(b"v@:@")
        def tickPet_(self, _):
            controller.tick()

        @objc.signature(b"v@:@")
        def screenChanged_(self, _):
            controller.sync_screen()

    class Controller:
        def __init__(self):
            self.layout = None
            self.loaded = False
            self.hidden = False
            self.primary = None
            self.pointer_value = None
            self.last_mouse = True
            self.actions = XukongDesktopPetActions.alloc().init()
            self.delegate = XukongDesktopPetDelegate.alloc().init()
            self.app = A.NSApplication.sharedApplication()
            self.app.setActivationPolicy_(A.NSApplicationActivationPolicyAccessory)
            self.status = A.NSStatusBar.systemStatusBar().statusItemWithLength_(A.NSVariableStatusItemLength)
            self.status.button().setTitle_("◉ 虚空叩问")
            self.menu = A.NSMenu.alloc().initWithTitle_("虚空叩问")
            self.menu.setAutoenablesItems_(False)
            self.open_item = self.item("打开对话","openPet:", "")
            self.open_item.setEnabled_(False)
            self.tasks_item=self.item("任务", "tasksPet:", "")
            self.settings_item=self.item("外观设置", "settingsPet:", "")
            self.tasks_item.setEnabled_(False)
            self.settings_item.setEnabled_(False)
            # This opens the same in-app reminder panel by user request only.
            self.reminder_item = self.item("应用内提醒（界面暂不可用）","openPet:", "")
            self.reminder_item.setEnabled_(False)
            self.reminder_hint = InAppReminderHint(getattr(server.core,"has_due_reminder",None))
            self.reminder_due = None
            self.menu_view = None
            self.toggle_item = self.item("隐藏桌宠", "togglePet:", "")
            self.item("停止当前任务","stopPet:", "")
            self.mute_item = self.item("关闭本机麦克风","mutePet:", "")
            self.mute_item.setEnabled_(False)
            self.mic_hot = False
            self.menu.addItem_(A.NSMenuItem.separatorItem())
            self.item("退出虚空叩问","exitPet:", "q")
            self.status.setMenu_(self.menu)

            self.window = XukongDesktopPetPanel.alloc().initWithContentRect_styleMask_backing_defer_(
                A.NSMakeRect(0, 0, 1, 1), A.NSWindowStyleMaskBorderless | A.NSWindowStyleMaskNonactivatingPanel,
                A.NSBackingStoreBuffered, False)
            self.window.setReleasedWhenClosed_(False)
            self.window.setOpaque_(False)
            self.window.setBackgroundColor_(A.NSColor.clearColor())
            self.window.setHasShadow_(False)
            self.window.setHidesOnDeactivate_(False)
            self.window.setLevel_(A.NSFloatingWindowLevel)
            self.window.setCollectionBehavior_(A.NSWindowCollectionBehaviorCanJoinAllSpaces |
                                              A.NSWindowCollectionBehaviorFullScreenAuxiliary)
            self.window.setIgnoresMouseEvents_(True)
            self.window.setBecomesKeyOnlyIfNeeded_(False)

            cfg = W.WKWebViewConfiguration.alloc().init()
            cfg.setWebsiteDataStore_(W.WKWebsiteDataStore.nonPersistentDataStore())
            self.manager = cfg.userContentController()
            self.manager.addScriptMessageHandler_name_(self.delegate, "xukongOverlayLayout")
            self.manager.addUserScript_(W.WKUserScript.alloc().initWithSource_injectionTime_forMainFrameOnly_(
                SCRIPT, W.WKUserScriptInjectionTimeAtDocumentEnd, True))
            self.web = W.WKWebView.alloc().initWithFrame_configuration_(A.NSMakeRect(0, 0, 1, 1), cfg)
            self.web.setNavigationDelegate_(self.delegate)
            self.web.setPageZoom_(1.0)
            self.web.setAllowsMagnification_(False)
            self.web.setUnderPageBackgroundColor_(A.NSColor.clearColor())
            self.window.setContentView_(self.web)
            self.sync_screen()
            F.NSNotificationCenter.defaultCenter().addObserver_selector_name_object_(
                self.actions, "screenChanged:", A.NSApplicationDidChangeScreenParametersNotification, None)
            self.timer = F.NSTimer.timerWithTimeInterval_target_selector_userInfo_repeats_(
                1/45, self.actions, "tickPet:", None, True)
            F.NSRunLoop.mainRunLoop().addTimer_forMode_(self.timer, F.NSRunLoopCommonModes)
            url = F.NSURL.URLWithString_(server.origin + "/#" + server.token)
            self.web.loadRequest_(F.NSURLRequest.requestWithURL_(url))

        def item(self, title, action, key):
            item = A.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(title, action, key)
            item.setTarget_(self.actions)
            self.menu.addItem_(item)
            return item

        def show(self, visible):
            self.hidden = not visible
            self.toggle_item.setTitle_("隐藏桌宠" if visible else "显示桌宠")
            if visible and self.loaded:
                self.window.orderFrontRegardless()
            else:
                self.window.orderOut_(None)
            self.sync_input()

        def stop(self):
            stop = getattr(server.core, "stop_current", None)
            try:
                if callable(stop):
                    return stop()
                s = server.core.snapshot()
                if s.get("taskId"):
                    return server.core.command({"kind": "stop", "taskId": s["taskId"]})
            except Exception:
                self.status.button().setToolTip_("未能确认停止请求。")
            return False

        def go_passive(self, tooltip):
            self.layout = None
            self.loaded = False
            self.open_item.setEnabled_(False)
            self.sync_menu()
            self.status.button().setToolTip_(tooltip)
            self.sync_input()
            self.window.orderOut_(None)

        def sync_screen(self):
            self.layout = None
            screens = A.NSScreen.screens()
            if not screens:
                self.primary = None
                self.sync_input()
                self.window.orderOut_(None)
                return
            s = screens[0]  # documented menu-bar/primary screen, not active-window screen
            self.primary = frame_values(s.frame())
            self.window.setFrame_display_(A.NSMakeRect(*corner_frame(frame_values(s.visibleFrame()))), True)
            self.sync_input()
            if self.loaded:
                if not self.hidden:
                    self.window.orderFrontRegardless()
                self.web.evaluateJavaScript_completionHandler_(
                    "dispatchEvent(new Event('xukong-overlay-reflow'))", None)

        def sync_input(self):
            ignore = True
            if self.layout and self.primary and self.loaded and not self.hidden:
                l, b, win_w, win_h = frame_values(self.window.frame())
                w, h, areas = self.layout
                if abs(w - win_w) <= 1 and abs(h - win_h) <= 1:
                    p = A.NSEvent.mouseLocation()  # position only; no event tap, keylogging or storage
                    ignore = not hits(p.x-l, b+win_h-p.y, areas)
            if self.last_mouse != ignore:
                self.window.setIgnoresMouseEvents_(ignore)
                self.last_mouse = ignore

        def sync_menu(self):
            self.tasks_item.setEnabled_(self.loaded)
            self.settings_item.setEnabled_(self.loaded)
            view = reminder_menu_state(self.mic_hot,self.reminder_due,self.loaded)
            if view != self.menu_view:
                title,label,enabled = view
                self.status.button().setTitle_(title)
                self.reminder_item.setTitle_(label)
                self.reminder_item.setEnabled_(enabled)
                self.menu_view = view

        def tick(self):
            svc = getattr(server.core,"voice",None)
            hot = bool(svc and svc.view()["active"])
            if hot != self.mic_hot:
                self.mic_hot = hot
                self.mute_item.setEnabled_(hot)
            self.reminder_due = self.reminder_hint.poll()
            self.sync_menu()
            self.sync_input()
            if not self.loaded or not self.primary:
                return
            provider = getattr(server.core, "pointer", None)
            current = None
            try:
                p = provider() if callable(provider) else None
                if (isinstance(p, dict) and p.get("space") == "macos-ax-screen" and
                        p.get("stage") == "invoked" and isinstance(p.get("taskId"), str) and
                        len(p["taskId"]) <= 128 and self.layout):
                    l, b, _, h = self.primary
                    frame = frame_values(self.window.frame())
                    if abs(self.layout[0]-frame[2]) <= 1 and abs(self.layout[1]-frame[3]) <= 1:
                        spot = ax_to_viewport(p.get("screen_x"), p.get("screen_y"), l, b+h, frame)
                        if spot is not None:
                            current = {"taskId": p["taskId"], "x": spot[0], "y": spot[1]}
            except Exception:
                pass  # missing geometry never fabricates a target
            if current != self.pointer_value:
                self.pointer_value = current
                self.web.evaluateJavaScript_completionHandler_(
                    "window.__xukongMacPointer?.(" + json.dumps(current, ensure_ascii=True, allow_nan=False) + ")", None)

        def close(self):
            self.timer.invalidate()
            self.reminder_hint.close()
            F.NSNotificationCenter.defaultCenter().removeObserver_(self.actions)
            self.manager.removeScriptMessageHandlerForName_("xukongOverlayLayout")
            self.web.setNavigationDelegate_(None)
            self.web.stopLoading()
            self.window.orderOut_(None)
            A.NSStatusBar.systemStatusBar().removeStatusItem_(self.status)

    controller = Controller()
    try:
        controller.app.run()
    finally:
        controller.stop()
        controller.close()
