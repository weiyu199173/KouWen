import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {classifyRenderer,localGpuClass,rasterBudget,frameBudget,readOrbMotion,motionFrameState,createOrbMotionAnimator,createOrbMotionDemo,localOrbHover,createQualityGuard} from '../web/three-orb-controls.mjs';
import {orbVisualState,makeOrbScene} from '../web/three-orb-scene.mjs';
test('fixed local hardware classification never identifies soft and unknown as hardware',()=>{
  assert.equal(classifyRenderer('ANGLE (Intel, Mesa Intel HD Graphics 6000)'), 'hardware');
  for(const v of ['Google SwiftShader','llvmpipe (LLVM Intel)','Microsoft Basic Render Driver','WARP','Mesa softpipe'])
    assert.equal(classifyRenderer(v),'software');
  for(const v of [null,'WebKit WebGL','Unknown',{},'x'.repeat(513)])assert.equal(classifyRenderer(v),'unknown');
  assert.equal(localGpuClass({getExtension:()=>null}),'unknown');
});
test('fixed current state cues and constrained renderer limits are independent of permissions',()=>{
  assert.equal(orbVisualState('idle','standby'),'standby');
  assert.equal(orbVisualState('idle','listening'),'listening');
  assert.equal(orbVisualState('acting','standby'),'active');
  assert.equal(orbVisualState('error','listening'),'quiet');
  assert.equal(frameBudget('standby',false,false),50);
  assert.equal(frameBudget('active',false,false),34);
  assert.equal(frameBudget('standby',true,false),34);
  assert.equal(frameBudget('active',true,true),0);
  assert.deepEqual(rasterBudget(false,8),{width:220,height:174,pixelRatio:1.5});
  assert.deepEqual(rasterBudget(true,NaN),{width:152,height:120,pixelRatio:1});
});
test('ordinary page remains original renderer; explicit preview alone selects one measured renderer',()=>{
  const original=readFileSync(new URL('../web/index.html',import.meta.url),'utf8');
  const preview=readFileSync(new URL('../web/three-orb-preview.mjs',import.meta.url),'utf8');
  assert.match(original,/src="layered-orb.js"/);
  assert.doesNotMatch(original,/three-orb-preview\.mjs|orb-preview-metrics/);
  assert.match(preview,/failIfMajorPerformanceCaveat:true/);
  assert.match(preview,/kind!=='hardware'/);
  const boot=readFileSync(new URL('../web/orb-preview-metrics.js',import.meta.url),'utf8');
  assert.match(preview,/retired=true;release\(\);[\s\S]*?restoreLayer\(kind\)/);
  assert.match(boot,/canvas\.replaceWith\(fresh\);[\s\S]*?script\.src='\/layered-orb.js'/);
  assert.doesNotMatch(preview,/layered-orb\.js['"]+/);
  assert.match(boot,/fallbackStarted=true/);
});
test('actual exact offline Three scene geometry and depth ordering', {skip:!process.env.KOUWEN_THREE_QA_MODULE_DIR},async()=>{
  const dir=process.env.KOUWEN_THREE_QA_MODULE_DIR;
  const T=await import(pathToFileURL(path.join(dir,'three.module.min.js')).href);
  assert.equal(T.REVISION,'180');
  const s=makeOrbScene(T);
  s.scene.updateMatrixWorld(true);
  const sphere=s.scene.children[0],axis=s.scene.children[1],lens=axis.children[0],diskGroup=axis.children[1],disc=diskGroup.children[0],motes=diskGroup.children[1];
  assert.equal(sphere.geometry.parameters.radius,.99);
  assert.ok(disc.geometry.parameters.width/(sphere.geometry.parameters.radius*2)>2.5);
  assert.equal(sphere.material.depthWrite,true);
  // Event horizon must be an opaque black silhouette. Its boundary
  // becomes visible from the separately luminous, depth-tested disc.
  assert.match(sphere.material.fragmentShader,/gl_FragColor=vec4\(0\.,0\.,0\.,1\.\)/);
  assert.doesNotMatch(sphere.material.fragmentShader,/mainLight|broadLight|rim|ellipse|reflected/);
  assert.equal(disc.material.transparent,true);
  assert.equal(disc.material.depthTest,true);
  assert.equal(disc.material.depthWrite,false);
  assert.equal(motes.geometry.attributes.position.count,72);
  const fall=Array.from(motes.geometry.attributes.infall.array);
  assert.equal(fall.length,72);
  assert.equal(fall.filter(x=>x>0).length,5);
  assert.equal(new Set(fall.filter(x=>x>0)).size,5);
  // Inward specks occupy the old single Points draw, outer radius
  // stays in the original disc; at most two active in the cycle.
  const points=motes.geometry.attributes.position.array;
  for(let i=0;i<5;i++)assert.ok(Math.hypot(points[3*i],points[3*i+1])<=2.49);
  for(let i=0;i<360;i++){
    const active=fall.filter(x=>x>0&&(i/360+x)%1<.185);
    assert.ok(active.length<=2);
  }
  assert.match(motes.material.vertexShader,/mix\(radius,\.88,progress\)/);
  assert.match(motes.material.vertexShader,/q\*\(\.28\+\.72\*q\)/);
  assert.match(motes.material.vertexShader,/moteVisibility=smoothstep/);
  assert.match(motes.material.fragmentShader,/energy\*moteVisibility/);
  assert.equal(motes.material.depthTest,true);
  assert.equal(s.scene.children.length,2);assert.equal(axis.children.length,2);assert.equal(diskGroup.children.length,2);
  // One common physical orientation, azimuth and temperature field.
  assert.equal(lens.parent,axis);assert.equal(diskGroup.parent,axis);
  assert.equal(axis.position.distanceTo(sphere.position),0);
  // Every draw inherits one centered world-space projection; neither
  // individual ring tilt nor fixed logical surface dimensions change.
  assert.deepEqual(s.scene.scale.toArray(),[1,.95,1]);
  const center=sphere.localToWorld(new T.Vector3());
  assert.ok(Math.abs(center.y-.13)<1e-10);
  assert.equal(center.distanceTo(axis.localToWorld(new T.Vector3())),0);
  const shadowTop=sphere.localToWorld(new T.Vector3(0,.99,0));
  assert.ok(Math.abs(shadowTop.y-center.y-.99*.95)<1e-10);
  const shadowRight=sphere.localToWorld(new T.Vector3(.99,0,0));
  assert.ok(Math.abs(shadowRight.x-center.x-.99)<1e-10);
  assert.equal(sphere.parent,s.scene);assert.equal(axis.parent,s.scene);
  assert.equal(diskGroup.position.length(),0);
  assert.equal(lens.rotation.z,0);assert.equal(diskGroup.rotation.z,0);
  assert.ok(Math.abs(axis.rotation.z-Math.PI*18/180)<1e-10);
  assert.equal(disc.material.uniforms.inclination.value,-diskGroup.rotation.x);
  assert.equal(disc.material.uniforms.inclination,lens.material.uniforms.inclination);
  assert.equal(disc.material.uniforms.time,lens.material.uniforms.time);
  assert.equal(disc.material.uniforms.time,motes.material.uniforms.time);
  assert.equal(disc.material.uniforms.energy,lens.material.uniforms.energy);
  function materialSource(shader){return shader.slice(shader.indexOf('float orbitalRadius'),shader.indexOf('void main(){'));}
  assert.equal(materialSource(disc.material.fragmentShader),materialSource(lens.material.fragmentShader));
  assert.match(materialSource(disc.material.fragmentShader),/pow\(rin\s*\/\s*rc,1\.5\)/);
  assert.match(disc.material.fragmentShader,/sampleAccretion\(r,a\)/);
  // The shared field retains white-hot center and transparent outer
  // envelope. Warm-only copper lanes shear with that real disc, never
  // sample a desktop texture or create a second outline.
  assert.match(disc.material.fragmentShader,/if\(!cold\)\{\s*float outer=smoothstep\(1\.66,1\.96,r\)/);
  assert.match(disc.material.fragmentShader,/warmLane=outer\*\(\.24\+\.76\*pow\(1\.-shear,2\.3\)\)/);
  assert.match(disc.material.fragmentShader,/color=mix\(color,copper/);
  assert.match(disc.material.fragmentShader,/rear=smoothstep\(\.04,\.95,sin\(a\)\)/);
  assert.match(disc.material.fragmentShader,/depth=1.-\(\.22\*rear/);
  assert.match(disc.material.fragmentShader,/color\*=depth;/);
  assert.doesNotMatch(disc.material.fragmentShader,/sampler2D|texture\(/);
  assert.match(lens.material.fragmentShader,/sampleAccretion\(r\+\.052\*bend/);
  assert.equal(lens.material.transparent,true);
  assert.equal(lens.material.depthTest,true);
  assert.equal(lens.material.depthWrite,false);
  assert.equal(lens.geometry.attributes.position.count,194);
  const lp=lens.geometry.attributes.position.array,ys=Array.from(lp).filter((_,i)=>i%3===1);
  assert.ok(Math.min(...ys)<-1.1&&Math.max(...ys)>1.2);
  assert.equal(disc.geometry.parameters.widthSegments,32);
  assert.match(disc.material.vertexShader,/p.z\+=discHeight\(p.xy\)/);
  assert.match(motes.material.vertexShader,/bend=discHeight\(p\)/);
  const taper=x=>Math.exp(-(((x-1.23)/.48)**2))*(1-Math.max(0,Math.min(1,(x-1.75)/.77))**2);
  assert.ok(taper(1.23)>taper(2.3)*10);
  assert.ok(lens.geometry.attributes.position.array.every((v,i)=>i%3!==2||v===0));
  assert.ok(lens.localToWorld(new T.Vector3()).z<disc.localToWorld(new T.Vector3()).z);
  // Logical measured preview size; projected geometry, not a GTK
  // screenshot or a browser-layout assertion.
  const diameter=176*(sphere.geometry.parameters.radius*2)/(s.camera.right-s.camera.left);
  const ring=176*disc.geometry.parameters.width/(s.camera.right-s.camera.left);
  assert.ok(diameter>=60&&diameter<=65);
  assert.ok(ring>=150&&ring<=163);
  for(let i=0;i<360;i++){
    const a=i*Math.PI/180,p=disc.localToWorld(new T.Vector3(2.58*Math.cos(a),2.58*Math.sin(a),0));
    const x=p.x*176/(s.camera.right-s.camera.left),y=p.y*139/(s.camera.top-s.camera.bottom);
    // Original native rounded region: radius half its short side (~71).
    const dx=Math.max(0,Math.abs(x)-18);
    assert.ok(dx*dx+y*y<71*71);
  }
  const near=disc.localToWorld(new T.Vector3(0,-1.4,0)),far=disc.localToWorld(new T.Vector3(0,1.4,0));
  assert.ok(near.z>far.z&&near.y<far.y);
  s.update({seconds:1,state:'standby',intensity:1,ratio:1});
  const old=disc.material.uniforms.energy.value;
  const t0=disc.material.uniforms.time.value;
  s.update({seconds:3.5,state:'standby',intensity:1,ratio:1});
  assert.equal(t0,1.5);
  assert.equal(disc.material.uniforms.time.value,5.25);
  assert.equal(disc.material.uniforms.time.value,motes.material.uniforms.time.value);
  assert.equal(disc.material.uniforms.time.value,lens.material.uniforms.time.value);
  s.update({seconds:1,state:'listening',intensity:1,reduced:false,ratio:1});
  assert.ok(disc.material.uniforms.energy.value>old);
  s.update({seconds:4,state:'listening',reduced:true,ratio:1});
  assert.equal(disc.material.uniforms.time.value,0);
  assert.equal(lens.material.uniforms.time.value,0);
  assert.equal(motes.material.uniforms.time.value,0);
  assert.equal(disc.material.uniforms.paletteMode.value,0);
  assert.equal(disc.material.uniforms.paletteMode,lens.material.uniforms.paletteMode);
  assert.equal(disc.material.uniforms.paletteMode,motes.material.uniforms.paletteMode);
  assert.throws(()=>makeOrbScene(T,'arbitrary'));assert.throws(()=>makeOrbScene(T,'warm','true'));
  const cool=makeOrbScene(T,'cold');
  const coolAxis=cool.scene.children[1],coolLens=coolAxis.children[0],coolGroup=coolAxis.children[1],
    coolDisc=coolGroup.children[0],coolMotes=coolGroup.children[1];
  assert.equal(coolDisc.material.uniforms.paletteMode.value,1);
  assert.equal(coolDisc.material.uniforms.paletteMode,coolLens.material.uniforms.paletteMode);
  assert.equal(coolDisc.material.uniforms.paletteMode,coolMotes.material.uniforms.paletteMode);
  assert.equal(coolDisc.material.fragmentShader,disc.material.fragmentShader);
  assert.equal(coolLens.material.fragmentShader,lens.material.fragmentShader);
  assert.deepEqual(coolDisc.geometry.attributes.position.array,disc.geometry.attributes.position.array);
  assert.deepEqual(coolLens.geometry.attributes.position.array,lens.geometry.attributes.position.array);
  assert.equal(coolAxis.rotation.z,axis.rotation.z);
  assert.equal(coolGroup.rotation.x,diskGroup.rotation.x);
  assert.equal(coolAxis.position.distanceTo(axis.position),0);
  cool.update({seconds:4,state:'listening',reduced:true,ratio:1});
  for(const key of ['time','energy','wave','inclination'])
    assert.equal(coolDisc.material.uniforms[key].value,disc.material.uniforms[key].value);
  assert.equal(disc.material.uniforms.opticalEdge.value,1);
  const off=makeOrbScene(T,'warm',false);
  const offAxis=off.scene.children[1],offLens=offAxis.children[0],offDisc=offAxis.children[1].children[0];
  assert.equal(offLens.material.uniforms.opticalEdge.value,0);
  assert.equal(offDisc.material.uniforms.opticalEdge,offLens.material.uniforms.opticalEdge);
  assert.deepEqual(offLens.geometry.attributes.position.array,lens.geometry.attributes.position.array);
  assert.deepEqual(offDisc.geometry.attributes.position.array,disc.geometry.attributes.position.array);
  assert.equal(offLens.material.fragmentShader,lens.material.fragmentShader);
  assert.equal(off.scene.children[0].material.fragmentShader,sphere.material.fragmentShader);
  assert.match(lens.material.fragmentShader,/sampleAccretion\(r\+\.052\*bend/);
  assert.doesNotMatch(lens.material.fragmentShader,/sampler2D|texture\(/);
  // Retain exactly the accepted warm main ridge, not an isolated
  // secondary Gaussian peak/standalone specular circle outside it.
  assert.match(lens.material.fragmentShader,/innerRidge=exp\(-pow\(\(u-\.11\)\/\.14,2\.\)\)/);
  assert.match(lens.material.fragmentShader,/clamp\(\.42\+\.60\*innerRidge,0\.,1\.\)/);
  assert.doesNotMatch(lens.material.fragmentShader,/float outerRibbon|float glint|float extra=/);
  assert.match(lens.material.fragmentShader,/vec4\(color,light.alpha\*path\)/);
  off.dispose();cool.dispose();s.dispose();
});


// Test the actual classic boot logic with exactly its import operation
// replaced by a controllable in-memory promise. No browser, GPU or network
// is implied by this loader ownership/first-paint lifecycle fixture.
function bootFixture(kind,paired=false,quality='balanced'){
  const src=readFileSync(new URL('../web/orb-preview-metrics.js',import.meta.url),'utf8');
  const call="import('/three-orb-preview.mjs')";
  assert.equal(src.split(call).length,2);
  let resolve,reject,loads=0,init=0,restore=null;
  const pending=new Promise((a,b)=>{resolve=a;reject=b});
  const root={dataset:{orbPreview:kind,orbWarm:'0',orbSample:'0',...(paired?{orbRuntime:'paired',orbPalette:'warm',orbOpticalEdge:'true',...(quality==='high'?{orbQuality:'high'}:{})}:{})}};
  const art={hidden:true,removeAttribute(name){assert.equal(name,'hidden');this.hidden=false}};
  const orb={dataset:{},querySelector:s=>s==='.orb-fallback'?art:null};
  const log=[],old={cloneNode(){log.push('clone');return {hidden:false}},replaceWith(node){assert.equal(node.hidden,true);log.push('replace')}};
  const document={documentElement:root,getElementById:id=>id==='summon'?orb:id==='reference-canvas'?old:null,
    createElement(){return {}},head:{appendChild(s){log.push(s.src)}}};
  const window={};
  vm.runInNewContext(src.replace(call,'loadThree()'),{window,document,location:paired?{get hash(){throw Error('paired renderer must not read QA ticket')}}:{hash:''},performance:{now:()=>0},
    loadThree:()=>{loads++;return pending},setTimeout(){throw Error('unexpected metrics timer')}});
  return {window,art,orb,root,log,loads:()=>loads,initialized:()=>init,
    success(){resolve({initializeThreeOrbPreview(metrics,retire){init++;restore=retire;metrics.threeDraw()}})},
    failure(){reject(Error('synthetic load failure'))},restore(){restore?.('unknown');restore?.('unknown')}};
}
test('explicit startup holds original art invisible until exclusive success or one fallback',async()=>{
  const f=bootFixture('three');
  assert.equal(f.loads(),1);assert.equal(f.initialized(),0);
  assert.equal(f.art.hidden,true);assert.deepEqual(f.log,[]);
  f.success();await Promise.resolve();await Promise.resolve();
  assert.equal(f.initialized(),1);assert.equal(f.art.hidden,true);assert.deepEqual(f.log,[]);
  assert.equal(f.window.XukongThreeOrbMetrics.snapshot().renderer,'hardware');
  // Simulate a module-owned retirement, after release. Boot may fall
  // back exactly once even if the module reports retirement twice.
  f.restore();assert.equal(f.art.hidden,false);
  assert.deepEqual(f.log,['clone','replace','/layered-orb.js']);
  assert.equal(f.orb.dataset.threeFallback,'true');
  assert.equal(f.window.XukongThreeOrbMetrics.snapshot().status,'fallback');
  const failed=bootFixture('three');
  failed.failure();await Promise.resolve();await Promise.resolve();
  assert.equal(failed.initialized(),0);
  assert.equal(failed.art.hidden,false);
  assert.deepEqual(failed.log,['clone','replace','/layered-orb.js']);
  const ordinary=bootFixture('canvas2d');
  assert.equal(ordinary.loads(),0);assert.deepEqual(ordinary.log,[]);
});


test('opted-in actual paired renderer has no QA metric ticket and restores original geometry on fallback',async()=>{
  const f=bootFixture('three',true,'high');
  assert.equal(f.art.hidden,true);assert.equal(f.root.dataset.orbPreview,'three');
  assert.equal(f.loads(),1);assert.deepEqual(f.log,[]);
  f.success();await Promise.resolve();await Promise.resolve();
  assert.equal(f.root.dataset.orbRuntime,'paired');assert.equal(f.initialized(),1);
  assert.equal(f.window.XukongThreeOrbMetrics.snapshot().qualityEffective,'high');
  f.window.__kwOrbPreviewMetrics.quality('balanced');f.window.__kwOrbPreviewMetrics.quality('high');
  assert.equal(f.window.XukongThreeOrbMetrics.snapshot().qualityEffective,'balanced');
  assert.equal(f.art.hidden,true);assert.deepEqual(f.log,[]);
  f.restore();
  assert.equal(f.root.dataset.orbPreview,undefined);assert.equal(f.root.dataset.orbRuntime,undefined);
  assert.equal(f.root.dataset.orbQuality,undefined);assert.equal(f.window.XukongThreeOrbMetrics.snapshot().qualityEffective,'unknown');
  assert.equal(f.art.hidden,false);
  assert.deepEqual(f.log,['clone','replace','/layered-orb.js']);
});
test('motion serial, one completion accent, bounded phase and reduced-motion freeze',()=>{
  const a=createOrbMotionAnimator(),fact=(mode,transition,completion=0)=>({mode,transition,completion});
  const first=a.advance(1,fact('standby',1));
  const listen=a.advance(1.05,fact('listening',2));
  assert.ok(listen.roll<first.roll&&listen.roll>Math.PI*3/180);
  assert.ok(listen.inclination<first.inclination&&listen.inclination>Math.PI*63/180);
  assert.ok(listen.phase>first.phase&&listen.phase-first.phase<.12);
  const large=a.advance(99,fact('listening',2));assert.ok(large.phase-listen.phase<.30);
  const still=a.advance(99.1,fact('listening',2),true);assert.equal(still.phase,large.phase);
  assert.equal(still.inclination,Math.PI*63/180);
  const resume=a.advance(99.15,fact('thinking',3));assert.ok(resume.phase>still.phase&&resume.phase-still.phase<.2);assert.ok(resume.inwardPhase>still.inwardPhase);
  a.advance(99.2,fact('complete',4,1));
  assert.ok(a.advance(99.3,fact('complete',4,1)).completionAccent>0);
  for(let i=0;i<12;i++)a.advance(99.4+i*.1,fact('complete',4,1));
  assert.equal(a.advance(101,fact('complete',4,1)).completionAccent,0);
  assert.equal(a.advance(101.1,fact('complete',3,0)).mode,'uncertain');
  assert.equal(a.advance(101.2,fact('complete',4,1)).completionAccent,0);
  assert.equal(a.advance(101.3,fact('acting',4,1)).mode,'uncertain'); // same serial cannot change mode
  assert.equal(readOrbMotion({orbMotion:'complete',orbMotionTransition:'1',orbMotionCompletion:'2'}).mode,'uncertain');
  assert.equal(a.advance(101.4,fact('complete',4,1)).completionAccent,0);
  for(const malformed of [{orbMotion:'acting',orbMotionTransition:'-1',orbMotionCompletion:'0'},
    {orbMotion:'bogus',orbMotionTransition:'2',orbMotionCompletion:'0'}])assert.equal(readOrbMotion(malformed).mode,'uncertain');
  assert.deepEqual(readOrbMotion({orbMotion:'waiting',orbMotionTransition:'2',orbMotionCompletion:'0'}),fact('waiting',2));
  assert.equal(motionFrameState('thinking'),'active');assert.equal(motionFrameState('acting'),'active');
  assert.equal(motionFrameState('uncertain'),'standby');assert.equal(frameBudget(motionFrameState('acting'),false,true),0);
});
test('one actual Three axis, lens inclination and time ease together',{skip:!process.env.KOUWEN_THREE_QA_MODULE_DIR},async()=>{
  const T=await import(pathToFileURL(path.join(process.env.KOUWEN_THREE_QA_MODULE_DIR,'three.module.min.js')).href);
  const s=makeOrbScene(T),axis=s.scene.children[1],lens=axis.children[0],group=axis.children[1],disc=group.children[0],motes=group.children[1];
  const step=(seconds,mode,transition,completion=0,hover=null)=>s.update({seconds,state:'standby',motion:{mode,transition,completion},hover});
  step(1,'standby',1);
  const base=axis.rotation.z,inc=disc.material.uniforms.inclination.value;
  step(1.05,'listening',2);assert.ok(axis.rotation.z<base);assert.ok(axis.rotation.z>Math.PI*3/180);
  assert.ok(disc.material.uniforms.inclination.value<inc);assert.equal(group.rotation.x,-disc.material.uniforms.inclination.value);
  assert.equal(lens.material.uniforms.inclination,disc.material.uniforms.inclination);
  assert.match(lens.material.vertexShader,/minor=cos\(inclination\)/);
  assert.equal(lens.material.uniforms.time,disc.material.uniforms.time);assert.equal(motes.material.uniforms.time,disc.material.uniforms.time);
  s.scene.updateMatrixWorld(true);assert.ok(axis.localToWorld(new T.Vector3()).distanceTo(s.scene.children[0].localToWorld(new T.Vector3()))<1e-9);
  const t=disc.material.uniforms.time.value;step(1.10,'thinking',3);
  assert.ok(disc.material.uniforms.inwardPhase.value>0);
  assert.equal(lens.material.uniforms.inwardPhase,disc.material.uniforms.inwardPhase);
  step(1.15,'acting',4);
  assert.ok(disc.material.uniforms.time.value>t);assert.equal(group.rotation.x,-lens.material.uniforms.inclination.value);
  assert.equal(s.scene.scale.y,.95);
  // All sustained state angles and their bounded transition remain
  // wholly in the original 176×139 shaped carrier (no wider hit region).
  let now=1.15,serial=4;
  for(const mode of ['standby','listening','waiting','thinking','acting','complete','stopping','failed','uncertain']){
    for(let f=0;f<16;f++){
      now+=.05;step(now,mode,++serial,0,{active:true,x:f%2?1:-1,y:f%2?1:-1});
      s.scene.updateMatrixWorld(true);
      for(let a=0;a<360;a+=12){
        const q=a*Math.PI/180;
        for(const r of [1.005,1.23,1.6,2.1,2.58]){
          const dx=r*Math.cos(q),dy=r*Math.sin(q),smooth=(lo,hi,v)=>{
            const f=Math.max(0,Math.min(1,(v-lo)/(hi-lo)));return f*f*(3-2*f);
          };
          const fold=Math.exp(-(((r-1.23)/.48)**2))*(1-smooth(1.75,2.52,r))*(.55*smooth(.02,1,dy)-.34*smooth(.02,1,-dy));
          const p=disc.localToWorld(new T.Vector3(dx,dy,fold));
          const x=p.x*176/(s.camera.right-s.camera.left),y=p.y*139/(s.camera.top-s.camera.bottom);
          assert.ok(Math.max(0,Math.abs(x)-18)**2+y*y<71*71,mode);
        }
      }
    }
  }
  s.dispose();
});


test('explicit local authored animation demo cycles, labels every stage and pauses reduced motion',()=>{
  const demo=createOrbMotionDemo(),motion=createOrbMotionAnimator();
  const seen=new Set();
  let frame;
  for(let i=0;i<=400;i++){
    frame=demo.advance(i*.05);seen.add(frame.fact.mode);
    assert.ok(frame.label.startsWith('演示 · '));
    const p=motion.advance(i*.05,frame.fact);
    assert.equal(p.mode,frame.fact.mode);
    assert.ok(frame.fact.completion<=frame.fact.transition);
  }
  assert.deepEqual([...seen],['standby','listening','thinking','acting','complete','stopped']);
  assert.equal(frame.fact.mode,'standby');assert.equal(frame.fact.completion,1);
  const paused=demo.advance(20.05,true);assert.deepEqual(paused,frame);
  assert.deepEqual(demo.advance(40,true),paused);
  const resumed=demo.advance(40.05);assert.deepEqual(resumed.fact,paused.fact);
  const renderer=readFileSync(new URL('../web/three-orb-preview.mjs',import.meta.url),'utf8');
  assert.match(renderer,/demoRequested=document.documentElement.dataset.orbMotionDemo==='true'/);
  assert.match(renderer,/fact=demo\?demoFact:readOrbMotion\(body\)/);
  assert.doesNotMatch(renderer,/XukongPet\.render|XukongPet\.observeHost|\/api\/command/);
});


test('seeded idle changes posture at irregular low-frequency intervals; motion remains bounded',()=>{
  const a=createOrbMotionAnimator(),b=createOrbMotionAnimator(),fact={mode:'standby',transition:1,completion:0};
  const values=[];
  let prev=-Infinity;
  for(let i=0;i<=700;i++){
    const t=i*.05,p=a.advance(t,fact),q=b.advance(t,fact);
    assert.deepEqual(p,q);assert.ok(p.phase>=prev);prev=p.phase;
    assert.ok(p.roll>=11*Math.PI/180&&p.roll<=25*Math.PI/180);
    assert.ok(p.inclination>=71*Math.PI/180&&p.inclination<=81*Math.PI/180);
    assert.ok(Math.abs(p.offsetX)<=.09&&Math.abs(p.offsetY)<=.09);
    if(i%60===0)values.push([p.roll,p.inclination].map(x=>Math.round(x*1000)).join(':'));
  }
  assert.ok(new Set(values).size>=4,values.join(','));
});
test('mouse hover uses only trusted own coordinate event and visibly eases inside scene bounds',()=>{
  const q={left:10,top:20,right:110,bottom:120};
  const e={isTrusted:true,isPrimary:true,pointerType:'mouse',clientX:85,clientY:45};
  const h=localOrbHover(q,e);assert.deepEqual(h,{active:true,x:.5,y:-.5});
  for(const bad of [{...e,isTrusted:false},{...e,isPrimary:false},{...e,pointerType:'touch'},{...e,clientX:120}])
    assert.equal(localOrbHover(q,bad),null);
  assert.equal(localOrbHover(q,e,true),null);
  const a=createOrbMotionAnimator(),f={mode:'standby',transition:1,completion:0};
  const p=a.advance(0,f);
  for(let i=1;i<=12;i++)a.advance(i*.05,f,false,h);
  const hover=a.advance(.65,f,false,h);
  assert.ok(hover.roll>p.roll&&hover.offsetX>0&&hover.offsetY>0);
  assert.ok(hover.offsetX<=.09&&hover.offsetY<=.09);
  const released=a.advance(.7,f,false,null);assert.ok(released.offsetX<hover.offsetX);
  const still=a.advance(.8,f,true,h);assert.equal(still.offsetX,0);assert.equal(still.offsetY,0);
  const src=readFileSync(new URL('../web/three-orb-preview.mjs',import.meta.url),'utf8');
  assert.match(src,/orb.addEventListener\('pointerenter',track/);
  assert.match(src,/orb.addEventListener\('pointermove',track/);
  assert.match(src,/orb.hasPointerCapture\(e.pointerId\)/);
  assert.match(src,/follows=\(\)=>document.body.dataset.appearanceFollow!=='false'/);
  assert.match(src,/hover:orb.dataset.drag==='dragging'\|\|!follows\(\)\?null:hover/);
  assert.doesNotMatch(src,/window.addEventListener\('pointermove'|document.addEventListener\('pointermove'/);
});

test('selected high budget is explicit, pixel bounded and never automatically upgrades',()=>{
  assert.equal(frameBudget('standby',false,false,'high'),45);
  assert.equal(frameBudget('active',false,false,'high'),1000/30);
  assert.equal(frameBudget('active',true,true,'high'),0);
  assert.deepEqual(rasterBudget(false,8,'high'),{width:330,height:261,pixelRatio:1.5});
  assert.deepEqual(rasterBudget(true,NaN,'high'),{width:228,height:180,pixelRatio:1});
  const q=createQualityGuard('high');
  assert.equal(q.observe(0,45,true),'high');
  assert.equal(q.observe(150,45,true),'high');
  assert.equal(q.observe(195,45,true),'high');
  q.reset(); q.observe(200,45,true);
  for(let i=1;i<=5;i++)assert.equal(q.observe(200+i*150,45,true),'high');
  assert.equal(q.observe(1100,45,true),'balanced');
  q.reset();assert.equal(q.observe(2000,34,true),'balanced');
  assert.equal(createQualityGuard().current(),'balanced');
  assert.throws(()=>createQualityGuard('arbitrary'));
});

// Execute the actual renderer's scheduler/ownership logic, replacing
// only import bindings, DOM and GL. This is not a GPU timing measurement.
function schedulerFixture({quality='high',gpu='Intel fixture GPU',failResize=false}={}){
  const src=readFileSync(new URL('../web/three-orb-preview.mjs',import.meta.url),'utf8');
  const controls={localGpuClass,frameBudget,rasterBudget,readOrbMotion,motionFrameState,createOrbMotionDemo,localOrbHover,createQualityGuard};
  const handlers=new Map(),timers=new Map(),frames=new Map(),log=[],sizes=[],metrics=[];
  let serial=0,now=0,created=0,draws=0;
  const on=(k,f)=>handlers.set(k,f);
  const gl={NO_ERROR:0,getError:()=>0,isContextLost:()=>false,
    getExtension(name){return name==='WEBGL_debug_renderer_info'?{UNMASKED_RENDERER_WEBGL:1}:name==='WEBGL_lose_context'?{loseContext(){log.push('lose')}}:null},
    getParameter:()=>gpu};
  const canvas={hidden:true,getContext(name){assert.equal(name,'webgl2');log.push('context');return gl},addEventListener:on};
  const orb={dataset:{},addEventListener:on};
  const root={dataset:{orbRuntime:'paired',orbQuality:quality,orbPalette:'warm',orbOpticalEdge:'true'}};
  const body={dataset:{orbMotion:'standby',orbMotionTransition:'1',orbMotionCompletion:'0'}};
  const document={hidden:false,documentElement:root,body,getElementById(id){return id==='summon'?orb:id==='reference-canvas'?canvas:null},
    addEventListener:on};
  const reduced={matches:false,addEventListener(){}},contrast={matches:false,addEventListener(){}};
  class Renderer {
    constructor(){created++;this.shadowMap={};log.push('create')}
    setClearColor(){}
    setPixelRatio(value){assert.equal(value,1)}
    setSize(w,h){if(failResize)throw Error('synthetic allocation failure');sizes.push([w,h])}
    render(){draws++}
    dispose(){log.push('rendererDispose')}
  }
  const scope={controls,makeOrbScene(){return {scene:{},camera:{},update(){},dispose(){log.push('sceneDispose')}}},
    loadThree:async()=>({WebGLRenderer:Renderer,SRGBColorSpace:'srgb'}),
    document,window:{addEventListener:on},innerHeight:540,devicePixelRatio:1,matchMedia:q=>q.includes('reduced-motion')?reduced:contrast,
    MutationObserver:class {observe(){}},performance:{now:()=>now},
    requestAnimationFrame(f){const n=++serial;frames.set(n,f);return n},
    cancelAnimationFrame(n){frames.delete(n)},setTimeout(f,delay){const n=++serial;timers.set(n,[now+delay,f]);return n},
    clearTimeout(n){timers.delete(n)}};
  const module=src.replace(/^import \{makeOrbScene\}.*\n/m,'')
    .replace(/^import \{([^\n]+)\} from '\.\/three-orb-controls\.mjs';/m,'const {$1}=controls;')
    .replace("import('/three-r180/three.module.min.js')","loadThree()")
    .replace('export function initializeThreeOrbPreview','function initializeThreeOrbPreview');
  assert.notEqual(module,src);assert.doesNotMatch(module,/^import /m);
  vm.runInNewContext(module+'\nthis.initialize=initializeThreeOrbPreview;',scope);
  scope.initialize({callback(){},threeDraw(){},quality(v){metrics.push(v)}},kind=>log.push('fallback:'+kind));
  return {log,sizes,metrics,canvas,created:()=>created,draws:()=>draws,pending:()=>timers.size+frames.size,
    ready:async()=>{await Promise.resolve();await Promise.resolve();await Promise.resolve()},
    visibility(hidden){document.hidden=hidden;handlers.get('visibilitychange')()},
    step(t){now=t;for(const [n,[due,f]] of [...timers])if(due<=t){timers.delete(n);f()}
      for(const [n,f] of [...frames]){frames.delete(n);f(t)}
      assert.ok(timers.size+frames.size<=1,'one timer or RAF only')},
    lose(){handlers.get('webglcontextlost')({preventDefault(){}})}};
}
test('actual paired render loop demotes only sustained visible high gaps, without a second renderer',async()=>{
  const f=schedulerFixture();await f.ready();f.step(0);
  assert.deepEqual(f.sizes,[[330,261]]);assert.equal(f.created(),1);
  // A suspension is not evidence of sustained slow rendering.
  f.visibility(true);assert.equal(f.pending(),0);f.step(2000);assert.equal(f.draws(),1);
  f.visibility(false);f.step(2000);
  for(let i=1;i<=5;i++){f.step(2000+i*150);assert.deepEqual(f.sizes,[[330,261]]);}
  f.step(2900);assert.deepEqual(f.sizes,[[330,261],[220,174]]);
  assert.deepEqual(f.metrics,['balanced']);assert.equal(f.created(),1);
  f.step(3000);f.visibility(true);f.step(5000);f.visibility(false);f.step(5000);
  assert.equal(f.created(),1);assert.deepEqual(f.sizes,[[330,261],[220,174]]);
  f.lose();assert.equal(f.pending(),0);
  assert.deepEqual(f.log,['context','create','sceneDispose','rendererDispose','lose','fallback:unknown']);
});
test('high allocation failure and unverified hardware retire before the original renderer is restored',async()=>{
  const allocation=schedulerFixture({failResize:true});await allocation.ready();allocation.step(0);
  assert.equal(allocation.draws(),0);assert.equal(allocation.pending(),0);
  assert.deepEqual(allocation.log,['context','create','sceneDispose','rendererDispose','lose','fallback:unknown']);
  const soft=schedulerFixture({gpu:'llvmpipe (Intel)'});await soft.ready();soft.step(0);
  assert.equal(soft.created(),0);assert.equal(soft.draws(),0);assert.equal(soft.pending(),0);
  assert.deepEqual(soft.log,['context','lose','fallback:software']);
});
