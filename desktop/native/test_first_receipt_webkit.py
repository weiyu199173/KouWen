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
          state.nativeConversation=state.nativeFirstDecision;
          __kwNativeAnchor(1,'right','bottom',8,8,340,innerWidth-100,innerHeight-105);
          XukongPet.render(state);XukongPet.observeHost(state);
          const row=document.querySelector('.pet-brief'),btn=row.querySelector('.pet-brief-main'),
            compact=row.dataset.contentOnly==='true'&&row.dataset.fixed==='false'&&
              row.querySelector('strong').innerText===''&&getComputedStyle(row.querySelector('.pet-brief-x')).display==='none';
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
          const dialogList=$('native-conversation-list'),body=dialogList.querySelector('.conversation-assistant'),
            scroll=$('panel-scroll'),panel=$('panel');
          let r={compact,previewGone:!row.isConnected,
             question:dialogList.querySelector('.conversation-user').textContent==='合成问题 <b>文字</b>'&&!$('native-conversation').hidden,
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
          const history=[];
          for(let n=1;n<=9;n++){
            history.push({taskId:id(n+100),requestId:id(n),revision:1,status:'answer',route:'A',text:'合成答复 '+n,inputText:'问题 '+n});
            const next={...state,nativeFirstDecision:{scope:id(999),records:history.slice(-3)},
              nativeConversation:{scope:id(999),records:[...history]}};
            XukongPet.render(next);XukongPet.observeHost(next);__kwNativeReport();
            const rows=[...document.querySelectorAll('.pet-brief')],ball=$('summon').getBoundingClientRect();
            const newest=rows.find(row=>row.querySelector('.pet-brief-summary').textContent==='合成答复 '+n);
            r.nineAnswers=r.nineAnswers&&rows.length===1&&!!newest&&
              clean(newest?newest.getBoundingClientRect():ball,ball)&&
              hitsFixtureLatest(newest);
          }
          function hitsFixtureLatest(row){
            if(!row)return false;
            const [x,y]=rect(row.querySelector('.pet-brief-main'));
            const layout=JSON.parse(window.fixtureLayout);
            return layout.areas.some(a=>a[0]<=x&&x<a[2]&&a[1]<=y&&y<a[3]);
          }
          // Exercise production native voice state, not just terminal-only
          // snapshots, including focus on the first reply and a held reader.
          const beforeDiagnostics=XukongPet.briefingDiagnostic(),voiceRows=[];
          const uiVoice={available:true,active:true,stage:'instruction',captureRevision:7,
                         hint:'正在聆听。',asrBusy:false,notice:null};
          const voiceRecord=(n,status='answer')=>{
            const text=status==='waiting'?'':status==='provisional'?'正在生成 '+n:
              '原生语音答复 '+n+'。'+(n%2===0?'这是较长的合成文字。'.repeat(55):'合成短句。');
            return {requestId:id(n+300),taskId:id(n+600),revision:1,inputText:'合成语音问题 '+n,
              status,text,...(status==='waiting'?{}:{route:'A'})};
          };
          let latestText='',latestCard=null,lastSnapshot=null;
          const projectVoice=(n,status)=>{
            const row=voiceRecord(n,status),records=[...voiceRows.slice(-2),row];
            const snapshot={phase:latestText?'done':'idle',detail:latestText,taskId:null,receiptCurrent:false,
              ...(latestText?{replySource:'local_chat'}:{}),dshTextOnly:true,dshTextReceiver:'deepseek',
              officialWorkbench:{available:false},nativeMicControl:true,nativeFirstControls:{text:true,stop:false},
              voice:{...uiVoice,asrBusy:status!=='answer'},
              nativeFirstDecision:{scope:id(1234),records}};
            if(status==='answer'){
              latestText=row.text;snapshot.phase='done';snapshot.detail=latestText;snapshot.replySource='local_chat';
              voiceRows.push(row);
            }
            snapshot.nativeConversation={scope:id(1234),records:[...voiceRows]};lastSnapshot=snapshot;
            XukongPet.render(snapshot);XukongPet.observeHost(snapshot);__kwNativeReport();
            if(status!=='answer')return null;
            XukongPet.briefingDiagnostic();
            return [...document.querySelectorAll('#task-briefs > .pet-brief')].find(
              node=>node.querySelector('.pet-brief-summary').textContent.startsWith('原生语音答复 '+n+'。'));
          };
          const voiceLayouts=[];
          r.voiceChurn=true;r.nativeVoiceSlot=true;r.voiceFocus=false;
          // An unmapped/offscreen native window cannot genuinely obtain
          // desktop focus. Model the *sticky CSS match* at this one test
          // seam while all layout and paint consumers remain production JS.
          const voiceRail=$('task-briefs'),nativeMatches=voiceRail.matches.bind(voiceRail);
          let stickyFocus=false;
          voiceRail.matches=selector=>selector===':hover, :focus-within'&&stickyFocus?true:nativeMatches(selector);
          for(let n=1;n<=9;n++){
            projectVoice(n,'waiting');projectVoice(n,'provisional');
            latestCard=projectVoice(n,'answer');
            if(n===1&&latestCard){
              latestCard.querySelector('.pet-brief-main').focus();
              stickyFocus=true;
              r.voiceFocus=voiceRail.matches(':hover, :focus-within');
            }
            const q=latestCard?.getBoundingClientRect(),ball=$('summon').getBoundingClientRect(),
              layout=JSON.parse(window.fixtureLayout);
            r.voiceChurn=r.voiceChurn&&document.querySelectorAll('#task-briefs .pet-brief[data-ordinary-a=true]').length===1&&!!q&&clean(q,ball)&&
              hitsFixtureLatest(latestCard)&&getComputedStyle(latestCard).visibility!=='hidden'&&
              getComputedStyle(latestCard).display!=='none';
            const mic=layout.areas[layout.nativeMic];
            r.nativeVoiceSlot=r.nativeVoiceSlot&&!!mic&&q&&
               (q.right<=mic[0]||q.left>=mic[2]||q.bottom<=mic[1]||q.top>=mic[3]);
            voiceLayouts.push(window.fixtureLayout);
          }
          stickyFocus=false;voiceRail.matches=nativeMatches;
          r.voiceLayouts=voiceLayouts;
          r.voiceDiagnostics=Object.fromEntries(['hostA','projectedA','admittedA','paintedA'].map(k=>
              [k,XukongPet.briefingDiagnostic()[k]-beforeDiagnostics[k]]));
          if(latestCard){
            latestCard.querySelector('.pet-brief-main').onclick({isTrusted:true});
            const rows=$('native-conversation-list'),first=rows.firstElementChild;
            scroll.scrollTop=0;
            projectVoice(10,'waiting');projectVoice(10,'provisional');projectVoice(10,'answer');
            r.readerNewNotice=!$('receipt-latest').hidden&&rows.firstElementChild===first&&rows.children.length===10;
            $('receipt-latest').onclick({isTrusted:true});
            r.readerUpdated=rows.lastElementChild.querySelector('.conversation-assistant').textContent===latestText&&scroll.scrollTop>0;
            $('close-panel').onclick();__kwNativeReport();
          }else r.readerNewNotice=r.readerUpdated=false;
          // Actual WebKit DOM and the production expiry clock, advanced
          // explicitly in the test rather than making device activity.
          const monotonic=performance.now.bind(performance);
          Object.defineProperty(performance,'now',{configurable:true,value:()=>monotonic()+8200});
          XukongPet.render(lastSnapshot);XukongPet.observeHost(lastSnapshot);__kwNativeReport();
          r.autoExpiry=document.querySelectorAll('#task-briefs .pet-brief[data-ordinary-a=true]').length===0;
          XukongPet.openConversation();__kwNativeReport();
          r.reopenHistory=$('native-conversation-list').children.length===10;
          const empty={...lastSnapshot,nativeFirstDecision:{scope:id(2345),records:[]},
              nativeConversation:{scope:id(2345),records:[]}};
          XukongPet.render(empty);XukongPet.observeHost(empty);__kwNativeReport();
          r.scopeCleared=$('native-conversation-list').children.length===0;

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
        voice_layouts=result[0].pop("voiceLayouts")
        for layout in voice_layouts:
            parsed=validated_native_first_layout(layout,16,native_mic=True)
            self.assertIsNotNone(parsed)
            self.assertTrue(parsed[1], "native mic slot remains separate during active voice")
        self.assertEqual(result[0].pop("voiceDiagnostics"),dict(hostA=9,projectedA=9,admittedA=9,paintedA=9))
        self.assertTrue(result[0].pop("voiceFocus"), "synthetic WebKit focus exercises the formerly sticky gate")
        for key in ("voiceChurn","nativeVoiceSlot","readerNewNotice","readerUpdated","autoExpiry","reopenHistory","scopeCleared"):
            self.assertTrue(result[0].pop(key),key)
        self.assertEqual(result, [dict(compact=True,previewGone=True,question=True,heading=True,closeCompact=True,previewVisible=True,owner='receipt',match=True,
           onlyLiteral=True,bodyVisible=True,scrollable=True,closeVisible=True,unrelated='none',
           commands='none',canReadEnd=True,railFollows=True,readerFollows=True,
           readerDirections=['below','below','above','above','below','below'],nineAnswers=True)])
