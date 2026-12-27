import unittest
from computer_engine.platform.ink_projection import FrameMapping,project,show
from computer_engine.platform.session_bridge import WindowSource,NativeInkReceiver
from computer_engine.platform.apps import App,View,Window
F=FrameMapping('a',7,(100,80),(20.,30.,200.,160.),((20.,30.,200.,160.),))
E={'shape':'circle','params':{'x':2,'y':3,'w':20,'h':10}}
def p(event=E,frame=F,gen='a',seq=7):return project(event,frame,generation=gen,seq=seq)
class Overlay:
    def __init__(self):self.calls=[]
    def clear(self):self.calls.append('clear');return True
    def render(self,mark):self.calls.append(mark);return True
class InkTests(unittest.TestCase):
    def test_scale(self):self.assertEqual(p().rect,(24.,36.,40.,20.))
    def test_line(self):self.assertIsNotNone(p({'shape':'line','params':{'x':5,'y':5,'w':0,'h':20}}))
    def test_partial_clip(self):self.assertEqual(p({'shape':'rect','params':{'x':-2,'y':4,'w':5,'h':5}}).clips,F.clips)
    def test_offscreen(self):self.assertIsNone(p({'shape':'rect','params':{'x':-20,'w':5}}))
    def test_stale(self):self.assertIsNone(p(gen='b'));self.assertIsNone(p(seq=8))
    def test_bad_coords(self):
        for x in (True,float('nan'),float('inf'),'2'):self.assertIsNone(p({'shape':'rect','params':{'x':x}}))
    def test_no_clip(self):self.assertIsNone(p(frame=FrameMapping(F.generation,F.seq,F.pixels,F.region,())))
    def test_overlay_clear_only(self):
        o=Overlay();self.assertTrue(show({'shape':'clear','params':{}},F,o,generation='a',seq=7));self.assertEqual(o.calls,['clear'])
    def test_same_session_frame_only(self):
        o=Overlay();b=NativeInkReceiver(o);b.begin('a');self.assertFalse(b.ink('a',E));self.assertTrue(b.frame(F));self.assertFalse(b.ink('b',E));self.assertFalse(b.frame(F));self.assertTrue(b.ink('a',E));self.assertEqual(o.calls[-1].rect,(24.,36.,40.,20.))
        self.assertTrue(b.stop('a'));self.assertFalse(b.ink('a',E))
    def test_missing_native_is_incomplete_not_fake(self):
        w=WindowSource(None);a=App('edge','edge.desktop')
        self.assertEqual(w.observe(a),View((),None,False));self.assertFalse(w.activate(a,Window('w1')))

    def test_native_draw_uses_command_frame_not_latest_guess(self):
        o=Overlay();b=NativeInkReceiver(o);b.begin('a');b.frame(F);calls=[]
        def draw(line,frame):calls.append((line,frame.seq));return True
        self.assertFalse(b.draw_line('a',{'line':'circle 10 20 5'},draw))
        self.assertFalse(b.draw_line('a',{'frame_seq':6,'line':'circle 10 20 5'},draw))
        self.assertFalse(b.draw_line('b',{'frame_seq':7,'line':'circle 10 20 5'},draw))
        self.assertTrue(b.draw_line('a',{'frame_seq':7,'line':'circle 10 20 5'},draw))
        self.assertEqual(calls,[('circle 10 20 5',7)])
        self.assertFalse(b.ink('a',{**E,'frame_seq':6}))
        self.assertFalse(b.draw_line('a',{'frame_seq':7,'line':'clear'},lambda *_:None))
        self.assertFalse(b.draw_line('a',{'frame_seq':7.0,'line':'clear'},draw))
