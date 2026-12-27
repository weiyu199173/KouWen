import unittest
from computer_engine.runtime.renderer_binding import RendererBinding
from computer_engine.runtime.guide_projection import GuideProjection


def frame(view, generation, seq, sent=True):
    return view.native_event(generation,'frame',{'sent':sent,'frame_seq':seq})


def point(view, generation, seq, x=-40., y=110., label='保存'):
    return view.native_event(generation,'guide_target',dict(frame_seq=seq,x=x,y=y,label=label))


class GuideTests(unittest.TestCase):
    def setUp(self):
        self.motion=[];self.targets=[]
        self.view=RendererBinding(self.motion.append,publish_guide=self.targets.append,clock=lambda:0.)
        self.view.begin('g1')

    def test_only_current_native_frame_then_keep_existing_target(self):
        v=self.view
        self.assertFalse(point(v,'g1',1))
        v.native_event('g1','ready',{})
        self.assertFalse(point(v,'g1',1))
        self.assertTrue(frame(v,'g1',1))
        self.assertFalse(point(v,'g0',1))
        self.assertFalse(point(v,'g1',2))
        self.assertTrue(point(v,'g1',1))
        t=self.targets[-1]
        self.assertEqual((t.generation,t.frame_seq,t.x,t.y,t.label),('g1',1,-40.,110.,'保存'))
        self.assertTrue(frame(v,'g1',2))
        self.assertIs(self.targets[-1],t)
        self.assertFalse(point(v,'g1',1))
        self.assertTrue(point(v,'g1',2,x=7))
        self.assertEqual(self.targets[-1].x,7)
        self.assertEqual(set(self.motion[-1]),{'clip','active'})

    def test_lost_hold_stop_and_retired_owner(self):
        v=self.view;v.native_event('g1','ready',{});frame(v,'g1',1);point(v,'g1',1)
        self.assertTrue(frame(v,'g1',1,False));self.assertIsNone(self.targets[-1])
        self.assertFalse(point(v,'g1',1));self.assertFalse(frame(v,'g1',1))
        frame(v,'g1',2);point(v,'g1',2)
        self.assertTrue(v.native_stop('g1','stopping','st1'));self.assertIsNone(self.targets[-1])
        self.assertFalse(point(v,'g1',2));self.assertTrue(v.native_stop('g1','released','st1'))
        frame(v,'g1',3);self.assertFalse(point(v,'g1',3))
        self.assertTrue(v.native_stop('g1','new_turn',None));self.assertTrue(point(v,'g1',3))
        v.close('g1');v.begin('g2');v.native_event('g2','ready',{});frame(v,'g2',1)
        self.assertFalse(point(v,'g1',1));self.assertTrue(point(v,'g2',1))
        self.assertTrue(v.native_event('g2','stopped',{}));self.assertIsNone(self.targets[-1])

    def test_reject_missing_or_invalid_coordinates(self):
        v=self.view;v.native_event('g1','ready',{})
        v.native_event('g1','frame',{'sent':True})
        self.assertFalse(point(v,'g1',1))
        frame(v,'g1',2)
        for x in (True,'12',float('nan'),float('inf'),10**1000):self.assertFalse(point(v,'g1',2,x=x))
        self.assertFalse(point(v,'g1',2,label={}))
        self.assertFalse(frame(v,'g1',1))
        self.assertTrue(frame(v,'g1',4,False));self.assertFalse(frame(v,'g1',3))
        self.assertEqual(self.targets,[])

    def test_sink_failure_is_display_only_and_retriable_on_original_ui_tick(self):
        def sink(target):raise RuntimeError('fixture widget unavailable')
        v=RendererBinding(self.motion.append,publish_guide=sink);v.begin('g');v.native_event('g','ready',{});frame(v,'g',1)
        with self.assertLogs('computer_engine.runtime.renderer_binding',level='WARNING'):
            self.assertTrue(point(v,'g',1))
        v.publish_guide=self.targets.append;v.refresh()
        self.assertEqual(self.targets[-1].frame_seq,1)
        v.close('g');self.assertIsNone(self.targets[-1])
