"""Explicit one-shot pointer-only RemoteDesktop for an owned QA window.

A desktop-seat grant, NOT an atomic window-addressed input API. No motion,
keyboard, ScreenCast, clipboard, restore, libei fallback, arbitrary button,
automatic retry or default caller. The OS dialog is mandatory. Physical
dispatch is allowed only through the original QA ForegroundScreen effect
gate's final mark callback, after the selected fixture's actual point check.
"""
import time
from .linux_window_portal_contract import WindowPortalContract, ProtocolRejected, _PATH, _PORTAL, _field, _type, _gi
from .linux_window_portal_transport import _REQUEST, _SESSION, _DBUS, _DBUS_PATH

_RD=_PORTAL+".RemoteDesktop"
_PROPERTIES="org.freedesktop.DBus.Properties"
_POINTER=2
_LEFT=0x110


class PointerContract(WindowPortalContract):
    """The existing request/session matcher, separate explicit device-only shape."""
    @staticmethod
    def _valid_parent(parent):
        # Official portal docs allow empty string for standalone dialogs.
        return type(parent) is str and parent==""

    def properties(self,sender,result):
        with self._lock:
            def apply():
                self._current()
                if self._phase!="properties" or sender!=self._service or not _type(result,"(a{sv})"):
                    self._reject("wrong_properties_context")
                props=result.get_child_value(0)
                if (_field(props,"version","u").unpack()<2
                        or not _field(props,"AvailableDeviceTypes","u").unpack()&_POINTER):
                    self._reject("pointer_v2_unavailable")
                self._phase="create"
            self._checked(apply)

    def _select_request(self,opts,GLib):
        opts.update(types=GLib.Variant("u",_POINTER),persist_mode=GLib.Variant("u",0))
        return "SelectDevices",GLib.Variant("(oa{sv})",(self._session,opts))

    def _start_fields(self,fields):
        if (_field(fields,"devices","u").unpack()!=_POINTER
                or any(fields.lookup_value(k,None) is not None for k in ("restore_token","streams"))):
            self._reject("unexpected_device_or_stream_grant")
        clipboard=fields.lookup_value("clipboard_enabled",None)
        if clipboard is not None and (not _type(clipboard,"b") or clipboard.unpack() is not False):
            self._reject("unexpected_clipboard_grant")
        persist=fields.lookup_value("persist_mode",None)
        if persist is not None and (not _type(persist,"u") or persist.unpack()!=0):
            self._reject("unexpected_persistence")
        self._phase="pointer_armed"


class OwnedPointerPortal:
    """Bound to the exact existing GnomeScopedWindow private bus and owner thread.

    Open its official device dialog BEFORE the Shell-selection request, so the
    consent popup is not confused with the selected fixture actor.
    """
    def __init__(self,source):
        from desktop.dsh_visual.gnome_scoped import GnomeScopedWindow
        if type(source) is not GnomeScopedWindow or source.requested:
            raise ProtocolRejected("wrong_fixture_source")
        self.source=source
        source._attest()
        _,GLib=_gi()
        self.context=GLib.MainContext.new()
        self.subs=[]
        self.contract=None
        self.peer=None
        self.lost=self.closed_seen=self.attempted=self.closed=False
        self.press_ack=self.release_ack=False
        self.motion_attempted=self.motion_ack=False
        self.close_ack=False

    def _subscribe(self,sender,interface,member,path,arg,callback):
        Gio,_=_gi()
        self.context.push_thread_default()
        try:
            sub=self.source.conn.signal_subscribe(sender,interface,member,path,arg,
                                                Gio.DBusSignalFlags.NONE,callback,None)
            self.subs.append(sub);return sub
        finally:self.context.pop_thread_default()

    def _drain(self):
        for _ in range(64):
            if not self.context.pending():return
            self.context.iteration(False)
        if self.context.pending():raise ProtocolRejected("portal_event_overflow")

    def _changed(self,*args):
        self.lost=True
        if self.contract:self.contract.close()

    def _session_closed(self,_conn,sender,path,_interface,_member,body,*_):
        self.closed_seen=(sender==self.peer and path==self.contract._session and _type(body,"(a{sv})"))
        self.contract.session_closed(sender,path,body)

    def _response(self,_conn,sender,path,_interface,_member,body,*_):
        try:self.contract.response(sender,path,body)
        except ProtocolRejected:pass  # original contract already terminal

    def _origin(self,cleanup=False):
        self.source._on_thread(cleanup)
        self._drain()
        if self.lost or self.source._name(_PORTAL,cleanup)!=self.peer:
            self.lost=True;raise ProtocolRejected("portal_origin_lost")

    def _call(self,interface,method,body,signature,path=_PATH,*,cleanup=False):
        self._origin(cleanup)
        value=self.source._call(self.peer,path,interface,method,body,signature,cleanup=cleanup)
        self._drain()
        if not cleanup and self.lost:raise ProtocolRejected("portal_origin_lost")
        return value

    def prepare(self):
        if self.closed or self.peer is not None:raise ProtocolRejected("pointer_already_used")
        self._subscribe(_DBUS,_DBUS,"NameOwnerChanged",_DBUS_PATH,_PORTAL,self._changed)
        self.peer=self.source._name(_PORTAL)
        self.contract=PointerContract(client=self.source.conn.get_unique_name(),service=self.peer,
                                      parent_window="",deadline=self.source.deadline)
        self._origin()
        self._subscribe(self.peer,_SESSION,"Closed",self.contract._session,None,self._session_closed)
        _,GLib=_gi()
        self.contract.properties(self.peer,self._call(_PROPERTIES,"GetAll",
                                 GLib.Variant("(s)",(_RD,)),"(a{sv})"))
        for _ in range(3):
            self._origin()
            req=self.contract.next_request()
            sub=self._subscribe(self.peer,_REQUEST,"Response",req.path,None,self._response)
            try:
                self.contract.request_return(self.peer,self._call(_RD,req.method,req.parameters,"(o)"))
                while self.contract._pending is not None:
                    self.source._on_thread()
                    self._drain()
                    if self.lost:raise ProtocolRejected("portal_origin_lost")
                    self.contract._current()
                    if self.contract._pending is not None:time.sleep(.05)
                self._origin()
                self.contract._current()
            finally:
                self.source.conn.signal_unsubscribe(sub);self.subs.remove(sub)
        if self.contract.report()["phase"]!="pointer_armed":raise ProtocolRejected("no_pointer_grant")

    def ready(self):
        try:
            self._origin()
            return (not self.attempted and not self.closed and self.contract.report()["phase"]=="pointer_armed"
                    and (not getattr(self,"motion_attempted",False) or self.motion_ack))
        except Exception:return False

    def _button(self,pressed,*,cleanup=False):
        _,GLib=_gi()
        # Call exact public method; there is no target argument or EIS fallback.
        self._call(_RD,"NotifyPointerButton",
                   GLib.Variant("(oa{sv}iu)",(self.contract._session,{},_LEFT,int(pressed))),
                   "()",cleanup=cleanup)

    def move_once(self,delta,mark_started):
        # Standard relative motion only (no stream or global coordinate).
        # Motion is an independently journalled effect, never a click.
        if (not getattr(self.source,"pointer_motion",False)
                or getattr(self,"motion_attempted",False) or not self.ready()
                or type(delta) is not tuple or len(delta)!=2
                or any(type(n) is not int or abs(n)>4096 for n in delta)
                or delta==(0,0)):return False
        _,GLib=_gi()
        def started():
            if mark_started() is not True:return False
            self.motion_attempted=True
            return True
        try:
            self.source._call(self.peer,_PATH,_RD,"NotifyPointerMotion",
                GLib.Variant("(oa{sv}dd)",(self.contract._session,{},float(delta[0]),float(delta[1]))),
                "()",before_write=started)
            self._origin()
            self.motion_ack=True
        except ProtocolRejected:
            if not getattr(self,"motion_attempted",False):return False
            raise
        return True

    def click_once(self,mark_started):
        if not self.ready():return False
        # Final original task/stop deadline must be checked AFTER _origin,
        # not before another blocking RPC. Only this mark can cross DOWN.
        def started():
            if mark_started() is not True:return False
            self.attempted=True
            return True
        _,GLib=_gi()
        try:
            self.source._call(self.peer,_PATH,_RD,"NotifyPointerButton",
                GLib.Variant("(oa{sv}iu)",(self.contract._session,{},_LEFT,1)),"()",before_write=started)
            self.press_ack=True
        except ProtocolRejected:
            if not self.attempted:return False
            raise
        finally:
            # Release only after the actual send boundary began; no UP for
            # a local pre-send veto. ACK failure may mean DOWN was delivered.
            if self.attempted:
                try:
                    if self.closed_seen:raise ProtocolRejected("session_already_closed")
                    self._button(False,cleanup=True)
                    self.release_ack=True
                except Exception:pass
        if not self.press_ack or not self.release_ack:
            raise ProtocolRejected("seat_delivery_or_release_unknown")
        return True

    def close(self):
        if self.closed:return self.close_ack
        self.closed=True
        if self.contract is None:
            for sub in self.subs:self.source.conn.signal_unsubscribe(sub)
            self.subs=[]
            return True  # no CreateSession attempted
        self.contract.close()
        report=self.contract.report()
        for key,interface in (("requestClose",_REQUEST),("sessionClose",_SESSION)):
            path=report[key]
            if path is None:continue
            if key=="sessionClose" and self.closed_seen:self.close_ack=True;continue
            try:
                self._call(interface,"Close",None,"()",path,cleanup=True)
                if key=="sessionClose":self.close_ack=True
            except Exception:pass
        for sub in self.subs:self.source.conn.signal_unsubscribe(sub)
        self.subs=[]
        return self.close_ack if report["sessionClose"] is not None else True
