"""Exact original GTK control witness, with synthetic event objects only."""
import unittest
from types import SimpleNamespace as NS
from desktop.native.linux_overlay import native_first_pointer_event,native_first_release_matches


class Event:
    def __init__(self,typ,window,device,time=1234,button=(True,1),send_event=0):
        self.typ,self.window,self.device,self.time,self.button,self.send_event=typ,window,device,time,button,send_event
    def get_event_type(self):return self.typ
    def get_window(self):return self.window
    def get_source_device(self):return self.device
    def get_time(self):return self.time
    def get_button(self):return self.button


class NativeFirstGesture(unittest.TestCase):
    def setUp(self):
        self.view=object();self.window=object();self.device=object()
        self.gdk=NS(EventType=NS(BUTTON_PRESS="press",BUTTON_RELEASE="release"))
        self.event=Event("press",self.window,self.device)
        self.current=Event("press",self.window,self.device)
        self.target=self.view
        self.gtk=NS(get_current_event=lambda:self.current,get_event_widget=lambda e:self.target)
        self.gesture=NS(get_current_sequence=lambda:None,get_last_event=lambda seq:self.event)
        self.slot=(90,10,118,36,13);self.pos=(20,30)
    def get(self,pressed=True):
        return native_first_pointer_event(self.gtk,self.gdk,self.gesture,self.view,pressed=pressed)
    def test_current_native_own_window_only(self):
        self.assertIs(self.get(),self.event)
        self.target=NS(is_ancestor=lambda view:view is self.view)
        self.assertIs(self.get(),self.event)
        self.target=NS(is_ancestor=lambda _:False)
        self.assertIsNone(self.get())
        self.target=self.view
        self.event.typ=self.current.typ="release"
        self.assertIs(self.get(False),self.event)
        self.assertIsNone(self.get(True))
    def test_reject_synthetic_mismatched_and_missing_events(self):
        for receiver,field,value in (
                ("event","send_event",1),("current","send_event",1),
                ("event","button",(True,3)),("current","button",(False,0)),
                ("event","time",0),("event","time",1235),("current","time",1235),
                ("event","window",None),("current","window",object()),
                ("event","device",None),("current","device",object()),
                ("current","typ","release")):
            obj=getattr(self,receiver);old=getattr(obj,field);setattr(obj,field,value)
            try:
                with self.subTest(receiver=receiver,field=field):self.assertIsNone(self.get())
            finally:setattr(obj,field,old)
        self.current=None
        self.assertIsNone(self.get())
    def release(self,event,**change):
        params=dict(placement=8,slot=self.slot,position=self.pos,x=104,y=23)
        params.update(change)
        press=("stop",self.device,self.window,1234,8,self.slot,self.pos)
        return native_first_release_matches(press,event,**params)
    def test_release_exact_time_geometry_and_device(self):
        release=Event("release",self.window,self.device,time=1450)
        self.assertTrue(self.release(release))
        for change in (dict(placement=9),dict(slot=(90,10,119,36,13)),
                       dict(position=(21,30)),dict(x=80),dict(y=100)):
            with self.subTest(change=change):self.assertFalse(self.release(release,**change))
        for event in (None,Event("release",self.window,self.device,time=1233),
                      Event("release",self.window,self.device,time=3235),
                      Event("release",object(),self.device,time=1450),
                      Event("release",self.window,object(),time=1450)):
            with self.subTest(event=event):self.assertFalse(self.release(event))
    def test_gdk_timestamp_wrap_bounded_not_just_signed_subtraction(self):
        press=("text",self.device,self.window,2**32-40,8,self.slot,self.pos)
        release=Event("release",self.window,self.device,time=35)
        self.assertTrue(native_first_release_matches(press,release,placement=8,slot=self.slot,
                position=self.pos,x=104,y=23))
        release.time=2050
        self.assertFalse(native_first_release_matches(press,release,placement=8,slot=self.slot,
                position=self.pos,x=104,y=23))


if __name__=="__main__":unittest.main()
