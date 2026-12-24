"""Existing pet + original loopback Host in a real, shaped X11/XWayland GTK window."""
import json
import math
import os
import signal
import sys
import time
from threading import current_thread, main_thread

from .macos_overlay import KEY, LAYOUT_BODY, hits, local_origin, local_page, validated_layout
from .x11_pet_shape import InputShape

# A left click is still the original summon control. Only a deliberate drag of
# that same orb moves our own window. No global mouse listener or key grabs.
SCRIPT = "(() => { 'use strict';\n" + LAYOUT_BODY + r"""
  const orb=document.getElementById('summon');
  if(!orb)return;
  let p=null, suppress=false;
  const post=(op,e)=>webkit.messageHandlers.xukongPetMove.postMessage(
    JSON.stringify([op,e.screenX,e.screenY]));
  orb.addEventListener('pointerdown',e=>{
    if(!e.isTrusted||!e.isPrimary||e.button!==0)return;
    p={id:e.pointerId,x:e.screenX,y:e.screenY,drag:false};
    suppress=false;orb.setPointerCapture(e.pointerId);post('begin',e);
  });
  orb.addEventListener('pointermove',e=>{
    if(!p||!e.isTrusted||e.pointerId!==p.id||!(e.buttons&1))return;
    if(!p.drag&&Math.hypot(e.screenX-p.x,e.screenY-p.y)<7)return;
    p.drag=true;orb.dataset.drag='dragging';post('move',e);
  });
  const end=e=>{
    if(!p||e.pointerId!==p.id||!e.isTrusted)return;
    suppress=p.drag; p=null;delete orb.dataset.drag;post('end',e);
  };
  orb.addEventListener('pointerup',end);orb.addEventListener('lostpointercapture',end);
  orb.addEventListener('pointercancel',end);
  orb.addEventListener('click',e=>{if(suppress&&e.detail>0){suppress=false;e.preventDefault();e.stopImmediatePropagation();}},true);
})();"""


def scoped_script(origin):
    # WebKitGTK's extension-style URL patterns do not reliably match an
    # explicit ephemeral port. Use the real top document's origin (port
    # included) before attaching even an observer or a pointer listener.
    if not local_origin(origin):
        raise ValueError('not the current loopback Host')
    return ("if(window===window.top && location.origin===" + json.dumps(origin) +
            " && location.pathname==='/' && !location.search) {\n" + SCRIPT + "\n}")


def prepare_startup():
    if sys.platform != 'linux' or current_thread() is not main_thread():
        raise RuntimeError('Linux 原生浮球须在 Linux 主线程启动。')
    if not os.environ.get('DISPLAY'):
        raise RuntimeError('未找到 X11 / XWayland 显示。不会改系统设置，也不会改用浏览器。')
    try:
        import gi
        # Older distro GI imports Gtk with legacy auto-init; choose the backend
        # before importing Gdk, without changing the login session or its settings.
        os.environ['GDK_BACKEND']='x11'
        for name, version in [('Gdk','3.0'),('GdkX11','3.0'),('Gtk','3.0'),('WebKit2','4.1')]:
            gi.require_version(name,version)
        from gi.repository import Gdk
        Gdk.set_allowed_backends('x11') # this process only; no session preference change
        from gi.repository import GdkX11, GLib, Gtk, WebKit2 as Web
        initialized = Gtk.init_check(None)
        if not (initialized[0] if isinstance(initialized,tuple) else initialized):
            raise RuntimeError('无法打开 X11 / XWayland。请在已登录的图形桌面中启动。')
        disp = Gdk.Display.get_default()
        screen = Gdk.Screen.get_default()
        if (not isinstance(disp,GdkX11.X11Display) or not disp.supports_input_shapes()
                or not screen.get_rgba_visual() or not screen.is_composited()
                or not screen.supports_net_wm_hint(Gdk.Atom.intern('_NET_WM_STATE_ABOVE',False))):
            raise RuntimeError('此桌面未提供可核对的 X11 透明、置顶和鼠标穿透，不会用普通窗口代替。')
        # Validate the region extension before Host opens any profile.
        InputShape(disp.get_name()).close()
    except (ValueError, ImportError, OSError, AttributeError) as exc:
        raise RuntimeError('Linux 原生浮球需要系统 Python 的 GTK 3、WebKitGTK 4.1、GdkX11 与 XShape。') from exc
    return lambda server: _run(server,Gdk,GLib,Gtk,Web,disp,screen)


def bind_voice_lifecycle(core, window, view, load_started):
    """Native-only revoke hooks; never a browser permission or audio opener.

    Return a GTK-native mute action when the original voice owner is present.
    A window unmap, document load/failure or renderer exit invalidates that
    owner's capture/draft. An ordinary collapse or focus change is not an
    unmap and does not silently reopen or extend listening.
    """
    continuous=getattr(core,"_continuous_voice",None)
    if getattr(core,"voice",None) is None and continuous is None:return None
    first_load=True

    def mute(*_):
        core.mute_voice()  # request only; the original controller reports release

    def lost(*_):
        mute()
        return False  # allow the original GTK/WebKit failure cleanup

    def loading(_view, event):
        nonlocal first_load
        if event == load_started:
            # A trusted isolated continuous fixture has not opened anything
            # on its first document load. All later loads revoke it, and a
            # first load with a requested capture revokes as usual.
            if first_load and continuous is not None and not continuous.view()['requested']:
                first_load=False;return
            first_load=False
            mute()

    window.connect('unmap-event', lost)
    view.connect('load-changed', loading)
    view.connect('load-failed', lost)
    view.connect('web-process-terminated', lost)
    return mute


def _run(server,Gdk,GLib,Gtk,Web,disp,screen):
    if not local_origin(server.origin) or not KEY.fullmatch(server.token):
        raise RuntimeError('本机桌宠会话无效。')
    risk_qa=getattr(server,"_native_risk_card_qa",None)
    if risk_qa is not None:
        from desktop.qa.native_risk_card_support import RiskCardQA
        if type(risk_qa) is not RiskCardQA or not risk_qa.matches(server):
            raise RuntimeError("只读风险卡演练配置不可用。")
    window=Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
    window.set_title('虚空叩问');window.set_name('kouwen-pet-float')
    window.set_decorated(False);window.set_resizable(False);window.set_app_paintable(True)
    window.set_visual(screen.get_rgba_visual());window.set_keep_above(True)
    window.set_type_hint(Gdk.WindowTypeHint.UTILITY);window.set_skip_taskbar_hint(True)
    window.set_skip_pager_hint(True);window.set_focus_on_map(False)
    css=Gtk.CssProvider()
    css.load_from_data(b'#kouwen-pet-float, #kouwen-pet-float decoration {background:transparent; box-shadow:none; border:none;}')
    Gtk.StyleContext.add_provider_for_screen(screen,css,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    monitor=disp.get_primary_monitor() or disp.get_monitor(0)
    work=monitor.get_workarea()
    width,height=min(388,work.width-16),min(540,work.height-16)
    if width<210 or height<200:raise RuntimeError('桌面工作区太小，无法显示原浮球和面板。')
    window.set_default_size(width,height)
    window.move(work.x+work.width-width-8,work.y+work.height-height-8)
    mgr=Web.UserContentManager();context=Web.WebContext.new_ephemeral()
    view=Web.WebView(web_context=context,user_content_manager=mgr)
    clear=Gdk.RGBA();clear.parse('rgba(0,0,0,0)');view.set_background_color(clear)
    settings=view.get_settings()
    settings.set_enable_developer_extras(False);settings.set_javascript_can_open_windows_automatically(False)
    for prop in ('enable-media-stream','enable-webrtc','enable-media','enable-page-cache','allow-file-access-from-file-urls'):
        if settings.find_property(prop):settings.set_property(prop,False)
    # Keep the application's existing self-only CSP. Refuse navigation/new
    # pages, browser-initiated downloads, local file choosers and permissions.
    def policy(v,decision,kind):
        if kind==Web.PolicyDecisionType.NEW_WINDOW_ACTION:
            decision.ignore();return True
        if kind==Web.PolicyDecisionType.NAVIGATION_ACTION:
            if not local_page(decision.get_navigation_action().get_request().get_uri(),server.origin):
                decision.ignore();return True
        return False
    view.connect('decide-policy',policy)
    view.connect('permission-request',lambda v,request:(request.deny(),True)[1])
    view.connect('run-file-chooser',lambda v,r:(r.cancel(),True)[1])
    context.connect('download-started',lambda ctx,d:d.cancel())
    mute_voice=bind_voice_lifecycle(getattr(server,"core",None),window,view,Web.LoadEvent.STARTED)
    if risk_qa is not None:risk_qa.bind(server,window,view,GLib)
    shape=InputShape(disp.get_name());xid=None;drag=None;layout_ready=False;regions=();focus_regions=();failure=[]
    def fail(reason):
        if not failure:failure.append(reason)
        window.destroy()
        return False
    def layout(manager,result):
        nonlocal layout_ready, regions, focus_regions
        if not xid or not local_page(view.get_uri(),server.origin):return
        message=result.get_js_value().to_string();data=validated_layout(message)
        a=view.get_allocation()
        valid=data is not None and abs(a.width-data[0])<=1 and abs(a.height-data[1])<=1
        regions=data[2] if valid else ()
        focus_regions=tuple(regions[i] for i in json.loads(message).get('focus',[])) if valid else ()
        shape.set(xid,regions,view.get_scale_factor())
        layout_ready=bool(valid and data[2])
    def move(manager,result):
        nonlocal drag
        if not xid or not layout_ready or not local_page(view.get_uri(),server.origin):return
        try:
            s=result.get_js_value().to_string()
            if len(s)>128:return
            op,x,y=json.loads(s)
            if not all(type(n) in (float,int) and math.isfinite(n) and abs(n)<=65535 for n in (x,y)):return
        except (TypeError,ValueError):return
        if op=='end':drag=None
        elif op=='begin':drag=(*window.get_position(),x,y)
        elif op=='move' and drag is not None:
            wx,wy,px,py=drag
            window.move(round(max(work.x,min(work.x+work.width-width, wx+x-px))),
                        round(max(work.y,min(work.y+work.height-height,wy+y-py))))
    for handler,callback in [('xukongOverlayLayout',layout),('xukongPetMove',move)]:
        mgr.connect('script-message-received::'+handler,callback);mgr.register_script_message_handler(handler)
    mgr.add_script(Web.UserScript.new(scoped_script(server.origin),Web.UserContentInjectedFrames.TOP_FRAME,
        Web.UserScriptInjectionTime.END,['http://127.0.0.1/*'],None))
    # A mapped transparent utility window must not take the user's keyboard.
    # Mutter/XWayland may also decline implicit focus on a normal click. Use
    # an actual local GTK primary-button event with its WM user timestamp;
    # never activate on a timer, JS message, mere motion, or global key grab.
    presses=Gtk.GestureMultiPress.new(view);presses.set_button(1)
    presses.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
    def on_press(gesture,count,x,y):
        # Only a genuine press on the explicit keyboard shortcut or a
        # visible full/compact panel requests focus. A collapsed orb,
        # transparent gaps and passive briefing bubbles never present us.
        if not hits(x,y,focus_regions):
            return
        ev=gesture.get_last_event(gesture.get_current_sequence())
        if ev is not None and ev.get_time():
            window.present_with_time(ev.get_time())
            view.grab_focus()
    presses.connect('pressed',on_press)
    def show_local_view(js):
        if local_page(view.get_uri(),server.origin):
            view.run_javascript(js,None,None,None)
    def context_menu(_view,_menu,event,_hit,qa_menu=False):
        menu=Gtk.Menu()
        for title,js in [('任务','window.XukongPet?.openTasks?.()'),
                         ('外观设置','window.XukongPet?.openSettings?.()'),
                         ('详细对话','window.XukongPet?.open?.()')]:
            item=Gtk.MenuItem(label=title)
            item.connect('activate',lambda *_args, code=js:show_local_view(code));menu.append(item)
        if risk_qa is not None and qa_menu:
            title,enabled=risk_qa.menu_state(server,window,view)
            item=Gtk.MenuItem(label=title);item.set_sensitive(enabled)
            item.connect('activate',lambda *_:risk_qa.present(server,window,view));menu.append(item)
        menu.append(Gtk.SeparatorMenuItem())
        if mute_voice is not None:
            item=Gtk.MenuItem(label='关闭本机语音')
            item.connect('activate',mute_voice);menu.append(item)
        item=Gtk.MenuItem(label='退出虚空叩问')
        item.connect('activate',lambda *_:window.destroy());menu.append(item);menu.show_all()
        menu.attach_to_widget(window,None);menu.popup_at_pointer(event)
        return True
    view.connect('context-menu',context_menu)
    if mute_voice is not None or risk_qa is not None:
        # Only the original own-window GTK right press can expose the QA
        # menu item; WebKit's context-menu signal always uses qa_menu=False.
        # A current native event is not proof of physical identity (XTEST).
        def qa_right_press(event):
            try:
                current=Gtk.get_current_event()
                target=Gtk.get_event_widget(current) if current is not None else None
                return (risk_qa is not None and local_page(view.get_uri(),server.origin) and
                    isinstance(event,(Gdk.Event,Gdk.EventButton)) and isinstance(current,(Gdk.Event,Gdk.EventButton)) and
                    event.get_event_type()==Gdk.EventType.BUTTON_PRESS and
                    current.get_event_type()==event.get_event_type() and event.send_event==0 and
                    current.send_event==0 and event.get_button()==current.get_button()==(True,3) and
                    event.get_time()>0 and current.get_time()==event.get_time() and
                    event.get_window() is not None and current.get_window() is event.get_window() and
                    event.get_source_device() is not None and current.get_source_device() is event.get_source_device() and
                    (target is view or target is not None and target.is_ancestor(view)))
            except Exception:return False
        def native_context(_view,event):
            # Gdk.Event union and Gdk.EventButton have different Python
            # representations; use the checked get_button() path for QA,
            # never the union's .button member as a numeric prerequisite.
            if risk_qa is not None and qa_right_press(event):
                return context_menu(_view,None,event,None,qa_menu=True)
            if event.button==3:
                return context_menu(_view,None,event,None)
            return False
        view.connect('button-press-event',native_context)
    view.connect('web-process-terminated',lambda *_:fail('桌宠界面进程已退出，请手动重新打开。'))
    window.connect('destroy',lambda *_: Gtk.main_quit() if Gtk.main_level() else None)
    window.add(view);window.realize();native=window.get_window()
    disp.sync();xid=native.get_xid();shape.set(xid) # initially click-through, even while loading
    window.show_all();view.load_uri(server.origin+'/#'+server.token)
    since=time.monotonic()
    def check():
        # Wait for an actual WM state and bounded interaction regions, rather
        # than claiming set_keep_above() or an ordinary rectangular webview is enough.
        above=bool(native.get_state() & Gdk.WindowState.ABOVE)
        if layout_ready and above:return False
        if time.monotonic()-since<12:return True
        if not above:return fail('窗口管理器未确认置顶，已关闭。')
        return fail('原界面未提供有效的浮球点击区域，已关闭。')
    timer=GLib.timeout_add(150,check)
    signals=[GLib.unix_signal_add(GLib.PRIORITY_DEFAULT,n,lambda:(window.destroy(),False)[1])
             for n in (signal.SIGINT,signal.SIGTERM)]
    try:Gtk.main()
    finally:
        for source in [timer,*signals]:
            if GLib.MainContext.default().find_source_by_id(source):GLib.source_remove(source)
        try:
            if risk_qa is not None:risk_qa.close()
        finally:
            shape.close();Gtk.StyleContext.remove_provider_for_screen(screen,css)
            window.destroy()
    if failure:raise RuntimeError(failure[0])
