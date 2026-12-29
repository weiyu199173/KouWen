"""Passive product pet for the dedicated two-owned-window QA; no sockets."""
from __future__ import annotations

import json
from pathlib import Path

_SCHEME = b"xk-qa-pet"
_ORIGIN = b"xk-qa-pet://observer"
_HOME = _ORIGIN + b"/"
_STATE = _ORIGIN + b"/candidate"
_WEB = Path(__file__).resolve().parents[1] / "pet" / "web"
_ASSETS = {
    _HOME: ("index.html", b"text/html"),
    **{_ORIGIN + b"/" + name.encode(): (name, b"text/javascript") for name in
       ("pet.js", "task-review.js", "bridge.js", "black-hole.js", "layered-orb.js", "horizon.js", "orb-motion-contract.mjs", "task-briefing.js")},
    **{_ORIGIN + b"/" + name.encode(): (name, b"text/css") for name in
       ("pet.css", "visual-refresh.css", "pearl-components.css", "window-glass.css", "pet-interaction.css")},
    **{_ORIGIN + b"/" + name.encode(): (name, b"image/webp") for name in
       (*(f"face-{i}.webp" for i in range(9)), *(f"disk-{i}.webp" for i in range(9)), "wave-10.webp")},
}
_IDS = frozenset(("QA-ATLAS-01", "QA-ATLAS-02", "QA-SEEDS-01", "QA-SEEDS-02"))
_MAX_SAFE = (1 << 53) - 1


def _positive(value, bound=_MAX_SAFE):
    return type(value) is int and 0 < value <= bound


def project(state):
    """Never serialize the Host snapshot or pass through fields from source HTML."""
    empty = {"scope": None, "candidate": None}
    if type(state) is not dict or not _positive(state.get("orderPreviewScope")):
        return empty
    scope = state["orderPreviewScope"]
    candidate = state.get("orderPreview")
    if candidate is None:
        return {"scope": scope, "candidate": None}
    if (type(candidate) is not dict or candidate.get("source") != "owned_qt_fixture"
            or candidate.get("reason") != "confirmed_owned_read"):
        return empty
    cid, rev, remaining = (candidate.get(k) for k in ("candidateId", "revision", "remainingMs"))
    if type(cid) is not str or cid not in _IDS or not _positive(rev) or not _positive(remaining, 1200):
        return empty
    return {"scope": scope, "candidate": {"id": cid, "revision": rev, "remainingMs": remaining}}


def permits(url, method):
    return method == b"GET" and (url == _STATE or url in _ASSETS)


def respond(url, method, sample, *, web=_WEB):
    """There is no dispatcher, command route or path derived from a request."""
    if not permits(url, method):
        return None
    if url == _STATE:
        try:
            value = project(sample())
        except Exception:
            value = project(None)
        return b"application/json", json.dumps(value, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    name, mime = _ASSETS[url]
    file = web / name
    if file.is_symlink() or not file.is_file():
        return None
    return mime, file.read_bytes()


def register(E):
    scheme = E.QWebEngineUrlScheme(_SCHEME)
    scheme.setSyntax(E.QWebEngineUrlScheme.Syntax.Host)
    # One isolated local origin. No CORS, local file access, early code injection,
    # content-policy overrides or service workers; only this profile has a handler.
    scheme.setFlags(E.QWebEngineUrlScheme.Flag.FetchApiAllowed)
    E.QWebEngineUrlScheme.registerScheme(scheme)


def open_observer(qt, sample):
    """Create one nonactivating view in the existing QA QApplication."""
    C, _, E, V = qt
    flags = C.Qt.WindowType
    view = V.QWebEngineView()
    view.setWindowFlags(flags.Tool | flags.WindowDoesNotAcceptFocus | flags.WindowTransparentForInput)
    view.setAttribute(C.Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
    view.setAttribute(C.Qt.WidgetAttribute.WA_QuitOnClose, False)
    view.setWindowTitle("虚空叩问 · 桌宠 QA 只读观察")
    view.setContextMenuPolicy(C.Qt.ContextMenuPolicy.NoContextMenu)
    view.setFocusPolicy(C.Qt.FocusPolicy.NoFocus)
    view.resize(390, 490)

    class Intercept(E.QWebEngineUrlRequestInterceptor):
        def interceptRequest(self, request):
            if not permits(bytes(request.requestUrl().toEncoded()), bytes(request.requestMethod())):
                request.block(True)

    class StaticAndState(E.QWebEngineUrlSchemeHandler):
        def requestStarted(self, job):
            try:
                reply = respond(bytes(job.requestUrl().toEncoded()), bytes(job.requestMethod()), sample)
            except OSError:
                reply = None
            if reply is None:
                job.fail(E.QWebEngineUrlRequestJob.Error.RequestDenied)
                return
            mime, data = reply
            buffer = C.QBuffer(job)
            buffer.setData(data)
            if buffer.open(C.QIODevice.OpenModeFlag.ReadOnly):
                job.reply(mime, buffer)
            else:
                job.fail(E.QWebEngineUrlRequestJob.Error.RequestFailed)

    class Page(E.QWebEnginePage):
        def acceptNavigationRequest(self, url, _kind, main):
            return main is True and bytes(url.toEncoded()) == _HOME

    # Keep the off-the-record profile alive until after its page/view teardown.
    profile = E.QWebEngineProfile()
    if not profile.isOffTheRecord():
        raise RuntimeError("isolated memory-only pet observer profile unavailable")
    profile.setHttpCacheType(E.QWebEngineProfile.HttpCacheType.NoCache)
    profile.setPersistentCookiesPolicy(E.QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies)
    profile.setSpellCheckEnabled(False)
    interceptor, handler = Intercept(profile), StaticAndState(profile)
    profile.setUrlRequestInterceptor(interceptor)
    profile.installUrlSchemeHandler(_SCHEME, handler)
    profile.downloadRequested.connect(lambda item: item.cancel())
    page = Page(profile, view)
    page.permissionRequested.connect(lambda perm: perm.deny())
    page.fullScreenRequested.connect(lambda request: request.reject())
    attr = E.QWebEngineSettings.WebAttribute
    for key in ("JavascriptCanOpenWindows", "JavascriptCanAccessClipboard", "JavascriptCanPaste",
                "LocalContentCanAccessFileUrls", "LocalContentCanAccessRemoteUrls", "DnsPrefetchEnabled",
                "PluginsEnabled", "HyperlinkAuditingEnabled", "FullScreenSupportEnabled", "ScreenCaptureEnabled",
                "FocusOnNavigationEnabled"):
        page.settings().setAttribute(getattr(attr, key), False)
    view.setPage(page)
    view.setUrl(C.QUrl(_HOME.decode("ascii")))
    view.show()
    return view, profile, interceptor, handler


def close_observer(qt, observer):
    """Detach the view while the profile, handler and Host sample still live."""
    C = qt[0]
    view, profile = observer[:2]
    deferred = C.QEvent.Type.DeferredDelete.value
    try:
        view.close()
        view.deleteLater()
    except RuntimeError:
        pass  # Qt may already have destroyed the view during an abort.
    C.QCoreApplication.sendPostedEvents(None, deferred)
    profile.deleteLater()
    C.QCoreApplication.sendPostedEvents(None, deferred)
