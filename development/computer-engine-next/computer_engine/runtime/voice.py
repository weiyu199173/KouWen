"""One spoken turn feeds the same owner session. Native warmup, no partial action dispatch."""
from __future__ import annotations
from collections import deque
import asyncio,re
class VoiceRuntime:
    def __init__(self,session,*,clean_transcript,is_stop,cut_off_open):
        self.session=session
        self.clean_transcript=clean_transcript
        self.is_stop=is_stop
        self.cut_off_open=cut_off_open
        self._pending={}
        self._final=deque(maxlen=64)
        self._control=asyncio.Lock()
    def speech_start(self,event):
        if event.id in self._pending or event.id in self._final:return
        self._pending[event.id]=-1
        self.session.start_warming()
    def speech_end(self,event):
        pass # ASR final can arrive after VAD endpoint
    async def transcript(self,event,*,correction_of=None):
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
            if task_id is None:return None
        if isinstance(task_id,str) and re.fullmatch(r'[1-9][0-9]*',task_id): task_id=int(task_id)
        if type(task_id) is not int:raise ValueError('expected original native task id')
        return await self.session.stop_task(task_id)
    async def cancel(self,event):
        if event.scope=='speech':
            if event.id is None:
                self._final.extend(self._pending);self._pending.clear()
            else:
                self._final.append(event.id);self._pending.pop(event.id,None)
            return None
        if event.scope=='playback':return None
        if event.scope!='task':raise ValueError('unknown cancellation scope')
        async with self._control:return await self._stop_task(event.id)
    async def stop_all(self):
        async with self._control:return await self.session.call('stop')
