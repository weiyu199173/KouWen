"""Actual original Freefall drawing lease on the existing trusted GNOME peer.

No screen capture, keyboard, pointer, new permission, model grammar, or
external service. Only original canonical drawing shapes, protected source
coordinates and actual current Shell peer repaint acknowledgements.
"""
from collections import deque
import json
import re
import secrets
import threading

from .desktop_policy import GnomeDesktopProtection,DesktopPolicySample,_same
from .freefall_native import NativeUnavailable

_ID=re.compile(r'[A-Za-z0-9_-]{1,24}\Z',re.ASCII)

class GnomeFreefallDrawing:
    def __init__(self,policy,current):
        if type(policy) is not GnomeDesktopProtection or not callable(current):
            raise ValueError('actual original GNOME protection owner required')
        self.policy=policy;self.current=current;self.token=secrets.token_hex(16)
        self._lock=threading.RLock();self._closed=False;self._drawn=None
        self._events=deque();self._event_receipt=None;self._signal=None;self._begun=False
        sample=policy.sample()
        if not self.live() or policy._call('GetDrawingVersion','()',(),'(u)')!=(1,):
            raise NativeUnavailable('original drawing helper unavailable')
        if policy._call('DesktopDrawBegin','(st)',(self.token,sample.epoch),'(b)')!=(True,):
            raise NativeUnavailable('original drawing layer unavailable')
        self._begun=True
        try:
            Gio=policy._Gio
            self._signal=policy._conn.signal_subscribe(policy._peer,'org.kouwen.ScopedWindow1','DesktopDrawCleared',
                '/org/kouwen/ScopedWindow1',None,Gio.DBusSignalFlags.NONE,self._cleared)
        except Exception:
            # User clear still works in Shell; without its exact signal there
            # is no claim of full original drawing event feedback.
            self.close();raise
    @classmethod
    def open(cls,policy,current):
        try:return cls(policy,current)
        except Exception:return None # Old v6 can still operate without drawing.
    def live(self):
        try:return not self._closed and self.current() is True and self.policy.withdrawn() is False
        except Exception:return False
    def available(self):return self._begun and self.live()
    def _cleared(self,_conn,sender,_path,_iface,_signal,params,*_):
        if sender!=self.policy._peer or self._closed:return
        try:token,ids=params.unpack()
        except Exception:return
        if token!=self.token or type(ids) not in (list,tuple) or len(ids)>24 or any(type(x) is not str or not _ID.fullmatch(x) for x in ids):return
        with self._lock:
            self._events.append(dict(kind='cleared',ids=list(dict.fromkeys(ids)),by='user'))
    def feature_current(self,event,metadata):
        with self._lock:
            if not self.available():return False
            if event=='capability':return metadata=='draw'
            if event=='draw.command':return type(metadata) is str and self._drawn==metadata
            if event=='draw.event':
                return type(metadata) is dict and self._event_receipt==metadata
            return False
    def event(self):
        with self._lock:
            self._event_receipt=self._events.popleft() if self._events else None
            return self._event_receipt
    def event_sent(self):
        with self._lock:self._event_receipt=None
    def drawn_sent(self):
        with self._lock:self._drawn=None
    def _submit(self,shape,args,old,fresh,ttl=None):
        with self._lock:
            if (not self.available() or type(old.policy) is not DesktopPolicySample or type(fresh.policy) is not DesktopPolicySample
                    or old.geometry!=fresh.geometry or old.serial!=fresh.serial
                    or (old.width,old.height)!=(fresh.width,fresh.height)
                    or shape not in ('clear','erase') and not _same(old.policy,fresh.policy)):
                return False
            p=dict(token=self.token,epoch=fresh.policy.epoch,source=[old.width,old.height],shape=shape,args=args,ttl=ttl)
            # Canonical args from original a85 parser. Shell independently
            # checks geometry/masks and actually paints before true is returned.
            try:
                data=json.dumps(p,separators=(',',':'),ensure_ascii=False,allow_nan=False)
                if len(data)>65536:return False
                ok=self.policy._call('DesktopDrawSubmit','(s)',(data,),'(b)')==(True,)
                return ok and self.available()
            except Exception:return False
    def command(self,cmd_id,parsed,old,fresh):
        from freefall.commands import Command
        from freefall.draw import DRAW_VERBS
        if type(parsed) is not Command or parsed.verb not in DRAW_VERBS|{'point_at'} or not isinstance(cmd_id,str):return False
        shape,args=parsed.verb,parsed.args
        if shape=='point_at':
            # Original coordinate point marker: small ring and optional label.
            shape='circle';args=dict(x=args.get('x'),y=args.get('y'),r=max(1,round(14*old.width/old.geometry[2])))
            if parsed.args.get('label'):args['label']=parsed.args['label']
        if not self._submit(shape,args,old,fresh):return False
        with self._lock:self._drawn=cmd_id
        return True
    def ink(self,event,fresh):
        # Legacy original v1 ink.draw (e.g. inspect). This is a visual event,
        # not a new input command or a fabricated overlay receipt.
        if type(event) is not dict or set(event)-{'shape','params','color','ttl_ms'} or type(event.get('params')) is not dict:return False
        shape=event.get('shape');p=event['params'];a={}
        if shape=='clear':shape='clear'
        elif shape=='rect':
            shape='box';a={k:p.get(k) for k in ('x','y','w','h')}
        elif shape=='circle':
            # Original Mac legacy InkDraw uses a top-left rect with diameter.
            r=p.get('r');x,y=p.get('x'),p.get('y')
            if any(type(v) is not int for v in (r,x,y)):return False
            a=dict(x=x+r,y=y+r,r=r)
        elif shape in ('arrow','line'):
            if all(k in p for k in ('x1','y1','x2','y2')):a={k:p[k] for k in ('x1','y1','x2','y2')}
            else:
                x,y,w,h=(p.get(k) for k in ('x','y','w','h'))
                if any(type(v) is not int for v in (x,y,w,h)):return False
                a=dict(x1=x,y1=y,x2=x+w,y2=y+h)
        elif shape=='text':a={k:p.get(k) for k in ('x','y','text')}
        else:return False
        if shape!='clear' and type(event.get('color')) is str:a['color']=event['color']
        ttl=event.get('ttl_ms',1200)
        if type(ttl) is not int or ttl<0:return False
        return self._submit(shape,a,fresh,fresh,ttl)
    def close(self,*,keep=False):
        with self._lock:
            if self._closed:return
            self._closed=True;self._drawn=None;self._events.clear();self._event_receipt=None
            try:
                if self._begun:self.policy._call('DesktopDrawFinish','(sb)',(self.token,keep is True),'(b)')
            except Exception:pass # Shell peer retirement also clears all marks.
            finally:
                if self._signal is not None:
                    try:self.policy._conn.signal_unsubscribe(self._signal)
                    except Exception:pass
                    self._signal=None
