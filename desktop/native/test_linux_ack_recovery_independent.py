"""Independent ACK ordering checks on actual native runner.

No real desktop/visual/user input. Both tests hold a second genuine
software gesture while a verified unchanged old orb is retained; a real
simulated native allocation/scale/origin fact changes before current
layout acknowledgment, i.e. before a recovery timer/configure callback.
"""
import json
import unittest
from desktop.native.test_linux_native_pin import LargeRunner
from desktop.native.test_linux_repeat_drag_recovery import first_drag


class AckBeforeProbeIndependent(unittest.TestCase):
    def test_scale_change_before_current_ack_discards_second_cached_gesture(self):
        def scenario(r):
            first_drag(r)
            before = r.center()
            native_moves = len(r.window.moves)
            r.pointer("begin", 2, *before)
            r.pointer("move", 2, 720, 210)
            self.assertEqual(len(r.window.moves), native_moves)
            r.view.get_scale_factor = lambda: 2
            # No configured/recovery timer call before this actual receipt.
            r.acknowledge()
            if r.requested_box() != r.box:
                r.acknowledge()
            print(json.dumps({"currentAckBeforeProbe": True, "centerBefore": before,
                              "centerAfter": r.center(), "shapeScale": r.shape.rows[-1][2]}))
            self.assertEqual(r.center(), before)
            self.assertEqual(len(r.window.moves), native_moves)
            self.assertEqual(r.shape.rows[-1][2], 2)
        LargeRunner(scenario)

    def test_origin_change_before_current_ack_discards_second_cached_gesture(self):
        def scenario(r):
            first_drag(r)
            old = r.center()
            r.pointer("begin", 2, *old)
            r.pointer("move", 2, 720, 210)
            r.window.xy = (r.window.xy[0] + 11, r.window.xy[1] + 8)
            physical_before = r.center()
            r.acknowledge()
            if r.requested_box() != r.box:
                r.acknowledge()
            print(json.dumps({"originChangedBeforeCurrentAck": True, "physicalCenterBeforeAck": physical_before,
                              "centerAfterAck": r.center()}))
            self.assertEqual(r.center(), physical_before)
        LargeRunner(scenario)

    def test_unknown_origin_at_current_ack_cannot_revive_after_later_report(self):
        def scenario(r):
            first_drag(r)
            before = r.center()
            r.pointer("begin", 2, *before)
            r.pointer("move", 2, 720, 210)
            original = r.window.get_origin
            r.window.get_origin = lambda: None
            anchor = r.view.anchors[-1]
            r.acknowledge(anchor)
            r.window.get_origin = original
            r.acknowledge(anchor)
            if r.requested_box() != r.box:
                r.acknowledge()
            print(json.dumps({"unknownOriginAtOwnAck": True, "centerBefore": before,
                              "centerAfterLaterKnownReport": r.center()}))
            self.assertEqual(r.center(), before)
        LargeRunner(scenario)

    def test_second_plain_click_before_ack_does_not_move(self):
        def scenario(r):
            first_drag(r)
            before = r.center()
            moves = len(r.window.moves)
            r.pointer("begin", 2, *before)
            r.pointer("end", 2, *before)
            r.ptr = (1110, 700)
            r.acknowledge()
            self.assertEqual(r.center(), before)
            self.assertEqual(len(r.window.moves), moves)
        LargeRunner(scenario)

    def test_second_released_drag_uses_last_trusted_sample(self):
        def scenario(r):
            first_drag(r)
            before = r.center()
            r.pointer("begin", 2, *before)
            r.pointer("move", 2, 720, 210)
            r.pointer("end", 2, 720, 210)
            r.ptr = (1110, 700)
            r.acknowledge()
            if r.requested_box() != r.box:
                r.acknowledge()
            self.assertEqual(r.center(), (720, 210))
        LargeRunner(scenario)



import inspect
import subprocess
from desktop.native import linux_overlay as overlay
from desktop.native import test_linux_native_pin as pin_fixture
from desktop.native.macos_overlay import hits
from desktop.native.x11_pet_shape import spans

class NativeRepeatIndependent(unittest.TestCase):
    def test_actual_js_two_gestures_after_capture_loss(self):
        pre = inspect.getsource(pin_fixture.NativePin.test_injected_script_pins_same_button_before_layout_and_keeps_capture).split("pre=r'''", 1)[1].split("'''", 1)[0]
        post = r'''
window.__kwNativeAnchor(1,'right','bottom',8,247,143,291,222);
const e={isTrusted:true,isPrimary:true,button:0,pointerId:1,buttons:1,screenX:720,screenY:250,clientX:291,clientY:222};
events.pointerdown({...e,isTrusted:false});events.pointerdown({...e,isPrimary:false});events.pointerdown({...e,button:2});
if(moves.length||captures)throw Error('untrusted pointer admitted');
events.pointerdown(e);events.pointermove({...e,screenY:260});
events.lostpointercapture({...e,buttons:0,screenX:0,screenY:0});
events.pointermove({...e,screenY:290});events.pointerup({...e,buttons:0});
if(moves.map(x=>x[0]).join(',')!=='begin,move,end'||captures!==1)throw Error('lost pointer duplicated');
const e2={...e,pointerId:2};events.pointerdown(e2);
events.lostpointercapture({...e,buttons:0});
events.pointermove({...e2,screenY:280});events.pointerup({...e2,buttons:0});events.lostpointercapture({...e2,buttons:0});
if(moves.map(x=>x[0]).join(',')!=='begin,move,end,begin,move,end'||captures!==2||moves.slice(3).some(x=>x[1]!==2))throw Error('next gesture lost or duplicate');
let suppressed=0;events.click({detail:1,preventDefault(){suppressed++},stopImmediatePropagation(){}});
events.pointerdown({...e,pointerId:3});events.pointerup({...e,pointerId:3,buttons:0});events.click({detail:1,preventDefault(){suppressed++},stopImmediatePropagation(){}});
if(suppressed!==1)throw Error('ordinary second click still suppressed');
'''
        subprocess.run(['node','-e',pre+overlay.SCRIPT+post],check=True,timeout=5)

    def test_large_rounded_native_shape_pixel_centers(self):
        a=(202,151,380,293,71)
        for scale in (1,2,3,4):
            cells={(xx,yy) for x,y,w,h in spans([a],scale)
                   for yy in range(y,y+h) for xx in range(x,x+w)}
            differences=sum(hits((x+.5)/scale,(y+.5)/scale,[a])!=((x,y) in cells)
                    for y in range(a[1]*scale,a[3]*scale)
                    for x in range(a[0]*scale,a[2]*scale))
            self.assertEqual(differences,0)
            self.assertTrue(hits(291,222,[a]))
            self.assertFalse(hits(202,151,[a]))


if __name__ == "__main__":
    unittest.main()
