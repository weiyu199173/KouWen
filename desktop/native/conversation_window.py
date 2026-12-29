"""One independent GTK read-only window, fed by the original pet renderer.

There is no second Host poll, provider, profile, OS permission, keyboard
entry, or task control. Only the already-validated, current-session
conversation can be sampled while this window exists. All text is literal.
"""
import json
import re

from .vis_theme import gtk_common,gtk_priority,interface_theme,interface_geometry,round_native_surface

_ID=re.compile(r"[a-f0-9]{32}")
_C_TIMED=frozenset(("computer_verified","computer_unknown","computer_stopped","computer_handoff","computer_goal_paused","computer_interrupted"))
_C_STATES=frozenset(("computer_admitted","computer_deferred","computer_update_unverified",
    "computer_update_expired","computer_update_stopped","computer_reobserved","computer_scheduled",
    "computer_goal_queued","computer_goal_replacing","computer_running","computer_verified","computer_unknown","computer_stopped","computer_handoff","computer_goal_paused","computer_interrupted"))
_D_STATES=frozenset(("dsh_admitted","dsh_submitted","dsh_queued","dsh_running","dsh_completed","dsh_failed",
    "dsh_stopped","dsh_superseded","dsh_result_unknown","dsh_stopping","dsh_stop_unknown","dsh_unknown","dsh_not_admitted"))

def _id(value):return type(value) is str and _ID.fullmatch(value) is not None
def _pairs(items):
    value=dict(items)
    if len(value)!=len(items):raise ValueError("duplicate field")
    return value

def validated_conversation_view(message):
    if type(message) is not str or len(message)>196608:return None
    try:
        if len(message.encode("utf-8"))>196608:return None
        obj=json.loads(message,object_pairs_hook=_pairs)
    except (ValueError,UnicodeError,RecursionError):return None
    if (type(obj) is not dict or set(obj)!={"scope","records","workbenchAvailable"}
            or not _id(obj["scope"]) or type(obj["workbenchAvailable"]) is not bool
            or type(obj["records"]) is not list or len(obj["records"])>100):return None
    seen=set()
    for r in obj["records"]:
        if (type(r) is not dict or set(r) not in (
                {"requestId","route","status","question","reply","label"},
                {"requestId","route","status","question","reply","label","elapsedMs"})
                or not _id(r["requestId"]) or r["requestId"] in seen
                or r["route"] not in ("A","C","D")
                or type(r["status"]) is not str or not 1<=len(r["status"])<=80
                or any(type(r[k]) is not str or len(r[k])>16384 or "\x00" in r[k] for k in ("question","reply"))
                or type(r["label"]) is not str or not 1<=len(r["label"])<=160
                or not r["label"].isprintable()):return None
        seen.add(r["requestId"]);route=r["route"]
        if route=="A":
            if (r["status"]!="answer" or not r["question"].strip() or not r["reply"].strip()
                    or "elapsedMs" in r):return None
        elif (r["question"] or (r["reply"] and not (route=="C" and r["status"]=="computer_verified" and len(r["reply"])<=512 and r["reply"].isprintable())) or
                r["status"] not in (_C_STATES if route=="C" else _D_STATES)):return None
        if "elapsedMs" in r and (route!="C" or r["status"] not in _C_TIMED
                or type(r["elapsedMs"]) is not int or not 0<=r["elapsedMs"]<=9007199254740991):return None
    return obj

def native_chat_css(orb,panel):
    t=interface_theme(orb,panel);g=interface_geometry();r=g["radius"];f=g["font"]
    return (gtk_common(orb,panel,"#kw-conversation-window")+f"""
#kw-conversation-window #kw-chat-header,#kw-conversation-window #kw-chat-header:backdrop{{
 background-image:none;background-color:{t['window']};color:{t['ink']};box-shadow:none;text-shadow:none;
 border:0;border-bottom:1px solid {t['border']};border-radius:{r['window']}px {r['window']}px 0 0;padding:5px 12px;}}
#kw-conversation-window .chat-title{{font-family:"{f['displayFamily']}",serif;font-size:18px;font-weight:{f['displayWeight']};}}
#kw-conversation-window .chat-note,#kw-conversation-window .chat-speaker{{color:{t['muted']};font-size:11px;}}
#kw-conversation-window .chat-speaker{{color:{t['accent']};font-weight:600;}}
#kw-conversation-window scrolledwindow,#kw-conversation-window viewport{{background-image:none;background-color:{t['window']};border:0;box-shadow:none;}}
#kw-conversation-window .chat-user{{background-image:none;background-color:{t['selected']};color:{t['ink']};
 border-radius:{r['card']}px;padding:9px 12px;font-size:14px;}}
#kw-conversation-window .chat-assistant{{color:{t['ink']};padding:2px 4px;font-size:14px;}}
#kw-conversation-window .chat-status{{border-radius:{r['card']}px;background-image:none;background-color:{t['control']};
 color:{t['muted']};padding:9px 12px;font-size:12px;}}
#kw-conversation-window .chat-link,#kw-conversation-window .chat-latest{{background-image:none;background-color:{t['selected']};
 color:{t['accent']};border-radius:{r['control']}px;padding:5px 9px;box-shadow:none;}}
#kw-conversation-window .chat-link label,#kw-conversation-window .chat-latest label{{color:{t['accent']};font-size:12px;}}
#kw-conversation-window #kw-chat-header button.titlebutton{{background-image:none;background-color:transparent;
 color:{t['muted']};border:1px solid transparent;box-shadow:none;border-radius:{r['control']}px;}}
#kw-conversation-window #kw-chat-header button.titlebutton:hover{{background-color:{t['hover']};color:{t['ink']};}}
""").encode()

class NativeConversationWindow:
    READ="JSON.stringify(window.XukongPet?.nativeConversationView?.()??null)"
    def __init__(self,Gtk,GLib,Pango,view,current,preferences,*,present=None):
        self.Gtk,self.GLib,self.Pango=Gtk,GLib,Pango
        self.view,self.current,self.preferences=view,current,preferences
        self._present=present or self._default_present
        self.window=None;self._timer=None;self._pending=None;self._epoch=0
        self.scope=None;self._rows={};self._css=None;self._view_data=None
        self._theme=None;self._scroll_idle=None
    @staticmethod
    def _default_present(window,first):
        if first:window.show_all() # no auto-focus or always-on-top
        else:window.present() # only an explicit repeated opening
    def _label(self,text,cls=None,*,wrap=True):
        w=self.Gtk.Label(label=text);w.set_xalign(0);w.set_yalign(0);w.set_selectable(True)
        if wrap:
            w.set_line_wrap(True);w.set_line_wrap_mode(self.Pango.WrapMode.WORD_CHAR);w.set_max_width_chars(46)
        if cls:w.get_style_context().add_class(cls)
        return w
    def _new_window(self):
        Gtk=self.Gtk
        win=Gtk.Window(title="叩问 · 对话详情")
        win.set_name("kw-conversation-window");win.set_default_size(500,620)
        win.set_resizable(True);win.set_modal(False);win.set_keep_above(False)
        win.set_focus_on_map(False);win.set_position(Gtk.WindowPosition.CENTER)
        win.set_size_request(330,270);win.set_opacity(1)
        round_native_surface(win,"window")
        header=Gtk.HeaderBar();header.set_name("kw-chat-header");header.set_show_close_button(True)
        title=self._label("对话详情","chat-title",wrap=False);title.set_selectable(False)
        header.set_custom_title(title);win.set_titlebar(header)
        latest=Gtk.Button(label="新答复");latest.get_style_context().add_class("chat-latest")
        latest.set_no_show_all(True);latest.hide();latest.set_focus_on_click(False)
        latest.connect("clicked",lambda *_:self._scroll_to_end())
        header.pack_end(latest);self._latest=latest
        outer=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8);outer.set_border_width(16);win.add(outer)
        note=self._label("当前会话 · 最近记录（最多 100 条，退出后不保留）","chat-note")
        note.set_selectable(False);outer.pack_start(note,False,False,0)
        scroll=Gtk.ScrolledWindow();scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
        scroll.set_shadow_type(Gtk.ShadowType.NONE);outer.pack_start(scroll,True,True,0)
        feed=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=18);feed.set_margin_end(8);feed.set_margin_top(6)
        scroll.add(feed);self._scroll,self._feed=scroll,feed
        empty=self._label("暂无可显示的对话。","chat-note");empty.set_no_show_all(True)
        feed.pack_start(empty,False,False,0);empty.show();self._empty=empty
        self._css=Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(win.get_screen(),self._css,gtk_priority(Gtk))
        self.window=win;self.refresh_theme()
        win.connect("destroy",self._destroyed)
        return win
    def refresh_theme(self):
        if self.window is None:return
        p=self.preferences()
        theme=(p["orb"],p["panel"])
        if theme!=self._theme:self._css.load_from_data(native_chat_css(*theme));self._theme=theme
    def open(self):
        if not self.current():return False
        if self.window is not None:
            self._present(self.window,False);return True
        self._epoch+=1;win=self._new_window()
        self._present(win,True)
        self._timer=self.GLib.timeout_add(400,self._sample)
        self._sample()
        return True
    def _sample(self):
        if self.window is None:return False
        if not self.current():self.close();return False
        self.refresh_theme()
        if self._pending is None:
            epoch=self._epoch;self._pending=epoch
            try:self.view.run_javascript(self.READ,None,self._received,epoch)
            except Exception:
                self._pending=None
                if self.scope is not None:self.close()
        return self.window is not None
    def _received(self,view,result,epoch):
        if self._pending==epoch:self._pending=None
        if self.window is None or epoch!=self._epoch or view is not self.view:return
        if not self.current():self.close();return
        try:raw=view.run_javascript_finish(result).get_js_value().to_string()
        except Exception:raw=None
        data=validated_conversation_view(raw)
        if data is None:
            if self.scope is not None:self.close()
            return
        if self.scope is not None and self.scope!=data["scope"]:self.close();return
        self.scope=data["scope"]
        if data!=self._view_data:self._update(data)
    def _workbench(self,scope,rid):
        if (self.window is None or not self.current() or self.scope!=scope or self._view_data is None
                or not self._view_data["workbenchAvailable"]
                or not any(r["requestId"]==rid and r["route"]=="D" for r in self._view_data["records"])):return
        # The live original page revalidates current scope, exact D record
        # and actual workbench availability on this explicit native click.
        args=json.dumps([scope,rid],separators=(",",":"))
        try:self.view.run_javascript("window.XukongPet?.openConversationWorkbench?.(..."+args+")",None,None,None)
        except Exception:pass
    def _make_row(self,r,workbench,scope):
        Gtk=self.Gtk
        item=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=6)
        if r["route"]=="A":
            q=self._label(r["question"],"chat-user");q.set_halign(Gtk.Align.END);q.set_margin_start(32)
            item.pack_start(q,False,False,0)
            item.pack_start(self._label("叩问","chat-speaker",wrap=False),False,False,0)
            a=self._label(r["reply"],"chat-assistant");a.set_margin_end(16);item.pack_start(a,False,False,0)
        else:
            text=r["label"]
            if "elapsedMs" in r:
                ms=r["elapsedMs"];text+=" · 用时 "+(f"{ms} ms" if ms<1000 else f"{ms/1000:.1f} 秒")
            status=self._label(text,"chat-status");status.set_halign(Gtk.Align.START);item.pack_start(status,False,False,0)
            if r["reply"]:
                a=self._label(r["reply"],"chat-assistant");item.pack_start(a,False,False,0)
            if r["route"]=="D" and workbench:
                link=Gtk.Button(label="在 DSH 中查看");link.get_style_context().add_class("chat-link")
                link.set_halign(Gtk.Align.START);link.connect("clicked",lambda *_:self._workbench(scope,r["requestId"]))
                item.pack_start(link,False,False,0)
        return item
    def _scroll_to_end(self):
        self._latest.hide();epoch=self._epoch
        if self._scroll_idle is not None:return
        def finish():
            self._scroll_idle=None
            if epoch==self._epoch and self.window is not None:
                adj=self._scroll.get_vadjustment()
                adj.set_value(max(adj.get_lower(),adj.get_upper()-adj.get_page_size()))
            return False
        self._scroll_idle=self.GLib.idle_add(finish)
    def _update(self,data):
        adj=self._scroll.get_vadjustment()
        follow=self._view_data is None or adj.get_upper()-adj.get_page_size()-adj.get_value()<44
        wanted={r["requestId"] for r in data["records"]}
        for key in tuple(self._rows):
            if key not in wanted:self._rows.pop(key)[2].destroy()
        for i,r in enumerate(data["records"],1):
            key=r["requestId"];prev=self._rows.get(key);workbench=data["workbenchAvailable"]
            if prev is None or prev[:2]!=(r,workbench):
                if prev is not None:prev[2].destroy()
                row=self._make_row(r,workbench,data["scope"])
                self._rows[key]=(r,workbench,row);self._feed.pack_start(row,False,False,0);row.show_all()
            self._feed.reorder_child(self._rows[key][2],i)
        self._empty.set_visible(not wanted);self._view_data=data
        if follow:self._scroll_to_end()
        else:self._latest.show()
    def _destroyed(self,win):
        if win is not self.window:return
        self.window=None;self._epoch+=1;self.scope=None;self._pending=None;self._view_data=None;self._rows.clear()
        for source in (self._timer,self._scroll_idle):
            if source is not None and self.GLib.MainContext.default().find_source_by_id(source):
                self.GLib.source_remove(source)
        self._timer=self._scroll_idle=None
        if self._css is not None:self.Gtk.StyleContext.remove_provider_for_screen(win.get_screen(),self._css)
        self._css=self._theme=None
        self._feed=self._scroll=self._latest=self._empty=None
    def close(self):
        if self.window is not None:self.window.destroy()
