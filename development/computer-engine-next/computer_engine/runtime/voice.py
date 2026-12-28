"""One spoken turn feeds the same owner session. Native warmup, no partial action dispatch."""
from __future__ import annotations
from collections import deque
from dataclasses import dataclass,field
import asyncio,re,inspect

@dataclass(frozen=True,slots=True)
class FinalVoiceIntent:
    utterance_id:str
    revision:int
    text:str=field(repr=False)
    correction_hint:str|None=None  # never task authority

@dataclass(frozen=True,slots=True)
class VoiceOfferReceipt:
    status:str
    intent:FinalVoiceIntent|None=field(default=None,repr=False)
    reason:str=""
class VoiceRuntime:
    def __init__(self,session,*,clean_transcript,is_stop,cut_off_open):
        self.session=session
        self.clean_transcript=clean_transcript
        self.is_stop=is_stop
        self.cut_off_open=cut_off_open
        self._pending={}
        self._final=deque(maxlen=64)
        self._control=asyncio.Lock()
        self._unified_offer=self._unified_source=None
        self._held_final={}
    def install_unified_final(self,offer_final,source_current):
        """Trusted existing Host queue only, no model or new speech source.

        offer_final(intent) must be synchronous and nonblocking: exactly True
        acknowledges actual Host retention, not a submitted model attempt.
        source_current checks the actual utterance/source generation. Never
        route based on correction_hint itself.
        """
        if (not self.session.owner or self._pending or self._unified_offer is not None
                or not callable(offer_final) or not callable(source_current)):
            raise ValueError("idle trusted voice owner required")
        self._unified_offer,self._unified_source=offer_final,source_current
    def _offer(self,intent):
        try:
            if self._unified_source(intent) is not True:
                self._held_final.pop(intent.utterance_id,None)
                self._pending.pop(intent.utterance_id,None)
                self._final.append(intent.utterance_id)
                return VoiceOfferReceipt("source_retired",reason="no late final from retired source")
            accepted=self._unified_offer(intent)
            if inspect.isawaitable(accepted):
                if inspect.iscoroutine(accepted):accepted.close()
                accepted=False # never await a provider/long Host call here
            if accepted is True:
                self._held_final.pop(intent.utterance_id,None)
                self._pending.pop(intent.utterance_id,None)
                self._final.append(intent.utterance_id)
                return VoiceOfferReceipt("accepted",intent)
        except Exception:pass
        # No provider or action until the existing Host acknowledges retention.
        # Keep exact finalized input in this original pending lane for explicit
        # trusted retry; another utterance cannot displace it.
        self._held_final[intent.utterance_id]=intent
        return VoiceOfferReceipt("awaiting_host",intent,"Host queue has not accepted final")
    async def retry_unified_final(self,uid,revision):
        async with self._control:
            intent=self._held_final.get(uid)
            if self._unified_offer is None or intent is None or intent.revision!=revision:
                return VoiceOfferReceipt("not_admitted",reason="exact retained final required")
            return self._offer(intent)
    async def _unified_transcript(self,event,correction_of):
        stop=False
        async with self._control:
            if event.id not in self._pending or event.id in self._final:return None
            last=self._pending[event.id]
            if event.revision<last or (event.revision==last and not event.final):return None
            old=self._held_final.get(event.id)
            if old is not None:
                hint=str(correction_of) if (type(correction_of) in (int,str) and re.fullmatch(r"[1-9][0-9]*",str(correction_of))) else None
                if (not event.final or FinalVoiceIntent(event.id,event.revision,self.clean_transcript(event.text),hint)!=old):
                    return VoiceOfferReceipt("not_admitted",old,"retained finalized utterance changed")
                return self._offer(old)
            self._pending[event.id]=event.revision
            if not event.final:return None
            text=self.clean_transcript(event.text)
            hint=str(correction_of) if (type(correction_of) in (int,str) and re.fullmatch(r"[1-9][0-9]*",str(correction_of))) else None
            intent=FinalVoiceIntent(event.id,event.revision,text,hint)
            if self.is_stop(event.text):
                # An actual current-source voice Stop is local and fast.
                # A late retired microphone final must not stop a new task.
                try:current=self._unified_source(intent) is True
                except Exception:current=False
                self._pending.pop(event.id,None);self._final.append(event.id)
                if not current:return VoiceOfferReceipt("source_retired",reason="retired voice Stop")
                stop=True
            elif not text:
                self._pending.pop(event.id,None);self._final.append(event.id)
                return VoiceOfferReceipt("empty")
            else:
                # ASR correction_of is only a hint for the Host. Do not stop
                # an actual task just because a model/voice field named it.
                return self._offer(intent)
        # Local explicit Stop never waits for the Host, provider or microphone.
        if stop:return await self._stop_task(None)
    def speech_start(self,event):
        if event.id in self._pending or event.id in self._final:return
        self._pending[event.id]=-1
        if self._unified_offer is None:self.session.start_warming()
    def speech_end(self,event):
        pass # ASR final can arrive after VAD endpoint
    async def transcript(self,event,*,correction_of=None):
        if self._unified_offer is not None:
            return await self._unified_transcript(event,correction_of)
        async with self._control:
            if event.id not in self._pending or event.id in self._final:return None
            last=self._pending[event.id]
            if event.revision<last or (event.revision==last and not event.final):return None
            self._pending[event.id]=event.revision
            if not event.final:return None
            self._pending.pop(event.id)
            self._final.append(event.id)
            if self.is_stop(event.text):return await self._stop_task(None)
            text=self.clean_transcript(event.text)
            if not text:return None
            if self.cut_off_open(text):
                await self.session.emit('error',code='audio',message='What would you like to open?')
                return None
            if await self.session.answers_drive(text,'voice'):return None
            if self.session.guard_tripped():return None
            if correction_of is not None:await self._stop_task(correction_of)
            return await self.session.start(text,user=True)
    async def _stop_task(self,task_id):
        if task_id is None:
            task_id=self.session.current
            if task_id is None:
                from .native_handoff_wire import stop_handoffs
                stop_handoffs(self.session)
                return None
        if isinstance(task_id,str) and re.fullmatch(r'[1-9][0-9]*',task_id): task_id=int(task_id)
        if type(task_id) is not int:raise ValueError('expected original native task id')
        return await self.session.stop_task(task_id)
    async def cancel(self,event):
        if event.scope=='speech':
            if event.id is None:
                self._final.extend(self._pending);self._pending.clear();self._held_final.clear()
            else:
                self._final.append(event.id);self._pending.pop(event.id,None);self._held_final.pop(event.id,None)
            return None
        if event.scope=='playback':return None
        if event.scope!='task':raise ValueError('unknown cancellation scope')
        if self._unified_offer is not None:return await self._stop_task(event.id)
        async with self._control:return await self._stop_task(event.id)
    async def stop_all(self):
        async with self._control:return await self.session.call('stop')
