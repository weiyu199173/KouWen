import unittest
from computer_engine.runtime.guide_follower import GuideFollower
from computer_engine.runtime.guide_projection import GuideTarget


class TestGuideFollower(unittest.TestCase):
    def setUp(self):
        self.pos=(30,40);self.moves=[];self.busy=False
        def place(x,y):
            if self.busy:return False
            if x==0:return None
            self.pos=(x,y);self.moves.append(self.pos);return True
        self.f=GuideFollower(lambda:self.pos,place)
    def point(self,x=300,y=200,seq=1):return GuideTarget(1,seq,x,y,None)
    def test_one_surface_exact_move_and_return_home(self):
        f=self.f
        self.assertEqual(f.sync(self.point()),'placed')
        self.assertEqual(f.sync(self.point()),'unchanged')
        self.assertEqual(f.sync(self.point(500,200,2)),'placed')
        self.assertEqual(f.sync(None),'cleared')
        self.assertEqual(self.moves,[(300,200),(500,200),(30,40)])
    def test_invalid_edge_is_not_clamped_or_retried(self):
        f=self.f;self.assertEqual(f.sync(self.point(x=0)),'unsupported')
        self.assertEqual(f.sync(self.point(x=0)),'unchanged')
        self.assertEqual(f.sync(None),'cleared');self.assertEqual(self.moves,[])
    def test_unsupported_new_target_does_not_leave_old_one_visible(self):
        f=self.f;f.sync(self.point());self.assertEqual(f.sync(self.point(x=0,seq=2)),'unsupported')
        self.assertEqual(self.pos,(30,40));self.assertEqual(self.moves,[(300,200),(30,40)])
    def test_user_drag_wins_but_new_target_can_follow(self):
        f=self.f;t=self.point();f.sync(t);f.manual_begin()
        t2=self.point(400,400,2)
        self.assertEqual(f.sync(t2),'manual')
        self.pos=(50,60);f.manual_end(True,t2);f.sync(t2);f.sync(None)
        self.assertEqual(self.pos,(50,60));self.assertEqual(self.moves,[(300,200)])
        f.sync(self.point(600,700,3));f.sync(None);self.assertEqual(self.pos,(50,60))
    def test_tap_does_not_discard_original_home(self):
        f=self.f;f.sync(self.point());f.manual_begin();self.assertEqual(f.sync(None),'manual')
        f.manual_end();f.sync(None);self.assertEqual(self.pos,(30,40))
    def test_busy_own_placement_does_not_start_another_move(self):
        f=self.f;t=self.point();self.busy=True;self.assertEqual(f.sync(t),'deferred')
        self.busy=False;f.sync(t);self.busy=True;self.assertEqual(f.sync(None),'deferred')
        self.busy=False;f.sync(None);self.assertEqual(self.moves,[(300,200),(30,40)])
