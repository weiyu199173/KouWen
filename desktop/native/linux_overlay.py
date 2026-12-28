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


def _allocated_axis(low,extent,center,orb,allocated):
    """Keep the *actual* nonresizable GTK carrier inside its monitor."""
    if not 0<orb+2*ANCHOR_MARGIN<=allocated<=extent:return None
    high=low+extent;half=orb/2
    center=max(low+ANCHOR_MARGIN+half,min(high-ANCHOR_MARGIN-half,center))
    near_low=center<low+extent/2
    ideal=center-(half+ANCHOR_MARGIN if near_low else allocated-half-ANCHOR_MARGIN)
    origin=max(low,min(high-allocated,round(ideal)))
    margin=center-origin-half if near_low else origin+allocated-center-half
    return origin,'low' if near_low else 'high',center,margin


def allocated_orb_frame(work,center,orb,allocation):
    """Reposition inside the confirmed carrier, not a wished-for resize.

    Nonresizable Gtk3 may retain 388x540 despite resize(388,492); adjust
    the inner anchor margin when the full carrier cannot follow the orb.
    """
    try:
        l,t,w,h=work;cx,cy=center;ow,oh=orb;aw,ah=allocation
        values=(l,t,w,h,cx,cy,ow,oh,aw,ah)
        if any(type(v) not in (int,float) or not math.isfinite(v) or abs(v)>65535 for v in values):return None
        if any(type(v) is not int for v in (l,t,w,h,aw,ah)) or not 210<=aw<=388 or not 200<=ah<=540:return None
        x=_allocated_axis(l,w,cx,ow,aw);y=_allocated_axis(t,h,cy,oh,ah)
        if x is None or y is None:return None
        rail=max(0,min(340,math.floor(ah-y[3]-oh-8)))
        return OrbFrame(x[0],y[0],aw,ah,'left' if x[1]=='low' else 'right',
                        'top' if y[1]=='low' else 'bottom',x[2],y[2],x[3],y[3],rail)
    except (ValueError,TypeError):return None


def measured_orb_frame(work,target,box,frame):
    """Reconcile real local CSS center while retaining the entire carrier."""
    l,t,w,h=work;cx,cy=target;ol,ot,or_,ob=box
    halfw=(or_-ol)/2;halfh=(ob-ot)/2
    cx=max(l+ANCHOR_MARGIN+halfw,min(l+w-ANCHOR_MARGIN-halfw,cx))
    cy=max(t+ANCHOR_MARGIN+halfh,min(t+h-ANCHOR_MARGIN-halfh,cy))
    x=round(cx-(ol+or_)/2);y=round(cy-(ot+ob)/2)
    if not(l<=x<=l+w-frame.width and t<=y<=t+h-frame.height):return None
    return OrbFrame(x,y,frame.width,frame.height,frame.horizontal,frame.vertical,cx,cy,
                    frame.margin_x,frame.margin_y,frame.rail)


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


def native_first_pointer_event(Gtk,Gdk,gesture,view,*,pressed):
    """Current own-window GTK pointer witness, not proof of human identity."""
    try:
        event=gesture.get_last_event(gesture.get_current_sequence())
        current=Gtk.get_current_event()
        expected_type=Gdk.EventType.BUTTON_PRESS if pressed else Gdk.EventType.BUTTON_RELEASE
        target=Gtk.get_event_widget(current) if current is not None else None
        if (event is None or current is None or event.get_event_type()!=expected_type
                or current.get_event_type()!=expected_type or event.send_event!=0 or current.send_event!=0
                or event.get_button()!=current.get_button() or event.get_button()!=(True,1)
                or not 0<event.get_time()<2**32 or event.get_time()!=current.get_time()
                or event.get_window() is None or current.get_window() is not event.get_window()
                or event.get_source_device() is None or current.get_source_device() is not event.get_source_device()
                or not(target is view or target is not None and target.is_ancestor(view))):return None
        return event
    except Exception:return None


def native_first_release_matches(press,event,*,placement,slot,position,x,y):
    # Same exact source device/window/geometry after the captured, one-use
    # native press. No delayed action after layout/drag/focus retirement.
    try:
        kind,device,gwindow,then,place,original,pos=press
        return (kind in ("text","stop") and event is not None
                and event.get_source_device() is device and event.get_window() is gwindow
                and (event.get_time()-then)%(2**32)<=2000 and placement==place
                and original==slot and tuple(position)==tuple(pos) and hits(x,y,(original,)))
    except (AttributeError,TypeError,ValueError,RuntimeError):return False


def validated_native_first_layout(message,placement,*,native_mic):
    # Same original bounded hit layout. The renderer only proposes the
    # existing keyboard / Stop geometry; not a task or interaction grant.
    try:
        if not isinstance(message,str) or len(message)>2480:return None
        obj=json.loads(message)
        if type(obj) is not dict or "nativeKeyboard" not in obj or "nativeStop" not in obj:return None
        keyboard=obj.pop("nativeKeyboard");stop=obj.pop("nativeStop")
        if native_mic:
            pair=validated_native_mic_layout(json.dumps(obj),placement)
            if pair is None:return None
            parsed,mic=pair
        else:
            parsed=validated_linux_layout(json.dumps(obj),placement);mic=None
            if parsed is None:return None
        areas=parsed[0][2];focus=parsed[1]
        def slot(index,kind):
            if index==-1:return ()
            if type(index) is not int or not 0<index<len(areas):return None
            a=areas[index];l,t,r,b,_=a;w,h=r-l,b-t
            if kind=="keyboard":
                if index not in focus or not ((26<=w<=30 and 24<=h<=28) or (47<=w<=51 and 46<=h<=50)):return None
            elif index in focus or not (22<=w<=140 and 20<=h<=52):return None
            for i,q in enumerate(areas):
                if i!=index and min(r,q[2])>max(l,q[0]) and min(b,q[3])>max(t,q[1]):return None
            return a
        k=slot(keyboard,"keyboard");z=slot(stop,"stop")
        # Invalid proposed button slots are not authority; retain the safe
        # original right-click menu, without inventing hit geometry.
        return parsed,mic,k or (),z or ()
    except (ValueError,TypeError):return None


def validated_native_mic_layout(message,placement):
    from .native_mic_control import mic_slot
    try:
        if not isinstance(message,str) or len(message)>2400:return None
        obj=json.loads(message)
        if type(obj) is not dict or "nativeMic" not in obj:return None
        index=obj.pop("nativeMic")
        parsed=validated_linux_layout(json.dumps(obj),placement)
        if parsed is None:return None
        slot=mic_slot(parsed[0][2],index,parsed[1])
        if slot is None:return parsed,()
        return parsed,slot
    except (ValueError,TypeError):return None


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
  let p=null, suppress=false;
  const post=(op,e)=>webkit.messageHandlers.xukongPetMove.postMessage(
    JSON.stringify([op,e.screenX,e.screenY,e.clientX,e.clientY]));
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
  // An opacity-zero mapped view may throttle a requestAnimationFrame.
  // The native startup may request this same exact DOM read again.
  window.__kwNativeReport();
})();"""


_MIC_ENTRY="return [{area:[l,t,r,end,radius],focus:['panel','pet-keyboard'].includes(node.id)}];"
_MIC_ROW="orb:q?[q.left,q.top,q.right,q.bottom]:null});"
assert SCRIPT.count(_MIC_ENTRY)==1 and SCRIPT.count(_MIC_ROW)==1
NATIVE_MIC_SCRIPT=SCRIPT.replace(_MIC_ENTRY,
    "return [{area:[l,t,r,end,radius],focus:['panel','pet-keyboard'].includes(node.id),mic:node.id==='voice'}];").replace(
    _MIC_ROW,"orb:q?[q.left,q.top,q.right,q.bottom]:null,nativeMic:entries.findIndex(e=>e.mic)});")
# The renderer reserves exactly the same DOM geometry; it draws no second
# mic and cannot receive pointer activation at that slot.
NATIVE_MIC_PLACEHOLDER="#voice{opacity:0!important;pointer-events:none!important}"


def _native_first_script(script):
    entry=_MIC_ENTRY if _MIC_ENTRY in script else "return [{area:[l,t,r,end,radius],focus:['panel','pet-keyboard'].includes(node.id),mic:node.id==='voice'}];"
    assert script.count(entry)==1
    script=script.replace(entry,entry.replace("}];",",keyboard:node.id==='pet-keyboard',firstStop:node.id==='stop'}];"))
    row=_MIC_ROW if _MIC_ROW in script else "orb:q?[q.left,q.top,q.right,q.bottom]:null,nativeMic:entries.findIndex(e=>e.mic)});"
    assert script.count(row)==1
    return script.replace(row,row.replace("});",",nativeKeyboard:entries.findIndex(e=>e.keyboard),nativeStop:entries.findIndex(e=>e.firstStop)});"))

NATIVE_FIRST_PLACEHOLDER="#pet-keyboard,#stop{pointer-events:none!important}"

def scoped_script(origin,*,native_mic=False,native_first=False):
    # WebKitGTK's extension-style URL patterns do not reliably match an
    # explicit ephemeral port. Use the real top document's origin (port
    # included) before attaching even an observer or a pointer listener.
    if not local_origin(origin):
        raise ValueError('not the current loopback Host')
    script=NATIVE_MIC_SCRIPT if native_mic else SCRIPT
    if native_first:script=_native_first_script(script)
    return ("if(window===window.top && location.origin===" + json.dumps(origin) +
            " && location.pathname==='/' && !location.search) {\n" + script + "\n}")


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
    if (getattr(core,"voice",None) is None and continuous is None
            and getattr(core,"_interaction_consent",None) is None):return None
    first_load=True

    def mute(*_):
        invalidate=getattr(core,"invalidate_native_text_gesture",None)
        if callable(invalidate):invalidate()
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
    core=getattr(server,"core",None)
    mute_voice=bind_voice_lifecycle(core,window,view,Web.LoadEvent.STARTED)
    selected=getattr(core,"native_interaction_actions",None)
    interaction_actions=selected(native_async=True) if callable(selected) else None
    native_user=getattr(core,"native_first_user_actions",None)
    first_actions=native_user() if callable(native_user) else None
    mic_state=getattr(core,"native_interaction_mic_view",None)
    native_mic=None;mic_overlay=None;mic_area=None
    if interaction_actions is not None and callable(mic_state) and mic_state() is not None:
        from .native_mic_control import NativeMicButton
        mic_overlay=Gtk.Overlay()
        mic_overlay.add(view)
        native_mic=NativeMicButton(Gtk,Gdk,window,view,mic_overlay,interaction_actions,mic_state,
                                   lambda:local_page(view.get_uri(),server.origin),hits)
    if risk_qa is not None:risk_qa.bind(server,window,view,GLib)
    shape=InputShape(disp.get_name());xid=None;drag=None;layout_ready=False;regions=();focus_regions=();failure=[]
    placement=0;expected=None;orb_box=None;desired_center=None;desired_work=work_tuple(work);revealed=False
    first_key_area=first_stop_area=();first_pending=None
    layout_frames=0;startup_stage='await_layout';last_probe=0.0;probes=0
    def fail(reason):
        if not failure:failure.append(reason)
        window.destroy()
        return False
    def apply_frame(frame):
        nonlocal placement,expected,layout_ready,regions,focus_regions,mic_area,first_key_area,first_stop_area,first_pending
        if expected==frame:return True
        first_pending=None
        if expected is not None and (expected.width,expected.height,expected.horizontal,expected.vertical,
                expected.margin_x,expected.margin_y,expected.rail)==(
                frame.width,frame.height,frame.horizontal,frame.vertical,frame.margin_x,frame.margin_y,frame.rail):
            # Same local layout: the native input region translates with its
            # own window. No asynchronous reflow or loss of the pointer grab.
            if native_mic is not None:native_mic.gesture.invalidate()
            expected=frame;window.move(frame.x,frame.y);return True
        expected=frame;placement+=1;layout_ready=False;regions=focus_regions=()
        first_key_area=first_stop_area=()
        if native_mic is not None:mic_area=None;native_mic.hide_slot()
        shape.set(xid)  # old translated hit rectangles must never survive a reflow
        # Frame dimensions came from the real allocation, so no fictitious
        # acknowledgement or resize of the nonresizable GTK window.
        window.move(frame.x,frame.y)
        view.run_javascript('window.__kwNativeAnchor?.('+','.join(json.dumps(v) for v in
            (placement,frame.horizontal,frame.vertical,frame.margin_x,frame.margin_y,frame.rail))+')',None,None,None)
        return True
    def recenter(box,allocation):
        ow,oh=box[2]-box[0],box[3]-box[1]
        return allocated_orb_frame(desired_work,desired_center,(ow,oh),allocation)
    def layout(manager,result):
        nonlocal layout_ready,regions,focus_regions,orb_box,desired_center,desired_work,layout_frames,startup_stage,mic_area,first_key_area,first_stop_area,first_pending
        if not xid or not local_page(view.get_uri(),server.origin):return
        message=result.get_js_value().to_string()
        layout_frames=min(999,layout_frames+1)
        try:
            raw=json.loads(message)
            # A late old orientation/resize is not authority over the current input shape.
            if not isinstance(raw,dict) or raw.get('placement')!=placement:return
        except (ValueError,TypeError):return
        key_candidate=stop_candidate=()
        if first_actions is not None:
            values=validated_native_first_layout(message,placement,native_mic=native_mic is not None)
            parsed,mic_candidate,key_candidate,stop_candidate=values if values is not None else (None,None,(),())
        elif native_mic is not None:
            pair=validated_native_mic_layout(message,placement)
            parsed,mic_candidate=pair if pair is not None else (None,None)
        else:parsed=validated_linux_layout(message,placement);mic_candidate=None
        a=view.get_allocation()
        if parsed is None or abs(a.width-parsed[0][0])>1 or abs(a.height-parsed[0][1])>1:
            startup_stage='invalid_layout' if parsed is None else 'allocation_mismatch'
            if native_mic is not None:mic_area=None;native_mic.hide_slot()
            regions=focus_regions=();layout_ready=False;first_key_area=first_stop_area=();first_pending=None;shape.set(xid);return
        data,focus,box=parsed;orb_box=box
        if desired_center is None:
            l,t,w,h=desired_work;desired_center=(l+w/2,t+h/2)
            target=recenter(box,(a.width,a.height))
            if target is None:return fail('当前工作区不足以安全居中显示浮球和快捷区域。')
            startup_stage='anchor_requested';apply_frame(target);return
        if expected is not None:
            # The actual Gtk allocation, not the requested size, is authority.
            # A style/layout change can alter the real orb size; recompute
            # margins using that confirmed size before accepting the new shape.
            revised=recenter(box,(a.width,a.height))
            if revised is not None and (revised.width,revised.height,revised.horizontal,revised.vertical,
                    revised.margin_x,revised.margin_y,revised.rail)!=(expected.width,expected.height,
                    expected.horizontal,expected.vertical,expected.margin_x,expected.margin_y,expected.rail):
                startup_stage='anchor_reflow';apply_frame(revised);return
            if abs(data[0]-expected.width)>1 or abs(data[1]-expected.height)>1:
                startup_stage='allocation_mismatch';return
            measured=measured_orb_frame(desired_work,desired_center,box,expected)
            if measured is not None and measured!=expected:apply_frame(measured)
        startup_stage='layout_current'
        regions=data[2];focus_regions=tuple(regions[i] for i in focus)
        if (first_key_area,first_stop_area)!=(key_candidate,stop_candidate):first_pending=None
        first_key_area,first_stop_area=key_candidate,stop_candidate
        if revealed:shape.set(xid,regions,view.get_scale_factor())
        layout_ready=True
        if native_mic is not None:
            mic_area=mic_candidate
            native_mic.update_layout(placement,mic_area,revealed)
    def move(manager,result):
        nonlocal drag,desired_center,desired_work
        if not xid or not local_page(view.get_uri(),server.origin):return
        try:
            s=result.get_js_value().to_string()
            if len(s)>160:return
            op,x,y,cx,cy=json.loads(s)
            if not all(type(n) in (float,int) and math.isfinite(n) and abs(n)<=65535 for n in (x,y,cx,cy)):return
        except (TypeError,ValueError):return
        if op=='end':drag=None
        elif op=='begin':
            if not revealed or not layout_ready or orb_box is None or not hits(cx,cy,regions[:1]):return
            l,t,r,b=orb_box;drag=((l+r)/2-cx,(t+b)/2-cy)
        elif op=='move' and drag is not None and orb_box is not None:
            try:
                # Read only during this acknowledged own-orb drag. GDK and
                # monitor workareas use the same logical desktop coordinates.
                ptr=disp.get_default_seat().get_pointer();ptr_screen,px,py=ptr.get_position()
                if ptr_screen!=screen:return
                monitor_now=disp.get_monitor_at_point(px,py)
                if monitor_now is None:return
                candidate_work=work_tuple(monitor_now.get_workarea())
                candidate_center=(px+drag[0],py+drag[1])
                ow,oh=orb_box[2]-orb_box[0],orb_box[3]-orb_box[1]
                allocation=view.get_allocation()
                candidate=allocated_orb_frame(candidate_work,candidate_center,(ow,oh),
                    (allocation.width,allocation.height))
            except (AttributeError,TypeError,ValueError,RuntimeError):return
            if candidate is not None:
                desired_work,desired_center=candidate_work,candidate_center
                apply_frame(candidate)
    for handler,callback in [('xukongOverlayLayout',layout),('xukongPetMove',move)]:
        mgr.connect('script-message-received::'+handler,callback);mgr.register_script_message_handler(handler)
    mgr.add_style_sheet(Web.UserStyleSheet.new(ANCHOR_STYLE,Web.UserContentInjectedFrames.TOP_FRAME,
        Web.UserStyleLevel.USER,['http://127.0.0.1/*'],None))
    if native_mic is not None:
        mgr.add_style_sheet(Web.UserStyleSheet.new(NATIVE_MIC_PLACEHOLDER,Web.UserContentInjectedFrames.TOP_FRAME,
            Web.UserStyleLevel.USER,['http://127.0.0.1/*'],None))
    if first_actions is not None:
        mgr.add_style_sheet(Web.UserStyleSheet.new(NATIVE_FIRST_PLACEHOLDER,Web.UserContentInjectedFrames.TOP_FRAME,
            Web.UserStyleLevel.USER,['http://127.0.0.1/*'],None))
    mgr.add_script(Web.UserScript.new(scoped_script(server.origin,native_mic=native_mic is not None,native_first=first_actions is not None),Web.UserContentInjectedFrames.TOP_FRAME,
        Web.UserScriptInjectionTime.END,['http://127.0.0.1/*'],None))
    # A mapped transparent utility window must not take the user's keyboard.
    # Mutter/XWayland may also decline implicit focus on a normal click. Use
    # an actual local GTK primary-button event with its WM user timestamp;
    # never activate on a timer, JS message, mere motion, or global key grab.
    presses=Gtk.GestureMultiPress.new(view);presses.set_button(1)
    presses.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
    def cancel_first_press(*_):
        nonlocal first_pending
        first_pending=None
        return False
    window.connect("focus-out-event",cancel_first_press)
    presses.connect("stopped",cancel_first_press)
    def on_press(gesture,count,x,y):
        nonlocal first_pending
        first_pending=None
        if first_actions is not None and layout_ready and revealed and count==1 and local_page(view.get_uri(),server.origin):
            slot=first_key_area if first_key_area and hits(x,y,(first_key_area,)) else ()
            kind="text"
            if not slot and first_stop_area and hits(x,y,(first_stop_area,)):slot=first_stop_area;kind="stop"
            if slot:
                event=native_first_pointer_event(Gtk,Gdk,gesture,view,pressed=True)
                if event is not None:
                    first_pending=(kind,event.get_source_device(),event.get_window(),event.get_time(),placement,slot,window.get_position())
                    gesture.set_state(Gtk.EventSequenceState.CLAIMED)
                return
        # Only a genuine press on the explicit keyboard shortcut or a
        # visible full/compact panel requests focus. A collapsed orb,
        # transparent gaps and passive briefing bubbles never present us.
        if not hits(x,y,focus_regions):
            return
        ev=gesture.get_last_event(gesture.get_current_sequence())
        if ev is not None and ev.get_time():
            window.present_with_time(ev.get_time())
            view.grab_focus()
    def on_release(gesture,count,x,y):
        nonlocal first_pending
        p=first_pending;first_pending=None
        if (p is None or first_actions is None or not layout_ready or not revealed or count!=1
                or not local_page(view.get_uri(),server.origin)):return
        kind=p[0]
        event=native_first_pointer_event(Gtk,Gdk,gesture,view,pressed=False)
        actual=first_key_area if kind=="text" else first_stop_area
        if not native_first_release_matches(p,event,placement=placement,slot=actual,
                position=window.get_position(),x=x,y=y):return
        if kind=="text":open_native_keyboard()
        else:open_native_stop_menu(event)
    presses.connect('pressed',on_press)
    presses.connect('released',on_release)
    def show_local_view(js):
        if local_page(view.get_uri(),server.origin):
            view.run_javascript(js,None,None,None)
    def native_first_notice(message):
        if not local_page(view.get_uri(),server.origin) or not window.get_mapped():return
        d=Gtk.MessageDialog(transient_for=window,modal=True,destroy_with_parent=True,
                            message_type=Gtk.MessageType.INFO,buttons=Gtk.ButtonsType.CLOSE,text=message)
        try:d.run()
        finally:d.destroy()

    def open_native_keyboard():
        # This is reached only from an actual own-window GTK gesture (native
        # menu now, original keyboard shortcut can reuse this callback).
        # The original local renderer cannot mint the private text ticket.
        if first_actions is None or not local_page(view.get_uri(),server.origin):return
        ticket=first_actions["begin_text"]()
        if ticket is None:
            native_first_notice("首决策服务或本次授权尚未就绪；没有发送，也未开启麦克风。")
            return
        d=Gtk.Dialog(title="叩问 · 键盘输入",transient_for=window,modal=True,destroy_with_parent=True)
        d.add_button("取消",Gtk.ResponseType.CANCEL);d.add_button("发送",Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.OK)
        box=d.get_content_area();box.set_border_width(12)
        entry=Gtk.Entry();entry.set_max_length(2000);entry.set_activates_default(True)
        entry.set_placeholder_text("想让我帮你做什么？");entry.set_width_chars(30)
        box.pack_start(entry,True,True,0);d.show_all();entry.grab_focus()
        submitted=False;attempted=False
        try:
            if d.run()==Gtk.ResponseType.OK:
                text=entry.get_text();attempted=bool(text.strip())
                if attempted and local_page(view.get_uri(),server.origin):
                    def notify(accepted):
                        if not accepted:
                            def show():
                                native_first_notice("本次文字未被接纳；请核对当前服务或授权。")
                                return False
                            GLib.idle_add(show)
                    submitted=first_actions["submit_text"](ticket,text,notify) is True
        finally:
            entry.set_text("");d.destroy()
            if not submitted:first_actions["cancel_text"](ticket)
        if attempted and not submitted:
            native_first_notice("本次文字未被接纳；未发送，也未开启麦克风。")

    def do_native_stop(choice):
        if not local_page(view.get_uri(),server.origin):return
        result=first_actions["stop_choice"](choice)
        if result=="dsh_requested":
            native_first_notice("已请求阻断这条专业任务；原工作台是否停止仍以实际执行回执为准。")
        elif result!="computer_requested":
            native_first_notice("未确认这条任务的停止请求；没有替你停止其他任务。")
    def open_native_stop_menu(event):
        if first_actions is None or not local_page(view.get_uri(),server.origin):return
        choices=first_actions["stop_choices"]()
        if not choices:
            native_first_notice("当前没有可核验的电脑或专业任务停止目标。")
        elif len(choices)==1:do_native_stop(choices[0])
        else:
            menu=Gtk.Menu()
            for choice in choices:
                item=Gtk.MenuItem(label=choice.label)
                item.connect("activate",lambda *_,c=choice:do_native_stop(c));menu.append(item)
            menu.show_all();menu.attach_to_widget(window,None);menu.popup_at_pointer(event)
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
        if first_actions is not None and qa_menu:
            item=Gtk.MenuItem(label="键盘输入")
            item.connect("activate",lambda *_:open_native_keyboard());menu.append(item)
            for choice in first_actions["stop_choices"]():
                item=Gtk.MenuItem(label=choice.label)
                item.connect("activate",lambda *_,c=choice:do_native_stop(c));menu.append(item)
        if interaction_actions is not None and qa_menu:
            # Real native-right-click fallback while the mic icon's private
            # activation seam is being integrated. No WebKit/JS context
            # menu request can expose these new authorization callbacks.
            items=(("撤销持续交互授权","revoke"),) if native_mic is not None else (
                ("开启麦克风","enable"),("暂停麦克风","mute"),("撤销持续交互授权","revoke"))
            for title,action in items:
                item=Gtk.MenuItem(label=title)
                def use_native_scope(*_args,action=action):
                    if not local_page(view.get_uri(),server.origin):return
                    if interaction_actions[action]() is not True and action=="revoke":
                        d=Gtk.MessageDialog(transient_for=window,modal=True,
                            message_type=Gtk.MessageType.WARNING,buttons=Gtk.ButtonsType.CLOSE,
                            text="当前本机授权已阻断，持久撤销尚未确认。请再次撤销。")
                        try:d.run()
                        finally:d.destroy()
                item.connect("activate",use_native_scope);menu.append(item)
        elif mute_voice is not None and interaction_actions is None:
            item=Gtk.MenuItem(label='关闭本机语音')
            item.connect('activate',mute_voice);menu.append(item)
        item=Gtk.MenuItem(label='退出虚空叩问')
        item.connect('activate',lambda *_:window.destroy());menu.append(item);menu.show_all()
        menu.attach_to_widget(window,None);menu.popup_at_pointer(event)
        return True
    view.connect('context-menu',context_menu)
    if mute_voice is not None or risk_qa is not None or interaction_actions is not None:
        # Only the original own-window GTK right press can expose the QA
        # menu item; WebKit's context-menu signal always uses qa_menu=False.
        # A current native event is not proof of physical identity (XTEST).
        def qa_right_press(event):
            try:
                current=Gtk.get_current_event()
                target=Gtk.get_event_widget(current) if current is not None else None
                return ((risk_qa is not None or interaction_actions is not None) and local_page(view.get_uri(),server.origin) and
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
            if (risk_qa is not None or interaction_actions is not None) and qa_right_press(event):
                return context_menu(_view,None,event,None,qa_menu=True)
            if event.button==3:
                return context_menu(_view,None,event,None)
            return False
        view.connect('button-press-event',native_context)
    view.connect('web-process-terminated',lambda *_:fail('桌宠界面进程已退出，请手动重新打开。'))
    window.connect('destroy',lambda *_: Gtk.main_quit() if Gtk.main_level() else None)
    window.add(mic_overlay if mic_overlay is not None else view);window.realize();native=window.get_window()
    disp.sync();xid=native.get_xid();shape.set(xid) # initially click-through, even while loading
    window.show_all();view.load_uri(server.origin+'/#'+server.token)
    since=time.monotonic()
    def check():
        nonlocal revealed,last_probe,probes
        # Wait for an actual WM state and bounded interaction regions, rather
        # than claiming set_keep_above() or an ordinary rectangular webview is enough.
        above=bool(native.get_state() & Gdk.WindowState.ABOVE)
        if layout_ready and above and expected is not None:
            x,y=window.get_position()
            if abs(x-expected.x)<=2 and abs(y-expected.y)<=2 and orb_box is not None:
                l,t,w,h=desired_work;ol,ot,or_,ob=orb_box
                # Initial focus is still disabled; expose only the first
                # actual centered orb with its own confirmed shaped region.
                if abs(x+(ol+or_)/2-(l+w/2))<=2 and abs(y+(ot+ob)/2-(t+h/2))<=2:
                    window.set_opacity(1);shape.set(xid,regions,view.get_scale_factor());revealed=True
                    if native_mic is not None:native_mic.update_layout(placement,mic_area,True)
                    return False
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
    mic_timer=GLib.timeout_add(150,native_mic.refresh) if native_mic is not None else None
    signals=[GLib.unix_signal_add(GLib.PRIORITY_DEFAULT,n,lambda:(window.destroy(),False)[1])
             for n in (signal.SIGINT,signal.SIGTERM)]
    try:Gtk.main()
    finally:
        for source in [timer,*([mic_timer] if mic_timer is not None else []),*signals]:
            if GLib.MainContext.default().find_source_by_id(source):GLib.source_remove(source)
        try:
            if risk_qa is not None:risk_qa.close()
        finally:
            if native_mic is not None:native_mic.close()
            shape.close();Gtk.StyleContext.remove_provider_for_screen(screen,css)
            window.destroy()
    if failure:raise RuntimeError(failure[0])
