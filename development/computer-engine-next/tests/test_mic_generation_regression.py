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

class ASRRetirementRegression(unittest.IsolatedAsyncioTestCase):
 async def test_mute_cancels_cooperative_asr_and_reopen_does_not_wait(self):
  from computer_engine.speech.pipeline import SpeechPipeline,Transcript
  from tests.test_speech_engine import Echo,Vad,v,PCM16,PCM24,wait
  entered,cancelled=asyncio.Event(),asyncio.Event()
  calls=[];events=[]
  class ASR:
   async def transcribe(self,pcm,rate):
    calls.append(pcm)
    if len(calls)==1:
     entered.set()
     try:await asyncio.Event().wait()
     finally:cancelled.set()
    return 'new generation'
  p=SpeechPipeline(mode='ordinary',emit=events.append,vad=Vad([[v('speech_start'),v('speech_end')]]*2),
                   asr=ASR(),resample=lambda _:PCM16,playback_echo=Echo(),text_echo=Echo())
  self.addAsyncCleanup(p.close)
  ingress=MiniAudioIngress(p,source='native');ingress.enable()
  await ingress.on_native_pcm(PCM24);await asyncio.wait_for(entered.wait(),1)
  await ingress.disable()
  await asyncio.wait_for(cancelled.wait(),1)
  ingress.enable();await ingress.on_native_pcm(PCM24)
  await wait(lambda:any(isinstance(e,Transcript) for e in events))
  self.assertEqual([e.text for e in events if isinstance(e,Transcript)],['new generation'])
  self.assertEqual(len(calls),2)

 async def test_task_stop_does_not_cancel_active_asr(self):
  from computer_engine.speech.pipeline import SpeechPipeline,Transcript
  from tests.test_speech_engine import Echo,Vad,v,PCM16,PCM24,wait
  entered,release=asyncio.Event(),asyncio.Event()
  events=[]
  class ASR:
   async def transcribe(self,pcm,rate):
    entered.set();await release.wait();return 'independent question'
  p=SpeechPipeline(mode='ordinary',emit=events.append,vad=Vad([[v('speech_start'),v('speech_end')]]),
                   asr=ASR(),resample=lambda _:PCM16,playback_echo=Echo(),text_echo=Echo())
  self.addAsyncCleanup(p.close)
  ingress=MiniAudioIngress(p,source='native');ingress.enable()
  await ingress.on_native_pcm(PCM24);await asyncio.wait_for(entered.wait(),1)
  await p.cancel(scope='task',id='different-task')
  release.set()
  await wait(lambda:any(isinstance(e,Transcript) for e in events))
  self.assertEqual([e.text for e in events if isinstance(e,Transcript)],['independent question'])

 async def test_noncooperative_asr_stays_serial_and_old_result_is_ignored(self):
  from computer_engine.speech.pipeline import SpeechPipeline,Transcript
  from tests.test_speech_engine import Echo,Vad,v,PCM16,PCM24,wait
  entered,cancelled,release=asyncio.Event(),asyncio.Event(),asyncio.Event()
  calls=[];events=[]
  class ASR:
   async def transcribe(self,pcm,rate):
    calls.append(pcm)
    if len(calls)==1:
     entered.set()
     try:await release.wait()
     except asyncio.CancelledError:
      cancelled.set();await release.wait()
     return 'retired generation'
    return 'new generation'
  p=SpeechPipeline(mode='ordinary',emit=events.append,vad=Vad([[v('speech_start'),v('speech_end')]]*2),
                   asr=ASR(),resample=lambda _:PCM16,playback_echo=Echo(),text_echo=Echo())
  self.addAsyncCleanup(p.close)
  ingress=MiniAudioIngress(p,source='native');ingress.enable()
  try:
   await ingress.on_native_pcm(PCM24);await asyncio.wait_for(entered.wait(),1)
   await ingress.disable();await asyncio.wait_for(cancelled.wait(),1)
   ingress.enable();await ingress.on_native_pcm(PCM24)
   await asyncio.sleep(0)
   self.assertEqual(len(calls),1)
   self.assertFalse(any(isinstance(e,Transcript) for e in events))
  finally:release.set()
  await wait(lambda:any(isinstance(e,Transcript) for e in events))
  self.assertEqual([e.text for e in events if isinstance(e,Transcript)],['new generation'])
  self.assertEqual(len(calls),2)
