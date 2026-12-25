import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import {createHash} from 'node:crypto';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {classifyRenderer,localGpuClass,rasterBudget,frameBudget} from '../web/three-orb-controls.mjs';
import {orbVisualState,makeOrbScene} from '../web/three-orb-scene.mjs';
import {VERT,FRAG,GARGANTUA} from '../web/dsh-blackhole-mit/shaders.mjs';
import {originalViewport,originalFrameInterval,originalUniforms} from '../web/dsh-blackhole-preview.mjs';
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
  assert.doesNotMatch(original,/three-orb-preview\.mjs|dsh-blackhole-preview\.mjs|orb-preview-metrics/);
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
  const sphere=s.scene.children[0],lens=s.scene.children[1],tilt=s.scene.children[2],disc=tilt.children[0].children[0],motes=tilt.children[0].children[1];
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
  assert.equal(s.scene.children.length,3);
  assert.equal(lens.material.transparent,true);
  assert.equal(lens.material.depthTest,true);
  assert.equal(lens.material.depthWrite,false);
  assert.equal(lens.geometry.attributes.position.count,194);
  const lp=lens.geometry.attributes.position.array,ys=Array.from(lp).filter((_,i)=>i%3===1);
  assert.ok(Math.min(...ys)<-1.1&&Math.max(...ys)>1.2);
  assert.equal(disc.geometry.parameters.widthSegments,32);
  assert.match(disc.material.vertexShader,/p.z\+=inner/);
  assert.ok(lens.geometry.attributes.position.array.every((v,i)=>i%3!==2||v<0));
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
  assert.ok(disc.material.uniforms.time.value>t0);
  assert.equal(disc.material.uniforms.time.value,motes.material.uniforms.time.value);
  assert.equal(disc.material.uniforms.time.value,lens.material.uniforms.time.value);
  s.update({seconds:1,state:'listening',intensity:1,reduced:false,ratio:1});
  assert.ok(disc.material.uniforms.energy.value>old);
  s.update({seconds:4,state:'listening',reduced:true,ratio:1});
  assert.equal(disc.material.uniforms.time.value,0);
  assert.equal(lens.material.uniforms.time.value,0);
  assert.equal(motes.material.uniforms.time.value,0);
  s.dispose();
});


// Test the actual classic boot logic with exactly its import operation
// replaced by a controllable in-memory promise. No browser, GPU or network
// is implied by this loader ownership/first-paint lifecycle fixture.
function bootFixture(kind){
  const src=readFileSync(new URL('../web/orb-preview-metrics.js',import.meta.url),'utf8');
  const call="import('/three-orb-preview.mjs')",other="import('/dsh-blackhole-preview.mjs')";
  assert.equal(src.split(call).length,2);assert.equal(src.split(other).length,2);
  let resolve,reject,loads=0,init=0,restore=null;
  const pending=new Promise((a,b)=>{resolve=a;reject=b});
  const root={dataset:{orbPreview:kind,orbWarm:'0',orbSample:'0'}};
  const art={hidden:true,removeAttribute(name){assert.equal(name,'hidden');this.hidden=false}};
  const orb={dataset:{},querySelector:s=>s==='.orb-fallback'?art:null};
  const log=[],old={cloneNode(){log.push('clone');return {hidden:false}},replaceWith(node){assert.equal(node.hidden,true);log.push('replace')}};
  const document={documentElement:root,getElementById:id=>id==='summon'?orb:id==='reference-canvas'?old:null,
    createElement(){return {}},head:{appendChild(s){log.push(s.src)}}};
  const window={};
  vm.runInNewContext(src.replace(call,'loadThree()').replace(other,'loadOriginal()'),{window,document,location:{hash:''},performance:{now:()=>0},
    loadThree:()=>{assert.equal(kind,'three');loads++;return pending},loadOriginal:()=>{assert.equal(kind,'dsh-blackhole');loads++;return pending},setTimeout(){throw Error('unexpected metrics timer')}});
  return {window,art,orb,log,loads:()=>loads,initialized:()=>init,
    success(){const initialize=(metrics,retire)=>{init++;restore=retire;metrics.threeDraw()};resolve(kind==='three'?{initializeThreeOrbPreview:initialize}:{initializeOriginalBlackholePreview:initialize})},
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


test('the named upstream preview imports the exact unmodified original shader and fixed Gargantua parameters',()=>{
  const lock=JSON.parse(readFileSync(new URL('../web/dsh-blackhole-mit/lock.json',import.meta.url),'utf8'));
  const sha=x=>createHash('sha256').update(x).digest('hex');
  assert.equal(lock.commit,'dbe2e5a08b071ad2d93060c023776583cd6eb4a1');
  assert.equal(sha(VERT),'a0e75df6d536117a320413c71bf8613881595c2bf3ecb92c74f154a20e705063');
  assert.equal(sha(FRAG),'721bfaac583a5307c09f9a5aec5dd93d8a34b5d3d8df3556e88bfc7eba7baed8');
  assert.equal(sha(VERT),lock.vertexSha256);assert.equal(sha(FRAG),lock.fragmentSha256);
  const lic=readFileSync(new URL('../web/dsh-blackhole-mit/LICENSE',import.meta.url),'utf8');
  assert.match(lic,/Copyright \(c\) 2026 s13k/);assert.match(lic,/Copyright \(c\) 2026 MakkiShizu/);
  assert.deepEqual(originalViewport(false),{width:176,height:139,dpr:1});
  assert.deepEqual(originalViewport(true),{width:132,height:104,dpr:1});
  assert.equal(originalFrameInterval(false,false),56);assert.equal(originalFrameInterval(true,false),42);
  assert.equal(originalFrameInterval(true,true),0);
  const u=originalUniforms(176,139,1.2);
  assert.equal(u.uMode,2);assert.equal(u.uLevel,1);assert.equal(u.uFollowWeight,1);
  assert.deepEqual(u.uFollowPos,[.5,.47]);assert.equal(u.uSky,0);assert.equal(u.uSkyOpacity,0);assert.equal(u.uStarGain,0);
  assert.equal(u.uSteps,48);assert.equal(u.uHoleOpacity,1);assert.equal(u.uRot,.24);
  for(const [a,b] of Object.entries({diskTemp:'uDiskTemp',diskIncl:'uDiskIncl',diskRoll:'uDiskRoll',diskInner:'uDiskInner',diskOuter:'uDiskOuter',diskOpacity:'uDiskOpacity',dopplerMix:'uDopplerMix',diskBeam:'uDiskBeam',diskGain:'uDiskGain',diskContrast:'uDiskContrast',diskWind:'uDiskWind',diskSpeed:'uDiskSpeed',exposure:'uExposure'}))assert.equal(u[b],GARGANTUA[a]);
  const radius=Math.sqrt(u.uTokenAreaMax*(176/139)/Math.PI)*(u.uHoleRadius/.08)*139;
  assert.ok(Math.abs(radius-31)<1e-8);
  const adapter=readFileSync(new URL('../web/dsh-blackhole-preview.mjs',import.meta.url),'utf8');
  assert.match(adapter,/gl.drawArrays\(gl.TRIANGLES,0,3\)/);
  assert.doesNotMatch(adapter,/makeOrbScene|WebGLRenderer|sessionController|fetch\(/);
  assert.match(adapter,/failIfMajorPerformanceCaveat:true/);assert.match(adapter,/kind!=='hardware'/);
});
test('original upstream startup selects only that module; failure restores one fallback',async()=>{
  const f=bootFixture('dsh-blackhole');
  assert.equal(f.loads(),1);assert.equal(f.art.hidden,true);assert.deepEqual(f.log,[]);
  f.success();await Promise.resolve();await Promise.resolve();
  assert.equal(f.initialized(),1);assert.equal(f.art.hidden,true);assert.deepEqual(f.log,[]);
  f.restore();assert.deepEqual(f.log,['clone','replace','/layered-orb.js']);
  const failed=bootFixture('dsh-blackhole');failed.failure();await Promise.resolve();await Promise.resolve();
  assert.equal(failed.initialized(),0);assert.deepEqual(failed.log,['clone','replace','/layered-orb.js']);
});
