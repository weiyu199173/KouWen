"""Actual Linux runner callbacks; synthetic WM/origin, no device input."""
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch
from desktop.native import linux_overlay as overlay
from desktop.native.test_linux_native_pin import LargeRunner
from desktop.native import test_linux_drag_stability as harness


class DeferredWindow(harness._Window):
    def __init__(self):
        super().__init__();self.defer=False;self.requested=None;self.callbacks={}
        self.origin_unknown=False
    def connect(self,name,fn):self.callbacks[name]=fn
    def move(self,x,y):
        if not self.defer:return super().move(x,y)
        self.moves.append((x,y));self.requested=(x,y)
    def get_position(self):return self.requested or self.xy
    def get_origin(self):return (False,0,0) if self.origin_unknown else (True,*self.xy)


class MotionTimeoutRecovery(unittest.TestCase):
    def scenario(self,change):
        clock=[10.]
        def exercise(r):
            r.startup();before=r.center();old=r.view.anchors[-1];box=list(r.box)
            r.layout(old[0],box,[[14,12,44,38,13]]) # another real-shaped control
            r.window.defer=True
            r.pointer("begin",1,*before);r.pointer("move",1,before[0]+50,before[1])
            poll=r.timers[-1][1]
            self.assertEqual(r.timers[-1][0],20)
            self.assertNotEqual(r.window.get_position(),r.window.xy)
            clock[0]+=.55
            if change=="unknown":r.window.origin_unknown=True
            elif change=="clamped":r.window.xy=(r.window.xy[0]+10,r.window.xy[1])
            elif change=="scale":r.view.get_scale_factor=lambda:2
            self.assertFalse(poll())
            fresh=r.view.anchors[-1]
            self.assertGreater(fresh[0],old[0],"expired WM transaction needs fresh placement witness")
            expected=((tuple(box)+(min(r.ORB)/2,)),) if change=="unchanged" else ()
            self.assertEqual(r.shape.rows[-1][1],expected)
            n=len(r.window.moves);r.pointer("move",1,900,500);r.pointer("end",1,900,500)
            self.assertEqual(len(r.window.moves),n,"expired gesture still moved the carrier")
            r.layout(old[0],box,[[14,12,44,38,13]])
            self.assertEqual(r.shape.rows[-1][1],expected,"old layout restored retired controls")
            if change=="unknown":
                r.acknowledge(fresh);self.assertEqual(r.shape.rows[-1][1],())
                r.window.origin_unknown=False
            r.window.defer=False;r.window.requested=None
            r.layout(fresh[0],r.requested_box(fresh),[[14,12,44,38,13]])
            self.assertEqual(len(r.shape.rows[-1][1]),2)
            self.assertEqual(r.shape.rows[-1][2],2 if change=="scale" else 1)
            actual=r.center();r.pointer("begin",2,*actual);r.pointer("move",2,actual[0]+18,actual[1])
            if r.requested_box()!=r.box:r.acknowledge()
            self.assertAlmostEqual(r.center()[0],actual[0]+18,delta=1)
            r.pointer("end",2,*r.center())
        with patch.object(harness,"_Window",DeferredWindow),patch.object(overlay.time,"monotonic",side_effect=lambda:clock[0]):
            LargeRunner(exercise)

    def test_wm_timeout_requires_new_exact_stop_gesture_on_reconfirmed_shape(self):
        try:
            import gi
            gi.require_version("Pango","1.0")
            from gi.repository import Pango
        except (ImportError,ValueError):self.skipTest("GI source dependency unavailable")
        from desktop.native import conversation_window
        from desktop.native.test_native_first_gesture import Event
        clock=[10.];stops=[];choice=object();device=object();window=object()
        class FirstRunner(LargeRunner):
            def layout(self,number,box,extra=()):
                self.box=box;l,t,r,b=box
                self.stop_area=[14,12,44,38,13]
                assert b<=12 or t>=38 or r<=14 or l>=44
                self.manager.emit("xukongOverlayLayout",dict(w=388,h=540,scale=1,
                    placement=number,orb=box,areas=[box+[min(self.ORB)/2],self.stop_area],
                    focus=[],nativeKeyboard=-1,nativeStop=1))
        class Gesture(harness._Stub):
            def __init__(self):self.callbacks={}
            def connect(self,name,cb):self.callbacks[name]=cb
        gesture=Gesture()
        def setup(r,server,gtk):
            r.gesture=gesture
            gtk.GestureMultiPress=NS(new=lambda *_:gesture)
            gtk.EventSequenceState=NS(CLAIMED=1)
            server.core=NS(native_first_user_actions=lambda:{"stop_choices":lambda:(choice,),
                "stop_choice":lambda c:(stops.append(c),"computer_requested")[1]})
        now=[1000]
        def event(*_,pressed):
            now[0]+=10;return Event("press" if pressed else "release",window,device,now[0])
        def exercise(r):
            r.startup();before=r.center();old=r.view.anchors[-1]
            click=lambda event:gesture.callbacks[event](gesture,1,29,25)
            click("pressed") # old legitimate pending Stop gesture must not survive drag
            r.window.defer=True;r.pointer("begin",1,*before);r.pointer("move",1,before[0]+50,before[1])
            poll=r.timers[-1][1];clock[0]+=.55;self.assertFalse(poll())
            fresh=r.view.anchors[-1]
            click("released");click("pressed");click("released")
            self.assertEqual(stops,[])
            r.layout(old[0],list(r.box));click("pressed");click("released");self.assertEqual(stops,[])
            r.acknowledge(fresh)
            self.assertNotEqual(r.window.get_position(),r.window.xy,"fake GTK exposes stale request")
            self.assertIn(tuple(r.stop_area),r.shape.rows[-1][1])
            click("pressed")
            r.window.xy=(r.window.xy[0]+2,r.window.xy[1]) # actual carrier changed despite stale GTK request
            click("released");self.assertEqual(stops,[])
            click("pressed");click("released");self.assertEqual(stops,[choice])
        with patch.object(harness,"_Window",DeferredWindow),patch.object(overlay.time,"monotonic",side_effect=lambda:clock[0]),patch.object(conversation_window,"NativeConversationWindow",return_value=harness._Stub()),patch.object(overlay,"native_first_pointer_event",side_effect=event):
            FirstRunner(exercise,setup=setup)

    def test_actual_offscreen_mic_slot_retires_and_recovers_only_from_fresh_layout(self):
        from desktop.native.test_linux_mic_drag_lifecycle import NativeMicDragLifecycle
        from desktop.native import native_mic_control as control
        for unknown in (False,True):
            with self.subTest(unknown_origin=unknown):
                def scenario(r,m,tick,valid,actions,state):
                    before=r.center();old=r.view.anchors[-1];slot=m.slot
                    dev,win=object(),object()
                    self.assertTrue(m.gesture.press("pointer",dev,win,100,True,(slot,r.window.xy),state[0]))
                    r.window.defer=True;r.pointer("begin",1,*before);r.pointer("move",1,before[0]+44,before[1])
                    poll=next(fn for delay,fn in reversed(r.timers) if delay==20)
                    tick(.56)
                    if unknown:r.window.origin_unknown=True
                    self.assertFalse(poll());fresh=r.view.anchors[-1]
                    self.assertGreater(fresh[0],old[0]);self.assertIsNone(m.slot)
                    self.assertFalse(m.allow_enable())
                    r.layout(old[0],list(r.box));self.assertIsNone(m.slot)
                    if unknown:
                        r.acknowledge(fresh);self.assertIsNone(m.slot)
                        for _ in range(6):tick(.16)
                        self.assertEqual(actions,["missing"],"unknown origin keeps original watchdog")
                        state[0]=control.MicView(1,2,"off",False,"enable","fixture")
                        r.window.origin_unknown=False
                    r.acknowledge(fresh);tick(.1)
                    self.assertTrue(m._allocated());self.assertTrue(m.shown);self.assertTrue(m.allow_enable())
                    self.assertIn(m.slot[1],r.shape.rows[-1][1]);self.assertNotEqual(m.slot,slot)
                    self.assertIsNone(m.gesture.release("pointer",dev,win,200,True,(m.slot,r.window.xy),state[0]))
                    self.assertEqual(actions,["missing"] if unknown else [])
                NativeMicDragLifecycle.run_scenario(self,scenario,window_class=DeferredWindow)

    def test_wm_refused_move_exact_previous_carrier_retires_only_old_control(self):self.scenario("unchanged")
    def test_wm_clamped_move_does_not_reuse_old_origin(self):self.scenario("clamped")
    def test_wm_unknown_origin_keeps_all_shapes_closed_until_actual_witness(self):self.scenario("unknown")
    def test_wm_scale_change_never_reuses_old_hit_regions(self):self.scenario("scale")
