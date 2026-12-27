"""Explicit normal/computer inlet using the existing authenticated owner sender.

The original DSH lane remains independent; no additional socket or task archive.
"""
from __future__ import annotations
from collections import OrderedDict, deque
from typing import Literal
from types import SimpleNamespace

Mode = Literal["normal", "computer"]

class OwnerComputerRoute:
    def __init__(self, send):
        self.send = send
    async def speech_start(self, e):
        return await self.send("kouwen.speech.start", {"id":e.id})
    async def speech_end(self, e):
        return await self.send("kouwen.speech.end", {"id":e.id})
    async def transcript(self, e, correction_of=None):
        data={"id":e.id,"revision":e.revision,"text":e.text,"final":e.final}
        if correction_of is not None:data["correction_of"]=correction_of
        return await self.send("kouwen.speech.transcript",data)
    async def cancel(self,e):
        return await self.send("kouwen.speech.cancel",{"id":e.id,"scope":e.scope})
    async def submit_text(self,text):
        return await self.send("input.text.append",{"text":text,"spoken":False})

class Ingress:
    def __init__(self, computer:OwnerComputerRoute, normal_submit, normal_stop, computer_stop_all):
        self.computer=computer
        self.normal_submit=normal_submit
        self.normal_stop=normal_stop
        self.computer_stop_all=computer_stop_all
        self.mode:Mode="normal"
        self.computer_epoch=0
        self._utterances:OrderedDict[str,tuple[Mode,int]]=OrderedDict()
        self._closed=deque(maxlen=64)
    def select(self,mode:Mode):
        if mode not in ("normal","computer"):raise ValueError("unknown mode")
        self.mode=mode
    async def speech_start(self,event,*,route=None,computer_epoch=None):
        if event.id in self._utterances or event.id in self._closed:return None
        lane=self.mode if route is None else route
        if lane not in ("normal","computer"):raise ValueError("unknown mode")
        if lane=="computer" and computer_epoch is not None and computer_epoch!=self.computer_epoch:
            self._closed.append(event.id);return None
        self._utterances[event.id]=(lane,-1)
        while len(self._utterances)>16:
            expired,_=self._utterances.popitem(last=False);self._closed.append(expired)
        if lane=="computer":return await self.computer.speech_start(event)
    async def speech_end(self,event):
        entry=self._utterances.get(event.id)
        if entry and entry[0]=="computer":return await self.computer.speech_end(event)
    async def transcript(self,event,*,correction_of=None):
        entry=self._utterances.get(event.id)
        if entry is None:return None
        route,latest=entry
        if event.revision<latest or (event.revision==latest and not event.final):return None
        if event.final:
            self._utterances.pop(event.id)
            self._closed.append(event.id)
        else:self._utterances[event.id]=(route,event.revision)
        if route=="computer":return await self.computer.transcript(event,correction_of=correction_of if event.final else None)
        if not event.final:return None
        return await self.normal_submit(event.text,event.id,correction_of)
    async def submit_text(self,text):
        if self.mode=="computer":return await self.computer.submit_text(text)
        return await self.normal_submit(text,None,None)
    async def cancel(self,event,*,route:Mode|None=None):
        if event.scope=="speech":
            if event.id is None:
                pending=list(self._utterances.items());self._closed.extend(self._utterances);self._utterances.clear()
                if any(m=="computer" for _,(m,_) in pending):return await self.computer.cancel(event)
                return None
            entry=self._utterances.pop(event.id,None)
            self._closed.append(event.id)
            if entry and entry[0]=="computer":return await self.computer.cancel(event)
            return None
        if event.scope=="playback":return None
        if event.scope!="task":raise ValueError("unknown cancellation scope")
        if event.id is not None and route is None:raise ValueError("task target must carry its original lane")
        lane=self.mode if route is None else route
        if lane=="computer":return await self.computer.cancel(event)
        if lane=="normal":return await self.normal_stop(event.id)
        raise ValueError("unknown task lane")
    async def exit_computer(self):
        self.computer_epoch+=1
        self.mode="normal"
        for uid,(lane,revision) in list(self._utterances.items()):
            if lane=="computer":
                self._utterances.pop(uid);self._closed.append(uid)
        try:await self.computer.cancel(SimpleNamespace(id=None,scope="speech"))
        finally:result=await self.computer_stop_all()
        return result
