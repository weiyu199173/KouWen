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
test('desktop pet page actually mounts the final renderer instead of the legacy plates',()=>{
 const html=fs.readFileSync(path.join(__dirname,'../web/index.html'),'utf8');
 assert.match(html,/<body[^>]*data-renderer="horizon"/);
 assert.match(html,/<script defer src="horizon\.js"><\/script>/);
 for(const retired of ['black-hole.js','layered-orb.js','three-orb-preview.mjs','face-0.webp','disk-0.webp','wave-10.webp']){
   assert.ok(!html.includes(retired),retired);
   assert.ok(!fs.existsSync(path.join(__dirname,'../web',retired)),retired);
 }
 assert.equal((html.match(/id="reference-canvas"/g)||[]).length,1);
 assert.ok(!html.includes('id="blackhole-canvas"'));
});
test('Host asset allowlist actually serves every script and style the page links',()=>{
 // A 404 here silently restores the legacy face, so the mount above must be provable end to end.
 const html=fs.readFileSync(path.join(__dirname,'../web/index.html'),'utf8');
 const host=fs.readFileSync(path.join(__dirname,'../../host.py'),'utf8');
 const linked=[...html.matchAll(/<(?:script|link)[^>]*?(?:src|href)="([^"]+)"/g)].map(match=>match[1]);
 assert.ok(linked.includes('horizon.js'));
 for(const name of linked)assert.ok(host.includes(`"/${name}": ("${name}"`),`Host ASSETS 缺少 ${name}`);
});


test('ice-blue white hole keeps pearl interior, blue disc, bright highlights and original alpha',()=>{
 const {Rig,render}=require('../web/horizon.js').KWLight;
 const pose=new Rig('idle').step(.2),w=96,h=77,base=render(w,h,pose),white=render(w,h,pose,undefined,'white');
 let visible=0,blue=0,highlights=0,nearWhite=0,brightBase=0;
 for(let i=0;i<base.length;i+=4){
   assert.equal(white[i+3],base[i+3]);
   if(base[i+3]){
     visible++;
     if(white[i+2]-white[i]>35)blue++;
     if(base[i]+base[i+1]+base[i+2]>675){
       brightBase++;if(white[i]+white[i+1]+white[i+2]>655)highlights++;
     }
     if(white[i]>220&&white[i+1]>230&&white[i+2]>240)nearWhite++;
   }else for(let k=0;k<3;k++)assert.equal(white[i+k],0);
 }
 const center=(Math.floor(h/2)*w+Math.floor(w/2))*4;
 assert.ok(white[center]>220&&white[center+1]>230&&white[center+2]>240);
 assert.ok(visible>500&&blue>100&&nearWhite>50&&brightBase>0&&highlights/brightBase>.9);
});


test('silver-blue comparison preserves geometry and alpha, with lower optical chroma than ice blue',()=>{
 const {Rig,render}=require('../web/horizon.js').KWLight;
 const pose=new Rig('idle').step(.2),ice=render(96,77,pose,undefined,'white'),silver=render(96,77,pose,undefined,'silver');
 let icy=0,soft=0,n=0;
 for(let i=0;i<ice.length;i+=4){
   assert.equal(silver[i+3],ice[i+3]);
   if(!ice[i+3])continue;
   n++;icy+=Math.max(ice[i],ice[i+1],ice[i+2])-Math.min(ice[i],ice[i+1],ice[i+2]);
   soft+=Math.max(silver[i],silver[i+1],silver[i+2])-Math.min(silver[i],silver[i+1],silver[i+2]);
 }
 assert.ok(n>500&&soft<icy*.72);
});

test('edge-on cool palettes retain a legible projected disc on light backgrounds without adding alpha',()=>{
 const {Rig,render}=require('../web/horizon.js').KWLight;
 const w=160,h=128,p={...new Rig('idle').step(.2),inc:0,roll:0,y:0};
 const black=render(w,h,p),white=render(w,h,p,undefined,'white'),silver=render(w,h,p,undefined,'silver');
 function projectedContrast(a){
  let total=0,n=0;
  for(let j=0;j<h;j++)for(let i=0;i<w;i++){
   const dx=Math.abs(i+.5-w*.5),dy=Math.abs(j+.5-h*.5);
   if(dx<25||dx>68||dy>2)continue;
   const k=(j*w+i)*4,alpha=a[k+3]/255;
   total+=alpha*(255-(.2126*a[k]+.7152*a[k+1]+.0722*a[k+2]));n++;
  }
  return total/n;
 }
 for(let i=3;i<black.length;i+=4){assert.equal(white[i],black[i]);assert.equal(silver[i],black[i]);}
 assert.ok(projectedContrast(white)>80);
 assert.ok(projectedContrast(silver)>72);
});


test('Eternal Inferno has an obsidian core and crimson lava disc with unchanged geometry and alpha',()=>{
 const {Rig,render}=require('../web/horizon.js').KWLight;
 const p=new Rig('idle').step(.2),w=96,h=77,black=render(w,h,p),fire=render(w,h,p,undefined,'inferno');
 let reds=0,hot=0,n=0;
 for(let i=0;i<black.length;i+=4){
   assert.equal(fire[i+3],black[i+3]);
   if(!fire[i+3])continue;
   n++;if(fire[i]>95&&fire[i]-fire[i+1]>60)reds++;
   if(fire[i]>240&&fire[i+1]>150)hot++;
 }
 const center=(Math.floor(h/2)*w+Math.floor(w/2))*4;
 assert.ok(n>500&&reds>100&&hot>50);
 assert.ok(fire[center]<35&&fire[center+1]<15&&fire[center+2]<15);
});

test('all three alternate palettes preserve visible foreground disc crossings within the projected horizon',()=>{
 const {Rig,render}=require('../web/horizon.js').KWLight;
 const w=160,h=128;
 const smooth=x=>{x=Math.max(0,Math.min(1,x));return x*x*(3-2*x);};
 for(const inc of [-.2,.2]){
   const p={...new Rig('idle').step(.2),inc,roll:0,y:0};
   const vertical=Math.sqrt(1-Math.cos(p.inc)**2);
   const scale=38/(w*Math.min(p.size,1.048-.227*smooth((vertical-.42)/.55)));
   const black=render(w,h,p),alternates=['white','silver','inferno'].map(x=>render(w,h,p,undefined,x));
   let discPixels=0,darkPixels=0;const readable=[0,0,0],uncovered=[0,0,0];
   for(let j=0;j<h;j++)for(let i=0;i<w;i++){
     const k=(j*w+i)*4;
     for(const a of alternates)assert.equal(a[k+3],black[k+3]);
     const b=Math.hypot((i+.5-w/2)*scale,(j+.5-h/2)*scale);
     if(b>4.45)continue;
     const brightness=(black[k]+black[k+1]+black[k+2])/3;
     if(brightness>70&&brightness<170){
       discPixels++;
       alternates.forEach((a,z)=>{
         if(z<2?a[k]<205&&a[k+2]>a[k]+15:a[k]>105&&a[k]-a[k+1]>50)readable[z]++;
       });
     }
     if(brightness<10){
       darkPixels++;
       alternates.forEach((a,z)=>{if(z<2?a[k]>205:a[k]<35)uncovered[z]++;});
     }
   }
   assert.ok(discPixels>60&&darkPixels>200);
   for(let z=0;z<3;z++){assert.ok(readable[z]/discPixels>.9);assert.ok(uncovered[z]/darkPixels>.9);}
 }
});

test('all generated current visual consumers use the exact authoritative Horizon optical model',()=>{
 const root=path.join(__dirname,'../../..');
 const canonical=source.split('// Only the existing receipt-based visual projection drives actual status.')[0].trimEnd();
 const docs=fs.readFileSync(path.join(root,'docs/motion/model.js'),'utf8').trimEnd();
 assert.equal(docs,canonical);
 const site=fs.readFileSync(path.join(root,'site/horizon.js'),'utf8');
 assert.ok(site.startsWith(canonical+'\n'));
 const client=fs.readFileSync(path.join(root,'packages/dsh-appearance-settings/client.js'),'utf8');
 assert.ok(client.includes(canonical.replace("})(typeof module==='object'?module.exports:window);","})(optics);")));
});

test('Horizon remains optically animated across a long receipt wait, stops for accessibility, resumes after visibility',()=>{
 const body={dataset:{renderer:'horizon',orbMotion:'uncertain'}},hooks={},watch=[];
 let time=100,raf=null,timer=null,requestCount=0,last,frames=0;
 const ctx={createImageData:(w,h)=>({width:w,height:h,data:new Uint8ClampedArray(w*h*4)}),putImageData(f){last=Buffer.from(f.data);frames++}};
 const canvas={getContext:()=>ctx},orb={dataset:{},clientWidth:50,addEventListener(){}};
 const doc={body,hidden:false,getElementById:id=>({summon:orb,'reference-canvas':canvas}[id]),addEventListener:(n,f)=>hooks[n]=f};
 const runtime={module:{exports:{}},window:{KWLight:{Rig,clips,render,selectNativeMotion},addEventListener:(n,f)=>hooks[n]=f},
   document:doc,performance:{now:()=>time},MutationObserver:class{constructor(f){watch.push(f)}observe(){}},
   matchMedia:()=>({matches:false,addEventListener(){}}),requestAnimationFrame(f){raf=f;return ++requestCount},cancelAnimationFrame(){raf=null},
   setTimeout(f){timer=f;return 100},clearTimeout(){timer=null}};
 vm.runInNewContext(source,runtime);
 const step=()=>{if(!raf&&timer){const f=timer;timer=null;f()}assert.ok(raf,'frame scheduled');const f=raf;raf=null;time+=140;f(time)};
 for(let n=0;n<12;n++)step();const before=last;step();assert.equal(orb.dataset.referencePose,'hold');assert.notDeepEqual(last,before);
 // A burst of receipt updates cannot postpone an already queued draw.
 watch[0]();const queued=requestCount;for(let i=0;i<12;i++)watch[0]();assert.equal(requestCount,queued);step();
 body.dataset.appearanceReduce='true';watch[0]();step();assert.equal(timer,null);assert.equal(raf,null);
 doc.hidden=true;hooks.visibilitychange();assert.equal(raf,null);body.dataset.appearanceReduce='false';
 doc.hidden=false;hooks.visibilitychange();step();step();assert.ok(frames>16);
 body.dataset.orbMotion='stopping';watch[0]();for(let i=0;i<6;i++)step();assert.equal(orb.dataset.referencePose,'stop');assert.equal(timer,null);
});
