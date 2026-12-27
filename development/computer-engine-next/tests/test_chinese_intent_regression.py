import unittest
from types import SimpleNamespace as S
from freefall.brain import loop as m
def draw_only(task,spoken=False,draw=True,action=False):
 b=object.__new__(m.Brain);b.cfg=S(guide=False,dry_run=False);b.task=task;b._drew=draw;b._ran_action=action;b._draw_refused=False;b._answered=False;b._spoke=spoken
 return b._draw_only_done()
class ChineseIntent(unittest.TestCase):
 def test_positive_and_negative_explicit_draw(self):
  positive=['画个五角星','在屏幕上画一个圆','指出这里','请帮我在我的电脑屏幕上画一条线','圈出这个按钮','圈出保存按钮','指出关闭按钮','highlight the button','montre-moi la page','draw a star']
  negative=['显示隐藏文件','帮我打开浏览器','不要画圆','画圆删除文件','画圆后点击保存','画圆，然后打开浏览器','画圆并关闭窗口','画圆并且发送邮件','find the skip button and press it','mark all as read']
  for t in positive:
   with self.subTest(t=t):self.assertTrue(m.show_task(t));self.assertFalse(draw_only(t))
  for t in negative:
   with self.subTest(t=t):self.assertFalse(m.show_task(t));self.assertTrue(draw_only(t))
 def test_question_not_compound_action(self):
  for t in ['能看到我的电脑屏幕吗','你能看到屏幕吗？','这个是什么','what is this']:
   with self.subTest(t=t):self.assertFalse(draw_only(t,True));self.assertTrue(draw_only(t,False))
  for t in ['能看到屏幕吗？然后打开浏览器','你能打开浏览器吗','点击这里','能打开屏幕吗','能看到屏幕吗并发送邮件','能看到屏幕并打开浏览器吗']:
   with self.subTest(t=t):self.assertTrue(draw_only(t,True))
  self.assertFalse(draw_only('帮我打开浏览器',action=True))
