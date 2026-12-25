import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {classifyRenderer,localGpuClass,rasterBudget,frameBudget} from '../web/three-orb-controls.mjs';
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
  assert.match(preview,/retired=true;release\(\);[\s\S]*?canvas\.replaceWith\(fresh\);[\s\S]*?script\.src='\/layered-orb.js'/);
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
  assert.equal(disc.material.transparent,true);
  assert.equal(disc.material.depthTest,true);
  assert.equal(disc.material.depthWrite,false);
  assert.equal(motes.geometry.attributes.position.count,72);
  assert.equal(s.scene.children.length,3);
  assert.equal(lens.material.transparent,true);
  assert.equal(lens.material.depthTest,true);
  assert.equal(lens.material.depthWrite,false);
  assert.equal(lens.geometry.attributes.position.count,130);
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
