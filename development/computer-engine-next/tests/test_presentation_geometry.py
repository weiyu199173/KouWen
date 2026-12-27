import unittest
from computer_engine.runtime.presentation_geometry import Rect, owner, restore, capsule_origin, pill_origin, annotation_origin

class GeometryTests(unittest.TestCase):
    def test_monitor_negative_boundary_single_owner(self):
        ds=[Rect(-1024,0,1024,768),Rect(0,0,1920,1080)]
        self.assertEqual(owner((0,100),ds),0)
        self.assertEqual(owner((500,100),ds),1)
        self.assertEqual(owner((-3000,5),ds),0)

    def test_restore_removed_monitor(self):
        d=Rect(0,0,800,600)
        self.assertEqual(restore((-1000,0),(200,100),d,[d]),(300,18))
        self.assertEqual(restore((750,550),(200,100),d,[d]),(600,500))

    def test_capsule_avoids_front_window(self):
        d=Rect(0,0,800,600);w=Rect(30,30,400,400)
        xy=capsule_origin((100,30),d,w)
        self.assertEqual(Rect(*xy,100,30).overlap(w),0)

    def test_pill_flips_above_and_preserves_right_end(self):
        d=Rect(-100,20,300,180)
        self.assertEqual(pill_origin((190,190),(120,30),d,30),(72,145))
        self.assertEqual(pill_origin((0,50),(400,30),d,30)[0],-208)

    def test_annotation_never_covers_actual_controls_or_target(self):
        d=Rect(0,0,300,200);stop=Rect(120,100,80,30);target=Rect(10,10,20,20)
        result=annotation_origin((110,100),(100,40),d,[stop,target])
        r=Rect(*result,100,40)
        self.assertEqual(r.overlap(stop),0)
        self.assertEqual(r.overlap(target),0)
        self.assertIsNone(annotation_origin((0,0),(100,40),d,[d]))

if __name__=='__main__':unittest.main()
