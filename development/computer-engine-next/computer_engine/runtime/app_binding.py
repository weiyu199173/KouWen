"""App-side lifecycle only. Existing voice/DSH remain owned by the caller."""
from __future__ import annotations
import asyncio
from .ingress import Ingress, OwnerComputerRoute
from computer_engine.speech.pipeline import SpeechStart, SpeechEnd, Transcript, Cancel

class AppComputerBinding:
    """Use on the App's existing asyncio thread; other callbacks marshal to it.

    launch(on_event) is the parent application's trusted NativeOwnerProcess
    factory, not a renderer-selected executable, credential or URL.
    """
    def __init__(self,launch,normal_submit,normal_stop,on_event):
        self.launch=launch
        self.on_event=on_event
        self.generation=0
        self.phase='normal'
        self.proc=None
        self._opening=None
        self._poll=None
        self.ingress=Ingress(OwnerComputerRoute(self._send),normal_submit,normal_stop,self._stop_process)

    async def _send(self,kind,data):
        if self.phase!='ready' or self.proc is None:
            raise RuntimeError('computer owner not ready')
        return await self.proc.owner.send(kind,data)

    async def enter(self):
        if self.phase!='normal' or self.proc is not None or self._opening is not None:
            return False
        self.generation+=1;g=self.generation
        self.phase='opening';self.ingress.select('computer')
        def observe(e):
            if g!=self.generation:
                # Closing owner's real release receipt remains observable;
                # it cannot restore readiness or affect a successor.
                if self.phase=='closing' and e['type']=='stopped':
                    self.on_event(g,e)
                return
            if self.phase=='normal':return
            if e['type']=='ready':
                if self.phase!='opening':return
                self.phase='ready'
            self.on_event(g,e)
        self._opening=asyncio.current_task()
        try:
            p=await self.launch(observe)
            self.proc=p
            # Stop in progress may have retired this generation while launch
            # was waiting. Never route the next utterance into the late owner.
            self._poll=asyncio.create_task(self._pump(p,g))
            if g!=self.generation:
                await p.close()
                return False
            return True
        except Exception:
            if g==self.generation:
                self.phase='normal';self.ingress.select('normal')
            raise
        finally:
            self._opening=None
            if self.proc is None and self.phase=='closing':self.phase='normal'

    async def _pump(self,p,g):
        try:
            while await p.owner.poll() is not False:pass
        finally:
            # EOF is not release evidence. Reap the actual process before
            # allowing another owner, independently of the ordinary lane.
            await p.wait_exit()
            if self.proc is p:
                self.proc=None
                if g==self.generation:
                    self.generation+=1;self.ingress.computer_epoch+=1
                    self.ingress.select('normal')
                self.phase='normal'

    async def _stop_process(self):
        if self.proc is not None:return await self.proc.close()
        return None

    async def exit(self):
        if self.phase in ('normal','closing'):return None
        self.generation+=1;self.phase='closing'
        # Ingress exit purges only computer utterances. Native process Stop
        # is separate from task Cancel and microphone capture.
        try:
            return await self.ingress.exit_computer()
        except RuntimeError:
            # In opening/closing phase the speech abort is not deliverable.
            # Ingress's finally already called the actual process close.
            return None
        finally:
            if self.proc is None and self._opening is None:self.phase='normal'

    def capture_route(self):
        """Capture at actual local onset, retain across a delayed ASR final."""
        return self.ingress.mode,self.ingress.computer_epoch if self.phase=='ready' or self.ingress.mode=='normal' else -1

    async def speech(self,event,route):
        lane,epoch=route
        if lane=='computer' and (self.phase!='ready' or epoch!=self.ingress.computer_epoch):
            return False
        if isinstance(event,SpeechStart):await self.ingress.speech_start(event,route=lane,computer_epoch=epoch)
        elif isinstance(event,SpeechEnd):await self.ingress.speech_end(event)
        elif isinstance(event,Transcript):await self.ingress.transcript(event)
        elif isinstance(event,Cancel):await self.ingress.cancel(event,route=lane if event.scope=='task' else None)
        else:return False
        return True

    async def text(self,text,*,generation=None,route=None):
        if generation is not None and (generation!=self.generation or self.phase!='ready'):return False
        if route is not None and route!=self.capture_route():return False
        if self.ingress.mode=='computer' and self.phase!='ready':return False
        await self.ingress.submit_text(text);return True

    async def task_stop(self,event,route):
        return await self.speech(event,route)
