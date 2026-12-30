"""Actual selected callback/ABI contract with a synthetic X server.

No display/keyboard grab on the user's server, no GTK window, no device
capture, no XTest input or API. The same checked ctypes request construction,
GLib watch lifecycle and original native mic state methods are exercised.
"""
import ctypes as C
import unittest
from dataclasses import replace
from types import SimpleNamespace as NS
from unittest.mock import patch

from . import x11_mic_hotkey as h
from .native_mic_control import MicView,NativeMicButton,NativeMicGesture


def standard_rows():
    return tuple(frozenset(row) for row in (
        (0xffe1,0xffe2),(0xffe5,),(0xffe3,0xffe4),(0xffe9,0xffea),
        (0xff7f,),(),(0xffeb,0xffec,0xffed),(0xfe03,)))


class ExactGrab(unittest.TestCase):
    def test_one_m_chord_and_only_native_lock_variants(self):
        rows=standard_rows();self.assertEqual(h.KEYSYM_M,0x6d)
        self.assertEqual(h.CHORD_LABEL,"Command/Super + Shift + M")
        self.assertEqual(h.exact_modifiers(rows),(65,67,81,83))
        rows=(*rows[:5],frozenset({0xff14}),*rows[6:])
        self.assertEqual(set(h.exact_modifiers(rows)),{65,67,81,83,97,99,113,115})
        # A native Super bit on Mod3 works; no assumption of Mod4 and
        # no Ctrl/Alt/Level3 modifier relaxation.
        rows=(*rows[:5],frozenset({0xffeb}),frozenset(),rows[7])
        self.assertEqual(set(h.exact_modifiers(rows)),{33,35,49,51})
        for rows in (
            (*standard_rows()[:6],frozenset({0xffeb,0xffe9}),standard_rows()[7]),
            (*standard_rows()[:6],frozenset(),standard_rows()[7]),
            (frozenset({0xffe9}),*standard_rows()[1:])):
            with self.assertRaises(h.ShortcutUnavailable):h.exact_modifiers(rows)


class FakeXlib:
    def __init__(self,*,conflict_at=None,detectable=True):
        self.display=111;self.connection=222;self.detectable=detectable
        self.conflict_at=conflict_at;self.seq=0;self.error_codes={};self.grabs=[];self.ungrabs=[];self.closed=0
        self.queue=[];self.syms={};raw=[]
        for row in standard_rows():
            codes=[]
            for sym in sorted(row):
                code=len(self.syms)+8;self.syms[code]=sym;codes.append(code)
            raw+=codes+[0]*(4-len(codes))
        self.syms[58]=0x6d
        self.modvalues=(C.c_ubyte*len(raw))(*raw)
        self.mapping=h._ModifierMap(4,C.cast(self.modvalues,C.POINTER(C.c_ubyte)))
        self.err=(C.c_ubyte*32)(0,10)
        self.calls={}
    def library(self,name):return name
    def binder(self,_lib,name,*_):
        def call(*args):
            self.calls[name]=self.calls.get(name,0)+1
            if name=="XOpenDisplay":return self.display
            if name=="XGetXCBConnection":return self.connection
            if name=="xcb_connection_has_error":return 0
            if name=="XCloseDisplay":self.closed+=1;return 0
            if name=="XConnectionNumber":return 44
            if name=="XkbSetDetectableAutoRepeat":
                self.assert_client(args)
                C.cast(args[2],C.POINTER(C.c_int))[0]=int(self.detectable)
                return 1
            if name=="XKeysymToKeycode":
                if args[1]!=0x6d:raise AssertionError("only approved M may resolve")
                return 58
            if name=="XkbKeycodeToKeysym":return self.syms.get(args[1],0)
            if name=="XGetModifierMapping":return C.pointer(self.mapping)
            if name=="XFreeModifiermap":return 1
            if name=="XScreenCount":return 2
            if name=="XRootWindow":return (900,901)[args[1]]
            if name in ("xcb_grab_key_checked","xcb_ungrab_key_checked"):
                self.seq+=1
                if name=="xcb_grab_key_checked":
                    self.grabs.append(args)
                    if len(self.grabs)==self.conflict_at:self.error_codes[self.seq]=10
                else:self.ungrabs.append(args)
                return h._Cookie(self.seq)
            if name=="xcb_request_check":
                return C.addressof(self.err) if args[1].sequence in self.error_codes else None
            if name=="free":return None
            if name=="XPending":return len(self.queue)
            if name=="XNextEvent":
                target=C.cast(args[1],C.POINTER(h._XEvent));target[0]=self.queue.pop(0);return 0
            raise AssertionError(name)
        return call
    def assert_client(self,args):
        if args[:2]!=(self.display,1):raise AssertionError("client detectable-repeat only")
    def open(self):
        with patch.object(h.C,"CDLL",side_effect=self.library),patch.object(h,"bind",side_effect=self.binder):
            return h.X11GrabTransport(":synthetic")
    def push(self,typ=2,*,key=58,window=900,synthetic=0,screen=1,state=65,when=100):
        e=h._XEvent();e.key=h._XKeyEvent(type=typ,send_event=synthetic,window=window,root=window,
            keycode=key,same_screen=screen,state=state,time=when);self.queue.append(e)


class CheckedNativeContract(unittest.TestCase):
    def test_actual_request_construction_and_all_owned_roots_unregistered(self):
        x=FakeXlib();t=x.open()
        self.assertEqual(t.roots,(900,901));self.assertEqual(t.masks,(65,67,81,83));self.assertEqual(t.fd,44)
        expected=[(222,0,root,mask,58,1,1) for root in t.roots for mask in t.masks]
        self.assertEqual(x.grabs,expected)
        # No other key, XSelectInput, XTest, unchecked grab or process-wide
        # X error trap is called.
        self.assertFalse(any(k in x.calls for k in ("XSelectInput","XGrabKeyboard","XSetErrorHandler","XTestFakeKeyEvent")))
        for changes in (dict(key=59),dict(synthetic=1),dict(window=999),dict(screen=0)):
            x.push(**changes);self.assertIsNone(t.event())
        x.push(state=65|256);self.assertEqual(t.event(),("press",900,65,100))
        x.push(3,state=0,when=125);self.assertEqual(t.event(),("release",900,0,125))
        x.push(34);self.assertEqual(t.event(),("mapping",))
        t.close();t.close()
        self.assertEqual(x.ungrabs,[(222,58,root,mask) for root in (900,901) for mask in (65,67,81,83)])
        self.assertEqual(x.closed,1)
    def test_conflict_rolls_back_only_successful_exact_grabs(self):
        x=FakeXlib(conflict_at=3)
        with self.assertRaises(h.ShortcutUnavailable) as cm:x.open()
        self.assertEqual(cm.exception.reason,"conflict");self.assertEqual(len(x.grabs),3)
        self.assertEqual(x.ungrabs,[(222,58,900,65),(222,58,900,67)])
        self.assertEqual(x.closed,1)
    def test_unsupported_detectable_repeat_never_registers_any_chord(self):
        x=FakeXlib(detectable=False)
        with self.assertRaises(h.ShortcutUnavailable) as cm:x.open()
        self.assertEqual(cm.exception.reason,"unsupported")
        self.assertEqual(x.grabs,[]);self.assertEqual(x.closed,1)


class FakeGLib:
    PRIORITY_DEFAULT=0;IO_IN=1;IO_HUP=2;IO_ERR=4;IO_NVAL=8
    def __init__(self):self.sources={};self.removed=[];self.next=1
    def io_add_watch(self,fd,priority,mask,callback):
        self.sources[self.next]=(fd,mask,callback);self.next+=1;return self.next-1
    def idle_add(self,callback):
        self.sources[self.next]=(None,None,callback);self.next+=1;return self.next-1
    def source_remove(self,source):self.removed.append(source);self.sources.pop(source,None);return True
    def run(self,source,condition=1):
        fd,_mask,cb=self.sources[source]
        keep=cb() if fd is None else cb(fd,condition)
        if not keep:self.sources.pop(source,None)
        return keep


class HotkeyLifecycle(unittest.TestCase):
    def setUp(self):
        self.glib=FakeGLib();self.x=FakeXlib()
        self.state=MicView(1,0,"off",False,"enable","fixture")
        self.actions=[];self.statuses=[];self.calls=0
    def current(self):return self.state
    def activate(self,s):
        self.actions.append(s.action)
        self.state=(MicView(s.revision+1,s.generation+1,"listening",True,"mute","fixture")
                    if s.action=="enable" else MicView(s.revision+1,s.generation,"muted",False,"enable","fixture"))
        return True
    def factory(self,name):
        self.assertEqual(name,":synthetic");self.calls+=1;return self.x.open()
    def make(self,env=None):
        self.hotkey=h.NativeMicHotkey(self.glib,":synthetic",self.current,self.activate,self.statuses.append,
            factory=self.factory,environment={} if env is None else env)
        self.addCleanup(self.hotkey.close);return self.hotkey
    def feed(self,*events):
        for event in events:self.x.push(**event)
        self.glib.run(self.hotkey.source)
    def test_focus_independent_exact_toggle_no_repeat_or_stale_release(self):
        hotkey=self.make();self.assertTrue(hotkey.start());self.assertEqual(self.actions,[])
        self.assertIn("Shift + M",self.statuses[-1])
        self.feed(dict(state=65,when=100),dict(state=65,when=400),dict(state=65,when=800))
        self.assertEqual(self.actions,[],"holding and autorepeat do not mint new gestures")
        self.feed(dict(typ=3,state=0,when=1500))
        self.assertEqual(self.actions,["enable"])
        self.feed(dict(typ=3,state=0,when=1501),dict(state=65|4,when=1600),dict(typ=3,when=1610),
                  dict(state=65|8,when=1660),dict(typ=3,when=1670),
                  dict(state=65,when=1800,synthetic=1),dict(typ=3,when=1810))
        self.assertEqual(self.actions,["enable"])
        self.feed(dict(state=83,when=1900),dict(typ=3,state=0,when=1910))
        self.assertEqual(self.actions,["enable","mute"])
        # State changes or shell reload while chord held invalidate it.
        self.feed(dict(state=65,when=1990));self.state=replace(self.state,revision=80)
        self.feed(dict(typ=3,when=2000));self.assertEqual(self.actions,["enable","mute"])
        self.feed(dict(state=65,when=2100));hotkey.invalidate()
        self.feed(dict(state=65,when=2150),dict(typ=3,when=2160))
        self.assertEqual(self.actions,["enable","mute"])
        self.feed(dict(state=65,when=2200),dict(typ=3,when=2205))
        self.assertEqual(self.actions,["enable","mute","enable"])
    def test_unavailable_or_mapping_change_never_opens_mic(self):
        hotkey=self.make({"XDG_SESSION_TYPE":"wayland"});self.assertFalse(hotkey.start())
        self.assertEqual(self.calls,0);self.assertEqual(hotkey.reason,"wayland")
        hotkey=self.make();self.x.conflict_at=1
        self.assertFalse(hotkey.start());self.assertEqual(hotkey.reason,"conflict")
        self.assertIn("占用",hotkey.hint);self.assertEqual(self.actions,[])
        self.x.conflict_at=None;hotkey=self.make();self.assertTrue(hotkey.start())
        source=hotkey.source;self.feed(dict(when=500))
        self.feed(dict(typ=34));self.assertEqual(hotkey.reason,"mapping")
        self.assertIsNone(hotkey.source);self.assertNotIn(source,self.glib.sources)
        self.assertEqual(self.actions,[])
    def test_close_ungrabs_and_cancels_pending_without_acting(self):
        hotkey=self.make();self.assertTrue(hotkey.start())
        source=hotkey.source;self.feed(dict(when=1000));hotkey.close()
        self.assertIn(source,self.glib.removed);self.assertEqual(len(self.x.ungrabs),8);self.assertEqual(self.x.closed,1)
        self.assertEqual(self.actions,[]);self.assertFalse(hotkey.start())


class ActualGLibWatch(unittest.TestCase):
    def test_real_main_context_fd_watch_without_display_or_gui(self):
        import os,time
        from collections import deque
        try:from gi.repository import GLib
        except ImportError:self.skipTest("GLib unavailable")
        rd,wr=os.pipe()
        self.addCleanup(os.close,wr);self.addCleanup(os.close,rd)
        rows=deque();closed=[];actions=[];status=[]
        v=MicView(1,0,"off",False,"enable","fixture")
        class T:
            fd=rd;masks=(65,)
            def pending(self):return bool(rows)
            def event(self):
                os.read(rd,1)
                return rows.popleft()
            def close(self,*,disconnected=False):closed.append(disconnected)
        hotkey=h.NativeMicHotkey(GLib,":synthetic",lambda:v,lambda state:actions.append(state) or True,
            status.append,factory=lambda _:T(),environment={})
        self.addCleanup(hotkey.close)
        self.assertTrue(hotkey.start());self.assertEqual(actions,[])
        rows.extend([("press",900,65,100),("release",900,0,110)])
        os.write(wr,b"xy")
        context=GLib.MainContext.default();deadline=time.monotonic()+2
        while not actions and time.monotonic()<deadline:
            while context.pending():context.iteration(False)
            time.sleep(.005)
        self.assertEqual(actions,[v]);source=hotkey.source
        hotkey.close();self.assertIsNone(context.find_source_by_id(source));self.assertEqual(closed,[False])


class ActualMicCallback(unittest.TestCase):
    def make(self):
        m=NativeMicButton.__new__(NativeMicButton)
        self.view=MicView(1,0,"off",False,"enable","off")
        self.actions=[];self.allow=True;self.local=True;self.mapped=True
        m._closed=False;m.local_page=lambda:self.local;m.window=NS(get_mapped=lambda:self.mapped)
        m.state=lambda:self.view;m.allow_enable=lambda:self.allow
        m.actions={a:lambda action=a:self.actions.append(action) or True for a in ("enable","mute","mute_missing_slot")}
        m.gesture=NativeMicGesture();m.invalid_since=1.;m.muted_missing=True;m.refresh=lambda:True
        return m
    def test_actual_native_callbacks_same_view_and_enable_gate_without_focus_or_slot(self):
        m=self.make();s=m.shortcut_state();self.assertEqual(s,self.view)
        self.assertTrue(m.shortcut_toggle(s));self.assertEqual(self.actions,["enable"])
        self.assertIsNone(m.invalid_since);self.assertFalse(m.muted_missing)
        self.view=MicView(2,1,"listening",True,"mute","live")
        self.assertFalse(m.shortcut_toggle(s))
        self.allow=False
        self.assertTrue(m.shortcut_toggle(self.view),"mute is still available during native movement")
        self.view=replace(s,revision=3);self.assertIsNone(m.shortcut_state())
        self.assertFalse(m.shortcut_toggle(self.view));self.assertEqual(self.actions,["enable","mute"])
        self.allow=True;self.local=False;self.assertFalse(m.shortcut_toggle(self.view))
        self.local=True;self.mapped=False;self.assertFalse(m.shortcut_toggle(self.view))
        self.assertEqual(self.actions,["enable","mute"])
    def test_long_collapsed_off_timer_not_counted_as_live_slot_loss(self):
        m=self.make()
        with patch("desktop.native.native_mic_control.time.monotonic",return_value=100.):
            m._missing(self.view)
        self.assertIsNone(m.invalid_since);self.assertFalse(m.muted_missing)
        s=MicView(2,1,"starting",False,"mute","opening")
        with patch("desktop.native.native_mic_control.time.monotonic",return_value=120.):
            m._missing(s)
        self.assertEqual(m.invalid_since,120.);self.assertEqual(self.actions,[])
        with patch("desktop.native.native_mic_control.time.monotonic",return_value=120.74):
            m._missing(s)
        self.assertEqual(self.actions,[])
        with patch("desktop.native.native_mic_control.time.monotonic",return_value=120.76):
            m._missing(s);m._missing(s)
        self.assertEqual(self.actions,["mute_missing_slot"])


if __name__=="__main__":unittest.main()
