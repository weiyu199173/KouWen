"""One private, explicitly authorized synthetic official DSH Web UI carrier.

No new UI content or Agent, no browser/child CLI, credentials or user data in
returned facts. A trusted parent must keep the same actual owned QA Web process
and validated task receipt current. This viewer neither starts nor stops that
Host. It is not a production permission boundary or a visible-session receipt.
"""
from dataclasses import dataclass
import re
import socket
import sys
import time
from threading import current_thread, main_thread
from urllib.parse import urlsplit


_ORIGIN = re.compile(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})\Z")
_TOKEN = re.compile(r"[A-Za-z0-9_-]{43}\Z")


def _port(origin):
    match = _ORIGIN.fullmatch(origin) if type(origin) is str else None
    return int(match[1]) if match and int(match[1]) <= 65535 else None


def valid_login_url(origin, login_url):
    """Only the actual official startup URL shape; no aliases or redirects."""
    if _port(origin) is None or type(login_url) is not str:
        return False
    prefix = origin + "/?token="
    return login_url.startswith(prefix) and _TOKEN.fullmatch(login_url[len(prefix):]) is not None


def _same_origin_resource(origin, uri):
    if (type(uri) is not str or _port(origin) is None
            or any(ord(char) < 0x20 or ord(char) == 0x7f for char in uri)):
        return False
    try:
        parsed = urlsplit(uri)
        return parsed.scheme == "http" and parsed.netloc == origin[len("http://"):] and uri.startswith(origin + "/")
    except (TypeError, ValueError):
        return False


class _PageGate:
    """One login, then only exact clean top-level root. Pure, no GTK/network."""
    def __init__(self, origin, login_url):
        if not valid_login_url(origin, login_url):
            raise ValueError("Invalid official QA login")
        self.root = origin + "/"
        self._login = login_url
        self._started = False
        self._ok = False

    def navigation(self, uri):
        if type(uri) is not str:
            return False
        if not self._started and self._login is not None and uri == self._login:
            self._started = True
            return True
        if self._started and uri == self.root:
            self._ok = False
            return True
        return False

    def response(self, uri, status, mime):
        """Only 303 for the authentication exchange, 200 HTML for the clean root."""
        if self._started and self._login is not None and uri == self._login:
            return type(status) is int and status == 303
        self._ok = (self._started and uri == self.root and type(status) is int
                    and status == 200 and type(mime) is str and mime.lower() == "text/html")
        if self._ok:
            self._login = None
        return self._ok

    def finished(self, uri):
        return self._ok and uri == self.root

    def forget(self):
        self._login = None
        self._ok = False


@dataclass(frozen=True, slots=True)
class VisibleWorkbenchResult:
    window_opened: bool
    clean_index_loaded: bool
    window_closed: bool
    proxy_configured: bool
    reason: str


def show_official_workbench(login_url, origin, *, current, timeout_seconds=120,
                            fixture_only=False):
    """Run the actual official HTML in an ordinary opaque GTK main-thread window.

    The local caller owns the completed synthetic Host scope and true official
    startup credential in memory. The current() callback must be non-blocking,
    have no device/network side effects, and return literal True only while
    that same completed task/runtime remains authorized. No fallback browser.
    """
    def live():
        try:
            return callable(current) and current() is True
        except Exception:
            return False

    if (fixture_only is not True or type(timeout_seconds) is not int
            or not 1 <= timeout_seconds <= 180 or not valid_login_url(origin, login_url)
            or sys.platform != "linux" or current_thread() is not main_thread()):
        return VisibleWorkbenchResult(False, False, False, False, "setup_failed")
    if not live():
        return VisibleWorkbenchResult(False, False, False, False, "retired")
    # Absolute inspection lifetime begins before Gtk setup, not after loading.
    deadline = time.monotonic() + timeout_seconds
    gate = _PageGate(origin, login_url)
    window = view = loop = proxy_socket = timer = None
    opened = loaded = closed = proxy = False
    reason = None
    finishing = False

    def finish(why):
        nonlocal reason, finishing
        if reason is None:
            reason = why
        if finishing:
            return
        finishing = True
        if view is not None:
            try:
                view.stop_loading()
            except Exception:
                reason = "cleanup_unknown"
        if window is not None and not closed:
            try:
                window.destroy()
            except Exception:
                reason = "cleanup_unknown"
        if loop is not None and loop.is_running():
            loop.quit()

    def current_or_close():
        if finishing:
            return False
        if time.monotonic() >= deadline:
            finish("expired")
            return False
        if not live():
            finish("retired")
            return False
        return True

    try:
        # Imported only on the explicitly approved real native preview path.
        import gi
        gi.require_version("Gtk", "3.0")
        gi.require_version("Gdk", "3.0")
        gi.require_version("WebKit2", "4.1")
        from gi.repository import Gdk, GLib, Gtk, WebKit2 as Web

        init = Gtk.init_check(None)
        if not (init[0] if isinstance(init, tuple) else init):
            raise RuntimeError("Native viewer unavailable")
        if not current_or_close():
            raise RuntimeError("Native viewer retired")
        loop = GLib.MainLoop()
        context = Web.WebContext.new_ephemeral()
        manager = context.get_website_data_manager()
        if not manager.is_ephemeral():
            raise RuntimeError("Ephemeral data manager unavailable")
        # Official WebKitGTK custom proxy policy supports an EXACT IP:port
        # exception. Reserve a private local TCP port without listening: every
        # other proxied URI gets connection refusal, not a forwarder. This is
        # WebKit policy, not an OS network sandbox or an observed egress proof.
        proxy_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        proxy_socket.bind(("127.0.0.1", 0))
        reject_port = proxy_socket.getsockname()[1]
        settings = Web.NetworkProxySettings.new(
            f"http://127.0.0.1:{reject_port}", [f"127.0.0.1:{_port(origin)}"])
        manager.set_network_proxy_settings(Web.NetworkProxyMode.CUSTOM, settings)
        proxy = True

        view = Web.WebView(web_context=context)
        browser = view.get_settings()
        browser.set_enable_developer_extras(False)
        browser.set_javascript_can_open_windows_automatically(False)
        for prop in ("enable-media-stream", "enable-webrtc", "enable-media",
                     "enable-page-cache", "enable-dns-prefetching",
                     "allow-file-access-from-file-urls", "allow-universal-access-from-file-urls",
                     "javascript-can-access-clipboard"):
            if browser.find_property(prop):
                browser.set_property(prop, False)

        window = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
        window.set_title("叩问 · 官方 DSH 工作台（本机合成验证）")
        window.set_default_size(1000, 720)
        white = Gdk.RGBA()
        if not white.parse("#ffffff"):
            raise RuntimeError("Opaque background unavailable")
        view.set_background_color(white)
        window.add(view)

        def mapped(*_):
            nonlocal opened
            opened = bool(window.get_mapped() and view.get_mapped()) or opened
            return False

        def destroyed(*_):
            nonlocal closed, reason, finishing
            closed = True
            finishing = True
            if reason is None:
                reason = "closed"
            gate.forget()
            if loop.is_running():
                loop.quit()

        def policy(_view, decision, kind):
            try:
                if not current_or_close():
                    decision.ignore()
                    return True
                if kind == Web.PolicyDecisionType.NEW_WINDOW_ACTION:
                    decision.ignore()
                    return True
                if kind == Web.PolicyDecisionType.NAVIGATION_ACTION:
                    uri = decision.get_navigation_action().get_request().get_uri()
                    if gate.navigation(uri):
                        return False
                    decision.ignore()
                    finish("navigation_rejected")
                    return True
                if kind == Web.PolicyDecisionType.RESPONSE:
                    response = decision.get_response()
                    uri = response.get_uri()
                    if not _same_origin_resource(origin, uri):
                        decision.ignore()
                        finish("navigation_rejected")
                        return True
                    if decision.is_main_frame_main_resource():
                        status = response.get_status_code()
                        if (not gate.response(uri, status, response.get_mime_type())
                                or (status == 200 and not decision.is_mime_type_supported())):
                            decision.ignore()
                            finish("load_failed")
                            return True
                return False
            except Exception:
                try:
                    decision.ignore()
                finally:
                    finish("load_failed")
                return True

        def changed(_view, event):
            nonlocal loaded
            if event == Web.LoadEvent.FINISHED:
                if not gate.finished(view.get_uri()):
                    finish("load_failed")
                elif current_or_close():
                    mapped()
                    loaded = opened

        def failed(*_):
            finish("load_failed")
            return True

        def terminated(*_):
            finish("web_process_failed")

        def deny_permission(_view, request):
            request.deny()
            return True

        def deny_file(_view, request):
            request.cancel()
            return True

        view.connect("decide-policy", policy)
        view.connect("load-changed", changed)
        view.connect("load-failed", failed)
        view.connect("web-process-terminated", terminated)
        view.connect("permission-request", deny_permission)
        view.connect("run-file-chooser", deny_file)
        view.connect("create", lambda *_: None)
        context.connect("download-started", lambda _context, download: download.cancel())
        def user_close(*_):
            finish("closed")
            return True

        window.connect("map-event", mapped)
        window.connect("delete-event", user_close)
        window.connect("destroy", destroyed)
        timer = GLib.timeout_add(100, current_or_close)
        if current_or_close():
            window.show_all()
            mapped()
            view.load_uri(login_url)
            login_url = None  # policy's one-use reference survives only until clean response or close
            if not closed and not finishing:
                loop.run()
        if reason is None:
            finish("setup_failed")
    except Exception:
        finish(reason or "setup_failed")
    finally:
        gate.forget()
        login_url = None
        if window is not None and not closed:
            finish(reason or "cleanup_unknown")
        if window is not None and not closed:
            # An attempted destroy is not a known released native window.
            reason = "cleanup_unknown"
        if timer is not None:
            try:
                # Source may already have removed itself.
                source = GLib.MainContext.default().find_source_by_id(timer)
                if source is not None:
                    source.destroy()
            except Exception:
                reason = "cleanup_unknown"
        if proxy_socket is not None:
            try:
                proxy_socket.close()
            except OSError:
                reason = "cleanup_unknown"
    return VisibleWorkbenchResult(opened, loaded, closed, proxy, reason or "setup_failed")
