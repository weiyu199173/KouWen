"""Original Freefall STT and early gate on an already-authorized PCM source.

There is no microphone, second recognizer, task creation, or receipt minting.
A sealed result is internal evidence for the original trusted microphone
owner; the caller must still verify the actual provider's signed receipt and
the exact native hard-seal before routing the *same* transcript.
"""
from __future__ import annotations
import asyncio,hashlib,threading
from dataclasses import dataclass,field

class SpeechRetired(RuntimeError):pass
class SpeechUnconfirmed(RuntimeError):pass


def _yes(fn):
    try:return fn() is True
    except Exception:return False


@dataclass(frozen=True,slots=True,repr=False)
class SharedSpeechTranscript:
    source:object=field(repr=False)
    provider_text:str=field(repr=False)
    text:str=field(repr=False)
    sent_wave_hash:str=field(repr=False)
    full_wave_hash:str=field(repr=False)
    provider_text_hash:str=field(repr=False)
    cleaned_text_hash:str=field(repr=False)
    stop_word:bool
    early_used:bool
    attempts:int


class _CurrentSTT:
    """Original configured provider, with current capture and duplicate fence."""
    def __init__(self,owner,original):
        self.owner=owner;self.original=original;self.name=original.name;self._serial=asyncio.Lock();self._results={}
    async def transcribe(self,pcm,rate):
        from freefall.audio.stt import pcm_to_wav
        o=self.owner;o._live()
        if rate!=o.rate or type(pcm) is not bytes or not pcm or len(pcm)%2:
            raise ValueError('invalid native PCM')
        h=hashlib.sha256(pcm_to_wav(pcm,rate)).hexdigest()
        async with self._serial:
            o._live()
            speculative=asyncio.current_task() is not o._seal_task
            if o.paid_route and h in o._attempted:
                if h not in self._results:raise SpeechUnconfirmed('same audio attempt not repeated')
                text=self._results[h]
            else:
                o._attempted.add(h);o.attempts+=1
                if o._before_attempt is not None:o._before_attempt(pcm,rate,speculative)
                text=await self.original.transcribe(pcm,rate);o._live()
                if type(text) is not str:raise SpeechUnconfirmed('original STT returned no verified text')
                self._results[h]=text
            o._last_sent_hash=h
            if speculative and o._after_attempt is not None:o._after_attempt(pcm,rate,h,text)
            return text


class FreefallSharedUtterance:
    """One existing native source/utterance, one async actor, one final result.

    Original EarlyTranscriber is used as-is. Auto follows the original
    provider local/remote policy. A new spoken continuation may lead to a
    different final waveform after explicit cloud early mode; no same unknown
    waveform is automatically uploaded again. There is no ASR on unsealed
    input except Freefall's explicitly enabled early-preview path.
    """
    def __init__(self,config,source,rate,*,current,seal_current,original_stt=None,before_attempt=None,after_attempt=None):
        from freefall.config import Config
        from freefall.audio.stt import DeepSeekTranscription,make_stt,voice_stays_local
        from freefall.audio.early import early_enabled,EarlyTranscriber
        from freefall.server.session import MAX_TALK_S
        if type(config) is not Config or source is None or type(rate) is not int or rate<=0 or not all(map(callable,(current,seal_current))):
            raise ValueError('exact original native source and Freefall config required')
        if any(x is not None and not callable(x) for x in (before_attempt,after_attempt)):raise ValueError("invalid native speech attempt owner")
        self._before_attempt=before_attempt;self._after_attempt=after_attempt
        self._loop=asyncio.get_running_loop()
        self.config=config;self.source=source;self.rate=rate
        self.current=current;self.seal_current=seal_current
        self._canceled=threading.Event();self._sealed=False;self._overflow=False
        self._audio=bytearray();self._samples=0;self._seal_task=None
        self.attempts=0;self._attempted=set();self._last_sent_hash=None
        self.paid_route=not voice_stays_local(config)
        self._live()
        if original_stt is None:
            original=make_stt(config.stt,config)
        else:
            # Only the same original DeepSeekTranscription class on the
            # exact private local signed adapter. No global env/key transfer
            # or arbitrary provider injection.
            from urllib.parse import urlsplit
            if type(original_stt) is not DeepSeekTranscription or config.stt!='deepseek:asr':
                raise ValueError('exact original local speech adapter required')
            u=urlsplit(original_stt.base_url)
            if u.scheme!='http' or u.hostname!='127.0.0.1' or not u.port or not 1<=u.port<=65535 or u.path or u.query or u.fragment or u.username or u.password:
                raise ValueError('exact original local speech endpoint required')
            original=original_stt
        self._max_seconds=min(MAX_TALK_S,getattr(original,'MAX_SECONDS',MAX_TALK_S))
        self._stt=_CurrentSTT(self,original)
        self._early=EarlyTranscriber(self._stt,rate) if early_enabled(config) else None

    def _live(self):
        if self._canceled.is_set() or not _yes(self.current):raise SpeechRetired('native speech source retired')

    def _actor(self):
        if asyncio.get_running_loop() is not self._loop:raise RuntimeError('original native speech actor changed')

    def feed(self,chunk):
        self._actor();self._live()
        if self._sealed or type(chunk) is not bytes or len(chunk)%2:raise ValueError('invalid native utterance chunk')
        if not chunk:return
        self._samples+=len(chunk)//2
        if self._overflow or self._samples>self.rate*self._max_seconds:
            self._overflow=True;self._audio.clear()
            if self._early is not None:self._early.cancel()
            return
        self._audio.extend(chunk)
        if self._early is not None:self._early.feed(chunk,self._audio)

    async def preview(self):
        """The original VoicePipeline's growing PCM partial, not a final.
        
        Only the exact actor may call this for its opt-in original partial
        path. The already attempted waveform is never bought again.
        """
        from freefall.audio.utterance import heard_speech
        self._actor();self._live()
        if self._sealed or self._overflow:return None
        pcm=bytes(self._audio)
        if not pcm or not heard_speech(pcm,self.rate):return None
        return await self._stt.transcribe(pcm,self.rate)

    async def seal(self):
        from freefall.audio.stt import AudioTooLong,pcm_to_wav
        from freefall.audio.utterance import heard_speech,clean_transcript,is_stop
        self._actor();self._live()
        if self._sealed or not _yes(self.seal_current):raise SpeechRetired('native hard-seal not current')
        self._sealed=True
        self._seal_task=asyncio.current_task()
        try:
            if self._overflow:
                raise AudioTooLong('Freefall',self._samples/self.rate,self._max_seconds)
            pcm=bytes(self._audio)
            if not pcm or not heard_speech(pcm,self.rate):return None
            early=self._early
            text=await early.take() if early is not None else None
            early_used=text is not None
            self._live()
            if text is None:
                # If the latest paid early run was not invalidated by a real
                # continuation, an unknown/empty result must not be blindly
                # uploaded once more just because trailing quiet accrued.
                if self.paid_route and early is not None and early.stats.started>early.stats.discarded:
                    raise SpeechUnconfirmed('original early speech result unconfirmed')
                text=await self._stt.transcribe(pcm,self.rate)
            self._live()
            if not _yes(self.seal_current):raise SpeechRetired('native utterance seal retired')
            cleaned=clean_transcript(text)
            if not cleaned:return None
            return SharedSpeechTranscript(self.source,text,cleaned,self._last_sent_hash,
                hashlib.sha256(pcm_to_wav(pcm,self.rate)).hexdigest(),hashlib.sha256(text.encode()).hexdigest(),
                hashlib.sha256(cleaned.encode()).hexdigest(),is_stop(cleaned),early_used,self.attempts)
        finally:
            self._audio.clear();self._seal_task=None
            if self._early is not None:self._early.cancel()

    def request_cancel(self):
        """Can be called by the original native Stop/mute owner, any thread."""
        self._canceled.set()
        def retire():
            if self._early is not None:self._early.cancel()
            self._audio.clear()
            task=self._seal_task
            if task is not None and not task.done():task.cancel()
        try:self._loop.call_soon_threadsafe(retire)
        except RuntimeError:pass
