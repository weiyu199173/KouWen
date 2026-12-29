"""Independent read-only native chat window, no actual app/device/provider."""
import json
from types import SimpleNamespace as NS
import unittest
from desktop.native.conversation_window import NativeConversationWindow,native_chat_css,validated_conversation_view
from desktop.native.vis_theme import interface_theme

def key(n):return f"{n:032x}"
def a(n=1):return {"requestId":key(n),"route":"A","status":"answer","question":"合成问题","reply":"完整 <b>字面</b> 答复","label":"普通答复"}
def d(n=4):return {"requestId":key(n),"route":"D","status":"dsh_completed","question":"","reply":"","label":"DSH 已完成"}
def c(n=3):return {"requestId":key(n),"route":"C","status":"computer_verified","question":"","reply":"","label":"电脑任务已核验","elapsedMs":1800}
def data(*records,scope=key(99),workbench=True):
    return {"scope":scope,"records":list(records),"workbenchAvailable":workbench}

class FixtureView:
    def __init__(self):self.calls=[]
    def run_javascript(self,script,cancel,callback,arg):self.calls.append((script,callback,arg))
    def run_javascript_finish(self,result):return NS(get_js_value=lambda:NS(to_string=lambda:json.dumps(result,ensure_ascii=False)))
    def complete(self,value,i=-1):
        _,callback,arg=self.calls[i]
        callback(self,value,arg)

class ConversationWindowTests(unittest.TestCase):
    def test_exact_current_scope_count_only_status_and_literal_bounds(self):
        good=data(a(),c(),d())
        self.assertEqual(validated_conversation_view(json.dumps(good,ensure_ascii=False)),good)
        for bad in (data(a(),a()),data({**a(),"html":"<img>"}),
                    data({**d(),"reply":"不能传任务正文"}),data({**c(),"question":"不能传输入"}),
                    data({**c(),"status":"computer_running"}),data({**d(),"status":"dsh_fabricated"}),data({**c(),"elapsedMs":True}),
                    data({**a(),"elapsedMs":0}),data({**d(),"elapsedMs":2}),
                    data({**a(),"status":"provisional"}),{**good,"scope":"bad"},
                    {**good,"workbenchAvailable":1},data(*[a(n) for n in range(101)])):
            self.assertIsNone(validated_conversation_view(json.dumps(bad,ensure_ascii=False)))
        self.assertIsNone(validated_conversation_view(json.dumps(good)[:-1]+',"scope":"bad"}'))
        self.assertIsNone(validated_conversation_view("x"*196609))

    def test_c3_exact_whole_goal_feedback_read_only(self):
        exact={**c(),"reply":"结果：96"}
        self.assertEqual(validated_conversation_view(json.dumps(data(exact))),data(exact))
        for bad in ({**exact,"status":"computer_unknown"},{**exact,"reply":"a\nb"},
                    {**exact,"reply":"x"*513},{**d(),"reply":"fake"}):
            self.assertIsNone(validated_conversation_view(json.dumps(data(bad))))

    def test_real_gtk_window_lifecycle_theme_rows_and_live_scope(self):
        try:
            import gi
            gi.require_version("Gtk","3.0");gi.require_version("Gdk","3.0")
            from gi.repository import Gtk,Gdk,GLib,Pango
            if not Gtk.init_check(None)[0]:self.skipTest("No GTK display")
        except (ImportError,ValueError):self.skipTest("GTK unavailable")
        # Real native toplevel is realized but never mapped/focused on
        # the user's desktop. No mouse, keys, screen content or real API.
        view=FixtureView();current=[True];prefs={"orb":"black","panel":"light"};presented=[]
        def present(win,first):
            presented.append((win,first));win.realize()
        reader=NativeConversationWindow(Gtk,GLib,Pango,view,lambda:current[0],lambda:prefs,present=present)
        self.addCleanup(reader.close)
        self.assertTrue(reader.open());win=reader.window;timer=reader._timer
        self.assertEqual(win.get_default_size(),(500,620))
        self.assertTrue(win.get_resizable())
        self.assertFalse(win.get_modal());self.assertFalse(win.get_focus_on_map())
        self.assertFalse(win.get_mapped());self.assertIsNone(win.get_transient_for())
        self.assertEqual(len(view.calls),1)
        self.assertTrue(reader.open());self.assertIs(reader.window,win)
        self.assertEqual(presented,[(win,True),(win,False)]);self.assertEqual(reader._timer,timer)
        reader._sample();self.assertEqual(len(view.calls),1) # one in flight
        view.complete(data(a(),c(),d()))
        self.assertEqual(len(reader._rows),3)
        q,_,answer=reader._rows[key(1)][2].get_children()
        self.assertEqual(q.get_text(),"合成问题")
        self.assertEqual(answer.get_text(),"完整 <b>字面</b> 答复")
        self.assertTrue(answer.get_selectable())
        self.assertEqual(reader._rows[key(3)][2].get_children()[0].get_text(),"电脑任务已核验 · 用时 1.8 秒")
        reader._workbench(key(100),key(4));self.assertEqual(len(view.calls),1)
        reader._workbench(key(99),key(4));self.assertEqual(len(view.calls),2)
        self.assertIn("openConversationWorkbench",view.calls[-1][0])
        reader._sample();view.complete(data(a(),c(),d(),a(7)))
        self.assertEqual(len(reader._rows),4)
        self.assertIs(reader._rows[key(1)][2].get_children()[2],answer)
        before=len(presented)
        for orb in ("black","white","silver","inferno"):
            for panel in ("light","dark"):
                p=Gtk.CssProvider();p.load_from_data(native_chat_css(orb,panel))
                self.assertIn(interface_theme(orb,panel)["selected"],native_chat_css(orb,panel).decode())
                prefs.update(orb=orb,panel=panel);reader.refresh_theme()
        self.assertEqual(len(presented),before,"background updates never activate the window")
        reader._sample();view.complete(data(a(9),scope=key(100)))
        self.assertIsNone(reader.window);self.assertIsNone(reader.scope);self.assertEqual(reader._rows,{})
        self.assertFalse(GLib.MainContext.default().find_source_by_id(timer))
        self.assertTrue(reader.open());new=reader.window
        self.assertIsNot(new,win);old_read=len(view.calls)-1
        reader.close();self.assertEqual(reader._rows,{})
        self.assertTrue(reader.open());active=reader.window
        view.complete(data(a(10)),old_read)
        self.assertIs(reader.window,active);self.assertEqual(reader._rows,{})
        current[0]=False;self.assertFalse(reader._sample());self.assertIsNone(reader.window)
        self.assertFalse(reader.open())

    def test_real_offscreen_webkit_bridge_populates_one_separate_gtk_reader(self):
        try:
            import gi
            gi.require_version("Gtk","3.0");gi.require_version("WebKit2","4.1")
            from gi.repository import Gtk,GLib,Pango,WebKit2 as Web
            if not Gtk.init_check(None)[0]:self.skipTest("No GTK display")
        except (ImportError,ValueError):self.skipTest("GTK/WebKit unavailable")
        from pathlib import Path
        import re
        web=Path(__file__).resolve().parents[1]/"pet/web"
        page=(web/"index.html").read_text()
        page=re.sub(r'<meta http-equiv="Content-Security-Policy"[^>]*>',"",page)
        page=re.sub(r'<script\b[^>]*>.*?</script>',"",page,flags=re.S)
        page=re.sub(r'<link rel="stylesheet" href="([^"]+)">',
                    lambda m:"<style>"+(web/m[1]).read_text()+"</style>",page)
        page=page.replace("</body>","<script>"+(web/"task-briefing.js").read_text()+
            "</script><script>"+(web/"pet.js").read_text()+"</script></body>")
        parent=Gtk.OffscreenWindow();manager=Web.UserContentManager()
        view=Web.WebView(web_context=Web.WebContext.new_ephemeral(),user_content_manager=manager)
        parent.add(view);parent.set_default_size(388,540)
        calls=[];errors=[];stage=[0];saved=[]
        def show(win,first):calls.append((win,first));win.realize()
        reader=NativeConversationWindow(Gtk,GLib,Pango,view,lambda:True,lambda:{"orb":"silver","panel":"dark"},present=show)
        def on_open(_m,result):
            if result.get_js_value().to_string()=="open":reader.open()
        manager.connect("script-message-received::xukongConversationOpen",on_open)
        manager.register_script_message_handler("xukongConversationOpen")
        initial=r"""(()=>{
          const id=n=>n.toString(16).padStart(32,'0');
          window.fixtureChat=(num,scope)=>{
            const records=Array.from({length:num},(_,i)=>({requestId:id(i+1),taskId:id(i+21),revision:1,route:'A',status:'answer',
               inputText:'合成问题 '+(i+1),text:'原生字面 <b>答复</b> '+(i+1)}));
            const snapshot={phase:'done',taskId:null,receiptCurrent:false,nativeFirstControls:{text:true,stop:false},
              nativeFirstDecision:{scope:id(scope),records:records.slice(-3)},nativeConversation:{scope:id(scope),records}};
            XukongPet.render(snapshot);XukongPet.observeHost(snapshot);
          };
          fixtureChat(1,77);document.querySelector('#task-briefs .pet-brief-main').onclick({isTrusted:true});
          return document.getElementById('panel').hidden;
        })()"""
        def loaded(v,event):
            if event==Web.LoadEvent.FINISHED:
                def done(v,task,_):
                    try:self.assertTrue(v.run_javascript_finish(task).get_js_value().to_boolean())
                    except Exception as e:errors.append(str(e));Gtk.main_quit()
                v.run_javascript(initial,None,done,None)
        def poll():
            try:
                if stage[0]==0 and len(reader._rows)==1:
                    win=reader.window;saved.append(win)
                    self.assertFalse(win.get_mapped())
                    self.assertEqual(reader._rows[key(1)][2].get_children()[2].get_text(),"原生字面 <b>答复</b> 1")
                    stage[0]=1;view.run_javascript("XukongPet.openConversation();fixtureChat(2,77)",None,None,None)
                elif stage[0]==1 and len(reader._rows)==2:
                    self.assertIs(reader.window,saved[0]);self.assertEqual(calls,[(saved[0],True),(saved[0],False)])
                    self.assertEqual(reader._rows[key(2)][2].get_children()[2].get_text(),"原生字面 <b>答复</b> 2")
                    stage[0]=2;view.run_javascript("fixtureChat(0,78)",None,None,None)
                elif stage[0]==2 and reader.window is None:
                    self.assertEqual(reader._rows,{});stage[0]=3;Gtk.main_quit();return False
            except Exception as e:errors.append(str(e));Gtk.main_quit();return False
            return True
        view.connect("load-changed",loaded);parent.show_all();view.load_html(page,None)
        ticker=GLib.timeout_add(30,poll)
        def timeout():errors.append("WebKit bridge timeout");Gtk.main_quit();return False
        deadline=GLib.timeout_add_seconds(9,timeout)
        try:Gtk.main()
        finally:
            for timer in (ticker,deadline):
                if GLib.MainContext.default().find_source_by_id(timer):GLib.source_remove(timer)
            reader.close();parent.destroy()
        self.assertEqual(errors,[]);self.assertEqual(stage[0],3)
