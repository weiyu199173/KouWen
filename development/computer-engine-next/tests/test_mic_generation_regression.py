"""Recovered mandatory generation guard regression, original Swift MicStreamerStopTests 131-176."""
import asyncio,unittest
from computer_engine.speech.ingress import MiniAudioIngress,MEDIA_HEADER
class PipelineSpy:
 def __init__(self):self.frames=[];self.entered=asyncio.Event();self.release=asyncio.Event()
 def start(self):pass
 def resume_mic(self):pass
 async def cancel(self,**kwargs):pass
 async def feed_pcm24(self,pcm):
  self.frames.append(pcm[0])
  if len(self.frames)==1:self.entered.set();await self.release.wait()
class MicGenerationRegression(unittest.IsolatedAsyncioTestCase):
 async def run_race(self,source):
  p=PipelineSpy();ingress=MiniAudioIngress(p,source=source);ingress.enable()
  async def send(n):
   pcm=bytes([n,0])*480
   if source=='native':await ingress.on_native_pcm(pcm)
   else:await ingress.on_binary(MEDIA_HEADER.pack(2,.1,n)+pcm)
  a=asyncio.create_task(send(1));await asyncio.wait_for(p.entered.wait(),1)
  b=asyncio.create_task(send(2));await asyncio.sleep(0)
  try:
   await ingress.disable();ingress.enable();p.release.set()
   await asyncio.wait_for(asyncio.gather(a,b),1);await send(3)
   self.assertEqual(p.frames,[1,3],'old callback entered new microphone turn')
  finally:
   p.release.set();await asyncio.gather(a,b,return_exceptions=True);await ingress.disable()
 async def test_old_native_callback_cannot_enter_new_generation(self):await self.run_race('native')
 async def test_old_websocket_callback_cannot_enter_new_generation(self):await self.run_race('websocket')
