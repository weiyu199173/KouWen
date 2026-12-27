import unittest
from computer_engine.runtime.visual_motion import VisualMotion,CLIPS

class MotionTests(unittest.TestCase):
    def setUp(self):self.m=VisualMotion();self.m.begin('a',0)
    def test_quiet_idle_and_explicit_sleep(self):
        self.assertEqual(self.m.pose('a','idle',0).clip,'arrive')
        self.assertEqual(self.m.pose('a','idle',2).clip,'idle')
        self.m.signal('a','sleep_started',3)
        self.assertEqual(self.m.pose('a','idle',3).clip,'rest')
        self.m.signal('a','sleep_ended',4)
        self.assertEqual(self.m.pose('a','idle',4).clip,'wake')
    def test_actual_task_states_override_decoration(self):
        self.m.signal('a','pressed',3)
        self.assertEqual(self.m.pose('a','act',3).clip,'act')
        self.assertEqual(self.m.pose('a','approve',3).clip,'approve')
        self.m.signal('a','stop_started',3)
        self.assertEqual(self.m.pose('a','act',3).clip,'stop')
        self.m.signal('a','stop_released',4)
        self.assertEqual(self.m.pose('a','idle',4).clip,'idle')
    def test_verified_not_automatic_done(self):
        self.assertEqual(self.m.pose('a','idle',3).clip,'idle')
        self.m.signal('a','effect_verified',4)
        self.assertEqual(self.m.pose('a','idle',4).clip,'done')
        self.assertEqual(self.m.pose('a','think',4).clip,'think')
        self.assertEqual(self.m.pose('a','idle',6).clip,'idle')
    def test_all_clips_have_real_or_idle_mapping(self):
        seen={'arrive',self.m.pose('a','idle',2).clip}
        now=3
        for event,expected in [('hover_enter','near'),('drag_begin','lift'),('drag_end','land'),('hover_leave','idle'),('pressed','tap'),('mic_opened','wake'),('mic_closed','mute'),('correction_accepted','rethink'),('reminder_new','notice'),('sleep_started','rest'),('sleep_ended','wake'),('yield_started','yield'),('yield_ended','idle'),('hide_started','hide'),('hidden','rest'),('shown','arrive'),('review_started','verify'),('review_ended','idle'),('clarification_needed','unsure'),('clarification_resolved','idle'),('stop_started','stop'),('stop_released','idle'),('effect_verified','done'),('idle_accent:flip','flip'),('idle_accent:barrel','barrel'),('idle_accent:tumble','tumble')]:
            now+=5;self.m.pose('a','idle',now)
            self.assertTrue(self.m.signal('a',event,now),event)
            got=self.m.pose('a','idle',now).clip
            self.assertEqual(got,expected,event);seen.add(got)
        now+=5
        for base in ('listen','speak','think','act','approve','hold','fail'):
            seen.add(self.m.pose('a',base,now).clip)
        self.assertEqual(seen,CLIPS)
    def test_old_generation_and_reduced_motion(self):
        self.m.begin('b',3)
        self.assertFalse(self.m.signal('a','effect_verified',4))
        self.assertEqual(self.m.pose('b','idle',3,reduced_motion=True).clip,'idle')
        self.assertEqual(self.m.pose('b','approve',3,reduced_motion=True).clip,'approve')
        self.assertEqual(self.m.pose('b','uncertain',3).clip,'hold')

if __name__=='__main__':unittest.main()
