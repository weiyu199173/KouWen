"""Target-device real WebKit rendering of the production UI CSS, isolated
from all task/credential/capture/source code. Synthetic markup content only.
"""
import json
import re
from pathlib import Path
import unittest

from desktop.native.vis_theme import interface_theme

class RealWebKitVis(unittest.TestCase):
    def test_eight_themes_actual_readable_surfaces(self):
        try:
            import gi
            gi.require_version("Gtk","3.0")
            gi.require_version("WebKit2","4.1")
            from gi.repository import Gtk,GLib,WebKit2 as Web
            init=Gtk.init_check(None)
            if not (init[0] if isinstance(init,tuple) else init):self.skipTest("No GTK display")
        except (ImportError,ValueError):self.skipTest("WebKitGTK unavailable")
        web=Path(__file__).resolve().parents[1]/"pet/web"
        page=(web/"index.html").read_text()
        # Remove runtime JS and CSP only to inline the tracked production
        # CSS for this offline fixture. No actual bridge or network is present.
        page=re.sub(r'<meta http-equiv="Content-Security-Policy"[^>]*>','',page)
        page=re.sub(r'<script\b[^>]*>.*?</script>','',page,flags=re.S)
        page=re.sub(r'<link rel="stylesheet" href="([^"]+)">',lambda m:'<style>'+(web/m[1]).read_text()+'</style>',page)
        window=Gtk.OffscreenWindow();view=Web.WebView.new_with_context(Web.WebContext.new_ephemeral());window.add(view)
        window.set_default_size(388,540)
        script="""(()=>{const body=document.body,panel=document.querySelector('#panel');
const bubble=document.createElement('article');bubble.className='pet-brief';bubble.innerHTML='<p class="pet-brief-summary">虚构视觉检查</p>';
document.querySelector('#task-briefs').append(bubble);
const voice=document.querySelector('#voice-card'),send=document.querySelector('#send'),stop=document.querySelector('#stop');
const line=document.querySelector('#composer .input-line'),editor=document.querySelector('#message'),settings=document.querySelector('.appearance-card'),heading=document.querySelector('#appearance-title');
const style=x=>{let s=getComputedStyle(x);return {bg:s.backgroundColor,fg:s.color,font:s.fontFamily}};
let rows=[];for(let mode of ['light','dark'])for(let orb of ['black','white','silver','inferno']){
body.dataset.kwPanelTheme=mode;body.dataset.kwOrbPalette=orb;panel.dataset.petView='settings';
let r={mode,orb,bubble:style(bubble),voice:style(voice),settings:style(settings),panel:style(panel),heading:style(heading)};
panel.dataset.petView='keyboard';send.disabled=false;r.line=style(line);r.editor=style(editor);r.send=style(send);send.disabled=true;r.disabled=style(send);stop.disabled=false;r.stop=style(stop);
rows.push(r)}return JSON.stringify(rows)})()"""
        rows=[];errors=[];timed_out=[False]
        def done(v,t,_):
            try:rows.extend(json.loads(v.run_javascript_finish(t).get_js_value().to_string()))
            except Exception as e:errors.append(type(e).__name__)
            Gtk.main_quit()
        def loaded(v,event):
            if event==Web.LoadEvent.FINISHED:v.run_javascript(script,None,done,None)
        def timeout():
            timed_out[0]=True;Gtk.main_quit();return False
        view.connect("load-changed",loaded);view.load_html(page,None);window.show_all()
        timer=GLib.timeout_add_seconds(10,timeout)
        try:Gtk.main()
        finally:
            if not timed_out[0]:GLib.source_remove(timer)
            window.destroy()
        self.assertFalse(timed_out[0]);self.assertEqual(errors,[]);self.assertEqual(len(rows),8)
        def rgb(h):return "rgb("+", ".join(str(int(h[i:i+2],16)) for i in [1,3,5])+")"
        for r in rows:
            t=interface_theme(r["orb"],r["mode"])
            for node,prop,key in (("bubble","bg","surface"),("bubble","fg","ink"),("voice","bg","surface"),
                                  ("settings","bg","control"),("settings","fg","ink"),("panel","bg","surface"),
                                  ("editor","fg","ink"),("line","bg","surface"),("send","bg","primary"),
                                  ("send","fg","primaryInk"),("disabled","bg","disabledFill"),
                                  ("disabled","fg","disabledInk"),("stop","bg","dangerFill"),("stop","fg","danger")):
                with self.subTest(orb=r["orb"],mode=r["mode"],node=node,prop=prop):
                    self.assertEqual(r[node][prop],rgb(t[key]))
            self.assertIn("Noto Sans CJK SC",r["bubble"]["font"])
            self.assertIn("Noto Serif CJK SC",r["heading"]["font"])

if __name__=="__main__":unittest.main()
