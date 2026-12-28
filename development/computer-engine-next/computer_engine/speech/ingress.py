"""Single authorized input source; compatible with Mini's existing wire format."""
from __future__ import annotations
import asyncio,math,struct
from typing import Any,AsyncIterator,Callable,Literal
from .pipeline import SpeechPipeline
MEDIA_HEADER=struct.Struct('>BdI')
AUDIO_KIND=2
PCM20_BYTES=960
class MiniAudioIngress:
    def __init__(self,pipeline:SpeechPipeline,*,source:Literal['websocket','native'],on_gap:Callable[[int,int],None]|None=None):
        if source not in ('websocket','native'):raise ValueError('unknown source')
        self.pipeline,self.source,self.on_gap=pipeline,source,on_gap
        self.enabled=False;self._tail=bytearray();self._epoch=0;self._last_seq=None;self._lock=asyncio.Lock()
    def enable(self):
        if self.enabled:return
        self._epoch+=1;self._last_seq=None;self._tail.clear()
        self.pipeline.start();self.pipeline.resume_mic();self.enabled=True
    async def disable(self):
        if not self.enabled:return
        self.enabled=False;self._epoch+=1;self._tail.clear();self._last_seq=None
        await self.pipeline.cancel(scope='speech',reason='mic_off')
    async def on_binary(self,raw):
        if self.source!='websocket':raise RuntimeError('wrong input source')
        if not raw or raw[0]!=AUDIO_KIND:return False
        if len(raw)<MEDIA_HEADER.size:raise ValueError('truncated audio envelope')
        kind,stamp,seq=MEDIA_HEADER.unpack_from(raw)
        if kind!=AUDIO_KIND or not math.isfinite(stamp) or stamp<0:raise ValueError('invalid audio envelope')
        payload=raw[MEDIA_HEADER.size:]
        if len(payload)%2:raise ValueError('invalid PCM16')
        if not self.enabled:return True
        epoch=self._epoch
        async with self._lock:
            if not self.enabled or epoch!=self._epoch:return True
            if self._last_seq is not None:
                expect=(self._last_seq+1)&0xffffffff
                delta=(seq-self._last_seq)&0xffffffff
                if delta == 0 or delta >= 0x80000000:
                    return True  # duplicate or late packet, including across wrap
                if seq != expect:
                    self._tail.clear()
                    reset = getattr(self.pipeline, "input_gap", None)
                    if reset is not None:
                        reset()
                    if self.on_gap is not None:
                        try:self.on_gap(expect,seq)
                        except Exception:pass
            self._last_seq=seq
            await self._consume(payload,epoch)
        return True
    async def on_native_pcm(self,pcm24):
        if self.source!='native':raise RuntimeError('wrong input source')
        if len(pcm24)%2:raise ValueError('invalid PCM16')
        epoch=self._epoch
        async with self._lock:
            if self.enabled and epoch==self._epoch:await self._consume(pcm24,epoch)
    async def _consume(self,pcm24,epoch):
        self._tail.extend(pcm24)
        while self.enabled and epoch==self._epoch and len(self._tail)>=PCM20_BYTES:
            frame=bytes(self._tail[:PCM20_BYTES]);del self._tail[:PCM20_BYTES]
            await self.pipeline.feed_pcm24(frame)
    def on_playback_pcm(self,played_pcm24):
        self.pipeline.note_playback(played_pcm24)
    def on_playback_state(self,speaking,text=''):
        self.pipeline.tts_state(speaking,text)
class NativeMicPump:
    def __init__(self,ingress,*,device=None,source_factory=None,on_error=None):
        if ingress.source!='native':raise ValueError('native ingress required')
        self.ingress,self.device,self._factory=ingress,device,source_factory
        self._task=None;self._on_error=on_error or (lambda _:None)
    def start(self):
        if self._task is not None and not self._task.done():return
        if self._factory is None:
            from skydive_agent.audio.mic import iter_microphone_pcm16
            self._factory=iter_microphone_pcm16
        self.ingress.enable();self._task=asyncio.create_task(self._run())
    async def _run(self):
        stream=None
        try:
            stream=self._factory(sample_rate=24000,chunk_ms=40,device=self.device)
            async for pcm in stream:
                if not self.ingress.enabled:break
                await self.ingress.on_native_pcm(pcm)
        except asyncio.CancelledError:raise
        except Exception:self._on_error('microphone_unavailable')
        finally:
            try:
                if stream is not None and hasattr(stream,'aclose'):await stream.aclose()
            finally:await self.ingress.disable()
    async def stop(self):
        await self.ingress.disable()
        if self._task is not None:
            self._task.cancel();await asyncio.gather(self._task,return_exceptions=True);self._task=None
