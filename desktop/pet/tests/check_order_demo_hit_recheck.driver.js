'use strict';
// Actual Host HTTP + timeline/order-demo scripts; own synthetic DOM/panel only.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const {createInterface}=require('node:readline');
const input=createInterface({input:process.stdin});
const lines=input[Symbol.asyncIterator]();
const send=x=>process.stdout.write(JSON.stringify(x)+'\n');
const ack=async x=>{send(x);assert.deepEqual(JSON.parse((await lines.next()).value),{ok:true});};
const flush=()=>new Promise(r=>setImmediate(r));
const old=process.argv[2]==='--expect-old-bug';
const source=['order-demo.js','timeline.js'].map(f=>fs.readFileSync(path.join(__dirname,'../web',f),'utf8'));
async function fixture(config) {
  await ack({reset:true});
  let now=1000, cover=false, overlap=false, gets=0, probes=0, responseAt=null;
  const nodes=new Map(), requests=[];
  const no=()=>{};
  const element=()=>{const e={events:{},classes:new Set(),children:[],textContent:'',options:[{},{}],
    addEventListener(k,f){this.events[k]=f;},getContext:()=>({}),append:no,replaceChildren:no};
    e.classList={add:k=>e.classes.add(k),remove:k=>e.classes.delete(k)};
    return e;};
  const get=id=>{if(!nodes.has(id))nodes.set(id,element());return nodes.get(id);};
  const list=get('orders'), win=element(), doc=element();
  const appPanel=element(); appPanel.textContent='本机帮助面板';
  const rect=(x,y,w,h)=>({left:x,top:y,right:x+w,bottom:y+h,width:w,height:h});
  Object.assign(list,{clientWidth:200,offsetWidth:200,clientHeight:100,offsetHeight:100,
    getBoundingClientRect:()=>rect(0,0,200,100)});
  const labels=['苍苔供销 QA-813 · ¥406','苍苔供销 QA-318 · ¥460'];
  for(const [i,text] of labels.entries()){
    const row=element(); row.textContent=text; row.dataset={row:String(i+1)}; row.inner=element();
    row.contains=node=>node===row||node===row.inner;
    row.getBoundingClientRect=()=>rect(0,overlap?0:i*50,200,50);
    list.children.push(row);
  }
  get('demo').open=true;
  Object.assign(doc,{visibilityState:'visible',hasFocus:()=>true,getElementById:get,createElement:element,
    elementFromPoint(x,y) {
      if(x<0||x>=200||y<0||y>=100)return null;
      if(cover&&y<50)return appPanel;
      if(overlap&&y<50)return list.children[1].inner;
      return list.children[Math.floor(y/50)].inner;
    }});
  const context=vm.createContext({document:doc,window:win,AbortController,AbortSignal,
    location:{hash:'',pathname:'/timeline'},history:{replaceState:no},sessionStorage:{getItem:()=>config.key},
    performance:{now:()=>now},setTimeout:no,clearTimeout:no,getComputedStyle:()=>({visibility:'visible',opacity:1}),
    MutationObserver:class{observe(){}},ResizeObserver:class{observe(){}},
    async fetch(url,options){
      assert.ok(['/api/timeline','/api/order-demo'].includes(url));
      if(url==='/api/timeline'){
        gets++;
        const res=await fetch(config.url+url,options);
        const data=await res.json();
        if(responseAt!==null){now=responseAt;responseAt=null;}
        return {ok:res.ok,json:async()=>data};
      }
      probes++;
      assert.equal(options.method,'POST');
      assert.deepEqual(Object.keys(JSON.parse(options.body)).sort(),['layout','rows','x','y']);
      // Actual authenticated Host read response. The returned copy is held only
      // to arrange ordering with the self-owned help panel opening.
      const reply=await fetch(config.url+url,{...options,signal:undefined,headers:{...options.headers,Origin:config.url}});
      assert.equal(reply.status,200);
      const result=await reply.json();
      await new Promise(release=>requests.push({result,release,signal:options.signal}));
      return {ok:true,json:async()=>result};
    },
  });
  await ack({now});
  vm.runInContext(source[0],context,{timeout:1000});
  await vm.runInContext(source[1],context,{timeout:1000});
  get('demo').ontoggle();
  return {
    point(ms,y){now=ms;list.events.pointermove({isTrusted:true,pointerType:'mouse',clientX:80,clientY:y});},
    p(ms){now=ms;win.events.keydown({isTrusted:true,code:'KeyP'});},
    panel(show){cover=show;}, overlap(){overlap=true;},
    async poll(ms,speech,final,timing={}){
      now=ms;responseAt=timing.received??ms;
      await ack({now:timing.host??now,speech,final});
      await vm.runInContext('poll()',context,{timeout:1000});await flush();
    },
    async next(n){for(let i=0;i<250&&!requests[n-1];i++)await new Promise(r=>setTimeout(r,4));return requests[n-1];},
    snapshot:()=>({text:get('candidate').textContent,rows:list.children.filter(r=>r.classes.has('hit')).map(r=>r.textContent)}),
    totals:()=>[gets,requests.length], probes:()=>probes,
  };
}
async function check() {
  const config=JSON.parse((await lines.next()).value);
  const a=await fixture(config);
  a.point(1020,25);a.panel(true);a.p(1050);
  if(old){const req=await a.next(1);assert.deepEqual(req.result.ids,[1]);req.release();await flush();}
  else {assert.deepEqual(a.totals(),[1,0]);}
  const blockedBefore=a.snapshot();

  const b=await fixture(config);
  b.point(1020,25);await b.poll(1100,[1,1040,1090]);await b.poll(1120,undefined,1);
  const req=await b.next(1);
  assert.deepEqual(req.result.ids,[1]);
  b.panel(true);req.release();await flush();
  const blockedAfter=b.snapshot(), abortedAfterOpen=req.signal.aborted;
  if(old) {
    for(const snap of [blockedBefore,blockedAfter]) {
      assert.deepEqual(snap.rows,['苍苔供销 QA-813 · ¥406']);
      assert.match(snap.text,/候选：苍苔供销 QA-813/);
    }
    assert.equal(abortedAfterOpen,false);
  } else {
    for(const snap of [blockedBefore,blockedAfter]) {
      assert.deepEqual(snap.rows,[]);assert.match(snap.text,/指向位置已被覆盖或订单已变动/);
    }
    assert.equal(abortedAfterOpen,true);
  }
  b.panel(false);b.p(1140);
  if(old){const second=await b.next(2);second.release();await flush();}
  else assert.equal(b.totals()[1],1);
  const noReuse=b.snapshot();
  if(!old) assert.deepEqual(noReuse,blockedAfter);
  b.point(1150,75);b.p(1160);
  const latest=await b.next(old?3:2);assert.deepEqual(latest.result.ids,[2]);latest.release();await flush();
  const fresh=b.snapshot();assert.deepEqual(fresh.rows,['苍苔供销 QA-318 · ¥460']);

  const c=await fixture(config);
  c.overlap();c.point(1020,25);c.p(1050);
  const both=await c.next(1);assert.deepEqual(both.result.ids,[1,2]);both.release();await flush();
  assert.match(c.snapshot().text,/多个候选/);assert.equal(c.snapshot().rows.length,2);
  send({report:{node:process.version,old,blockedBefore,blockedAfter,abortedAfterOpen,noReuse,fresh,
    overlap:c.snapshot(),realHttp:[a,b,c].map(x=>x.totals())}});
}

async function checkClock() {
  const midpoint=process.argv[2]==='--expect-old-clock';
  const config=JSON.parse((await lines.next()).value);
  const results=[];
  const offsets=[-40,-20,-16,-10,-5,-4,-1,0,1,4,5,6,10,16,17,32,36,37,38,40,80,160];
  for(const hostShift of [4,36]) {
    for(const separation of offsets) {
      const f=await fixture(config);
      f.point(1080,75);
      const onset=1080+separation;
      await f.poll(1320,[1,onset,onset+20],1,{host:1320+hostShift,received:1360});
      const accepted=f.probes()===1;
      const ambiguity=separation-(hostShift+1)<=0 && separation-(hostShift-41)>=0;
      assert.equal(accepted,midpoint?separation>=hostShift-20:separation>hostShift+1,
        JSON.stringify({hostShift,separation,accepted,text:f.snapshot().text}));
      if (accepted) {
        const req=await f.next(1);assert.deepEqual(req.result.ids,[2]);req.release();await flush();
      } else {
        assert.deepEqual(f.snapshot().rows,[]);
        assert.match(f.snapshot().text,/重新指示/);
      }
      results.push({hostShift,separation,accepted,ambiguity});
    }
  }

  // A genuine positive near the 2 s limit is ambiguous if the latest feasible
  // onset is beyond that limit. Do not extend the window to save it.
  const age=[];
  for(const delta of [1960,1980]){
    const f=await fixture(config); f.point(1080,75);
    await f.poll(1700);await f.poll(2510);
    await f.poll(3220,[1,1080+delta,1110+delta],1,{host:3224,received:3260});
    const accepted=f.probes()===1;
    assert.equal(accepted,midpoint||delta===1960);
    if(accepted){const req=await f.next(1);req.release();await flush();}
    age.push({delta,accepted});
  }

  // Old pending B's real local reply cannot repaint after incompatible clocks.
  const drift=await fixture(config);drift.point(1050,75);
  await drift.poll(1100,[1,1080,1100],1,{host:1110,received:1120});
  const prior=await drift.next(1);
  await drift.poll(1150,undefined,undefined,{host:1215,received:1170});
  const aborted=prior.signal.aborted;
  prior.release();await flush();
  assert.equal(aborted,!midpoint);
  assert.equal(drift.snapshot().rows.length,midpoint?1:0);

  const lateA=await fixture(config);
  lateA.point(1020,25);lateA.p(1030);
  const former=await lateA.next(1);
  assert.deepEqual(former.result.ids,[1]);
  lateA.point(1080,75);
  await lateA.poll(1320,[1,1070,1090],1,{host:1324,received:1360});
  const afterAmbiguity=lateA.probes()-1;
  assert.equal(afterAmbiguity,Number(midpoint));
  assert.equal(former.signal.aborted,true);
  former.release();await flush();
  assert.deepEqual(lateA.snapshot().rows,[]);
  if(midpoint){const oldB=await lateA.next(2);oldB.release();await flush();}
  lateA.point(1400,75);await lateA.poll(1520,[2,1480,1510],2,{host:1540,received:1560});
  const newB=await lateA.next(midpoint?3:2);assert.deepEqual(newB.result.ids,[2]);
  newB.release();await flush();assert.match(lateA.snapshot().text,/QA-318/);

  const rollback=await fixture(config);
  rollback.point(1020,25);
  await rollback.poll(1100,[1,1080,1100],1,{host:1110,received:1120});
  const staleA=await rollback.next(1);
  assert.deepEqual(staleA.result.ids,[1]);
  rollback.point(1125,75);
  // A clock reply older than the previous Host sample arrives after the page
  // moved to B. Neither this nor the old A geometry may validate B's pointer.
  await rollback.poll(1150,undefined,undefined,{host:1109,received:1160});
  staleA.release();await flush();
  assert.deepEqual(rollback.snapshot().rows,[]);
  await rollback.poll(1220,[2,1200,1225],2,{host:1240,received:1260});
  const reused=rollback.probes()-1;
  assert.equal(reused,Number(midpoint));
  if(midpoint){const priorB=await rollback.next(2);priorB.release();await flush();}
  rollback.point(1280,75);
  await rollback.poll(1430,[3,1360,1420],3,{host:1450,received:1470});
  const verifiedB=await rollback.next(midpoint?3:2);
  assert.deepEqual(verifiedB.result.ids,[2]);verifiedB.release();await flush();
  assert.match(rollback.snapshot().text,/QA-318/);

  const slower=await fixture(config);slower.point(1050,75);
  await slower.poll(1100,[1,1080,1100],1,{host:1110,received:1301});
  assert.equal(slower.probes(),0);assert.match(slower.snapshot().text,/不可用/);
  send({report:{midpoint,results,age,drift:{aborted,retained:drift.snapshot().rows.length},lateA:{afterAmbiguity,freshB:lateA.snapshot().rows.length},rollback:{reused,freshB:rollback.snapshot().rows.length},slowProbes:slower.probes()}});
}

const run=['--clock-bounds','--expect-old-clock'].includes(process.argv[2])?checkClock:check;
run().catch(e=>{console.error(e);process.exitCode=1;}).finally(()=>{input.close();process.stdin.pause();});
