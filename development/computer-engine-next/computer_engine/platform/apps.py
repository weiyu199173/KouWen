from __future__ import annotations
from dataclasses import dataclass
from enum import Enum
from typing import Protocol
import time
@dataclass(frozen=True)
class App:
    key: str
    identity: str
@dataclass(frozen=True)
class Window:
    token: str
    title: str = ''
@dataclass(frozen=True)
class View:
    windows: tuple[Window,...]
    active: str | None
    complete: bool
class Status(str,Enum):
    ACTIVE='active'
    LAUNCHED='launched_observed'
    UNKNOWN='unobserved'
    REFUSED='refused'
    UNAVAILABLE='unavailable'
@dataclass(frozen=True)
class Result:
    status: Status
    detail: str
    window: str | None=None
    @property
    def verified(self):return self.status in (Status.ACTIVE,Status.LAUNCHED)
class NativeApps(Protocol):
    def resolve(self,key:str)->App|None: ...
    def observe(self,app:App)->View: ...
    def activate(self,app:App,window:Window)->bool: ...
    def launch(self,app:App)->bool: ...
def open_app(native:NativeApps,key:str,*,timeout:float=4,clock=time.monotonic,sleep=time.sleep)->Result:
    app=native.resolve(key)
    if app is None:return Result(Status.UNAVAILABLE,'no registered application')
    before=native.observe(app)
    active=next((w for w in before.windows if w.token==before.active),None)
    if active is not None:return Result(Status.ACTIVE,'already foreground',active.token)
    target=None;launched=False
    if before.windows:
        target=before.windows[0]
        if not native.activate(app,target):return Result(Status.REFUSED,'window activation refused',target.token)
    else:
        if not native.launch(app):return Result(Status.REFUSED,'registered launch refused')
        launched=True
    deadline=clock()+max(0,timeout)
    while True:
        state=native.observe(app)
        match=next((w for w in state.windows if w.token==state.active and (target is None or w.token==target.token)),None)
        if match:return Result(Status.LAUNCHED if launched else Status.ACTIVE,'foreground window observed',match.token)
        remaining=deadline-clock()
        if remaining<=0:return Result(Status.UNKNOWN,'request submitted; foreground not observed',target.token if target else None)
        sleep(min(.1,remaining))
