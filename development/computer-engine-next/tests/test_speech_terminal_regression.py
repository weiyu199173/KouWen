import asyncio,unittest
from computer_engine.runtime.ingress import Ingress,OwnerComputerRoute
from computer_engine.runtime.speech_delivery import SpeechDelivery
from computer_engine.speech.pipeline import SpeechPipeline
from tests.test_speech_delivery import VAD,Echo
from types import SimpleNamespace as S
class EmptyASR:
 async def transcribe(self,p,r):return S(text='' if p==b'final' else 'partial')
class PartialFailure:
 def __init__(self):self.partial=asyncio.Event()
 async def transcribe(self,p,r):
  if p==b'partial':self.partial.set();raise ValueError('fixture partial ASR failure')
  return S(text='新任务')
class FinalEcho(Echo):
 def verdict(self,t,now):return 'echo' if t=='新任务' else 'speech'
class GoodASR:
 async def transcribe(self,p,r):return S(text='新任务')
class R(unittest.IsolatedAsyncioTestCase):
 async def make(self,asr,echo):
  wire=[];errors=[]
  async def send(k,d):wire.append((k,d))
  async def no(*a):pass
  async def err(e):errors.append(e)
  r=Ingress(OwnerComputerRoute(send),no,no,no);r.select('computer')
  d=SpeechDelivery(r,playback_stop=no,publish_state=no,on_error=err);d.start();self.addAsyncCleanup(d.close)
  sp=SpeechPipeline(mode='ordinary',emit=d.emit,vad=VAD(),asr=asr,resample=lambda p:p,playback_echo=Echo(),text_echo=echo);sp.start();self.addAsyncCleanup(sp.close)
  return r,d,sp,wire,errors
 async def test_empty_and_echo_retire_only_utterance(self):
  for asr,echo in [(EmptyASR(),Echo()),(GoodASR(),FinalEcho())]:
   r,d,sp,w,err=await self.make(asr,echo)
   for _ in range(3):await sp.feed_pcm24(bytes(960))
   for _ in range(100):
    await asyncio.sleep(.001)
    if any(k=='kouwen.speech.cancel' for k,_ in w):break
   await d.drain();self.assertFalse(r._utterances);self.assertTrue(sp._mic_on)
   self.assertEqual([k for k,_ in w],['kouwen.speech.start','kouwen.speech.end','kouwen.speech.cancel']);self.assertEqual(err,[])
 async def test_partial_failure_does_not_kill_final(self):
  a=PartialFailure();r,d,sp,w,err=await self.make(a,Echo())
  for _ in range(2):await sp.feed_pcm24(bytes(960))
  async with asyncio.timeout(1):await a.partial.wait()
  await d.drain();await sp.feed_pcm24(bytes(960))
  for _ in range(100):
   await asyncio.sleep(.001)
   if any(k=='kouwen.speech.transcript' and x['final'] for k,x in w):break
  await d.drain();self.assertEqual([x['text'] for k,x in w if k=='kouwen.speech.transcript' and x['final']],['新任务']);self.assertEqual(err,[]);self.assertFalse(r._utterances)
