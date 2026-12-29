"""Actual native runner + actual GTK NativeMicButton/watchdog, no device input.

The monitor/WM and trusted orb report wire are deterministic doubles. Only our
offscreen GTK widget is allocated; the microphone action callbacks record
software facts and never start capture or call a service.
"""
import unittest
from unittest.mock import patch
from types import SimpleNamespace as NS

from desktop.native import native_mic_control as control
from desktop.native.test_linux_native_pin import LargeRunner
from desktop.native import test_linux_drag_stability as harness


class MicRunner(LargeRunner):
    def layout(self,number,box,extra=(),*,missing=False):
        self.box=box;l,t,r,b=box
        x=l-34 if l>=42 else r+6
        y=max(8,min(506,(t+b)/2-13))
        mic=[x,y,x+28,y+26,12]
        assert 0<=x<x+28<=388 and 0<=y<y+26<=540
        areas=[list(box)+[min(self.ORB)/2],*extra]
        if not missing:areas.append(mic)
        self.manager.emit("xukongOverlayLayout",dict(w=388,h=540,scale=1,placement=number,
            orb=box,areas=areas,focus=[],nativeMic=-1 if missing else len(areas)-1))

    def startup(self):
        self.layout(0,[202,390,380,532]);self.acknowledge()
        self.startup_callback=self.timers[0][1]
        self.mic_callback=self.timers[1][1]
        assert self.startup_callback() is False
        assert self.window.opacity==1


class NativeMicDragLifecycle(unittest.TestCase):
    def run_scenario(self,scenario,window_class=harness._Window,starting=True):
        try:
            import gi
            gi.require_version("Gtk","3.0")
            from gi.repository import Gtk,Gdk
            if not Gtk.init_check(None)[0]:self.skipTest("GTK unavailable")
        except (ImportError,ValueError):self.skipTest("GTK unavailable")
        from desktop.native.vis_theme import native_mic_css,gtk_priority
        provider=Gtk.CssProvider();provider.load_from_data(native_mic_css("black","light"))
        screen=Gdk.Screen.get_default();Gtk.StyleContext.add_provider_for_screen(screen,provider,gtk_priority(Gtk))
        w=Gtk.OffscreenWindow();o=Gtk.Overlay();v=Gtk.DrawingArea()
        v.set_size_request(388,540);o.add(v);w.add(o);w.set_default_size(388,540);w.show_all()
        state=[control.MicView(1,1,"listening" if starting else "off",starting,
                              "mute" if starting else "enable","fixture")]
        actions=[];clock=[10.];native=[];cls=control.NativeMicButton
        def mute_missing():actions.append("missing")
        def ordinary():actions.append("explicit")
        def setup(r,server,gtk):
            gtk.Overlay=harness._Stub
            server.core=NS(native_interaction_actions=lambda **_:{"enable":ordinary,"mute":ordinary,
                           "mute_missing_slot":mute_missing},native_interaction_mic_view=lambda:state[0])
        def factory(_gtk,_gdk,window,_view,_overlay,*args,**kwargs):
            mic=cls(Gtk,Gdk,window,v,o,*args,**kwargs);native.append(mic);return mic
        def drain():
            w.check_resize()
            while Gtk.events_pending():Gtk.main_iteration_do(False)
        def wrapped(r):
            r.startup();m=native[0];drain();m.refresh();drain()
            self.assertTrue(m._allocated(), (m.slot,m.shown,m.button.get_allocation(),m.button.translate_coordinates(v,0,0)))
            def tick(dt=.16):
                clock[0]+=dt;drain();r.mic_callback();drain()
            def valid():
                self.assertTrue(m._allocated())
                self.assertTrue(m.shown)
                self.assertIn(m.slot[1],r.shape.rows[-1][1])
                self.assertEqual(actions,[])
            scenario(r,m,tick,valid,actions,state)
        try:
            with patch.object(harness,"_Window",window_class),patch.object(control,"NativeMicButton",side_effect=factory),patch.object(control.time,"monotonic",side_effect=lambda:clock[0]):
                MicRunner(wrapped,setup=setup)
        finally:
            w.destroy();Gtk.StyleContext.remove_provider_for_screen(screen,provider)

    def test_stationary_hold_and_slow_pure_translation_no_fabricated_or_lost_mic(self):
        def scenario(r,m,tick,valid,actions,state):
            start=r.center();slot=m.slot;anchors=len(r.view.anchors)
            r.pointer("begin",1,*start)
            # Same current geometry report arrives while held.
            r.layout(r.view.anchors[-1][0],r.box)
            for _ in range(6):tick()
            self.assertEqual(actions,[],"stationary verified hold must not invoke missing-slot mute")
            valid()
            # Hold and move for well over the actual watchdog interval,
            # without any DOM report: local window/shape truly translates.
            for dx in (12,24,36,48,60,72,84,96,108,120):
                r.pointer("move",1,start[0]+dx,start[1]);tick();valid()
                self.assertEqual(m.slot,slot)
                self.assertEqual(len(r.view.anchors),anchors)
            self.assertAlmostEqual(r.center()[0],start[0]+120,delta=1)
            r.pointer("end",1,*r.center())
            if r.view.anchors[-1][0]!=slot[0]:r.acknowledge()
            else:r.layout(slot[0],r.box)
            tick();valid()
        self.run_scenario(scenario)

    def test_pure_carrier_translation_without_renderer_report_keeps_original_widget(self):
        def scenario(r,m,tick,valid,actions,state):
            start=r.center();slot=m.slot;initial=len(r.view.anchors)
            d,win=object(),object()
            self.assertTrue(m.gesture.press("pointer",d,win,100,True,(slot,r.window.xy),state[0]))
            r.pointer("begin",1,*start)
            r.pointer("move",1,start[0]+20,start[1])
            for _ in range(6):tick()
            self.assertEqual(actions,[],"pure carrier move must not invoke missing-slot mute")
            valid();self.assertEqual(m.slot,slot)
            self.assertEqual(len(r.view.anchors),initial)
            self.assertIsNone(m.gesture.release("pointer",d,win,200,True,(slot,r.window.xy),state[0]))
        self.run_scenario(scenario)

    def test_edge_reflow_restores_fresh_real_mic_during_same_drag(self):
        def scenario(r,m,tick,valid,actions,state):
            r.pointer("begin",1,*r.center())
            for x,y in ((1350,800),(90,110),(1350,800),(90,110)):
                r.pointer("move",1,x,y)
                if not r.shape.rows[-1][1] or r.requested_box()!=r.box:
                    # New anchor transaction legitimately retires the old
                    # slot: it must not be treated as the current geometry.
                    self.assertIsNone(m.slot)
                    r.acknowledge()
                for _ in range(6):tick()
                self.assertEqual(actions,[],"fresh edge layout must not invoke missing-slot mute")
                valid()
            r.pointer("end",1,*r.center())
            r.acknowledge();tick();valid()
        self.run_scenario(scenario)

    def test_genuinely_missing_slot_during_drag_still_mutes_once(self):
        def scenario(r,m,tick,valid,actions,state):
            r.pointer("begin",1,*r.center())
            r.layout(r.view.anchors[-1][0],r.box,missing=True)
            self.assertIsNone(m.slot)
            for _ in range(4):tick()
            self.assertEqual(actions,[])
            tick(.16);self.assertEqual(actions,["missing"])
            for _ in range(10):tick()
            self.assertEqual(actions,["missing"])
        self.run_scenario(scenario)

    def test_scale_and_missing_origin_retire_translated_control(self):
        for callback in ("scale","origin"):
            with self.subTest(callback=callback):
                def scenario(r,m,tick,valid,actions,state):
                    r.pointer("begin",1,*r.center())
                    if callback=="scale":r.view.get_scale_factor=lambda:2
                    else:r.window.get_origin=lambda:(False,0,0)
                    tick();self.assertIsNone(m.slot)
                    for _ in range(6):tick()
                    self.assertEqual(actions,["missing"])
                self.run_scenario(scenario)

    def test_unallocated_native_widget_is_not_a_stop_entry(self):
        def scenario(r,m,tick,valid,actions,state):
            # A DOM proposal alone cannot reset the actual watchdog.
            with patch.object(m,"_allocated",return_value=False):
                for _ in range(8):
                    r.layout(r.view.anchors[-1][0],r.box);tick()
            self.assertEqual(actions,["missing"])
        self.run_scenario(scenario)

    def test_dragging_muted_mic_visible_but_cannot_enable(self):
        def scenario(r,m,tick,valid,actions,state):
            self.assertTrue(m.button.get_sensitive())
            r.pointer("begin",1,*r.center());tick()
            valid();self.assertFalse(m.button.get_sensitive())
            self.assertFalse(m.allow_enable())
            r.pointer("move",1,r.center()[0]+15,r.center()[1]);tick();valid()
            self.assertFalse(m.button.get_sensitive())
            r.pointer("end",1,*r.center());r.acknowledge();tick()
            valid();self.assertTrue(m.button.get_sensitive())
            self.assertTrue(m.allow_enable())
        self.run_scenario(scenario,starting=False)

    def test_pending_wm_translation_confirm_and_expiry(self):
        class DeferredWindow(harness._Window):
            def __init__(self):
                super().__init__();self.defer=False;self.requested=None;self.callbacks={}
            def connect(self,name,fn):self.callbacks[name]=fn
            def move(self,x,y):
                if not self.defer:return super().move(x,y)
                self.moves.append((x,y));self.requested=(x,y)
            def get_position(self):return self.requested or self.xy
            def get_origin(self):return True,*self.xy
            def confirm(self):
                self.xy=self.requested;self.requested=None
                self.callbacks["configure-event"](self,None)
        for acknowledge in (True,False):
            with self.subTest(acknowledge=acknowledge):
                def scenario(r,m,tick,valid,actions,state):
                    r.window.defer=True;before=r.center();slot=m.slot
                    r.pointer("begin",1,*before)
                    r.pointer("move",1,before[0]+20,before[1])
                    self.assertNotEqual(r.window.get_position(),r.window.xy)
                    tick(.16);valid();self.assertEqual(m.slot,slot)
                    self.assertEqual(m._actual_origin(),r.window.xy)
                    poll=r.timers[-1][1]
                    self.assertTrue(poll())
                    if acknowledge:
                        r.window.confirm()
                        for _ in range(7):tick();valid()
                        self.assertAlmostEqual(r.center()[0],before[0]+20,delta=1)
                        self.assertEqual(m.slot,slot)
                    else:
                        tick(.4);self.assertFalse(poll());self.assertIsNone(m.slot)
                        for _ in range(6):tick()
                        self.assertEqual(actions,["missing"])
                self.run_scenario(scenario,window_class=DeferredWindow)
