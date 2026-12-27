const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'../web/horizon.js'),'utf8');
const {Rig,clips,render}=require('../web/horizon.js').KWLight;
test('private Horizon runtime uses receipt-based display state, transparent border and no continuous hidden rendering',()=>{
 const body={dataset:{renderer:'horizon',phase:'acting',appearanceReduce:'true',orbMotion:'uncertain',orbMotionCompletion:'7'}};
 const hooks={},orb={dataset:{},clientWidth:100,addEventListener(){}},document={body,hidden:false,addEventListener(n,f){hooks[n]=f},getElementById(id){return {summon:orb,'reference-canvas':canvas}[id]}};
 let draw=null,update=[],pixels,alphaOptions,frames=0,now=100;
 const ctx={createImageData(w,h){return {width:w,height:h,data:new Uint8ClampedArray(w*h*4)}},putImageData(f){pixels=f;frames++}};
 const canvas={hidden:true,getContext(type,options){assert.equal(type,'2d');alphaOptions=options.alpha;return ctx}};
 const box={document,window:{KWLight:{Rig,clips,render},addEventListener(n,f){hooks[n]=f}},matchMedia:()=>({matches:false,addEventListener(){}}),MutationObserver:class{constructor(f){update.push(f)}observe(){}},requestAnimationFrame(f){draw=f;return 1},cancelAnimationFrame(){draw=null},clearTimeout(){},setTimeout(){return 2},performance:{now(){return now}}};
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
test('normal desktop entry includes Horizon rather than old renderer and static route table admits only new visual resources',()=>{
 const index=fs.readFileSync(path.join(__dirname,'../web/index.html'),'utf8');
 assert.match(index,/<body[^>]*data-renderer="horizon"/);
 assert.match(index,/src="horizon\.js"/);
 assert.doesNotMatch(index,/src="(?:black-hole|layered-orb)\.js"/);
 const css=fs.readFileSync(path.join(__dirname,'../web/visual-refresh.css'),'utf8');
 assert.match(css,/#reference-canvas\{background:transparent;pointer-events:none!important/);
 const host=fs.readFileSync(path.join(__dirname,'../../host.py'),'utf8');
 assert.match(host,/"\/horizon\.js": \("horizon\.js", "text\/javascript"\)/);
 assert.match(host,/"\/orb-motion-contract\.mjs": \("orb-motion-contract\.mjs", "text\/javascript"\)/);
});
