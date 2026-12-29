"""Original C1 owner/scheduler/strict SSE, synthetic existing-ring post frames.

No hardware, real provider, new capture source or user data. All frames are
created fixtures and remain the original frames sent on the existing wire.
"""
import asyncio,base64,json,unittest
from io import BytesIO
from unittest.mock import patch

from PIL import Image,ImageDraw
from tests import test_direct_c_keyboard_scroll_trial as trial
from computer_engine.runtime.session_seed import SessionSeed

def scene(outside="red",target=None):
    im=Image.new("RGB",(320,180),"blue");d=ImageDraw.Draw(im)
    d.rectangle((0,0,26,26),fill=outside)
    # Exact model scroll point is (240,90), not a fixed production target.
    if target is not None:d.rectangle((225,75,255,104),fill=target)
    buf=BytesIO();im.save(buf,format="JPEG");return buf.getvalue()


class ReadbackFixture(trial.C1Trial):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        # Enough bounded local time for deliberately asynchronous fixtures,
        # not a change to the production response budget.
        self.config.app_response_timeout_s=.45
        self.original_frame=self.frame
        self.unchanged_target=scene()
        async def frame(value,at,**kwargs):
            # Original C1 success fixture emits a frame after the true
            # synthetic native ACK. Here only pixels OUTSIDE scroll ROI
            # change initially (e.g. an animated desktop pet).
            if value=="yellow":value=self.unchanged_target
            return await self.original_frame(value,at,**kwargs)
        self.frame=frame
    def verification_bytes(self):
        self.assertEqual(self.lanes,["first","verify"])
        content=self.posts[-1]["messages"][-1]["content"]
        pics=[x["image_url"]["url"] for x in content if x["type"]=="image_url"]
        self.assertEqual(len(pics),2)
        return base64.b64decode(pics[-1].split(",",1)[1])
    async def delayed_frames(self,values):
        original=SessionSeed.get_readback_frame
        jobs=[]
        async def read(seed):
            async def publish():
                for value in values:
                    await asyncio.sleep(.035)
                    await self.original_frame(value,self.at+.15)
            jobs.append(asyncio.create_task(publish()))
            return await original(seed)
        with patch.object(SessionSeed,"get_readback_frame",new=read):
            h,tx=self.transaction();_,r=await self.submit(h,tx)
            self.assertEqual(r["route"],"C")
            await self.accept(h,tx,r);await self.finish()
        for job in jobs:await job
        self.assertEqual(len(self.physical()),1)
        return self.verification_bytes()

# Do not re-run the independent production C1 fixture suite via inheritance.
for name in dir(trial.C1Trial):
    if name.startswith("test_"):setattr(ReadbackFixture,name,None)


class AdaptiveReadback(ReadbackFixture):
    async def test_waits_for_target_change_and_uses_latest_stable_real_frame(self):
        transient=scene(target="white")
        settled=scene(target="yellow")
        last=scene(outside="green",target="yellow")
        got=await self.delayed_frames([transient,settled,last])
        self.assertEqual(got,last,"same exact target content after change; latest signed frame, not pre-scroll heartbeat")
        self.assertEqual(self.states,["running","verified"])
        seed=self.s.last_planned[1]._kouwen_session_seed
        self.assertIsNotNone(seed._proof)
        self.assertEqual(seed._proof.original.jpeg,last)

    async def test_target_change_that_returns_to_original_is_not_cherry_picked(self):
        self.effect=trial.UNKNOWN
        changed=scene(target="white")
        returned=scene(outside="green")
        got=await self.delayed_frames([changed,returned])
        self.assertEqual(got,returned,"latest actual post-ACK image sent to the independent verifier")
        self.assertEqual(self.states,["running","unknown"])
        self.assertIsNone(self.s.last_planned[1]._kouwen_session_seed._proof)

    async def test_no_roi_change_stays_bounded_and_does_not_fake_effect(self):
        self.effect=trial.UNKNOWN
        got=await self.delayed_frames([])
        self.assertEqual(got,self.unchanged_target)
        self.assertEqual(self.states,["running","unknown"])
        self.assertIsNone(self.s.last_planned[1]._kouwen_session_seed._proof)

    async def test_unchanged_roi_uses_short_grace_not_full_original_budget(self):
        self.effect=trial.UNKNOWN
        self.config.app_response_timeout_s=2.0
        original=SessionSeed._scroll_readback_frame;elapsed=[]
        async def read(seed,action,timeout,required):
            loop=asyncio.get_running_loop();started=loop.time()
            f=await original(seed,action,timeout,required)
            elapsed.append(loop.time()-started);return f
        with patch.object(SessionSeed,"_scroll_readback_frame",new=read):
            got=await self.delayed_frames([])
        self.assertEqual(got,self.unchanged_target)
        self.assertEqual(self.states,["running","unknown"])
        self.assertEqual(len(elapsed),1)
        self.assertLess(elapsed[0],1.3,"valid unchanged frame need not wait full 2s")
        self.assertIsNone(self.s.last_planned[1]._kouwen_session_seed._proof)

    async def test_exact_stop_during_wait_never_posts_verifier_or_second_input(self):
        original=SessionSeed.get_readback_frame;stop_jobs=[]
        async def read(seed):
            async def stop():
                await asyncio.sleep(.035)
                await self.s.receive(json.dumps({"type":"kouwen.speech.cancel","data":{
                    "scope":"task","id":str(seed._native_id)}}))
            stop_jobs.append(asyncio.create_task(stop()))
            return await original(seed)
        with patch.object(SessionSeed,"get_readback_frame",new=read):
            h,tx=self.transaction();_,r=await self.submit(h,tx)
            await self.accept(h,tx,r)
            if self.s.job is not None:
                try:await asyncio.wait_for(self.s.job,5)
                except asyncio.CancelledError:pass
        for job in stop_jobs:await job
        self.assertEqual(len(self.physical()),1)
        self.assertEqual(self.lanes,["first"])
        self.assertNotIn("verified",self.states)
