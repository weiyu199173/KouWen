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
  assert.equal(frameBudget('standby',false,false),84);
  assert.equal(frameBudget('active',false,false),34);
  assert.equal(frameBudget('standby',true,false),34);
  assert.equal(frameBudget('active',true,true),0);
  assert.deepEqual(rasterBudget(false,8),{width:184,height:145,pixelRatio:1.5});
  assert.deepEqual(rasterBudget(true,NaN),{width:112,height:88,pixelRatio:1});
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
  const sphere=s.scene.children[0],tilt=s.scene.children[1],disc=tilt.children[0].children[0],motes=tilt.children[0].children[1];
  assert.equal(sphere.geometry.parameters.radius,.99);
  assert.ok(disc.geometry.parameters.width/(sphere.geometry.parameters.radius*2)>2.5);
  assert.equal(sphere.material.depthWrite,true);
  assert.equal(disc.material.transparent,true);
  assert.equal(disc.material.depthTest,true);
  assert.equal(disc.material.depthWrite,false);
  assert.equal(motes.geometry.attributes.position.count,56);
  const near=disc.localToWorld(new T.Vector3(0,-1.4,0)),far=disc.localToWorld(new T.Vector3(0,1.4,0));
  assert.ok(near.z>far.z&&near.y<far.y);
  s.update({seconds:1,state:'standby',intensity:1,ratio:1});
  const old=disc.material.uniforms.energy.value;
  s.update({seconds:1,state:'listening',intensity:1,reduced:false,ratio:1});
  assert.ok(disc.material.uniforms.energy.value>old);
  s.dispose();
});
