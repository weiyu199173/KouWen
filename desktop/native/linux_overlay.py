"""Existing pet + original loopback Host in a real, shaped X11/XWayland GTK window."""
import json
import math
import os
import signal
import sys
import time
from dataclasses import dataclass
from threading import current_thread, main_thread

from .macos_overlay import KEY, LAYOUT_BODY, hits, local_origin, local_page, validated_layout
from .x11_pet_shape import InputShape

# Linux alone chooses how the bounded transparent carrier opens around the
# *actual orb*. The work area and GTK pointer positions share logical units;
# XShape scales only its own in-window hit regions, never these coordinates.
@dataclass(frozen=True)
class OrbFrame:
    x:int
    y:int
    width:int
    height:int
    horizontal:str
    vertical:str
    center_x:float
    center_y:float
    margin_x:float=8
    margin_y:float=8
    rail:int=340


ANCHOR_MARGIN=8


def _axis_anchor(low,extent,center,orb,max_size,min_size):
    # Keep the complete orb inside the current monitor. On a genuinely
    # undersized work area leave the last usable layout rather than clipping
    # a control or asking the WM to put its transparent window off screen.
    if extent<min_size or not 0<orb<=max_size-2*ANCHOR_MARGIN:
        return None
    high=low+extent
    half=orb/2
    center=max(low+ANCHOR_MARGIN+half,min(high-ANCHOR_MARGIN-half,center))
    if center<low+extent/2:
        start=max(low,round(center-half-ANCHOR_MARGIN))
        size=min(max_size,high-start)
        side='low'
    else:
        end=min(high,round(center+half+ANCHOR_MARGIN))
        size=min(max_size,end-low)
        start=end-size
        side='high'
    if size<min_size:
        return None
    return start,size,side,center


def orb_frame(work,center,orb):
    """Bounded carrier, full orb and inward opening on either monitor edge."""
    try:
        l,t,w,h=work;cx,cy=center;ow,oh=orb
        values=(l,t,w,h,cx,cy,ow,oh)
        if any(type(v) not in (int,float) or not math.isfinite(v) or abs(v)>65535 for v in values):return None
        if any(type(v) is not int for v in (l,t,w,h)) or w<210 or h<200:return None
        # The shortened native controls fit the supported responsive rail.
        # On a thin monitor a move may be unavailable; never clip the orb.
        x=_axis_anchor(l,w,cx,ow,388,min(306,w))
        y=_axis_anchor(t,h,cy,oh,540,200)
        if x is None or y is None:return None
        return OrbFrame(x[0],y[0],x[1],y[1],
            'left' if x[2]=='low' else 'right',
            'top' if y[2]=='low' else 'bottom',x[3],y[3])
    except (ValueError,TypeError):return None


def _allocated_axis(low,extent,center,orb,allocated,preferred=None,required=0):
    """Keep the *actual* nonresizable GTK carrier inside its monitor."""
    if not 0<orb+2*ANCHOR_MARGIN<=allocated<=extent:return None
    high=low+extent;half=orb/2
    center=max(low+ANCHOR_MARGIN+half,min(high-ANCHOR_MARGIN-half,center))
    if preferred in ('low','high'):
        # The ball is not tied to either half of the screen. Keep its
        # existing direction unless the measured space for its surrounding
        # controls actually runs out; only then prefer the other side.
        capacity=min(allocated-orb-2*ANCHOR_MARGIN,high-center-half-ANCHOR_MARGIN)
        reverse=min(allocated-orb-2*ANCHOR_MARGIN,center-low-half-ANCHOR_MARGIN)
        available,other=(capacity,reverse) if preferred=='low' else (reverse,capacity)
        near_low=preferred=='low'
        if available+0.5<required and other>available+0.5:
            near_low=not near_low
    else:
        # First placement has no established direction.
        near_low=center<low+extent/2
    ideal=center-(half+ANCHOR_MARGIN if near_low else allocated-half-ANCHOR_MARGIN)
    origin=max(low,min(high-allocated,round(ideal)))
    margin=center-origin-half if near_low else origin+allocated-center-half
    return origin,'low' if near_low else 'high',center,margin


def allocated_orb_frame(work,center,orb,allocation,*,preferred=None,required=(0,0)):
    """Reposition inside the confirmed carrier, not a wished-for resize.

    Nonresizable Gtk3 may retain 388x540 despite resize(388,492); adjust
    the inner anchor margin when the full carrier cannot follow the orb.
    """
    try:
        l,t,w,h=work;cx,cy=center;ow,oh=orb;aw,ah=allocation
        values=(l,t,w,h,cx,cy,ow,oh,aw,ah)
        if any(type(v) not in (int,float) or not math.isfinite(v) or abs(v)>65535 for v in values):return None
        if any(type(v) is not int for v in (l,t,w,h,aw,ah)) or not 210<=aw<=388 or not 200<=ah<=540:return None
        preferred=preferred or (None,None)
        if len(preferred)!=2 or len(required)!=2:return None
        sx={'left':'low','right':'high'}.get(preferred[0])
        sy={'top':'low','bottom':'high'}.get(preferred[1])
        if any(type(n) not in (int,float) or not math.isfinite(n) or n<0 for n in required):return None
        x=_allocated_axis(l,w,cx,ow,aw,sx,required[0])
        y=_allocated_axis(t,h,cy,oh,ah,sy,required[1])
        if x is None or y is None:return None
        rail=max(0,min(340,math.floor(ah-y[3]-oh-8)))
        return OrbFrame(x[0],y[0],aw,ah,'left' if x[1]=='low' else 'right',
                        'top' if y[1]=='low' else 'bottom',x[2],y[2],x[3],y[3],rail)
    except (ValueError,TypeError):return None


def measured_orb_frame(work,target,box,frame,*,nearest=False):
    """Reconcile real local CSS center while retaining the entire carrier."""
    l,t,w,h=work;cx,cy=target;ol,ot,or_,ob=box
    halfw=(or_-ol)/2;halfh=(ob-ot)/2
    cx=max(l+ANCHOR_MARGIN+halfw,min(l+w-ANCHOR_MARGIN-halfw,cx))
    cy=max(t+ANCHOR_MARGIN+halfh,min(t+h-ANCHOR_MARGIN-halfh,cy))
    x=round(cx-(ol+or_)/2);y=round(cy-(ot+ob)/2)
    if not(l<=x<=l+w-frame.width and t<=y<=t+h-frame.height):
        if not nearest or frame.width>w or frame.height>h:return None
        x=max(l,min(l+w-frame.width,x));y=max(t,min(t+h-frame.height,y))
        cx=x+(ol+or_)/2;cy=y+(ot+ob)/2
    return OrbFrame(x,y,frame.width,frame.height,frame.horizontal,frame.vertical,cx,cy,
                    frame.margin_x,frame.margin_y,frame.rail)


def _layout_key(frame):
    return (frame.width,frame.height,frame.horizontal,frame.vertical,
            frame.margin_x,frame.margin_y,frame.rail)


def _inward_space(box,areas,frame):
    # Use the exact last validated native hit rectangles, not an assumed
    # toolbar size, a full transparent dock, or the monitor midpoint.
    l,t,r,b=box
    return (max([0]+[(a[2]-r if frame.horizontal=='left' else l-a[0]) for a in areas]),
            max([0]+[(a[3]-b if frame.vertical=='top' else t-a[1]) for a in areas]))


def motion_orb_frame(work,center,box,allocation,frame,areas=(),*,settled=False):
    """Translate the measured ball; only reflow when real space runs out."""
    ow,oh=box[2]-box[0],box[3]-box[1]
    if frame is None:return allocated_orb_frame(work,center,(ow,oh),allocation)
    measured=(measured_orb_frame(work,center,box,frame)
              if (frame.width,frame.height)==allocation else None)
    if not settled and measured is not None:
        # Native input shape translates with the window; do not ask the
        # browser to flip at any arbitrary display coordinate.
        if measured.rail<=max(0,math.floor(frame.height-frame.margin_y-oh-8)):
            return measured
    need_x,need_y=_inward_space(box,areas,frame)
    if settled:
        # Only after the gesture, reserve the future briefing track if the
        # other side genuinely offers space the current side lacks.
        need_x=max(need_x,allocation[0]-ow-2*ANCHOR_MARGIN)
        need_y=max(need_y,340)
    target=allocated_orb_frame(work,center,(ow,oh),allocation,
            preferred=(frame.horizontal,frame.vertical),required=(need_x,need_y))
    if settled and target is not None and measured is not None and (
            target.horizontal,target.vertical)==(frame.horizontal,frame.vertical):
        if measured.rail>=target.rail:return measured
    return target


class PlacementEpoch:
    """One native geometry transaction at a time; no queued old layouts."""
    def __init__(self):
        self.frame=None;self.number=0;self.waiting=False

    def request(self,frame):
        if self.waiting:return 'waiting'
        if self.frame is not None and _layout_key(self.frame)==_layout_key(frame):
            old=self.frame;self.frame=frame
            return 'same' if old==frame else 'move'
        self.frame=frame;self.number+=1;self.waiting=True
        return 'anchor'

    def acknowledge(self,number):
        if number!=self.number:return False
        self.waiting=False
        return True


def work_tuple(work):
    return work.x,work.y,work.width,work.height


def initial_monitor(disp,screen):
    # One native position observation on explicit application startup only,
    # to choose the display the user is working on. No polling or recording.
    try:
        ps,x,y=disp.get_default_seat().get_pointer().get_position()
        if ps==screen:
            chosen=disp.get_monitor_at_point(x,y)
            if chosen is not None:return chosen
    except (AttributeError,TypeError,ValueError,RuntimeError):pass
    return disp.get_primary_monitor() or disp.get_monitor(0)


def align_frame(work,center,orb,frame):
    """Correct measured responsive orb size without chasing viewport size."""
    l,t,w,h=work;cx,cy=center;ow,oh=orb
    cx=max(l+ANCHOR_MARGIN+ow/2,min(l+w-ANCHOR_MARGIN-ow/2,cx))
    cy=max(t+ANCHOR_MARGIN+oh/2,min(t+h-ANCHOR_MARGIN-oh/2,cy))
    x=round(cx-(ow/2+ANCHOR_MARGIN if frame.horizontal=='left' else frame.width-ow/2-ANCHOR_MARGIN))
    y=round(cy-(oh/2+ANCHOR_MARGIN if frame.vertical=='top' else frame.height-oh/2-ANCHOR_MARGIN))
    if x<l or y<t or x+frame.width>l+w or y+frame.height>t+h:return None
    return OrbFrame(x,y,frame.width,frame.height,frame.horizontal,frame.vertical,cx,cy)


def validated_linux_layout(message,placement):
    """The first hit region is the complete orb, for this exact placement."""
    try:
        if not isinstance(message,str) or len(message)>2350:return None
        obj=json.loads(message)
        if (not isinstance(obj,dict) or type(obj.get('placement')) is not int
                or obj.pop('placement')!=placement):return None
        orb=obj.pop('orb',None)
        data=validated_layout(json.dumps(obj))
        if data is None or not isinstance(orb,list) or len(orb)!=4 or not data[2]:return None
        if any(type(v) not in (int,float) or not math.isfinite(v) for v in orb):return None
        l,t,r,b=orb
        if tuple(orb)!=data[2][0][:4] or not(0<=l<r<=data[0] and 0<=t<b<=data[1]):return None
        return data,tuple(obj.get('focus',[])),tuple(orb)
    except (ValueError,TypeError,KeyError):return None


# UserStyleSheet is the native host's own scoped geometry only. It does not
# set any surface fill or broaden XShape. Existing pet artwork, controls,
# text and the single brief trajectory remain in the original document.
ANCHOR_STYLE=r"""
body[data-kw-linux-anchor] #dock{max-width:calc(100% - var(--kw-anchor-x,8px) - 8px)!important;max-height:calc(100% - var(--kw-anchor-y,8px) - 8px)!important}
body[data-kw-linux-anchor][data-kw-x=left] #dock{left:var(--kw-anchor-x,8px)!important;right:auto!important;align-items:flex-start!important}
body[data-kw-linux-anchor][data-kw-x=right] #dock{right:var(--kw-anchor-x,8px)!important;left:auto!important;align-items:flex-end!important}
body[data-kw-linux-anchor][data-kw-y=top] #dock{top:var(--kw-anchor-y,8px)!important;bottom:auto!important;flex-direction:column-reverse!important}
body[data-kw-linux-anchor][data-kw-y=bottom] #dock{bottom:var(--kw-anchor-y,8px)!important;top:auto!important;flex-direction:column!important}
body[data-kw-linux-anchor][data-kw-x=left] .dockline{flex-direction:row-reverse!important}
body[data-kw-linux-anchor][data-kw-x=right] .dockline{flex-direction:row!important}
body[data-kw-linux-anchor][data-kw-x=left] #task-briefs .pet-brief{left:0!important;right:auto!important}
body[data-kw-linux-anchor][data-kw-y=top] #task-briefs .pet-brief{top:0!important;bottom:auto!important;transform:translateY(calc(0px - var(--brief-y,0px)))!important}
@media(max-height:350px){
 body[data-kw-linux-anchor][data-kw-y=top] #dock:has(#reminder:not([hidden])) #panel{grid-row:2!important}
 body[data-kw-linux-anchor][data-kw-y=top] #dock:has(#reminder:not([hidden])) :is(#reminder,.dockline){grid-row:1!important}
 body[data-kw-linux-anchor][data-kw-x=left] #dock:has(#reminder:not([hidden])){grid-template-columns:auto minmax(0,1fr)!important}
 body[data-kw-linux-anchor][data-kw-x=left] #dock:has(#reminder:not([hidden])) .dockline{grid-column:1!important}
 body[data-kw-linux-anchor][data-kw-x=left] #dock:has(#reminder:not([hidden])) #reminder{grid-column:2!important}
}
"""
_LAYOUT_ROW='const row = JSON.stringify({w,h,scale:visualViewport?.scale ?? 1,areas,focus});'
assert LAYOUT_BODY.count(_LAYOUT_ROW)==1
_LINUX_LAYOUT=LAYOUT_BODY.replace(_LAYOUT_ROW,r"""const q=document.getElementById('summon')?.getBoundingClientRect();
    const row=JSON.stringify({w,h,scale:visualViewport?.scale ?? 1,areas,focus,placement,
      orb:q?[q.left,q.top,q.right,q.bottom]:null});""")

# A left click is still the original summon control. Only a deliberate drag
# moves our own window. Native GDK pointer coordinates are sampled only on
# that explicit drag to keep monitor geometry and HiDPI units consistent.
SCRIPT = "(() => { 'use strict';\n let placement=0;\n" + _LINUX_LAYOUT + r"""
  const orb=document.getElementById('summon');
  if(!orb)return;
  window.__kwNativeReport=()=>{old='';layout();};
  window.__kwNativeAnchor=(n,x,y,mx,my,rail)=>{
    if(!Number.isSafeInteger(n)||n<=placement||!['left','right'].includes(x)||!['top','bottom'].includes(y)||
      !Number.isFinite(mx)||!Number.isFinite(my)||mx<0||my<0||mx>388||my>540||
      !Number.isSafeInteger(rail)||rail<0||rail>340)return;
    placement=n;
    document.body.dataset.kwLinuxAnchor='true';
    document.body.dataset.kwX=x;document.body.dataset.kwY=y;
    document.body.style.setProperty('--kw-anchor-x',mx+'px');
    document.body.style.setProperty('--kw-anchor-y',my+'px');
    document.body.dataset.kwRail=String(rail);
    // Direct native-owned element geometry also survives a stylesheet
    // load delay. No content, transform or interactive target is invented.
    const dock=document.getElementById('dock');
    if(dock){
      dock.style.setProperty('left',x==='left'?mx+'px':'auto','important');
      dock.style.setProperty('right',x==='right'?mx+'px':'auto','important');
      dock.style.setProperty('top',y==='top'?my+'px':'auto','important');
      dock.style.setProperty('bottom',y==='bottom'?my+'px':'auto','important');
    }
    window.dispatchEvent(new Event('xukong-native-anchor-reflow'));
    old='';layout();sched();
  };
  let p=null, suppress=false, dragSerial=0;
  const post=(op,e,serial)=>webkit.messageHandlers.xukongPetMove.postMessage(
    JSON.stringify([op,serial,e.screenX,e.screenY,e.clientX,e.clientY]));
  orb.addEventListener('pointerdown',e=>{
    if(!e.isTrusted||!e.isPrimary||e.button!==0)return;
    p={id:e.pointerId,x:e.screenX,y:e.screenY,drag:false,serial:++dragSerial};
    suppress=false;orb.setPointerCapture(e.pointerId);post('begin',e,p.serial);
  });
  orb.addEventListener('pointermove',e=>{
    if(!p||!e.isTrusted||e.pointerId!==p.id||!(e.buttons&1))return;
    if(!p.drag&&Math.hypot(e.screenX-p.x,e.screenY-p.y)<7)return;
    p.drag=true;orb.dataset.drag='dragging';post('move',e,p.serial);
  });
  const end=e=>{
    if(!p||e.pointerId!==p.id||!e.isTrusted)return;
    suppress=p.drag;const serial=p.serial;p=null;delete orb.dataset.drag;post('end',e,serial);
  };
  orb.addEventListener('pointerup',end);orb.addEventListener('lostpointercapture',end);
  orb.addEventListener('pointercancel',end);
  orb.addEventListener('click',e=>{if(suppress&&e.detail>0){suppress=false;e.preventDefault();e.stopImmediatePropagation();}},true);
  // An opacity-zero mapped view may throttle a requestAnimationFrame.
  // The native startup may request this same exact DOM read again.
  window.__kwNativeReport();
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
    monitor=initial_monitor(disp,screen)
    work=monitor.get_workarea()
    width,height=min(388,work.width-16),min(540,work.height-16)
    if width<210 or height<200:raise RuntimeError('桌面工作区太小，无法显示原浮球和面板。')
    window.set_default_size(width,height)
    # The first actual orb rectangle establishes the centered placement.
    # No lower-corner flash or rectangular hit region while it is pending.
    window.set_opacity(0)
    window.move(work.x+(work.width-width)//2,work.y+(work.height-height)//2)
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
    position=PlacementEpoch();orb_box=None;desired_center=None;desired_work=work_tuple(work);revealed=False
    last_areas=();last_drag=0;settle=False
    layout_frames=0;startup_stage='await_layout';last_probe=0.0;probes=0
    def fail(reason):
        if not failure:failure.append(reason)
        window.destroy()
        return False
    def apply_frame(frame):
        nonlocal layout_ready,regions,focus_regions
        action=position.request(frame)
        if action=='waiting':return False
        if action in ('same','move'):
            # Same measured local layout: the native input shape translates
            # with its own window, without a browser reflow.
            if action=='move':window.move(frame.x,frame.y)
            return True
        layout_ready=False;regions=focus_regions=()
        shape.set(xid)  # old hit rectangles must never survive a reflow
        # Do NOT jump the carrier while the actual orb still occupies its
        # old CSS rectangle. Wait for the new exact-epoch layout; pointer
        # moves in the meantime replace desired_center, not this request.
        view.run_javascript('window.__kwNativeAnchor?.('+','.join(json.dumps(v) for v in
            (position.number,frame.horizontal,frame.vertical,frame.margin_x,frame.margin_y,frame.rail))+')',None,None,None)
        return True
    def plan(box,allocation,*,settled=False):
        return motion_orb_frame(desired_work,desired_center,box,allocation,position.frame,last_areas,settled=settled)
    def layout(manager,result):
        nonlocal layout_ready,regions,focus_regions,orb_box,desired_center,desired_work,layout_frames,startup_stage,last_areas,settle
        if not xid or not local_page(view.get_uri(),server.origin):return
        message=result.get_js_value().to_string()
        layout_frames=min(999,layout_frames+1)
        try:
            raw=json.loads(message)
            # A late old orientation/resize is not authority over the current input shape.
            if not isinstance(raw,dict) or raw.get('placement')!=position.number:return
        except (ValueError,TypeError):return
        parsed=validated_linux_layout(message,position.number);a=view.get_allocation()
        if parsed is None or abs(a.width-parsed[0][0])>1 or abs(a.height-parsed[0][1])>1:
            startup_stage='invalid_layout' if parsed is None else 'allocation_mismatch'
            regions=focus_regions=();layout_ready=False;shape.set(xid);return
        data,focus,box=parsed;orb_box=box;last_areas=data[2]
        pending=position.waiting
        position.acknowledge(position.number)
        if desired_center is None:
            l,t,w,h=desired_work;desired_center=(l+w/2,t+h/2)
            target=plan(box,(a.width,a.height))
            if target is None:return fail('当前工作区不足以安全居中显示浮球和快捷区域。')
            startup_stage='anchor_requested';apply_frame(target);return
        expected=position.frame
        if expected is not None:
            allocation=(a.width,a.height)
            target=plan(box,allocation,settled=settle)
            settle=False
            if target is not None and _layout_key(target)!=_layout_key(expected):
                # A newer pointer position may already require a further
                # anchor. First place this *confirmed* box as close as the
                # actual bounded carrier can reach (never the old box).
                if pending and revealed and allocation==(expected.width,expected.height):
                    reached=measured_orb_frame(desired_work,desired_center,box,expected,nearest=True)
                    if reached is not None:window.move(reached.x,reached.y);position.frame=reached
                startup_stage='anchor_reflow';apply_frame(target);return
            if abs(data[0]-expected.width)>1 or abs(data[1]-expected.height)>1:
                startup_stage='allocation_mismatch';return
            # The exact new CSS box is now known. Translate its real center
            # to the latest requested pointer target, never the old reflow's
            # target. If actual CSS cannot fit precisely, use the nearest
            # valid carrier position; startup still verifies exact centering.
            measured=measured_orb_frame(desired_work,desired_center,box,expected,nearest=True)
            if measured is None:return
            if measured!=expected or pending:window.move(measured.x,measured.y)
            position.frame=measured
        startup_stage='layout_current'
        regions=data[2];focus_regions=tuple(regions[i] for i in focus)
        if revealed:shape.set(xid,regions,view.get_scale_factor())
        layout_ready=True
    def move(manager,result):
        nonlocal drag,desired_center,desired_work,last_drag,settle
        if not xid or not local_page(view.get_uri(),server.origin):return
        try:
            s=result.get_js_value().to_string()
            if len(s)>180:return
            op,serial,x,y,cx,cy=json.loads(s)
            if type(serial) is not int or not 0<serial<2**53:return
            if not all(type(n) in (float,int) and math.isfinite(n) and abs(n)<=65535 for n in (x,y,cx,cy)):return
        except (TypeError,ValueError):return
        if op=='begin':
            if (serial<=last_drag or not revealed or not layout_ready or
                    position.waiting or orb_box is None or not hits(cx,cy,regions[:1])):return
            l,t,r,b=orb_box
            last_drag=serial;drag=(serial,(l+r)/2-cx,(t+b)/2-cy,False);settle=False
        elif drag is not None and serial==drag[0] and op=='end':
            moved=drag[3];drag=None
            if moved:
                # Re-open the surrounding briefing track only after actual
                # release, without moving the physical ball to another half.
                settle=True
                if not position.waiting and orb_box is not None:
                    a=view.get_allocation();target=plan(orb_box,(a.width,a.height),settled=True)
                    settle=False
                    if target is not None:apply_frame(target)
        elif op=='move' and drag is not None and serial==drag[0] and orb_box is not None:
            try:
                # Read only during this acknowledged own-orb drag. GDK and
                # monitor workareas use the same logical desktop coordinates.
                ptr=disp.get_default_seat().get_pointer();ptr_screen,px,py=ptr.get_position()
                if ptr_screen!=screen:return
                monitor_now=disp.get_monitor_at_point(px,py)
                if monitor_now is None:return
                candidate_work=work_tuple(monitor_now.get_workarea())
                candidate_center=(px+drag[1],py+drag[2])
                allocation=view.get_allocation()
                candidate=motion_orb_frame(candidate_work,candidate_center,orb_box,
                        (allocation.width,allocation.height),position.frame,last_areas)
            except (AttributeError,TypeError,ValueError,RuntimeError):return
            if candidate is not None:
                desired_work,desired_center=candidate_work,candidate_center
                drag=(*drag[:3],True)
                if not position.waiting:apply_frame(candidate)
    for handler,callback in [('xukongOverlayLayout',layout),('xukongPetMove',move)]:
        mgr.connect('script-message-received::'+handler,callback);mgr.register_script_message_handler(handler)
    mgr.add_style_sheet(Web.UserStyleSheet.new(ANCHOR_STYLE,Web.UserContentInjectedFrames.TOP_FRAME,
        Web.UserStyleLevel.USER,['http://127.0.0.1/*'],None))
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
        nonlocal revealed,last_probe,probes
        # Wait for an actual WM state and bounded interaction regions, rather
        # than claiming set_keep_above() or an ordinary rectangular webview is enough.
        above=bool(native.get_state() & Gdk.WindowState.ABOVE)
        expected=position.frame
        if layout_ready and above and expected is not None:
            x,y=window.get_position()
            if abs(x-expected.x)<=2 and abs(y-expected.y)<=2 and orb_box is not None:
                l,t,w,h=desired_work;ol,ot,or_,ob=orb_box
                # Initial focus is still disabled; expose only the first
                # actual centered orb with its own confirmed shaped region.
                if abs(x+(ol+or_)/2-(l+w/2))<=2 and abs(y+(ot+ob)/2-(t+h/2))<=2:
                    window.set_opacity(1);shape.set(xid,regions,view.get_scale_factor());revealed=True;return False
        now=time.monotonic()
        if now-since<12:
            # Bounded local startup probes: never a model, audio, screenshot or
            # global listener. Force the same DOM report if rAF is throttled.
            if probes<24 and now-last_probe>=.5 and local_page(view.get_uri(),server.origin):
                last_probe=now;probes+=1
                view.run_javascript('window.__kwNativeReport?.()',None,None,None)
            return True
        diagnostic=dict(stage=startup_stage,frames=layout_frames,probes=probes,
                        above=above,currentLayout=layout_ready,anchorRequested=expected is not None)
        if expected is not None:
            x,y=window.get_position();a=view.get_allocation()
            diagnostic['allocationDelta']=[min(4096,abs(a.width-expected.width)),min(4096,abs(a.height-expected.height))]
            diagnostic['positionDelta']=[min(4096,abs(x-expected.x)),min(4096,abs(y-expected.y))]
            if orb_box is not None:
                l,t,w,h=desired_work;ol,ot,or_,ob=orb_box
                diagnostic['centerDelta']=[min(4096,round(abs(x+(ol+or_)/2-(l+w/2)))),
                                           min(4096,round(abs(y+(ot+ob)/2-(t+h/2))))]
        if not above:return fail('窗口管理器未确认置顶，已关闭。'+json.dumps(diagnostic,separators=(',',':')))
        return fail('原生浮球尚未核实居中或有效点击区域，已关闭。'+json.dumps(diagnostic,separators=(',',':')))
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
