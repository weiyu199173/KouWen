"""Explicit native integration for the original V5 takeover material.

This module has no CLI/automatic startup. Only a trusted real-operation Host
may supply the live scope, exact permitted monitor workarea and action adapter.
It borrows the original short-popup/no-focus/unlocked GNOME XWayland approach.
It does not claim compositor order, other OS support, or actual authority.
"""
from dataclasses import dataclass,field
import ctypes as C
import os
import sys
from threading import current_thread,main_thread
import time

from .x11_pet_shape import InputShape,bind
from .takeover_controls import TakeoverControls, eligible, layout, own_shape_matcher, bind_native_primary
from .takeover_view import html,stage_script,render_ack


@dataclass(frozen=True,slots=True,eq=False)
class GrantedWorkarea:
    """Current monitor geometry from the actual Host scope, no display names."""
    display_owner: object=field(repr=False)
    x:int
    y:int
    width:int
    height:int
    scale:int


def same_area(a,b):
    return (type(a) is GrantedWorkarea and type(b) is GrantedWorkarea
            and a.display_owner is b.display_owner and (a.x,a.y,a.width,a.height,a.scale)==
            (b.x,b.y,b.width,b.height,b.scale))


class XWindowAttributes(C.Structure):
    # Xlib ABI, only used to query the XID created by this process.
    _fields_ = [(n, C.c_int) for n in ("x","y","width","height","border_width","depth")] + [
        ("visual",C.c_void_p),("root",C.c_ulong),("window_class",C.c_int),
        ("bit_gravity",C.c_int),("win_gravity",C.c_int),("backing_store",C.c_int),
        ("backing_planes",C.c_ulong),("backing_pixel",C.c_ulong),("save_under",C.c_int),
        ("colormap",C.c_ulong),("map_installed",C.c_int),("map_state",C.c_int),
        ("all_event_masks",C.c_long),("your_event_mask",C.c_long),
        ("do_not_propagate_mask",C.c_long),("override_redirect",C.c_int),("screen",C.c_void_p)]


def own_popup_probe(shape, xid):
    xlib=C.CDLL("libX11.so.6")
    query=bind(xlib,"XGetWindowAttributes",C.c_int,[C.c_void_p,C.c_ulong,C.POINTER(XWindowAttributes)])
    def popup():
        a=XWindowAttributes()
        return bool(query(shape.display,xid,C.byref(a)) and a.depth==32 and a.override_redirect==1)
    return popup


class UnlockedSession:
    """Original V5 lock observer: stop on lock, service change or connection loss.

    GNOME's compositor retains its own secure layers and can hide the top
    window group. A D-Bus active signal is a secondary stop condition, not
    proof of instantaneous or system-wide secure layer ordering.
    """
    def __init__(self, proxy, flags, fail):
        self.proxy,self.flags,self.fail=proxy,flags,fail
        self.owner=proxy.get_name_owner()
        self.connection=proxy.get_connection()
        self.stopped=False
        self.handles=[]
        if not self.owner or self.connection.is_closed():
            raise RuntimeError("无法核实当前 GNOME 解锁会话，不显示。")
        try:
            self.handles.append((proxy,proxy.connect("g-signal",self._signal)))
            self.handles.append((proxy,proxy.connect("notify::g-name-owner",self._owner_changed)))
            self.handles.append((self.connection,self.connection.connect("closed",self._closed)))
            self.verify()
        except Exception:
            self.close()
            raise

    def live(self):
        try:
            return (not self.stopped and self.proxy.get_name_owner()==self.owner
                    and not self.connection.is_closed())
        except Exception:
            return False

    def verify(self):
        # No activation, no lock/unlock calls or desktop settings.
        if not self.live():
            raise RuntimeError("解锁会话见证已失效，不显示。")
        try:
            active=self.proxy.call_sync("GetActive",None,self.flags,500,None).unpack()
        except Exception as exc:
            raise RuntimeError("无法核实当前 GNOME 解锁状态，不显示。") from exc
        if active!=(False,) or type(active[0]) is not bool or not self.live():
            raise RuntimeError("当前桌面已锁定或解锁会话不确定，不显示。")

    def _stop(self):
        if not self.stopped:
            self.stopped=True
            self.fail("GNOME 解锁会话已结束或不可核实，操控提示已关闭。")

    def _signal(self,_proxy,sender,name,parameters):
        if name=="ActiveChanged":
            try:value=parameters.unpack()
            except Exception:value=None
            if sender!=self.owner or value!=(False,) or type(value[0]) is not bool:
                self._stop()

    def _owner_changed(self,*_):
        if not self.live():self._stop()

    def _closed(self,*_):
        self._stop()

    def close(self):
        for obj,handle in self.handles:
            obj.disconnect(handle)
        self.handles.clear()


def gnome_xwayland_session():
    return (os.environ.get("XDG_SESSION_TYPE","").lower()=="wayland"
            and "gnome" in os.environ.get("XDG_CURRENT_DESKTOP","").lower().split(":"))


def open_authorized_takeover(*,read_state,read_workarea,dispatch,on_unavailable):
    """Open on the already-running GTK main thread only, for actual authorized task.

    read_workarea(state) must return the exact currently authorized display's
    GrantedWorkarea; no primary-monitor fallback. If native proof unavailable,
    report that to Host and keep original pet Stop accessible. This function
    does not itself perform or authorize work. Caller must check returned
    .ready for paint/own-shape/current scope; this is not a proof of actual
    compositor ordering. Real device/platform layering remains independent.
    """
    now=time.monotonic()
    try:
        state=read_state()
        if not eligible(state,now):return None
        area=read_workarea(state)
    except Exception:
        on_unavailable("granted_workarea_unknown");return None
    if (type(area) is not GrantedWorkarea or area.display_owner is not state.display_owner
            or type(area.x) is not int or type(area.y) is not int):
        on_unavailable("granted_workarea_unknown");return None
    try:layout(area.width,area.height,area.scale)
    except ValueError:on_unavailable("granted_workarea_unknown");return None
    if (current_thread() is not main_thread() or sys.platform!="linux"
            or not os.environ.get("DISPLAY") or not gnome_xwayland_session()):
        on_unavailable("native_platform_unavailable");return None
    try:
        # Reuse the original pet's already selected display backend. No
        # backend/system change, activation or automatic browser fallback.
        import gi
        for name,version in (("Gdk","3.0"),("GdkX11","3.0"),("Gtk","3.0"),("WebKit2","4.1")):
            gi.require_version(name,version)
        from gi.repository import Gdk,GdkX11,Gio,GLib,Gtk,WebKit2 as Web
        ok=Gtk.init_check(None)
        if not (ok[0] if isinstance(ok,tuple) else ok):raise RuntimeError("no native display")
        display,screen=Gdk.Display.get_default(),Gdk.Screen.get_default()
        if (not isinstance(display,GdkX11.X11Display) or not display.supports_input_shapes()
                or not screen.get_rgba_visual() or not screen.is_composited()):
            raise RuntimeError("no transparent native popup")
        # Verify exactly one actual allowed monitor geometry. Never choose a
        # different display or capture any pixels. Geometry changes close.
        def matching_monitor():
            result=[]
            for i in range(display.get_n_monitors()):
                monitor=display.get_monitor(i)
                work=monitor.get_workarea()
                if (work.x,work.y,work.width,work.height,monitor.get_scale_factor())==(
                        area.x,area.y,area.width,area.height,area.scale):result.append(i)
            return result[0] if len(result)==1 else None
        monitor_index=matching_monitor()
        if monitor_index is None:raise RuntimeError("authorized workarea unavailable")
    except Exception:
        on_unavailable("native_platform_unavailable");return None

    class Surface:
        def __init__(self):
            self.window=self.view=self.shape=self.session=self.gate=None
            self.timer=None
            self.loaded=False
            self.closed=False
            self._notified=False
            self._intentional_hide=False
            self._ever_native=False
            self._mapped_at=time.monotonic()
            self._gesture=None
            try:self.build()
            except Exception:
                self.fail("native_setup_unavailable")
                raise

        @property
        def ready(self):
            return not self.closed and self.gate is not None and self.gate.ready

        def notify(self,reason):
            if not self._notified:
                self._notified=True
                try:on_unavailable(reason)
                except Exception:pass

        def hide(self):
            if self.closed:return
            self._intentional_hide=True
            if self.window is not None:self.window.destroy()
            else:self.destroyed()

        def fail(self,reason):
            if self.gate is not None:
                # Clear own input before unmapping; no authority from the page.
                self.gate.close()
            else:self.hide()
            self.notify(reason)
            return False

        def native_live(self):
            if self.closed or not self.loaded or self.session is None:return False
            try:
                w,h=self.window.get_size();x,y=self.window.get_position()
                allocation=self.view.get_allocation()
                current=read_state()
                if not eligible(current,time.monotonic()):return False
                actual=read_workarea(current)
                return (same_area(area,actual)
                        and current.display_owner is area.display_owner
                        and matching_monitor()==monitor_index and self.session.live()
                        and not self.window.is_active() and not self.view.has_focus()
                        and self.window.get_window().is_viewable() and self.popup()
                        and (x,y,w,h)==(area.x,area.y,area.width,area.height)
                        and (allocation.width,allocation.height)==(area.width,area.height)
                        and self.view.get_scale_factor()==area.scale
                        and self.view.get_uri()=="about:blank")
            except Exception:return False

        def paint(self,presentation):
            if self.closed:return
            if self.view.get_uri()!="about:blank" or not self.loaded:
                if presentation is None:return
                raise RuntimeError("private renderer unavailable")
            self.view.run_javascript(stage_script(presentation),None,None,None)

        def build(self):
            self.shape=InputShape(display.get_name())
            window=self.window=Gtk.Window(type=Gtk.WindowType.POPUP)
            window.set_title("叩问 · 操控状态")
            window.set_name("kouwen-halo-native")
            window.set_decorated(False);window.set_resizable(False);window.set_app_paintable(True)
            window.set_visual(screen.get_rgba_visual())
            window.set_type_hint(Gdk.WindowTypeHint.NOTIFICATION)
            window.set_skip_taskbar_hint(True);window.set_skip_pager_hint(True)
            window.set_accept_focus(False);window.set_focus_on_map(False)
            window.set_size_request(area.width,area.height)
            window.set_default_size(area.width,area.height);window.move(area.x,area.y)
            css=Gtk.CssProvider()
            css.load_from_data(b"#kouwen-halo-native { background:transparent; box-shadow:none; border:none }")
            window.get_style_context().add_provider(css,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            mgr,context=Web.UserContentManager(),Web.WebContext.new_ephemeral()
            view=self.view=Web.WebView(web_context=context,user_content_manager=mgr)
            view.set_can_focus(False)
            clear=Gdk.RGBA()
            if not clear.parse("rgba(0,0,0,0)"):raise RuntimeError("transparent material unavailable")
            view.set_background_color(clear)
            settings=view.get_settings()
            settings.set_enable_developer_extras(False)
            settings.set_javascript_can_open_windows_automatically(False)
            for prop in ("enable-media-stream","enable-webrtc","enable-media","enable-page-cache",
                         "allow-file-access-from-file-urls","allow-universal-access-from-file-urls"):
                if settings.find_property(prop):settings.set_property(prop,False)
            def policy(_view,decision,kind):
                if kind==Web.PolicyDecisionType.NEW_WINDOW_ACTION:
                    decision.ignore();return True
                if kind==Web.PolicyDecisionType.NAVIGATION_ACTION:
                    if decision.get_navigation_action().get_request().get_uri()!="about:blank":
                        decision.ignore();return True
                return False
            view.connect("decide-policy",policy)
            view.connect("permission-request",lambda _v,request:(request.deny(),True)[1])
            view.connect("run-file-chooser",lambda _v,request:(request.cancel(),True)[1])
            view.connect("context-menu",lambda *_:True)
            context.connect("download-started",lambda _ctx,download:download.cancel())

            window.connect("destroy",self.destroyed)
            window.connect("unmap-event",lambda *_:self.fail("native_unmapped") if not (self.closed or self._intentional_hide) else False)
            view.connect("load-failed",lambda *_:(self.fail("render_unavailable"),True)[1])
            view.connect("web-process-terminated",lambda *_:self.fail("render_unavailable"))
            view.connect("load-changed",self.loaded_changed)
            mgr.connect("script-message-received::takeoverPaint",self.painted)
            mgr.register_script_message_handler("takeoverPaint")
            window.add(view);window.realize();native=window.get_window()
            display.sync();xid=native.get_xid()
            self.shape.set(xid,(),area.scale)
            matcher=own_shape_matcher(self.shape,xid)
            self.popup=own_popup_probe(self.shape,xid)
            if not matcher((),area.scale) or not self.popup() or native.get_visual().get_depth()!=32:
                raise RuntimeError("own popup proof unavailable")
            proxy=Gio.DBusProxy.new_for_bus_sync(Gio.BusType.SESSION,
                Gio.DBusProxyFlags.DO_NOT_AUTO_START|Gio.DBusProxyFlags.DO_NOT_LOAD_PROPERTIES,
                None,"org.gnome.ScreenSaver","/org/gnome/ScreenSaver","org.gnome.ScreenSaver",None)
            session=UnlockedSession(proxy,Gio.DBusCallFlags.NO_AUTO_START,
                                    lambda _reason:self.fail("secure_session_unavailable"))
            if self.closed:
                session.close()
                raise RuntimeError("secure session ended during setup")
            self.session=session
            self.gate=TakeoverControls(read_state=read_state,
                set_shape=lambda areas,scale:self.shape.set(xid,areas,scale),
                verify_shape=matcher,paint=self.paint,hide_surface=self.hide,
                native_live=self.native_live,dispatch=dispatch,on_unavailable=self.notify)
            self._gesture=bind_native_primary(Gtk,Gdk,view,self.gate)
            # No expose of action handler to WebKit and no focus/raise calls.
            self.session.verify()
            if not eligible(read_state(),time.monotonic()):raise RuntimeError("scope no longer current")
            window.show_all();view.load_html(html(),None)
            self.timer=GLib.timeout_add(100,self.poll)

        def loaded_changed(self,_view,event):
            if self.loaded and (event==Web.LoadEvent.STARTED or self.view.get_uri()!="about:blank"):
                self.fail("render_reloaded")
            elif event==Web.LoadEvent.FINISHED and self.view.get_uri()=="about:blank":
                self.loaded=True

        def painted(self,_mgr,result):
            if self.closed or not self.loaded or self.view.get_uri()!="about:blank":return
            ack=render_ack(result.get_js_value().to_string())
            if ack in ("render-failed","render-hidden"):
                self.fail("render_unavailable")
            elif type(ack) is tuple:self.gate.rendered(*ack)

        def poll(self):
            if self.closed:return False
            try:current=read_state()
            except Exception:return self.fail("native_scope_unavailable")
            if not eligible(current,time.monotonic()):
                self.close();return False
            if not self._notified and self.native_live():
                self._ever_native=True
                self.gate.refresh(area.width,area.height,area.scale)
            elif (self._ever_native or time.monotonic()-self._mapped_at>
                  min(8,max(.2,current.deadline-self._mapped_at))):
                return self.fail("native_geometry_or_secure_state_unavailable")
            return not self.closed

        def close(self):
            if self.closed:return
            if self.gate is not None:self.gate.close()
            else:self.hide()

        def destroyed(self,*_):
            if self.closed:return
            self.closed=True
            if self.timer is not None and GLib.MainContext.default().find_source_by_id(self.timer):
                GLib.source_remove(self.timer)
            try:
                if self.session is not None:self.session.close()
            except Exception:self.notify("secure_cleanup_unconfirmed")
            finally:
                if self.shape is not None:self.shape.close()
            # Unexpected native teardown (including window manager) invalidates
            # the visual/gesture witness; task owner decides policy.
            if self.gate is not None and not self.gate._closed and not self._intentional_hide:
                self.gate._closed=True;self.gate.cancel_press()
                self.notify("native_surface_lost")
    try:return Surface()
    except Exception:return None
