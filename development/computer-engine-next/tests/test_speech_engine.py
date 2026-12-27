import asyncio,unittest
from collections import deque
from types import SimpleNamespace as NS
from computer_engine.speech.pipeline import SpeechPipeline,Transcript,Cancel
from computer_engine.speech.ingress import MiniAudioIngress,NativeMicPump,MEDIA_HEADER
PCM24=b'\x01\x00'*480
PCM16=b'\x01\x00'*320
class Echo:
    def __init__(self):self.heard=[];self.played=[]
    def append(self,p,t):self.played.append(p)
    def filter(self,p,t):return p
    def note(self,x,t,played=True):self.heard.append(x)
    def verdict(self,x,t):return 'echo' if x in self.heard else 'user'
    def clear(self):self.heard.clear();self.played.clear()
class Vad:
    def __init__(self,batches):self.batches=deque(batches);self.resets=0
    def feed(self,p):return self.batches.popleft() if self.batches else []
    def reset(self):self.resets+=1
class Asr:
    def __init__(self,replies=()):self.replies=deque(replies);self.calls=[]
    async def transcribe(self,p,rate):self.calls.append((len(p),rate));return NS(text=self.replies.popleft() if self.replies else str(len(p)))
def v(kind,p=PCM16):return NS(kind=kind,pcm=p)
async def wait(predicate):
    async with asyncio.timeout(3):
        while not predicate():await asyncio.sleep(0)
class PipelineTests(unittest.IsolatedAsyncioTestCase):
    def ordinary(self,vad,asr,cap=4):
        self.events=[];echo=Echo()
        p=SpeechPipeline(mode='ordinary',emit=self.events.append,vad=vad,asr=asr,resample=lambda _:PCM16,playback_echo=echo,text_echo=echo,max_pending_finals=cap)
        p.start();self.addAsyncCleanup(p.close);return p
    def finals(self):return [e for e in self.events if isinstance(e,Transcript) and e.final]
    async def test_partial_final_same_id(self):
        p=self.ordinary(Vad([[v('speech_start')],[v('speech_partial')],[v('speech_end')]]),Asr(['打开','打开浏览器']))
        await p.feed_pcm24(PCM24);await p.feed_pcm24(PCM24);await wait(lambda:any(isinstance(e,Transcript) for e in self.events))
        await p.feed_pcm24(PCM24);await wait(lambda:len(self.finals())==1);tx=[e for e in self.events if isinstance(e,Transcript)]
        self.assertEqual([(e.text,e.revision) for e in tx],[('打开',1),('打开浏览器',2)]);self.assertEqual(tx[0].id,tx[1].id)
    async def test_task_stop_keeps_new_speech(self):
        vad=Vad([[v('speech_start')],[v('speech_end')]]);p=self.ordinary(vad,Asr(['新的问题']))
        await p.feed_pcm24(PCM24);await p.cancel(scope='task',id='dsh-old');await p.feed_pcm24(PCM24)
        await wait(lambda:len(self.finals())==1);self.assertEqual(vad.resets,0)
    async def test_long_sentence_not_truncated(self):
        full=PCM16*3000;p=self.ordinary(Vad([[v('speech_start')],[v('speech_end',full)]]),Asr())
        await p.feed_pcm24(PCM24);await p.feed_pcm24(PCM24);await wait(lambda:len(self.finals())==1);self.assertEqual(self.finals()[0].text,str(len(full)))
    async def test_backpressure_keeps_every_final(self):
        gate=asyncio.Event();entered=asyncio.Event()
        class Slow(Asr):
            async def transcribe(self,p,rate):
                if not entered.is_set():entered.set();await gate.wait()
                return await super().transcribe(p,rate)
        p=self.ordinary(Vad([[v('speech_start'),v('speech_end')]]*3),Slow(['甲','乙','丙']),cap=1)
        await p.feed_pcm24(PCM24);await entered.wait();await p.feed_pcm24(PCM24)
        third=asyncio.create_task(p.feed_pcm24(PCM24));await asyncio.sleep(0);self.assertFalse(third.done())
        gate.set();await third;await wait(lambda:len(self.finals())==3);self.assertEqual([e.text for e in self.finals()],['甲','乙','丙'])
    async def test_mic_off_invalidates_inflight_only(self):
        gate=asyncio.Event();entered=asyncio.Event()
        class Slow(Asr):
            async def transcribe(self,p,rate):entered.set();await gate.wait();return NS(text='迟到旧句')
        p=self.ordinary(Vad([[v('speech_start'),v('speech_end')]]),Slow())
        await p.feed_pcm24(PCM24);await entered.wait();await p.cancel(scope='speech');gate.set();await asyncio.sleep(0);await asyncio.sleep(0);self.assertEqual(self.finals(),[])
    async def test_live_no_second_asr(self):
        events=[];echo=Echo()
        class Transport:
            def __init__(self):self.audio=[];self.stops=[]
            async def push_audio_24k(self,p):self.audio.append(p)
            async def cancel_current(self,r):self.stops.append(r)
        t=Transport();p=SpeechPipeline(mode='live',emit=events.append,live=t,playback_echo=echo,text_echo=echo)
        p.start();self.addAsyncCleanup(p.close);await p.feed_pcm24(PCM24);p.provider_event('start','u');p.provider_event('partial','u','打开');p.provider_event('end','u');p.provider_event('final','u','打开设置')
        self.assertEqual([e.text for e in events if isinstance(e,Transcript)],['打开','打开设置'])
        await p.cancel(scope='task',id='dsh');await p.cancel(scope='speech');await p.feed_pcm24(PCM24);self.assertEqual(t.audio,[PCM24]);self.assertEqual(t.stops,[])
class InputTests(unittest.IsolatedAsyncioTestCase):
    def stub(self):
        class P:
            def __init__(self):self.frames=[];self.stops=[];self.played=[]
            def start(self):pass
            def resume_mic(self):pass
            async def cancel(self,*,scope,reason):self.stops.append((scope,reason))
            async def feed_pcm24(self,p):self.frames.append(p)
            def note_playback(self,p):self.played.append(p)
            def tts_state(self,*x):pass
        return P()
    async def test_wire_format_no_double_source_and_disable(self):
        p=self.stub();gaps=[];b=MiniAudioIngress(p,source='websocket',on_gap=lambda x,y:gaps.append((x,y)))
        pkt=lambda seq,data:MEDIA_HEADER.pack(2,0.1,seq)+data
        self.assertTrue(await b.on_binary(pkt(1,PCM24)));self.assertEqual(p.frames,[])
        b.enable();await b.on_binary(pkt(1,PCM24*2));await b.on_binary(pkt(3,PCM24[:400]));await b.on_binary(pkt(4,PCM24[400:]))
        self.assertEqual(p.frames,[PCM24]*3);self.assertEqual(gaps,[(2,3)])
        self.assertFalse(await b.on_binary(MEDIA_HEADER.pack(1,0.1,1)+b'jpeg'))
        with self.assertRaises(RuntimeError):await b.on_native_pcm(PCM24)
        with self.assertRaises(ValueError):await b.on_binary(b'\x02')
        b.on_playback_pcm(PCM24);self.assertEqual(p.played,[PCM24]);await b.disable();await b.on_binary(pkt(5,PCM24));self.assertEqual(len(p.frames),3)
    async def test_native_generator_close(self):
        p=self.stub();b=MiniAudioIngress(p,source='native');opened,closed=asyncio.Event(),asyncio.Event()
        async def src(**kw):
            try:yield PCM24*2;opened.set();await asyncio.Event().wait()
            finally:closed.set()
        n=NativeMicPump(b,source_factory=src);n.start();await asyncio.wait_for(opened.wait(),1);await n.stop()
        self.assertTrue(closed.is_set());self.assertEqual(p.frames,[PCM24]*2);self.assertEqual(p.stops,[('speech','mic_off')])
