"""Offscreen Linux WebKit, production pet scripts/CSS with synthetic Host receipts.

No Host bridge, desktop content, provider, native input, or source credentials.
The callback argument below is a fixture, not evidence of a physical click.
"""
import json
import re
import unittest
from pathlib import Path


class FirstReceiptWebKit(unittest.TestCase):
    def test_compact_preview_and_full_scrollable_reply(self):
        try:
            import gi
            gi.require_version("Gtk", "3.0")
            gi.require_version("WebKit2", "4.1")
            from gi.repository import Gtk, GLib, WebKit2 as Web
            ok = Gtk.init_check(None)
            if not (ok[0] if isinstance(ok, tuple) else ok):
                self.skipTest("No GTK display")
        except (ImportError, ValueError):
            self.skipTest("WebKitGTK unavailable")
        from desktop.native.linux_overlay import (ANCHOR_STYLE, NATIVE_MIC_SCRIPT,
                                                  _native_first_script, validated_native_first_layout)
        from desktop.native.macos_overlay import hits
        web = Path(__file__).resolve().parents[1] / "pet/web"
        page = (web/"index.html").read_text()
        page = re.sub(r'<meta http-equiv="Content-Security-Policy"[^>]*>', '', page)
        page = re.sub(r'<script\b[^>]*>.*?</script>', '', page, flags=re.S)
        page = re.sub(r'<link rel="stylesheet" href="([^"]+)">',
                      lambda m: '<style>'+(web/m[1]).read_text()+'</style>', page)
        # Only these two shipped scripts; no bridge.js or network / OS owner.
        page = page.replace('</body>', '<script>'+(web/'task-briefing.js').read_text()+
                            '</script><script>'+(web/'pet.js').read_text()+'</script></body>')
        # The same production anchor + mic/keyboard geometry; capture only the
        # own-window geometry report instead of forwarding it to XShape.
        native = _native_first_script(NATIVE_MIC_SCRIPT)
        seam = 'window.webkit.messageHandlers.xukongOverlayLayout.postMessage(row)'
        self.assertEqual(native.count(seam), 1)
        native = native.replace(seam, 'window.fixtureLayout=row')
        page = page.replace('</head>', '<style>'+ANCHOR_STYLE+'</style></head>')
        page = page.replace('</body>', '<script>'+native+'</script></body>')
        w = Gtk.OffscreenWindow()
        v = Web.WebView.new_with_context(Web.WebContext.new_ephemeral())
        w.add(v); w.set_default_size(388, 540)
        js = """(()=>{
          const $=id=>document.getElementById(id),s='合成的两段本地文本。'.repeat(80)+'\\n尾句 <b>不是标记</b>。';
          const state={phase:'idle',taskId:null,receiptCurrent:false,nativeFirstDecision:{
            scope:'9'.repeat(32),records:[{taskId:'a'.repeat(32),requestId:'b'.repeat(32),revision:1,status:'answer',route:'A',text:s,inputText:'合成问题 <b>文字</b>'}]}};
          __kwNativeAnchor(1,'right','bottom',8,8,340,innerWidth-100,innerHeight-105);
          XukongPet.render(state);XukongPet.observeHost(state);
          const row=document.querySelector('.pet-brief'),btn=row.querySelector('.pet-brief-main'),
            compact=row.dataset.contentOnly==='true'&&row.querySelector('strong').innerText==='';
          const rect=n=>{let b=n.getBoundingClientRect();return [b.left+b.width/2,b.top+b.height/2]};
          __kwNativeReport();const cardLayout=window.fixtureLayout,cardPoint=rect(btn);
          const cardPos=row.getBoundingClientRect();
          const points=[[2,'left','top',100,100],[3,'right','top',280,100],
                        [4,'left','bottom',100,430],[5,'right','bottom',280,430],
                        [6,'right','top',280,220],[7,'left','bottom',100,100]];
          const clean=(q,b)=>q.left>=7.5&&q.right<=innerWidth-7.5&&q.top>=7.5&&q.bottom<=innerHeight-7.5&&
                            (q.bottom<=b.top-7.5||q.top>=b.bottom+7.5);
          const follows=(q,b,x)=>Math.abs((x==='left'?q.left:q.right)-
               Math.max(x==='left'?8:q.width+8,Math.min(x==='left'?innerWidth-q.width-8:innerWidth-8,x==='left'?b.left:b.right)))<1;
          let railFollows=true;
          for(const [n,x,y,px,py] of points){
             __kwNativeAnchor(n,x,y,8,8,340,px,py);__kwNativeReport();
             const b=$('summon').getBoundingClientRect(),q=row.getBoundingClientRect();
             railFollows=railFollows&&clean(q,b)&&follows(q,b,x);
          }
          __kwNativeAnchor(8,'right','bottom',8,8,340,innerWidth-100,innerHeight-105);__kwNativeReport();
          btn.onclick({isTrusted:true});
          const body=$('task-bound-summary'),scroll=$('panel-scroll'),panel=$('panel');
          let r={compact,previewGone:!row.isConnected,
             question:$('receipt-input').textContent==='合成问题 <b>文字</b>'&&!$('receipt-question').hidden,
             heading:$('receipt-title').textContent==='对话详情'&&!$('receipt-title').hidden,
             closeCompact:$('close-panel').offsetWidth<=30&&$('close-panel').offsetHeight<=30,
             previewVisible:cardPos.width>0&&cardPos.height>0,
             owner:panel.dataset.petView,match:body.textContent===s,onlyLiteral:body.children.length===0,
             bodyVisible:body.offsetWidth>0&&body.offsetHeight>0,
             scrollable:scroll.scrollHeight>scroll.clientHeight,closeVisible:$('close-panel').offsetWidth>0,
             unrelated:getComputedStyle($('conversation-view')).display,
             commands:getComputedStyle($('panel-controls')).display};
          __kwNativeReport();r.layout=[cardLayout,window.fixtureLayout];
          r.points=[cardPoint,rect(scroll),rect($('close-panel'))];
          scroll.scrollTop=scroll.scrollHeight;r.canReadEnd=scroll.scrollTop>0;
          r.railFollows=railFollows;r.readerFollows=true;r.readerDirections=[];
          for(const [i,x,y,px,py] of points){
            __kwNativeAnchor(i+8,x,y,8,8,340,px,py);__kwNativeReport();
            const b=$('summon').getBoundingClientRect(),q=panel.getBoundingClientRect();
            r.readerFollows=r.readerFollows&&clean(q,b)&&follows(q,b,x);
            r.readerDirections.push(q.top>=b.bottom?'below':'above');
          }
          $('close-panel').onclick();
          __kwNativeAnchor(16,'right','bottom',8,8,340,innerWidth-100,innerHeight-105);__kwNativeReport();
          const id=n=>n.toString(16).padStart(32,'0');
          r.nineAnswers=true;
          for(let n=1;n<=9;n++){
            const records=Array.from({length:Math.min(n,3)},(_,i)=>{
              const j=Math.max(1,n-2)+i;
              return {taskId:id(j+100),requestId:id(j),revision:1,status:'answer',route:'A',text:'合成答复 '+j,inputText:'问题 '+j};
            });
            const next={...state,nativeFirstDecision:{scope:id(999),records}};
            XukongPet.render(next);XukongPet.observeHost(next);__kwNativeReport();
            const rows=[...document.querySelectorAll('.pet-brief')],ball=$('summon').getBoundingClientRect();
            const newest=rows.find(row=>row.querySelector('.pet-brief-summary').textContent==='合成答复 '+n);
            r.nineAnswers=r.nineAnswers&&rows.length===Math.min(n,3)&&!!newest&&
              clean(newest?newest.getBoundingClientRect():ball,ball)&&
              hitsFixtureLatest(newest);
          }
          function hitsFixtureLatest(row){
            if(!row)return false;
            const [x,y]=rect(row.querySelector('.pet-brief-main'));
            const layout=JSON.parse(window.fixtureLayout);
            return layout.areas.some(a=>a[0]<=x&&x<a[2]&&a[1]<=y&&y<a[3]);
          }
          return JSON.stringify(r);
        })()"""
        result, errors = [], []
        def completed(view, task, _):
            try:
                result.append(json.loads(view.run_javascript_finish(task).get_js_value().to_string()))
            except Exception as e:
                errors.append(str(e))
            Gtk.main_quit()
        def loaded(view, event):
            if event == Web.LoadEvent.FINISHED:
                view.run_javascript(js, None, completed, None)
        def timeout():
            errors.append("WebKit timeout"); Gtk.main_quit(); return False
        v.connect("load-changed", loaded); v.load_html(page, None); w.show_all()
        timer = GLib.timeout_add_seconds(12, timeout)
        try:
            Gtk.main()
        finally:
            if "WebKit timeout" not in errors:
                GLib.source_remove(timer)
            w.destroy()
        self.assertEqual(errors, [])
        self.assertEqual(len(result), 1)
        before, after = [validated_native_first_layout(r,n,native_mic=True)
                         for r,n in zip(result[0].pop('layout'),(1,8))]
        self.assertIsNotNone(before)
        self.assertIsNotNone(after)
        card, scroll, close = result[0].pop('points')
        before_areas=before[0][0][2]
        after_areas=after[0][0][2]
        self.assertTrue(hits(*card,before_areas))
        panel_focus=tuple(after_areas[i] for i in after[0][1])
        self.assertTrue(hits(*scroll,panel_focus), 'scroll in native focus/input shape')
        self.assertTrue(hits(*close,panel_focus), 'close in native focus/input shape')
        self.assertEqual(result, [dict(compact=True,previewGone=True,question=True,heading=True,closeCompact=True,previewVisible=True,owner='receipt',match=True,
           onlyLiteral=True,bodyVisible=True,scrollable=True,closeVisible=True,unrelated='none',
           commands='none',canReadEnd=True,railFollows=True,readerFollows=True,
           readerDirections=['below','below','above','above','below','below'],nineAnswers=True)])
