import unittest
from computer_engine.platform.ink_projection import FrameMapping
from computer_engine.platform.windows_native import WindowsInkReceiver,_shape_wire
class Bindings:
    def __init__(self):self.events=[]
    def create_ink(self):self.events.append(('create',));return 1
    def begin_ink(self,h,g):self.events.append(('begin',g));return True
    def send_frame(self,h,f):self.events.append(('frame',f));return True
    def render_ink(self,h,g,s,shape,ttl,c,w):self.events.append(('ink',g,s,shape,ttl,c,w));return True
    def clear_ink(self,h,g,s):self.events.append(('clear',g,s));return True
    def stop_ink(self,h,g):self.events.append(('stop',g));return True
    def destroy_ink(self,h):self.events.append(('close',))
class NativeWindowsBridge(unittest.TestCase):
    def test_exact_frame_projection_and_stop(self):
        fake=Bindings();receiver=WindowsInkReceiver(fake);f=FrameMapping('A',4,(200,100),(-100.,100.,400.,200.),((-100.,100.,400.,200.),))
        self.assertFalse(receiver.ink('A',{'shape':'circle'}));self.assertTrue(receiver.begin('A'));self.assertTrue(receiver.frame(f))
        self.assertTrue(receiver.ink('A',{'seq':4,'shape':'pen','params':{'norm_points':[[.25,.5],[.5,1.]]}}))
        self.assertEqual(fake.events[-1][1:4],(1,4,{'kind':'pen','value':[[50.,50.],[100.,100.]]}))
        self.assertTrue(receiver.stop('A'));self.assertFalse(receiver.frame(f));self.assertFalse(receiver.ink('A',{'shape':'clear'}))
        self.assertTrue(receiver.begin('B'));self.assertFalse(receiver.frame(f));self.assertFalse(receiver.stop('A'));receiver.close();self.assertEqual(fake.events[-1],('close',))
    def test_late_ink_does_not_rebind(self):
        fake=Bindings();r=WindowsInkReceiver(fake);self.assertTrue(r.begin('A'))
        self.assertTrue(r.frame(FrameMapping('A',1,(100,100),(0.,0.,100.,100.),((0.,0.,100.,100.),))))
        self.assertTrue(r.frame(FrameMapping('A',2,(100,100),(-500.,0.,200.,200.),((-500.,0.,200.,200.),))))
        n=len(fake.events);self.assertFalse(r.ink('A',{'seq':1,'shape':'circle'}));self.assertFalse(r.ink('A',{'shape':'clear'}));self.assertEqual(len(fake.events),n)
        self.assertTrue(r.ink('A',{'seq':2,'shape':'circle'}));self.assertEqual(fake.events[-1][2],2)
    def test_rect_arrow_label_caption(self):
        f=FrameMapping('A',1,(200,100),(0.,0.,200.,100.),((0.,0.,200.,100.),))
        self.assertEqual(_shape_wire({'shape':'circle','params':{'x':5,'y':2,'r':6}},f),{'kind':'circle','value':{'x':5,'y':2,'w':12,'h':12}})
        self.assertEqual(_shape_wire({'shape':'arrow','params':{'x':2,'y':3,'w':5,'h':7}},f),{'kind':'arrow','value':[[2,3],[7,10]]})
        self.assertEqual(_shape_wire({'shape':'caption','params':{'text':'caption'}},f),{'kind':'caption','value':'caption'})
        self.assertIsNone(_shape_wire({'shape':'clear'},f))
