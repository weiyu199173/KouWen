from __future__ import annotations
from unicodedata import normalize
from typing import Protocol
from .apps import App,View,Window
class WindowSource(Protocol):
    def observe(self,app:App)->View: ...
    def activate(self,app:App,window:Window)->bool: ...
class LinuxApps:
    def __init__(self,windows:WindowSource,*,gio=None):
        if gio is None:
            import gi
            gi.require_version('Gio','2.0')
            from gi.repository import Gio as gio
        self._gio,self._windows=gio,windows
    @staticmethod
    def _normal(value:str)->str:return ' '.join(normalize('NFKC',value).casefold().split())
    def resolve(self,key:str)->App|None:
        request=self._normal(key)
        if not request:return None
        visible=[i for i in self._gio.AppInfo.get_all() if i.get_id() and i.should_show()]
        ids={i.get_id() for i in visible if self._normal(i.get_id())==request}
        if not ids:
            ids={i.get_id() for i in visible if request in {self._normal(i.get_name() or ''),self._normal(i.get_display_name() or '')}}
        if len(ids)!=1:return None
        canonical=next(iter(ids));return App(canonical,canonical)
    def observe(self,app:App)->View:return self._windows.observe(app)
    def activate(self,app:App,window:Window)->bool:return self._windows.activate(app,window)
    def launch(self,app:App)->bool:
        info=next((i for i in self._gio.AppInfo.get_all() if i.get_id()==app.identity and i.should_show()),None)
        if info is None:return False
        try:return bool(info.launch([],None))
        except Exception:return False
class UnavailableWindows:
    def observe(self,app:App)->View:return View((),None,False)
    def activate(self,app:App,window:Window)->bool:return False
