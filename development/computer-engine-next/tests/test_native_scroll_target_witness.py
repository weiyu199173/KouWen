"""Actual original owner FrameRing/receipt witness with synthetic JPEGs only."""
import time,unittest
from dataclasses import replace
from io import BytesIO
from unittest.mock import patch
from PIL import Image,ImageDraw

from tests import test_native_frame_factory_regression as fixtures
from computer_engine.runtime.native_frame_factory import DISPLAY_WITNESS_CAPABILITY
from computer_engine.runtime.verified_readback import COMMAND_CLOCK_CAPABILITY
from computer_engine.runtime.unified_route import Authority


def scene_jpeg(scene,w=960,h=540):
    im=Image.new("RGB",(w,h),(124,152,180));draw=ImageDraw.Draw(im)
    if scene in ("outside1","outside2"):
        draw.rectangle((0,0,127,127),fill=(25,30,50) if scene=="outside1" else (192,80,12))
    if scene=="inside":
        draw.rectangle((470,260,490,280),fill=(5,6,7))
    if scene=="edgeinside":
        draw.rectangle((385,182,401,195),fill=(2,4,9))
    b=BytesIO();im.save(b,format="JPEG",quality=91,subsampling=0);return b.getvalue()


class ScrollWitnessTests(unittest.IsolatedAsyncioTestCase):
    bind=fixtures.NativeFrameTests.bind

    async def asyncSetUp(self):
        await fixtures.NativeFrameTests.asyncSetUp(self)
        self.s.capabilities.update((DISPLAY_WITNESS_CAPABILITY,COMMAND_CLOCK_CAPABILITY))
        self.enterContext(patch.object(fixtures,"jpeg",side_effect=scene_jpeg))

    async def frame(self,seq,scene="origin",**changes):
        changes.setdefault("target_signature","f"*64)
        return await fixtures.NativeFrameTests.frame(self,seq,scene,**changes)

    def binding(self,factory,**changes):
        b,_=fixtures.NativeFrameTests.lease(self,factory)
        return replace(b,source="text",deadline_ns=time.monotonic_ns()+3_000_000_000,**changes)

    async def origin(self,*,point=(480,270)):
        original,_=await self.frame(1)
        factory=self.bind();b=self.binding(factory)
        check=factory.create_scroll_target_witness(b,original,point)
        self.assertTrue(callable(check));return original,factory,b,check

    async def test_exact_unchanged_full_frame_fast_path_without_decode(self):
        f,factory,b,check=await self.origin(point=(4,4)) # no surround needed when whole display unchanged
        await self.frame(2)
        with patch.object(Image,"open",side_effect=AssertionError("no decode for exact unchanged frame")):
            self.assertTrue(check(b.frame_identity,factory.latest))
        await self.frame(3,"outside1")
        self.assertFalse(check(b.frame_identity,factory.latest),"changed edge point cannot crop with invented padding")

    async def test_unrelated_rgb_pixels_can_change_but_original_identity_is_never_relabelled(self):
        f,factory,b,check=await self.origin()
        await self.frame(2,"outside1");await self.frame(3,"outside2")
        latest=factory.latest
        self.assertFalse(factory.exact_target_current(b.frame_identity,latest))
        self.assertNotEqual(b.frame_identity.content_sha256,latest.content_sha256)
        original=factory.identity_for(f)
        real_open=Image.open
        with patch.object(Image,"open",wraps=real_open) as opened:
            self.assertTrue(check(b.frame_identity,latest))
            self.assertTrue(check(b.frame_identity,latest))
            self.assertEqual(opened.call_count,3,"same retained JPEG ROI digests are reused only locally")
        self.assertEqual(factory.identity_for(f),original)
        self.assertIsNone(check(latest,latest) or None,"point proof cannot transfer to a different proposal")

    async def test_target_roi_change_and_return_never_revive_original(self):
        f,factory,b,check=await self.origin()
        await self.frame(2,"inside")
        self.assertFalse(check(b.frame_identity,factory.latest))
        await self.frame(3)
        self.assertFalse(check(b.frame_identity,factory.latest),"intermediate ROI change must remain a veto")

    async def test_roi_boundary_outside_17_pixel_original_gate_still_strict(self):
        f,factory,b,check=await self.origin()
        await self.frame(2,"edgeinside")
        self.assertFalse(check(b.frame_identity,factory.latest))

    async def test_mapping_change_and_new_selected_scope_denied(self):
        _,factory,b,check=await self.origin()
        await self.frame(2,"outside1",layout=2)
        self.assertFalse(check(b.frame_identity,factory.latest))
        await self.frame(3,"outside1",layout=3,epoch=2,scope="d"*64,target_signature="e"*64)
        self.assertIsNone(factory.latest)
        self.assertFalse(check(b.frame_identity,factory.latest))

    async def test_missing_intervening_receipt_and_half_frame_never_recover_old_witness(self):
        f,factory,b,check=await self.origin()
        await self.frame(3,"outside1")
        self.assertFalse(check(b.frame_identity,factory.latest),"missing sequence retires original")
        await self.frame(4,"outside2")
        self.assertFalse(check(b.frame_identity,factory.latest))

    async def test_wrong_frame_point_lease_and_authority_are_unavailable(self):
        f,factory,b,check=await self.origin()
        for point in ((True,270),(480.,270),(-1,270),(960,270),[480,270]):
            self.assertIsNone(factory.create_scroll_target_witness(b,f,point))
        self.assertIsNone(factory.create_scroll_target_witness(replace(b,source="voice"),f,(480,270)))
        self.assertIsNone(factory.create_scroll_target_witness(replace(b,deadline_ns=time.monotonic_ns()-1),f,(480,270)))
        authority=lambda:Authority(b,model_allowed=True,image_allowed=True,computer_allowed=True,input_allowed=True)
        self.assertIsNone(factory.lease(b,authority,max_age_ns=1_000_000_000,allow_scroll_target=1))
        self.assertIsNone(factory.lease(b,authority,max_age_ns=1_000_000_000,target_current=lambda *_:True,allow_scroll_target=True))
        with patch("computer_engine.runtime.frame_lease.FrameLease",return_value=object()) as create:
            self.assertIsNotNone(factory.lease(b,authority,max_age_ns=1_000_000_000,allow_scroll_target=True))
            self.assertEqual(create.call_args.kwargs["scroll_witness_factory"],factory.create_scroll_target_witness)
        self.s.capabilities.remove(COMMAND_CLOCK_CAPABILITY)
        self.assertFalse(check(b.frame_identity,factory.latest))
        self.assertIsNone(factory.create_scroll_target_witness(b,f,(480,270)))

    async def test_unsigned_native_frame_cannot_mint_roi_witness(self):
        self.s.capabilities.remove(DISPLAY_WITNESS_CAPABILITY)
        f,_=await self.frame(1,target_signature=None);factory=self.bind()
        self.assertIsNone(factory.create_scroll_target_witness(self.binding(factory),f,(480,270)))

    async def test_original_evicted_or_native_stop_never_reuses_cached_digest(self):
        _,factory,b,check=await self.origin()
        await self.frame(2,"outside1")
        self.assertTrue(check(b.frame_identity,factory.latest))
        for n in range(3,18):await self.frame(n,"outside1")
        self.assertFalse(check(b.frame_identity,factory.latest))
        self.s.stopping=True
        self.assertFalse(check(b.frame_identity,factory.latest))
