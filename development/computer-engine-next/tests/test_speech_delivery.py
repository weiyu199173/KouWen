import asyncio,unittest
from types import SimpleNamespace as S
from computer_engine.runtime.ingress import Ingress,OwnerComputerRoute
from computer_engine.runtime.speech_delivery import SpeechDelivery
from computer_engine.speech.pipeline import SpeechPipeline,SpeechStart,SpeechEnd,Transcript,Cancel,TtsState,SpeechError
class Echo:
 def filter(self,p,t):return p
 def append(self,*a):pass
 def clear(self):pass
 def note(self,*a,**k):pass
 def verdict(self,*a):return 'speech'
class VAD:
 def __init__(self):self.n=0
 def feed(self,p):
  self.n+=1
  if self.n==1:return [S(kind='speech_start')]
  if self.n==2:return [S(kind='speech_partial',pcm=b'partial')]
  return [S(kind='speech_end',pcm=b'final')]
 def reset(self):pass
class ASR:
 async def transcribe(self,p,r):return S(text='问候' if p==b'final' else '问')
class DeliveryTests(unittest.IsolatedAsyncioTestCase):
 def make(self):
  wires=[];normal=[];stops=[];play=[];states=[];errors=[]
  async def send(k,d):wires.append((k,d))
  async def ns(*a):normal.append(a)
  async def stop(*a):stops.append(a)
  async def playback(e):play.append(e)
  async def state(e):states.append(e)
  async def err(e):errors.append(e)
  r=Ingress(OwnerComputerRoute(send),ns,stop,stop)
  d=SpeechDelivery(r,playback_stop=playback,publish_state=state,on_error=err);d.start();self.addAsyncCleanup(d.close)
  return r,d,wires,normal,stops,play,states,errors
 async def test_pipeline_real_event_adapter_one_final(self):
  r,d,w,n,st,pl,states,err=self.make();r.select('computer')
  sp=SpeechPipeline(mode='ordinary',emit=d.emit,vad=VAD(),asr=ASR(),resample=lambda p:p,playback_echo=Echo(),text_echo=Echo());sp.start()
  self.addAsyncCleanup(sp.close)
  await sp.feed_pcm24(bytes(960));await sp.feed_pcm24(bytes(960));await sp.feed_pcm24(bytes(960))
  for _ in range(20):
   await asyncio.sleep(.001)
   if any(k=='kouwen.speech.transcript' and d1['final'] for k,d1 in w):break
  await d.drain()
  self.assertEqual(len([x for x in w if x[0]=='kouwen.speech.start']),1)
  self.assertEqual(len([x for x in w if x[0]=='kouwen.speech.end']),1)
  self.assertEqual([d1['text'] for k,d1 in w if k=='kouwen.speech.transcript' and d1['final']],['问候'])
  self.assertEqual(n,[]);self.assertEqual(st,[]);self.assertEqual(err,[])
 async def test_latch_mode_when_speech_start_emitted(self):
  r,d,w,n,*_=self.make();d.emit(SpeechStart('x',0));r.select('computer')
  d.emit(Transcript('x',1,'normal',True,0));await d.drain()
  self.assertEqual(n,[('normal','x',None)]);self.assertEqual(w,[])
 async def test_late_partial_coalesces_no_reorder_or_final_loss(self):
  r,d,w,n,*_=self.make();r.select('computer')
  d.emit(SpeechStart('x',0));d.emit(Transcript('x',1,'a',False,0));d.emit(Transcript('x',2,'ab',False,0))
  d.emit(SpeechEnd('x',0));d.emit(Transcript('x',3,'abc',True,0));await d.drain()
  self.assertEqual([x[0] for x in w],['kouwen.speech.start','kouwen.speech.transcript','kouwen.speech.end','kouwen.speech.transcript'])
  self.assertEqual(w[1][1]['text'],'ab');self.assertTrue(w[-1][1]['final'])
 async def test_scope_task_lane_and_playback_separate(self):
  r,d,w,n,st,pl,states,err=self.make();r.select('computer')
  d.emit(Cancel('42','task','test',0),task_route='computer');r.select('normal')
  d.emit(Cancel('u','playback','barge_in',0));d.emit(TtsState(False,0));await d.drain()
  self.assertEqual(w,[('kouwen.speech.cancel',{'id':'42','scope':'task'})]);self.assertEqual(st,[]);self.assertEqual(len(pl),1);self.assertEqual(len(states),1)
 async def test_explicit_selected_task_without_route_is_not_misrouted(self):
  r,d,w,n,st,pl,states,err=self.make();r.select('computer')
  d.emit(Cancel('42','task','test',0));await d.drain()
  self.assertEqual(w,[]);self.assertEqual(st,[]);self.assertEqual(err[0].code,'task_target_lane_missing')
 async def test_asr_error_retires_only_utterance(self):
  r,d,w,n,st,pl,states,err=self.make();r.select('computer')
  d.emit(SpeechStart('old',0));d.emit(SpeechError('old','asr_failed',0));d.emit(Transcript('old',1,'late',True,0))
  d.emit(SpeechStart('next',0));d.emit(Transcript('next',1,'new',True,0));await d.drain()
  self.assertEqual([x[0] for x in w],['kouwen.speech.start','kouwen.speech.cancel','kouwen.speech.start','kouwen.speech.transcript']);self.assertEqual(len(err),1)

 async def test_queued_old_speech_retires_on_explicit_exit(self):
  r,d,w,n,st,pl,states,err=self.make();r.select('computer')
  d.emit(SpeechStart('old',0));d.emit(Transcript('old',1,'old open browser',True,0))
  await r.exit_computer();await d.drain()
  self.assertEqual(w,[('kouwen.speech.cancel',{'id':None,'scope':'speech'})]);self.assertEqual(st,[()]);self.assertEqual(n,[])
 async def test_normal_pending_and_new_computer_survive_exit(self):
  r,d,w,n,st,pl,states,err=self.make()
  d.emit(SpeechStart('a',0));r.select('computer');d.emit(SpeechStart('old',0))
  await r.exit_computer();d.emit(Transcript('a',1,'weather',True,0));d.emit(Transcript('old',1,'late',True,0));r.select('computer')
  d.emit(SpeechStart('new',0));d.emit(Transcript('new',1,'open browser',True,0));await d.drain()
  self.assertEqual(n,[('weather','a',None)])
  self.assertEqual([k for k,_ in w],['kouwen.speech.cancel','kouwen.speech.start','kouwen.speech.transcript'])
  self.assertEqual(w[-1][1]['id'],'new')

 async def test_error_display_cannot_kill_next_task(self):
  r,d,w,n,*_=self.make()
  async def broken(*a):raise RuntimeError('fixture destroyed view')
  d.on_error=broken
  with self.assertLogs('computer_engine.runtime.speech_delivery',level='WARNING'):
   d.emit(SpeechError(None,'fixture_error',0));d.emit(SpeechStart('new',0));d.emit(Transcript('new',1,'hello',True,0))
   async with asyncio.timeout(.5):await d.drain()
  self.assertEqual(n,[('hello','new',None)])
