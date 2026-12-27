"""Recovered actual Freefall parser/draw/feedback regression, no OS drawing."""
import unittest
from types import SimpleNamespace
from freefall import draw
from freefall.commands import Command,GUIDE_VERBS,MUTATING,NORM1000,LineParser,parse_line
from computer_engine.runtime.session import ComputerSession
def line(t):return parse_line(t,width=1000,height=500)
class OriginalDrawContract(unittest.TestCase):
 def test_full_draw_grammar_is_not_reduced_to_legacy_ink(self):
  cases={'box 10 10 50 20 "Save" @s color=red keep':'box','rect 1 1 5 5':'box','ellipse 10 10 30 20':'ellipse','line 0 0 50 50 width=6':'line','arrow 10 80 40 18 "Go" straight':'arrow','stroke 1 1 20 20 40 5 speed=slow':'stroke','pen 10 10 20 0 0 20 speed=fast width=3':'pen','highlighter 5 5 40 0':'marker','step 2 40 40 "Then this"':'step','label 30 30 "Here" icon=star.fill':'label','erase @s':'erase','clear':'clear'}
  for original,verb in cases.items():
   with self.subTest(original=original):
    p=line(original);self.assertIsInstance(p,Command);self.assertEqual(p.verb,verb);self.assertEqual(line(p.raw).args,p.args);self.assertIn(p.verb,GUIDE_VERBS);self.assertNotIn(p.verb,MUTATING)
 def test_pixel_grid_is_transformed_once(self):
  p=LineParser(width=1000,height=500,space=NORM1000)
  box,pen,stroke,step,answer=p.feed('box 100 100 200 200 "Here"\npen 100 100 100 100\nstroke 0 0 500 500\nstep 1 500 500\nanswer 500 500 "x"\n')
  self.assertEqual(box.args,{'x':100,'y':50,'w':200,'h':100,'label':'Here'});self.assertEqual(pen.args['moves'],[[100,50]]);self.assertEqual(stroke.args['pts'],[[0,0],[500,250]])
  self.assertEqual((step.args['x'],step.args['y']),(500,250));self.assertEqual((answer.args['x'],answer.args['y']),(500,250))
 def test_native_drawing_kept_budget_released_by_dismiss(self):
  b=draw.DrawBudget(max_kept=2);self.assertIsNone(b.check(line('box 1 1 5 5 @a keep'),0));self.assertIsNone(b.check(line('box 1 1 5 5 keep'),0));self.assertIn('kept',b.check(line('box 1 1 5 5 @c keep'),0));b.dismissed(['a']);self.assertIsNone(b.check(line('box 1 1 5 5 @c keep'),0))
 def test_duplicate_draw_feedback_is_not_multiplied(self):
  s=SimpleNamespace(planning=None,draw_notes=[])
  for _ in range(5):ComputerSession.draw_event(s,{'kind':'moved','ids':['save'],'by':'client'})
  self.assertEqual(s.draw_notes,[draw.feedback_line('moved',['save'],'client')])
