"""Stable workarea status and fresh-parent gesture tests; no desktop or mic."""
import dataclasses
import unittest
from .muted_status_strip import (
    MutedNotice,MutedStatusStrip,placement,visible,StripWidget)
from .takeover_overlay import GrantedWorkarea


class Fixture:
    def __init__(self):
        self.owner,self.display,self.task=object(),object(),object()
        self.area=GrantedWorkarea(self.display,0,28,1440,872,1)
        self.state=None;self.now=100.;self.native=True
        self.areas=();self.scale=1;self.paints=[];self.actions=[];self.hides=0;self.failures=[]
        self.layout_reads=0
        def shape(regions,scale):self.areas=tuple(regions);self.scale=scale
        def paint(value,p):self.paints.append((value,p))
        def hide():self.hides+=1
        def workarea(s):self.layout_reads+=1;return self.area
        self.strip=MutedStatusStrip(read_state=lambda:self.state,read_workarea=workarea,
            native_live=lambda p:self.native,paint=paint,set_shape=shape,
            verify_shape=lambda a,scale:self.areas==tuple(a) and (not a or self.scale==scale),
            hide_surface=hide,dispatch=lambda a:self.actions.append(a) or True,
            on_unavailable=self.failures.append,clock=lambda:self.now)
    def muted(self):
        self.state=MutedNotice(self.owner,self.display,self.task,1,130.,True,False,True,False,"muted",True)
        return self.state
    def change(self,**kw):
        self.state=dataclasses.replace(self.state,serial=self.state.serial+1,**kw);return self.state
    def ack(self):
        v,p=self.paints[-1];return self.strip.rendered(v["revision"],p)
    def click(self,x=185,y=17,stamp=10):
        return (self.strip.press(x,y,button=1,event_time=stamp,native_event=True),
                self.strip.release(x,y,button=1,event_time=stamp+50,native_event=True))


class Notice(unittest.TestCase):
    def test_default_standby_off_recording_and_active_control_hidden(self):
        f=Fixture();self.assertFalse(f.strip.refresh());self.assertEqual(f.layout_reads,0)
        s=f.muted()
        for kw in (dict(parent_authorized=False),dict(operation_active=True),
                   dict(microphone="standby"),dict(microphone="off"),dict(microphone="recording"),
                   dict(task_ended=False,ended_task=None)):
            f.state=dataclasses.replace(s,**kw)
            self.assertFalse(visible(f.state,f.now))
            self.assertFalse(f.strip.refresh())
        self.assertEqual((f.paints,f.actions,f.layout_reads),([],[],0))

    def test_fixed_workarea_corner_not_pet_and_resume_region_only(self):
        f=Fixture();s=f.muted();self.assertFalse(f.strip.refresh());self.assertEqual(f.areas,())
        v,p=f.paints[-1]
        self.assertEqual((p.x,p.y,p.width,p.height),(1192,854,236,34))
        self.assertEqual((v["label"],v["resume"]),("语音已静音",True))
        # No coordinates from pet/IME; same workarea gives same placement.
        self.assertEqual(placement(f.area),p)
        self.assertFalse(f.strip.rendered(v["revision"]+1,p))
        self.assertFalse(f.click()[1])
        self.assertTrue(f.ack());self.assertEqual(f.areas,(p.resume,))
        self.assertFalse(f.click(35,17)[1]) # visual status itself click-through
        self.assertEqual(f.click(),(True,True))
        self.assertIs(f.actions[0].state,s)
        self.assertEqual(f.click(stamp=90),(False,False)) # no repeat same old parent version
        self.assertEqual(len(f.actions),1)

    def test_unconfirmed_release_shows_truth_but_never_resume(self):
        f=Fixture();s=f.muted()
        f.state=dataclasses.replace(s,release_known=False)
        self.assertFalse(f.strip.refresh());self.assertTrue(f.ack())
        self.assertEqual(f.paints[-1][0]["label"],"麦克风释放未核实")
        self.assertEqual(f.areas,());self.assertFalse(f.click()[1]);self.assertEqual(f.actions,[])
        f.change(task_ended=False,ended_task=None,necessary_notice=True,microphone="unknown")
        f.strip.refresh();self.assertTrue(f.ack());self.assertEqual(f.areas,())
        self.assertEqual(f.paints[-1][0]["microphone"],"unknown")
        f.change(necessary_notice=False)
        self.assertFalse(f.strip.refresh());self.assertEqual(f.paints[-1],(None,None))

    def test_parent_lost_or_actual_control_resumes_hides_and_old_press_fails(self):
        for changed in (dict(parent_authorized=False),dict(operation_active=True),dict(microphone="recording")):
            with self.subTest(changed=changed):
                f=Fixture();old=f.muted();f.strip.refresh();f.ack()
                self.assertTrue(f.strip.press(185,17,button=1,event_time=10,native_event=True))
                f.change(**changed);f.strip.refresh()
                self.assertFalse(f.strip.release(185,17,button=1,event_time=20,native_event=True))
                self.assertEqual(f.areas,());self.assertEqual(f.actions,[])
                f.state=old;self.assertFalse(f.strip.refresh());self.assertEqual(f.areas,())

    def test_owner_change_stale_ack_extent_change_or_unknown_dispatch(self):
        f=Fixture();f.muted();f.strip.refresh();f.ack()
        self.assertTrue(f.strip.press(185,17,button=1,event_time=10,native_event=True))
        f.change(owner=object());f.strip.refresh()
        self.assertFalse(f.strip.release(185,17,button=1,event_time=20,native_event=True))
        self.assertTrue(f.ack())
        # Actual monitor owner/workarea change invalidates old painted region.
        f.area=dataclasses.replace(f.area,x=20)
        self.assertFalse(f.click()[1])
        self.assertEqual(f.areas,());self.assertIn("strip_view_not_current",f.failures)
        f.change();f.strip.refresh();self.assertTrue(f.ack())
        f.strip._dispatch=lambda _:(_ for _ in ()).throw(RuntimeError("private details"))
        self.assertEqual(f.click(),(True,False))
        self.assertEqual(f.areas,());self.assertIn("strip_resume_unknown",f.failures)
        self.assertNotIn("private details",repr(f.failures))

    def test_lock_expiry_and_stale_paint_fail_closed(self):
        for cause in ("lock","expiry","paint_timeout","shape"):
            with self.subTest(cause=cause):
                f=Fixture();f.muted();f.strip.refresh()
                if cause!="paint_timeout":self.assertTrue(f.ack())
                if cause=="lock":f.native=False
                elif cause=="expiry":f.now=131
                elif cause=="shape":f.areas=((0,0,200,30,0),)
                else:f.now+=2
                self.assertFalse(f.strip.refresh());self.assertEqual(f.areas,())
                self.assertFalse(f.click()[1]);self.assertEqual(f.actions,[])

    def test_native_gesture_no_background_or_untested_source_restart(self):
        f=Fixture();f.muted();f.strip.refresh();f.ack()
        for button,stamp,native in [(2,10,True),(1,10,False),(1,0,True)]:
            self.assertFalse(f.strip.press(185,17,button=button,event_time=stamp,native_event=native))
        self.assertTrue(f.strip.press(185,17,button=1,event_time=10,native_event=True))
        self.assertFalse(f.strip.release(20,17,button=1,event_time=20,native_event=True))
        self.assertEqual(f.actions,[])

    def test_nonboolean_resume_receipt_unknown_never_reissues_literal_false_can_retry(self):
        for value in (None,1,{"accepted":True},object()):
            with self.subTest(receipt_type=type(value).__name__):
                f=Fixture();old=f.muted();f.strip.refresh();f.ack();calls=[]
                f.strip._dispatch=lambda req:calls.append(req) or value
                self.assertEqual(f.click(),(True,False))
                self.assertEqual(f.areas,());self.assertIn("strip_resume_unknown",f.failures)
                self.assertFalse(f.click(stamp=90)[1]);self.assertEqual(len(calls),1)
                f.state=old;self.assertFalse(f.strip.refresh());self.assertEqual(f.areas,())
        f=Fixture();f.muted();f.strip.refresh();f.ack();calls=[]
        f.strip._dispatch=lambda req:calls.append(req) or False
        self.assertEqual(f.click(),(True,False))
        self.assertEqual(f.click(stamp=90),(True,False))
        self.assertEqual(len(calls),2);self.assertEqual(f.failures,[])

    def test_destroy_or_permanent_close_never_uses_dead_native_shape(self):
        f=Fixture();f.muted();f.strip.refresh();f.ack()
        def dead(*_):self.fail("late access to destroyed strip")
        self.assertFalse(f.strip.close())
        f.strip._set=f.strip._verify=f.strip._paint=dead
        self.assertFalse(f.strip.close());self.assertFalse(f.strip.refresh())
        self.assertFalse(f.click()[1])
        g=Fixture();g.muted();g.strip.refresh();g.ack()
        g.strip._set=g.strip._verify=g.strip._paint=dead
        self.assertTrue(g.strip.surface_lost())
        self.assertFalse(g.strip.close());self.assertTrue("strip_surface_lost" in g.failures)
        self.assertFalse(g.click()[1])

    def test_native_gtk_label_recipe_no_cairo_or_web_and_exact_resume_allocation(self):
        from types import SimpleNamespace
        class Widget:
            def __init__(self):self.visible=False;self.size=(0,0);self.pos=(0,0);self.text=""
            def set_name(self,_):pass
            def set_can_focus(self,value):self.can_focus=value
            def set_size_request(self,w,h):self.size=(w,h)
            def set_selectable(self,v):self.selectable=v
            def set_xalign(self,_):pass
            def set_yalign(self,_):pass
            def set_ellipsize(self,_):pass
            def get_style_context(self):return self
            def add_provider(self,provider,_):self.css=provider.data
            def add(self,child):pass
            def put(self,child,x,y):child.pos=(x,y)
            def set_text(self,text):self.text=text
            def get_text(self):return self.text
            def show(self):self.visible=True
            def hide(self):self.visible=False
            def get_visible(self):return self.visible
            def get_mapped(self):return self.visible
            def queue_draw(self):pass
            def get_allocation(self):return SimpleNamespace(width=self.size[0],height=self.size[1])
            def translate_coordinates(self,other,x,y):return True,self.pos[0]+x,self.pos[1]+y
        class Provider:
            def load_from_data(self,data):self.data=data
        Gtk=SimpleNamespace(EventBox=Widget,Fixed=Widget,Label=Widget,CssProvider=Provider,
                            STYLE_PROVIDER_PRIORITY_APPLICATION=1)
        Pango=SimpleNamespace(EllipsizeMode=SimpleNamespace(END=1))
        widget=StripWidget(Gtk,Pango)
        self.assertFalse(widget.widget.visible)
        f=Fixture();f.muted();f.strip.refresh();v,p=f.paints[-1]
        widget.paint(v,p)
        self.assertTrue(widget.widget.visible);self.assertFalse(widget.resume.can_focus)
        self.assertFalse(widget.resume.selectable)
        self.assertEqual(widget.resume.get_text(),"恢复麦克风")
        self.assertEqual(widget.native_allocated(),(v["revision"],p))
        self.assertIn(b"box-shadow: none",widget.widget.css)
        widget.resume.size=(91,26);self.assertIsNone(widget.native_allocated())
        f.change(microphone="unknown",release_known=False)
        f.strip.refresh();v2,p2=f.paints[-1]
        widget.paint(v2,p2)
        self.assertFalse(widget.resume.get_visible())
        self.assertEqual(widget.status.get_text(),"麦克风释放未核实")
        self.assertEqual(widget.native_allocated(),(v2["revision"],p2))
        with self.assertRaises(ValueError):widget.paint({**v2,"resume":True},p2)
        widget.paint(None,None);self.assertFalse(widget.widget.visible)


if __name__=="__main__":unittest.main()
