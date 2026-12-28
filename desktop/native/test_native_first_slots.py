"""Original native keyboard/Stop geometry validation; no actual GTK devices."""
import json,unittest
from desktop.native.linux_overlay import validated_native_first_layout,scoped_script

class NativeFirstSlots(unittest.TestCase):
    def fixture(self):
        return dict(w=388,h=540,scale=1,areas=[[10,10,82,82,32],[90,10,118,36,13],
             [122,10,150,36,13],[154,10,220,36,13]],focus=[1],placement=8,
             orb=[10,10,82,82],nativeMic=2,nativeKeyboard=1,nativeStop=3)
    def test_existing_slots_bounded_distinct_and_not_task_authority(self):
        d=self.fixture()
        result=validated_native_first_layout(json.dumps(d),8,native_mic=True)
        self.assertIsNotNone(result)
        _,mic,key,stop=result
        self.assertEqual(mic,(122,10,150,36,13));self.assertEqual(key,(90,10,118,36,13))
        self.assertEqual(stop,(154,10,220,36,13))
        d["nativeKeyboard"]=3;d["nativeStop"]=1
        r=validated_native_first_layout(json.dumps(d),8,native_mic=True)
        self.assertEqual(r[2:],((),()))
        self.assertIsNone(validated_native_first_layout(json.dumps(self.fixture()),9,native_mic=True))
    def test_native_only_script_geometry_not_http_permission(self):
        s=scoped_script("http://127.0.0.1:8765",native_mic=True,native_first=True)
        self.assertIn("nativeKeyboard:entries.findIndex",s);self.assertIn("nativeStop:entries.findIndex",s)
        old=scoped_script("http://127.0.0.1:8765",native_mic=True)
        self.assertNotIn("nativeKeyboard",old);self.assertNotIn("nativeStop",old)
