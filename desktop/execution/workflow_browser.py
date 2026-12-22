"""Read-only, first-party QA records in an owned Chromium page.

This is a developer observer, not general browser control. It cannot attach to
an existing browser/profile or navigate to a caller-supplied URL. The two
packaged static assets are synthetic inputs, not the evaluator's oracle.
Headless DOM proof never claims native foreground or authorizes any action.
"""
from __future__ import annotations

from contextlib import ExitStack
from dataclasses import dataclass,field
import hashlib
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory
import threading
from typing import Callable
from weakref import WeakSet

from .editor_draft import canonical_text
from .workflow import BrowserReading,BrowserScope

_PATH="/qa/records"
_HEADER="x-xukong-fixture-lease"
_FIXTURES=Path(__file__).resolve().parents[1] / "smoke" / "workflow-fixtures"
_DATA={
    "atlas":("atlas-session.html","01bc2ffe6b3d505a71c132b9cd3b0999b3e2deb6889065b8a9864829a18be9de",
             {"atlas-lake":"镜湖","atlas-bridge":"星桥"}),
    "seeds":("seed-room.html","f07a33e719578c45c7d62a89ccc88f95f1265358a094a20ada5ca6b38f6f7484",
             {"seeds-salt":"海盐盒","seeds-moss":"青苔盒"}),
}
# Function and arguments are authored here; no page selectors or script strings
# from a request. Page code is disabled by its CSP. We only observe exact visible
# text in the one supported record container and never query inputs/forms.
_INSTALL=r"""
({url,nonce}) => {
  if (window.top !== window || location.href !== url || document.readyState !== 'complete') return false;
  const meta = document.querySelectorAll('head > meta[name=xk-fixture-instance]');
  if (meta.length !== 1 || meta[0].content !== nonce || Object.hasOwn(window,'__xkOwnRecordGuard')) return false;
  let mutated = false;
  const watch = new MutationObserver(() => { mutated = true; });
  watch.observe(document, {subtree:true, childList:true, attributes:true, characterData:true});
  Object.defineProperty(window,'__xkOwnRecordGuard',{value:() => {
    if(watch.takeRecords().length) mutated=true;
    return mutated ? 'changed' : 'clean';
  }});
  return true;
}"""
_READ=r"""
({url,nonce,kind,key}) => {
  if (window.top !== window || location.href !== url || document.readyState !== 'complete' ||
      document.visibilityState !== 'visible' || typeof window.__xkOwnRecordGuard !== 'function') return null;
  if (window.__xkOwnRecordGuard() !== 'clean') return {revoked:true};
  const meta=document.querySelectorAll('head > meta[name=xk-fixture-instance]');
  if (meta.length !== 1 || meta[0].content !== nonce) return null;
  const roots=document.querySelectorAll('body > main');
  if (roots.length !== 1 || document.querySelectorAll('main').length !== 1) return null;
  const main=roots[0];
  function visible(el) {
    if (!el || !el.getClientRects().length || typeof el.innerText !== 'string') return false;
    for(let n=el; n && n.nodeType===1; n=n.parentElement) {
      const s=getComputedStyle(n);
      if(n.hidden || n.getAttribute('aria-hidden')==='true' || s.display==='none' ||
         s.visibility!=='visible' || Number(s.opacity)===0) return false;
    }
    return true;
  }
  function cell(el) {
    if (!visible(el) || el.childElementCount !== 0 || el.innerText !== el.textContent ||
        !el.innerText || el.innerText.length>96 || /[\r\n]/.test(el.innerText)) return null;
    return el.innerText;
  }
  const seq=(a,b) => a.length===b.length && a.every((v,i)=>v===b[i]);
  let tags, vals;
  if (kind==='atlas') {
    const tables = main.querySelectorAll(':scope > table');
    if (tables.length!==1 || document.querySelectorAll('table').length!==1) return null;
    const heads=tables[0].querySelectorAll(':scope > thead > tr');
    const bodies=tables[0].querySelectorAll(':scope > tbody');
    if (heads.length!==1 || bodies.length!==1) return null;
    const hs=[...heads[0].children];
    if(hs.some(x=>x.tagName!=='TH' || x.getAttribute('scope')!=='col')) return null;
    tags=hs.map(cell);
    if(!seq(tags,['目标','测段号','曝光'])) return null;
    const rows=[...bodies[0].children];
    if(rows.length!==2 || rows.some(x=>x.tagName!=='TR')) return null;
    // Count all occurrences first, including hidden duplicates from this container.
    const matched=rows.filter(r=>r.firstElementChild?.textContent===key);
    if(matched.length!==1) return null;
    const c=[...matched[0].children];
    if(!seq(c.map(x=>x.tagName),['TH','TD','TD']) || c[0].getAttribute('scope')!=='row') return null;
    vals=c.map(cell);
  } else if (kind==='seeds') {
    const groups=main.querySelectorAll(':scope > div[aria-label="虚构库位卡片"]');
    if(groups.length!==1) return null;
    const rows=[...groups[0].children];
    if(rows.length!==2 || document.querySelectorAll('article').length!==2 || rows.some(r=>r.tagName!=='ARTICLE')) return null;
    const matched=rows.filter(r=>r.firstElementChild?.textContent===key);
    if(matched.length!==1) return null;
    const c=[...matched[0].children];
    if(!seq(c.map(x=>x.tagName),['H2','DL'])) return null;
    const d=[...c[1].children];
    if(!seq(d.map(x=>x.tagName),['DT','DD','DT','DD'])) return null;
    tags=['名称',cell(d[0]),cell(d[2])];
    if(!seq(tags,['名称','库位','备用袋'])) return null;
    vals=[cell(c[0]),cell(d[1]),cell(d[3])];
  } else return null;
  if(!vals.every(x=>typeof x==='string') || vals[0]!==key) return null;
  if (window.__xkOwnRecordGuard() !== 'clean') return {revoked:true};
  return {tags, vals, docFocus: document.hasFocus()};
}"""


@dataclass(frozen=True,slots=True)
class DomProof:
    row: str
    revision: str = field(repr=False)
    body: str = field(repr=False)
    document_focus: bool


class ObserverUnavailable(RuntimeError):
    pass


class _FixtureServer(ThreadingHTTPServer):
    daemon_threads=True


class _FixtureRequest(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass
    def do_GET(self):
        h=self.server
        valid=(self.path==_PATH and self.headers.get("Host")==f"127.0.0.1:{h.server_port}"
               and secrets.compare_digest(self.headers.get(_HEADER,"").encode(),h.key.encode())
               and self.headers.get("Sec-Fetch-Dest")=="document"
               and self.headers.get("Sec-Fetch-Mode")=="navigate")
        with h.counter_lock:
            if not valid or h.served:
                h.denied+=1
                allowed=False
            else:
                h.served+=1
                allowed=True
        if not allowed:
            self.send_response(404)
            self.send_header("Content-Length","0")
            self.send_header("Cache-Control","no-store")
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type","text/html; charset=utf-8")
        self.send_header("Content-Length",str(len(h.packet)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; "
                         "form-action 'none'; frame-ancestors 'none'; connect-src 'none'")
        self.send_header("Permissions-Policy","camera=(), microphone=(), geolocation=(), display-capture=()")
        self.end_headers()
        self.wfile.write(h.packet)


class OwnedFixtureBrowser:
    """Only creates a fresh browser of its own and serves a fixed synthetic document.

    Construct/read/close on one Playwright owner thread. Native use additionally
    needs a trusted synchronous foreground callback with proper OS identity; a
    CDP target id or documentFocus alone is not that proof. No such callback is
    supplied by this module. For the Linux harness call read_dom only.
    """
    def __init__(self,dataset: str,*,chromium: Path,headless: bool=True,
                 native_foreground: Callable[[BrowserScope],bool] | None=None):
        if type(dataset) is not str or dataset not in _DATA or type(headless) is not bool:
            raise ValueError("unknown fixed QA dataset or mode")
        if (not isinstance(chromium,Path) or not chromium.is_absolute() or not chromium.is_file()):
            raise ValueError("trusted absolute Chromium executable is required")
        self._thread=threading.get_ident()
        self._headless=headless
        self._foreground=native_foreground
        self._dataset=dataset
        self._bad=self._closed=False
        self._page=None
        self._context=None
        self._navigations=0
        self._leased=False
        self._observed={}
        self._loss_listeners=WeakSet()
        self._nonce=secrets.token_hex(18)
        self._stack=ExitStack()
        name,digest,self._keys=_DATA[dataset]
        p=_FIXTURES/name
        try:
            if p.is_symlink() or not p.is_file() or p.stat().st_size>8192:
                raise ObserverUnavailable("pinned QA asset not available")
            raw=p.read_bytes()
            if hashlib.sha256(raw).hexdigest()!=digest or raw.count(b"</head>")!=1:
                raise ObserverUnavailable("pinned QA asset changed")
            packet=raw.replace(b"</head>",f'<meta name="xk-fixture-instance" content="{self._nonce}"></head>'.encode(),1)
            self._srv=_FixtureServer(("127.0.0.1",0),_FixtureRequest)
            self._stack.callback(self._srv.server_close)
            self._srv.key=secrets.token_urlsafe(32)
            self._srv.packet=packet
            self._srv.served=self._srv.denied=0
            self._srv.counter_lock=threading.Lock()
            self.scope=BrowserScope(self._srv.server_port,"qa-"+self._nonce)
            th=threading.Thread(target=self._srv.serve_forever,kwargs={"poll_interval":.05},daemon=True)
            th.start()
            self._stack.callback(self._srv.shutdown)
            self._launch(chromium)
        except Exception:
            self._stack.close()
            raise ObserverUnavailable("owned QA browser could not open its verified fixture") from None

    def _assert_owner(self):
        if threading.get_ident()!=self._thread:
            raise ObserverUnavailable("browser operations require its owner thread")

    def _launch(self, chromium):
        from playwright.sync_api import sync_playwright
        tmp=self._stack.enter_context(TemporaryDirectory(prefix="xukong-owned-qa-"))
        pw=self._stack.enter_context(sync_playwright())
        self._context=pw.chromium.launch_persistent_context(
            tmp,executable_path=str(chromium),chromium_sandbox=True,
            headless=self._headless,accept_downloads=False,service_workers="block",permissions=[],
            args=["--disable-background-networking","--disable-extensions","--disable-component-update",
                  "--disable-sync","--no-proxy-server"],timeout=8000)
        self._stack.callback(self._context.close)
        if len(self._context.pages)>1:
            raise ObserverUnavailable("fresh browser provided unexpected pages")
        self._page=self._context.pages[0] if self._context.pages else self._context.new_page()
        if self._page.url!="about:blank":
            raise ObserverUnavailable("fresh browser did not produce a blank owned page")
        self._context.on("page",lambda new: self._revoke() if new is not self._page else None)
        self._page.on("close",lambda *_:self._revoke())
        self._page.on("crash",lambda *_:self._revoke())
        self._page.on("framenavigated",self._on_navigation)
        self._context.route("**/*",self._route)
        reply=self._page.goto(self.scope.url,wait_until="load",timeout=5000)
        if (reply is None or not reply.ok or self._navigations!=1 or self._bad
                or self._page.url!=self.scope.url
                or self._page.evaluate(_INSTALL,{"url":self.scope.url,"nonce":self._nonce}) is not True):
            raise ObserverUnavailable("owned QA browser did not bind its one allowed document")

    def _watch_loss(self, listener):
        """Deny-only notification on this exact document; never keeps clients alive."""
        self._assert_owner()
        if self._bad or self._closed:
            return False
        self._loss_listeners.add(listener)
        return True

    def _revoke(self):
        self._bad=True
        self._observed.clear()
        listeners=tuple(self._loss_listeners)
        self._loss_listeners.clear()
        for listener in listeners:
            try:
                listener()
            except Exception:
                # Local DOM ownership is already irrevocably invalid even if an
                # optional counter cannot be reached. Its final witness fails.
                pass

    def _on_navigation(self,frame):
        self._navigations+=1
        if self._navigations!=1 or frame is not self._page.main_frame or frame.url!=self.scope.url:
            self._revoke()

    def _route(self,route):
        req=route.request
        navigation=req.is_navigation_request()
        try:
            owner=req.frame is self._page.main_frame
        except Exception:
            owner=False
        valid=(not self._bad and not self._leased and owner and navigation and req.url==self.scope.url
               and req.method=="GET" and req.resource_type=="document" and req.redirected_from is None)
        if valid:
            self._leased=True
            route.continue_(headers={**req.headers,_HEADER:self._srv.key})
        else:
            if navigation: self._revoke()
            route.abort("blockedbyclient")

    def _current(self,scope,row):
        return (not self._closed and not self._bad and type(scope) is BrowserScope and scope==self.scope
                and type(row) is str and row in self._keys and self._page is not None
                and not self._page.is_closed() and self._page.url==self.scope.url and self._navigations==1
                and self._context.pages==[self._page] and len(self._page.frames)==1)

    def read_dom(self,scope,row):
        """Read real visible text in the one owned document; no foreground attestation."""
        self._assert_owner()
        try:
            if not self._current(scope,row): return None
            a=self._page.evaluate(_READ,{"url":scope.url,"nonce":self._nonce,
                                       "kind":self._dataset,"key":self._keys[row]})
            if not self._current(scope,row) or type(a) is not dict or a.get("revoked") is True:
                self._revoke()
                return None
            labels,values=a.get("tags"),a.get("vals")
            if (type(labels) is not list or type(values) is not list or len(labels)!=3 or len(values)!=3
                    or any(type(s) is not str or not s or len(s)>96 for s in labels+values)
                    or type(a.get("docFocus")) is not bool):
                self._revoke()
                return None
            text="\n".join(f"{k}：{v}" for k,v in zip(labels,values))
            if canonical_text(text)!=text:
                self._revoke()
                return None
            digest=hashlib.sha256(text.encode()).hexdigest()
            previous=self._observed.setdefault(row,digest)
            if previous!=digest:
                self._revoke()
                return None
            # The document nonce is unique even when the datasets/DOM text compare equal.
            return DomProof(row,"rev-"+self._nonce+"-"+digest[:20],text,a["docFocus"])
        except Exception:
            self._revoke()
            return None

    def read(self,scope,row):
        """Potential Workflow adapter only with externally witnessed native foreground."""
        self._assert_owner()
        if self._headless or self._foreground is None: return None
        try:
            if not self._current(scope,row) or self._foreground(scope) is not True:
                self._revoke()
                return None
            p=self.read_dom(scope,row)
            if p is None or not p.document_focus or self._foreground(scope) is not True:
                self._revoke()
                return None
            return BrowserReading(scope.window,scope.url,row,p.revision,p.body,True,True)
        except Exception:
            self._revoke()
            return None

    def close(self):
        self._assert_owner()
        if not self._closed:
            self._closed=True
            self._revoke()
            self._stack.close()

    def __enter__(self): return self
    def __exit__(self,*args): self.close()

