"""Strict sampled source-clock bounds, no real window/device."""
import ctypes as C
import time
from threading import RLock
import unittest
from unittest.mock import Mock

from desktop.dsh_visual.native import Surface
from desktop.dsh_visual.point_sources import BoardSource
from desktop.dsh_visual.reference_evidence import Bounds
from desktop.dsh_visual.source_ticks import SourceTick32
from desktop.qa.owned_x11_point_clock import OwnedX11Pointer
from desktop.qa.owned_xvfb_window import Window


class TickContract(unittest.TestCase):
    def setUp(self):
        self.owner=object()
        self.board=BoardSource(Surface(55,80,40,1,12,4),owner=self.owner)
        self.clock=SourceTick32(self.board,self.owner)
        self.base=time.monotonic_ns()-500_000_000

    def span(self,ms):
        lo=self.base+ms*1_000_000
        return Bounds(lo,lo+300_000)

    def test_strict_inside_wrap_no_current_time_or_equal_probe(self):
        a,b=self.span(0),self.span(18)
        self.assertTrue(self.clock.mark(0xfffffff8,a))
        self.assertTrue(self.clock.mark(10,b))
        value=self.clock.inside(1)
        self.assertEqual(value,.009)
        self.assertEqual(self.board.clock.bound(value),Bounds(a.lo,b.hi))
        for stamp in (0,0xfffffff8,10,11,0xfffffff7,True,-1,2**32):
            with self.subTest(stamp=stamp):self.assertIsNone(self.clock.inside(stamp))

    def test_reject_duplicate_backwards_inconsistent_epoch_or_bad_host_bound(self):
        self.assertTrue(self.clock.mark(200,self.span(0)))
        for stamp,span in ((200,self.span(1)),(199,self.span(2)),(900,self.span(2)),
                           (201,self.span(50)),(True,self.span(1)),(201,Bounds(5,4)),
                           (201,Bounds(self.base+1_000_000,self.base+2_000_000,"other"))):
            self.assertFalse(self.clock.mark(stamp,span))
        self.assertTrue(self.clock.mark(220,self.span(20)))
        self.assertEqual(self.clock.inside(210),.01)
        self.board.retire()
        self.assertIsNone(self.clock.inside(210))
        self.assertFalse(self.clock.mark(240,self.span(40)))

    def test_no_old_slice_or_long_bracket_extrapolation(self):
        self.assertTrue(self.clock.mark(100,self.span(0)))
        self.assertTrue(self.clock.mark(140,self.span(40)))
        self.assertIsNotNone(self.clock.inside(120))
        self.assertTrue(self.clock.mark(180,self.span(80)))
        self.assertIsNone(self.clock.inside(120))
        self.assertTrue(self.clock.mark(330,self.span(230)))
        self.assertIsNone(self.clock.inside(250))
        with self.assertRaises(ValueError):SourceTick32(self.board,object())

    def test_reader_uses_existing_native_event_storage_abi(self):
        from desktop.qa.owned_x11_point_clock import _Event as PointerEvent
        from desktop.qa.owned_xvfb_window import _Event as WindowEvent
        self.assertEqual(C.sizeof(PointerEvent),C.sizeof(WindowEvent))
        self.assertEqual(C.alignment(PointerEvent),C.alignment(WindowEvent))
        raw=WindowEvent()
        raw.type=28
        self.assertEqual(PointerEvent.from_buffer_copy(raw).property.type,28)

    def test_foreign_or_unverified_fixture_refuses_before_any_pointer_connection(self):
        with self.assertRaises(ValueError):OwnedX11Pointer(object(),self.board)
        window=object.__new__(Window)
        window.lock=RLock()
        window.sample=Mock(side_effect=PermissionError("unverified private target"))
        window.open=Mock()
        board=BoardSource(self.board.surface,owner=window)
        with self.assertRaises(PermissionError):OwnedX11Pointer(window,board)
        window.open.assert_not_called()
