import asyncio
import unittest
from types import SimpleNamespace as S

from computer_engine.runtime.renderer_binding import RendererBinding
from computer_engine.runtime.ingress import Ingress, OwnerComputerRoute
from computer_engine.runtime.speech_delivery import SpeechDelivery
from computer_engine.speech.pipeline import SpeechPipeline


class Echo:
    def filter(self,p,t):return p
    def append(self,*a):pass
    def clear(self):pass
    def note(self,*a,**k):pass
    def verdict(self,*a):return 'speech'

class VAD:
    def __init__(self): self.n=0
    def feed(self,p):
        self.n+=1
        return [S(kind='speech_start')] if self.n%2 else [S(kind='speech_end',pcm=b'final')]
    def reset(self): self.n=0

class ASR:
    async def transcribe(self,p,r):return S(text='打开浏览器')


class RendererTests(unittest.IsolatedAsyncioTestCase):
    async def make(self,sink):
        wire=[];local=[];plays=[];states=[];errors=[]
        async def send(k,d):wire.append((k,d))
        async def normal(*a):local.append(a)
        async def stop(*a):pass
        async def playback(e):plays.append(e)
        async def state(e):states.append(e)
        async def error(e):errors.append(e)
        ingress=Ingress(OwnerComputerRoute(send),normal,stop,stop)
        ingress.select('computer')
        delivery=SpeechDelivery(ingress,playback_stop=playback,publish_state=state,on_error=error)
        delivery.start();self.addAsyncCleanup(delivery.close)
        time=[0.];epoch=['mic1']
        view=RendererBinding(sink,clock=lambda:time[0]);view.begin('owner')
        time[0]=2;view.microphone('owner','mic1',True)
        pipeline=SpeechPipeline(mode='ordinary',emit=view.emit_for(delivery,lambda:('owner',epoch[0])),
          vad=VAD(),asr=ASR(),resample=lambda p:p,playback_echo=Echo(),text_echo=Echo())
        pipeline.start();self.addAsyncCleanup(pipeline.close)
        return view,pipeline,delivery,time,epoch,wire,local,plays,states,errors

    async def speak(self,pipeline,delivery,wire,expected):
        await pipeline.feed_pcm24(bytes(960));await pipeline.feed_pcm24(bytes(960))
        for _ in range(50):
            await asyncio.sleep(.001)
            if len([x for x in wire if x[0]=='kouwen.speech.transcript' and x[1]['final']])==expected:break
        await delivery.drain()

    async def test_actual_single_pipeline_delivery_and_view(self):
        packets=[]
        view,p,d,t,epoch,wire,local,plays,states,errors=await self.make(packets.append)
        t[0]=4;await self.speak(p,d,wire,1)
        self.assertEqual([x[1]['text'] for x in wire if x[0]=='kouwen.speech.transcript' and x[1]['final']],['打开浏览器'])
        self.assertEqual(len([x for x in wire if x[0]=='kouwen.speech.start']),1)
        self.assertEqual(local,[]);self.assertEqual(errors,[])
        self.assertIn({'clip':'listen','active':False},packets)
        self.assertEqual(packets[-1],{'clip':'idle','active':False})
        self.assertEqual(view.frame().view.transcript,'打开浏览器')
        t[0]=5;p.tts_state(True,'好的');await d.drain()
        self.assertEqual(len(states),1)
        self.assertEqual(packets[-1],{'clip':'speak','active':False})
        p.tts_state(False);await d.drain()
        self.assertEqual(len(states),2)
        self.assertEqual(packets[-1],{'clip':'idle','active':False})
        view.native_event('owner','computer.label.updated',{'label':'Working'})
        self.assertEqual(packets[-1],{'clip':'act','active':True})
        view.native_stop('owner','stopping','s1')
        self.assertEqual(packets[-1],{'clip':'stop','active':True})
        view.native_stop('owner','released','s1')
        self.assertEqual(packets[-1],{'clip':'idle','active':False})
        view.close('owner')
        self.assertEqual(packets[-1],{'clip':None,'active':False})
        # Only display fields, no text, task IDs, or credentials sent to web.
        self.assertTrue(all(set(x)=={'clip','active'} for x in packets))

    async def test_same_pipeline_after_real_microphone_reopen(self):
        packets=[];view,p,d,t,epoch,wire,*_=await self.make(packets.append)
        t[0]=4;await self.speak(p,d,wire,1)
        await p.cancel(scope='speech');view.microphone('owner','mic1',False)
        epoch[0]='mic2';t[0]=5;p.resume_mic();view.microphone('owner','mic2',True)
        t[0]=7;await self.speak(p,d,wire,2)
        self.assertEqual(len([x for x in wire if x[0]=='kouwen.speech.transcript' and x[1]['final']]),2)
        self.assertEqual(packets[-1],{'clip':'idle','active':False})

    async def test_renderer_failure_does_not_drop_real_delivery(self):
        def bad(_):raise RuntimeError('fixture UI not present')
        with self.assertLogs('computer_engine.runtime.renderer_binding',level='WARNING'):
            _,p,d,t,_,wire,*_=await self.make(bad)
            t[0]=4;await self.speak(p,d,wire,1)
        self.assertEqual([x[1]['text'] for x in wire if x[0]=='kouwen.speech.transcript' and x[1]['final']],['打开浏览器'])


if __name__=='__main__':unittest.main()
