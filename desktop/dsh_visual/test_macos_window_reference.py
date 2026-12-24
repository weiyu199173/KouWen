"""Pure software metadata tests; no native capture, permission or device calls."""
from dataclasses import replace
from fractions import Fraction
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

from .native import Surface
from .reference_evidence import Bounds, ReferenceWindow
from .macos_window_reference import (
    check_window_geometry, WindowLocalGeometry, WindowMetadata, WindowRecord,
)


class LocalWindowGeometryContract(TestCase):
    def setUp(self):
        self.now = 100
        self.target = Surface(55, 1000, 800, 1, 22, 1000)
        self.live = Mock(side_effect=AssertionError("geometry cannot query or grant live access"))
        self.reference = ReferenceWindow(
            SimpleNamespace(task_id="synthetic-context", revision=1),
            self.target, live=self.live, clock=lambda: self.now)
        self.now = 1000
        window = WindowRecord(55, 22, 0, True, (100, 100, 400, 300))
        self.before = WindowMetadata(
            self.reference.origin, Bounds(110, 120), self.target, (0, 0, 1000, 800),
            window, (window,), "desktopIndependentWindow", (0, 0, 400, 300), 2)
        self.support = Bounds(130, 140)
        self.after = replace(self.before, span=Bounds(150, 160))

    def check(self, before=None, after=None, size=(800,600), *, support=None):
        return check_window_geometry(
            self.reference, self.before if before is None else before,
            self.support if support is None else support,
            self.after if after is None else after, size)

    def both(self, **changes):
        return replace(self.before, **changes), replace(self.after, **changes)

    def tearDown(self):
        self.live.assert_not_called()
        self.assertEqual(self.reference.ordinal,0)
        self.assertFalse(self.reference.frames or self.reference.points)

    def test_consistent_local_size_only_never_enters_original_display_ring(self):
        g = self.check()
        self.assertIs(type(g), WindowLocalGeometry)
        self.assertIs(g.origin, self.reference.origin)
        self.assertEqual(g.logical_size, (Fraction(400), Fraction(300)))
        self.assertEqual(g.pixel_size, (800,600))
        self.assertEqual(g.point_pixel_scale, Fraction(2))
        self.assertEqual(g.support, self.support)
        for name in ("png", "apply", "width", "height", "focus", "target_scope", "captured", "rect"):
            self.assertFalse(hasattr(g, name))
        for rect in [(0,0,400,300), (100,100,400,300)]:
            for scale, size in [(1, (400,300)), (1.25, (500,375)), (2, (800,600))]:
                self.assertIsNotNone(self.check(*self.both(content_rect=rect, point_pixel_scale=scale), size))

    def test_wrong_source_generation_or_replacement_origin_never_associates(self):
        other = ReferenceWindow(SimpleNamespace(task_id="synthetic-context", revision=1),
                                self.target, live=self.live, clock=lambda:self.now)
        self.assertIsNone(self.check(*self.both(origin=other.origin)))
        for changes in ({"owner":23}, {"focus":56}, {"generation":None},
                        {"generation":1001}, {"display":2}, {"width":1001}):
            self.assertIsNone(self.check(*self.both(surface=replace(self.target,**changes))))
        self.reference.close()
        self.assertIsNone(self.check())

    def test_exact_distinct_source_intervals_and_unknown_acquisition(self):
        self.assertIsNone(check_window_geometry(self.reference,self.before,None,self.after,(800,600)))
        for span in [Bounds(120,140),Bounds(130,150),Bounds(140,130),
                     Bounds(130,140,"unproven"),Bounds(True,140),Bounds(50,140)]:
            self.assertIsNone(self.check(support=span))
        for span in (Bounds(141,150), Bounds(151,1001),Bounds(140,160)):
            if span == Bounds(141,150):
                # Strictly after support, this remains locally self-consistent.
                self.assertIsNotNone(self.check(after=replace(self.after,span=span)))
            else:
                self.assertIsNone(self.check(after=replace(self.after,span=span)))
        self.assertIsNone(self.check(before=replace(self.before,span=Bounds(99,120))))

    def test_window_owner_number_and_unique_native_candidate(self):
        window=self.before.quartz
        for record in [replace(window,owner=23),replace(window,window=56),
                       replace(window,layer=1),replace(window,on_screen=1),
                       replace(window,on_screen=False),replace(window,owner=22.0),
                       replace(window,window="55"),replace(window,window=True)]:
            self.assertIsNone(self.check(*self.both(quartz=record)))
            self.assertIsNone(self.check(*self.both(shareable=(record,))))
        self.assertIsNone(self.check(*self.both(shareable=())))
        self.assertIsNone(self.check(*self.both(shareable=(window,window))))
        self.assertIsNone(self.check(*self.both(shareable=(replace(window,rect=(101,100,400,300)),))))

    def test_movement_geometry_filter_drift_or_off_display_no_mapping(self):
        w = self.before.quartz
        for rect in [(-1,100,400,300),(701,100,400,300),(100,501,400,300),
                     (100,100,0,300),(100,100,float("nan"),300)]:
            changed=replace(w,rect=rect)
            self.assertIsNone(self.check(*self.both(quartz=changed,shareable=(changed,))))
        moved=replace(w,rect=(101,100,400,300))
        self.assertIsNone(self.check(after=replace(self.after,quartz=moved,shareable=(moved,))))
        self.assertIsNone(self.check(after=replace(self.after,content_rect=(100,100,400,300))))
        self.assertIsNone(self.check(*self.both(display_rect=(-1,0,1000,800))))
        for rect in [None,(0,0,1000,800),(1,1,400,300),(0,0,400,301)]:
            self.assertIsNone(self.check(*self.both(content_rect=rect)))
        for bad in ("display",None,True):
            self.assertIsNone(self.check(*self.both(filter_kind=bad)))

    def test_raster_measured_size_exact_scale_and_budget(self):
        for scale in (None,True,"2",0,-1,float("nan"),float("inf"),1.0123):
            self.assertIsNone(self.check(*self.both(point_pixel_scale=scale)))
        self.assertIsNone(self.check(after=replace(self.after,point_pixel_scale=1)))
        for size in [(800,601),(799,600),(1000,800),(800,600.0),(True,600),(0,600)]:
            self.assertIsNone(self.check(size=size))
        self.assertIsNone(self.check(*self.both(point_pixel_scale=20),size=(8000,6000)))
