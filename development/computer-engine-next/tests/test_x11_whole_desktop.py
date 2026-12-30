import json,unittest
from computer_engine.runtime.x11_display_preflight import parse_owner_displays,WHOLE_DESKTOP_ID,WHOLE_DESKTOP_LABEL
from computer_engine.runtime.frame_contract import FrameMapping

def row(id,label,w,h,x=0,y=0,sig="a"):
    return dict(id=id,label=label,width_pt=w,height_pt=h,origin=[x,y],scale=1,target_signature=sig*64)

def wire(*rows):
    return json.dumps(dict(v=1,source="x11",displays=rows)).encode()

class RootScope(unittest.TestCase):
    def setUp(self):
        self.root=row(WHOLE_DESKTOP_ID,WHOLE_DESKTOP_LABEL,4480,1440,sig="a")
        self.left=row(1,"First",1920,1080,sig="b")
        self.right=row(2,"Second",2560,1440,x=1920,sig="c")
    def test_distinct_desktop_and_two_actual_displays(self):
        d=parse_owner_displays(wire(self.root,self.left,self.right))
        self.assertEqual([r.id for r in d],[WHOLE_DESKTOP_ID,1,2])
        self.assertNotEqual(d[0].target_signature,d[1].target_signature)
        # Combined JPEG maps both monitors, not separate monitor metadata.
        m=FrameMapping(str(WHOLE_DESKTOP_ID),1,4480,1440,1280,411,(0.,0.,4480.,1440.))
        self.assertLess(m.to_region(300,200)[0],1920)
        self.assertGreater(m.to_region(900,200)[0],1920)
    def test_legacy_physical_scope(self):
        d=parse_owner_displays(wire(self.left,self.right))
        self.assertEqual([r.id for r in d],[1,2])
    def test_malformed_root_or_fake_physical_rejected(self):
        invalid=[wire(self.left,self.root,self.right),wire(dict(self.root,origin=[1,0]),self.left,self.right),
                 wire(dict(self.root,width_pt=1920),self.left,self.right),wire(self.root),
                 wire(dict(self.left,label=WHOLE_DESKTOP_LABEL),self.right),
                 wire(self.root,self.left,dict(self.right,target_signature=self.root["target_signature"]))]
        for x in invalid:
            with self.assertRaises(ValueError):parse_owner_displays(x)
    def test_new_layout_same_scope_new_mapping(self):
        d=parse_owner_displays(wire(dict(self.root,width_pt=2560,height_pt=2520),self.left,
                                 dict(self.right,origin=[0,1080])))
        self.assertEqual(d[0].target_signature,self.root["target_signature"])
        self.assertEqual((d[0].width_pt,d[0].height_pt),(2560,2520))
