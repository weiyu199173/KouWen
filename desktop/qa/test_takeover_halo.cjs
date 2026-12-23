'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict');
const {geometry,materials,renderFrame,PHASES}=require('./takeover_halo.js');
test('only bounded edge strips and a small chamfered plate are allocated, never a desktop pixel buffer',()=>{
  for(const [w,h] of [[360,220],[960,540],[1920,1080],[3840,2160]]){
    const g=geometry(w,h);
    assert.ok(g.edge>=24&&g.edge<=58);assert.ok(g.badge.width<=286);
    assert.equal(g.badge.x+g.badge.width/2,w/2);
    assert.equal(g.badge.y,0,'open directly to the edge, no independent raised card');
    assert.ok(g.badge.y+g.badge.height<h/2);
    const m=materials(w,h,1);
    assert.equal(m.edges.length,4);assert.deepEqual(m.edges.map(x=>x.angle),[0,90,180,270]);
    for(const e of m.edges){
      assert.ok(e.texture.width<=580);assert.equal(e.texture.height,g.edge);
      assert.equal(e.texture.pixels.length,e.texture.height*e.texture.width*4);
    }
    assert.equal(m.plate.width,g.badge.width);assert.equal(m.plate.height,g.badge.height);
  }
});
test('only locally generated embedded textures are used for static proof and every phase denies real takeover',()=>{
  for(const [phase,label] of Object.entries(PHASES)){
    const svg=renderFrame(960,540,3,phase,false);
    assert.ok(svg.includes(label));assert.match(svg,/效果演示 · 未接管/);
    assert.equal((svg.match(/<text text-anchor="middle" x="480"/g)||[]).length,2);
    assert.equal((svg.match(/xlink:href="data:image\/png;base64,/g)||[]).length,5);
    assert.doesNotMatch(svg,/<rect\b|<foreignObject\b|<script\b|backdrop-filter|href="https?:|href="file:/);
  }
});
test('actual generated material has transparent quiet areas and non-uniform bright local caustics',()=>{
  const m=materials(1280,720,2.8);
  for(const {texture} of m.edges){
    let bright=0,blank=0,dark=0,quietColumns=0,hotColumns=0;
    for(let x=0;x<texture.width;x++){
      let peak=0;
      for(let y=0;y<texture.height;y++){
        const i=(y*texture.width+x)*4, p=texture.pixels,a=p[i+3];
        if(a===0)blank++;
        if(a>90&&p[i]<70&&p[i+1]<70)dark++;
        if(a>180&&p[i]>215&&p[i+1]>175)bright++;
        peak=Math.max(peak,p[i]*a/255);
      }
      if(peak<95)quietColumns++;
      if(peak>180)hotColumns++;
    }
    assert.ok(blank>0&&dark>0&&bright>0,{blank,dark,bright});
    assert.ok(quietColumns>0&&hotColumns>0,{quietColumns,hotColumns});
  }
});
test('local material changes over time, never depends on screen data; reduced motion is deterministic',()=>{
  const a=materials(960,540,1),b=materials(960,540,2);
  assert.notDeepEqual(a.edges[0].texture.pixels,b.edges[0].texture.pixels);
  assert.notDeepEqual(a.plate.pixels,b.plate.pixels);
  assert.deepEqual(materials(960,540,1,'acting',true),materials(960,540,120,'acting',true));
});
test('iconless recessed well has continuous graphite interior and luminous particles stay on its inside edges',()=>{
  for(const time of [0,1.1,2.8,7.1]){
    const m=materials(1120,630,time),p=m.plate.pixels;
    for(let y=14;y<m.plate.height-14;y++)for(let x=32;x<m.plate.width-32;x++){
      const i=(y*m.plate.width+x)*4;
      assert.ok(Math.max(p[i],p[i+1],p[i+2])<100,'no small bright orb/ring or icon in well');
      assert.ok(p[i+3]>220,'text well has a readable dark interior');
    }
    // At the top-centre, the well extends from the physical workarea
    // edge without a top bevel, glow or gap.
    const inlet=(Math.floor(m.plate.width/2))*4;
    assert.ok(p[inlet+3]>220&&Math.max(p[inlet],p[inlet+1],p[inlet+2])<100);
    assert.equal(p[(m.plate.height-1)*m.plate.width*4+3],0,'lower chamfer is cut away');
    for(const {texture} of m.edges){
      const ratios=[];
      for(let i=0;i<texture.pixels.length;i+=4){
        const [r,g,b,a]=texture.pixels.subarray(i,i+4);
        if(a>180&&r>215&&g>175)ratios.push(Math.min(g/r,b/r+.25));
      }
      assert.ok(ratios.length>0);
      ratios.sort((a,b)=>a-b);assert.ok(ratios[Math.floor(ratios.length/2)]>.83,'pale original-pet gold, not orange-red');
    }
  }
});
test('native Canvas receives only four generated strips, one plate and two centered clear labels',()=>{
  const calls=[], texts=[], make=()=>{const c={width:0,height:0};c.ownerDocument={createElement:()=>make()};
    const ctx={setTransform(){},clearRect(){calls.push('clear')},putImageData(){calls.push('texture')},save(){},restore(){},
      translate(){},rotate(){},drawImage(){calls.push('paint')},fillText(label,x){texts.push({label,x,align:this.textAlign})}};
    c.getContext=()=>ctx;return c;};
  const old=global.ImageData;global.ImageData=class{constructor(p,w,h){assert.equal(p.length,w*h*4)}};
  try{
    const canvas=make();
    require('./takeover_halo.js').paintFrame(canvas,960,540,2,'acting',false,1);
    assert.equal(calls.filter(x=>x==='clear').length,1);
    assert.equal(calls.filter(x=>x==='texture').length,5);
    assert.equal(calls.filter(x=>x==='paint').length,5);
    assert.deepEqual(texts,[{label:'叩问接管',x:480,align:'center'},{label:'效果演示 · 未接管',x:480,align:'center'}]);
  }finally{global.ImageData=old}
});
test('unknown phase/bad geometry is rejected before drawing',()=>{
  for(const [w,h] of [[0,540],[359,220],[360,219],[8193,220],[Infinity,540],[960,NaN]])
    assert.throws(()=>renderFrame(w,h));
  for(const phase of ['real','<script>','__proto__',null,1])
    assert.throws(()=>renderFrame(960,540,1,phase,false));
  for(const time of [NaN,Infinity,-1])assert.throws(()=>renderFrame(960,540,time));
  assert.throws(()=>renderFrame(960,540,1,'acting','true'));
});
