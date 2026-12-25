"""Exact own-window diagnostic protocol; no actual GUI/X server/user data."""
import ctypes as C
import json
import subprocess
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from desktop.native.orb_hit_diagnostics import HitDiagnostics,WEB_SCRIPT,EVENTS
from desktop.native import linux_overlay as overlay, x11_pet_shape as xshape
from desktop.native import test_linux_drag_stability as harness
from desktop.native.test_linux_native_pin import LargeRunner


class HitProbe(unittest.TestCase):
    def test_fixed_count_and_bounds_no_arbitrary_message_or_coordinate(self):
        now=[100.];rows=[]
        p=HitDiagnostics(True,clock=lambda:now[0],emit=rows.append)
        for x in ('"web_orb_down"', '"web_other_click"', '{"x":3,"y":5}', '"native_begin_accepted"', '"my private content"', '"web_untrusted"'):
            p.web_message(x)
        self.assertTrue(p.shape_set(1,1,1));self.assertFalse(p.shape_set(1,1,1))
        p.record('own_after_paint');p.record('own_after_paint')
        self.assertTrue(p.shape_set(2,1,1));p.record('own_after_paint')
        p.sample(rectangles=83,scale=1,revealed=True,layout_ready=True,pin_verified=True)
        row=rows[-1]
        self.assertEqual(set(row['counts']),set(EVENTS))
        self.assertEqual(row['counts']['web_orb_down'],1)
        self.assertEqual(row['counts']['native_begin_accepted'],0) # JS cannot write native count
        self.assertEqual(row['counts']['shape_changed'],2)
        self.assertEqual(row['afterPaintSinceShapeChange'],1)
        self.assertEqual(row['ownInputRectangles'],83)
        self.assertNotIn('private content',json.dumps(row))
        now[0]=191.;self.assertFalse(p.sample());self.assertEqual(rows[-1]['stage'],'final')
        self.assertFalse(p.shape_set(3,1,2));p.record('web_orb_down')
        self.assertEqual(p.counts['web_orb_down'],1)
        self.assertFalse(p.sample());self.assertEqual(len(rows),2)

    def test_exact_scoped_script_only_on_explicit_probe(self):
        origin='http://127.0.0.1:45817'
        self.assertNotIn('xukongOrbHitDiagnostic',overlay.scoped_script(origin))
        self.assertIn('location.origin==="'+origin+'"',overlay.scoped_script(origin,True))
        self.assertIn(WEB_SCRIPT,overlay.scoped_script(origin,True))
        for forbidden in ('screenX','clientX','screenY','clientY','keyCode','textContent','pointermove','getImageData','fetch('):
            self.assertNotIn(forbidden,WEB_SCRIPT)

    def test_actual_js_listener_own_document_orb_and_non_orb_pointless_payload(self):
        pre=r"""
const docs={},orbs={},sent=[],removed=[];globalThis.window=globalThis;globalThis.setTimeout=()=>1;globalThis.clearTimeout=()=>{};
const child={},other={};
const orb={contains:t=>t===child,addEventListener:(k,fn,opts)=>{if(!opts.passive)throw Error('not passive');orbs[k]=fn},removeEventListener(k,fn,capture){if(orbs[k]===fn){delete orbs[k];removed.push(k)}}};
globalThis.document={getElementById:id=>id==='summon'?orb:null,
 addEventListener:(k,fn,opts)=>{if(!opts.passive||!opts.capture)throw Error('not passive capture');docs[k]=fn},removeEventListener(k,fn,capture){if(docs[k]===fn){delete docs[k];removed.push(k)}}};
globalThis.webkit={messageHandlers:{xukongOrbHitDiagnostic:{postMessage:s=>sent.push(JSON.parse(s))}}};
"""
        post=r"""
const own={isTrusted:true,target:child,get clientX(){throw Error('coordinates observed')}};
const foreign={isTrusted:true,target:other};
docs.pointerdown(own);docs.pointerup(own);docs.click(own);orbs.click(own);
docs.pointerdown(foreign);orbs.pointerenter(own);orbs.pointerleave(own);
orbs.lostpointercapture(own);docs.pointerdown({isTrusted:false,target:orb});
const expected=['web_orb_down','web_orb_up','web_orb_click','web_orb_click_bubble','web_other_down',
  'web_orb_enter','web_orb_leave','web_orb_lost','web_untrusted'];
if(JSON.stringify(sent)!==JSON.stringify(expected))throw Error('unexpected diagnostic event');
const late=docs.pointerdown;
window.__kwStopOrbHitDiagnostic();
window.__kwStopOrbHitDiagnostic();
late(own); // an already captured callback must also do nothing
if(Object.keys(docs).length||Object.keys(orbs).length||removed.length!==8||sent.length!==expected.length)
 throw Error('diagnostic observers survived their own retirement');

"""
        subprocess.run(['node','-e',pre+WEB_SCRIPT+post],check=True,timeout=5)

    def test_native_passive_gtk_observer_does_not_subscribe_button_mask_or_consume(self):
        calls={};masks=[];disconnected=[]
        def connect(s,fn):
            calls[s]=fn;return len(calls)
        widget=SimpleNamespace(add_events=lambda m:masks.append(m),connect=connect,disconnect=lambda handle:disconnected.append(handle))
        p=HitDiagnostics()
        gdk=SimpleNamespace(EventMask=SimpleNamespace(ENTER_NOTIFY_MASK=1,LEAVE_NOTIFY_MASK=2,
                                                       BUTTON_PRESS_MASK=4,BUTTON_RELEASE_MASK=8))
        p.bind_gtk(widget,'view',gdk);self.assertEqual(masks,[3])
        for fn in calls.values():self.assertFalse(fn(widget,object()))
        self.assertEqual(p.counts['gtk_view_down'],1);self.assertEqual(p.counts['gtk_view_leave'],1)
        p.detach_gtk();p.detach_gtk();self.assertEqual(disconnected,[1,2,3,4])

    def test_actual_xshape_count_uses_only_owned_xid_and_frees_without_rect_content(self):
        calls=[]
        class Fn:
            def __init__(self,f):self.f=f
            def __call__(self,*args):return self.f(*args)
        def get(d,xid,kind,n,ordering):
            calls.append((d,xid,kind));C.cast(n,C.POINTER(C.c_int)).contents.value=83
            return 123 # sentinel pointer must never be dereferenced
        lib=SimpleNamespace(XShapeGetRectangles=Fn(get),XFree=Fn(lambda ptr:calls.append(('free',ptr))))
        obj=object.__new__(xshape.InputShape);obj.display=12
        with patch.object(C,'CDLL',return_value=lib):
            self.assertEqual(obj.input_rectangle_count(9),83)
            self.assertIsNone(obj.input_rectangle_count(0))
        self.assertEqual(calls,[(12,9,2),('free',123)])

    def test_actual_native_runner_explicit_probe_counts_redraw_only_changed_own_shape(self):
        rows=[];redraws=[]
        p=HitDiagnostics(True,emit=rows.append)
        original=overlay._run
        def wrapped(server,*args,**kwargs):
            server.orb_hit_diagnostics=p
            return original(server,*args,**kwargs)
        def scenario(r):
            r.startup()
            before=len(redraws)
            r.layout(r.view.anchors[-1][0],r.box)
            self.assertEqual(len(redraws),before)
            # Actual original pointer pipeline accepts then defers a drag;
            # the diagnostic handler independently accepts only fixed kind.
            r.manager.emit('xukongOrbHitDiagnostic','web_orb_down')
            r.manager.emit('xukongOrbHitDiagnostic',{'x':900})
            r.pointer('begin',1,720,464)
            r.pointer('move',1,720,250)
            for _ in range(5):
                if r.requested_box()==r.box:break
                r.acknowledge()
            r.pointer('end',1,720,250)
            self.assertGreaterEqual(len(redraws),before)
            self.assertEqual(p.counts['native_begin_accepted'],1)
            self.assertEqual(p.counts['native_move_accepted'],1)
            self.assertEqual(p.counts['native_end_accepted'],1)
            self.assertEqual(p.counts['web_orb_down'],1)
            self.assertEqual(p.counts['own_redraw_requested'],len(redraws))
        with (patch.object(overlay,'_run',side_effect=wrapped),
              patch.object(harness._Window,'queue_draw',lambda _self:redraws.append(True),create=True),
              patch.object(harness._Shape,'input_rectangle_count',lambda _self,_xid:83,create=True)):
            LargeRunner(scenario)
        self.assertTrue(rows)
        self.assertEqual(rows[0]['ownInputRectangles'],83) # fixed software double, not live server
        self.assertEqual(rows[-1]['stage'],'final')
