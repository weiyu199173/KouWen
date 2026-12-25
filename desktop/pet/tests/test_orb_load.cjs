'use strict';
// Actual shipped renderers/layout in a deterministic virtual clock/DOM.
// No WebGL context, real GPU, GUI, device, external network or model.
const fs=require('node:fs'), path=require('node:path');
const assert=require('node:assert/strict'),test=require('node:test');

function fixture({optics=false}={}){
  let now=0,next=1,draws=0,glAttempts=0,bounds=0;
  const queue=new Map(),observers=[],posts=[],makeEvents=()=>new Map();
  const listeners=(target,events=makeEvents())=>Object.assign(target,{
    addEventListener(name,cb){if(!events.has(name))events.set(name,[]);events.get(name).push(cb)},
    emit(name,event={}){for(const cb of events.get(name)||[])cb(event)}
  });
  const node=(id='')=>listeners({id,dataset:{},hidden:false,children:[],isConnected:true,
    clientWidth:100,clientHeight:79,width:8,height:8,
    contains(other){return this.children.includes(other)},
    querySelector(){return null},closest(){return null},
    hasAttribute(name){return id==='blackhole-canvas'&&optics&&name==='data-optics-stage'},
    getBoundingClientRect(){bounds++;return {left:10,top:10,right:110,bottom:89,width:100,height:79}}
  });
  const body=node('body');body.dataset.phase='idle';
  const orb=node('summon'), glCanvas=node('blackhole-canvas'), target=node('reference-canvas');
  glCanvas.hidden=true;target.hidden=true;target.width=380;target.height=300;
  orb.children=[glCanvas,target];orb.querySelector=()=>null;
  const ctx=(canvas,isMain=false)=>({
    drawImage(){},getImageData(x,y,w,h){return {data:new Uint8ClampedArray(w*h*4)}},
    createImageData(w,h){return {data:new Uint8ClampedArray(Math.max(0,w*h*4))}},
    putImageData(){},save(){},restore(){},translate(){},scale(){},rotate(){},
    createRadialGradient(){return {addColorStop(){}}},fillRect(){},beginPath(){},moveTo(){},
    bezierCurveTo(){},lineTo(){},closePath(){},rect(){},clip(){},stroke(){},arc(){},fill(){},
    clearRect(){if(isMain)draws++}
  });
  target.getContext=()=>ctx(target,true);
  glCanvas.getContext=name=>{if(name==='webgl')glAttempts++;return null};
  const ids={summon:orb,'reference-canvas':target,'blackhole-canvas':glCanvas};
  const doc=listeners({body,documentElement:listeners({}),hidden:false,
    getElementById:id=>ids[id]||null,querySelector:s=>ids[s.slice(1)]||null,
    querySelectorAll:()=>[],createElement(){const c=node();c.getContext=()=>ctx(c);return c}
  });
  const win=listeners({devicePixelRatio:1,webkit:{messageHandlers:{xukongOverlayLayout:{postMessage(row){posts.push(JSON.parse(row))}}}}});
  class MutationObserver {constructor(fn){this.fn=fn}observe(target,options){observers.push({target,options,fn:this.fn})}}
  class ResizeObserver {observe(){}}
  class FakeImage{constructor(){this.naturalWidth=8;this.naturalHeight=8}set src(_){this.onload?.()}}
  const matchMedia=()=>({matches:false,addEventListener(){}}),performance={now:()=>now};
  const schedule=(cb,ms,kind)=>{const id=next++;queue.set(id,{time:now+Math.max(1,ms),cb,kind});return id};
  const raf=cb=>schedule(cb,16,'raf'),timeout=(cb,ms)=>schedule(cb,ms,'timer'),cancel=id=>queue.delete(id);
  const advance=until=>{let count=0;
    while(true){
      let soon=null;
      for(const [id,event] of queue)if(event.time<=until&&(!soon||event.time<soon.event.time))soon={id,event};
      if(!soon)break;
      if(++count>25000)throw Error('unbounded synthetic loop');
      queue.delete(soon.id);now=soon.event.time;
      soon.event.kind==='raf'?soon.event.cb(now):soon.event.cb();
    }
    now=until;return count;
  };
  const mutate=(target,attributeName,type='attributes')=>{
    for(const o of observers)if(o.target===target||o.options.subtree)
      if(!o.options.attributeFilter||o.options.attributeFilter.includes(attributeName))
        o.fn([{type,target,attributeName}]);
  };
  const run=source=>new Function('document','window','matchMedia','MutationObserver','ResizeObserver',
    'requestAnimationFrame','cancelAnimationFrame','setTimeout','clearTimeout','performance','Image',
    'innerWidth','innerHeight','visualViewport','addEventListener',source)
    (doc,win,matchMedia,MutationObserver,ResizeObserver,raf,cancel,timeout,cancel,performance,FakeImage,388,540,{scale:1,addEventListener(){}},()=>{});
  return {doc,win,orb,glCanvas,target,body,advance,mutate,run,frames:()=>draws,
    gl:()=>glAttempts,bounds:()=>bounds,pending:()=>queue.size,clock:()=>now,posts};
}
async function ready(){for(let k=0;k<12;k++)await Promise.resolve()}
function extractLayout(source){const m=source.match(/LAYOUT_BODY = r"""([\s\S]*?)"""/);if(!m)throw Error('missing actual layout');return m[1]}
async function verify(sources,assert){
  const report={};
  const f=fixture();f.run(sources.black);f.advance(16);
  assert.equal(f.gl(),0);assert.equal(f.orb.dataset.visualPose,'calm');
  assert.equal(f.pending(),1);
  report.idlePoseCallbacks=f.advance(44000);
  assert.equal(f.orb.dataset.visualPose,'sleep');assert.equal(f.pending(),0);
  f.body.dataset.phase='thinking';f.mutate(f.body,'data-phase');f.advance(44016);
  assert.equal(f.orb.dataset.visualPose,'busy');assert.equal(f.pending(),0);
  f.body.dataset.phase='done';f.mutate(f.body,'data-phase');f.advance(44032);
  assert.equal(f.orb.dataset.visualPose,'happy');f.advance(44900);
  assert.equal(f.orb.dataset.visualPose,'satisfied');
  f.body.dataset.phase='listening';f.body.dataset.voiceAttention='listening';f.mutate(f.body,'data-voice-attention');f.advance(44916);
  assert.equal(f.orb.dataset.visualPose,'listening');assert.equal(f.gl(),0);
  f.body.dataset.phase='acting';f.mutate(f.body,'data-phase');f.advance(44932);
  assert.equal(f.orb.dataset.visualPose,'focused');
  f.body.dataset.phase='idle';f.body.dataset.voiceAttention='standby';f.mutate(f.body,'data-voice-attention');f.advance(44948);
  assert.equal(f.orb.dataset.visualPose,'calm');assert.equal(f.pending(),0);
  const n=fixture();n.run(sources.black);n.advance(16);
  n.doc.emit('pointermove',{pointerType:'mouse',clientX:60,clientY:49});
  n.advance(176);assert.equal(n.orb.dataset.visualPose,'shy');
  n.advance(620);assert.equal(n.orb.dataset.visualPose,'close');
  n.doc.documentElement.emit('pointerleave');n.advance(636);
  assert.equal(n.orb.dataset.visualPose,'calm');assert.equal(n.gl(),0);
  n.body.dataset.appearanceReduce='true';n.mutate(n.body,'data-appearance-reduce');n.advance(652);
  assert.equal(n.pending(),0);
  const g=fixture({optics:true});g.run(sources.black);g.advance(16);assert.equal(g.gl(),1);
  report.normalGL=f.gl();report.explicitOpticsGL=g.gl();

  const h=fixture();h.orb.dataset.visualPose='calm';h.run(sources.layer);await ready();
  h.advance(1000);const at=h.frames();h.advance(2000);report.stableIdleDraws=h.frames()-at;
  assert.ok(report.stableIdleDraws>0&&report.stableIdleDraws<=25);
  h.orb.dataset.drag='dragging';h.mutate(h.orb,'data-drag');
  const dragAt=h.frames();h.advance(3000);report.dragDraws=h.frames()-dragAt;
  assert.ok(report.dragDraws>=55);
  h.orb.dataset.drag='';h.mutate(h.orb,'data-drag');
  h.body.dataset.phase='listening';h.body.dataset.voiceAttention='listening';h.orb.dataset.visualPose='listening';h.mutate(h.body,'data-voice-attention');
  const before=h.frames();h.advance(4000);report.activeDraws=h.frames()-before;
  assert.ok(report.activeDraws>=55);
  h.doc.hidden=true;h.doc.emit('visibilitychange');const hiddenAt=h.frames();h.advance(5000);
  assert.equal(h.frames(),hiddenAt);assert.equal(h.pending(),0);
  report.hiddenDraws=h.frames()-hiddenAt;
  h.doc.hidden=false;h.doc.emit('visibilitychange');h.advance(5016);assert.equal(h.frames(),hiddenAt+1);
  h.win.emit('pagehide');const stoppedAt=h.frames();h.mutate(h.body,'data-phase');h.advance(6000);
  assert.equal(h.frames(),stoppedAt);assert.equal(h.pending(),0);

  const l=fixture();l.run(extractLayout(sources.layout));l.advance(16);
  const initial=l.bounds();
  l.mutate(l.orb,'data-eye-vector');l.advance(32);
  assert.equal(l.bounds(),initial);
  l.mutate(l.orb,'data-reference-pose');l.advance(48);
  assert.equal(l.bounds(),initial+1);
  l.mutate(l.body,'data-eye-vector');l.advance(64);
  assert.equal(l.bounds(),initial+2);
  l.mutate(l.body,null,'childList');l.advance(80);
  assert.equal(l.bounds(),initial+3);
  report.metricsOnlyRead=0;report.trueChangesRead=l.bounds()-initial;
  // B's actual Linux geometry splice must still apply exactly once to the
  // shared layout, preserving placement and native complete-orb reporting.
  const row=sources.linux.match(/_LAYOUT_ROW='([^']+)'/),start=sources.linux.match(/_LINUX_LAYOUT_START='([^']+)'/);
  const splice=sources.linux.match(/\.replace\(_LAYOUT_ROW,r"""([\s\S]*?)"""\)/);
  const prefix=sources.linux.match(/(  \/\/ Keep the existing summon[\s\S]*?)\n""" \+ _LINUX_LAYOUT/);
  assert.ok(row&&start&&splice&&prefix);
  assert.match(sources.linux,/_LINUX_LAYOUT=LAYOUT_BODY\.replace\(_LINUX_LAYOUT_START,_LINUX_LAYOUT_START\+'\\n    syncOrbPin\(\);'\)\.replace\(_LAYOUT_ROW/);
  const shared=extractLayout(sources.layout);assert.equal(shared.split(row[1]).length,2);
  assert.equal(shared.split(start[1]).length,2);
  // B's actual new pre-layout native pin hook is included verbatim.
  // This idle metrics fixture has no native pin yet; B's separate
  // runner tests exercise its movement and placement transactions.
  const b=fixture();b.run('let placement=0;\n'+prefix[1]+'\n'+shared.replace(start[1],start[1]+'\n    syncOrbPin();').replace(row[1],splice[1]));b.advance(16);
  assert.equal(b.posts.length,1);assert.equal(b.posts[0].placement,0);
  assert.equal(b.posts[0].orb.length,4);
  const bound=b.bounds();b.mutate(b.orb,'data-orbit-alpha');b.advance(32);
  assert.equal(b.bounds(),bound);
  b.mutate(b.orb,'data-reference-pose');b.advance(48);assert.equal(b.bounds(),bound+2);
  report.linuxMetricsOnlyRead=0;report.linuxTrueChangeReads=b.bounds()-bound;
  return report;
}

test('ordinary orb selects only original layered art, retains state and bounded visual wakeups',async()=>{
  const read=name=>fs.readFileSync(path.join(__dirname,name),'utf8');
  const result=await verify({
    black:read('../web/black-hole.js'),layer:read('../web/layered-orb.js'),
    layout:read('../../native/macos_overlay.py'),linux:read('../../native/linux_overlay.py')
  },assert);
  assert.equal(result.normalGL,0);
  assert.equal(result.hiddenDraws,0);
});
