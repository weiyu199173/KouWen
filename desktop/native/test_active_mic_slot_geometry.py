"""Offscreen production native hit geometry; no real desktop or microphone."""
import json,re,unittest
from pathlib import Path

class NativeActiveMicGeometry(unittest.TestCase):
    def test_active_mic_still_has_real_slot(self):
        try:
            import gi
            gi.require_version("Gtk","3.0");gi.require_version("WebKit2","4.1")
            from gi.repository import Gtk,GLib,WebKit2 as Web
            if not Gtk.init_check(None)[0]:self.skipTest("no GTK")
        except (ImportError,ValueError):self.skipTest("no GTK/WebKit")
        from desktop.native.linux_overlay import (ANCHOR_STYLE,NATIVE_MIC_SCRIPT,NATIVE_MIC_PLACEHOLDER,
                NATIVE_FIRST_PLACEHOLDER,_native_first_script,validated_native_first_layout)
        web=Path(__file__).resolve().parents[1]/"pet/web"
        page=(web/"index.html").read_text()
        page=re.sub(r'<meta http-equiv="Content-Security-Policy"[^>]*>',"",page)
        page=re.sub(r'<script\b[^>]*>.*?</script>',"",page,flags=re.S)
        page=re.sub(r'<link rel="stylesheet" href="([^"]+)">',lambda m:"<style>"+(web/m[1]).read_text()+"</style>",page)
        page=page.replace("</head>","<style>"+ANCHOR_STYLE+NATIVE_MIC_PLACEHOLDER+NATIVE_FIRST_PLACEHOLDER+"</style></head>")
        native=_native_first_script(NATIVE_MIC_SCRIPT).replace(
            "window.webkit.messageHandlers.xukongOverlayLayout.postMessage(row)","window.fixtureLayout=row")
        page=page.replace("</body>","<script>"+(web/"task-briefing.js").read_text()+
            "</script><script>"+(web/"pet.js").read_text()+"</script><script>"+native+"</script></body>")
        win=Gtk.OffscreenWindow();v=Web.WebView.new_with_context(Web.WebContext.new_ephemeral())
        win.add(v);win.set_default_size(388,540)
        js=r"""(()=>{
           const $=id=>document.getElementById(id),id=n=>n.toString(16).padStart(32,'0');
           const result=[];let step=0,n=0;
           const update=(busy=false,notice=null,stop=false)=>{
             const records=[{requestId:id(++n),taskId:id(n+200),revision:1,status:'answer',route:'A',
                inputText:'合成输入',text:'合成答复 '+n+' 截取少量文本'}];
             const snapshot={phase:'done',taskId:null,receiptCurrent:false,replySource:'local_chat',detail:records[0].text,
               voice:{available:true,active:true,stage:'instruction',captureRevision:8,hint:'正在聆听。',asrBusy:busy,notice},
               dshTextOnly:true,dshTextReceiver:'deepseek',nativeMicControl:true,nativeFirstControls:{text:true,stop},
               nativeFirstDecision:{scope:id(999),records},nativeConversation:{scope:id(999),records}};
             XukongPet.render(snapshot);XukongPet.observeHost(snapshot);
           };
           const grab=(tag,anchor)=>{
             __kwNativeReport();
             const box=id=>{const b=$(id).getBoundingClientRect();return [b.left,b.top,b.right,b.bottom]};
             result.push({tag,anchor,layout:window.fixtureLayout,mic:box('voice'),orb:box('summon'),
               hidden:$('voice').hidden,quick:box('pet-shortcuts'),kwPanel:document.body.dataset.kwPanelTheme});
           };
           for(const size of [80,100,120]){
             XukongPet.applyQuickAppearance({panel:'light',orb:'black',size,rate:100});
             for(const [x,y] of [['right','bottom'],['right','top'],['left','bottom'],['left','top']]){
               for(const [px,py] of [[100,95],[100,270],[100,445],[194,95],[194,270],[194,445],[288,95],[288,270],[288,445]]){
                 const a=++step;
                 __kwNativeAnchor(a,x,y,8,8,340,px,py);
                 update(false);grab([size,x,y,px,py,'on'],a);
                 $('summon').onclick({isTrusted:true});grab([size,x,y,px,py,'clicked'],a);
                 window.dispatchEvent(new Event('blur'));grab([size,x,y,px,py,'blur'],a);
                 update(true);grab([size,x,y,px,py,'busy'],a);
                 update(false,'本句转写结果未确认；仍在聆听，可重新说。');grab([size,x,y,px,py,'notice'],a);
               }
             }
           }
           // Wide native toolbar (Stop plus the mic+keyboard strip) must
           // also remain disjoint when the enlarged orb needs a vertical
           // fallback. The trusted C/D Stop will later be tested on device.
           for(const size of [80,100,120]){
             XukongPet.applyQuickAppearance({panel:'light',orb:'black',size,rate:100});
             for(const [x,y] of [['right','bottom'],['right','top'],['left','bottom'],['left','top']]){
               for(const [px,py] of [[194,270],[194,445]]){
                 const a=++step;__kwNativeAnchor(a,x,y,8,8,340,px,py);
                 update(false,null,true);$('summon').onclick({isTrusted:true});
                 grab([size,x,y,px,py,'stop'],a);window.dispatchEvent(new Event('blur'));
               }
             }
           }
           // All owner-approved palettes, both reading materials, still
           // follow the same real, nonoverlapping native hit geometry.
           for(const orb of ['black','white','silver','inferno'])for(const panel of ['light','dark']){
             const a=++step;XukongPet.applyQuickAppearance({panel,orb,size:80,rate:100});
             __kwNativeAnchor(a,'right','bottom',8,8,340,194,445);
             update(false);grab([orb,panel,'palette'],a);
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
        v.connect("load-changed",loaded);win.show_all();v.load_html(page,None)
        timer=GLib.timeout_add_seconds(40,lambda:(errors.append("timeout"),Gtk.main_quit(),False)[-1])
        try:Gtk.main()
        finally:
            if GLib.MainContext.default().find_source_by_id(timer):GLib.source_remove(timer)
            win.destroy()
        self.assertEqual(errors,[])
        invalid=[]
        for r in result:
            pair=validated_native_first_layout(r["layout"],r["anchor"],native_mic=True)
            if (pair is None or not pair[1] or r["hidden"]
                    or r["tag"][-1]=="clicked" and not pair[2]
                    or r["tag"][-1]=="stop" and not pair[3]):
                invalid.append((r["tag"],r["mic"],r["orb"],r["hidden"],json.loads(r["layout"]).get("nativeMic")))
        print("native active mic total",len(result),"invalid slots",len(invalid),"examples",invalid[:12])
        self.assertFalse(bool(invalid),f"{len(invalid)} invalid actual native slots: {invalid[:6]}")
        self.assertEqual(len(result),572)
