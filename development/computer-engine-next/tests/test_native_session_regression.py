"""Recovered source-based offline Session regressions: Freefall test_frame_receive.py, test_stop_retrieves_finished_jobs.py."""
import asyncio,json,unittest
from unittest.mock import patch
from PIL import Image
from computer_engine.runtime.session import ComputerSession
from computer_engine.speech.pipeline import SpeechStart
from freefall.config import Config
from freefall.capture import encode_jpeg
from freefall.privacy import FrameGuard
from freefall.server.session import HEADER
def packet(seq,jpeg):return HEADER.pack(1,seq/4,seq)+jpeg
class NativeSessionRegression(unittest.IsolatedAsyncioTestCase):
 async def asyncSetUp(self):
  self.s=ComputerSession(Config(provider='fake',decider='fake',stt='fake',log_sessions=False));self.addAsyncCleanup(self.s.close)
 async def test_identical_heartbeat_is_new_generation_not_new_pixels(self):
  jpg=encode_jpeg(Image.new('RGB',(160,90),'blue'))
  with patch.object(self.s.clock,'now',side_effect=[10.,11.]):self.s.media(packet(1,jpg));self.s.media(packet(2,jpg))
  await self.s.receive(json.dumps({'type':'media.frame.meta','data':{'seq':2,'display':3,'changed_rect':[]}}))
  a,b=self.s.ring.latest(2);self.assertEqual((a.seq,a.t,a.changed),(1,10.,True));self.assertEqual((b.seq,b.t,b.changed),(2,11.,False))
  self.assertIs(a.jpeg,b.jpeg);self.assertEqual(b.meta['display'],3);self.assertTrue(b.meta['meta_received'])
 async def test_duplicate_sequence_and_bad_timestamp_do_not_advance(self):
  jpg=encode_jpeg(Image.new('RGB',(80,60),'white'));self.s.media(packet(1,jpg))
  with self.assertRaisesRegex(ValueError,'sequence'):self.s.media(packet(1,jpg))
  with self.assertRaisesRegex(ValueError,'timestamp'):self.s.media(HEADER.pack(1,float('nan'),2)+jpg)
  self.assertEqual(self.s.ring.seq,1)
 async def test_heartbeat_under_current_privacy_mask_does_not_advance(self):
  jpg=encode_jpeg(Image.new('RGB',(80,60),'white'));self.s.media(packet(1,jpg));self.s.frame_guard=FrameGuard([[0,0,10,10]]);self.s.media(packet(2,jpg))
  self.assertTrue(self.s.frame_guard.tripped);self.assertEqual(self.s.frame_guard.blocked,1);self.assertEqual(self.s.ring.seq,1)
 async def test_held_jpeg_is_not_reused_after_recovery(self):
  jpg=encode_jpeg(Image.new('RGB',(80,60)));self.s.frame_guard=FrameGuard([]);self.s.media(packet(1,jpg));self.assertIsNone(self.s.ring.newest());self.s.frame_guard=None
  with patch.object(Image,'open',wraps=Image.open) as decode:self.s.media(packet(2,jpg))
  self.assertEqual(decode.call_count,1);self.assertTrue(self.s.ring.newest().changed)
 async def test_owner_voice_cannot_enter_non_owner_session(self):
  with self.assertRaisesRegex(ValueError,'owner session required'):await self.s.voice_event(SpeechStart('unowned',0))
 async def test_stop_retrieves_and_cancels_native_job(self):
  started=asyncio.Event()
  async def long():started.set();await asyncio.Future()
  self.s.job=asyncio.create_task(long());await asyncio.wait_for(started.wait(),1);await asyncio.wait_for(self.s.stop(),1)
  self.assertTrue(self.s.job.cancelled());self.assertIsNone(self.s._selected_stop_id)
 async def test_cancel_one_queued_task_leaves_other_native_task_untouched(self):
  a=self.s.tasks.add('first fixture');b=self.s.tasks.add('second fixture');r=await self.s.stop_task(b.id)
  self.assertEqual(r['task_id'],b.id);self.assertEqual(r['state'],'stopped');self.assertIn(b.id,self.s.stopped);self.assertNotIn(a.id,self.s.stopped)
  self.assertEqual(self.s.tasks.get(a.id).status,'active');self.assertEqual(self.s.tasks.get(b.id).status,'done')
 async def test_unknown_selected_task_is_not_native_action(self):
  with self.assertRaisesRegex(ValueError,'unknown task'):await self.s.stop_task(999)
  with self.assertRaisesRegex(ValueError,'expected original native task id'):await self.s.stop_task(True)
