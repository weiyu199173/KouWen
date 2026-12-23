'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict');
const {geometry,renderFrame,PHASES}=require('./takeover_halo.js');
test('four narrow edge strips and small badge fit supported logical monitor bounds',()=>{
  for(const [w,h] of [[360,220],[960,540],[1920,1080],[3840,2160]]){
    const g=geometry(w,h);
    assert.ok(g.edge>=22&&g.edge<=46);
    assert.ok(g.badge.x>g.edge/2);
    assert.ok(g.badge.width<=334);
    assert.ok(g.badge.y+g.badge.height< h/2);
    const svg=renderFrame(w,h,0);
    assert.match(svg,/id="edgeClip"/);
    assert.match(svg,/<g clip-path="url\(#edgeClip\)" pointer-events="none">/);
    assert.match(svg,/id="badgeClip"/);
    assert.doesNotMatch(svg,/<rect\b|<image\b|<foreignObject\b|<script\b|href=|backdrop-filter/);
  }
});
test('only the fixed synthetic demo state labels can render and they always deny real takeover',()=>{
  for(const [phase,label] of Object.entries(PHASES)){
    const svg=renderFrame(1280,720,3,phase,false);
    assert.ok(svg.includes(label));
    assert.match(svg,/效果演示 · 未接管/);
    assert.doesNotMatch(svg,/href=|https?:\/\/(?!www\.w3\.org)/);
  }
});
test('liquid contour and gold/black synthetic particles advance deterministically without full-screen fill',()=>{
  const a=renderFrame(1280,720,1,'acting',false);
  const b=renderFrame(1280,720,2,'acting',false);
  assert.notEqual(a,b);assert.equal(a,renderFrame(1280,720,1,'acting',false));
  assert.equal((a.match(/<ellipse\b/g)||[]).length,13); // twelve edge particles + core ring
  assert.equal((a.match(/<circle\b/g)||[]).length,11); // nine badge particles + two core disks
});
test('reduced motion makes the exact generated frame static',()=>{
  assert.equal(renderFrame(960,540,1,'acting',true),renderFrame(960,540,120,'acting',true));
});
test('bad geometry or unrecognized demo option is rejected, not interpolated as markup',()=>{
  for(const [w,h] of [[0,540],[359,220],[360,219],[8193,220],[Infinity,540],[960,NaN]])
    assert.throws(()=>renderFrame(w,h));
  for(const phase of ['real','<script>','__proto__',null,1])
    assert.throws(()=>renderFrame(960,540,1,phase,false));
  for(const time of [NaN,Infinity,-1])assert.throws(()=>renderFrame(960,540,time));
  assert.throws(()=>renderFrame(960,540,1,'acting','true'));
});
