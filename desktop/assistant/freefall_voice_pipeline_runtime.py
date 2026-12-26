"""Run the pinned VoicePipeline on the one already observed native EnergyVAD.

The native reader owns the source clock and actual original EnergyVAD. Its
start, exact PCM chunks and hard end are delivered to this adapter. We bind
the original run's two dependency names to per-instance event adapters,
rather than classify the microphone a second time or copy its control flow.
The original run, partial, _addressed, EarlyTranscriber.take and _final own
all processing and decision thresholds.
"""
from __future__ import annotations
import asyncio,contextvars,hashlib,types,unicodedata
from freefall.audio.voice import VoicePipeline,INTENT_COMPLETE
from freefall.audio.vad import VADEvent
from freefall.audio.early import EarlyTranscriber
from freefall.audio.stt import pcm_to_wav
from freefall.audio.utterance import clean_transcript
from freefall.decide.base import addressed_to_agent
from .freefall_shared_speech import SpeechRetired,SpeechUnconfirmed

def _digest(pcm,rate):return hashlib.sha256(pcm_to_wav(pcm,rate)).hexdigest()

async def run_native_voice_pipeline(chunks,*,native_end,noise_db,current,stt,
                                    signed_lookup,decide,admit,final,early):
    """One original run, with exact native VAD start/end metadata.

    chunks yields the actual onset pre-roll followed by native PCM chunks.
    Exhaustion is legal solely after the same original VAD's hard end;
    disconnection raises rather than invoking a synthetic final.
    signed_lookup is an actual provider-receipt lookup by transmitted WAV
    hash; no text or guessed probability can mint a task here.
    """
    latest=contextvars.ContextVar('original-signed-stt',default=None)
    decisions=contextvars.ContextVar('original-signed-decision',default=None)
    final_record=None
    tasks={}
    buffer=bytearray()
    ended=False
    real_end=None
    class NativeEvents:
        def __init__(self,rate):
            if rate!=16000:raise SpeechRetired('native rate changed')
            self.rate=rate;self.noise_db=noise_db
            self.started=False
        def feed(self,pcm,*,emit_speech=True):
            if not current():raise SpeechRetired('native source retired')
            if type(pcm) is not bytes or not pcm or len(pcm)%960:
                raise SpeechRetired('native source frame mismatch')
            buffer.extend(pcm);t=len(buffer)/(2*self.rate)
            if not self.started:
                self.started=True
                return [VADEvent('start',t=t)]
            return [VADEvent('speech',bytes(buffer),t)] if emit_speech else []
        def utterance(self):return bytes(buffer)
        def flush(self):
            nonlocal ended,real_end
            expected=native_end()
            if not current() or type(expected) is not bytes or expected!=buffer or not self.started:
                raise SpeechRetired('actual native EnergyVAD hard end unavailable')
            ended=True;real_end=expected
            return [VADEvent('end',expected,len(expected)/(2*self.rate))]

    class SignedSTT:
        async def transcribe(self,pcm,rate):
            if not current() or rate!=16000 or not pcm:raise SpeechRetired('native source retired')
            d=_digest(pcm,rate)
            # Original early and partial may request an identical waveform.
            # One actual provider result, including a failed/unknown attempt.
            if d not in tasks:tasks[d]=asyncio.create_task(stt.transcribe(pcm,rate))
            raw=await asyncio.shield(tasks[d])
            rec=signed_lookup(d)
            if not current() or rec is None or rec[1]!=raw or rec[0].get('audioHash')!=d:
                raise SpeechUnconfirmed('actual signed STT receipt unavailable')
            latest.set((d,rec))
            return raw

    class ObservedEarly(EarlyTranscriber):
        def _start(self,pcm):
            self._native_digest=_digest(pcm,self.rate)
            return super()._start(pcm)
        async def take(self):
            # Only the original EarlyTranscriber decides whether the actual
            # sent prefix still covers the native final. Preserve its exact
            # source proof across the original separate asyncio task.
            was_current=self._valid and self._task is not None
            value=await super().take()
            if was_current and value is None:
                # The actual original still-valid early provider attempt
                # failed. Do not charge a retry of the same spoken waveform
                # merely because the native hard end contains more silence.
                raise SpeechUnconfirmed('current early speech result unknown')
            if value is not None:
                d=getattr(self,'_native_digest',None)
                rec=signed_lookup(d)
                if rec is None or rec[1]!=value:raise SpeechUnconfirmed('original early receipt unavailable')
                latest.set((d,rec))
            return value

    class SignedDecider:
        name='original-current-official-decider'
        async def decide(self,questions,*,text='',images=(),state=None):
            rec=latest.get()
            if not current() or rec is None or images or state is not None:
                raise SpeechUnconfirmed('original speech decision source unavailable')
            d,(g,raw,frames,preview)=rec
            text=str(text)
            if clean_transcript(raw)!=text or g.get('audioHash')!=d:
                raise SpeechUnconfirmed('original speech decision transcript mismatch')
            partial=questions==[addressed_to_agent(),INTENT_COMPLETE]
            if not partial and questions!=[addressed_to_agent()]:
                raise SpeechUnconfirmed('unexpected original speech questions')
            if partial and not preview:raise SpeechUnconfirmed('partial receipt not current')
            answers,proof=await decide(g,raw,text,questions,current)
            if not current() or proof is None or not answers:
                raise SpeechUnconfirmed('original signed decision missing')
            decisions.set((d,proof))
            return answers

    async def on_intent(text):
        # The original run also calls on_intent at a true final. Only its
        # actual unsealed callback may carry the original provisional proof.
        rec=latest.get();decision=decisions.get()
        if ended or not current() or rec is None or decision is None or rec[0]!=decision[0]:return
        d,(g,raw,frames,preview)=rec
        if preview and clean_transcript(raw)==text:
            result=admit(g,raw,str(text),d,decision[1])
            if asyncio.iscoroutine(result):await result

    async def on_final(text):
        nonlocal final_record
        rec=latest.get()
        if not ended or real_end is None or rec is None or not current():return
        d,(g,raw,frames,preview)=rec
        if clean_transcript(raw)!=text or _digest(real_end[:frames*960],16000)!=d:return
        final_record=rec
        result=final(rec,real_end)
        if asyncio.iscoroutine(result):await result

    # Bind original run's exact code object to this source's dependency
    # names. No global patch, copied planner or alternate threshold.
    original=VoicePipeline.run
    class NativeText(str):
        def split(self,sep=None,maxsplit=-1):
            if sep is not None or maxsplit!=-1:return super().split(sep,maxsplit)
            # Preserve the pre-existing native Han token count; only the
            # original four-word eligibility calls split(). The entire
            # transcript, signed hashes, and original decision never change.
            words=[];rest=[]
            for c in self:
                if unicodedata.name(c,'').startswith(('CJK UNIFIED IDEOGRAPH','CJK COMPATIBILITY IDEOGRAPH')):
                    words.extend(''.join(rest).split());rest=[];words.append(c)
                else:rest.append(c)
            return words+''.join(rest).split()
    def native_clean(text):return NativeText(clean_transcript(text))
    namespace=dict(original.__globals__,EnergyVAD=NativeEvents,EarlyTranscriber=ObservedEarly,
                   clean_transcript=native_clean)
    run=types.FunctionType(original.__code__,namespace,original.__name__,original.__defaults__,original.__closure__)
    pipeline=VoicePipeline(SignedSTT(),SignedDecider(),early=early,on_intent=on_intent,on_final=on_final)
    try:
        await run(pipeline,chunks)
        return pipeline,final_record
    finally:
        for t in tasks.values():
            if not t.done():t.cancel()
        if tasks:await asyncio.gather(*tasks.values(),return_exceptions=True)

