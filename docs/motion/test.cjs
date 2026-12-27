const {Rig,clips,render}=require('./model.js').KWLight,assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
assert.equal(Object.keys(clips).length,27)
const r=new Rig();
for(const key of Object.keys(clips)){
 r.set(key);
 for(let n=0;n<48;n++){
  const p=r.step(1/24);
  assert.ok(Object.values(p).every(Number.isFinite));
  if(n%6)continue;
  const pixels=render(110,88,p);
  assert.ok(pixels[(44*110+55)*4+3]>240,key);
  for(let k=3;k<pixels.length;k+=4){
   const i=k>>2;
   if(i<110||i>=110*87||i%110===0||i%110===109)assert.equal(pixels[k],0,key+' border')
  }
 }
 const p=r.step(.04,true),q=r.step(2,true);
 assert.deepEqual(p,q,key+' reduced')
}
r.set('act');r.step(.1);r.set('stop');assert.equal(r.step(.1).time,r.step(.2).time)
const state={dataset:{renderer:'horizon',phase:'idle',appearanceReduce:'true'}};
const orb={dataset:{},addEventListener(){},clientWidth:100},detail={dataset:{}};
let draws=0,update,cb;
const canvas={getContext:()=>({createImageData:(w,h)=>({data:new Uint8ClampedArray(w*h*4)}),putImageData(){draws++}})};
const document={body:state,addEventListener(){},getElementById:id=>({summon:orb,'reference-canvas':canvas,detail})[id]};
const box={document,KWLight:{Rig,clips,render},window:{KWLight:{Rig,clips,render},addEventListener(){}},matchMedia:()=>({matches:false,addEventListener(){}}),MutationObserver:class{constructor(fn){update=fn}observe(){}},requestAnimationFrame(f){cb=f},cancelAnimationFrame(){},clearTimeout(){}};
vm.runInNewContext(fs.readFileSync(__dirname+'/host.js','utf8'),box);
function check(phase,key){state.dataset.phase=phase;update();cb(100);assert.equal(orb.dataset.referencePose,key)}
check('idle','idle');state.dataset.voiceAttention='listening';check('idle','listen');check('acting','act');check('awaiting_approval','approve');check('stopping','stop');check('paused','hold');
delete state.dataset.voiceAttention;check('error','fail');check('done','idle');detail.dataset.verifiedResult='true';state.dataset.appearanceReduce='false';box.setTimeout=()=>{};box.performance={now:()=>100};check('done','done');
assert.equal(draws,9);
console.log('27 motion states, 216 border frames, reduced motion, 9 host projections passed')
const P=new Rig('idle').step(.01),W=110,H=88;
function shot(a,r=0){return render(W,H,{...P,inc:a,roll:r,size:1.06})}
for(let n=0;n<=360;n+=2){
 const a=n*Math.PI/180,pixels=shot(a,1.79*a);
 let lit=0
 for(let k=3;k<pixels.length;k+=4){
  const i=k>>2;
  if(i<W||i>=W*(H-1)||i%W===0||i%W===W-1)assert.equal(pixels[k],0,'edge at '+n)
  if(pixels[k]>150&&pixels[k-3]>80)lit++;
 }
 assert.ok(lit>100,'missing disc '+n)
}
for(let n=0;n<=4;n++){
 const a=n*Math.PI/2,one=shot(a-.00001),two=shot(a+.00001);
 const mean=one.reduce((acc,v,i)=>acc+Math.abs(v-two[i]),0)/one.length;
 assert.ok(mean<.2,'jump at '+n+' : '+mean)
}
for(const key of ['flip','barrel','tumble']){
 const rig=new Rig(key),start=rig.step(0);let end;
 for(let i=0;i<180;i++)end=rig.step(1/30);
 assert.ok(Math.abs(end.inc-start.inc)>6.27||Math.abs(end.roll-start.roll)>6.27);
}
console.log('181 wide-angle views, 5 transitions and 3 rotations passed')
