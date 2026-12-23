"""Only own generated SVG pixels are rendered; no desktop/server/device test."""
import ctypes as C
import ctypes.util
import os
from pathlib import Path
import shutil
import subprocess
import unittest

from unittest.mock import patch

from desktop.qa.takeover_halo_native import html,UnlockedSession,gnome_xwayland_session
from desktop.qa.takeover_demo_clock import stage_at, validate_window


class DemoDocument(unittest.TestCase):
    def test_demo_loader_has_no_network_or_real_control_surface(self):
        doc = html("/* local renderer */", "acting", False)
        self.assertIn("default-src 'none'", doc)
        self.assertIn("connect-src 'none'", doc)
        self.assertIn("效果演示 / 未接管", doc)
        self.assertIn("pointer-events:none", doc)
        self.assertIn("paintFrame(frame", doc)
        self.assertIn('let phase = "acting"', doc)
        self.assertIn('sharedFixture = false', doc)
        shared = html("/* local renderer */", "acting", False, True)
        self.assertIn('sharedFixture = true', shared)
        self.assertIn('playing=!sharedFixture',shared)
        self.assertIn('if(document.hidden)return',shared)
        self.assertIn('if(!playing)return',shared)
        self.assertLess(shared.index('prepareFrame?.('),shared.index('if(!playing)return'))
        self.assertNotIn('1000/24',shared)
        self.assertIn("['listening','acting','waiting','paused'].includes(value)", shared)
        self.assertNotIn("getDisplayMedia", doc)
        self.assertNotIn("getUserMedia", doc)
        for source, phase, reduced in (("</SCRIPT>", "acting", False), ("", "real", False), ("", "acting", 1)):
            with self.assertRaises(ValueError):
                html(source, phase, reduced)
        with self.assertRaises(ValueError):
            html("", "acting", False, 1)

    def test_common_clock_has_exact_fail_closed_boundaries(self):
        for elapsed,phase in [(-.01,None),(0,"listening"),(2.99,"listening"),(3,"acting"),
                              (11,"waiting"),(14,"paused"),(16,"acting"),(17.99,"acting"),(18,None),(22,None)]:
            self.assertEqual(stage_at(100,18,100+elapsed),phase)
        for elapsed,phase in [(0,"listening"),(6,"acting"),(22,"waiting"),(28,"paused"),(32,"acting"),(36,None)]:
            self.assertEqual(stage_at(100,36,100+elapsed),phase)
        self.assertEqual(validate_window(105,18,100),123)
        for inputs in [(109,18,100),(82,18,100),(float("inf"),18,100),
                       (float("nan"),18,100),(100,46,100),(100,True,100),(100,18,-1)]:
            with self.assertRaises(ValueError):
                validate_window(*inputs)


    @unittest.skipUnless(shutil.which("node"),"need Node for exact native page callback proof")
    def test_exact_page_prewarms_without_paint_and_follows_raf_then_reduced(self):
        source=html("", "acting", False, True).split("<script>",1)[1].split("</script>",1)[0]
        # Actual isolated page script, mock DOM/renderer/clock, no WebKit or devices.
        js=r"""
const assert=require('node:assert/strict');
let n=0, raf=new Map(), listeners={}, events=[], painted=[], prepared=[];
let motion={matches:false, addEventListener:(name,fn)=>listeners.motion=fn};
Object.assign(globalThis,{window:globalThis,innerWidth:960,innerHeight:540,devicePixelRatio:1,
  matchMedia:()=>motion, document:{hidden:false,getElementById:()=>({}),
    addEventListener:(name,fn)=>listeners[name]=fn},
  addEventListener:(name,fn)=>listeners[name]=fn,
  requestAnimationFrame:fn=>{raf.set(++n,fn);return n},
  cancelAnimationFrame:id=>raf.delete(id),
  webkit:{messageHandlers:{haloReady:{postMessage:v=>events.push(v)}}},
  XukongTakeoverHaloDemo:{prepareFrame:(c,w,h,d)=>prepared.push([w,h,d]),
    paintFrame:(c,w,h,time,phase,reduced)=>painted.push([time,phase,reduced])}});
eval(require('node:fs').readFileSync(0,'utf8'));
function step(t){assert.equal(raf.size,1);const a=[...raf.values()];raf.clear();a[0](t)}
step(0);assert.deepEqual(prepared,[[960,540,1]]);assert.equal(painted.length,0);assert.equal(raf.size,0);
setDemoFixtureStage('real-operation');assert.equal(raf.size,0);
setDemoFixtureStage('listening');
for(let i=1;i<=64;i++)step(i*1000/60);
assert.equal(painted.length,64);assert.equal(prepared.length,1);
assert(events.some(v=>v.includes('demoPhase')&&v.includes('listening')));
let report=events.filter(s=>s.startsWith('{')).map(JSON.parse).find(v=>'frames' in v);
assert(report.frames>=59&&report.frames<=61&&report.ms>=1000);
setDemoFixtureStage('acting');step(1100);assert.equal(painted.at(-1)[1],'acting');
motion.matches=true;listeners.motion();step(1117);assert.equal(raf.size,0);assert.equal(painted.at(-1)[2],true);
setDemoFixtureStage('paused');step(1134);assert.equal(raf.size,0);
innerWidth=961;listeners.resize();step(1151);assert.equal(prepared.length,2);
document.hidden=true;listeners.visibilitychange();assert.equal(raf.size,0);
"""
        subprocess.run(["node","-e",js],input=source,text=True,check=True,timeout=10)


class LockGuard(unittest.TestCase):
    class SignalSource:
        def __init__(self):self.callbacks={}
        def connect(self,name,callback):self.callbacks[name]=callback;return name
        def disconnect(self,name):self.callbacks.pop(name)
        def emit(self,name,*args):self.callbacks[name](self,*args)

    class Variant:
        def __init__(self,value):self.value=value
        def unpack(self):return self.value

    class Connection(SignalSource):
        closed=False
        def is_closed(self):return self.closed

    class Proxy(SignalSource):
        def __init__(self,owner=":1.fixture",active=(False,)):
            super().__init__();self.owner=owner;self.active=active;self.connection=LockGuard.Connection()
            self.requests=[]
        def get_name_owner(self):return self.owner
        def get_connection(self):return self.connection
        def call_sync(self,method,params,flags,timeout,cancellable):
            self.requests.append((method,timeout))
            return LockGuard.Variant(self.active)

    def test_requires_current_unlocked_gnome_wayland_session(self):
        with patch.dict(os.environ,{"XDG_SESSION_TYPE":"wayland","XDG_CURRENT_DESKTOP":"ubuntu:GNOME"},clear=True):
            self.assertTrue(gnome_xwayland_session())
        for session,desk in [("x11","GNOME"),("wayland","KDE"),("wayland","")]:
            with patch.dict(os.environ,{"XDG_SESSION_TYPE":session,"XDG_CURRENT_DESKTOP":desk},clear=True):
                self.assertFalse(gnome_xwayland_session())
        for owner,active in [(None,(False,)),(":1.fixture",(True,)),(":1.fixture",(0,)),(":1.fixture",())]:
            p=self.Proxy(owner,active)
            with self.assertRaises(RuntimeError):UnlockedSession(p,0,lambda *_:None)
            self.assertFalse(p.callbacks)
            self.assertFalse(p.connection.callbacks)

    def test_lock_owner_change_and_bus_loss_stop_once_no_unlock_or_retry(self):
        for kind in ("lock","owner","bus","malformed"):
            p=self.Proxy()
            reasons=[]
            lease=UnlockedSession(p,0,reasons.append)
            self.assertTrue(lease.live())
            p.emit("g-signal",p.owner,"ActiveChanged",self.Variant((False,)))
            self.assertFalse(reasons)
            if kind=="lock":p.emit("g-signal",p.owner,"ActiveChanged",self.Variant((True,)))
            if kind=="owner":p.owner=":1.replacement";p.emit("notify::g-name-owner")
            if kind=="bus":p.connection.closed=True;p.connection.emit("closed")
            if kind=="malformed":p.emit("g-signal",p.owner,"ActiveChanged",self.Variant(()))
            self.assertEqual(len(reasons),1)
            self.assertFalse(lease.live())
            with self.assertRaises(RuntimeError):lease.verify()
            p.emit("g-signal",p.owner,"ActiveChanged",self.Variant((False,)))
            self.assertEqual(len(reasons),1)
            self.assertEqual(p.requests,[("GetActive",500)])
            lease.close()
            self.assertFalse(p.callbacks);self.assertFalse(p.connection.callbacks)


@unittest.skipUnless(shutil.which("node") and all(ctypes.util.find_library(n)
                     for n in ("rsvg-2", "cairo", "gobject-2.0")), "need Node/librsvg/Cairo for synthetic pixel proof")
class SyntheticPixels(unittest.TestCase):
    def test_center_is_clear_in_actual_raster_at_multiple_frames(self):
        # librsvg renders our own bounded SVG, not an image of underlying apps.
        ptr = C.c_void_p
        def bind(lib, name, result, args):
            fun = getattr(lib, name)
            fun.restype, fun.argtypes = result, args
            return fun
        r, c, g = (C.CDLL(ctypes.util.find_library(n)) for n in ("rsvg-2", "cairo", "gobject-2.0"))

        class Rect(C.Structure):
            _fields_ = [(n, C.c_double) for n in ("x", "y", "w", "h")]

        new = bind(r, "rsvg_handle_new_from_data", ptr, [C.c_char_p, C.c_size_t, C.POINTER(ptr)])
        try:
            render = bind(r, "rsvg_handle_render_document", C.c_int, [ptr, ptr, C.POINTER(Rect), C.POINTER(ptr)])
        except AttributeError:
            self.skipTest("librsvg does not support render_document")
        surface = bind(c, "cairo_image_surface_create", ptr, [C.c_int, C.c_int, C.c_int])
        context = bind(c, "cairo_create", ptr, [ptr])
        flush = bind(c, "cairo_surface_flush", None, [ptr])
        data = bind(c, "cairo_image_surface_get_data", ptr, [ptr])
        stride = bind(c, "cairo_image_surface_get_stride", C.c_int, [ptr])
        destroy = bind(c, "cairo_destroy", None, [ptr])
        sdestroy = bind(c, "cairo_surface_destroy", None, [ptr])
        unref = bind(g, "g_object_unref", None, [ptr])
        path = Path(__file__).with_name("takeover_halo.js")
        w, h = 960, 540
        previous = None
        for time in (0, 2.8, 6.4):
            svg = subprocess.run(["node", "-e",
                "process.stdout.write(require(process.argv[1]).renderFrame(960,540,+process.argv[2]))",
                str(path), str(time)], check=True, timeout=10, capture_output=True).stdout
            error = ptr()
            handle = new(svg, len(svg), C.byref(error))
            self.assertTrue(handle)
            s = surface(0, w, h)  # CAIRO_FORMAT_ARGB32 (owned memory only)
            cr = context(s)
            try:
                self.assertTrue(render(handle, cr, C.byref(Rect(0, 0, w, h)), C.byref(error)))
                flush(s)
                row_size = stride(s)
                raw = C.string_at(data(s), row_size*h)
                # Byte lane depends on native endianness, not underlying desktop.
                import sys
                alpha_lane = 3 if sys.byteorder == "little" else 0
                alpha = [raw[y*row_size+alpha_lane:y*row_size+w*4+alpha_lane:4] for y in range(h)]
                # 29-px edge strip plus two-pixel AA allowance; top central
                # material plate is 286 x 76, with two-pixel allowance.
                blank = [a for y in range(31, h-31) for x, a in enumerate(alpha[y][31:w-31], 31)
                         if not (335 <= x <= 625 and y <= 78)]
                self.assertTrue(blank)
                self.assertEqual(max(blank), 0)
                self.assertGreater(max(alpha[30][360:600]), 220)
                self.assertGreater(max(alpha[h//2][:29]), 0)
                if previous is not None:
                    self.assertNotEqual(raw, previous)
                previous = raw
            finally:
                destroy(cr)
                sdestroy(s)
                unref(handle)


if __name__ == "__main__":
    unittest.main()
