const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'../web/horizon.js'),'utf8');
const {Rig,clips,render,selectNativeMotion}=require('../web/horizon.js').KWLight;
test('shared Horizon runtime uses receipt-based display state, transparent border and no continuous hidden rendering',()=>{
 const body={dataset:{renderer:'horizon',phase:'acting',appearanceReduce:'true',orbMotion:'uncertain',orbMotionCompletion:'7'}};
 const hooks={},orb={dataset:{},clientWidth:100,addEventListener(){}},document={body,hidden:false,addEventListener(n,f){hooks[n]=f},getElementById(id){return {summon:orb,'reference-canvas':canvas}[id]}};
 let draw=null,update=[],pixels,alphaOptions,frames=0,now=100;
 const ctx={createImageData(w,h){return {width:w,height:h,data:new Uint8ClampedArray(w*h*4)}},putImageData(f){pixels=f;frames++}};
 const canvas={hidden:true,getContext(type,options){assert.equal(type,'2d');alphaOptions=options.alpha;return ctx}};
 const box={document,window:{KWLight:{Rig,clips,render,selectNativeMotion},addEventListener(n,f){hooks[n]=f}},matchMedia:()=>({matches:false,addEventListener(){}}),MutationObserver:class{constructor(f){update.push(f)}observe(){}},requestAnimationFrame(f){draw=f;return 1},cancelAnimationFrame(){draw=null},clearTimeout(){},setTimeout(){return 2},performance:{now(){return now}}};
 box.module={exports:{}};
 vm.runInNewContext(source,box);
 function step(m,n,expected){if(m!==undefined)body.dataset.orbMotion=m;if(n!==undefined)body.dataset.orbMotionCompletion=String(n);update[0]();assert.ok(draw);const f=draw;draw=null;now+=120;f(now);assert.equal(orb.dataset.referencePose,expected)}
 step('uncertain',7,'hold');assert.equal(alphaOptions,true);
 for(let x=0;x<pixels.width;x++){assert.equal(pixels.data[x*4+3],0);assert.equal(pixels.data[((pixels.height-1)*pixels.width+x)*4+3],0)}
 step('acting',7,'act');step('stopping',7,'stop');step('stopped',7,'idle');step('complete',7,'idle');
 body.dataset.appearanceReduce='false';step('complete',8,'done');step('complete',8,'done');
 // The old marker is not re-animated after interruption or a disconnected state.
 step('uncertain',8,'hold');body.dataset.appearanceReduce='true';step('complete',8,'idle');
 document.hidden=true;hooks.visibilitychange();assert.equal(draw,null);
 assert.ok(frames>=9);
});

test('actual renderer has all 27 final VIS clips; native motion packet is display-only',()=>{
 const {clips,applyNativeMotion,selectNativeMotion}=require('../web/horizon.js').KWLight;
 assert.equal(Object.keys(clips).length,27);
 for(const key of Object.keys(clips)){
  const body={dataset:{}};
  assert.equal(applyNativeMotion(body,{clip:key,active:true}),true);
  assert.equal(body.dataset.orbNativeMotion,key);
  assert.equal(selectNativeMotion(key,true,'thinking'),key);
  assert.equal(applyNativeMotion(body,{clip:null,active:false}),true);
  assert.deepEqual(body.dataset,{});
 }
 assert.equal(applyNativeMotion({dataset:{}},{clip:'not-a-motion',active:true}),false);
 assert.equal(selectNativeMotion('idle',false,'acting'),null);
});
test('optical model exact same final public design, not legacy WebP',()=>{
 const {Rig,clips,render,selectNativeMotion}=require('../web/horizon.js').KWLight;
 const publicModel=require('../../../docs/motion/model.js').KWLight;
 assert.deepEqual(clips,publicModel.clips);
 const a=new Rig('act').step(.2),b=new publicModel.Rig('act').step(.2);
 assert.deepEqual(a,b);assert.deepEqual(render(110,88,a),publicModel.render(110,88,b));
});
