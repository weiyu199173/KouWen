"""One owned X11 passive grab for Command/Super+Shift+M.

No global key event selection, keyboard map sampling of pressed keys, logging,
XTest/input injection, Wayland fallback or new microphone authority. X11 can
deliver other events while a passive grab is active; only the one exact M
key is interpreted. XTEST is not distinguishable from native events on X11
(the same platform boundary as the existing native mouse control).
"""
from __future__ import annotations

import ctypes as C
import itertools
import os
from .native_mic_control import MicView
from .x11_pet_shape import bind

CHORD_LABEL="Command/Super + Shift + M"
SHIFT=1
_CONTROL=4
KEYSYM_M=0x6d
_SUPER={0xffeb,0xffec}                 # Super_L, Super_R
_SUPER_ALIASES=_SUPER|{0xffe7,0xffe8,0xffed,0xffee} # native Meta/Hyper alias bits
_LOCKS={0xffe5,0xffe6,0xff7f,0xff14}   # Caps/Shift/Num/Scroll Lock
_KEY_PRESS,_KEY_RELEASE,_MAPPING_NOTIFY=2,3,34
_GRAB_ASYNC=1
_REASON={
    "ready":"快捷键："+CHORD_LABEL,
    "conflict":"快捷键已被其他应用或系统占用；请使用原麦克风按钮。",
    "unsupported":"当前 X11 键盘不支持安全的快捷键；请使用原麦克风按钮。",
    "mapping":"键盘布局已变化；重新打开叩问可重新注册快捷键。",
    "wayland":"Wayland 不支持此 X11 全局快捷键；请使用原麦克风按钮。",
    "unavailable":"快捷键暂不可用；请使用原麦克风按钮。",
}


class ShortcutUnavailable(RuntimeError):
    def __init__(self,reason="unavailable"):
        self.reason=reason if reason in _REASON and reason!="ready" else "unavailable"
        super().__init__(self.reason)


def shortcut_hint(reason):
    return _REASON.get(reason,_REASON["unavailable"])


def exact_modifiers(rows):
    """Eight actual X11 modifier rows, by mapped keysyms, not pressed keys."""
    if type(rows) is not tuple or len(rows)!=8:raise ShortcutUnavailable("unsupported")
    super_bits=[];lock_bits=[]
    for index,symbols in enumerate(rows):
        bits=1<<index
        if not symbols:continue
        if symbols&_SUPER:
            # Never mistake Shift/Ctrl/Lock or an Alt/level-switch mapping
            # for a physical Command/Super modifier.
            if bits in (SHIFT,2,_CONTROL) or not symbols<=_SUPER_ALIASES:
                raise ShortcutUnavailable("unsupported")
            super_bits.append(bits)
        elif symbols<=_LOCKS:
            if bits in (SHIFT,_CONTROL):raise ShortcutUnavailable("unsupported")
            lock_bits.append(bits)
    if not rows[0] or not rows[0]<={0xffe1,0xffe2} or not super_bits:
        raise ShortcutUnavailable("unsupported")
    masks=set()
    # Usually one Super bit (Mod4). When both actual Super keys are on
    # distinct native bits, either or both are still the same chord.
    for n in range(1,len(super_bits)+1):
        for supers in itertools.combinations(super_bits,n):
            base=SHIFT|sum(supers)
            for locks in itertools.product((False,True),repeat=len(lock_bits)):
                masks.add(base|sum(bit for bit,on in zip(lock_bits,locks) if on))
    if not masks or len(masks)>64:raise ShortcutUnavailable("unsupported")
    return tuple(sorted(masks))


class _XKeyEvent(C.Structure):
    _fields_=[("type",C.c_int),("serial",C.c_ulong),("send_event",C.c_int),
              ("display",C.c_void_p),("window",C.c_ulong),("root",C.c_ulong),
              ("subwindow",C.c_ulong),("time",C.c_ulong),
              ("x",C.c_int),("y",C.c_int),("x_root",C.c_int),("y_root",C.c_int),
              ("state",C.c_uint),("keycode",C.c_uint),("same_screen",C.c_int)]


class _XEvent(C.Union):
    _fields_=[("type",C.c_int),("key",_XKeyEvent),("pad",C.c_long*24)]


class _ModifierMap(C.Structure):
    _fields_=[("max_keypermod",C.c_int),("modifiermap",C.POINTER(C.c_ubyte))]


class _Cookie(C.Structure):
    _fields_=[("sequence",C.c_uint)]


class X11GrabTransport:
    """An isolated Xlib display owns only exact checked passive grabs.

    XCB's checked request on the same Xlib connection catches BadAccess
    without installing a process-global X error handler (GTK remains
    untouched). Xlib retains the default event-queue ownership.
    """
    def __init__(self,display_name):
        self.display=None;self.connection=None;self.owned=[];self.roots=();self.masks=();self.keycode=0;self.fd=None
        if type(display_name) is not str or not display_name:raise ShortcutUnavailable()
        try:
            x=C.CDLL("libX11.so.6");xlibxcb=C.CDLL("libX11-xcb.so.1");xcb=C.CDLL("libxcb.so.1")
            libc=C.CDLL("libc.so.6");ptr=C.c_void_p;ui=C.c_uint;ul=C.c_ulong;i=C.c_int
            self._close=bind(x,"XCloseDisplay",i,[ptr])
            self._pending=bind(x,"XPending",i,[ptr])
            self._next=bind(x,"XNextEvent",i,[ptr,C.POINTER(_XEvent)])
            keycode=bind(x,"XKeysymToKeycode",C.c_ubyte,[ptr,ul])
            sym=bind(x,"XkbKeycodeToKeysym",ul,[ptr,C.c_ubyte,i,i])
            modmap=bind(x,"XGetModifierMapping",C.POINTER(_ModifierMap),[ptr])
            freemap=bind(x,"XFreeModifiermap",i,[C.POINTER(_ModifierMap)])
            screens=bind(x,"XScreenCount",i,[ptr]);root=bind(x,"XRootWindow",ul,[ptr,i])
            repeat=bind(x,"XkbSetDetectableAutoRepeat",i,[ptr,i,C.POINTER(i)])
            self._grab=bind(xcb,"xcb_grab_key_checked",_Cookie,
                [ptr,C.c_ubyte,C.c_uint32,C.c_uint16,C.c_ubyte,C.c_ubyte,C.c_ubyte])
            self._ungrab=bind(xcb,"xcb_ungrab_key_checked",_Cookie,[ptr,C.c_ubyte,C.c_uint32,C.c_uint16])
            self._check=bind(xcb,"xcb_request_check",ptr,[ptr,_Cookie])
            self._connection_error=bind(xcb,"xcb_connection_has_error",i,[ptr])
            self._free=bind(libc,"free",None,[ptr])
            self.display=bind(x,"XOpenDisplay",ptr,[C.c_char_p])(display_name.encode("utf-8"))
            if not self.display:raise ShortcutUnavailable()
            self.connection=bind(xlibxcb,"XGetXCBConnection",ptr,[ptr])(self.display)
            if not self.connection or self._connection_error(self.connection):raise ShortcutUnavailable()
            support=i()
            # This is a per-client XKB flag, not a system setting change.
            # Without detectable autorepeat we cannot distinguish a held
            # key from synthetic old-style release/press repeat pairs.
            if not repeat(self.display,1,C.byref(support)) or not support.value:
                raise ShortcutUnavailable("unsupported")
            self.keycode=int(keycode(self.display,KEYSYM_M))
            if self.keycode<8 or sym(self.display,self.keycode,0,0) not in (0x6d,0x4d):raise ShortcutUnavailable("unsupported")
            m=modmap(self.display)
            if not m:raise ShortcutUnavailable("unsupported")
            try:
                width=m.contents.max_keypermod
                if not 0<width<=32:raise ShortcutUnavailable("unsupported")
                rows=tuple(frozenset(int(sym(self.display,k,0,0)) for k in
                    (m.contents.modifiermap[index*width+j] for j in range(width)) if k) for index in range(8))
            finally:freemap(m)
            self.masks=exact_modifiers(rows)
            count=screens(self.display)
            if not 0<count<=16:raise ShortcutUnavailable("unsupported")
            self.roots=tuple(int(root(self.display,index)) for index in range(count))
            if len(set(self.roots))!=count or not all(0<r<2**32 for r in self.roots):raise ShortcutUnavailable()
            self.fd=bind(x,"XConnectionNumber",i,[ptr])(self.display)
            if self.fd<0:raise ShortcutUnavailable()
            self._grab_all()
        except Exception as exc:
            self.close()
            if isinstance(exc,ShortcutUnavailable):raise
            raise ShortcutUnavailable() from None

    def _error(self,cookie):
        error=self._check(self.connection,cookie)
        if not error:return 0 if not self._connection_error(self.connection) else -1
        try:return int(C.cast(error,C.POINTER(C.c_ubyte))[1])
        finally:self._free(error)

    def _grab_all(self):
        # No AnyKey/AnyModifier or root key event mask. Each checked
        # request is one M+exact modifier combination, all-or-nothing.
        for root in self.roots:
            for mask in self.masks:
                code=self._error(self._grab(self.connection,0,root,mask,self.keycode,_GRAB_ASYNC,_GRAB_ASYNC))
                if code:raise ShortcutUnavailable("conflict" if code==10 else "unavailable")
                self.owned.append((root,mask))

    def pending(self):
        return bool(self.display and self._pending(self.display)>0)

    def event(self):
        e=_XEvent();self._next(self.display,C.byref(e))
        if e.type==_MAPPING_NOTIFY:return ("mapping",)
        # Only chord key events are projected. Other events during a
        # passive active grab are dropped without storing any key data.
        if e.type not in (_KEY_PRESS,_KEY_RELEASE):return None
        k=e.key
        if k.keycode!=self.keycode or k.send_event or not k.same_screen or k.window not in self.roots:return None
        return ("press" if e.type==_KEY_PRESS else "release",int(k.window),int(k.state)&0xff,int(k.time)&0xffffffff)

    def close(self,*,disconnected=False):
        d=self.display
        self.display=None
        if not d:return
        # A lost connection already released its server-side grabs. Do
        # not issue Xlib I/O on a known broken socket (would abort GTK).
        if disconnected or self.connection and self._connection_error(self.connection):
            self.owned.clear();return
        try:
            for root,mask in self.owned:
                self._error(self._ungrab(self.connection,self.keycode,root,mask))
        finally:
            self.owned.clear()
            self._close(d)


class MicHotkeyGesture:
    """One exact native chord press/release; state and gesture must still match."""
    def __init__(self,state,activate):
        self.state=state;self.activate=activate
        self.down=None

    def invalidate(self):
        # Keep a physical held key blocked until its real release. Otherwise
        # WebKit unmap/reload could turn autorepeat into a new opening.
        if self.down is not None:self.down=(self.down[0],self.down[1],None)

    def event(self,event,masks):
        if event is None:return False
        kind,root,mods,when=event
        if type(when) is not int or not 0<when<2**32:return False
        if kind=="press":
            if self.down is not None or mods not in masks:return False
            s=self.state()
            self.down=(root,when,s if type(s) is MicView and s.action in ("enable","mute") else None)
            return False
        if kind!="release" or self.down is None:return False
        pending=self.down
        self.down=None
        if pending[0]!=root:return False
        s=pending[2]
        if type(s) is not MicView or (when-pending[1])%(2**32)>10000:return False
        current=self.state()
        if type(current) is not MicView or current.key!=s.key or current.action!=s.action:return False
        return self.activate(s) is True


class NativeMicHotkey:
    """GLib integration of the exact private native chord, no browser listener."""
    def __init__(self,GLib,display_name,state,activate,status,*,factory=X11GrabTransport,environment=None):
        self.GLib=GLib;self.display_name=display_name;self.gesture=MicHotkeyGesture(state,activate)
        self.status_callback=status;self.factory=factory
        self.environment=os.environ if environment is None else environment
        self.transport=None;self.source=None;self.idle=None;self.reason="unavailable";self.closed=False

    @property
    def hint(self):return shortcut_hint(self.reason)

    def start(self):
        if self.closed or self.transport is not None:return False
        env=self.environment
        # XWayland only grabs among X clients, not the whole Wayland
        # desktop. Never advertise a partially global shortcut as valid.
        if env.get("XDG_SESSION_TYPE","").lower()=="wayland" or env.get("WAYLAND_DISPLAY"):
            self.reason="wayland";self.status_callback(self.hint);return False
        try:
            self.transport=self.factory(self.display_name)
            G=self.GLib
            self.source=G.io_add_watch(self.transport.fd,G.PRIORITY_DEFAULT,G.IO_IN|G.IO_HUP|G.IO_ERR|G.IO_NVAL,self._io)
            if not self.source:raise ShortcutUnavailable()
            self.reason="ready"
        except ShortcutUnavailable as exc:
            self.reason=exc.reason;self._release()
        except Exception:
            self.reason="unavailable";self._release()
        self.status_callback(self.hint)
        return self.reason=="ready"

    def invalidate(self):self.gesture.invalidate()

    def _release(self,*,disconnected=False,from_io=False,from_idle=False):
        self.gesture.invalidate()
        if self.source is not None:
            if not from_io:self.GLib.source_remove(self.source)
            self.source=None
        if self.idle is not None:
            if not from_idle:self.GLib.source_remove(self.idle)
            self.idle=None
        t=self.transport;self.transport=None
        if t is not None:t.close(disconnected=disconnected)

    def _drain(self):
        # Work budget keeps the native GTK main loop responsive for Stop.
        t=self.transport
        if t is None:return False
        for _ in range(64):
            if not t.pending():return False
            row=t.event()
            if row==("mapping",):
                self.reason="mapping"
                return None
            if row is not None:self.gesture.event(row,t.masks)
        return t.pending()

    def _idle(self):
        try:more=self._drain()
        except (ValueError,RuntimeError,OSError,AttributeError,TypeError):more=None;self.reason="unavailable"
        if more is None:
            self._release(from_idle=True);self.status_callback(self.hint);return False
        if not more:self.idle=None
        return bool(more)

    def _io(self,_fd,condition):
        G=self.GLib
        if condition&(G.IO_HUP|G.IO_ERR|G.IO_NVAL):
            self.reason="unavailable";self._release(disconnected=True,from_io=True);self.status_callback(self.hint);return False
        try:more=self._drain()
        except (ValueError,RuntimeError,OSError,AttributeError,TypeError):more=None;self.reason="unavailable"
        if more is None:
            self._release(from_io=True);self.status_callback(self.hint);return False
        if more and self.idle is None:self.idle=G.idle_add(self._idle)
        return True

    def close(self):
        if self.closed:return
        self.closed=True;self._release()
