"""Recovered Freefall test_frame_notifications.py tests using actual Session.ring."""
import asyncio,unittest
from unittest.mock import patch
from computer_engine.runtime.session import ComputerSession
from freefall.config import Config
from freefall.types import Frame
class FrameWakeupTests(unittest.IsolatedAsyncioTestCase):
 async def asyncSetUp(self):
  self.session=ComputerSession(Config(provider='fake',decider='fake',stt='fake',log_sessions=False));self.addAsyncCleanup(self.session.close);self.ring=self.session.ring
 async def test_first_frame_wakes_without_polling(self):
  async def bad(*a,**k):self.fail('should wake from actual frame event')
  with patch('asyncio.sleep',bad):
   r=asyncio.create_task(self.ring.wait_first(60));f=Frame(b'',1,1,1);asyncio.get_running_loop().call_soon(self.ring.push,f)
   self.assertIs(await asyncio.wait_for(r,1),f)
 async def test_capture_thread_heartbeat_not_mistaken_for_changed_screen(self):
  ring=self.ring;seen=asyncio.Event()
  def changed(f):seen.set();return f.changed
  first=asyncio.create_task(ring.wait_first(60));change=asyncio.create_task(ring.wait_for(changed,60));await asyncio.sleep(0)
  b=Frame(b'',1,1,1,changed=False);await asyncio.to_thread(ring.push,b);self.assertIs(await asyncio.wait_for(first,1),b);await asyncio.wait_for(seen.wait(),1);self.assertFalse(change.done())
  c=Frame(b'',1,1,2);await asyncio.to_thread(ring.push,c);self.assertIs(await asyncio.wait_for(change,1),c);self.assertEqual(ring.changes,1)
 async def test_in_place_metadata_notifies_reader_without_polling(self):
  f=self.ring.push(Frame(b'',1,1,1));scanned=asyncio.Event()
  def captured(x):scanned.set();return x.meta.get('captured')==2.
  async def bad(*a,**k):self.fail('metadata change should notify')
  with patch('asyncio.sleep',bad):
   r=asyncio.create_task(self.ring.wait_for(captured,60));await asyncio.wait_for(scanned.wait(),1);self.assertFalse(r.done());f.meta['captured']=2.;self.ring.notify();self.assertIs(await asyncio.wait_for(r,1),f)
 async def test_cancelled_waiter_not_called_on_later_frame(self):
  self.assertIsNone(await self.ring.wait_first(.01));p=asyncio.create_task(self.ring.wait_first());await asyncio.sleep(0);p.cancel()
  with self.assertRaises(asyncio.CancelledError):await p
  with patch.object(asyncio.get_running_loop(),'call_soon_threadsafe',side_effect=AssertionError('stale reader')):self.ring.push(Frame(b'',1,1,1))
