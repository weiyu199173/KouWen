"""C3 actual retained signed dynamic display/corridor mapping proof."""
import time,unittest
from dataclasses import replace
from io import BytesIO
from PIL import Image,ImageDraw
from types import SimpleNamespace
from unittest.mock import patch
from freefall.commands import LineParser
from tests import test_native_frame_factory_regression as fixtures
from computer_engine.runtime.native_frame_factory import DISPLAY_WITNESS_CAPABILITY
from computer_engine.runtime.verified_readback import COMMAND_CLOCK_CAPABILITY
from computer_engine.runtime.chained_trial import C3_TRIAL,C3_POINTER_CAPABILITY,C3_WIRE_CAPABILITY
from tests.test_native_scroll_target_witness import scene_jpeg

def image(scene,w=960,h=540):
    if scene not in ("corridor","end","edge_target"):return scene_jpeg(scene,w,h)
    im=Image.new("RGB",(w,h),(124,152,180));d=ImageDraw.Draw(im)
    d.rectangle((450,260,470,280) if scene=="corridor" else
                (940,520,959,539) if scene=="edge_target" else (690,360,710,380),fill=(4,6,7))
    out=BytesIO();im.save(out,format="JPEG",quality=91,subsampling=0);return out.getvalue()

class DragCorridor(unittest.IsolatedAsyncioTestCase):
    bind=fixtures.NativeFrameTests.bind
    async def asyncSetUp(self):
        await fixtures.NativeFrameTests.asyncSetUp(self)
        self.s.capabilities.update((DISPLAY_WITNESS_CAPABILITY,COMMAND_CLOCK_CAPABILITY,C3_POINTER_CAPABILITY,C3_WIRE_CAPABILITY))
        self.s._direct_owner_runtime=SimpleNamespace(selection=SimpleNamespace(c_trial=C3_TRIAL),live=lambda:True,close=lambda:None)
        self.enterContext(patch.object(fixtures,"jpeg",side_effect=image))
    async def frame(self,seq,scene="origin"):
        return await fixtures.NativeFrameTests.frame(self,seq,scene,target_signature="f"*64)
    async def origin(self,line="drag 260 180 700 370"):
        f,_=await self.frame(1);factory=self.bind()
        b,_=fixtures.NativeFrameTests.lease(self,factory)
        b=replace(b,source="text",deadline_ns=time.monotonic_ns()+3_000_000_000)
        cmd=LineParser(width=960,height=540,space="pixels").feed(line+"\n")[0]
        witness=factory.create_c3_target_witness(b,f,cmd)
        self.assertTrue(callable(witness))
        return factory,b,witness
    async def test_dynamic_corridor_and_outside_animation_does_not_block_same_mapping(self):
        factory,b,w=await self.origin()
        await self.frame(2,"outside1");self.assertTrue(w(b.frame_identity,factory.latest))
        await self.frame(3,"corridor");self.assertTrue(w(b.frame_identity,factory.latest))
        await self.frame(4);self.assertTrue(w(b.frame_identity,factory.latest))
    async def test_dynamic_destination_allowed_but_capability_loss_rejected(self):
        factory,b,w=await self.origin()
        await self.frame(2,"end");self.assertTrue(w(b.frame_identity,factory.latest))
        self.s.capabilities.discard(C3_POINTER_CAPABILITY)
        self.assertFalse(w(b.frame_identity,factory.latest))

    async def test_c3_actual_visible_edge_without_padding(self):
        factory,b,w=await self.origin("move 956 536")
        await self.frame(2,"outside1")
        self.assertTrue(w(b.frame_identity,factory.latest))
        await self.frame(3,"edge_target")
        self.assertTrue(w(b.frame_identity,factory.latest))
        await self.frame(4)
        self.assertTrue(w(b.frame_identity,factory.latest))


    async def test_dynamic_scroll_does_not_require_static_content(self):
        factory,b,w=await self.origin("scroll 460 270 0 120")
        await self.frame(2,"corridor")
        self.assertTrue(w(b.frame_identity,factory.latest))
        # Geometry/signature/capability are not pixel content.
        await fixtures.NativeFrameTests.frame(self,3,"end",target_signature="a"*64)
        self.assertFalse(w(b.frame_identity,factory.latest))


    async def test_dynamic_model_observation_is_not_physical_grant(self):
        from computer_engine.runtime.unified_route import Authority
        old,_=await self.frame(1);factory=self.bind()
        b,_=fixtures.NativeFrameTests.lease(self,factory)
        b=replace(b,source="text",deadline_ns=time.monotonic_ns()+3_000_000_000)
        a=Authority(b,model_allowed=True,image_allowed=True,computer_allowed=True,input_allowed=True,accepted_relation="new")
        lease=factory.lease(b,lambda:a,max_age_ns=3_000_000_000,allow_c3_target=True)
        self.assertIs(lease.take(),old.jpeg)
        await self.frame(2,"corridor")
        self.assertIs(lease.original_for_model(),old)
        self.assertIsNone(lease.original_for_owner())
        cmd=LineParser(width=960,height=540,space="pixels").feed("scroll 460 270 0 120\n")[0]
        self.assertTrue(lease.bind_c2_target(old,cmd))
        self.assertIs(lease.original_for_owner(),old)
        await fixtures.NativeFrameTests.frame(self,3,"end",target_signature="a"*64)
        self.assertIsNone(lease.original_for_owner())
