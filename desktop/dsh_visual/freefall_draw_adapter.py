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


class _PortalDrawingChannel:
    """A private unique presentation connection owned by the actual Portal
    policy lifetime. No existing GNOME desktop-policy request is made. The
    Shell independently checks our actual D-Bus/app-scope credentials.
    """
    def __init__(self,policy):
        from .original_portal_policy import OriginalPortalPolicy
        from .root_visual import _native_environment
        from .gnome_scoped import _ProcessPin
        from desktop.native.linux_window_portal_contract import _gi
        if type(policy) is not OriginalPortalPolicy or not policy._grant_current():raise NativeUnavailable('drawing owner unavailable')
        env=_native_environment()
        if env is None:raise NativeUnavailable('drawing session unavailable')
        self.policy=policy;self._lock=threading.RLock();self._conn=None;self._pin=None;self._peer=None;self._closed=False
        self._Gio,self._GLib=_gi();Gio=self._Gio
        try:
            cancel=Gio.Cancellable.new();timer=threading.Timer(.3,cancel.cancel);timer.daemon=True;timer.start()
            try:self._conn=Gio.DBusConnection.new_for_address_sync(env[0],Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT|Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION,None,cancel)
            finally:timer.cancel()
            self._conn.set_exit_on_close(False)
            self._peer=self._name('org.kouwen.ScopedWindow1')
            if not re.fullmatch(r':[0-9]+\.[0-9]+',self._peer) or self._name('org.gnome.Shell')!=self._peer:raise NativeUnavailable('drawing Shell owner unknown')
            self._pin=_ProcessPin(self._bus('GetConnectionUnixProcessID','(s)',(self._peer,),'(u)')[0],shell=True)
            if self.call('GetPortalDrawingVersion','()',(),'(u)')!=(1,):raise NativeUnavailable('portal drawing helper unavailable')
        except Exception:self.close();raise
    def live(self):
        try:return (not self._closed and self._conn is not None and not self._conn.is_closed()
                    and self._pin is not None and self._pin.current() and self.policy._grant_current())
        except Exception:return False
    def _bus(self,method,sig,args,out):
        Gio,GLib=self._Gio,self._GLib
        return self._conn.call_sync('org.freedesktop.DBus','/org/freedesktop/DBus','org.freedesktop.DBus',method,
            GLib.Variant(sig,args),GLib.VariantType(out),Gio.DBusCallFlags.NONE,200,None).unpack()
    def _name(self,name):return self._bus('GetNameOwner','(s)',(name,),'(s)')[0]
    def call(self,method,sig,args,out):
        if method not in ('GetPortalDrawingVersion','PortalDrawBegin','PortalDrawSubmit','PortalDrawFinish'):raise NativeUnavailable('non-presentation call refused')
        with self._lock:
            if not self.live() or self._name('org.kouwen.ScopedWindow1')!=self._peer or self._name('org.gnome.Shell')!=self._peer:raise NativeUnavailable('drawing Shell owner changed')
            Gio,GLib=self._Gio,self._GLib
            result=self._conn.call_sync(self._peer,'/org/kouwen/ScopedWindow1','org.kouwen.ScopedWindow1',method,
                GLib.Variant(sig,args),GLib.VariantType(out),Gio.DBusCallFlags.NONE,1800 if method=='PortalDrawSubmit' else 700 if method=='PortalDrawBegin' else 300,None).unpack()
            if not self.live():raise NativeUnavailable('drawing owner changed')
            return result
    def close(self):
        with self._lock:
            if self._closed:return
            self._closed=True
            conn,self._conn=self._conn,None
            pin,self._pin=self._pin,None
            # Losing this actual unique bus peer clears all attached and kept
            # marks in Shell, even after the native task has finished.
            if conn is not None:
                try:conn.close_sync(None)
                except Exception:pass
            if pin is not None:
                try:pin.close()
                except OSError:pass


class PortalFreefallDrawing(GnomeFreefallDrawing):
    """Same original draw/ink grammar, on a render-only app-owned Shell layer.

    The original Portal observation is the only geometry witness accessible
    here. Ordinary keyboard/pointer operations never depend on this optional
    presentation capability, and no additional permission dialog is issued.
    """
    def __init__(self,policy,post,current):
        from .original_portal_policy import OriginalPortalPolicy,PortalObservation
        if (type(policy) is not OriginalPortalPolicy or type(post) is not PortalObservation or post._policy is not policy
                or not callable(current) or current() is not True or not post.current()):raise NativeUnavailable('actual portal drawing witness required')
        self.policy=policy;self.current=current;self.token=secrets.token_hex(16)
        self._lock=threading.RLock();self._closed=False;self._drawn=None;self._events=deque();self._event_receipt=None;self._signal=None;self._begun=False
        self._source=(post.serial,post.monitor,post.width,post.height);self._epoch=None
        if any(type(x) not in (int,float) or int(x)!=x for x in post.monitor):raise NativeUnavailable('drawing monitor unavailable')
        channel=getattr(policy,'_portal_draw_channel',None)
        if channel is None or type(channel) is _PortalDrawingChannel and channel._closed:
            channel=_PortalDrawingChannel(policy);policy._portal_draw_channel=channel
        if type(channel) is not _PortalDrawingChannel or not channel.live():raise NativeUnavailable('portal drawing unavailable')
        self.channel=channel
        try:
            begun=channel.call('PortalDrawBegin','(saiau)',(self.token,tuple(map(int,post.monitor)),(post.width,post.height)),'(bt)')
            if type(begun) is not tuple or len(begun)!=2 or begun[0] is not True or type(begun[1]) is not int or begun[1]<=0:raise NativeUnavailable('portal drawing unavailable')
            self._epoch=begun[1];self._begun=True
            if not self.live() or not post.current():raise NativeUnavailable('portal drawing owner changed')
            self._signal=channel._conn.signal_subscribe(channel._peer,'org.kouwen.ScopedWindow1','DesktopDrawCleared',
                '/org/kouwen/ScopedWindow1',None,channel._Gio.DBusSignalFlags.NONE,self._cleared)
        except Exception:
            self.close();channel.close();raise
    @classmethod
    def open(cls,policy,post,current):
        try:return cls(policy,post,current)
        except Exception:return None
    @staticmethod
    def close_permission(policy):
        channel=getattr(policy,'_portal_draw_channel',None)
        if type(channel) is _PortalDrawingChannel:
            try:channel.close()
            except Exception:pass  # Presentation cleanup is not native input release.
    def live(self):
        try:return not self._closed and self.current() is True and self.channel.live()
        except Exception:return False
    def _cleared(self,_conn,sender,_path,_iface,_signal,params,*_):
        if sender!=self.channel._peer or self._closed:return
        try:token,ids=params.unpack()
        except Exception:return
        if token!=self.token or type(ids) not in (list,tuple) or len(ids)>24 or any(type(x) is not str or not _ID.fullmatch(x) for x in ids):return
        with self._lock:self._events.append(dict(kind='cleared',ids=list(dict.fromkeys(ids)),by='user'))
    def _submit(self,shape,args,old,fresh,ttl=None):
        from .original_portal_policy import PortalObservation
        with self._lock:
            def matches(w):
                return (type(w.policy) is PortalObservation and w.policy._policy is self.policy and w.policy.current()
                    and (w.serial,w.geometry,w.width,w.height)==self._source
                    and (w.serial,w.geometry,w.width,w.height,w.ordinal,w.pts_ns)==
                    (w.policy.serial,w.policy.monitor,w.policy.width,w.policy.height,w.policy.ordinal,w.policy.pts_ns))
            if not self.available() or not matches(old) or not matches(fresh) or old.ordinal>fresh.ordinal or old.pts_ns>fresh.pts_ns:return False
            p=dict(token=self.token,epoch=self._epoch,source=[old.width,old.height],shape=shape,args=args,ttl=ttl)
            try:
                data=json.dumps(p,separators=(',',':'),ensure_ascii=False,allow_nan=False)
                if len(data)>65536:return False
                return self.channel.call('PortalDrawSubmit','(s)',(data,),'(b)')==(True,) and self.available() and fresh.policy.current()
            except Exception:
                self.channel.close();return False
    def close(self,*,keep=False):
        with self._lock:
            if self._closed:return
            self._closed=True;self._drawn=None;self._events.clear();self._event_receipt=None
            try:
                if self._begun:self.channel.call('PortalDrawFinish','(sb)',(self.token,keep is True),'(b)')
            except Exception:self.channel.close() # Remove any possibly retained marks.
            finally:
                if self._signal is not None:
                    try:self.channel._conn.signal_unsubscribe(self._signal)
                    except Exception:pass
                    self._signal=None
