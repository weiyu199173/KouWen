"""Original MiniSkydive early preparation and VAD contract, pure dry-run.
Source tests/test_llm_and_asr.py:387-419,447-527. No real desktop or provider.
"""
import asyncio,tempfile,unittest,struct
from io import BytesIO
from PIL import Image
from skydive_agent.actions.executor import DryRunExecutor
from skydive_agent.actions.parser import match_instant_partial_prep
from skydive_agent.agent.runtime import SkyDiveRuntime
from skydive_agent.audio.asr import MockASR
from skydive_agent.audio.vad import EnergyVAD,SileroVAD
from skydive_agent.config import AppConfig,VADConfig
from skydive_agent.llm.client import LLMCallResult
class Fake:
 def __init__(self,partial,final):
  self.partial,self.final=partial,final;self.last_usage={};self.last_ttft_ms=15.;self.fast_messages=[];self.reflect_calls=0
 async def stream_fast_action(self,messages):
  self.fast_messages.append(list(messages))
  yield (self.partial if 'Trigger: partial_speech' in str(messages[-1]['content']) else self.final)+'\n'
 async def reflect_low_thinking(self,messages):
  self.reflect_calls+=1;return LLMCallResult(content='{"task_completed":true,"should_continue":false,"next_action_plan":""}')
 async def aclose(self):pass
def tone(ms):
 n=16000*ms//1000;return struct.pack('<%dh'%n,*[12000 if i%8<4 else -12000 for i in range(n)])
class MiniEarlyContract(unittest.TestCase):
 def runtime(self,partial,final):
  folder=tempfile.TemporaryDirectory();self.addCleanup(folder.cleanup)
  cfg=AppConfig();cfg.context.runs_dir=folder.name;cfg.agent.dry_run=True;cfg.agent.auto_capture_screen=False;cfg.agent.early_action_on_partial=True
  llm=Fake(partial,final);exe=DryRunExecutor()
  rt=SkyDiveRuntime(cfg,llm=llm,asr=MockASR(),executor=exe)
  b=BytesIO();Image.new('RGB',(320,180),(40,80,140)).save(b,format='JPEG',quality=75);rt.update_frame(b.getvalue(),320,180,label='screen')
  return rt,llm,exe
 def test_native_vad_has_periodic_partials_while_still_speaking(self):
  cfg=VADConfig(backend='silero',sample_rate=16000,start_ms=90,hangover_ms=250,streaming_partial=True,partial_min_ms=300,partial_interval_ms=300)
  for vad,ms,count in [(SileroVAD(cfg,prob_fn=lambda c:.95 if any(c) else .01),32,33),(EnergyVAD(cfg),40,25)]:
   events=[]
   for _ in range(count):events.extend(vad.feed(tone(ms)))
   for _ in range(10):events.extend(vad.feed(bytes(16000*ms//1000*2)))
   kinds=[e.kind for e in events];self.assertIn('speech_start',kinds)
   partial=[e for e in events if e.kind=='speech_partial'];self.assertGreaterEqual(len(partial),2);self.assertGreater(partial[-1].duration_ms,partial[0].duration_ms);self.assertEqual(kinds[-1],'speech_end')
 def test_native_early_prep_preserves_model_prefix(self):
  rt,llm,exe=self.runtime('open_app "Google Chrome"','say "Browser opened and ready"\ndone "completed"')
  r=asyncio.run(rt.submit_partial_speech('Open the browser',wait=True))
  self.assertEqual(r['status'],'early_acted');self.assertEqual(llm.reflect_calls,0);self.assertEqual([c.verb for c in exe.executed],['open_app'])
  final=asyncio.run(rt.submit_text('Open the browser and search for Python',source='voice',wait=True))
  self.assertEqual(final['status'],'completed');self.assertEqual(len(llm.fast_messages),2);self.assertEqual(llm.fast_messages[1][:len(llm.fast_messages[0])],llm.fast_messages[0])
 def test_native_partial_cannot_type_half_sentence(self):
  rt,llm,exe=self.runtime('type "half sentence"\npress return','done "ok"')
  r=asyncio.run(rt.submit_partial_speech('Send a message saying',wait=True));self.assertEqual(r['status'],'early_noop');self.assertEqual(exe.executed,[])
 def test_native_instant_chinese_prelaunch_is_deduplicated(self):
  rt,llm,exe=self.runtime('noop','done "ok"')
  cmd=match_instant_partial_prep('帮我打开浏览器然后');self.assertEqual(cmd.verb,'open_app')
  r=asyncio.run(rt.submit_partial_speech('帮我打开浏览器',wait=True));self.assertEqual(r['status'],'early_acted');self.assertTrue(r.get('instant'));self.assertFalse(llm.fast_messages)
  self.assertEqual([c.verb for c in exe.executed],['open_app'])
  r=asyncio.run(rt.submit_partial_speech('帮我打开浏览器然后',wait=True));self.assertEqual(r['status'],'early_noop');self.assertEqual(len(exe.executed),1)
 def test_global_stop_cancels_pending_partial_requeue(self):
  rt,_,_=self.runtime('noop','done "ok"')
  class Gated(Fake):
   def __init__(self):
    super().__init__('noop','done "ok"');self.calls=0;self.entered=asyncio.Event();self.release=asyncio.Event()
   async def stream_fast_action(self,messages):
    self.calls+=1;self.entered.set();await self.release.wait();yield 'noop\n'
  async def run():
   llm=Gated();rt.llm=llm
   first=await rt.submit_partial_speech('look at the',wait=False);self.assertEqual(first['status'],'early_started')
   await asyncio.wait_for(llm.entered.wait(),1)
   second=await rt.submit_partial_speech('look at the chart',wait=False);self.assertEqual(second['status'],'queued')
   gate=asyncio.Event();real=rt.submit_partial_speech
   async def gated(text,**kw):await gate.wait();return await real(text,**kw)
   rt.submit_partial_speech=gated
   running=rt._active_task;self.assertIsNotNone(running);llm.release.set();await asyncio.wait_for(running,1)
   requeue=rt._partial_requeue_task;self.assertIsNotNone(requeue);self.assertFalse(requeue.done())
   await rt.stop_current(reason='nack:user');gate.set();await asyncio.gather(requeue,return_exceptions=True)
   self.assertTrue(requeue.cancelled());self.assertEqual(llm.calls,1);self.assertIsNone(rt._pending_partial_text);self.assertIsNone(rt._active_task)
   await rt.aclose()
  asyncio.run(run())
