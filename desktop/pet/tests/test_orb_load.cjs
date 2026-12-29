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
  const body=node('body');body.dataset.phase='idle';body.dataset.renderer='horizon';body.dataset.orbMotion='standby';
  const orb=node('summon'), glCanvas=node('blackhole-canvas'), target=node('reference-canvas');
  glCanvas.hidden=true;target.hidden=true;target.width=380;target.height=300;
  orb.children=[glCanvas,target];orb.querySelector=()=>null;
  const ctx=(canvas,isMain=false)=>({
    drawImage(){},getImageData(x,y,w,h){return {data:new Uint8ClampedArray(w*h*4)}},
    createImageData(w,h){return {data:new Uint8ClampedArray(Math.max(0,w*h*4))}},
    putImageData(){if(isMain)draws++},save(){},restore(){},translate(){},scale(){},rotate(){},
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
  const win=listeners({KWLight:require('../web/horizon.js').KWLight,devicePixelRatio:1,webkit:{messageHandlers:{xukongOverlayLayout:{postMessage(row){posts.push(JSON.parse(row))}}}}});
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
  const f=fixture();f.run(sources.horizon);f.advance(1000);
  const at=f.frames();f.advance(2000);
  assert.ok(f.frames()>at&&f.frames()-at<=26,'bounded actual Horizon idle callbacks');
  assert.equal(f.gl(),0);
  f.body.dataset.orbMotion='listening';f.mutate(f.body,'data-orb-motion');f.advance(2100);
  assert.equal(f.orb.dataset.referencePose,'listen');
  f.body.dataset.orbMotion='acting';f.mutate(f.body,'data-orb-motion');f.advance(2200);
  assert.equal(f.orb.dataset.referencePose,'act');
  f.body.dataset.appearanceReduce='true';f.mutate(f.body,'data-appearance-reduce');f.advance(2300);
  assert.equal(f.pending(),0,'reduced motion stops recurring requests');
  f.body.dataset.appearanceReduce='false';f.mutate(f.body,'data-appearance-reduce');f.advance(2400);
  f.doc.hidden=true;f.doc.emit('visibilitychange');const hiddenAt=f.frames();
  f.advance(5000);assert.equal(f.frames(),hiddenAt);assert.equal(f.pending(),0);
  f.doc.hidden=false;f.doc.emit('visibilitychange');f.advance(5016);assert.equal(f.frames(),hiddenAt+1);
  f.win.emit('pagehide');const stoppedAt=f.frames();f.advance(6000);assert.equal(f.frames(),stoppedAt);assert.equal(f.pending(),0);
  report.normalGL=f.gl();report.hiddenDraws=f.frames()-stoppedAt;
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
  const row=sources.linux.match(/_LAYOUT_ROW='([^']+)'/),splice=sources.linux.match(/\.replace\(_LAYOUT_ROW,r"""([\s\S]*?)"""\)/);
  assert.ok(row&&splice);assert.ok(sources.linux.includes("_LINUX_LAYOUT=LAYOUT_BODY.replace(_LINUX_LAYOUT_START,_LINUX_LAYOUT_START+") && sources.linux.includes("syncOrbPin();"));
  const shared=extractLayout(sources.layout);assert.equal(shared.split(row[1]).length,2);
  const b=fixture();b.run('let placement=0;\n'+shared.replace(row[1],splice[1]));b.advance(16);
  assert.equal(b.posts.length,1);assert.equal(b.posts[0].placement,0);
  assert.equal(b.posts[0].orb.length,4);
  const bound=b.bounds();b.mutate(b.orb,'data-orbit-alpha');b.advance(32);
  assert.equal(b.bounds(),bound);
  b.mutate(b.orb,'data-reference-pose');b.advance(48);assert.equal(b.bounds(),bound+2);
  report.linuxMetricsOnlyRead=0;report.linuxTrueChangeReads=b.bounds()-bound;
  return report;
}

test('ordinary orb selects only final Horizon, retains state and bounded visual wakeups',async()=>{
  const read=name=>fs.readFileSync(path.join(__dirname,name),'utf8');
  const result=await verify({
    horizon:read('../web/horizon.js'),
    layout:read('../../native/macos_overlay.py'),linux:read('../../native/linux_overlay.py')
  },assert);
  assert.equal(result.normalGL,0);
  assert.equal(result.hiddenDraws,0);
});
