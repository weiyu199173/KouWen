"""Read-only opt-in GNOME foreground actor backend, not a default platform.

One explicitly approved Shell menu selection on a private local session-bus
connection. No stage capture, model, input, persistence, portal fallback or
external destination. Reuses ForegroundScreen's actual synchronous pixels
path; the plugin verifies its selected actor before and after each paint.
"""
import base64
import io
import os
from pathlib import Path
import re
import stat
from threading import Timer, get_ident
import time

from .native import ForegroundScreen, Surface
from desktop.native.linux_window_portal_contract import ProtocolRejected, _gi
from desktop.native.linux_window_portal_transport import _receive_reply

_NAME="org.kouwen.ScopedWindow1"
_PATH="/org/kouwen/ScopedWindow1"
_SHELL="org.gnome.Shell"
_DBUS="org.freedesktop.DBus"
_DBUS_PATH="/org/freedesktop/DBus"
_CAP=4*1024*1024+1024


class _ProcessPin:
    """Actual local proc inode/starttime, not an app-provided PID proof."""
    def __init__(self,pid,*,shell=False):
        if type(pid) is not int or not 0<pid<2**31:raise ProtocolRejected("invalid_owner")
        self.pid=pid
        self.path=Path("/proc")/str(pid)
        self.fd=os.open(self.path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
        try:
            self.identity=self._observe()
            if shell:
                # Reuse Cua's actual system-Shell attestation principle, not
                # a title/name from this peer. Only the installed system exe.
                exe=Path("/usr/bin/gnome-shell").resolve(strict=True)
                info=exe.stat()
                if (info.st_uid!=0 or not stat.S_ISREG(info.st_mode) or info.st_mode&0o022
                        or not (self.path/"exe").samefile(exe)):
                    raise ProtocolRejected("untrusted_shell")
                self.shell=exe
            else:self.shell=None
        except Exception:
            self.close();raise

    def _observe(self):
        opened=os.fstat(self.fd);live=self.path.stat()
        if ((opened.st_dev,opened.st_ino)!=(live.st_dev,live.st_ino)
                or live.st_uid!=os.getuid()):
            raise ProtocolRejected("owner_changed")
        s=(self.path/"stat").read_bytes().rsplit(b")",1)[1].split()
        if len(s)<20 or s[0] in (b"Z",b"X") or not s[19].isdigit() or int(s[19])<=0:
            raise ProtocolRejected("owner_generation_unknown")
        # Field 22 after comm. Check directory again after the read.
        after=self.path.stat()
        if (after.st_dev,after.st_ino,after.st_uid)!=(live.st_dev,live.st_ino,live.st_uid):
            raise ProtocolRejected("owner_changed")
        return opened.st_dev,opened.st_ino,int(s[19])

    def current(self):
        try:return self.fd is not None and self._observe()==self.identity and (
            self.shell is None or (self.path/"exe").samefile(self.shell))
        except Exception:return False

    def close(self):
        if self.fd is not None:
            fd,self.fd=self.fd,None
            os.close(fd)


def _surface(row,pin):
    if (type(row) is not tuple or len(row)!=5
            or any(type(n) is not int or n<=0 for n in row)):
        raise ProtocolRejected("invalid_window")
    wid,pid,display,width,height=row
    if (display!=1 or width*height>16_000_000 or pid!=pin.pid or not pin.current()):
        raise ProtocolRejected("owner_or_geometry_changed")
    value=Surface(wid,width,height,display,pid,pin.identity[2])
    value.witness()
    return value


def _pixels(payload,expected,pin,lo,hi,last):
    """Exact source result captured between local call bounds; no arrival stamp."""
    from PIL import Image
    if type(payload) is not tuple or len(payload)!=8:raise ProtocolRejected("invalid_capture")
    encoded,start,end,*row=payload
    if (_surface(tuple(row),pin)!=expected or type(start) is not int or type(end) is not int
            or not lo<=start*1000<=end*1000<=hi or start<=last
            or type(encoded) is not str or not 0<len(encoded)<=4*1024*1024):
        raise ProtocolRejected("stale_source_or_clock")
    try:
        raw=base64.b64decode(encoded,validate=True)
        if not 0<len(raw)<=3*1024*1024:raise ValueError
        with Image.open(io.BytesIO(raw),formats=("PNG",)) as image:
            if (not 0<image.width<=4096 or not 0<image.height<=4096
                    or image.width*image.height>16_000_000
                    or image.width*expected.height!=image.height*expected.width):
                raise ValueError
            image.load();result=image.convert("RGB")
    except Exception:
        raise ProtocolRejected("invalid_owned_pixels") from None
    if not pin.current():raise ProtocolRejected("owner_changed")
    return result,start


class GnomeScopedWindow:
    """One synchronous native scope, called only on its original owner thread.

    Explicit operator matching of the local confirmation code + actual Shell
    menu approval is necessary. The backend can only observe the chosen actor.
    This is a separate supported-configuration candidate, not Platform.open().
    """
    def __init__(self,*,address,deadline,current):
        if (type(address) is not str or not address.startswith("unix:") or ";" in address
                or len(address)>1024 or type(deadline) not in (float,int)
                or not time.monotonic()<deadline<=time.monotonic()+45 or not callable(current)
                or current() is not True):
            raise ProtocolRejected("invalid_scope")
        self.deadline,self.current=deadline,current
        self.thread=get_ident()
        self.conn=self.shell=self.window=self.target=self.peer=None
        self.requested=self.retired=self.pointer_check=self.pointer_motion=False
        self.last=0
        Gio,_=_gi()
        cancellable=Gio.Cancellable.new()
        timer=Timer(1.5,cancellable.cancel);timer.daemon=True;timer.start()
        try:
            self.conn=Gio.DBusConnection.new_for_address_sync(address,
                Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT|Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION,
                None,cancellable)
            self.conn.set_exit_on_close(False)
            self.peer=self._name(_NAME)
            if not re.fullmatch(r":[0-9]+\.[0-9]+",self.peer) or self._name(_SHELL)!=self.peer:
                raise ProtocolRejected("untrusted_shell_owner")
            pid,uid=self._credentials()
            if uid!=os.getuid():raise ProtocolRejected("wrong_shell_uid")
            self.shell=_ProcessPin(pid,shell=True)
            self._attest()
            version=self._call(self.peer,_PATH,_NAME,"GetVersion",None,"(u)").unpack()
            if version not in ((1,),(2,),(3,)):raise ProtocolRejected("unsupported_helper")
            self.helper_version=version[0]
            self._attest()
        except Exception:
            self._disconnect();raise
        finally:timer.cancel()

    def _on_thread(self,cleanup=False):
        if get_ident()!=self.thread or self.conn is None or self.conn.is_closed():
            raise ProtocolRejected("not_scope_thread")
        if not cleanup and (self.retired or time.monotonic()>=self.deadline or self.current() is not True):
            self.retired=True
            raise ProtocolRejected("scope_retired")

    def _call(self,dest,path,interface,method,body,signature,*,cleanup=False,capture=False,before_write=None):
        self._on_thread(cleanup)
        Gio,_=_gi()
        call=Gio.DBusMessage.new_method_call(dest,path,interface,method)
        call.set_flags(Gio.DBusMessageFlags.NO_AUTO_START)
        if body is not None:call.set_body(body)
        limit=1800 if capture else 450
        ms=limit if cleanup else max(1,min(limit,int((self.deadline-time.monotonic())*1000)))
        if before_write is not None and before_write() is not True:raise ProtocolRejected("pre_dispatch_veto")
        reply,serial=self.conn.send_message_with_reply_sync(call,Gio.DBusSendMessageFlags.NONE,ms,None)
        return _receive_reply(reply,dest,serial,signature,lambda:self._on_thread(cleanup),
                              body_limit=_CAP if capture else 65_536)

    def _name(self,name,cleanup=False):
        _,GLib=_gi()
        return self._call(_DBUS,_DBUS_PATH,_DBUS,"GetNameOwner",GLib.Variant("(s)",(name,)),
                          "(s)",cleanup=cleanup).unpack()[0]

    def _credentials(self,cleanup=False):
        _,GLib=_gi()
        body=GLib.Variant("(s)",(self.peer,))
        return tuple(self._call(_DBUS,_DBUS_PATH,_DBUS,method,body,"(u)",cleanup=cleanup).unpack()[0]
            for method in ("GetConnectionUnixProcessID","GetConnectionUnixUser"))

    def _attest(self,cleanup=False):
        self._on_thread(cleanup)
        if (self.shell is None or not self.shell.current() or self._name(_NAME,cleanup)!=self.peer
                or self._name(_SHELL,cleanup)!=self.peer or self._credentials(cleanup)!=(self.shell.pid,os.getuid())
                or not self.shell.current()):
            self.retired=True;raise ProtocolRejected("shell_owner_changed")

    def request(self,code,*,pointer_check=False,pointer_motion=False):
        _,GLib=_gi()
        if (type(pointer_check) is not bool or type(pointer_motion) is not bool
                or pointer_check and self.helper_version not in (2,3)
                or pointer_motion and (not pointer_check or self.helper_version!=3)):
            raise ProtocolRejected("unsupported_point_check")
        if self.requested or type(code) is not str or not re.fullmatch(r"[0-9A-F]{6}",code):
            raise ProtocolRejected("invalid_request")
        self._attest()
        self.requested=True  # a lost ACK cannot authorize a retry
        result=self._call(self.peer,_PATH,_NAME,"RequestPointerMotion" if pointer_motion else "RequestPointerCheck" if pointer_check else "Request",
                          GLib.Variant("(s)",(code,)),"(b)").unpack()
        self.pointer_check=pointer_check;self.pointer_motion=pointer_motion
        self._attest()
        if result!=(True,):self.retired=True;raise ProtocolRejected("helper_declined")

    def poll(self):
        try:
            if not self.requested:raise ProtocolRejected("no_approval")
            self._attest()
            phase,*row=self._call(self.peer,_PATH,_NAME,"State",None,"(suuuuu)").unpack()
            self._attest()
            if phase=="pending" and row==[0]*5 and self.target is None:return False
            if phase!="active":self.retired=True;raise ProtocolRejected("scope_retired")
            if self.window is None:self.window=_ProcessPin(row[1])
            bound=_surface(tuple(row),self.window)
            if self.target is not None and bound!=self.target:
                self.retired=True;raise ProtocolRejected("scope_changed")
            self.target=bound
            return True
        except Exception:
            self.retired=True
            raise

    def surface(self):
        if self.target is None or not self.poll():raise ProtocolRejected("scope_not_approved")
        return self.target

    def grab(self,target):
        try:
            if self.surface()!=target:raise ProtocolRejected("scope_changed")
            lo=time.monotonic_ns()
            payload=self._call(self.peer,_PATH,_NAME,"Capture",None,"(sttuuuuu)",capture=True).unpack()
            hi=time.monotonic_ns()
            if self.surface()!=target:raise ProtocolRejected("scope_changed")
            image,self.last=_pixels(payload,target,self.window,lo,hi,self.last)
            if self.surface()!=target:raise ProtocolRejected("scope_changed")
            return image
        except Exception:
            self.retired=True;raise

    def check_point(self,point):
        if (not self.pointer_check or self.helper_version not in (2,3) or type(point) is not tuple or len(point)!=2
                or any(type(n) is not int or n<0 for n in point)):return False
        try:
            target=self.surface()
            if point[0]>=target.width or point[1]>=target.height:return False
            _,GLib=_gi()
            value=self._call(self.peer,_PATH,_NAME,"CheckPoint",GLib.Variant("(uu)",point),"(b)").unpack()
            return value==(True,) and self.surface()==target
        except Exception:
            self.retired=True;return False

    def pointer_local(self):
        # Only the user's explicit v3 scope; never global position or an
        # unrelated window. The Shell rechecks actual same-actor picking.
        if not getattr(self,"pointer_motion",False) or self.helper_version!=3:return None
        try:
            target=self.surface()
            value=self._call(self.peer,_PATH,_NAME,"PointerLocal",None,"(buu)").unpack()
            if self.surface()!=target:raise ProtocolRejected("scope_changed")
            ok,x,y=value
            if (ok is True and type(x) is int and type(y) is int
                    and 0<=x<target.width and 0<=y<target.height):
                return x,y
            if value==(False,0,0):return None
            raise ProtocolRejected("invalid_local_point")
        except Exception:
            self.retired=True;return None

    def ready(self,*_):return False

    def send(self,*_):raise PermissionError("only observation permitted")

    def open(self):
        self.surface()
        return ForegroundScreen(self)  # original actual synchronous screen API

    def _disconnect(self):
        known=True
        if self.conn is not None:
            Gio,_=_gi();cancel=Gio.Cancellable.new()
            timer=Timer(.5,cancel.cancel);timer.daemon=True;timer.start()
            try:known=self.conn.close_sync(cancel) is True
            except Exception:known=self.conn.is_closed()
            finally:timer.cancel();self.conn=None
        if self.window:self.window.close();self.window=None
        if self.shell:self.shell.close();self.shell=None
        return known

    def close(self):
        self.retired=True  # local authority withdrawn before any network IPC
        known=not self.requested
        try:
            if self.requested:
                self._attest(cleanup=True)
                known=self._call(self.peer,_PATH,_NAME,"Stop",None,"(b)",cleanup=True).unpack()==(True,)
        except Exception:known=False
        finally:known=self._disconnect() and known
        if not known:raise ProtocolRejected("source_stop_unverified")
