"""KouWen speech event adapter. Delegates VAD/ASR/echo to locked upstreams."""
from __future__ import annotations
import asyncio,time,uuid
from collections import deque
from dataclasses import dataclass
from typing import Any,Callable,Literal,Protocol
Mode=Literal['ordinary','live']
Scope=Literal['speech','playback','task']
@dataclass(frozen=True,slots=True)
class SpeechStart:
    id:str
    t:float
@dataclass(frozen=True,slots=True)
class Transcript:
    id:str
    revision:int
    text:str
    final:bool
    t:float
@dataclass(frozen=True,slots=True)
class SpeechEnd:
    id:str
    t:float
@dataclass(frozen=True,slots=True)
class Cancel:
    id:str|None
    scope:Scope
    reason:str
    t:float
@dataclass(frozen=True,slots=True)
class TtsState:
    speaking:bool
    t:float
@dataclass(frozen=True,slots=True)
class SpeechError:
    id:str|None
    code:str
    t:float
Event=SpeechStart|Transcript|SpeechEnd|Cancel|TtsState|SpeechError
Emit=Callable[[Event],None]
class Vad(Protocol):
    def feed(self,pcm16:bytes)->list[Any]: ...
    def reset(self)->None: ...
class Asr(Protocol):
    async def transcribe(self,pcm:bytes,rate:int)->Any: ...
class PlaybackEcho(Protocol):
    def append(self,pcm:bytes,now:float)->None: ...
    def filter(self,pcm:bytes,now:float)->bytes: ...
    def clear(self)->None: ...
class TextEcho(Protocol):
    def note(self,text:str,now:float,played:bool=True)->None: ...
    def verdict(self,text:str,now:float)->str: ...
    def clear(self)->None: ...
class LiveInput(Protocol):
    async def push_audio_24k(self,pcm24k:bytes)->None: ...
    async def cancel_current(self,reason:str)->None: ...
@dataclass(slots=True)
class _Turn:
    id:str
    generation:int
    revision:int=0
    last_text:str=''
    ended:bool=False
@dataclass(slots=True)
class _Job:
    turn:_Turn
    pcm:bytes
    final:bool
class SpeechPipeline:
    """Single mic; finals use backpressure instead of discarding utterances."""
    def __init__(self,*,mode:Mode,emit:Emit,playback_echo:PlaybackEcho,text_echo:TextEcho,
                 vad:Vad|None=None,asr:Asr|None=None,resample:Callable[[bytes],bytes]|None=None,
                 live:LiveInput|None=None,max_pending_finals:int=4,clock:Callable[[],float]=time.monotonic):
        if mode not in ('ordinary','live'): raise ValueError('invalid mode')
        if mode=='ordinary' and (vad is None or asr is None or resample is None or live is not None): raise ValueError('ordinary requires VAD, ASR, resampler; no Live transport')
        if mode=='live' and (live is None or any(x is not None for x in (vad,asr,resample))): raise ValueError('live requires only Live transport; no second ASR')
        if max_pending_finals<1: raise ValueError('positive queue capacity required')
        self.mode,self.emit,self.clock=mode,emit,clock
        self.vad,self.asr,self.resample,self.live=vad,asr,resample,live
        self.playback_echo,self.text_echo=playback_echo,text_echo
        self.max_pending_finals=max_pending_finals
        self._generation=0; self._active=None
        self._partial=None; self._finals=deque()
        self._wake=asyncio.Event(); self._space=asyncio.Event(); self._space.set()
        self._worker=None; self._asr_job=None; self._running=False; self._mic_on=False; self._tts=False
        self._live_turns={}
    def start(self):
        if self._running: return
        self._running=True; self._mic_on=True
        if self.mode=='ordinary': self._worker=asyncio.create_task(self._run_asr())
    def note_playback(self,pcm24):
        if self._running and pcm24 and len(pcm24)%2==0:self.playback_echo.append(pcm24,self.clock())
    def tts_state(self,speaking,text=''):
        if speaking and text:self.text_echo.note(text,self.clock(),played=True)
        if self._tts!=speaking:
            self._tts=speaking;self.emit(TtsState(speaking,self.clock()))
    def _new_turn(self,id=None):
        t=_Turn(id or uuid.uuid4().hex,self._generation)
        self.emit(SpeechStart(t.id,self.clock()))
        if self._tts:self.emit(Cancel(t.id,'playback','barge_in',self.clock()))
        return t
    def _end(self,t):
        if not t.ended:t.ended=True;self.emit(SpeechEnd(t.id,self.clock()))
    def _publish(self,t,text,final):
        if not self._running or not self._mic_on or t.generation!=self._generation:return
        text=text.strip()
        if not text or self.text_echo.verdict(text,self.clock()) in ('echo','tail'):
            if final:self.emit(Cancel(t.id,'speech','empty_or_echo_final',self.clock()))
            return
        if not final and (t.ended or text==t.last_text):return
        t.revision+=1;t.last_text=text
        self.emit(Transcript(t.id,t.revision,text,final,self.clock()))
    def input_gap(self):
        """Discard broken speech without cancelling already sealed ASR jobs."""
        if self.mode != 'ordinary' or not self._running or not self._mic_on:
            return
        turn, self._active = self._active, None
        self._partial = None
        self.vad.reset()
        if turn is not None:
            self._end(turn)
            self.emit(Cancel(turn.id, 'speech', 'audio_gap', self.clock()))

    async def feed_pcm24(self,pcm):
        if not self._running or not self._mic_on:return
        if not isinstance(pcm,bytes) or len(pcm) not in (960,1920):raise ValueError('20 or 40ms mono PCM16 at 24kHz required')
        filtered=self.playback_echo.filter(pcm,self.clock())
        if self.mode=='live':
            await self.live.push_audio_24k(filtered);return
        for ev in self.vad.feed(self.resample(filtered)):
            if ev.kind=='speech_start':
                if self._active is not None:self._end(self._active)
                self._active=self._new_turn()
            elif ev.kind in ('speech_partial','speech_end') and self._active is not None:
                t=self._active;data=bytes(ev.pcm)
                if ev.kind=='speech_partial':self._partial=_Job(t,data,False)
                else:
                    self._end(t);self._active=None
                    if self._partial is not None and self._partial.turn is t:self._partial=None
                    while len(self._finals)>=self.max_pending_finals and self._mic_on and t.generation==self._generation:
                        self._space.clear();await self._space.wait()
                    # A single VAD batch can contain another start/end pair.
                    # Never reinterpret those old samples after disable + enable.
                    if not self._mic_on or t.generation!=self._generation:return
                    self._finals.append(_Job(t,data,True))
                self._wake.set()
    async def _run_asr(self):
        while self._running:
            await self._wake.wait()
            if self._finals:job=self._finals.popleft();self._space.set()
            elif self._partial is not None:job,self._partial=self._partial,None
            else:self._wake.clear();continue
            if job.turn.generation!=self._generation or (job.turn.ended and not job.final):continue
            # A retired microphone generation must not hold a cooperative
            # ASR transport open while the new generation waits behind it.
            # Keep one in-flight coroutine: an adapter that does not settle
            # still blocks the worker. Cancellation is not remote confirmation.
            # Never retry an old job.
            task=None
            try:
                task=asyncio.ensure_future(self.asr.transcribe(job.pcm,16000))
                self._asr_job=task
                result=await task
                self._publish(job.turn,str(getattr(result,'text',result) or ''),job.final)
            except asyncio.CancelledError:
                if asyncio.current_task().cancelling():raise  # worker shutdown
                if job.final and job.turn.generation==self._generation and self._mic_on:
                    self.emit(SpeechError(job.turn.id,'asr_failed',self.clock()))
            except Exception:
                if job.final and job.turn.generation==self._generation and self._mic_on:self.emit(SpeechError(job.turn.id,'asr_failed',self.clock()))
            finally:
                if self._asr_job is task:self._asr_job=None
    def provider_event(self,kind,id,text=''):
        if self.mode!='live' or not self._running or not self._mic_on or not id:return
        if kind=='start':
            if id not in self._live_turns:self._live_turns[id]=self._new_turn(id)
            return
        t=self._live_turns.get(id)
        if t is None:return
        if kind=='end':self._end(t)
        elif kind=='partial':self._publish(t,text,False)
        elif kind=='final':self._publish(t,text,True);self._end(t);self._live_turns.pop(id,None)
    async def cancel(self,*,scope='task',reason='user_stop',id=None):
        self.emit(Cancel(id,scope,reason,self.clock()))
        if scope!='speech':return
        self._mic_on=False;self._generation+=1
        if self._active is not None:self._end(self._active)
        for t in self._live_turns.values():self._end(t)
        self._active=None;self._live_turns.clear();self._partial=None;self._finals.clear();self._space.set()
        if self._asr_job is not None:self._asr_job.cancel()
        if self.vad is not None:self.vad.reset()
    def resume_mic(self):
        if not self._running:raise RuntimeError('start first')
        self._mic_on=True
    async def close(self):
        if not self._running:return
        try:
            await self.cancel(scope='speech',reason='shutdown')
            if self.live is not None:await self.live.cancel_current('shutdown')
        finally:
            self._running=False;self._wake.set()
            if self._worker is not None:
                self._worker.cancel();await asyncio.gather(self._worker,return_exceptions=True);self._worker=None
            self.playback_echo.clear();self.text_echo.clear();self.tts_state(False)
