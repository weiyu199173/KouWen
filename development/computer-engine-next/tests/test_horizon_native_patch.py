import subprocess
import unittest
from pathlib import Path

from computer_engine.runtime.horizon_native_patch import rewrite


class HorizonIntegrationTests(unittest.TestCase):
    def source(self):
        return Path(__file__).with_name('horizon-r2.fixture.js').read_text()

    def test_only_exact_original_source_is_changed(self):
        src=self.source();out=rewrite(src)
        self.assertIn('data-orb-native-motion',out)
        self.assertIn('applyNativeMotion',out)
        with self.assertRaises(ValueError):rewrite(src+'\n')
        with self.assertRaises(ValueError):rewrite(out)

    def test_real_optical_renderer_native_and_original_dsh(self):
        # Execute the reviewed actual Horizon renderer, with a minimal fake
        # DOM/canvas and no real screen, WebView, or desktop capture.
        script=r'''
const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict');
const source=fs.readFileSync(0,'utf8');
const body={dataset:{renderer:'horizon',orbMotion:'uncertain',orbMotionCompletion:'0'}};
const orb={dataset:{},clientWidth:80,addEventListener(){},getBoundingClientRect(){return {left:0,top:0,width:80,height:64}}};
let image,scheduled,filters=[];
const canvas={hidden:true,getContext(){return {createImageData(w,h){return {width:w,height:h,data:new Uint8ClampedArray(w*h*4)}},putImageData(i){image=i}}}};
const doc={body,hidden:false,getElementById(k){return k==='summon'?orb:k==='reference-canvas'?canvas:null},addEventListener(){}};
const context={document:doc,Math,performance:{now:()=>0},requestAnimationFrame(f){scheduled=f;return 1},cancelAnimationFrame(){},setTimeout(){return 1},clearTimeout(){},matchMedia(){return {matches:false,addEventListener(){}}},MutationObserver:class{constructor(f){this.f=f}observe(_,options){filters.push(...options.attributeFilter)}},addEventListener(){}};
context.window=context;vm.runInNewContext(source,context);
const rig=context.KWLight;assert.equal(Object.keys(rig.clips).length,27);
assert(filters.includes('data-orb-native-motion'));assert(filters.includes('data-orb-native-active'));
const draw=(t)=>scheduled(t);
const native=(clip,active)=>{assert(rig.applyNativeMotion(body,{clip,active}));};
native('speak',false);draw(10);assert.equal(orb.dataset.visualPose,'speak');
assert(!canvas.hidden&&image.data.some(a=>a>0));
assert(image.data[3]===0,'transparent background corner');
body.dataset.orbMotion='acting';native('idle',false);draw(60);assert.equal(orb.dataset.visualPose,'act');
// A real native task takes visual precedence without touching any DSH state.
body.dataset.orbMotion='waiting';native('act',true);draw(80);assert.equal(orb.dataset.visualPose,'act');
assert.equal(body.dataset.orbMotion,'waiting');
// Real native Stop is displayed even when old DSH state is unrelated.
native('stop',true);draw(120);assert.equal(orb.dataset.visualPose,'stop');
// Native closed: resume original DSH path unchanged.
native(null,false);draw(160);assert.equal(orb.dataset.visualPose,'think');
assert.equal(body.dataset.orbMotion,'waiting');
body.dataset.orbMotion='uncertain';native('idle',false);draw(200);assert.equal(orb.dataset.visualPose,'idle');
// Invalid model text cannot become a clip or modify DSH attributes.
assert.equal(rig.applyNativeMotion(body,{clip:'invalid',active:true}),false);
assert.equal(body.dataset.orbNativeMotion,'idle');
// All 27 approved clips reach the real renderer (synthetic callback inputs).
// Keep the frame small; this is an offline renderer fixture, not device proof.
orb.clientWidth=40;
let time=240;
for(const clip of Object.keys(rig.clips)){
 native(clip,true);draw(time+=40);
 assert.equal(orb.dataset.visualPose,clip,`native ${clip}`);
 assert(image.data.some(a=>a>0),`rendered ${clip}`);
}
'''
        proc=subprocess.run(['node','-e',script],input=rewrite(self.source()),text=True,capture_output=True,timeout=60)
        self.assertEqual(proc.returncode,0,proc.stderr)


if __name__=='__main__':unittest.main()
