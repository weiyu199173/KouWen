"""Actual libcairo/CPython ABI and original runner with local software doubles.

No display connection, GDK window creation, real Gtk server or synthesized input.
"""
import ctypes as C
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

from desktop.native import gdk_input_region_trial as trial
from desktop.native import linux_overlay as overlay
from desktop.native import test_linux_drag_stability as harness
from desktop.native.test_linux_native_pin import LargeRunner
from desktop.native.orb_hit_diagnostics import HitDiagnostics
from desktop.native.x11_pet_shape import bind, spans
from desktop.native import x11_pet_shape as xshape


class RegionProof:
    def __init__(self):
        lib = C.CDLL('libcairo.so.2')
        self.regions = trial.RegionABI()
        self.contains = bind(lib, 'cairo_region_contains_point', C.c_int,
                             [C.c_void_p, C.c_int, C.c_int])
        self.is_empty = bind(lib, 'cairo_region_is_empty', C.c_int, [C.c_void_p])
        self.count = bind(lib, 'cairo_region_num_rectangles', C.c_int, [C.c_void_p])
        self.rectangle = bind(lib, 'cairo_region_get_rectangle', None,
                              [C.c_void_p, C.c_int, C.POINTER(trial._Rectangle)])

    def cells(self, ptr):
        rows = set()
        for i in range(self.count(ptr)):
            rect = trial._Rectangle()
            self.rectangle(ptr, i, C.byref(rect))
            rows.update((x,y) for x in range(rect.x,rect.x+rect.width)
                        for y in range(rect.y,rect.y+rect.height))
        return rows


class OwnedWindow(harness._Window):
    def __init__(self):
        super().__init__()
        self.gdk_scale=1;self.dead=False;self.callbacks={}
    def get_scale_factor(self):return self.gdk_scale
    def has_native(self):return True
    def is_destroyed(self):return self.dead
    def get_display(self):return self.disp
    @staticmethod
    def lookup_for_display(disp,xid):return disp.owner
    def destroy(self):self.dead=True
    def connect(self,name,fn):self.callbacks[name]=fn;return len(self.callbacks)


class FakeABI:
    """Cairo regions are real; GdkWindow pointer operations are replaced."""
    def __init__(self):
        self.proof=RegionProof();self.region=self.proof.regions.region;self.matches=self.proof.regions.matches
        self.lookup_value=14;self.xid_value=9;self.display_value=12
        self.dead=0;self.gdk_scale=1;self.applied=[]
    def pointer(self,obj):return obj.fake_ptr
    def lookup(self,display,xid):return self.lookup_value
    def xid(self,ptr):return self.xid_value
    def display(self,ptr):return self.display_value
    def destroyed(self,ptr):return self.dead
    def scale(self,ptr):return self.gdk_scale
    def apply(self,ptr,region,x,y):
        if (ptr,x,y)!=(14,0,0) or not region:raise AssertionError('wrong own window or NULL region')
        self.observed=[]
        for i in range(self.proof.count(region)):
            rect=trial._Rectangle()
            self.proof.rectangle(region,i,C.byref(rect))
            self.observed.append((rect.x,rect.y,rect.width,rect.height))
        self.applied.append(self.proof.cells(region))
    def get_rows(self,xid):
        if xid!=9:raise AssertionError('wrong XID')
        return self.observed


def exact_pixels(areas):
    return {(x,y) for l,t,w,h in spans(areas,1) for x in range(l,l+w) for y in range(t,t+h)}


def owner(abi=None):
    abi=abi or FakeABI()
    window=OwnedWindow();window.fake_ptr=14
    events=[];disp=NS(owner=window,fake_ptr=12,
                       error_trap_push=lambda:events.append('push'),
                       error_trap_pop=lambda:(events.append('pop'),0)[1],
                       sync=lambda:events.append('sync'))
    window.disp=disp
    view=NS(get_scale_factor=lambda:1)
    cap=trial.GdkRegionTrial(abi,OwnedWindow,NS);server=NS();cap.authorize(server)
    return cap,server,window,view,disp,abi,events


class GdkTrialTests(unittest.TestCase):
    def test_actual_libcairo_region_is_exact_original_scale_one_pixel_union(self):
        p=RegionProof()
        for areas in ((),[(196,348,374,490,71)],
                      [(196,348,374,490,71),(210,330,239,356,12),(10,70,210,125,14)],
                      [(1.3,2.9,3.7,5.1,0.5),(2,3,7,10,1)]):
            expected=exact_pixels(areas)
            with p.regions.region(spans(areas,1)) as region:
                self.assertTrue(region)  # empty must be non-NULL
                self.assertEqual(p.cells(region),expected)
                self.assertEqual(bool(p.is_empty(region)),not expected)
                for x,y in ((0,0),(198,350),(285,418),(390,500),(20,71),(3,4)):
                    self.assertEqual(bool(p.contains(region,x,y)),(x,y) in expected)

    def test_actual_pygobject_capsule_abi_without_any_gdk_window(self):
        try:
            import gi
            from gi.repository import GObject
        except ImportError:self.skipTest('system PyGObject not available')
        if gi.__version__ not in trial.VERSIONS:self.skipTest('unverified PyGObject ABI')
        cap=trial.prepare()
        obj=GObject.Object()
        self.assertTrue(cap.abi.pointer(obj))
        with self.assertRaises(RuntimeError):cap.abi.pointer(NS(__gpointer__=object()))
        self.assertIsNone(cap.owner)

    def test_exact_owned_current_window_and_xid_display_pointer_crosschecks(self):
        for altered in ('python_lookup','python_window','c_lookup','c_xid','c_display','c_destroyed'):
            cap,server,win,view,disp,abi,_=owner()
            cap.bind(server,win,view,win,disp,9,abi.get_rows)
            if altered=='python_lookup':disp.owner=OwnedWindow()
            elif altered=='python_window':win.get_window=lambda:OwnedWindow()
            elif altered=='c_lookup':abi.lookup_value=88
            elif altered=='c_xid':abi.xid_value=88
            elif altered=='c_display':abi.display_value=88
            else:abi.dead=1
            with self.subTest(altered=altered):
                with self.assertRaises(RuntimeError):cap.set([(10,10,90,90,40)])
                self.assertEqual(abi.applied,[])
        cap,server,win,view,disp,abi,_=owner()
        with self.assertRaises(RuntimeError):cap.bind(NS(),win,view,win,disp,9,abi.get_rows)

    def test_scale_change_explicitly_empties_own_region_retires_and_never_reopens(self):
        for which in ('requested','native','view','c_abi','bool'):
            cap,server,win,view,disp,abi,events=owner();cap.bind(server,win,view,win,disp,9,abi.get_rows)
            areas=[(20,20,80,80,30)];cap.set(areas)
            self.assertEqual(abi.applied[-1],exact_pixels(areas))
            s=1
            if which=='requested':s=2
            if which=='native':win.gdk_scale=2
            if which=='view':view.get_scale_factor=lambda:None
            if which=='c_abi':abi.gdk_scale=2
            if which=='bool':s=True
            with self.subTest(which=which):
                with self.assertRaises(RuntimeError):cap.set(areas,s)
                self.assertTrue(cap.retired);self.assertEqual(abi.applied[-1],set())
                with self.assertRaises(RuntimeError):cap.set(areas)
                self.assertEqual(events,['push','sync','pop']*2)

    def test_actual_cairo_readback_union_rejects_widened_or_missing_pixels(self):
        abi=FakeABI();cap,server,win,view,disp,abi,_=owner(abi)
        cap.bind(server,win,view,win,disp,9,lambda xid:abi.get_rows(xid)+[(1,1,1,1)])
        with self.assertRaisesRegex(RuntimeError,'raster unconfirmed'):cap.set(())
        with abi.region([(2,2,3,1),(2,3,3,1)]) as region:
            self.assertTrue(abi.matches([(2,2,3,2)],[(2,2,3,1),(2,3,3,1)]))
            self.assertFalse(abi.matches([(2,2,3,2)],[(2,2,3,1)]))

    def test_private_own_xshape_readback_abi_bounded_and_freed(self):
        # Actual ctypes ABI, synthetic own XID and returned rectangles only.
        class Fn:
            def __init__(self,f):self.f=f
            def __call__(self,*args):return self.f(*args)
        obj=object.__new__(xshape.InputShape);obj.display=12
        rows=(xshape.Rect*2)(xshape.Rect(1,2,3,4),xshape.Rect(10,11,1,1))
        p=C.cast(rows,C.POINTER(xshape.Rect));calls=[]
        def make(count,ptr):
            def get(d,xid,kind,out,ordering):
                calls.append((d,xid,kind))
                C.cast(out,C.POINTER(C.c_int)).contents.value=count
                return ptr
            return NS(XShapeGetRectangles=Fn(get),XFree=Fn(lambda ptr:calls.append('freed')))
        with patch.object(C,'CDLL',return_value=make(2,p)):
            self.assertEqual(obj.own_region_rows(9),[(1,2,3,4),(10,11,1,1)])
        self.assertEqual(calls,[(12,9,2),'freed'])
        for count,ptr in ((-1,p),(65536,p),(1,None)):
            with patch.object(C,'CDLL',return_value=make(count,ptr)):
                with self.assertRaises(RuntimeError):obj.own_region_rows(9)
        rows[0].x=-1
        with patch.object(C,'CDLL',return_value=make(1,p)):
            with self.assertRaises(RuntimeError):obj.own_region_rows(9)
        with patch.object(C,'CDLL',return_value=make(0,None)):
            self.assertEqual(obj.own_region_rows(9),[])

    def test_gdk_error_trap_unknown_not_accepted_as_success(self):
        cap,server,win,view,disp,abi,_=owner();cap.bind(server,win,view,win,disp,9,abi.get_rows)
        disp.error_trap_pop=lambda:3
        with self.assertRaisesRegex(RuntimeError,'unconfirmed'):cap.set(())
        self.assertEqual(abi.applied,[set()])

    def test_original_native_runner_gdk_trial_only_one_writer_and_unchanged_drag(self):
        original=overlay._run
        abi=FakeABI();rows=[];p=HitDiagnostics(False,emit=rows.append)
        def wrapped(server,gdk,glib,gtk,web,disp,screen):
            # The original runner creates the only window, no foreign target.
            factory=gtk.Window
            def window_factory(**kw):
                w=factory(**kw);w.fake_ptr=14;w.disp=disp;disp.owner=w
                return w
            gtk.Window=window_factory;disp.fake_ptr=12
            disp.error_trap_push=lambda:None;disp.error_trap_pop=lambda:0
            cap=trial.GdkRegionTrial(abi,OwnedWindow,NS);cap.authorize(server)
            server.orb_hit_diagnostics=p;server._orb_hit_gdk_region=cap
            return original(server,gdk,glib,gtk,web,disp,screen)
        def scenario(r):
            r.startup()
            self.assertEqual(r.shape.rows,[]) # never uses Xext writer
            self.assertEqual(abi.applied[0],set())
            self.assertEqual(abi.applied[-1],exact_pixels([tuple(r.box)+(min(r.ORB)/2,)]))
            r.pointer('begin',1,720,464);r.pointer('move',1,720,250)
            for _ in range(5):
                if r.requested_box()==r.box:break
                r.acknowledge()
            r.pointer('end',1,720,250)
            self.assertEqual(r.shape.rows,[])
            r.window.gdk_scale=2;r.window.callbacks['notify::scale-factor']()
            self.assertTrue(r.window.dead);self.assertEqual(abi.applied[-1],set())
            self.assertEqual(r.shape.rows,[])
        with (patch.object(overlay,'_run',side_effect=wrapped),patch.object(harness,'_Window',OwnedWindow),
              patch.object(harness._Shape,'input_rectangle_count',lambda _self,_xid:83,create=True),
              patch.object(harness._Shape,'own_region_rows',lambda _self,xid:abi.get_rows(xid),create=True)):
            with self.assertRaisesRegex(RuntimeError,'GDK 点击区域未核实'):LargeRunner(scenario)
        self.assertEqual(p.counts['native_begin_accepted'],1)
        self.assertEqual(p.counts['native_end_accepted'],1)
        self.assertEqual(p.counts['own_redraw_requested'],0)

    def test_flags_exclusive_and_require_explicit_read_only_diagnostics(self):
        from desktop.qa import native_three_orb_preview as cli
        base=['preview','--renderer','canvas2d']
        for flags in (['--hit-diagnostics-gdk-region'],
                      ['--confirmed-read-only-orb-preview','--hit-diagnostics-gdk-region'],
                      ['--confirmed-read-only-orb-preview','--hit-diagnostics',
                       '--hit-diagnostics-gdk-region','--hit-diagnostics-redraw']):
            with patch('sys.argv',base+flags),patch.object(cli,'prepare_startup',side_effect=AssertionError('must reject before GUI')):
                self.assertEqual(cli.main(),2)


if __name__=='__main__':unittest.main()
