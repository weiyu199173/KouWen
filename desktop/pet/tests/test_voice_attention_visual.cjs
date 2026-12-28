'use strict';
// Execute the actual shipped 19-layer renderer with software drawing stubs.
// Assertions are actual pose/width/alpha/rAF results, not screenshot pixels,
// GPU FPS, or the physical/native compositor. No device/network involved.
const assert=require('node:assert/strict'),test=require('node:test'),vm=require('node:vm'),
 fs=require('node:fs'),path=require('node:path');
const read=p=>fs.readFileSync(path.join(__dirname,'../web',p),'utf8');
async function renderer(reduced=false){
  let next=null,idle=null,calls=0;const watchers=[];
  const orb={dataset:{visualPose:'calm'},addEventListener(){}};
  function canvas(w=400,h=400){
    const ctx=new Proxy({getImageData(_x,_y,w,h){return {data:new Uint8ClampedArray(w*h*4)}},
      createImageData(w,h){return {data:new Uint8ClampedArray(w*h*4)}},
      drawImage(){calls++},createRadialGradient(){return {addColorStop(){}}}},
      {get:(obj,key)=>obj[key]??(()=>{})});
    return {width:w,height:h,getContext(){return ctx}};
  }
  const target=canvas(380,300),body={dataset:{phase:'idle',voiceAttention:'standby'}};
  const doc={body,hidden:false,querySelector(s){return s==='#reference-canvas'?target:s==='#summon'?orb:null;},
    createElement:()=>canvas(),addEventListener(){}};
  class Image{constructor(){this.naturalWidth=400;this.naturalHeight=400;}set src(s){queueMicrotask(()=>this.onload());}}
  const ctx=vm.createContext({window:{addEventListener(){}},document:doc,Image,matchMedia:s=>({matches:s.includes('reduced-motion')&&reduced,addEventListener(){}}),
    MutationObserver:class{constructor(fn){this.fn=fn}observe(n,settings){watchers.push({n,settings,fn:this.fn})}},
    setTimeout:(fn,ms)=>{assert.equal(ms,40);idle=fn;return 1},clearTimeout:()=>{idle=null},
    requestAnimationFrame:fn=>{next=fn;return 1},performance:{now:()=>0}});
  vm.runInContext(read('layered-orb.js'),ctx);
  await new Promise(resolve=>setImmediate(resolve));
  function set(attention,phase='idle',pose='calm'){
    body.dataset.voiceAttention=attention;body.dataset.phase=phase;orb.dataset.visualPose=pose;
    for(const {n,settings,fn} of watchers)if(n===body&&settings.attributeFilter.includes('data-voice-attention'))fn();
  }
  function frame(t){
    assert.equal(typeof next,'function','renderer scheduled after load or state change');
    const fn=next;next=null;const old=calls;fn(t);assert.ok(calls>old);
    return {pose:orb.dataset.referencePose,action:orb.dataset.referenceAction,
      alpha:Number(orb.dataset.orbitAlpha),width:Number(orb.dataset.orbitThickness),diameter:Number(orb.dataset.orbitDiameter)};
  }
  return {set,frame,orb,body,queued:()=>Boolean(next||idle)};
}
test('actual layered renderer produces clearly different calm/awake disk energy and cadence at same idle phase',async()=>{
  const r=await renderer();
  const a=r.frame(100),b=r.frame(2800);
  assert.equal(r.queued(),true);
  assert.equal(a.pose,'calm');assert.equal(b.pose,'calm');assert.ok(a.alpha!==b.alpha);
  r.set('listening');
  const c=r.frame(3000),d=r.frame(3950);
  assert.equal(c.pose,'listening');assert.equal(d.pose,'listening');
  assert.ok(c.alpha>Math.max(a.alpha,b.alpha)+.20,JSON.stringify({a,b,c,d}));
  assert.ok(d.alpha>Math.max(a.alpha,b.alpha)+.20);
  assert.ok(c.alpha!==d.alpha&&c.width!==d.width);
  assert.ok(Math.max(c.diameter,d.diameter)<380,'no oversized local material');
  r.set('listening','acting','focused');
  assert.equal(r.frame(4100).pose,'focused','protected task pose wins');
  r.set('listening','thinking','busy');
  assert.equal(r.frame(4200).pose,'busy');
});
test('reduced motion still gives static distinguishable source disk and no animation loop',async()=>{
  const r=await renderer(true);
  const a=r.frame(100);assert.equal(r.queued(),false);
  r.set('listening');const b=r.frame(1000);assert.equal(r.queued(),false);
  assert.equal(a.pose,'calm');assert.equal(b.pose,'listening');
  assert.ok(b.alpha>a.alpha+.20);assert.ok(b.width>a.width);
  r.set('listening');const c=r.frame(8000);assert.deepEqual(c,b);
  assert.equal(r.queued(),false);
});
test('caption CSS bounds only original voice readout and preserves independent native hit nodes',()=>{
  const css=read('pet-interaction.css'),support=read('visual-refresh.css'),html=read('index.html');
  assert.match(css,/#voice-card\[data-local-caption=true\]\{[^}]*max-width:min\(324px,100%\)[^}]*font-size:16px[^}]*pointer-events:none/);
  assert.match(css,/#voice-card\[data-local-caption=true\] #voice-card-text\{[^}]*-webkit-line-clamp:5/);
  assert.match(css,/#dock:has\(#task-briefs:not\(\[hidden\]\)\) #voice-card\[data-local-caption=true\] #voice-card-text\{-webkit-line-clamp:2/);
  assert.match(support,/\[data-voice-attention=listening\]\) #small-label \{[^}]*font-size:13px/);
  assert.equal((html.match(/id="voice-card"/g)||[]).length,1);
  assert.equal((html.match(/id="task-briefs"/g)||[]).length,1);
  assert.match(support,/#reference-canvas \{[^}]*pointer-events:none!important/);
  const native=fs.readFileSync(path.join(__dirname,'../../native/macos_overlay.py'),'utf8');
  assert.match(native,/const rects = \['summon','panel','reminder','pet-keyboard','voice','pet-tasks','stop'\]/);
  assert.match(native,/querySelectorAll\('#task-briefs > \.pet-brief'\)\)\.slice\(0,3\)/);
});
