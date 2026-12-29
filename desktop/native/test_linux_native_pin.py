"""Edge release and split native/DOM movement on the actual runner, no display."""
import unittest
from desktop.native import linux_overlay as overlay
from desktop.native.test_linux_drag_stability import Runner


class LargeRunner(Runner):
    # Actual a691 preview's enclosing summon, not the 176x139 inner canvas.
    ORB=(178,142)
    def startup(self):
        self.layout(0,[202,390,380,532]);self.acknowledge()
        assert self.check and self.check() is False
        assert self.window.opacity==1
    def requested_box(self,anchor=None):
        vals=anchor or self.view.anchors[-1]
        _,sx,sy,mx,my,_rail,*pin=vals
        ow,oh=self.ORB
        if len(pin)==2:l,t=pin[0]-ow/2,pin[1]-oh/2
        else:
            l=mx if sx=='left' else 388-mx-ow
            t=my if sy=='top' else 540-my-oh
        return [l,t,l+ow,t+oh]
    def acknowledge(self,anchor=None):
        anchor=anchor or self.view.anchors[-1]
        self.layout(anchor[0],self.requested_box(anchor))


class NativePin(unittest.TestCase):
    def test_release_near_edge_never_relocates_visible_ball_even_before_native_ack(self):
        def scenario(r):
            r.startup();r.pointer('begin',1,720,464)
            r.pointer('move',1,720,250)
            for _ in range(5):
                if r.shape.rows[-1][1]:break
                r.acknowledge()
            self.assertEqual(r.center(),(720,250))
            self.assertEqual(r.view.anchors[-1][2],'bottom')
            before=r.center();xy=r.window.xy
            r.pointer('end',1,*before)
            self.assertEqual(r.view.anchors[-1][2],'top')
            # The WebKit renderer can paint the newly calculated local box
            # before the GTK callback receives the geometry IPC report.
            q=r.requested_box()
            between=(xy[0]+(q[0]+q[2])/2,xy[1]+(q[1]+q[3])/2)
            self.assertAlmostEqual(between[0],before[0],delta=.51)
            self.assertAlmostEqual(between[1],before[1],delta=.51)
            r.acknowledge()
            self.assertEqual(r.center(),before)
            self.assertEqual(r.window.xy,xy)
        LargeRunner(scenario)

    def test_delayed_wm_origin_never_combines_old_carrier_with_residual_pin(self):
        from unittest.mock import patch
        from desktop.native import test_linux_drag_stability as harness

        class DeferredWindow(harness._Window):
            def __init__(self):
                super().__init__();self.defer=False;self.requested=None;self.callbacks={}
            def connect(self,name,fn):self.callbacks[name]=fn
            def move(self,x,y):
                if not self.defer:return super().move(x,y)
                self.moves.append((x,y));self.requested=(x,y)
            # Even if GTK exposes the most recent request, the GDK origin
            # stays at the old actually acknowledged position until confirm.
            def get_position(self):return self.requested or self.xy
            def get_origin(self):return (True,*self.xy)
            def confirm(self):
                self.xy=self.requested;self.requested=None
                self.callbacks['configure-event'](self,None)

        def scenario(r):
            r.startup();r.window.defer=True;before=r.center()
            r.pointer('begin',1,*before)
            initial_anchors=len(r.view.anchors);initial_moves=len(r.window.moves)
            r.pointer('move',1,720,812)
            self.assertEqual(r.center(),before)
            self.assertEqual(len(r.view.anchors),initial_anchors)
            self.assertEqual(len(r.window.moves),initial_moves+1)
            for y in (813,814,815):
                r.pointer('move',1,720,y)
            # Real origin still old. Even a newer target cannot commit the
            # residual or request another native move while this is unknown.
            self.assertEqual(len(r.view.anchors),initial_anchors)
            self.assertEqual(len(r.window.moves),initial_moves+1)
            r.window.confirm()
            reached=r.center();self.assertGreater(reached[1],before[1])
            self.assertLessEqual(reached[1],815)
            self.assertEqual(len(r.view.anchors),initial_anchors+1)
            q=r.requested_box();world=(r.window.xy[0]+(q[0]+q[2])/2,
                                          r.window.xy[1]+(q[1]+q[3])/2)
            self.assertEqual(world,(720,815))
            r.acknowledge();self.assertEqual(r.center(),(720,815))
            r.pointer('end',1,720,815)
            if not r.shape.rows[-1][1]:r.acknowledge()
            self.assertEqual(r.center(),(720,815))
            self.assertEqual(len(r.window.moves),initial_moves+1)
        with patch.object(harness,'_Window',DeferredWindow):LargeRunner(scenario)

    def test_injected_script_pins_same_button_before_layout_and_keeps_capture(self):
        import subprocess
        pre=r'''
const posted=[],moves=[],props={right:'8px',bottom:'8px'},shift=[0,0],events={};
let extra=0,captures=0;
const dock={style:{setProperty(k,v){props[k]=v}}};
const orb={id:'summon',hidden:false,closest:()=>null,dataset:{},
 style:{setProperty(k,v){if(k==='transform'){const nums=v.match(/-?[0-9.]+/g).map(Number);shift[0]=nums[0];shift[1]=nums[1]}}},
 setPointerCapture(){captures++;},addEventListener(k,fn){events[k]=fn;},
 getBoundingClientRect(){
  const r=props.right==='auto'?null:Number.parseFloat(props.right);
  const b=props.bottom==='auto'?null:Number.parseFloat(props.bottom);
  const left=(r===null?Number.parseFloat(props.left):388-r-178)+shift[0];
  const top=(b===null?Number.parseFloat(props.top):540-b-142)+shift[1]+extra;
  return {left,top,right:left+178,bottom:top+142};
 }};
globalThis.window=globalThis;globalThis.innerWidth=388;globalThis.innerHeight=540;
globalThis.visualViewport={scale:1,addEventListener(){}};
globalThis.document={getElementById(id){return id==='summon'?orb:id==='dock'?dock:null;},
 querySelectorAll(){return []},body:{dataset:{},style:{setProperty(){}}}};
globalThis.addEventListener=()=>{};globalThis.dispatchEvent=()=>{};
globalThis.requestAnimationFrame=()=>1;globalThis.ResizeObserver=class{observe(){}};
globalThis.MutationObserver=class{observe(){}};
globalThis.webkit={messageHandlers:{xukongOverlayLayout:{postMessage(s){posted.push(JSON.parse(s))}},
 xukongPetMove:{postMessage(s){moves.push(JSON.parse(s))}}}};
'''
        post=r'''
// Pin center222; flip dock, intentionally add 36px flex displacement.
window.__kwNativeAnchor(1,'right','bottom',8,247,143,291,222);
const e={isTrusted:true,isPrimary:true,button:0,pointerId:1,buttons:1,screenX:720,screenY:250,clientX:291,clientY:222};
events.pointerdown(e);events.pointermove({...e,screenY:260});
extra=36;window.__kwNativeAnchor(2,'left','top',202,8,340,291,222);
window.__kwNativeReport();
const q=posted.at(-1).orb;
if(Math.abs((q[0]+q[2])/2-291)>.001||Math.abs((q[1]+q[3])/2-222)>.001)throw Error('pin escaped dock reflow');
events.pointermove({...e,screenY:270});events.pointerup({...e,buttons:0});
if(captures!==1||moves.length!==4||moves.some(m=>m[1]!==1))throw Error('capture/gesture identity lost');
// Non-current anchor cannot move actual local center.
window.__kwNativeAnchor(1,'right','bottom',8,8,340,90,90);
const p=orb.getBoundingClientRect();if((p.top+p.bottom)/2!==222)throw Error('old pin moved');
'''
        subprocess.run(['node','-e',pre+overlay.SCRIPT+post],check=True,timeout=5)

    def test_visible_track_switch_during_drag_cannot_overshoot_pointer(self):
        def scenario(r):
            r.startup()
            def report_track(anchor=None):
                anchor=anchor or r.view.anchors[-1];q=r.requested_box(anchor)
                if anchor[2]=='bottom':extra=[q[0],q[1]-180,q[2],q[1]-100,14]
                else:extra=[q[0],q[3]+100,q[2],q[3]+180,14]
                r.layout(anchor[0],q,[extra])
            report_track();r.pointer('begin',1,720,464)
            r.pointer('move',1,720,330)
            if not r.shape.rows[-1][1]:report_track()
            self.assertEqual(r.center(),(720,330))
            self.assertEqual(r.view.anchors[-1][2],'bottom')
            r.pointer('move',1,720,260)
            self.assertEqual(r.view.anchors[-1][2],'top')
            q=r.requested_box();in_between=r.window.xy[1]+(q[1]+q[3])/2
            self.assertGreaterEqual(in_between,259.5)
            self.assertLessEqual(in_between,330.5)
            report_track()
            self.assertEqual(r.center(),(720,260))
            r.pointer('end',1,720,260)
        LargeRunner(scenario)

    def test_nonmatching_actual_pin_cannot_drive_further_native_moves(self):
        def scenario(r):
            r.startup();r.pointer('begin',1,720,464)
            r.pointer('move',1,720,250)
            anchor=r.view.anchors[-1]
            q=r.requested_box(anchor);bad=[q[0],q[1]+20,q[2],q[3]+20]
            r.layout(anchor[0],bad)
            # A complete actual rectangle remains the only hit shape, but a
            # nonmatching pin cannot use old/claimed coordinates to drag.
            self.assertEqual(r.shape.rows[-1][1][0][:4],tuple(bad))
            n=len(r.window.moves);a=len(r.view.anchors)
            r.pointer('move',1,720,300)
            r.pointer('end',1,720,300)
            r.pointer('begin',2,720,270)
            r.pointer('move',2,720,300)
            self.assertEqual(len(r.window.moves),n)
            self.assertEqual(len(r.view.anchors),a)
        LargeRunner(scenario)

    def test_idle_geometry_reports_do_not_poll_native_origin_or_start_motion(self):
        def scenario(r):
            r.startup();before=r.center();n=len(r.view.anchors);m=len(r.window.moves)
            original=r.window.get_origin;reads=[]
            r.window.get_origin=lambda:(reads.append(True),original())[1]
            for _ in range(3):r.layout(r.view.anchors[-1][0],r.box)
            self.assertEqual(reads,[])
            self.assertEqual(r.center(),before)
            self.assertEqual(len(r.view.anchors),n);self.assertEqual(len(r.window.moves),m)
        LargeRunner(scenario)
