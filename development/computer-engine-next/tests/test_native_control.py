import asyncio,json
from computer_engine.runtime.native_control import NativePipeOwner,input_control,MAX_CONTROL
import unittest
class Writer:
 def __init__(self):self.sent=[];self.closed=False
 def write(self,b):self.sent.append(json.loads(b))
 async def drain(self):pass
 def close(self):self.closed=True
 async def wait_closed(self):pass
class Test(unittest.IsolatedAsyncioTestCase):
 async def make(self):
  r=asyncio.StreamReader(limit=MAX_CONTROL+1);w=Writer();seen=[];o=NativePipeOwner(r,w,on_event=seen.append)
  await o.start(brain_url='ws://127.0.0.1:8765/v1/session',mode='guide')
  return o,r,w,seen
 @staticmethod
 def event(r,kind,**data):r.feed_data(json.dumps({'type':kind,**data}).encode()+b'\n')
 async def test_ready_typed_same_stream_and_integer_native_ids(self):
  o,r,w,seen=await self.make()
  with self.assertRaises(RuntimeError):await o.send('input.text.append',{'text':'early'})
  self.event(r,'ready',session='s1');await o.poll()
  await o.send('kouwen.speech.start',{'id':'u'})
  await o.send('kouwen.speech.transcript',{'id':'u','revision':1,'text':'你好','final':True,'correction_of':8})
  await o.send('kouwen.speech.cancel',{'id':8,'scope':'task'})
  await o.send('input.text.append',{'text':'第二件事','spoken':False})
  self.assertEqual(w.sent[-3]['event']['correction_of'],'8');self.assertEqual(w.sent[-2]['event']['id'],'8');self.assertEqual(w.sent[-1]['event']['text'],'第二件事');self.assertEqual(seen,[{'type':'ready','session':'s1'}])
 async def test_stop_preopen_retires_late_ready_and_preserves_unknown_eof(self):
  o,r,w,seen=await self.make();await o.begin_stop()
  self.event(r,'ready',session='late');self.assertIsNone(await o.poll());self.assertFalse(o.ready)
  r.feed_eof();self.assertIs(await o.poll(),False);self.assertFalse(o.stopped_observed)
  self.assertEqual(w.sent[-1],{'kind':'stop'})
 async def test_exact_native_consent_and_confirmation_only(self):
  o,r,w,seen=await self.make()
  self.assertFalse(await o.consent_reply(1,True));self.event(r,'consent_request',id=7,question='fixture');await o.poll()
  self.assertFalse(await o.consent_reply(8,True));self.assertTrue(await o.consent_reply(7,True));self.assertFalse(await o.consent_reply(7,True))
  self.event(r,'ready',session='s1');await o.poll();self.event(r,'confirmation_request',id='x',summary='fixture');await o.poll()
  self.assertFalse(await o.confirmation_reply('y',True));self.assertTrue(await o.confirmation_reply('x',False));self.assertFalse(await o.confirmation_reply('x',True))
 async def test_invalid_event_not_silently_used_and_close_stops(self):
  o,r,w,seen=await self.make();await o.close();self.assertTrue(w.closed);self.assertEqual(w.sent[-1],{'kind':'stop'})
  self.event(r,'stopped');await o.poll();self.assertTrue(o.stopped_observed)
  with self.assertRaises(ValueError):input_control('computer.commands',{'cmds':[]})

