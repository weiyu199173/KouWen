"""Opt-in macOS TextEdit adapter. One new untitled document; one bounded AX mutation."""
from __future__ import annotations

import math
import re
import subprocess
import time
import unicodedata

from .calculator import Unsupported, Unverified

APP_PATH = "/System/Applications/TextEdit.app"
APP_BUNDLE = "com.apple.TextEdit"
_FILE = frozenset({"file", "文件", "檔案"})
_NEW = frozenset({"new", "新建", "新增", "新建文稿", "新建文档", "新增文件", "新增文稿"})
_NEW_DOC = frozenset({"new document", "新建文稿", "新建文档", "新建文件", "新增文件", "新增文稿"})
_OPEN = frozenset({"open", "打开", "打開", "开启", "開啟"})
_UNTITLED = re.compile(r"(?:untitled|未命名|无标题|無標題|未加标题|未加標題)(?:[ \u00a0]+[0-9]{1,3})?")
_MISSING = object()  # Known no value, not unsupported or could-not-read.
_UNSUPPORTED = object()
_EMPTY_SAMPLE_BUDGET = .45  # absolute age from before the final AX metadata request


def _short_draft(text):
    # Defense in depth next to common executor validation. No normalization or
    # silent cleanup: the application readback must match exactly.
    if not isinstance(text, str) or not text.strip() or len(text) > 512:
        return False
    if any(c not in "\t\n" and unicodedata.category(c) in {"Cc", "Cf", "Cs"} for c in text):
        return False
    try:
        return len(text.encode("utf-16-le")) <= 1024
    except UnicodeError:
        return False


class Cocoa:
    def __init__(self):
        import AppKit
        import ApplicationServices
        import CoreFoundation

        self.ak = AppKit
        self.ax = ApplicationServices
        self.cf = CoreFoundation

    def trusted(self):
        return bool(self.ax.AXIsProcessTrusted())

    def apps(self):
        return self.ak.NSRunningApplication.runningApplicationsWithBundleIdentifier_(APP_BUNDLE)

    def valid(self, app):
        return (not app.isTerminated() and app.bundleIdentifier() == APP_BUNDLE and
                app.bundleURL() is not None and str(app.bundleURL().path()) == APP_PATH)

    def active(self, app):
        return bool(app.isActive())

    def pid(self, app):
        return int(app.processIdentifier())

    def same_app(self, original, current):
        # AppKit explicitly distinguishes a running application from a PID:
        # the OS can recycle the latter after the old generation terminates.
        return (original is not None and current is not None
                and bool(original.isEqual_(current)))

    def activate(self):
        # One fixed absolute executable and Apple-owned application. No arguments
        # taken from user text; no input synthesis, script, shell or document path.
        try:
            subprocess.run(["/usr/bin/open", "-a", APP_PATH], check=True, timeout=4,
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (OSError, subprocess.SubprocessError) as e:
            raise Unsupported("未能打开系统文本编辑。") from e

    def root(self, pid):
        root = self.ax.AXUIElementCreateApplication(pid)
        if root is None or self.ax.AXUIElementSetMessagingTimeout(root, .35) != 0:
            raise Unsupported("无法建立有超时限制的文本编辑连接。")
        return root

    def same(self, a, b):
        return not any(v is None or v is _MISSING or v is _UNSUPPORTED for v in (a,b)) and bool(self.cf.CFEqual(a,b))

    def owner(self, node):
        err, pid = self.ax.AXUIElementGetPid(node, None)
        if err != 0:
            raise Unverified("无法验证文本编辑界面对象属于同一进程。")
        return int(pid)

    def attr(self, node, key):
        err, value = self.ax.AXUIElementCopyAttributeValue(node, key, None)
        if err == 0:
            return value if value is not None else _MISSING
        if err == self.ax.kAXErrorNoValue:
            return _MISSING
        if err == self.ax.kAXErrorAttributeUnsupported:
            return _UNSUPPORTED
        raise Unverified("文本编辑界面读取失败，未继续操作。")

    def settable(self, node):
        err, value = self.ax.AXUIElementIsAttributeSettable(node, "AXValue", None)
        return err == 0 and bool(value)

    def focused_empty(self, node):
        # Query only focus and length metadata on the exact retained editor.
        # A single AX message reduces gaps, not a transactional snapshot.
        try:
            err, values = self.ax.AXUIElementCopyMultipleAttributeValues(
                node, ("AXFocused", "AXNumberOfCharacters"),
                self.ax.kAXCopyMultipleAttributeOptionStopOnError, None)
            if err != 0 or isinstance(values, (str, bytes, dict)) or len(values) != 2:
                return False
            focused, count = values
            return focused is True and type(count) is int and count == 0
        except (AttributeError, TypeError, ValueError, RuntimeError):
            # Missing runtime support or unknown attributes cannot authorize a
            # fallback that reads a user-entered AXValue or overwrites it.
            return False

    def press(self, node):
        if self.ax.AXUIElementPerformAction(node, "AXPress") != 0:
            raise Unverified("未确认新建文稿动作，不能重试或选择另一份文稿。")

    def write(self, node, text):
        if self.ax.AXUIElementSetAttributeValue(node, "AXValue", text) != 0:
            raise Unverified("写入请求结果未知，不会重发。请看目标文稿。")

    def point(self, node):
        # Optional geometry only. Some PyObjC builds do not expose the AXValue
        # conversion. Without trustworthy coordinates the assistant mouse stays hidden.
        try:
            v, z = self.attr(node, "AXPosition"), self.attr(node, "AXSize")
            a,p = self.ax.AXValueGetValue(v, self.ax.kAXValueCGPointType, None)
            b,s = self.ax.AXValueGetValue(z, self.ax.kAXValueCGSizeType, None)
            if a and b and 0 < s.width <= 32768 and 0 < s.height <= 32768:
                x, y = p.x+s.width/2, p.y+s.height/2
                if all(math.isfinite(i) and abs(i) <= 32768 for i in (x,y)):
                    return {"screen_x": x, "screen_y": y, "space": "macos-ax-screen"}
        except (AttributeError, TypeError, ValueError, NotImplementedError, Unverified):
            pass
        return {}

    now = staticmethod(time.monotonic)
    sleep = staticmethod(time.sleep)


class NativeTextEdit:
    def __init__(self, api=None):
        self.api = api if api is not None else Cocoa()
        self.app = None
        self.pid = None
        self.root = None
        self.window = None
        self.text_area = None
        self.open_attempted = False
        self.write_attempted = False
        self.deadline = None

    def _within_budget(self):
        if self.deadline is not None:
            now = self.api.now()
            if type(now) not in (int,float) or not math.isfinite(now) or now >= self.deadline:
                raise Unverified("文本编辑目标超时，不会自动重试。")

    def _get(self, node, key):
        self._within_budget()
        return self.api.attr(node, key)

    def _dispatch_boundary(self, *, window=None, area=None, require_unsaved=False):
        # Perform no more AX target queries after the final cancellation and
        # deadline checks. A later native call can still race a new Stop.
        self._active()
        if window is not None:
            if require_unsaved:
                self.check()
                # AXValue can block while the same focused window is saved.
                # Discard the value unless this exact document still has no path.
                self._require_no_document_path(self._belongs(window),check_title=False)
            if (not self.api.same(window,self._focused()) or
                    (area is not None and not self.api.same(area,self._get(self.root,"AXFocusedUIElement")))):
                raise Unverified("最后一次检查发现文本编辑目标的焦点已改变。")
            self._active()  # bracket those AX calls with the same application
        self.check()
        self._within_budget()

    def _one(self):
        apps = tuple(self.api.apps())
        if not apps:
            return None
        if len(apps) != 1 or not self.api.valid(apps[0]):
            raise Unverified("无法唯一确认系统文本编辑身份。")
        return apps[0]

    def _active(self):
        app = self._one()
        if (app is None or self.app is None or self.api.pid(app) != self.pid
                or not self.api.same_app(self.app, app) or not self.api.active(app)):
            raise Unverified("文本编辑已退出、身份改变或不再位于前台。")

    def _has(self, node, nodes):
        return any(self.api.same(node, old) for old in nodes)

    def _belongs(self, node):
        if node is _UNSUPPORTED or node is _MISSING or node is None or self.api.owner(node) != self.pid:
            raise Unverified("界面对象不属于获准的文本编辑进程。")
        return node

    def _array(self, node, key, limit, *, optional=False):
        raw = self._get(node, key)
        if raw is _MISSING or (optional and raw is _UNSUPPORTED):
            if optional:
                return ()
            raise Unverified("没有可核验的窗口清单。")
        if raw is _UNSUPPORTED or isinstance(raw, (str, bytes, dict)):
            raise Unverified("文本编辑未提供可核验的界面清单。")
        try:
            if len(raw) > limit:
                raise Unverified("界面对象过多，不会盲目寻找写入目标。")
            return tuple(self._belongs(v) for v in raw)
        except TypeError as exc:
            raise Unverified("文本编辑返回了无效的界面清单。") from exc

    def _role(self, node, name):
        return self._get(node, "AXRole") == name

    def _title(self, node):
        raw = self._get(node,"AXTitle")
        return raw.strip().casefold() if isinstance(raw,str) else ""

    def _windows(self):
        windows = self._array(self.root, "AXWindows", 18)
        if any(self._has(w, windows[:i]) for i,w in enumerate(windows)):
            raise Unverified("出现重复窗口标识，未继续。")
        return windows

    def _focused(self):
        return self._get(self.root, "AXFocusedWindow")

    def _walk(self, scope, *, skip=()):
        stack = [(scope, 0)]
        visited = []
        while stack:
            node, depth = stack.pop()
            if len(visited) >= 140 or depth > 12 or self._has(node, visited):
                raise Unverified("新文本编辑窗口的界面层级无法唯一核验。")
            visited.append(node)
            yield node
            if skip and self._get(node,"AXRole") in skip:
                continue
            stack.extend((child, depth+1) for child in self._array(node, "AXChildren", 34, optional=True))

    def _create_control(self, prior):
        # Validate the single app-owned File>New menu item; do not open recents
        # and don't inspect any formerly open document text.
        menu = self._get(self.root, "AXMenuBar")
        if menu is not _MISSING and menu is not _UNSUPPORTED:
            files = [e for e in self._array(self._belongs(menu), "AXChildren", 30)
                     if self._role(e,"AXMenuBarItem") and self._title(e) in _FILE]
            if len(files) > 1:
                raise Unverified("出现多个“文件”菜单。")
            if files:
                menus = [m for m in self._array(files[0], "AXChildren", 12, optional=True) if self._role(m,"AXMenu")]
                if len(menus) > 1:
                    raise Unverified("出现多个“文件”菜单层级。")
                if menus:
                    found = [i for i in self._array(menus[0], "AXChildren", 50, optional=True)
                             if self._role(i,"AXMenuItem") and self._title(i) in _NEW]
                    if len(found) > 1:
                        raise Unverified("未能唯一识别“新建”。")
                    if found and self._get(found[0], "AXEnabled") is True:
                        return found[0], None
        # A supported initial Open dialog has a literal New Document button.
        # Do not click any generic dialog, choose a file, dismiss it, or guess.
        if len(prior) == 1 and self.api.same(prior[0],self._focused()):
            picker = prior[0]
            if (self._role(picker, "AXWindow") and self._get(picker,"AXSubrole") in {"AXDialog","AXSystemDialog"}
                    and self._title(picker) in _OPEN):
                # Picker children may include private filenames. For this path
                # inspect only roles and possible button labels, never editor
                # contents or the labels/values of file list cells.
                found = [i for i in self._walk(picker,skip={"AXBrowser","AXCollection","AXComboBox","AXList","AXOutline","AXScrollArea","AXTable","AXTextArea","AXTextField"}) if self._role(i,"AXButton")
                         and self._title(i) in _NEW_DOC and self._get(i,"AXEnabled") is True]
                if len(found) == 1:
                    return found[0], picker
        raise Unsupported("未找到唯一可用的系统文本编辑“新建文稿”控件。")

    def _scope(self, w, *, initial):
        self._active()
        if not self.api.same(w,self._focused()) or not self._has(w,self._windows()):
            raise Unverified("新建文稿不再是当前文本编辑窗口。")
        if (not self._role(w,"AXWindow") or self._get(w,"AXSubrole") != "AXStandardWindow" or
                self._get(w,"AXModal") is True):
            raise Unverified("目标不是标准文本编辑文稿窗口。")
        self._require_no_document_path(w, check_title=initial)

        areas = []
        for node in self._walk(w):
            role = self._get(node,"AXRole")
            if role in {"AXSheet", "AXDialog"}:
                raise Unverified("新建文稿有弹窗，不会读写。")
            if role == "AXTextArea":
                areas.append(node)
        if len(areas) != 1:
            raise Unverified("未找到唯一的文本编辑区。")
        area = areas[0]
        focused_ui = self._get(self.root,"AXFocusedUIElement")
        if not self.api.same(area,focused_ui):
            raise Unverified("文稿编辑区没有焦点，不会输入。")
        return area

    def _require_no_document_path(self, window, *, check_title):
        if check_title and not _UNTITLED.fullmatch(self._title(window)):
            raise Unverified("无法确认临时文稿的无标题身份。")
        doc = self._get(window,"AXDocument")
        if doc is not _MISSING and not (isinstance(doc,str) and doc == ""):
            raise Unverified("不能确认目标仍无路径，未继续。")

    def _fresh_empty_boundary(self, window, area):
        # Discard earlier observations after the potentially blocking AX
        # identity/focus calls. Recheck the original retained window's title
        # and absence of a path, then query just focus+length on its same AX
        # area. No prewrite AXValue is copied, even for a newly typed draft.
        self._dispatch_boundary(window=window,area=area)
        self._require_no_document_path(self._belongs(window),check_title=True)
        self._belongs(area)
        self.check()
        self._within_budget()
        sampled_from = self.api.now()
        if self.api.focused_empty(area) is not True:
            raise Unverified("目标编辑区不再聚焦或不能确认仍为空，未写入文稿。")
        self._active()
        self.check()
        self._within_budget()
        now = self.api.now()
        if (type(sampled_from) not in (int,float) or type(now) not in (int,float)
                or not 0 <= now - sampled_from < _EMPTY_SAMPLE_BUDGET):
            raise Unverified("最后一次空白核验已经过时，未写入文稿。")
        # This is a last observed boundary, not AX compare-and-set. macOS
        # can still change the target between this observation and AXSetValue.

    def _value(self, node):
        count = self._get(node,"AXNumberOfCharacters")
        if type(count) is int and not 0 <= count <= 512:
            raise Unverified("编辑区内容超出本次核验范围。")
        value = self._get(node,"AXValue")
        if not isinstance(value,str) or len(value) > 512:
            raise Unverified("无法核验文本编辑区的文字。")
        return value

    def open_fresh(self, check):
        self.check = check
        check()
        if self.open_attempted:
            raise Unverified("这个适配器已发起一次新建，不会重试。")
        self.open_attempted = True
        if not self.api.trusted():
            raise Unsupported("文本编辑任务需要用户先授予系统辅助功能权限。")
        app = self._one()
        if app is None or not self.api.active(app):
            check()
            self.api.activate()
        self.deadline = self.api.now()+5
        while True:
            check()
            app = self._one()
            if app is not None and self.api.active(app):
                self.app=app
                self.pid=self.api.pid(app)
                if type(self.pid) is not int or self.pid <= 0:
                    raise Unverified("无法确认系统文本编辑进程。")
                self.root=self.api.root(self.pid)
                break
            if self.api.now() >= self.deadline:
                raise Unsupported("系统文本编辑没有受支持的前台会话。")
            self.api.sleep(.045)
        self.deadline = self.api.now()+6
        self._active()
        prior = self._windows()
        action, picker = self._create_control(prior)
        self._active()
        now = self._windows()
        check()
        if (len(now) != len(prior) or any(not self._has(w,now) for w in prior) or
                (picker is not None and not self.api.same(picker, self._focused()))):
            raise Unverified("新建前窗口清单有变化，未触发操作。")
        self._dispatch_boundary(window=picker)
        self.api.press(action)  # once only, regardless of error or delay
        while True:
            check()
            self._active()
            now = self._windows()
            if any(not self._has(old,now) for old in prior if not self.api.same(old,picker)):
                raise Unverified("新建过程中原有窗口发生变化，未写入文稿。")
            extra = [w for w in now if not self._has(w,prior)]
            if len(extra) > 1:
                raise Unverified("出现多个新窗口，未选择任何窗口输入。")
            if len(extra) == 1 and self.api.same(extra[0],self._focused()):
                candidate = extra[0]
                area = self._scope(candidate,initial=True)
                if not self.api.settable(area):
                    raise Unverified("目标编辑区域不可写，未写入文稿。")
                self._fresh_empty_boundary(candidate,area)
                self.window, self.text_area = candidate, area
                self.deadline = None
                return
            self.api.sleep(.035)

    def locate(self):
        # Position is optional and does not grant a click/write.
        self.check()
        self.deadline = self.api.now()+1.5
        try:
            return self.api.point(self._current(initial=True))
        finally:
            self.deadline = None

    def _current(self, *, initial):
        if self.window is None or self.text_area is None:
            raise Unverified("没有已证明的新建文稿。")
        result = self._scope(self.window,initial=initial)
        if not self.api.same(result,self.text_area):
            raise Unverified("文稿的编辑区身份已经改变。")
        return result

    def write(self,text):
        if not _short_draft(text) or self.write_attempted:
            raise Unverified("文字不符合限制，或此适配器已提交一次写入。")
        self.check()
        self.deadline = self.api.now()+2.5
        try:
            area=self._current(initial=True)
            self._active()
            if not self.api.same(self.window,self._focused()) or not self.api.same(area,self._get(self.root,"AXFocusedUIElement")):
                raise Unverified("写入前文本编辑焦点发生变化。")
            if not self.api.settable(area):
                raise Unverified("文稿已不能安全写入。")
            self._fresh_empty_boundary(self.window,area)
            self.write_attempted = True
            self.api.write(area,text)
        finally:
            self.deadline = None

    def read(self):
        self.check()
        self.deadline = self.api.now()+2.5
        try:
            # Independent AX read after the single AXSetValue attempt. Never
            # consult the original draft, previous value or clipboard.
            area = self._current(initial=not self.write_attempted)
            if not self.write_attempted:
                self._fresh_empty_boundary(self.window,area)
                return ""  # verified zero length, not the user's actual text
            value = self._value(area)
            self._dispatch_boundary(window=self.window,area=area,require_unsaved=True)
            return value
        finally:
            self.deadline = None

    def close(self):
        # Release adapter references only. Never close/save/undo any document.
        self.app = self.root = self.window = self.text_area = self.pid = self.deadline = None
