"""Optional macOS 14 source-only QA; never an editor or an assistant launcher."""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from hashlib import sha256
import json
import os
import secrets
import sys
import threading
import time

from ..execution.editor_draft import canonical_text
from ..execution.workflow_browser import _DATA, _FIXTURES, _INSTALL, _READ


_SCHEME = "xukong-mac-qa"
_URL = _SCHEME + "://fixture/records"
_LIMIT = 2.5
_LABELS = {"atlas": ["目标", "测段号", "曝光"], "seeds": ["名称", "库位", "备用袋"]}


def fixture_bytes(dataset, nonce):
    name, digest, _ = _DATA[dataset]
    p = _FIXTURES / name
    if p.is_symlink() or not p.is_file() or p.stat().st_size > 8192:
        raise RuntimeError("canonical packaged QA fixture unavailable")
    raw = p.read_bytes()
    scratch = b'<section aria-labelledby="scratch">'
    if (sha256(raw).hexdigest() != digest or raw.count(b"</head>") != 1
            or raw.count(scratch) != 1):
        raise RuntimeError("canonical packaged QA fixture changed")
    # No writes to the file. Renderer receives exactly the pinned records
    # with an inert scratch section and a fresh, process-owned document nonce.
    return (raw.replace(scratch,b'<section inert aria-labelledby="scratch">',1)
            .replace(b"</head>",f'<meta name="xk-fixture-instance" content="{nonce}"></head>'.encode(),1))


def script(code, **args):
    return "(" + code + ")(" + json.dumps(args,ensure_ascii=True,separators=(",",":")) + ")"


@dataclass(frozen=True, slots=True)
class Surface:
    # Actual AppKit/WebKit snapshots, never built from the document or CLI.
    view: object = field(repr=False)
    view_window: object = field(repr=False)
    key_window: object = field(repr=False)
    running_app: object = field(repr=False)
    front_app: object = field(repr=False)
    url: str
    visible: bool
    active: bool


@dataclass(frozen=True, slots=True, eq=False)
class _Ticket:
    kind: str
    expires: float


class SourceLifetime:
    """One dedicated UI thread, one page, one pending observer callback.

    `same` is an actual AppKit/WebKit equality test for retained local objects,
    not PID/title/number or a caller-provided URL. Any loss is permanent.
    No result from this class is a SourceCheckpoint or grants a native effect.
    """
    def __init__(self, window, view, application, dataset, row, *, same, clock=time.monotonic):
        if type(dataset) is not str or dataset not in _DATA or type(row) is not str or row not in _DATA[dataset][2]:
            raise ValueError("fixed fixture and record required")
        self.window,self.view,self.application=window,view,application
        self.dataset,self.row=dataset,row
        self.nonce=secrets.token_hex(18)
        self.same,self.clock=same,clock
        self._owner=threading.get_ident()
        self.phase="expecting-navigation"
        self.navigation=self.pending=self.first=None

    def _on_owner(self):
        return threading.get_ident()==self._owner

    def lose(self):
        if self._on_owner():
            self.phase="lost"
            self.pending=None

    def _is(self,a,b):
        return a is not None and b is not None and self.same(a,b) is True

    def bind_navigation(self, navigation):
        if not self._on_owner():
            return False
        if self.navigation is not None or self.phase=="lost" or navigation is None:
            self.lose()
            return False
        self.navigation=navigation
        return True

    def allow_navigation(self,view,url,main):
        if not self._on_owner():
            return False
        if self.phase!="expecting-navigation" or not self._is(view,self.view) or url!=_URL or main is not True:
            self.lose()
            return False
        self.phase="awaiting-resource"
        return True

    def allow_resource(self,view,url,method):
        if not self._on_owner():
            return False
        if not self._is(view,self.view) or url!=_URL or method!="GET":
            return False  # e.g. deny a favicon, file or remote resource
        if self.phase!="awaiting-resource":
            self.lose()
            return False
        self.phase="awaiting-finish"
        return True

    def _surface(self,s, *, foreground=False):
        if (type(s) is not Surface or s.url!=_URL or not self._is(s.view,self.view)
                or not self._is(s.view_window,self.window) or not self._is(s.running_app,self.application)):
            return False
        return (not foreground or (s.visible is True and s.active is True
                and self._is(s.key_window,self.window) and self._is(s.front_app,self.application)))

    def _new(self,kind):
        self.pending = _Ticket(kind,self.clock()+_LIMIT)
        return self.pending

    def finish_navigation(self,navigation,surface):
        if not self._on_owner():
            return None
        if (self.phase!="awaiting-finish" or not self._is(self.navigation,navigation)
                or not self._surface(surface) or self.pending is not None):
            self.lose()
            return None
        self.phase="installing"
        return self._new("install")

    def _take(self,ticket,kind):
        if not self._on_owner() or ticket is None or self.pending is not ticket:
            return False
        self.pending=None
        if ticket.kind!=kind or not self.clock()<ticket.expires:
            self.lose()
            return False
        return True

    def expiry(self,ticket):
        if self._on_owner() and self.pending is ticket and not self.clock()<ticket.expires:
            self.lose()
            return True
        return False

    def installed(self,ticket,response,surface):
        if not self._take(ticket,"install"):
            return False
        if (self.phase!="installing" or response!="true" or not self._surface(surface)
                or not self.clock()<ticket.expires):
            self.lose()
            return False
        self.phase="ready"
        return True

    def begin_read(self,surface):
        if not self._on_owner() or self.phase!="ready" or self.pending is not None:
            return None
        if not self._surface(surface,foreground=True):
            self.lose()
            return None
        return self._new("read")

    def _body(self,value):
        if not isinstance(value,str) or not 1<=len(value)<=4096:
            return None
        try:
            row = json.loads(value)
        except ValueError:
            return None
        if (type(row) is not dict or set(row)!={"docNonce","docFocus","tags","vals"}
                or row["docNonce"]!=self.nonce or row["docFocus"] is not True
                or row["tags"]!=_LABELS[self.dataset]):
            return None
        vals=row["vals"]
        if (type(vals) is not list or len(vals)!=3
                or any(type(s) is not str or not s or len(s)>96 or "\r" in s or "\n" in s for s in vals)
                or vals[0]!=_DATA[self.dataset][2][self.row]):
            return None
        text="\n".join(f"{label}：{value}" for label,value in zip(_LABELS[self.dataset],vals))
        return text if canonical_text(text)==text else None

    def finish_read(self,ticket,response,surface):
        if not self._take(ticket,"read"):
            return None
        body=self._body(response)
        if (self.phase!="ready" or body is None or not self._surface(surface,foreground=True)
                or not self.clock()<ticket.expires or (self.first is not None and self.first!=body)):
            self.lose()
            return None
        self.first=body
        return {"dataset":self.dataset,"row":self.row,"record":body,"source":"owned-macos-wkwebview",
                "appkitKeyForegroundObserved":True,"effectAuthority":False}

    def install_script(self):
        return "JSON.stringify(" + script(_INSTALL,url=_URL,nonce=self.nonce) + ");"

    def record_script(self):
        read=script(_READ,url=_URL,nonce=self.nonce,kind=self.dataset,key=_DATA[self.dataset][2][self.row])
        # The actual committed document supplies its own nonce. The shared
        # observer separately checks the expected generation and DOM mutation.
        return ("JSON.stringify((()=>{const r=" + read
                + ";return r?{...r,docNonce:document.querySelector('meta[name=xk-fixture-instance]')?.content}:null;})());")


def run(dataset,row):
    if sys.platform!="darwin" or threading.current_thread() is not threading.main_thread() or os.geteuid()==0:
        raise RuntimeError("只读来源诊断需要获准的 macOS 14 普通用户图形主线程")
    import AppKit as A
    import Foundation as F
    import WebKit as W
    import objc
    if F.NSProcessInfo.processInfo().operatingSystemVersion().majorVersion!=14:
        raise RuntimeError("此候选只针对 macOS 14；其他系统不能替代 Sonoma 验收")
    if os.stat("/dev/console").st_uid!=os.getuid():
        raise RuntimeError("当前用户未拥有本机交互控制台")
    if type(dataset) is not str or dataset not in _DATA or type(row) is not str or row not in _DATA[dataset][2]:
        raise ValueError("只允许固定的合成记录")
    app=A.NSApplication.sharedApplication()
    if not app.setActivationPolicy_(A.NSApplicationActivationPolicyRegular):
        raise RuntimeError("无法创建普通的自有验收窗口")
    workspace=A.NSWorkspace.sharedWorkspace()
    running=A.NSRunningApplication.currentApplication()
    if running is None or int(running.processIdentifier())!=os.getpid():
        raise RuntimeError("没有可核对的本进程 AppKit 身份")

    class SourceButton(A.NSButton):
        def acceptsFirstResponder(self):
            # A read click should not move the DOM focus out of this view.
            return False

    def same(a,b):
        return a is not None and b is not None and (a is b or bool(a.isEqual_(b)))

    class SourceDelegate(F.NSObject, protocols=[objc.protocolNamed(n) for n in (
            "WKNavigationDelegate","WKURLSchemeHandler","WKUIDelegate","NSWindowDelegate")]):
        def webView_decidePolicyForNavigationAction_decisionHandler_(self,view,action,reply):
            if not same(view,web):
                reply(W.WKNavigationActionPolicyCancel)
                lose()
                return
            frame=action.targetFrame()
            url=action.request().URL()
            ok=flow.allow_navigation(view,str(url.absoluteString()) if url else "",
                                     bool(frame is not None and frame.isMainFrame()))
            reply(W.WKNavigationActionPolicyAllow if ok else W.WKNavigationActionPolicyCancel)
            if not ok:update_lost()

        def webView_startURLSchemeTask_(self,view,task):
            if not same(view,web):
                task.didFailWithError_(F.NSError.errorWithDomain_code_userInfo_("XukongSourceQA",2,None))
                lose()
                return
            request=task.request()
            url=request.URL() if request is not None else None
            if not flow.allow_resource(view,str(url.absoluteString()) if url else "",
                                       str(request.HTTPMethod()) if request is not None else ""):
                task.didFailWithError_(F.NSError.errorWithDomain_code_userInfo_("XukongSourceQA",1,None))
                update_lost()
                return
            resource[0]=task
            response=F.NSHTTPURLResponse.alloc().initWithURL_statusCode_HTTPVersion_headerFields_(url,200,"HTTP/1.1",{
                "Content-Type":"text/html; charset=utf-8","Cache-Control":"no-store",
                "Content-Security-Policy":"default-src 'none'; style-src 'unsafe-inline'; "
                    "base-uri 'none'; form-action 'none'; connect-src 'none'; frame-src 'none'",
                "Referrer-Policy":"no-referrer"})
            task.didReceiveResponse_(response)
            if resource[0] is not task:return
            task.didReceiveData_(F.NSData.dataWithBytes_length_(asset,len(asset)))
            if resource[0] is not task:return
            task.didFinish()
            resource[0]=None

        def webView_stopURLSchemeTask_(self,view,task):
            if same(task,resource[0]):
                resource[0]=None
                lose()

        def webView_didFinishNavigation_(self,view,navigation):
            ticket=flow.finish_navigation(navigation,surface(view))
            if ticket is None:
                update_lost()
                return
            def installed(value,error):
                if flow.installed(ticket,value if error is None else None,surface(view)):
                    read_button.setEnabled_(True)
                    display.setStringValue_("点击资料区域保持焦点，然后读取。")
                else:
                    update_lost()
            evaluate(view,flow.install_script(),ticket,installed)

        def webView_didFailNavigation_withError_(self,view,navigation,error):
            lose()

        def webView_didFailProvisionalNavigation_withError_(self,view,navigation,error):
            lose()

        def webViewWebContentProcessDidTerminate_(self,view):
            lose()

        def webView_createWebViewWithConfiguration_forNavigationAction_windowFeatures_(self, *_):
            lose()
            return None

        def windowDidResignKey_(self,note):
            lose()

        def windowDidMiniaturize_(self,note):
            lose()

        def windowWillClose_(self,note):
            runtime["closed"]=True
            lose(show=False)
            app.stop_(None)

        @objc.signature(b"v@:@")
        def disqualified_(self,note):
            lose()

        @objc.IBAction
        def readRecord_(self,_sender):
            ticket=flow.begin_read(surface(web))
            if ticket is None:
                update_lost()
                return
            read_button.setEnabled_(False)
            def observed(value,error):
                receipt=flow.finish_read(ticket,value if error is None else None,surface(web))
                if receipt is None:
                    update_lost()
                    return
                read_button.setEnabled_(True)
                display.setStringValue_(receipt["record"])
                print(json.dumps(receipt,ensure_ascii=True),flush=True)
            evaluate(web,flow.record_script(),ticket,observed)

    delegate=SourceDelegate.alloc().init()
    cfg=W.WKWebViewConfiguration.alloc().init()
    cfg.setWebsiteDataStore_(W.WKWebsiteDataStore.nonPersistentDataStore())
    cfg.defaultWebpagePreferences().setAllowsContentJavaScript_(False)
    cfg.setURLSchemeHandler_forURLScheme_(delegate,_SCHEME)
    content=A.NSMakeRect(0,0,800,640)
    window=A.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(content,
        A.NSWindowStyleMaskTitled|A.NSWindowStyleMaskClosable|A.NSWindowStyleMaskMiniaturizable,
        A.NSBackingStoreBuffered,False)
    window.setReleasedWhenClosed_(False)
    window.setTitle_("虚空叩问 · macOS 合成资料只读诊断")
    window.setDelegate_(delegate)
    root=A.NSView.alloc().initWithFrame_(content)
    window.setContentView_(root)
    web=W.WKWebView.alloc().initWithFrame_configuration_(A.NSMakeRect(0,0,800,510),cfg)
    web.setNavigationDelegate_(delegate)
    web.setUIDelegate_(delegate)
    root.addSubview_(web)
    flow=SourceLifetime(window,web,running,dataset,row,same=same)
    asset=fixture_bytes(dataset,flow.nonce)
    resource=[None]
    runtime={"closed":False}
    read_button=SourceButton.buttonWithTitle_target_action_("读取同窗合成记录",delegate,"readRecord:")
    read_button.setFrame_(A.NSMakeRect(12,600,225,30))
    read_button.setEnabled_(False)
    root.addSubview_(read_button)
    display=A.NSTextField.wrappingLabelWithString_("只读取本专用窗口。不会控制任何应用。")
    display.setFrame_(A.NSMakeRect(12,518,775,76))
    root.addSubview_(display)

    def surface(view):
        if flow.phase=="lost" or not same(web,view):
            return None  # never inspect a foreign or invalidated view
        try:
            url=view.URL()
            return Surface(view,view.window(),app.keyWindow(),A.NSRunningApplication.currentApplication(),
                           workspace.frontmostApplication(),str(url.absoluteString()) if url else "",
                           bool(window.isVisible() and not window.isMiniaturized()),bool(app.isActive()))
        except (RuntimeError,AttributeError):
            return None

    def update_lost():
        if flow.phase=="lost" and not runtime["closed"]:
            read_button.setEnabled_(False)
            display.setStringValue_("来源窗口已失效；不会继续读取。请重新启动专用诊断。")

    def lose(*,show=True):
        flow.lose()
        if show:update_lost()

    world=W.WKContentWorld.defaultClientWorld()
    def evaluate(view,code,ticket,done):
        def expired(_):
            if flow.expiry(ticket):update_lost()
        F.NSTimer.scheduledTimerWithTimeInterval_repeats_block_(_LIMIT,False,expired)
        view.evaluateJavaScript_inFrame_inContentWorld_completionHandler_(code,None,world,done)

    nc=F.NSNotificationCenter.defaultCenter()
    wnc=workspace.notificationCenter()
    nc.addObserver_selector_name_object_(delegate,"disqualified:",A.NSApplicationDidResignActiveNotification,app)
    session_observer=wnc.addObserverForName_object_queue_usingBlock_(A.NSWorkspaceSessionDidResignActiveNotification,
        workspace,F.NSOperationQueue.mainQueue(),lambda _note:lose())
    try:
        window.center()
        window.orderFront_(None)  # do not force this app or window active
        url=F.NSURL.URLWithString_(_URL)
        if not flow.bind_navigation(web.loadRequest_(F.NSURLRequest.requestWithURL_(url))):
            update_lost()
        app.run()
    finally:
        runtime["closed"]=True
        flow.lose()
        nc.removeObserver_(delegate)
        wnc.removeObserver_(session_observer)
        web.setNavigationDelegate_(None)
        web.setUIDelegate_(None)
        web.stopLoading()
        window.setDelegate_(None)
        window.orderOut_(None)
    return 0


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--confirm-source-only", action="store_true",required=True)
    p.add_argument("--dataset",choices=tuple(_DATA),required=True)
    p.add_argument("--row")
    args=p.parse_args(argv)
    row=args.row if args.row is not None else next(iter(_DATA[args.dataset][2]))
    if row not in _DATA[args.dataset][2]:
        p.error("只允许选定的合成记录")
    try:
        return run(args.dataset,row)
    except (RuntimeError,ImportError,OSError,AttributeError,ValueError) as exc:
        print("Mac 来源诊断未运行："+str(exc),file=sys.stderr)
        return 3


if __name__=="__main__":
    raise SystemExit(main())
