"""Pure/headless checks, NOT an actual GTK dialog or real user's gesture."""
import os
from types import SimpleNamespace
import unittest

from desktop.native.linux_parent_risk import _duration_choices,_duration_label,_event_pointer,_Pointer,_rect,_within,_retired_dialog


class LinuxNativeRiskContractTests(unittest.TestCase):
    def test_explicit_finite_duration_options_no_implicit_default(self):
        values=(60,3600,86400)
        self.assertIs(_duration_choices(values,30),values)
        for options,offer_s in (((),30),([60],30),((True,),30),((0,),30),((60,60),30),
                                ((2**53,),30),((60,),False),((60,),float("inf")),((60,),0)):
            with self.subTest(options=options,offer_s=offer_s):
                with self.assertRaises(ValueError):_duration_choices(options,offer_s)
        self.assertEqual(_duration_label(86461),"1天1分钟1秒")

    def test_native_workarea_math_rejects_missing_extent_or_overflow(self):
        geometry=_rect(SimpleNamespace(x=-20,y=0,width=1024,height=768))
        work=_rect(SimpleNamespace(x=-20,y=24,width=1024,height=744))
        self.assertTrue(_within(work,geometry))
        self.assertFalse(_within((0,0,1024,768),geometry))
        self.assertFalse(_within((0,0,1024,768),work))
        for bad in (0,-1,True,1.5):
            with self.assertRaises(ValueError):_rect(SimpleNamespace(x=0,y=0,width=bad,height=20))

    def test_exact_pointer_event_pair_values_only(self):
        window,master,source=object(),object(),object()
        def mark(at=12,w=window,m=master,s=source,x=1.,y=2.):
            return _Pointer(w,m,s,at,x,y)
        self.assertTrue(mark().same_event(mark()))
        for wrong in (mark(13),mark(w=object()),mark(m=object()),mark(s=object()),mark(x=2.)):
            self.assertFalse(mark().same_event(wrong))
        self.assertTrue(mark(13).following(mark()))
        self.assertTrue(mark(2).following(mark(0xffffffff)))
        for wrong in (mark(12),mark(11),mark(5013),mark(13,w=object()),mark(13,m=object()),mark(13,s=object())):
            self.assertFalse(wrong.following(mark()))

    def test_exact_known_intentional_dialog_retirement_only(self):
        self.assertTrue(_retired_dialog(False,False,False,None))
        for unknown in ((True,False,False,None),(None,False,False,None),(False,True,False,None),
                        (False,None,False,None),(False,False,True,None),(False,False,None,None),
                        (False,False,False,object()),(0,0,0,None)):
            self.assertFalse(_retired_dialog(*unknown))

    def test_headless_gdk_event_without_actual_window_is_never_pointer_identity(self):
        if os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"):
            self.skipTest("headless GI introspection only")
        try:
            import gi
            gi.require_version("Gdk","3.0")
            from gi.repository import Gdk
        except (ImportError,ValueError):
            self.skipTest("system Gdk 3 unavailable")
        # Construct an event object only; never initialize/open a native
        # window or inject an event into any display, real or virtual.
        ev=Gdk.Event.new(Gdk.EventType.BUTTON_PRESS)
        self.assertIsNone(_event_pointer(Gdk,ev,Gdk.EventType.BUTTON_PRESS,None))
        ev.send_event=1
        self.assertIsNone(_event_pointer(Gdk,ev,Gdk.EventType.BUTTON_PRESS,None))
        self.assertIsNone(_event_pointer(Gdk,object(),Gdk.EventType.BUTTON_PRESS,None))
