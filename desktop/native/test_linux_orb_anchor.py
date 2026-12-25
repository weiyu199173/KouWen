"""Native window placement contract; no display, microphone or API."""
import json
import unittest
from types import SimpleNamespace
from desktop.native.linux_overlay import (ANCHOR_MARGIN,ANCHOR_STYLE,SCRIPT,orb_frame,align_frame,
                                         validated_linux_layout,initial_monitor,allocated_orb_frame,measured_orb_frame)
from desktop.native.x11_pet_shape import spans
from desktop.native.macos_overlay import hits


class OrbAnchor(unittest.TestCase):
    def center(self,frame,orb):
        ow,oh=orb
        return (frame.x+(ANCHOR_MARGIN+ow/2 if frame.horizontal=='left' else frame.width-ANCHOR_MARGIN-ow/2),
                frame.y+(ANCHOR_MARGIN+oh/2 if frame.vertical=='top' else frame.height-ANCHOR_MARGIN-oh/2))

    def contained(self,work,frame,orb):
        l,t,w,h=work;cx,cy=self.center(frame,orb);ow,oh=orb
        self.assertGreaterEqual(frame.x,l);self.assertGreaterEqual(frame.y,t)
        self.assertLessEqual(frame.x+frame.width,l+w);self.assertLessEqual(frame.y+frame.height,t+h)
        self.assertLessEqual(frame.width,388);self.assertLessEqual(frame.height,540)
        self.assertGreaterEqual(cx-ow/2,l);self.assertGreaterEqual(cy-oh/2,t)
        self.assertLessEqual(cx+ow/2,l+w);self.assertLessEqual(cy+oh/2,t+h)
        self.assertAlmostEqual(cx,frame.center_x,delta=.51)
        self.assertAlmostEqual(cy,frame.center_y,delta=.51)

    def test_old_carrier_clamp_cannot_reach_upper_half_new_orb_can(self):
        work=(0,24,1920,1056);orb=(98,96)
        # The old transparent 540-unit window hard-clamps to y=24 and
        # its bottom-anchored orb top cannot go above 24+540-10-96.
        self.assertGreater(work[1]+540-10-96,400)
        target=orb_frame(work,(300,40),orb)
        self.assertIsNotNone(target);self.contained(work,target,orb)
        self.assertLess(self.center(target,orb)[1],100)
        self.assertEqual((target.horizontal,target.vertical),('left','top'))

    def test_center_and_all_four_edges_including_negative_monitors(self):
        orb=(98,96)
        for work in [(0,24,1920,1056),(-1600,-320,1600,900),(1920,32,1280,720),(0,0,1000,600)]:
            l,t,w,h=work
            mid=(l+w/2,t+h/2);f=orb_frame(work,mid,orb)
            self.assertIsNotNone(f);self.contained(work,f,orb)
            self.assertAlmostEqual(self.center(f,orb)[0],mid[0],delta=.51)
            self.assertAlmostEqual(self.center(f,orb)[1],mid[1],delta=.51)
            for x,y,sx,sy in [(l-30,t-20,'left','top'),(l+w+30,t-20,'right','top'),
                              (l-30,t+h+20,'left','bottom'),(l+w+30,t+h+20,'right','bottom')]:
                f=orb_frame(work,(x,y),orb);self.assertIsNotNone(f);self.contained(work,f,orb)
                self.assertEqual((f.horizontal,f.vertical),(sx,sy))

    def test_measured_compact_size_can_recenter_without_resize_oscillation(self):
        work=(0,0,1000,600);center=(500,300)
        f=orb_frame(work,center,(98,96));self.assertIsNotNone(f)
        # Actual compact CSS may produce a different orb; align existing
        # width/height instead of repeatedly changing the breakpoint.
        a=align_frame(work,center,(66,49),f)
        if a is not None:
            self.contained(work,a,(66,49));self.assertEqual((a.width,a.height),(f.width,f.height))
        for bad in [(0,0,100,100), (float('nan'),0,1920,1080)]:self.assertIsNone(orb_frame(bad,center,(98,96)))
        self.assertIsNone(orb_frame(work,(float('inf'),0),(98,96)))

    def test_stale_generation_and_clipped_orb_never_reinstate_shape(self):
        row={'w':388,'h':540,'scale':1,'areas':[[8,8,106,104,48],[110,8,142,40,16]],
             'focus':[1],'placement':7,'orb':[8,8,106,104]}
        parsed=validated_linux_layout(json.dumps(row),7);self.assertIsNotNone(parsed)
        self.assertIsNone(validated_linux_layout(json.dumps(row),8))
        self.assertIsNone(validated_linux_layout(json.dumps(dict(row,orb=[-1,8,106,104])),7))
        self.assertIsNone(validated_linux_layout(json.dumps(dict(row,scale=2)),7))
        rect=parsed[0][2]
        for scale in (1,2):
            pixels=spans(rect,scale)
            def native(x,y):return any(l<=x<l+w and t<=y<t+h for l,t,w,h in pixels)
            self.assertTrue(native(57*scale,56*scale));self.assertFalse(native(8*scale,8*scale))
            self.assertFalse(native(108*scale,12*scale));self.assertFalse(native(300*scale,200*scale))
            self.assertFalse(hits(108,12,rect))

    def test_owned_style_flips_track_without_flipping_text_or_new_hit_rectangle(self):
        self.assertIn('flex-direction:column-reverse',ANCHOR_STYLE)
        self.assertIn('flex-direction:row-reverse',ANCHOR_STYLE)
        self.assertIn('calc(0px - var(--brief-y,0px))',ANCHOR_STYLE)
        self.assertNotIn('background',ANCHOR_STYLE)
        self.assertIn('placement',SCRIPT);self.assertIn('orb:q?',SCRIPT)

    def test_current_monitor_selection_uses_one_startup_observation_or_original_fallback(self):
        good=object();primary=object();screen=object();calls=[]
        ptr=SimpleNamespace(get_position=lambda:(screen,-20,50))
        disp=SimpleNamespace(get_default_seat=lambda:SimpleNamespace(get_pointer=lambda:ptr),
              get_monitor_at_point=lambda x,y:(calls.append((x,y)),good)[1],get_primary_monitor=lambda:primary)
        self.assertIs(initial_monitor(disp,screen),good);self.assertEqual(calls,[(-20,50)])
        self.assertIs(initial_monitor(disp,object()),primary)


    def test_actual_gnome_nonresizable_allocated_540_reproduces_and_fixes_reported_startup(self):
        work=(0,28,1440,872);center=(720,464);orb=(98,96)
        # Actual reported old candidate and viewport. The native WM retained
        # 388x540; changing only its requested size to 492 never succeeded.
        former=orb_frame(work,center,orb)
        self.assertEqual((former.x,former.y,former.width,former.height,former.horizontal,former.vertical),
                         (389,28,388,492,'right','bottom'))
        old_local=(282,436,380,532)
        self.assertEqual((former.x+(old_local[0]+old_local[2])/2,former.y+(old_local[1]+old_local[3])/2),
                         (720,512))
        fixed=allocated_orb_frame(work,center,orb,(388,540))
        self.assertEqual((fixed.x,fixed.y,fixed.width,fixed.height,fixed.margin_x,fixed.margin_y,fixed.rail),
                         (389,28,388,540,8,56,340))
        # Bottom margin moves the *orb*, not the carrier or the user's other
        # windows. The actual CSS center has to be measured again; an old
        # box cannot masquerade as a centered one.
        self.assertIsNone(measured_orb_frame(work,center,old_local,fixed))
        new_local=(282,388,380,484)
        self.assertEqual(measured_orb_frame(work,center,new_local,fixed),fixed)

    def test_fixed_allocated_carrier_can_follow_centers_and_corners_without_offscreen_window(self):
        orb=(98,96);aw,ah=388,540
        for work in [(0,28,1440,872),(-1600,-320,1600,900),(0,0,1024,620)]:
            l,t,w,h=work
            for x in [l-100,l+50,l+w/4,l+w/2,l+3*w/4,l+w-50,l+w+100]:
                for y in [t-100,t+50,t+h/4,t+h/2,t+3*h/4,t+h-50,t+h+100]:
                    f=allocated_orb_frame(work,(x,y),orb,(aw,ah));self.assertIsNotNone(f)
                    ow,oh=orb;mx,my=f.margin_x,f.margin_y
                    ql=mx if f.horizontal=='left' else aw-mx-ow
                    qt=my if f.vertical=='top' else ah-my-oh
                    self.assertEqual((f.width,f.height),(aw,ah))
                    self.assertGreaterEqual(f.x,l);self.assertLessEqual(f.x+aw,l+w)
                    self.assertGreaterEqual(f.y,t);self.assertLessEqual(f.y+ah,t+h)
                    self.assertGreaterEqual(ql,7.5);self.assertLessEqual(ql+ow,aw-7.5)
                    self.assertGreaterEqual(qt,7.5);self.assertLessEqual(qt+oh,ah-7.5)
                    self.assertAlmostEqual(f.x+ql+ow/2,f.center_x)
                    self.assertAlmostEqual(f.y+qt+oh/2,f.center_y)
                    self.assertEqual(measured_orb_frame(work,(x,y),(ql,qt,ql+ow,qt+oh),f),f)
                    self.assertLessEqual(f.rail,ah-my-oh-8)
        self.assertIsNone(allocated_orb_frame((0,0,300,500),(150,250),orb,(388,540)))

    def test_synchronous_hidden_layout_and_exact_dynamic_margin_contract(self):
        self.assertIn("window.__kwNativeReport=()=>{old='';layout();}",SCRIPT)
        self.assertIn("window.__kwNativeReport();",SCRIPT)
        self.assertIn("document.body.dataset.kwRail=String(rail)",SCRIPT)
        self.assertIn("xukong-native-anchor-reflow",SCRIPT)
        self.assertIn("var(--kw-anchor-y,8px)",ANCHOR_STYLE)
        self.assertIn("var(--kw-anchor-x,8px)",ANCHOR_STYLE)
        self.assertNotIn('background:',ANCHOR_STYLE)

    def test_actual_injected_script_reports_while_raf_is_throttled_and_moves_the_inner_anchor(self):
        # Use the exact injected document script with a tiny synthetic DOM.
        # rAF deliberately never runs: startup and placement must still report.
        import subprocess
        pre=r'''
const posted=[], props={right:'14px',bottom:'10px'},shift=[0,0];
const dock={style:{setProperty(k,v){props[k]=v}}};
const orb={id:'summon',hidden:false,closest:()=>null,dataset:{},style:{setProperty(k,v){if(k==='transform'){const nums=v.match(/-?[0-9.]+/g).map(Number);shift[0]=nums[0];shift[1]=nums[1]}}},
  addEventListener(){},getBoundingClientRect(){
    const r=props.right==='auto'?null:Number.parseFloat(props.right);
    const b=props.bottom==='auto'?null:Number.parseFloat(props.bottom);
    const left=r===null?Number.parseFloat(props.left):388-r-98;
    const top=b===null?Number.parseFloat(props.top):540-b-96;
    return {left:left+shift[0],top:top+shift[1],right:left+98+shift[0],bottom:top+96+shift[1]};
  }};
globalThis.window=globalThis;globalThis.innerWidth=388;globalThis.innerHeight=540;
globalThis.visualViewport={scale:1,addEventListener(){}};
globalThis.document={getElementById(id){return id==='summon'?orb:id==='dock'?dock:null;},
  querySelectorAll(){return []},body:{dataset:{},style:{setProperty(){}}}};
globalThis.addEventListener=()=>{};globalThis.dispatchEvent=()=>{};
globalThis.requestAnimationFrame=()=>1;globalThis.ResizeObserver=class{observe(){}};
globalThis.MutationObserver=class{observe(){}};
globalThis.webkit={messageHandlers:{xukongOverlayLayout:{postMessage(s){posted.push(s)}},
  xukongPetMove:{postMessage(){throw Error('Unexpected drag')}}}};
'''
        post=r'''
if(posted.length!==1)throw Error('No initial synchronous layout');
window.__kwNativeAnchor(1,'right','bottom',8,56,340,331,436);
if(posted.length!==2||document.body.dataset.kwRail!=='340')throw Error('No anchor synchronous layout');
window.__kwNativeAnchor(1,'left','top',8,8,340,60,60);
if(posted.length!==2)throw Error('Stale native anchor was reapplied');
console.log(JSON.stringify(posted.map(JSON.parse)));
'''
        output=subprocess.run(['node','-e',pre+SCRIPT+post],check=True,capture_output=True,text=True,timeout=5)
        old,new=json.loads(output.stdout)
        self.assertEqual(old['orb'],[276,434,374,530])
        self.assertEqual(new['orb'],[282,388,380,484])
        self.assertIsNotNone(validated_linux_layout(json.dumps(new),1))
        self.assertIsNone(validated_linux_layout(json.dumps(old),1))

if __name__=='__main__':unittest.main()
