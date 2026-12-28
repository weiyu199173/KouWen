"""Ordered local speech events into the one existing runtime inlet; no task scheduler."""
from __future__ import annotations
import asyncio,logging
from collections import deque
from .ingress import Ingress
from computer_engine.speech.pipeline import SpeechStart,SpeechEnd,Transcript,Cancel,TtsState,SpeechError
class SpeechDelivery:
    def __init__(self,ingress:Ingress,*,playback_stop,publish_state,on_error):
        self.ingress=ingress;self.playback_stop=playback_stop
        self.publish_state=publish_state;self.on_error=on_error
        self._pending=deque();self._wake=asyncio.Event()
        self._drained=asyncio.Event();self._drained.set()
        self._runner=None;self._loop=None;self._closed=False
    def start(self):
        if self._closed:raise RuntimeError('speech delivery is closed')
        if self._runner is None:
            self._loop=asyncio.get_running_loop()
            self._runner=self._loop.create_task(self._run())
    def emit(self,event,*,task_route=None):
        if self._closed:return
        if self._runner is None or asyncio.get_running_loop() is not self._loop:raise RuntimeError('use the active owner event loop')
        route=self.ingress.mode
        if isinstance(event,Cancel) and event.scope=='task' and event.id is not None:
            if task_route not in ('normal','computer'):event=SpeechError(event.id,'task_target_lane_missing',event.t)
            else:route=task_route
        if isinstance(event, Cancel) and event.scope == 'speech':
            # Mute can race with a queued final while an earlier handler awaits.
            # Keep lifecycle events so the inlet can retire each open turn, and
            # leave task Stop and subsequent microphone generations untouched.
            self._pending = deque(
                row for row in self._pending
                if not (isinstance(row[0], Transcript)
                        and (event.id is None or row[0].id == event.id))
            )
        # Replace only a not-yet-delivered same-turn partial, never a final or stop.
        if isinstance(event,Transcript) and not event.final:
            for idx in range(len(self._pending)-1,-1,-1):
                prev,old_route,old_epoch=self._pending[idx]
                if not isinstance(prev,Transcript) or prev.id!=event.id or prev.final:break
                if prev.revision>=event.revision:return
                self._pending[idx]=(event,old_route,old_epoch);self._wake.set();return
        self._pending.append((event,route,self.ingress.computer_epoch));self._drained.clear();self._wake.set()
    async def _report_error(self,event):
        try:await self.on_error(event)
        except Exception:logging.getLogger(__name__).warning('speech status callback failed')
    async def _run(self):
        while True:
            await self._wake.wait()
            if not self._pending:
                self._wake.clear();self._drained.set()
                if self._closed:return
                continue
            event,route,epoch=self._pending.popleft()
            try:
                if isinstance(event,SpeechStart):await self.ingress.speech_start(event,route=route,computer_epoch=epoch)
                elif isinstance(event,SpeechEnd):await self.ingress.speech_end(event)
                elif isinstance(event,Transcript):await self.ingress.transcript(event)
                elif isinstance(event,Cancel):
                    if event.scope=='playback':await self.playback_stop(event)
                    else:await self.ingress.cancel(event,route=route if event.scope=='task' else None)
                elif isinstance(event,TtsState):await self.publish_state(event)
                elif isinstance(event,SpeechError):
                    if event.id is not None and event.code!='task_target_lane_missing':await self.ingress.cancel(Cancel(event.id,'speech',event.code,event.t))
                    await self._report_error(event)
            except asyncio.CancelledError:raise
            except Exception:
                # Delivery failure is not proof an instruction wasn't received; no replay.
                await self._report_error(SpeechError(getattr(event,'id',None),'speech_delivery_failed',event.t))
    async def drain(self):
        await self._drained.wait()
    async def close(self,*,disconnect=False):
        if self._closed:return
        self._closed=True;self._wake.set()
        if self._runner is not None:
            if disconnect:
                self._pending.clear();self._runner.cancel()
                await asyncio.gather(self._runner,return_exceptions=True)
                self._drained.set()
            else:await self._runner
            self._runner=None
