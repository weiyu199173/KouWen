"""Native window placement contract; no display, microphone or API."""
import json
import unittest
from types import SimpleNamespace
from desktop.native.linux_overlay import (ANCHOR_MARGIN,ANCHOR_STYLE,SCRIPT,orb_frame,align_frame,
                                         validated_linux_layout,initial_monitor)
from desktop.native.x11_pet_shape import spans
from desktop.native.macos_overlay import hits


class OrbAnchor(unittest.TestCase):
    def center(self,frame,orb):
        ow,oh=orb
        return (frame.x+(ANCHOR_MARGIN+ow/2 if frame.horizontal=='left' else frame.width-ANCHOR_MARGIN-ow/2),
                frame.y+(ANCHOR_MARGIN+oh/2 if frame.vertical=='top' else frame.height-ANCHOR_MARGIN-oh/2))

    def contained(self,work,frame,orb):
        l,t,w,h=work;cx,cy=self.center(frame,orb);ow,oh=orb
        self.assertGreaterEqual(frame.x,l);self.assertGreaterEqual(frame.y,t)
        self.assertLessEqual(frame.x+frame.width,l+w);self.assertLessEqual(frame.y+frame.height,t+h)
        self.assertLessEqual(frame.width,388);self.assertLessEqual(frame.height,540)
        self.assertGreaterEqual(cx-ow/2,l);self.assertGreaterEqual(cy-oh/2,t)
        self.assertLessEqual(cx+ow/2,l+w);self.assertLessEqual(cy+oh/2,t+h)
        self.assertAlmostEqual(cx,frame.center_x,delta=.51)
        self.assertAlmostEqual(cy,frame.center_y,delta=.51)

    def test_old_carrier_clamp_cannot_reach_upper_half_new_orb_can(self):
        work=(0,24,1920,1056);orb=(98,96)
        # The old transparent 540-unit window hard-clamps to y=24 and
        # its bottom-anchored orb top cannot go above 24+540-10-96.
        self.assertGreater(work[1]+540-10-96,400)
        target=orb_frame(work,(300,40),orb)
        self.assertIsNotNone(target);self.contained(work,target,orb)
        self.assertLess(self.center(target,orb)[1],100)
        self.assertEqual((target.horizontal,target.vertical),('left','top'))

    def test_center_and_all_four_edges_including_negative_monitors(self):
        orb=(98,96)
        for work in [(0,24,1920,1056),(-1600,-320,1600,900),(1920,32,1280,720),(0,0,1000,600)]:
            l,t,w,h=work
            mid=(l+w/2,t+h/2);f=orb_frame(work,mid,orb)
            self.assertIsNotNone(f);self.contained(work,f,orb)
            self.assertAlmostEqual(self.center(f,orb)[0],mid[0],delta=.51)
            self.assertAlmostEqual(self.center(f,orb)[1],mid[1],delta=.51)
            for x,y,sx,sy in [(l-30,t-20,'left','top'),(l+w+30,t-20,'right','top'),
                              (l-30,t+h+20,'left','bottom'),(l+w+30,t+h+20,'right','bottom')]:
                f=orb_frame(work,(x,y),orb);self.assertIsNotNone(f);self.contained(work,f,orb)
                self.assertEqual((f.horizontal,f.vertical),(sx,sy))

    def test_measured_compact_size_can_recenter_without_resize_oscillation(self):
        work=(0,0,1000,600);center=(500,300)
        f=orb_frame(work,center,(98,96));self.assertIsNotNone(f)
        # Actual compact CSS may produce a different orb; align existing
        # width/height instead of repeatedly changing the breakpoint.
        a=align_frame(work,center,(66,49),f)
        if a is not None:
            self.contained(work,a,(66,49));self.assertEqual((a.width,a.height),(f.width,f.height))
        for bad in [(0,0,100,100), (float('nan'),0,1920,1080)]:self.assertIsNone(orb_frame(bad,center,(98,96)))
        self.assertIsNone(orb_frame(work,(float('inf'),0),(98,96)))

    def test_stale_generation_and_clipped_orb_never_reinstate_shape(self):
        row={'w':388,'h':540,'scale':1,'areas':[[8,8,106,104,48],[110,8,142,40,16]],
             'focus':[1],'placement':7,'orb':[8,8,106,104]}
        parsed=validated_linux_layout(json.dumps(row),7);self.assertIsNotNone(parsed)
        self.assertIsNone(validated_linux_layout(json.dumps(row),8))
        self.assertIsNone(validated_linux_layout(json.dumps(dict(row,orb=[-1,8,106,104])),7))
        self.assertIsNone(validated_linux_layout(json.dumps(dict(row,scale=2)),7))
        rect=parsed[0][2]
        for scale in (1,2):
            pixels=spans(rect,scale)
            def native(x,y):return any(l<=x<l+w and t<=y<t+h for l,t,w,h in pixels)
            self.assertTrue(native(57*scale,56*scale));self.assertFalse(native(8*scale,8*scale))
            self.assertFalse(native(108*scale,12*scale));self.assertFalse(native(300*scale,200*scale))
            self.assertFalse(hits(108,12,rect))

    def test_owned_style_flips_track_without_flipping_text_or_new_hit_rectangle(self):
        self.assertIn('flex-direction:column-reverse',ANCHOR_STYLE)
        self.assertIn('flex-direction:row-reverse',ANCHOR_STYLE)
        self.assertIn('calc(0px - var(--brief-y,0px))',ANCHOR_STYLE)
        self.assertNotIn('background',ANCHOR_STYLE)
        self.assertIn('placement',SCRIPT);self.assertIn('orb:q?',SCRIPT)

    def test_current_monitor_selection_uses_one_startup_observation_or_original_fallback(self):
        good=object();primary=object();screen=object();calls=[]
        ptr=SimpleNamespace(get_position=lambda:(screen,-20,50))
        disp=SimpleNamespace(get_default_seat=lambda:SimpleNamespace(get_pointer=lambda:ptr),
              get_monitor_at_point=lambda x,y:(calls.append((x,y)),good)[1],get_primary_monitor=lambda:primary)
        self.assertIs(initial_monitor(disp,screen),good);self.assertEqual(calls,[(-20,50)])
        self.assertIs(initial_monitor(disp,object()),primary)


if __name__=='__main__':unittest.main()
