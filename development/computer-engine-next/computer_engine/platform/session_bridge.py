from __future__ import annotations
from threading import RLock
from typing import Protocol
from .apps import App, View, Window
from .ink_projection import FrameMapping, Overlay, show
class LocalWindowBackend(Protocol):
    def view(self,app:App)->View: ...
    def request_activation(self,app:App,window:Window)->bool: ...
class WindowSource:
    def __init__(self,existing_native):self._native=existing_native
    def observe(self,app):return self._native.view(app) if self._native else View((),None,False)
    def activate(self,app,window):return bool(self._native and self._native.request_activation(app,window))
class NativeInkReceiver:
    def __init__(self,overlay):
        self._overlay=overlay;self._lock=RLock();self._generation=None;self._frame=None
    def begin(self,generation):
        with self._lock:
            self._overlay.clear();self._generation=generation;self._frame=None
    def frame(self,mapping):
        with self._lock:
            if mapping.generation!=self._generation:return False
            if self._frame is not None and mapping.seq<=self._frame.seq:return False
            self._frame=mapping;return True
    def ink(self,generation,payload):
        with self._lock:
            if generation!=self._generation or self._frame is None:return False
            f=self._frame
            if not isinstance(payload,dict):return False
            seq=payload.get('frame_seq',payload.get('seq',f.seq))
            if type(seq) is not int or seq!=f.seq:return False
            return show(payload,f,self._overlay,generation=generation,seq=seq)
    def draw_line(self,generation,command,render):
        """Native computer.commands; renderer supplies actual display receipt."""
        with self._lock:
            if generation!=self._generation or self._frame is None or not isinstance(command,dict):return False
            seq=command.get('frame_seq',command.get('seq'))
            if type(seq) is not int or seq!=self._frame.seq:return False
            line=command.get('line')
            if not isinstance(line,str) or not line.strip():return False
            return render(line,self._frame) is True
    def stop(self,generation):
        with self._lock:
            if self._generation is None or generation!=self._generation:return False
            self._generation=self._frame=None;return self._overlay.clear()
