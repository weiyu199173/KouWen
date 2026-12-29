"""The original runner and actual offscreen WebKit layout IPC, no real device.

The WM and orb pointer coordinates are deterministic doubles. The WebKit
script, raw layout message, asynchronous force-report recursion and native
GTK microphone widget are real; no input, audio, model or screenshot.
"""
import json,unittest
from desktop.native import linux_overlay as overlay
from desktop.native import test_linux_mic_drag_lifecycle as lifecycle


class NativeMotionReportFeedback(unittest.TestCase):
    def test_actual_webkit_missing_mic_does_not_force_its_own_layout_during_drag(self):
        try:
            import gi
            gi.require_version("Gtk","3.0");gi.require_version("WebKit2","4.1")
            from gi.repository import Gtk,GLib,WebKit2 as Web
            if not Gtk.init_check(None)[0]:self.skipTest("GTK unavailable")
        except (ImportError,ValueError):self.skipTest("GTK/WebKit unavailable")
        def scenario(r,m,tick,valid,actions,state):
            # The real injected layout script reads these fixture elements.
            # Initially the legitimate voice shortcut is hidden/collapsed.
            l,t,rr,b=r.box
            mx=l-34 if l>=42 else rr+6;my=(t+b)/2-13
            page=f"""<!doctype html><html><head><meta charset="utf-8">
              <meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
              </head><body style="margin:0">
              <div id="summon" style="position:absolute;left:{l}px;top:{t}px;width:{rr-l}px;height:{b-t}px"></div>
              <div id="voice" hidden style="position:absolute;left:{mx}px;top:{my}px;width:28px;height:26px;border-radius:12px"></div>
              <script>{overlay.NATIVE_MIC_SCRIPT}</script></body></html>"""
            manager=Web.UserContentManager()
            web=Web.WebView(web_context=Web.WebContext.new_ephemeral(),user_content_manager=manager)
            win=Gtk.OffscreenWindow();win.add(web);win.set_default_size(388,540)
            received=[];forced=[];errors=[];cap=48;dispatch=[True]
            def receive(_mgr,message):
                if not dispatch[0]:return
                try:
                    row=json.loads(message.get_js_value().to_string())
                    if row["placement"]!=r.view.anchors[-1][0]:return
                    # Never let a failing implementation hang the test
                    # process or continue flooding after the bounded repro.
                    if len(received)>=cap:return
                    received.append(row)
                    r.box=row["orb"]
                    r.manager.emit("xukongOverlayLayout",row)
                except Exception as e:errors.append(type(e).__name__)
            manager.connect("script-message-received::xukongOverlayLayout",receive)
            manager.register_script_message_handler("xukongOverlayLayout")
            manager.register_script_message_handler("xukongPetMove")
            original=r.view.run_javascript
            def bridge(script,*args):
                original(script,*args)
                if script=="window.__kwNativeReport?.()":forced.append(script)
                if script.startswith("window.__kwNativeReport?.(") or script.startswith("window.__kwNativeAnchor?.("):
                    if len(received)<cap:web.run_javascript(script,None,None,None)
            def pump(ms):
                loop=GLib.MainLoop()
                timer=GLib.timeout_add(ms,lambda:(loop.quit(),False)[1])
                try:loop.run()
                finally:
                    if GLib.MainContext.default().find_source_by_id(timer):GLib.source_remove(timer)
            def wait(predicate):
                for _ in range(80):
                    if predicate():return True
                    pump(50)
                return predicate()
            anchor=r.view.anchors[-1]
            def loaded(v,event):
                if event==Web.LoadEvent.FINISHED:
                    v.run_javascript("window.__kwNativeAnchor?.("+",".join(map(json.dumps,anchor))+")",None,None,None)
            web.connect("load-changed",loaded);win.show_all();web.load_html(page,None)
            try:
                self.assertTrue(wait(lambda:bool(received)),errors)
                self.assertEqual(received[-1]["nativeMic"],-1)
                self.assertIsNone(m.slot)
                r.view.run_javascript=bridge
                start=r.center();before=len(received);f0=len(forced);a0=len(r.view.anchors)
                r.pointer("begin",1,*start)
                for dx in (20,32,44):
                    r.pointer("move",1,start[0]+dx,start[1]);pump(80)
                # Holder stays down; no DOM geometry changed. The old bug
                # asynchronously re-posted the same raw row indefinitely.
                pump(400)
                self.assertEqual(len(r.view.anchors),a0)
                self.assertAlmostEqual(r.center()[0],start[0]+44,delta=1)
                self.assertLessEqual(len(forced)-f0,3,("forced",len(forced)-f0,"raw",len(received)-before))
                self.assertLess(len(received),cap,"raw WebKit reports saturated")
                self.assertEqual(actions,[])
                self.assertEqual(errors,[])
                # A genuine later visible shortcut must still be admitted
                # from a fresh real layout, without opening the microphone.
                web.run_javascript("document.getElementById('voice').hidden=false;window.__kwNativeReport()",None,None,None)
                self.assertTrue(wait(lambda:m.slot is not None),errors)
                tick();valid();self.assertFalse(m.allow_enable())
                r.pointer("end",1,*r.center())
                self.assertTrue(wait(lambda:m.slot is not None and m.allow_enable()),errors)
                tick();valid();self.assertEqual(actions,[])
            finally:
                dispatch[0]=False;r.view.run_javascript=original
                win.destroy()
        lifecycle.NativeMicDragLifecycle.run_scenario(self,scenario,starting=False)
