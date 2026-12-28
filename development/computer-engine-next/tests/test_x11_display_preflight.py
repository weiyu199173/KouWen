import json,unittest
from computer_engine.runtime.x11_display_preflight import parse_owner_displays

def display(i,sig,x=0):
    return dict(id=i,width_pt=1280.,height_pt=800.,scale=1.,origin=[x,0.],
                label="Display "+str(i),target_signature=sig)
def metadata(displays):
    return json.dumps(dict(v=1,source="x11",displays=displays)).encode()

class X11Preflight(unittest.TestCase):
    def test_exact_native_source_metadata_only_selection(self):
        ds=parse_owner_displays(metadata([display(1,"a"*64),display(2,"b"*64,1280)]))
        self.assertEqual(ds[1].id,2);self.assertEqual(ds[1].origin,(1280,0));self.assertEqual(ds[1].target_signature,"b"*64)
    def test_invalid_duplicate_scope_or_ambiguous_signature_denied(self):
        for ds in ([display(1,"a"*64),display(2,"a"*64,1280)],
                   [display(2,"a"*64)], [display(1,"A"*64)]):
            with self.assertRaises(ValueError):parse_owner_displays(metadata(ds))
        d=display(1,"a"*64);d["scale"]=True
        with self.assertRaises(ValueError):parse_owner_displays(metadata([d]))
        with self.assertRaises(ValueError):parse_owner_displays(b'{"v":1,"v":1,"source":"x11","displays":[]}')
