"""Actual libcairo/CPython ABI and original runner with local software doubles.

No display connection, GDK window creation, real Gtk server or synthesized input.
"""
import ctypes as C
from contextlib import ExitStack, redirect_stdout, redirect_stderr
from io import StringIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

from desktop.native import gdk_input_region_trial as trial
from desktop.native import linux_overlay as overlay
from desktop.native import test_linux_drag_stability as harness
from desktop.native.test_linux_native_pin import LargeRunner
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

    def run_native(self, scenario, abi, *, read_shape=None, expected_error=None, actual_server=None):
        # Actual integrated _run from the formal carrier. Only this test's
        # owned GTK/winptr/display are substituted; Cairo and all geometry,
        # native region selection and callback logic run unchanged.
        original=overlay._run
        caps=[];windows=[];shapes=[]
        def wrapped(server,gdk,glib,gtk,web,disp,screen):
            factory=gtk.Window
            def window_factory(**kw):
                w=factory(**kw);w.fake_ptr=14;w.disp=disp;disp.owner=w;windows.append(w)
                return w
            gtk.Window=window_factory;disp.fake_ptr=12
            disp.error_trap_push=lambda:None;disp.error_trap_pop=lambda:0
            cap=trial.GdkRegionTrial(abi,OwnedWindow,NS);caps.append(cap)
            return original(actual_server or server,gdk,glib,gtk,web,disp,screen,gdk_region=cap)
        def read(_self,xid):
            shapes.append(_self)
            return (read_shape or abi.get_rows)(xid)
        with (patch.object(overlay,'_run',side_effect=wrapped),patch.object(harness,'_Window',OwnedWindow),
              patch.object(harness._Shape,'own_region_rows',read,create=True)):
            if expected_error:
                with self.assertRaisesRegex(RuntimeError,expected_error):LargeRunner(scenario)
            else:LargeRunner(scenario)
        self.assertTrue(caps[0].retired)
        self.assertTrue(windows[0].dead)
        self.assertTrue(shapes)
        self.assertTrue(all(not q.rows for q in shapes)) # no direct Xext writer
        return windows[0]

    def test_formal_native_gdk_single_writer_exact_regions_and_repeat_drag(self):
        abi=FakeABI();last_reported=[None]
        def ack(r):
            for _ in range(6):
                anchor=r.view.anchors[-1]
                if anchor[0]==last_reported[0] and r.requested_box()==r.box:break
                # A same-box reflow still needs the real current serial
                # acknowledgement; matching coordinates are not an ACK.
                r.acknowledge(anchor);last_reported[0]=anchor[0]
            self.assertEqual(r.requested_box(),r.box)
            self.assertEqual(r.view.anchors[-1][0],last_reported[0])
        def scenario(r):
            r.startup();last_reported[0]=r.view.anchors[-1][0]
            self.assertEqual(r.shape.rows,[]) # never use old direct Xext writer
            self.assertEqual(abi.applied[0],set())
            self.assertEqual(abi.applied[-1],exact_pixels([tuple(r.box)+(min(r.ORB)/2,)]))
            self.assertEqual(r.center(),(720,464))
            previous=r.window.xy
            r.pointer('begin',1,720,464);r.pointer('move',1,720,463)
            self.assertLessEqual(abs(r.window.xy[1]-previous[1]),2)
            ack(r)
            r.pointer('move',1,720,250);ack(r)
            self.assertEqual(r.center(),(720,250))
            before=r.center();origin=r.window.xy
            r.pointer('end',1,*before);q=r.requested_box()
            self.assertEqual((origin[0]+(q[0]+q[2])/2,origin[1]+(q[1]+q[3])/2),before)
            # A second gesture can arrive before the retained same-pin
            # release reflow ACK. It may move only once that actual ACK
            # has been received; stale end from gesture one has no effect.
            waiting=r.view.anchors[-1][0]!=last_reported[0]
            r.pointer('begin',2,*before);r.pointer('end',1,*before)
            r.pointer('move',2,720,280)
            if waiting:self.assertEqual(r.center(),before)
            ack(r)
            self.assertEqual(r.center(),(720,280))
            r.pointer('end',2,720,280);ack(r)
            self.assertEqual(r.shape.rows,[])
            # Real original local row: same visible ball and two controls,
            # transparent inter-control/outer regions remain excluded.
            extra=[(10,10,40,40,9),(45,10,75,40,9)]
            r.layout(r.view.anchors[-1][0],list(r.box),extra)
            self.assertEqual(abi.applied[-1],exact_pixels([tuple(r.box)+(min(r.ORB)/2,),*extra]))
            self.assertNotIn((42,20),abi.applied[-1])
            r.window.gdk_scale=2;r.window.callbacks['notify::scale-factor']()
            self.assertTrue(r.window.dead)
            self.assertEqual(abi.applied[-1],set())
            self.assertEqual(r.shape.rows,[])
        self.run_native(scenario,abi,expected_error='GDK 点击区域未核实')

    def test_formal_native_gdk_wrong_initial_readback_closes_before_reveal(self):
        abi=FakeABI()
        def read(xid):return abi.get_rows(xid)+[(0,0,1,1)]
        window=self.run_native(lambda _r:self.fail('unverified startup mapped'),abi,
            read_shape=read,expected_error='GDK 点击区域未核实')
        self.assertEqual(window.opacity,0)
        self.assertEqual(abi.applied,[set()])

    def test_formal_native_unknown_current_region_retires_no_fallback(self):
        abi=FakeABI();bad=[False]
        def read(xid):return abi.get_rows(xid)+([(0,0,1,1)] if bad[0] else [])
        def scenario(r):
            r.startup();bad[0]=True
            r.layout(r.view.anchors[-1][0],list(r.box),[(10,10,40,40,9)])
            self.assertTrue(r.window.dead)
            moves=len(r.window.moves);writes=len(abi.applied)
            r.pointer('begin',1,*r.center());r.pointer('move',1,720,250)
            self.assertEqual(len(r.window.moves),moves)
            self.assertEqual(len(abi.applied),writes)
            self.assertFalse(r.shape.rows)
        self.run_native(scenario,abi,read_shape=read,expected_error='GDK 点击区域未核实')

    def test_formal_native_unknown_scale_query_retires_without_old_hits(self):
        abi=FakeABI()
        def scenario(r):
            r.startup()
            def unknown():raise RuntimeError('fictional scale unavailable')
            r.view.get_scale_factor=unknown
            r.layout(r.view.anchors[-1][0],list(r.box))
            self.assertTrue(r.window.dead)
            self.assertEqual(abi.applied[-1],set())
            self.assertEqual(r.shape.rows,[])
        self.run_native(scenario,abi,expected_error='GDK 点击区域未核实')

    def test_actual_original_host_shuts_down_on_failed_gdk_admission(self):
        from desktop.assistant import Assistant
        from desktop.host import Host,make_server,serve_native
        abi=FakeABI()
        with TemporaryDirectory() as d:
            core=Host(Assistant(Path(d)/'fictional.sqlite3'))
            with make_server(core) as server:
                # Genuine original server/Host shutdown, no task/audio/API.
                def runner(s):
                    return self.run_native(lambda _r:self.fail('unverified startup mapped'),abi,
                        read_shape=lambda xid:abi.get_rows(xid)+[(0,0,1,1)],actual_server=s)
                with self.assertRaisesRegex(RuntimeError,'GDK 点击区域未核实'):
                    serve_native(server,runner)
                self.assertTrue(core._closing)
                self.assertIsNone(core._dsh_task)
                self.assertEqual(abi.applied,[set()])

    def test_explicit_production_cli_selects_gdk_not_offline_or_fallback(self):
        from desktop.qa import native_official_companion_text as cli
        with patch('sys.argv',['launcher','--verify-local-assets','--appimage','/fictional-image','--orb-input-region','gdk']), \
             patch.object(cli,'_image_issue',side_effect=AssertionError('must reject before artifact or GUI')), \
             redirect_stderr(StringIO()) as err:
            self.assertEqual(cli.main(),2)
            self.assertIn('离线资产核验不会选择',err.getvalue())
        with patch.object(cli,'_prepare_native',return_value='original') as default, \
             patch.object(overlay,'prepare_startup',return_value='gdk') as prep:
            self.assertEqual(cli._prepare_paired_native('xshape'),'original')
            default.assert_called_once_with();prep.assert_not_called()
            self.assertEqual(cli._prepare_paired_native('gdk'),'gdk')
            prep.assert_called_once_with(input_region='gdk')
            with self.assertRaises(RuntimeError):cli._prepare_paired_native('unexpected')

    def test_formal_high_voice_launcher_refuses_gdk_before_official_app_if_unknown(self):
        from desktop.qa import native_official_companion_text as cli
        from desktop.pet import three_renderer
        with TemporaryDirectory() as td:
            root=Path(td).resolve();profile=root/'fictional-profile';profile.mkdir()
            runtime=root/'runtime';runtime.mkdir();data=root/'data';data.mkdir()
            args=['launcher','--confirmed-one-official-voice-preview','--appimage',str(root/'fictional-image'),
                  '--official-dsh-home',str(profile),'--existing-official-app-normally-exited',
                  '--orb-renderer','three','--three-archive',str(root/'fictional-r180'),
                  '--orb-quality','high','--orb-input-region','gdk']
            with ExitStack() as stack:
                stack.enter_context(patch('sys.argv',args))
                stack.enter_context(patch.dict(os.environ,{'XDG_RUNTIME_DIR':str(runtime),
                    'XDG_DATA_HOME':str(data),'WAYLAND_DISPLAY':'fictional'},clear=True))
                stack.enter_context(patch.object(cli,'_image_issue',return_value=None))
                # This is only argument/launch ordering evidence, not a real
                # Three resource or a DSH app. Original web assets are read.
                plan=stack.enter_context(patch.object(three_renderer,'prepare_paired_three_assets',return_value=object()))
                stack.enter_context(patch.object(cli.subprocess,'run'))
                stack.enter_context(patch.object(cli.subprocess,'Popen',side_effect=AssertionError('official App forbidden')))
                prep=stack.enter_context(patch.object(overlay,'prepare_startup',side_effect=RuntimeError('unknown ABI')))
                default=stack.enter_context(patch.object(cli,'_prepare_native',side_effect=AssertionError('fallback forbidden')))
                stack.enter_context(patch.object(cli,'capture_desktop_profile',side_effect=AssertionError('profile forbidden')))
                stack.enter_context(redirect_stdout(StringIO()))
                err=stack.enter_context(redirect_stderr(StringIO()))
                self.assertEqual(cli.main(),2)
                plan.assert_called_once_with(root/'fictional-r180',quality='high')
                prep.assert_called_once_with(input_region='gdk');default.assert_not_called()
                self.assertIn('未自动切换后端',err.getvalue())
                self.assertEqual(list(runtime.iterdir()),[])


if __name__=='__main__':unittest.main()
