"""Controlled Host facts/own-shape/gesture tests, no actual desktop, API or mic."""
import dataclasses
import json
from types import SimpleNamespace
import unittest

from .takeover_controls import (TakeoverControls,TakeoverState,layout,eligible,
                                _row_coverage,bind_native_primary)
from .takeover_overlay import open_authorized_takeover
from .takeover_view import html,stage_script,render_ack
from .x11_pet_shape import spans


class Fixture:
    def __init__(self):
        self.now=100.
        self.state=None
        self.geometry=(1441,872,1)
        self.real=True;self.areas=();self.scale=1
        self.paints=[];self.shapes=[];self.actions=[];self.loss=[];self.hides=0
        def shape(areas,scale):
            self.areas=tuple(areas);self.scale=scale;self.shapes.append(self.areas)
        def hide():self.hides+=1
        def dispatch(action):self.actions.append(action);return True
        self.gate=TakeoverControls(read_state=lambda:self.state,set_shape=shape,
            verify_shape=lambda areas,scale:self.areas==tuple(areas) and (not areas or self.scale==scale),
            paint=self.paints.append,hide_surface=hide,native_live=lambda:self.real,
            dispatch=dispatch,on_unavailable=self.loss.append,clock=lambda:self.now)
    def live(self):
        self.state=TakeoverState(object(),object(),object(),1,1,1,130.,True,True,True,"acting","recording",None)
        return self.state
    def change(self,**kw):
        self.state=dataclasses.replace(self.state,serial=self.state.serial+1,**kw)
        return self.state
    def refresh(self):return self.gate.refresh(*self.geometry)
    def ack(self):return self.gate.rendered(self.paints[-1]["revision"],*self.geometry)
    def click(self,name,when=10):
        r=getattr(layout(*self.geometry),name)
        x,y=(r[0]+r[2])/2,(r[1]+r[3])/2
        a=self.gate.press(x,y,button=1,event_time=when,native_event=True)
        b=self.gate.release(x,y,button=1,event_time=when+20,native_event=True)
        return a,b


class Controls(unittest.TestCase):
    def test_zero_default_or_chat_permission_never_opens_or_paints(self):
        f=Fixture()
        self.assertFalse(f.refresh());self.assertEqual(f.paints,[]);self.assertEqual(f.areas,())
        s=f.live();f.state=dataclasses.replace(s,active=False)
        self.assertFalse(f.refresh());self.assertFalse(f.gate.ready)
        self.assertFalse(f.click("stop")[1]);self.assertEqual(f.actions,[])
        # Actual native entry returns before GI or monitor query when there is
        # no true operation scope. This is never a new QA demo startup.
        ignored=[]
        self.assertIsNone(open_authorized_takeover(read_state=lambda:f.state,
                            read_workarea=lambda _:self.fail("not permitted"),
                            dispatch=ignored.append,on_unavailable=ignored.append))
        self.assertEqual(ignored,[])

    def test_ack_exact_current_state_enables_only_two_local_areas(self):
        f=Fixture();current=f.live();self.assertFalse(f.refresh())
        self.assertEqual(f.areas,());self.assertFalse(f.click("microphone")[1])
        rev=f.paints[-1]["revision"]
        self.assertFalse(f.gate.rendered(rev+1,*f.geometry))
        self.assertFalse(f.gate.rendered(rev,f.geometry[0]+1,*f.geometry[1:]))
        self.assertTrue(f.ack());self.assertTrue(f.gate.ready)
        r=layout(*f.geometry)
        self.assertEqual(f.areas,(r.microphone,r.stop))
        for x,y in ((720,40),(0,0),(900,300),(10,500),(r.microphone[0],r.microphone[1])):
            self.assertFalse(f.gate.press(x,y,button=1,event_time=10,native_event=True))
        self.assertEqual(f.click("microphone"),(True,True))
        self.assertEqual([x.action for x in f.actions],["temporary_mute"])
        self.assertIs(f.actions[0].state,current)
        self.assertEqual(f.click("microphone",50),(False,False)) # no repeat same request version

    def test_mute_retains_stop_during_actual_state_transition(self):
        f=Fixture();f.live();f.refresh();self.assertTrue(f.ack());f.click("microphone")
        state=f.change(microphone="muting",release_known=None)
        f.refresh()
        self.assertEqual(f.areas,(layout(*f.geometry).stop,))
        self.assertFalse(f.click("microphone")[1])
        self.assertEqual(f.click("stop",40),(True,True))
        self.assertIs(f.actions[-1].state,state)
        self.assertEqual(f.actions[-1].action,"stop_operation")
        self.assertTrue(f.ack())
        self.assertEqual(f.areas,(layout(*f.geometry).stop,))
        f.change(microphone="muted",release_known=False);f.refresh();self.assertTrue(f.ack())
        self.assertEqual(f.paints[-1]["mic"],"unknown")
        self.assertFalse(f.click("microphone")[1])
        state=f.change(microphone="muted",release_known=True);f.refresh();self.assertTrue(f.ack())
        self.assertEqual(f.click("microphone",90),(True,True))
        self.assertIs(f.actions[-1].state,state)
        self.assertEqual(f.actions[-1].action,"resume_microphone")
        # A request is not evidence of actual fresh microphone or task stop.

    def test_new_task_or_revision_cannot_inherit_old_press_or_partial_shape(self):
        f=Fixture();original=f.live();f.refresh();f.ack()
        r=layout(*f.geometry).stop;x,y=(r[0]+r[2])/2,(r[1]+r[3])/2
        self.assertTrue(f.gate.press(x,y,button=1,event_time=10,native_event=True))
        f.change(task=object(),revision=2,turn=2)
        f.refresh();self.assertEqual(f.areas,())
        self.assertFalse(f.gate.release(x,y,button=1,event_time=20,native_event=True))
        self.assertFalse(f.click("stop")[1]);self.assertTrue(f.ack())
        self.assertFalse(f.gate.release(x,y,button=1,event_time=25,native_event=True))
        self.assertEqual(f.actions,[])
        f.state=original;self.assertFalse(f.refresh())
        self.assertEqual(f.areas,());self.assertIn("stale_state",f.loss)

    def test_terminal_revocation_expiry_and_source_loss_clear_visual_and_never_replay(self):
        for kind in ("normal","revoke","expiry","secure","shape","render_timeout"):
            with self.subTest(kind=kind):
                f=Fixture();s=f.live();f.refresh()
                if kind!="render_timeout":self.assertTrue(f.ack())
                if kind=="normal":f.state=None
                elif kind=="revoke":f.state=dataclasses.replace(s,authorized=False)
                elif kind=="expiry":f.now=131
                elif kind=="secure":f.real=False
                elif kind=="shape":f.areas=((0,0,20,20,0),)
                else:f.now+=2
                self.assertFalse(f.refresh())
                self.assertEqual(f.areas,());self.assertEqual(f.paints[-1],None)
                self.assertGreaterEqual(f.hides,1)
                self.assertFalse(f.click("stop")[1])
                f.state=s;f.now=100;f.real=True
                self.assertFalse(f.refresh());self.assertEqual(f.areas,())

    def test_dispatch_unknown_never_retries_or_uses_new_scope(self):
        f=Fixture();f.live();f.refresh();f.ack()
        def fault(_):raise RuntimeError("private details")
        f.gate._dispatch=fault
        self.assertEqual(f.click("microphone"),(True,False))
        self.assertEqual(f.areas,());self.assertIn("dispatch_unknown",f.loss)
        self.assertFalse(f.click("microphone")[1])
        self.assertNotIn("private details",repr(f.loss))

    def test_unknown_nonboolean_receipts_do_not_enable_reissue_but_literal_false_does(self):
        for value in (None,1,{"accepted":True},object()):
            with self.subTest(receipt_type=type(value).__name__):
                f=Fixture();f.live();f.refresh();f.ack()
                calls=[]
                f.gate._dispatch=lambda req:calls.append(req) or value
                self.assertEqual(f.click("microphone"),(True,False))
                self.assertEqual(f.areas,());self.assertIn("dispatch_unknown",f.loss)
                self.assertFalse(f.click("microphone",90)[1]);self.assertEqual(len(calls),1)
        f=Fixture();f.live();f.refresh();f.ack();calls=[]
        f.gate._dispatch=lambda req:calls.append(req) or False
        self.assertEqual(f.click("microphone"),(True,False))
        self.assertEqual(f.click("microphone",90),(True,False))
        self.assertEqual(len(calls),2);self.assertEqual(f.loss,[])

    def test_destroy_or_repeated_close_never_queries_dead_native_shape(self):
        f=Fixture();f.live();f.refresh();f.ack()
        self.assertFalse(f.gate.close())
        def dead(*_):self.fail("late access to destroyed own surface")
        f.gate._set=f.gate._verify=f.gate._paint=dead
        self.assertFalse(f.gate.close());self.assertFalse(f.refresh())
        self.assertFalse(f.gate.rendered(1,*f.geometry))
        self.assertFalse(f.click("stop")[1])
        g=Fixture();g.live();g.refresh();g.ack()
        g.gate._set=g.gate._verify=g.gate._paint=dead
        self.assertTrue(g.gate.surface_lost())
        self.assertFalse(g.gate.close());self.assertIn("native_surface_lost",g.loss)
        self.assertFalse(g.click("stop")[1])

    def test_primary_release_same_visible_rectangle_and_native_event_required(self):
        f=Fixture();f.live();f.refresh();f.ack()
        m=layout(*f.geometry).microphone;x,y=(m[0]+m[2])/2,(m[1]+m[3])/2
        for button,t,native in ((3,10,True),(1,0,True),(1,10,False)):
            self.assertFalse(f.gate.press(x,y,button=button,event_time=t,native_event=native))
        self.assertTrue(f.gate.press(x,y,button=1,event_time=10,native_event=True))
        self.assertFalse(f.gate.release(720,40,button=1,event_time=20,native_event=True))
        self.assertTrue(f.gate.press(x,y,button=1,event_time=10,native_event=True))
        self.assertFalse(f.gate.release(x,y,button=1,event_time=2300,native_event=True))
        self.assertEqual(f.actions,[])

    def test_own_region_canonical_small_only_and_odd_width_layout(self):
        l=layout(1441,872,1);self.assertEqual(l.microphone,(587,18,666,58,6))
        self.assertEqual(l.stop,(790,18,855,58,6))
        actual=spans((l.microphone,l.stop),1)
        canonical=_row_coverage(actual)
        self.assertEqual(canonical,_row_coverage(list(reversed(actual))))
        self.assertNotEqual(canonical,_row_coverage(spans((l.stop,),1)))
        with self.assertRaises(ValueError):_row_coverage([(0,0,1400,872)])
        with self.assertRaises(ValueError):layout(8192,4320,4)
        self.assertFalse(eligible(None,100))

    def test_native_gesture_adapter_observes_only_actual_widget_events(self):
        f=Fixture();f.live();f.refresh();f.ack();callbacks={}
        class Gesture:
            def set_button(self,b):self.button=b
            def set_propagation_phase(self,_):pass
            def connect(self,k,cb):callbacks[k]=cb
            def get_current_sequence(self):return None
            def get_last_event(self,_):return self.event
        g=Gesture()
        Gtk=SimpleNamespace(GestureMultiPress=SimpleNamespace(new=lambda widget:g),
                            PropagationPhase=SimpleNamespace(CAPTURE=1))
        Gdk=SimpleNamespace(EventType=SimpleNamespace(BUTTON_PRESS=1,BUTTON_RELEASE=2))
        self.assertIs(bind_native_primary(Gtk,Gdk,object(),f.gate),g)
        r=layout(*f.geometry).stop;x,y=(r[0]+r[2])/2,(r[1]+r[3])/2
        for spoof in (True,False):
            g.event=SimpleNamespace(type=1,send_event=spoof,button=1,get_time=lambda:10)
            callbacks["pressed"](g,1,x,y)
            g.event=SimpleNamespace(type=2,send_event=spoof,button=1,get_time=lambda:20)
            callbacks["released"](g,1,x,y)
            self.assertEqual(len(f.actions),0 if spoof else 1)

    def test_render_page_only_exact_paint_ack_and_closed_native_labels(self):
        source=html()
        self.assertIn("connect-src 'none'",source);self.assertIn("pointer-events:none",source)
        self.assertIn("paintAuthorizedFrame(",source)
        self.assertNotIn("addEventListener('click'",source)
        self.assertNotIn("addEventListener('pointerdown'",source)
        self.assertIn("let state=null",source)
        d={"revision":1,"phase":"acting","mic":"recording","left_enabled":True}
        self.assertIn('setNativeTakeoverPresentation',stage_script(d))
        self.assertEqual(stage_script(None),"window.setNativeTakeoverPresentation(null)")
        with self.assertRaises(ValueError):stage_script({**d,"taskId":"private"})
        with self.assertRaises(ValueError):stage_script({**d,"mic":"unknown"})
        self.assertEqual(render_ack(json.dumps({"revision":1,"width":1440,"height":872,"scale":1})),(1,1440,872,1))
        self.assertIsNone(render_ack('{"action":"stop_operation"}'))
        self.assertIsNone(render_ack('{"revision":1,"width":1440,"height":872,"scale":1,"action":"resume"}'))
        self.assertEqual(render_ack("render-hidden"),"render-hidden")


if __name__=="__main__":unittest.main()
