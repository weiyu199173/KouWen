"""Original Freefall frame-hold contract on KouWen's real Session subclass.
Source: upstream test_frames_held.py:21-76,104-116;
test_frame_hold_recovery.py:180-241,277-315,340-355. No OS or socket.
"""
import asyncio,json,unittest
from unittest.mock import patch
from PIL import Image
from freefall.capture import encode_jpeg
from freefall.config import Config
from freefall.server.session import HEADER
from computer_engine.runtime.session import ComputerSession

class NativeFrameHoldContract(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.s=ComputerSession(Config(provider='fake',decider='fake',log_sessions=False))
        self.addAsyncCleanup(self.s.close)
        self.jpg=encode_jpeg(Image.new('RGB',(64,48),'blue'))
        self.frame(1)
    def frame(self,seq):
        self.s.media(HEADER.pack(1,seq/10,seq)+self.jpg)
    async def status(self,**fields):
        await self.s.receive(json.dumps({'type':'client.state','data':{'held':[],**fields}}))
    async def test_hold_reason_changes_without_resetting_first_time(self):
        await self.status(frames_held='focused field unavailable')
        reason,since=self.s.frames_held
        await self.status(frames_held='capture unavailable')
        self.assertEqual(self.s.frames_held,('capture unavailable',since))
        await self.status()
        self.assertIsNone(self.s.frames_held)
        self.assertIsNotNone(self.s.frame_hold())
    async def test_held_frame_not_reused_after_clear_even_with_new_seq(self):
        original=self.s.ring.newest()
        await self.status(frames_held='capture unavailable');self.frame(2);await self.status()
        self.assertIsNotNone(self.s.frame_hold());self.assertIsNotNone(self.s.frame_hold(original))
        with patch.object(self.s.clock,'now',return_value=original.t):self.frame(3)
        self.assertEqual(self.s.ring.newest().t,original.t)
        self.assertFalse(self.s.ring.newest().changed)
        self.assertIsNone(self.s.frame_hold());self.assertIsNotNone(self.s.frame_hold(original))
    async def test_a_hold_and_clear_during_pending_fresh_refuses_it(self):
        await self.status(frames_held='first hold');await self.status()
        entered=asyncio.Event();original_wait=self.s.ring.wait_for
        async def wait(*a,**kw):
            entered.set();return await original_wait(*a,**kw)
        with patch.object(self.s.ring,'wait_for',wait):
            task=asyncio.create_task(self.s.fresh())
            await asyncio.wait_for(entered.wait(),1)
            await self.status(frames_held='second hold');await self.status();self.frame(2)
            with self.assertRaisesRegex(ValueError,'held:'):await asyncio.wait_for(task,1)
        await asyncio.wait_for(self.s.fresh(),1)
    async def test_malformed_hold_does_not_partially_apply_state(self):
        await self.status(frontmost_app='first')
        with self.assertRaisesRegex(ValueError,'invalid frames_held'):
            await self.status(frames_held=12,frontmost_app='second')
        self.assertEqual(self.s.state['frontmost_app'],'first')
        self.assertIsNone(self.s.frames_held)
