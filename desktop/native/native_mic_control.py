"""Original Linux mic control rendered/activated by the native owner.

Web content reserves the existing visual slot; it supplies neither an
activation nor a native click. Only this widget receives trusted GTK input.
Actual Capture facts, not a persisted consent or renderer flag, drive state.
"""
from dataclasses import dataclass
import math,time


@dataclass(frozen=True,slots=True)
class MicView:
    revision:int
    generation:int
    stage:str
    active:bool
    action:str|None
    hint:str
    asr_busy:bool=False
    notice:str|None=None
    @property
    def key(self):
        return self.revision,self.generation,self.stage,self.active,self.action
    @property
    def glyph(self):
        if self.stage in ("reviewing","starting","releasing"):return "pending"
        if self.stage=="release_unknown":return "unknown"
        return "on" if self.stage=="listening" and self.active else "off"
    def voice(self):
        stage={"listening":"instruction","reviewing":"starting","muted":"off"}.get(self.stage,self.stage)
        return dict(available=True,active=self.active,stage=stage,captureRevision=self.revision,
                    hint=self.hint,asrBusy=self.asr_busy,notice=self.notice)


_LISTENING_NOTICES={
    "host_unaccepted":"本句未被接纳；仍在聆听，可重新说。",
    "decoder_backlog":"语音转写队列已满，本句未进入队列；仍在聆听，可稍后重说。",
    "segment_unconfirmed":"本句音频片段未确认；仍在聆听，可重新说。",
    "asr_unconfirmed":"本句转写结果未确认；仍在聆听，可重新说。",
}


def project_native_mic(consent,controller):
    """Short local snapshot, no SQLite, model, OS prompt or renderer access."""
    with consent._lock:
        a=consent._active
        generation=consent._generation
        serial=consent._serial;busy=consent._busy is not None
        closed=consent._closed;unknown=consent._durable_unknown
        live_activation=a is not None and a.local_current() and not closed
    source=None;rev=1
    if controller is not None:
        with controller._control:
            rev=controller._revision;source=controller._source
            approval=controller._approval
        # A new activation may be in the short gap before its new source
        # is attached. Never show the prior generation as current capture.
        source_selected=approval.activation is a
    else:source_selected=False
    revision=serial+generation+rev
    actual=False;busy_asr=False
    if source is not None and source_selected and live_activation:
        try:
            actual=source.current(source._token) is True
            with source._cond:
                gate=source._reset_quiet
                busy_asr=source._stream_active is not None
                issue=getattr(source,"_stream_issue",None)
        except Exception:actual=False;gate=True;busy_asr=False;issue=None
        if actual and not gate:
            return MicView(revision,generation,"listening",True,"mute",
                "正在转写，仍在聆听。" if busy_asr else "正在聆听。",busy_asr,
                _LISTENING_NOTICES.get(issue) if type(issue) is str else None)
        if source.reason is None:
            return MicView(revision,generation,"starting",actual,"mute","正在开启或核对麦克风。")
    # An old source may still own its actual device/ASR worker; require
    # joined reader AND known physical release before a new native click.
    if source is not None:
        reason=source.reason;released=source.release_known;joined=source.join(0)
        if not joined:return MicView(revision,generation,"releasing",False,None,"正在核对本次麦克风释放。")
        if released is not True:return MicView(revision,generation,"release_unknown",False,None,"麦克风释放未核实，不能重新开启。")
        if reason=="temporary_mute" and not closed and not unknown and not live_activation and not busy:
            return MicView(revision,generation,"muted",False,"enable","麦克风已关闭。")
    if unknown:return MicView(revision,generation,"release_unknown",False,None,"持久撤权状态未确认，不能开启麦克风。")
    if live_activation:return MicView(revision,generation,"starting",False,"mute","正在开启麦克风。")
    if busy:return MicView(revision,generation,"reviewing",False,None,"正在核对本次授权。")
    return MicView(revision,generation,"off",False,None if closed else "enable","麦克风已关闭。")


def mic_slot(areas,index,focus):
    """A layout slot only. No activation can be derived from this value."""
    if type(index) is not int:return None
    if index==-1:return ()
    if not 0<index<len(areas) or index in focus:return None
    a=areas[index];l,t,r,b,radius=a
    w,h=r-l,b-t
    # Original compact 28 x 26 or original larger 49 x 48 shortcut.
    # A layout cannot make an arbitrarily large microphone hit surface.
    if not ((26<=w<=30 and 24<=h<=28) or (47<=w<=51 and 46<=h<=50)):
        return None
    for k,other in enumerate(areas):
        if k==index:continue
        x,y,x2,y2,_=other
        if min(r,x2)>max(l,x) and min(b,y2)>max(t,y):return None
    return a


class NativeMicGesture:
    """One press/release on actual native target and exact current state."""
    def __init__(self):
        self.pending=None;self.blocked=False
        self.key_last=None;self.key_needs_release=None
    def invalidate(self):
        # Stale keyboard/pointer pairs never resume after focus/layout loss.
        if self.pending is not None and self.pending[0]!="pointer":
            self.key_needs_release=self.pending[:2]
        self.pending=None;self.blocked=False
    def press(self,kind,device,window,event_time,inside,slot,state):
        if kind!="pointer":
            last=self.key_last
            self.key_last=(kind,device,event_time)
            # GTK3 can report auto-repeat as synthetic release/press pairs.
            # Do not let one held key toggle the new microphone state.
            if (self.key_needs_release is not None and (self.key_needs_release[0]==kind and self.key_needs_release[1] is device)
                    or last is not None and last[0]==kind and last[1] is device
                       and type(event_time) is int and type(last[2]) is int
                       and ((event_time-last[2])%(2**32))<350):
                self.pending=None;self.blocked=True;return False
        if self.pending is not None or self.blocked:
            self.pending=None;self.blocked=True;return False
        if (kind not in ("pointer","Return","KP_Enter","space") or device is None or window is None
                or type(event_time) is not int or not 0<event_time<2**32
                or inside is not True or slot is None or type(state) is not MicView
                or state.action not in ("enable","mute")):return False
        self.pending=(kind,device,window,event_time,slot,state.key)
        return True
    def release(self,kind,device,window,event_time,inside,slot,state):
        p=self.pending;blocked=self.blocked;self.pending=None;self.blocked=False
        if kind!="pointer":
            self.key_last=(kind,device,event_time)
            if self.key_needs_release is not None and (self.key_needs_release[0]==kind and self.key_needs_release[1] is device):
                self.key_needs_release=None;return None
        if (p is None or blocked or type(state) is not MicView or inside is not True
                or type(event_time) is not int or not 0<event_time<2**32):return None
        if (p[0]!=kind or p[1] is not device or p[2] is not window or p[4]!=slot
                or p[5]!=state.key or not 0<=((event_time-p[3])%(2**32))<=3000):return None
        return state.action if state.action in ("enable","mute") else None


_MIC_CSS=b"""
#kouwen-native-mic { padding:0; margin:0; min-width:0; min-height:0;
 border:1px solid #d4c9b9; border-radius:14px; color:#3e3733;
 background-image:linear-gradient(145deg,#fffdfa,#f4efe6); box-shadow:none; }
#kouwen-native-mic.kw-on { color:#805821; border-color:#c29a55;
 background-image:linear-gradient(145deg,#fff8e8,#f4e4c3); }
#kouwen-native-mic.kw-pending, #kouwen-native-mic.kw-unknown { color:#776c63; }
#kouwen-native-mic.kw-compact { border:0; border-radius:8px; background-image:none; background-color:transparent; }
#kouwen-native-mic.kw-compact:hover {background-color:rgba(253,251,249,.24);}
#kouwen-native-mic:focus {outline-style:solid;outline-width:2px;outline-color:#c29a55;}
#kouwen-native-mic.kw-contrast {color:@theme_fg_color;background-image:none;background-color:@theme_bg_color;border:1px solid @theme_fg_color;}
"""


class NativeMicButton:
    """A single actual visible GTK widget in the original mic layout slot."""
    def __init__(self,Gtk,Gdk,window,view,overlay,actions,state,local_page,hits):
        self.Gtk,self.Gdk=Gtk,Gdk
        self.window,self.view=window,view
        self.actions,self.state,self.local_page,self.hits=actions,state,local_page,hits
        self.gesture=NativeMicGesture();self.slot=None;self.shown=False;self.view_state=None
        self.invalid_since=None;self.muted_missing=False
        button=self.button=Gtk.Button();button.set_name("kouwen-native-mic")
        button.set_no_show_all(True);button.set_can_focus(True)
        button.set_focus_on_click(False)
        button.set_direction(Gtk.TextDirection.LTR)
        button.set_halign(Gtk.Align.START);button.set_valign(Gtk.Align.START)
        cs=button.get_style_context();css=Gtk.CssProvider();css.load_from_data(_MIC_CSS)
        cs.add_provider(css,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.css=css
        try:
            theme=Gtk.Settings.get_default().get_property("gtk-theme-name")
            if "highcontrast" in theme.lower():cs.add_class("kw-contrast")
        except Exception:pass
        drawing=self.drawing=Gtk.DrawingArea();drawing.set_size_request(1,1)
        drawing.set_hexpand(True);drawing.set_vexpand(True)
        drawing.set_halign(Gtk.Align.FILL);drawing.set_valign(Gtk.Align.FILL)
        button.add(drawing);drawing.connect("draw",self._draw);drawing.show()
        overlay.add_overlay(button);overlay.set_overlay_pass_through(button,False)
        button.connect("button-press-event",lambda w,e:self._event(e,"pointer",True))
        button.connect("button-release-event",lambda w,e:self._event(e,"pointer",False))
        button.connect("key-press-event",lambda w,e:self._event(e,"key",True))
        button.connect("key-release-event",lambda w,e:self._event(e,"key",False))
        button.connect("focus-out-event",lambda *_:(self.gesture.invalidate(),False)[1])
        window.connect("focus-out-event",lambda *_:(self.gesture.invalidate(),False)[1])
        # There is deliberately NO clicked signal handler. Synthetic
        # Gtk/Button activation cannot mint a microphone activation.
        button.hide()

    def _draw(self,widget,cr):
        # Exact original mic SVG silhouette (16px viewBox, same slash and
        # dash). The existing compact/wide geometry and palette are reused.
        s=self.view_state
        if s is None:return False
        w,h=widget.get_allocated_width(),widget.get_allocated_height()
        size=16 if self.slot is None or self.slot[2][2]-self.slot[2][0]<=32 else 25
        scale=min(size,w,h)/16
        cr.save();cr.translate((w-16*scale)/2,(h-16*scale)/2);cr.scale(scale,scale)
        color=self.button.get_style_context().get_color(self.button.get_state_flags())
        cr.set_source_rgba(color.red,color.green,color.blue,color.alpha)
        cr.set_line_width(1.55 if size==16 else 1.65);cr.set_line_cap(1);cr.set_line_join(1)
        if s.glyph in ("pending","unknown"):cr.set_dash([2.2,1.5])
        cr.new_sub_path();cr.arc(8,4,2.5,math.pi,2*math.pi);cr.line_to(10.5,7.6)
        cr.arc(8,7.6,2.5,0,math.pi);cr.close_path();cr.stroke()
        cr.move_to(3.4,7.6);cr.line_to(3.4,8.15);cr.arc_negative(8,8.15,4.6,math.pi,0)
        cr.line_to(12.6,7.6);cr.move_to(8,12.8);cr.line_to(8,15)
        cr.move_to(5.8,15);cr.line_to(10.2,15);cr.stroke()
        if s.glyph=="off":
            cr.set_dash([]);cr.set_line_width(1.8);cr.move_to(2.4,2.4);cr.line_to(13.6,13.6);cr.stroke()
        cr.restore();return False

    def update_layout(self,placement,area,revealed):
        if not area or not revealed:self.hide_slot();return
        l,t,r,b,radius=area
        geom=(math.ceil(l),math.ceil(t),math.floor(r),math.floor(b))
        if geom[2]<=geom[0] or geom[3]<=geom[1]:self.hide_slot();return
        slot=(placement,tuple(area),geom)
        if self.slot!=slot:
            self.gesture.invalidate();self.slot=slot
            x,y,right,bottom=geom
            self.button.set_margin_start(x);self.button.set_margin_top(y)
            self.button.set_size_request(right-x,bottom-y)
            cs=self.button.get_style_context()
            if right-x<=32:cs.add_class("kw-compact")
            else:cs.remove_class("kw-compact")
        self.invalid_since=None;self.muted_missing=False
        self.refresh()

    def hide_slot(self):
        if self.slot is not None:self.gesture.invalidate()
        self.slot=None
        self.button.hide();self.shown=False
        if self.invalid_since is None:self.invalid_since=time.monotonic()

    def _allocated(self):
        if self.slot is None or not self.button.get_visible():return False
        x,y,r,b=self.slot[2]
        try:
            xy=self.button.translate_coordinates(self.view,0,0)
            if len(xy)==3:
                if xy[0] is not True:return False
                xy=xy[1:]
            return (len(xy)==2 and abs(xy[0]-x)<=1 and abs(xy[1]-y)<=1
                    and abs(self.button.get_allocated_width()-(r-x))<=1
                    and abs(self.button.get_allocated_height()-(b-y))<=1)
        except (AttributeError,TypeError,ValueError,RuntimeError):return False

    def refresh(self):
        s=self.state()
        if type(s) is not MicView or not self.local_page():
            self.hide_slot();return True
        if self.slot is None:
            if (s.action=="mute" and self.invalid_since is not None and not self.muted_missing
                    and time.monotonic()-self.invalid_since>.75):
                self.muted_missing=True;self.actions["mute"]()
            return True
        if self.view_state!=s:
            previous=self.view_state;self.view_state=s
            # Text/hint or ASR busy alone is not a change of action.
            if previous is not None and previous.key!=s.key:self.gesture.invalidate()
            cs=self.button.get_style_context()
            for cls in ("kw-on","kw-off","kw-pending","kw-unknown"):cs.remove_class(cls)
            cs.add_class("kw-"+s.glyph)
            title=("开启麦克风" if s.action=="enable" else "暂停麦克风" if s.action=="mute" else s.hint)
            self.button.set_tooltip_text(s.notice or title)
            accessible=self.button.get_accessible()
            if accessible is not None:accessible.set_name(title);accessible.set_description(s.hint)
            self.button.set_sensitive(s.action is not None)
            self.drawing.queue_draw()
        if not self.shown:
            self.drawing.show();self.button.show();self.shown=True
        return True

    def _current_event(self,event,kind,pressed):
        Gdk,Gtk=self.Gdk,self.Gtk
        current=Gtk.get_current_event()
        if current is None:return None
        target=Gtk.get_event_widget(current)
        if target is not self.button and (target is None or not target.is_ancestor(self.button)):return None
        et=(Gdk.EventType.BUTTON_PRESS if pressed else Gdk.EventType.BUTTON_RELEASE) if kind=="pointer" else (
            Gdk.EventType.KEY_PRESS if pressed else Gdk.EventType.KEY_RELEASE)
        if (event.get_event_type()!=et or current.get_event_type()!=et or event.send_event!=0 or current.send_event!=0
                or event.get_time()!=current.get_time() or event.get_time()<=0 or event.get_window() is None
                or current.get_window() is not event.get_window() or event.get_source_device() is None
                or current.get_source_device() is not event.get_source_device()):return None
        if kind=="pointer":
            if event.get_button()!=(True,1) or current.get_button()!=(True,1):return None
            xy=event.get_root_coords()
            if len(xy)==3:
                if xy[0] is not True:return None
                xy=xy[1:]
            if len(xy)!=2:return None
            x,y=self.window.get_position();inside=self.hits(xy[0]-x,xy[1]-y,(self.slot[1],))
        else:
            key=event.get_keyval();ck=current.get_keyval()
            if key!=ck or not key[0] or not self.button.has_focus():return None
            kind=Gdk.keyval_name(key[1]);inside=kind in ("Return","KP_Enter","space")
        return kind,event.get_source_device(),event.get_window(),event.get_time(),inside

    def _event(self,event,kind,pressed):
        try:
            if not self.local_page() or not self._allocated():
                self.gesture.invalidate();return False
            fields=self._current_event(event,kind,pressed)
            if fields is None:self.gesture.invalidate();return False
            s=self.state()
            if pressed:
                self.gesture.press(*fields,(self.slot,self.window.get_position()),s);return False
            action=self.gesture.release(*fields,(self.slot,self.window.get_position()),s)
            if action is None:return False
            self.actions[action]()
            # The original Host projects any explicit enable failure in
            # its local voice status. No second modal after native cancel.
            self.refresh()
            return True
        except (AttributeError,TypeError,ValueError,RuntimeError):
            self.gesture.invalidate();return False

    def close(self):
        self.gesture.invalidate()
        self.button.hide()
        self.button.get_style_context().remove_provider(self.css)
