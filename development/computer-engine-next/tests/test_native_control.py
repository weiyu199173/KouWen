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



 async def make_direct(self):
  from computer_engine.runtime.direct_first_provider import DirectFirstReceiver
  a=DirectFirstReceiver()
  v={"receiver":{"provider":a.provider,"provider_name":a.provider_name,"endpoint":a.endpoint,
     "configuration":a.configuration,"owner_generation":4},"scope_revision":3,
     "screen":"selected-display","input":"selected-display","target_signature":"a"*64}
  r=asyncio.StreamReader(limit=MAX_CONTROL+1);w=Writer();seen=[];o=NativePipeOwner(r,w,on_event=seen.append)
  await o.start(brain_url='ws://127.0.0.1:8765/v1/session',mode='drive',drive_selected=True,display=2,direct_review=v)
  e={"review":v,"session":"s-direct","display":2,"source":"x11","target_signature":"a"*64}
  return o,r,w,seen,e
 async def test_c3_exact_terminal_drains_after_closed_only(self):
  _,_,_,_,e=await self.make_direct()
  for event,expect in (({"type":"stopped"},True),({"type":"stopped","extra":True},False),(None,False)):
   r=asyncio.StreamReader(limit=MAX_CONTROL+1);w=Writer();o=NativePipeOwner(r,w)
   await o.start(brain_url="ws://127.0.0.1:8765/v1/session",mode="drive",drive_selected=True,display=2,
      direct_review={**e["review"],"action_profile":"c3-goal-v1"})
   self.assertFalse(await o.consume_closed_c3_stop_receipt())
   await o.close()
   if event is not None:r.feed_data(json.dumps(event).encode()+b"\n")
   r.feed_eof()
   self.assertEqual(await o.consume_closed_c3_stop_receipt(),expect)
   self.assertEqual(o.stopped_observed,expect);self.assertTrue(o.closed);self.assertFalse(o.ready)
   self.assertEqual(w.sent[-1],{"kind":"stop"})
 async def test_c2_review_focus_flag_exact_selected_display_only(self):
  from computer_engine.runtime.native_control import open_control,_direct_evidence
  _,_,_,_,e=await self.make_direct();old=e["review"]
  c2={**old,"c2_focus":True}
  command=open_control(brain_url="ws://127.0.0.1:8765/v1/session",mode="drive",drive_selected=True,display=2,direct_review=c2)
  self.assertEqual(command["selection"]["direct_review"],c2)
  self.assertTrue(_direct_evidence({**e,"review":c2},c2,2))
  self.assertFalse(_direct_evidence(e,c2,2))
  self.assertFalse(_direct_evidence({**e,"review":c2},old,2))
  for bad in ({**c2,"c2_focus":False},{**c2,"c2_focus":1},{**c2,"input":"none"},{**c2,"target_signature":None}):
   with self.assertRaises(ValueError):
    open_control(brain_url="ws://127.0.0.1:8765/v1/session",mode="drive",drive_selected=True,display=2,direct_review=bad)
 async def test_c3_profile_exact_never_inherits_c2(self):
  from computer_engine.runtime.native_control import open_control,_direct_evidence
  _,_,_,_,e=await self.make_direct();old=e["review"]
  c3={**old,"action_profile":"c3-goal-v1"}
  command=open_control(brain_url="ws://127.0.0.1:8765/v1/session",mode="drive",drive_selected=True,display=2,direct_review=c3)
  self.assertEqual(command["selection"]["direct_review"],c3)
  self.assertTrue(_direct_evidence({**e,"review":c3},c3,2))
  self.assertFalse(_direct_evidence(e,c3,2))
  for bad in ({**c3,"c2_focus":True},{**c3,"action_profile":None},{**c3,"action_profile":"unknown"},{**c3,"input":"none"},{**c3,"target_signature":None}):
   with self.assertRaises(ValueError):
    open_control(brain_url="ws://127.0.0.1:8765/v1/session",mode="drive",drive_selected=True,display=2,direct_review=bad)
 async def test_direct_verified_receipt_exact_parent_child_one_use(self):
  o,r,w,seen,e=await self.make_direct()
  self.assertEqual(w.sent[-1]["selection"]["direct_review"],e["review"])
  self.event(r,'direct_consent_request',id=1,evidence=e);await o.poll()
  self.assertFalse(await o.consent_reply(1,True));self.assertFalse(await o.direct_consent_reply(1,e,True,current=lambda:False))
  self.assertFalse(await o.direct_consent_reply(1,{**e,"display":3},True,current=lambda:True))
  self.assertFalse(await o.direct_consent_reply(1,{**e,"target_signature":"b"*64},True,current=lambda:True))
  self.assertFalse(await o.direct_consent_reply(2,e,True,current=lambda:True))
  self.assertTrue(await o.direct_consent_reply(1,e,True,current=lambda:True))
  self.assertFalse(await o.direct_consent_reply(1,e,True,current=lambda:True))
  self.assertEqual(w.sent[-1],{"kind":"direct_consent","id":1,"accepted":True,"evidence":e})
  self.assertIsNone(o.direct_evidence)
  self.event(r,'ready',session=e["session"]);await o.poll()
  self.assertEqual(o.direct_evidence,e);e["review"]["scope_revision"]=99
  self.assertNotEqual(o.direct_evidence,e)
  await o.begin_stop();self.assertIsNone(o.direct_evidence)
 async def test_direct_wrong_target_or_naked_legacy_event_fails_closed(self):
  o,r,w,seen,e=await self.make_direct()
  self.event(r,'consent_request',id=1,question='DeepSeek')
  with self.assertRaises(ValueError):await o.poll()
  self.assertFalse(o.ready);self.assertTrue(o.closed)
  o,r,w,seen,e=await self.make_direct()
  self.event(r,'direct_consent_request',id=1,evidence={**e,"display":1})
  with self.assertRaises(ValueError):await o.poll()
  self.assertFalse(o.ready);self.assertTrue(o.closed)
  o,r,w,seen,e=await self.make_direct()
  self.event(r,'direct_consent_request',id=1,evidence={**e,"target_signature":"b"*64})
  with self.assertRaises(ValueError):await o.poll()
  self.assertFalse(o.ready);self.assertTrue(o.closed)
 async def test_direct_ready_without_same_review_or_after_stop_denied(self):
  o,r,w,seen,e=await self.make_direct();self.event(r,'ready',session=e["session"])
  with self.assertRaises(ValueError):await o.poll()
  o,r,w,seen,e=await self.make_direct();self.event(r,'direct_consent_request',id=1,evidence=e);await o.poll()
  self.assertTrue(await o.direct_consent_reply(1,e,True,current=lambda:True))
  self.event(r,'ready',session='wrong')
  with self.assertRaises(ValueError):await o.poll()
  o,r,w,seen,e=await self.make_direct();self.event(r,'direct_consent_request',id=1,evidence=e);await o.poll()
  await o.begin_stop();self.assertFalse(await o.direct_consent_reply(1,e,True,current=lambda:True))
  self.event(r,'ready',session=e["session"]);self.assertIsNone(await o.poll());self.assertFalse(o.ready)


 async def test_explicit_no_screen_native_receipt_not_numeric_or_visual_fallback(self):
  from computer_engine.runtime.direct_first_provider import DirectFirstReceiver
  a=DirectFirstReceiver()
  v={"receiver":{"provider":a.provider,"provider_name":a.provider_name,"endpoint":a.endpoint,
     "configuration":a.configuration,"owner_generation":4},"scope_revision":3,"screen":"none","input":"none","target_signature":None}
  r=asyncio.StreamReader(limit=MAX_CONTROL+1);w=Writer();o=NativePipeOwner(r,w)
  with self.assertRaises(ValueError):await o.start(brain_url='ws://127.0.0.1:8765/v1/session',mode='dry-run',display=2,direct_review=v)
  with self.assertRaises(ValueError):await o.start(brain_url='ws://127.0.0.1:8765/v1/session',mode='guide',direct_review=v)
  await o.start(brain_url='ws://127.0.0.1:8765/v1/session',mode='dry-run',direct_review=v)
  e={"review":v,"session":"s-none","display":None,"source":"none","target_signature":None}
  self.event(r,'direct_consent_request',id=1,evidence=e);await o.poll()
  self.assertFalse(await o.direct_consent_reply(1,{**e,"display":1,"source":"x11"},True,current=lambda:True))
  self.assertTrue(await o.direct_consent_reply(1,e,True,current=lambda:True))
  self.event(r,'ready',session="s-none");await o.poll()
  self.assertEqual(o.direct_evidence,e)

 async def test_direct_x11_requires_exact_actual_picker_signature_before_open(self):
  o,r,w,seen,e=await self.make_direct();v=e["review"]
  other=NativePipeOwner(asyncio.StreamReader(limit=MAX_CONTROL+1),Writer())
  for bad in ({**v,"target_signature":None},{**v,"target_signature":"not-a-hash"}):
   with self.assertRaises(ValueError):await other.start(brain_url='ws://127.0.0.1:8765/v1/session',mode="drive",drive_selected=True,display=2,direct_review=bad)
  self.assertFalse(other.opened)
  with self.assertRaises(ValueError):await other.start(brain_url='ws://127.0.0.1:8765/v1/session',mode="drive",drive_selected=True,direct_review=v)
