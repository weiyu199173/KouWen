"""Native application's presentation hooks for the actual upstream Client.

No planner, screen capture, keyboard/input injection, extra consent or task
store. The Rust Client owns parser, capture, original confirmation requests,
actual command results and physical Stop. Gio is the original Linux app-open
hook; optional ink is local noninteractive presentation only.
"""
from __future__ import annotations
import json
import math
import re
import secrets
import threading

from .registered_app import RegisteredDesktopApps
from .freefall_draw_adapter import GnomeFreefallDrawing,_PortalDrawingChannel
from .freefall_native import NativeUnavailable


def _yes(fn):
    try:return callable(fn) and fn() is True
    except Exception:return False


def registered_open_available():
    # Metadata-only check; never enumerate or launch an application here.
    try:
        from desktop.native.linux_window_portal_contract import _gi
        Gio,_=_gi()
        return callable(Gio.DesktopAppInfo.new) and callable(Gio.AppInfo.get_all)
    except Exception:return False


def _display(displays):
    # Original actual single selected Portal monitor, not raw model dimensions.
    if type(displays) is not list or len(displays)!=1:return None
    d=displays[0]
    if type(d) is not dict or not {'id','origin','width_pt','height_pt','scale'}<=set(d):return None
    if type(d['id']) is not int or d['id']<=0 or type(d['origin']) is not list or len(d['origin'])!=2:return None
    a=(*d['origin'],d['width_pt'],d['height_pt'])
    if any(type(x) not in (int,float) or not math.isfinite(x) or int(x)!=x for x in a):return None
    if min(a[2:])<=0:return None
    return d['id'],tuple(map(int,a))


class _OriginalInkChannel(_PortalDrawingChannel):
    """Reuse the verified v8 Shell render-only protocol, bound to the actual
    original native actor lifetime rather than a fabricated Portal policy.
    """
    def __init__(self,current):
        from .root_visual import _native_environment
        from .gnome_scoped import _ProcessPin
        from desktop.native.linux_window_portal_contract import _gi
        env=_native_environment()
        if env is None or not _yes(current):raise NativeUnavailable('drawing session unavailable')
        self.current=current;self._lock=threading.RLock();self._conn=None;self._pin=None;self._peer=None;self._closed=False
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
        try:return (not self._closed and self._conn is not None and not self._conn.is_closed() and self._pin is not None and self._pin.current() and _yes(self.current))
        except Exception:return False


class OriginalClientPresentation:
    def __init__(self,displays,current,confirm,*,source_serial,owner_confirm,frame_mapping=None):
        if not callable(current) or not callable(confirm) or not callable(owner_confirm):raise ValueError('actual original Client callbacks required')
        self.current,self.confirm,self.owner_confirm=current,confirm,owner_confirm
        self.source_serial=source_serial if type(source_serial) is int and source_serial>0 else None
        self.display=_display(displays);self.frame_mapping=frame_mapping
        self._closed=False;self._lock=threading.RLock();self._open_id=0;self._confirm_ids=set();self._catalog=None
        self._ink_channel=None;self._ink_unavailable=False;self._token=None;self._epoch=None;self._size=None;self._witness=None

    def live(self):return not self._closed and self.source_serial is not None and _yes(self.current)

    def confirm_request(self,event):
        if (type(event) is not dict or set(event)!={'kind','id','summary'} or event['kind']!='confirm_request'
                or type(event['id']) is not str or not event['id'] or type(event['summary']) is not str):return False
        with self._lock:
            if not self.live() or event['id'] in self._confirm_ids:return False
            self._confirm_ids.add(event['id'])
        # Exactly original upstream risk prompt, not another desktop grant.
        return _yes(lambda:self.confirm(event['id'],event['summary'],self.live)) and self.live()

    def open_request(self,event):
        if (type(event) is not dict or set(event)!={'kind','id','name'} or event['kind']!='open_request'
                or type(event['id']) is not int or event['id']<=0 or type(event['name']) is not str):return 'not_sent'
        with self._lock:
            if event['id']<=self._open_id:return 'unknown' # never repeat a possibly sent effect
            self._open_id=event['id']
            if not self.live():return 'not_sent'
            attempted=False
            try:
                if self._catalog is None:self._catalog=RegisteredDesktopApps.from_gio(current=self.live,original_portal=True)
                selected=self._catalog.resolve_original(event['name'])
                if selected is None or not self.live():return 'not_sent'
                # Same real registered resolver as the existing platform hook;
                # no fake NativeFrame, executable, arguments, URI or shell.
                command='open "'+selected+'"'
                app,_=self._catalog._prepare(command)
                if app is None or not self.live():return 'not_sent'
                if not _yes(self.owner_confirm) or not self.live():return 'not_sent'
                attempted=True
                return 'submitted' if app.launch([],None) is True else 'unknown'
            except Exception:return 'unknown' if attempted else 'not_sent'

    def _mapping(self):
        # Original ink positions refer to the actual model JPEG pixel space,
        # not the raw monitor size or DisplayInfo.scale.
        if not self.live() or self.display is None or not callable(self.frame_mapping):return None
        try:m=self.frame_mapping()
        except Exception:return None
        if (type(m) is not dict or not {'display','seq','width','height'}<=set(m) or m['display']!=self.display[0]
                or any(type(m[k]) is not int or m[k]<=0 for k in ('seq','width','height'))
                or m['width']*m['height']>16000000 or not self.live()):return None
        return (self.source_serial,m['display'],m['seq'],m['width'],m['height'])

    def _drop_ink(self):
        ch,self._ink_channel=self._ink_channel,None
        if ch is not None:
            try:
                if self._token is not None and ch.live():ch.call('PortalDrawFinish','(sb)',(self._token,False),'(b)')
            except Exception:pass
            try:ch.close()
            except Exception:pass
        self._token=self._epoch=self._size=self._witness=None

    def _submit(self,shape,args,old,fresh,ttl=None):
        # Reuse the original ink grammar/renderer, requiring the exact real
        # original frame-mapping witness accepted for this event.
        if old is not self._witness or fresh is not old or not self.live():return False
        try:
            size=old[3:5]
            if self._ink_channel is not None and size!=self._size:self._drop_ink();self._witness=old
            if self._ink_channel is None:
                self._ink_channel=_OriginalInkChannel(self.live);self._token=secrets.token_hex(16)
                result=self._ink_channel.call('PortalDrawBegin','(saiau)',(self._token,self.display[1],size),'(bt)')
                if (type(result) is not tuple or len(result)!=2 or result[0] is not True or type(result[1]) is not int or result[1]<=0):raise NativeUnavailable('drawing source unavailable')
                self._epoch=result[1];self._size=size
            data=json.dumps(dict(token=self._token,epoch=self._epoch,source=list(size),shape=shape,args=args,ttl=ttl),ensure_ascii=False,allow_nan=False,separators=(',',':'))
            if len(data)>65536:return False
            return self._ink_channel.call('PortalDrawSubmit','(s)',(data,),'(b)')==(True,) and self.live()
        except Exception:
            self._ink_unavailable=True;self._drop_ink();return False

    def ink_event(self,event):
        # Actor supplies the original session-verified ink.draw event only.
        # Existing original Linux Client does not advertise full drawing;
        # this optional event cannot send an invented command receipt.
        if type(event) is not dict or event.get('type')!='ink.draw' or type(event.get('data')) is not dict:return False
        with self._lock:
            if self._ink_unavailable or not self.live():return False
            m=self._mapping()
            if m is None:return False
            data=event['data']
            # Upstream live resolver uses a top-left w/h circle; the original
            # ink adapter also accepts top-left plus radius. No new grammar.
            if data.get('shape')=='circle' and type(data.get('params')) is dict and 'r' not in data['params']:
                p=data['params'];w=p.get('w');h=p.get('h')
                if type(w) is not int or type(h) is not int or w!=h or w<=0 or w%2:return False
                data={**data,'params':{**p,'r':w//2}}
            self._witness=m
            return GnomeFreefallDrawing.ink(self,data,m)

    def draw_request(self,event):
        # No command request/reply for draw exists in the pinned original
        # Linux actor. Never advertise or acknowledge an unsupported draw.
        return None

    def close(self):
        with self._lock:
            if self._closed:return
            self._drop_ink();self._closed=True;self._catalog=None
