"""Recovered original MiniSkydive session metadata/ASR global stop synthetic test."""
import asyncio,json,tempfile,unittest
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock
from PIL import Image
from skydive_agent.agent.runtime import SkyDiveRuntime
from skydive_agent.api.skydive_session import MEDIA_HEADER,SkydiveAppSession
from skydive_agent.audio.asr import MockASR
from skydive_agent.config import AgentConfig,AppConfig,VADConfig
def packet(seq,color):
 b=BytesIO();Image.new('RGB',(8,8),color=color).save(b,format='JPEG');j=b.getvalue();return MEDIA_HEADER.pack(1,.1,seq)+j,j
class MiniSourceContract(unittest.IsolatedAsyncioTestCase):
 def cfg(self):
  folder=tempfile.TemporaryDirectory();self.addCleanup(folder.cleanup);cfg=AppConfig(vad=VADConfig(backend='energy'),agent=AgentConfig(dry_run=True,device_target='windows'));cfg.context.runs_dir=folder.name;return cfg
 async def test_watch_metadata_binds_original_frame(self):
  s=SkydiveAppSession(None,SkyDiveRuntime(self.cfg(),llm=object(),asr=MockASR()));s._maybe_trigger_screen_watch=AsyncMock()
  p1,j1=packet(1,'black');p2,j2=packet(2,'red');await s.handle_binary(p1);await s.handle_binary(p2);self.assertEqual(s.latest_app_frame.jpeg_bytes,j2)
  d={'seq':1,'change_ratio':.25};await s.handle_json(json.dumps({'type':'media.frame.meta','data':d}));a,k=s._maybe_trigger_screen_watch.call_args
  self.assertEqual(a,(d,));self.assertEqual(k['frame_override'].jpeg_bytes,j1)
  await s.handle_json(json.dumps({'type':'media.frame.meta','data':{'seq':999}}));self.assertEqual(s._maybe_trigger_screen_watch.await_count,1)
 async def test_global_stop_cancels_late_asr_but_next_mic_turn_stays_on(self):
  for started in (False,True):
   with self.subTest(started=started):
    entered=asyncio.Event()
    class SlowASR:
     async def transcribe(self,*a):
      entered.set()
      try:await asyncio.Future()
      except asyncio.CancelledError:return SimpleNamespace(text='synthetic request',elapsed_ms=10.)
    s=SkydiveAppSession(None,SkyDiveRuntime(self.cfg(),llm=object(),asr=SlowASR()));s._start_task=AsyncMock();s.emit=AsyncMock();s._ptt_audio.extend(b'queued');s._spawn_asr_job(b'synthetic pcm');task,=s._asr_tasks
    if started:await asyncio.wait_for(entered.wait(),1)
    await s.handle_json(json.dumps({'type':'computer.input.nack','data':{'scope':'user'}}));await asyncio.wait_for(asyncio.gather(task,return_exceptions=True),1)
    s._start_task.assert_not_awaited();self.assertFalse(s._ptt_audio);self.assertEqual(s._asr_in_flight,0);self.assertFalse(s._asr_tasks);self.assertTrue(s.live_on)
