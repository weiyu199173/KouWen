from skydive_agent.config import VADConfig, ASRConfig
from computer_engine.speech.adapters import ordinary
from computer_engine.speech.pipeline import Transcript
from types import SimpleNamespace
import asyncio,unittest,struct
class CountingRemote:
 def __init__(self):self.calls=[]
 async def transcribe(self,pcm,rate):
  self.calls.append((len(pcm),rate));return SimpleNamespace(text='fixture')
async def run(policy):
 events=[];a=CountingRemote();cfg=VADConfig(backend='energy')
 sp=ordinary(emit=events.append,vad_config=cfg,asr_config=ASRConfig(),remote_asr=a,stt_early=policy);sp.start()
 voiced=struct.pack('<h',4200)*480;quiet=bytes(960)
 for f in [voiced]*65+[quiet]*30:
  await sp.feed_pcm24(f);await asyncio.sleep(0)
 for _ in range(100):
  if any(isinstance(e,Transcript) and e.final for e in events):break
  await asyncio.sleep(.001)
 assert len([e for e in events if isinstance(e,Transcript) and e.final])==1
 await sp.close();assert cfg.streaming_partial
 return len(a.calls),sp.vad.cfg.streaming_partial
class T(unittest.IsolatedAsyncioTestCase):
 async def test_remote_auto_single_final(self):self.assertEqual(await run('auto'),(1,False))
 async def test_remote_explicit_early(self):
  n,enabled=await run('on');self.assertGreater(n,1);self.assertTrue(enabled)
 async def test_remote_early_off(self):self.assertEqual(await run('off'),(1,False))
