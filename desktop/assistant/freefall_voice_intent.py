"""Original Freefall VoicePipeline partial intent semantics for native speech.

The callback uses the same actual original structured decision provider,
not keywords or a replacement classifier. It may publish only after that
provider's explicit authenticated decision and the original threshold. This
helper itself cannot grant physical input, create a Root task or sign speech.
"""
from __future__ import annotations
from dataclasses import dataclass,field
import asyncio,hashlib,time,unicodedata
from freefall.audio.utterance import clean_transcript
from freefall.audio.voice import VoicePipeline,VoiceEvent

def original_intent_units(text):
    """Keep original word threshold, with Han characters as native units.

    Counting only; the user's exact raw/cleaned text is never rewritten or
    separated by inserted spaces. The original decider judges completeness.
    """
    units=0;rest=[]
    for c in text:
        # Unicode names cover unified/compatibility ideographs without
        # inferring language from the OS or modifying actual content.
        if unicodedata.name(c,'').startswith(('CJK UNIFIED IDEOGRAPH','CJK COMPATIBILITY IDEOGRAPH')):
            units+=1;rest.append(' ')
        else:rest.append(c)
    return units+len(''.join(rest).split())

@dataclass(frozen=True,slots=True,repr=False)
class OriginalIntentProof:
    grant:dict=field(repr=False)
    raw:str=field(repr=False)
    cleaned:str=field(repr=False)
    sent_hash:str
    decision:object=field(repr=False)

class OriginalVoiceIntent:
    """One original VoicePipeline partial on_intent per current utterance.

    Scheduling and min_words/act_threshold are those of the pinned original
    VoicePipeline. Native current/explicit source grant and exact signed
    partial result are stronger ownership restrictions at the boundary.
    """
    def __init__(self,stt,*,current,lookup,decide,admit,stop):
        self.pipeline=VoicePipeline(stt,decider=None,early=True)
        self.pipeline._fired=False;self.pipeline.on_intent=self._emit
        self.current=current;self.lookup=lookup;self.decide=decide;self.admit=admit;self.stop=stop
        self.started=self.last_partial=time.monotonic()
        self.pending=None;self.partial=None;self.latest=None;self._seen=set()
        self.accepted=None;self._candidate=None

    async def _emit(self,text):
        proof=self._candidate
        if proof is not None and proof.cleaned==text and self.current() and self.accepted is None:
            # A trusted original Host decides actual admission. Do not
            # pretend an emitted on_intent is an accepted task.
            result=self.admit(proof)
            if asyncio.iscoroutine(result):result=await result
            if result is not None and result is not False:self.accepted=result

    def after(self,pcm,rate,digest,raw):
        if not self.current() or self.pipeline._fired or digest in self._seen:return
        cleaned=clean_transcript(raw)
        if not cleaned:return
        self.latest=(digest,raw,cleaned)
        self.pipeline.events.append(VoiceEvent('partial',cleaned,time.monotonic()-self.started))
        if original_intent_units(cleaned)<self.pipeline.min_words_for_intent:return
        self._kick()

    def _kick(self):
        if not self.current() or self.pipeline._fired or self.latest is None or self.pending is not None and not self.pending.done():return
        d,raw,cleaned=self.latest
        if d in self._seen or original_intent_units(cleaned)<self.pipeline.min_words_for_intent:return
        self._seen.add(d)
        self.pending=asyncio.create_task(self._judge(d,raw,cleaned))
        task=self.pending
        def after(t):
            # No unhandled errors or hidden failure from a provider.
            try:t.exception()
            except asyncio.CancelledError:pass
            if self.pending is task:self.pending=None
            self._kick()
        task.add_done_callback(after)

    async def _judge(self,digest,raw,cleaned):
        def current():return self.current() and self.latest is not None and self.latest[0]==digest and not self.pipeline._fired
        rec=self.lookup(digest)
        if not current() or rec is None:return
        g,text,_,early=rec
        if not early or text!=raw or g.get('audioHash')!=digest:return
        # This callback returns the *actual original* probability and opaque
        # signed decision proof, never a guessed approval by this actor.
        verdict=self.decide(g,raw,cleaned,current)
        if asyncio.iscoroutine(verdict):verdict=await verdict
        from .freefall_speech_intent import OriginalSpeechIntentDecision
        if (not current() or type(verdict) is not OriginalSpeechIntentDecision
                or verdict.raw_text_hash!=hashlib.sha256(raw.encode()).hexdigest()
                or verdict.cleaned_text_hash!=hashlib.sha256(cleaned.encode()).hexdigest()
                or verdict.audio_hash!=digest or verdict.epoch!=g.get('epoch')
                or verdict.ordinal!=g.get('ordinal')):return
        p=verdict.probability
        if type(p) not in (float,int) or not self.pipeline.act_threshold<=p<=1.0:return
        self._candidate=OriginalIntentProof(g,raw,cleaned,digest,verdict)
        await self.pipeline._emit(self.pipeline.on_intent,cleaned)
        if self.accepted is not None:
            self.pipeline._fired=True
            if getattr(self.accepted,'admission',None)=='accepted':
                self.pipeline.events.append(VoiceEvent('intent',cleaned,time.monotonic()-self.started,p))
        self._candidate=None

    def feed(self,utterance):
        now=time.monotonic()
        # The pinned original partial cadence; a pending original pause
        # transcription is already a partial candidate and never bought twice.
        if (not self.current() or self.pipeline._fired or self.partial is not None and not self.partial.done()
            or now-self.last_partial<self.pipeline.partial_every_s
            or utterance._early is not None and utterance._early._valid):return
        self.last_partial=now
        self.partial=asyncio.create_task(utterance.preview())
        def retrieved(task):
            try:task.exception()
            except asyncio.CancelledError:pass
        self.partial.add_done_callback(retrieved)

    async def finish(self):
        # Native hard seal/Stop prevents any late unpublished on_intent.
        # Cancel only provisional decision/partial, never revoke an already
        # locally accepted Root task; the final must reconcile that same task.
        pending=tuple(t for t in (self.partial,self.pending) if t is not None and not t.done())
        for t in pending:t.cancel()
        if pending:await asyncio.gather(*pending,return_exceptions=True)
        return self.accepted
