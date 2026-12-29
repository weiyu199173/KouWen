"""Production WebKit styles for the two real compact controls, offscreen."""
import json,re,unittest
from pathlib import Path
from desktop.native.vis_theme import interface_theme

class QuickbarVIS(unittest.TestCase):
    def test_two_opaque_compact_controls_share_all_eight_actual_themes(self):
        try:
            import gi
            gi.require_version("Gtk","3.0");gi.require_version("WebKit2","4.1")
            from gi.repository import Gtk,GLib,WebKit2 as Web
            if not Gtk.init_check(None)[0]:self.skipTest("no GTK")
        except (ImportError,ValueError):self.skipTest("no GTK/WebKit")
        web=Path(__file__).resolve().parents[1]/"pet/web"
        page=(web/"index.html").read_text()
        page=re.sub(r'<meta http-equiv="Content-Security-Policy"[^>]*>',"",page)
        page=re.sub(r'<script\b[^>]*>.*?</script>',"",page,flags=re.S)
        page=re.sub(r'<link rel="stylesheet" href="([^"]+)">',lambda m:"<style>"+(web/m[1]).read_text()+"</style>",page)
        page=page.replace("</body>","<script>"+(web/"task-briefing.js").read_text()+
            "</script><script>"+(web/"pet.js").read_text()+"</script></body>")
        win=Gtk.OffscreenWindow();view=Web.WebView.new_with_context(Web.WebContext.new_ephemeral())
        win.add(view);win.set_default_size(388,540)
        js=r"""(()=>{
          const $=id=>document.getElementById(id),result=[];
          const snapshot=(stage,active)=>({phase:'idle',taskId:null,receiptCurrent:false,nativeMicControl:true,
            nativeFirstControls:{text:true,stop:false},voice:{available:true,active,stage,captureRevision:9,hint:'合成状态'}});
          XukongPet.render(snapshot('off',false));$('summon').onclick({isTrusted:true});
          const css=n=>{const c=getComputedStyle(n),r=n.getBoundingClientRect(),g=n.querySelector('svg').getBoundingClientRect();
            return {paper:c.backgroundColor,ink:c.color,radius:c.borderTopLeftRadius,opacity:c.opacity,box:[r.width,r.height],glyph:[g.width,g.height]};};
          for(const orb of ['black','white','silver','inferno'])for(const panel of ['light','dark']){
            XukongPet.applyQuickAppearance({orb,panel,size:100,rate:100});
            for(const [stage,active,glyph] of [['off',false,'off'],['instruction',true,'on'],['starting',false,'pending'],['release_unknown',false,'unknown']]){
              XukongPet.render(snapshot(stage,active));
              result.push({orb,panel,glyph,actual:$('voice').dataset.micState,k:css($('pet-keyboard')),m:css($('voice')),
                off:getComputedStyle($('voice').querySelector('.mic-off-slash')).display!=='none',
                pending:getComputedStyle($('voice').querySelector('.mic-pending-mark')).display!=='none',
                unknown:getComputedStyle($('voice').querySelector('.mic-unknown-mark')).display!=='none',
                carrier:getComputedStyle($('pet-quickbar')).backgroundColor});
            }
          }
          return JSON.stringify(result);
        })()"""
        result=[];errors=[]
        def done(v,task,_):
            try:result.extend(json.loads(v.run_javascript_finish(task).get_js_value().to_string()))
            except Exception as e:errors.append(str(e))
            Gtk.main_quit()
        def loaded(v,event):
            if event==Web.LoadEvent.FINISHED:v.run_javascript(js,None,done,None)
        view.connect("load-changed",loaded);win.show_all();view.load_html(page,None)
        timer=GLib.timeout_add_seconds(12,lambda:(errors.append("timeout"),Gtk.main_quit(),False)[-1])
        try:Gtk.main()
        finally:
            if GLib.MainContext.default().find_source_by_id(timer):GLib.source_remove(timer)
            win.destroy()
        self.assertEqual(errors,[]);self.assertEqual(len(result),32)
        def cssrgb(color):return "rgb("+", ".join(str(int(color[i:i+2],16)) for i in (1,3,5))+")"
        for row in result:
            with self.subTest(orb=row["orb"],panel=row["panel"],glyph=row["glyph"]):
                t=interface_theme(row["orb"],row["panel"]);g=row["glyph"]
                self.assertEqual(row["actual"],g)
                self.assertEqual(row["carrier"],"rgba(0, 0, 0, 0)")
                for btn,paper,ink in (("k","control","ink"),("m",*{
                      "off":("control","ink"),"on":("primary","primaryInk"),
                      "pending":("disabledFill","disabledInk"),"unknown":("disabledFill","disabledInk")}[g])):
                    c=row[btn];self.assertEqual(c["paper"],cssrgb(t[paper]))
                    self.assertEqual(c["ink"],cssrgb(t[ink]));self.assertEqual(c["opacity"],"1")
                    self.assertEqual(c["box"],[28,26]);self.assertEqual(c["glyph"],[18,18])
                    self.assertEqual(c["radius"],"12px")
                self.assertEqual(row["off"],g=="off");self.assertEqual(row["pending"],g=="pending")
                self.assertEqual(row["unknown"],g=="unknown")
