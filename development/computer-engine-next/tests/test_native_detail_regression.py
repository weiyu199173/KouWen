"""Actual original FrameRing and signed X11 NativeFrameFactory ROI admission.
Synthetic capture/result and seed authority only; no actual image/input/device API.
"""
import asyncio,base64,copy,hashlib,json,time,unittest
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch
from PIL import Image
from freefall.config import Config
from freefall.server.session import HEADER
from freefall.commands import LineParser,NORM1000
from computer_engine.runtime.session import ComputerSession
from computer_engine.runtime.native_frame_factory import CAPABILITY as FRAME,DISPLAY_WITNESS_CAPABILITY
from computer_engine.runtime.native_detail import CAPABILITY,NativeDetailSlot,raw_rect
CLOCK="linux-monotonic:"+"a"*64
SIGN="b"*64
def jpeg(color,w,h):
    o=BytesIO();Image.new("RGB",(w,h),color).save(o,format="JPEG");return o.getvalue()
class WS:
    async def send(self,_):pass
class DetailTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.s=ComputerSession(Config(provider="fake",decider="fake",stt="fake",log_sessions=False),WS())
        s=self.s;s.owner=True;s.platform="linux";s.mode="drive";s.modes={"drive"};s.consent=True
        s.capture_mode="screen";s.display=1;s.capabilities={FRAME,DISPLAY_WITNESS_CAPABILITY,CAPABILITY}
        self.addAsyncCleanup(s.close)
        self.enterContext(patch("computer_engine.runtime.native_frame_factory.local_clock_ref",return_value=CLOCK))
        self.first=await self.frame(1,"blue")
        self.factory=s.bind_native_frame_factory(9,CLOCK)
        self.assertIsNotNone(self.factory.latest)
        self.live=True;p=SimpleNamespace()
        self.seed=SimpleNamespace(_owner=s,_native_id=41,_first_active=False,_proof=object(),action_ledger=SimpleNamespace(ready=True),
            _task_current=lambda:self.live,provider=p,_brain=SimpleNamespace(provider=p),
            execution=SimpleNamespace(revision=2),lease=SimpleNamespace(_age=2_000_000_000),
            _identity=lambda f:self.factory.identity_for(f,s),
            _checked_next=lambda f,i=None:self.factory.identity_for(f,s) is not None,
            gate_scope=lambda c,f:self.factory.latest_frame is f and self.live)
        self.slot=NativeDetailSlot(self.seed)
        parser=LineParser(width=960,height=540,space=NORM1000)
        self.cmd=parser.feed("inspect 100 100 100 100\n")[0]
        self.item={"cmd_id":"c_000000000007","line":self.cmd.raw,"seq":1,"frame_seq":1}
    async def frame(self,n,color):
        s=self.s;at=n+.25;data=jpeg(color,960,540)
        await s.receive(HEADER.pack(1,at+.01,n)+data)
        g={"v":1,"native_session":s.id,"seq":n,"display":1,"scope_kind":"screen","scope_ref":"c"*64,
           "source_ref":hashlib.sha256(f"{s.id}:1:x11_sync:{SIGN}".encode()).hexdigest(),
           "source_kind":"x11_sync","clock_ref":CLOCK,"capture_epoch":1,"layout_revision":1,
           "source_size":[1920,1080],"frame_size":[960,540],"region":[0.,0.,1920.,1080.],
           "width_cap":1280,"captured_mono_ns":time.monotonic_ns()-1000,
           "buffer_observed_ns":None,"buffer_seq":None,"native_captured":at,"target_signature":SIGN}
        d=dict(seq=n,width=960,height=540,display=1,scale=.5,captured=at,kouwen_geometry=g)
        await s.receive(json.dumps(dict(type="media.frame.meta",id="fixture",session=s.id,ts=at+.02,data=d)))
        return s.ring.newest()
    def receipt(self,q,main):
        raw=raw_rect(q["rect"],q["frame_size"],q["source_size"])
        dims=raw[2:];b=jpeg("green",*dims)
        return {"cmd_id":self.item["cmd_id"],"ok":True,"at":3.,"observed":{"via":"native-detail","v":1,
            "request":q,"main_seq":main.seq,"source_size":q["source_size"],"raw_rect":raw,
            "size":dims,"jpeg":base64.b64encode(b).decode()}}
    async def good(self):
        q=self.slot.prepare(self.cmd,self.first,self.item)
        self.assertIsNotNone(q)
        self.assertEqual(q["rect"],[self.cmd.args[k] for k in ("x","y","w","h")])
        self.assertEqual(q["target_signature"],SIGN)
        self.assertEqual(q["native_task_id"],41);self.assertEqual(q["execution_revision"],2)
        self.assertIsNone(self.slot.prepare(self.cmd,self.first,self.item)) # one pending
        main=await self.frame(2,"red");r=self.receipt(q,main)
        self.assertTrue(self.slot.accept(self.item["cmd_id"],r))
        return q,main,r
    async def test_exact_next_frame_actual_roi_only_on_matching_main_one_provider_request(self):
        q,main,r=await self.good()
        self.assertIs(self.slot.preferred_main(),main)
        crop=self.slot.offer(main);self.assertIsNotNone(crop)
        self.assertEqual((crop.width,crop.height),(q["rect"][2]*2,q["rect"][3]*2))
        self.assertEqual(crop.jpeg,base64.b64decode(r["observed"]["jpeg"]))
        self.assertTrue(self.slot.authorize_images([main,crop]))
        self.assertFalse(self.slot.authorize_images([main,crop]))
        self.assertIsNone(self.slot.offer(main))
    async def test_tampered_rect_or_wrong_main_or_unknown_task_not_accepted(self):
        q=self.slot.prepare(self.cmd,self.first,self.item);main=await self.frame(2,"red")
        r=self.receipt(q,main);r["observed"]["request"]=dict(q,execution_revision=99)
        self.assertFalse(self.slot.accept(self.item["cmd_id"],r));self.assertIsNone(self.slot.ready)
    async def test_changed_frame_or_revocation_before_provider_never_reuses_detail(self):
        _,main,_=await self.good();crop=self.slot.offer(main)
        await self.frame(3,"blue")
        self.assertFalse(self.slot.authorize_images([main,crop]))
        self.assertIsNone(self.slot.preferred_main())
    async def test_first_or_missing_capability_or_wrong_gate_no_typed_request(self):
        self.seed._first_active=True
        self.assertIsNone(self.slot.prepare(self.cmd,self.first,self.item))
        self.seed._first_active=False;self.s.capabilities.remove(CAPABILITY)
        self.assertIsNone(self.slot.prepare(self.cmd,self.first,self.item))
        self.s.capabilities.add(CAPABILITY);self.live=False
        self.assertIsNone(self.slot.prepare(self.cmd,self.first,self.item))
    async def test_malformed_or_different_roi_bytes_drop_without_legacy_crop(self):
        q=self.slot.prepare(self.cmd,self.first,self.item);main=await self.frame(2,"red")
        r=self.receipt(q,main);r["observed"]["jpeg"]=base64.b64encode(jpeg("red",1,1)).decode()
        self.assertFalse(self.slot.accept(self.item["cmd_id"],r))
        self.assertIsNone(self.slot.offer(main))

    async def test_pending_unverified_later_action_vetoes_even_prepared_native_roi(self):
        _,main,_=await self.good();crop=self.slot.offer(main)
        self.assertIsNotNone(crop)
        self.seed.action_ledger.ready=False
        self.assertFalse(self.slot.authorize_images([main,crop]))
        self.assertIsNone(self.slot.preferred_main())
