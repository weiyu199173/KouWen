/* Deterministic state projection; no browser, device, or DSH requests. */
'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {create}=require('../web/task-briefing.js');
const id=n=>n.toString(16).padStart(32,'0');
const localId=n=>n.toString(16).padStart(24,'0');
const dsh=(n,status,revision=1,extra={})=>({
  phase:'thinking',dshTask:{taskId:id(n),revision,paused:false},
  dshPreview:{taskId:id(n),revision,status}, ...extra
});
const local=(n,phase='awaiting_approval')=>({
  phase,taskId:localId(n),taskReview:{schema:1,local:phase,operation:'calculator',receipt:'none'}
});
const receipt=(n,status='verified',evidence='native-calculator-display')=>({
  phase:'done',taskId:null,receiptCurrent:true,
  receipt:{taskId:localId(n),taskKind:'calculator',status,evidence},
  taskReview:{schema:1,local:'none',operation:null,receipt:status}
});
function harness(ttl=8000){
  const m=create({ttl});
  let seq=0, now=0;
  return {
    m,
    feed(s,scope='page'){return m.ingest(s,{scope,sequence:++seq},now)},
    view(options){return m.view(now,options)},
    step(ms,options){now+=ms;return m.view(now,options)},
    dismiss(k){return m.dismiss(k,now)}
  };
}
test('fixed overflow stays queued, X replaces precisely one and preserves the observation',()=>{
  const h=harness();
  for(let n=1;n<=5;n++)h.feed(receipt(n));
  const v=h.view();
  assert.equal(v.visible.length,3);
  assert.equal(v.queued,2);
  assert.equal(v.records.length,5);
  assert.ok(v.visible.every(c=>c.fixed));
  const k=v.visible[0].key;
  assert.equal(h.step(200000).visible.length,3);
  assert.equal(h.dismiss(k),true);
  assert.equal(h.view().queued,1);
  assert.equal(h.view().visible.length,3);
  assert.equal(h.view().records.length,5);
  assert.equal(h.m.select(k).taskId,localId(1));
  assert.equal(h.m.select(k).current,false);
});
test('fixed cards cannot be auto-expired when state progresses',()=>{
  const h=harness();
  h.feed(dsh(1,'awaiting_permissions'));
  const k=h.view().visible[0].key;
  h.feed(dsh(1,'scoped'));
  assert.equal(h.step(16000).visible[0].key,k);
  assert.equal(h.m.select(k).status,'scoped');
  assert.equal(h.m.select(k).fixed,true);
});
test('fixed card updates to expired/cancelled, X does not become acceptance',()=>{
  const h=harness();
  h.feed(dsh(1,'awaiting_permissions'));
  const k=h.view().visible[0].key;
  h.feed(dsh(1,'expired'));
  assert.equal(h.m.select(k).status,'expired');
  assert.equal(h.dismiss(k),true);
  for(let i=0;i<20;i++)h.feed(dsh(1,'expired'));
  assert.equal(h.view().visible.length,0);
  assert.equal(h.m.select(k).status,'expired');
  h.feed(dsh(1,'offered'));
  assert.equal(h.view().visible.length,0); // ordinary progress cannot reopen a dismissed card
  assert.equal(h.m.select(k).status,'offered');
  // A different genuine fixed event still deserves notice.
  h.feed(dsh(1,'awaiting_permissions'));
  assert.equal(h.view().visible[0].status,'awaiting_permissions');
  assert.equal(h.view().visible[0].fixed,true);
});
test('automatic timer pauses on hold; repeat status never extends or reopens',()=>{
  const h=harness(1000);
  h.feed(dsh(1,'ready'));
  h.step(400,{hold:true});
  h.step(5000);
  h.feed(dsh(1,'ready'));
  assert.equal(h.view({hold:false}).visible.length,1);
  assert.equal(h.step(599).visible.length,1);
  assert.equal(h.step(1).visible.length,0);
  h.feed(dsh(1,'ready'));
  assert.equal(h.view().visible.length,0);
  assert.equal(h.view().records.length,1);
  h.feed(dsh(1,'offered'));
  assert.equal(h.view().visible.length,0);
  assert.equal(h.view().records[0].status,'offered');
});
test('fixed waits until accelerated oldest temporary naturally exits',()=>{
  const h=harness(1000);
  h.feed(dsh(1,'ready'));h.feed(dsh(2,'ready'));h.feed(dsh(3,'ready'));
  let v=h.step(600);
  const [a,b,c]=v.visible.map(x=>x.key), oldProgress=v.visible[0].progress;
  h.feed(dsh(4,'awaiting_permissions'));
  v=h.view();
  assert.deepEqual(v.visible.map(x=>x.key),[a,b,c]);
  assert.equal(v.queued,1);
  assert.equal(v.visible[0].progress,oldProgress); // pressure never teleports a card
  assert.deepEqual(v.visible.map(x=>x.rate),[2,1,1]);
  v=h.step(199);
  assert.equal(v.visible.length,3);
  assert.equal(v.visible[0].key,a);
  assert.ok(v.visible[0].progress>.99);
  assert.equal(v.queued,1);
  v=h.step(1);
  assert.deepEqual(v.visible.map(x=>x.key).slice(0,2),[b,c]);
  assert.equal(v.visible[2].taskId,id(4));assert.equal(v.visible[2].fixed,true);
  assert.equal(v.queued,0);assert.equal(v.records.length,4);
  assert.equal(h.m.select(a).progress,1);
  assert.equal(h.step(200).visible.length,1);
});
test('identity change and missing state retire stale pending hints without dropping fixed cards',()=>{
  const h=harness();
  h.feed(dsh(1,'awaiting_permissions',1,{detail:'PRIVATE NEVER STORE'}));
  const key=h.view().visible[0].key;
  h.feed(dsh(1,'ready',2,{detail:'SECOND PRIVATE'}));
  let r=h.m.select(key);
  assert.equal(r.current,false);
  assert.equal(r.status,'stale');
  assert.equal(r.fixed,true);
  assert.equal(r.revision,1);
  h.feed(dsh(2,'awaiting_permissions'));
  assert.equal(h.m.select(key).taskId,id(1));
  assert.equal(h.view().records.filter(c=>c.current).length,1);
  h.feed({phase:'idle'});
  assert.equal(h.view().records.filter(c=>c.current).length,0);
  assert.ok(!JSON.stringify(h.view()).includes('PRIVATE'));
  assert.ok(!JSON.stringify(h.view()).includes('previewOffer'));
});
test('stale poll and stale identity cannot revive prior task or revision',()=>{
  const h=harness();
  h.feed(dsh(1,'awaiting_permissions',1));
  h.feed(dsh(1,'awaiting_permissions',2));
  assert.equal(h.m.ingest(dsh(1,'ready',1),{scope:'page',sequence:1},0),false);
  assert.equal(h.view().records.find(c=>c.current).revision,2);
  h.feed(dsh(1,'ready',1)); // later transport; lower identity still retired
  assert.equal(h.view().records.filter(c=>c.current).length,0);
  h.feed(dsh(2,'awaiting_permissions'));
  h.feed(dsh(1,'awaiting_permissions',3));
  assert.equal(h.view().records.filter(c=>c.current).length,0);
  assert.equal(h.view().records.length,3);
});
test('scope change and reset fence old keys and monotonic read sequence',()=>{
  const h=harness();
  h.feed(dsh(1,'ready'));
  const k=h.view().visible[0].key;
  h.feed(dsh(1,'ready'),'other');
  assert.notEqual(h.view().visible[0].key,k);
  assert.equal(h.m.select(k),null);
  assert.equal(h.dismiss(k),false);
  h.m.reset();
  assert.equal(h.view().records.length,0);
  assert.equal(h.m.ingest(dsh(1,'ready'),{scope:'other',sequence:2},0),false);
  h.feed(dsh(1,'ready'),'other');
  assert.equal(h.view().records.length,1);
});
test('generic done/error and unbound DSH preview are not completed task receipts',()=>{
  const h=harness();
  h.feed({phase:'done',detail:'完成'});
  h.feed({phase:'error',detail:'失败'});
  assert.equal(h.view().records.length,0);
  h.feed(dsh(1,'awaiting_permissions',1,{dshPreview:{taskId:id(2),revision:1,status:'awaiting_permissions'}}));
  assert.equal(h.view().visible[0].status,'unconfirmed');
  assert.equal(h.view().visible[0].fixed,false);
  h.feed(dsh(1,'ready',1,{phase:'done',replySource:'help'}));
  assert.equal(h.view().visible[0].status,'ready');
  h.feed(dsh(1,'ready',1,{phase:'done',replySource:'dsh_text_reply'}));
  const c=h.view().visible[0];
  assert.equal(c.status,'text-reply');
  assert.match(c.summary,/不是工具或电脑操作回执/);
});
test('previewed, scoped and paused prove only their kind of observation',()=>{
  const h=harness();
  h.feed(dsh(1,'previewed'));
  assert.match(h.view().visible[0].summary,/不是电脑操作回执/);
  h.feed(dsh(1,'scoped',1,{dshTask:{taskId:id(1),revision:1,paused:true}}));
  const k=h.view().visible[0].key;
  assert.equal(h.m.select(k).status,'paused');
  h.feed(dsh(1,'ready'));
  assert.equal(h.m.select(k).current,false);
  assert.equal(h.m.select(k).status,'paused');
});
test('only current exact local receipt with known readback counts as verified',()=>{
  const h=harness();
  h.feed(local(1));
  assert.equal(h.view().visible[0].status,'awaiting_approval');
  const k=h.view().visible[0].key;
  h.feed({...receipt(1),receiptCurrent:false});
  assert.equal(h.m.select(k).status,'stale');
  h.feed({...receipt(1),taskId:localId(2)});
  assert.equal(h.view().records.length,1);
  h.feed(receipt(1,'verified','wrong-evidence'));
  assert.equal(h.m.select(k).status,'unknown');
  h.feed(receipt(1));
  assert.equal(h.m.select(k).status,'verified');
  h.feed(local(1,'acting'));
  assert.equal(h.m.select(k).status,'verified');
  assert.equal(h.m.select(k).current,false);
});
test('unknown/stopped/no-start distinctions, strict bool and refresh fence',()=>{
  const h=harness();
  h.feed({...receipt(1),receiptCurrent:1});
  assert.equal(h.view().records.length,0);
  h.feed(receipt(1,'stopped'));
  assert.equal(h.view().visible[0].status,'unknown');
  h.feed({...receipt(1,'stopped'),receipt:{...receipt(1,'stopped').receipt,stopConfirmed:true}});
  assert.equal(h.view().visible[0].status,'stopped');
  h.feed({...receipt(2),replyRefreshPending:true});
  assert.equal(h.view().records.length,1);
  h.feed(receipt(2,'not-started'));
  assert.equal(h.view().records.find(c=>c.current).status,'not-started');
  const c=h.view().records[0];
  assert.throws(()=>{c.current=false;},TypeError);
});

test('malformed public identity and coercible statuses fail closed',()=>{
  const h=harness();
  h.feed(dsh(1,'ready',1,{dshTask:{taskId:id(1),revision:1,paused:'false'}}));
  assert.equal(h.view().records.length,0);
  h.feed(dsh(1,['awaiting_permissions']));
  assert.equal(h.view().visible[0].status,'unconfirmed');
  h.feed({...receipt(2),taskId:undefined});
  assert.equal(h.view().records.length,1);
  h.feed({...receipt(2),dshTask:{taskId:'not-valid',revision:1,paused:false}});
  assert.equal(h.view().records.length,1);
});

test('from appearance continuous progress, two further arrivals raise only oldest pace 2/3/4 without jumps',()=>{
  const h=harness();
  for(let n=1;n<=3;n++)h.feed(dsh(n,'ready'));
  let v=h.view(), first=v.visible[0].key;
  assert.deepEqual(v.visible.map(c=>c.progress),[0,0,0]);
  v=h.step(800);
  assert.ok(Math.abs(v.visible[0].progress-.1)<1e-9);
  assert.deepEqual(v.visible.map(c=>c.rate),[1,1,1]);
  h.feed(dsh(4,'ready'));
  v=h.view();assert.equal(v.queued,1);assert.equal(v.visible[0].key,first);
  assert.ok(Math.abs(v.visible[0].progress-.1)<1e-9);
  assert.deepEqual(v.visible.map(c=>c.rate),[2,1,1]);
  v=h.step(400);
  assert.ok(Math.abs(v.visible[0].progress-.2)<1e-9);
  h.feed(dsh(5,'ready'));
  v=h.view();assert.equal(v.queued,2);assert.equal(v.visible[0].rate,3);
  assert.ok(Math.abs(v.visible[0].progress-.2)<1e-9);
  h.feed(dsh(6,'ready'));
  h.feed(dsh(7,'ready'));
  v=h.view();assert.equal(v.queued,4);assert.equal(v.visible[0].rate,4);
  assert.ok(Math.abs(v.visible[0].progress-.2)<1e-9);
  v=h.step(1000);
  assert.ok(Math.abs(v.visible[0].progress-.7)<1e-9);
  assert.ok(Math.abs(v.visible[1].progress-.275)<1e-9);
  assert.equal(v.visible[0].key,first);
});
test('a same-key update neither ages queued item nor restarts visible animation or pressure',()=>{
  const h=harness(1000);
  for(let n=1;n<=4;n++)h.feed(dsh(n,'ready'));
  let v=h.step(120);
  const waiting=v.records.find(c=>c.taskId===id(4));
  assert.equal(waiting.progress,0);assert.equal(waiting.remainingMs,1000);assert.equal(waiting.rate,0);
  const position=v.visible[0].progress;
  h.feed(dsh(4,'offered'));h.feed(dsh(4,'offered'));
  v=h.view();
  assert.equal(v.queued,1);assert.equal(v.visible[0].progress,position);assert.equal(v.visible[0].rate,2);
  assert.equal(h.m.select(waiting.key).progress,0);
  // In a separate single-card page, even a changed status cannot restart elapsed time.
  const k=harness(1000);k.feed(dsh(11,'ready'));const key=k.view().visible[0].key;
  const start=k.step(300).visible[0].progress;
  k.feed(dsh(11,'offered'));
  assert.equal(k.view().visible[0].key,key);assert.equal(k.view().visible[0].progress,start);
  assert.equal(k.step(700).visible.length,0);
  k.feed(dsh(11,'starting'));assert.equal(k.view().visible.length,0);
  k.feed(dsh(11,'awaiting_permissions'));
  assert.equal(k.view().visible[0].key,key);assert.equal(k.view().visible[0].fixed,true);
});
test('held pressure does not consume lifetime; new entrants start at zero after actual admission',()=>{
  const h=harness(1000);
  for(let n=1;n<=3;n++)h.feed(dsh(n,'ready'));
  h.step(300,{hold:true});
  h.feed(dsh(4,'ready'));h.feed(dsh(5,'awaiting_permissions'));
  let v=h.step(100000);
  assert.equal(v.visible.length,3);assert.equal(v.queued,2);
  assert.ok(v.visible.every(c=>Math.abs(c.progress-.3)<1e-9&&c.rate===0));
  v=h.view({hold:false});assert.deepEqual(v.visible.map(c=>c.rate),[3,1,1]);
  v=h.step(234);assert.equal(v.visible.length,3);
  assert.equal(v.visible[2].taskId,id(5));assert.equal(v.visible[2].progress,0);assert.equal(v.visible[2].rate,0);
  assert.equal(v.queued,1);
  assert.equal(v.visible[0].rate,2);
  v=h.step(300);assert.equal(v.visible.length,3);assert.equal(v.queued,0);
  const incoming=v.visible.find(c=>c.taskId===id(4));
  assert.equal(incoming.progress,0);assert.equal(incoming.remainingMs,1000);
});
test('three fixed survive any pressure and queued temporary is not retroactively aged',()=>{
  const h=harness(1000);
  for(let n=1;n<=3;n++)h.feed(dsh(n,'awaiting_permissions'));
  h.feed(dsh(4,'ready'));h.feed(dsh(5,'ready'));
  let v=h.step(50000);
  assert.equal(v.visible.length,3);assert.equal(v.queued,2);assert.equal(v.records.length,5);
  assert.ok(v.visible.every(c=>c.fixed&&c.rate===0&&c.progress===0));
  const old=v.visible[0].key;assert.equal(h.dismiss(old),true);
  v=h.view();assert.equal(v.visible.length,3);assert.equal(v.queued,1);
  const added=v.visible[2];assert.equal(added.taskId,id(4));assert.equal(added.progress,0);assert.equal(added.remainingMs,1000);
  // A long delayed tick cannot age the next card before its display admission.
  v=h.step(99999);
  assert.equal(v.visible.length,3);assert.equal(v.queued,0);
  assert.equal(v.visible[2].taskId,id(5));assert.equal(v.visible[2].progress,0);
  assert.equal(h.m.select(old).fixed,true);assert.equal(v.records.length,5);
});
test('temporary to fixed preserves identity, stops its clock and can queue without pressure eviction',()=>{
  const h=harness(1000);
  h.feed(dsh(1,'ready'));h.step(950);
  const old=h.view().visible[0];
  h.feed(dsh(1,'awaiting_permissions'));
  let v=h.step(999999);
  assert.equal(v.visible[0].key,old.key);assert.equal(v.visible[0].fixed,true);
  assert.equal(v.visible[0].remainingMs,null);assert.equal(v.visible[0].rate,0);assert.equal(v.visible[0].progress,0);
  assert.equal(v.records.length,1);
});
test('accepted stop makes only original fixed observation; pressure, X and reset do not create a result',()=>{
  const h=harness(1000);
  h.feed(dsh(1,'ready',3));const original=h.view().visible[0];
  h.feed(dsh(2,'ready'));h.feed(dsh(3,'ready'));h.feed(dsh(4,'ready'));
  assert.equal(h.m.confirmDshRevoked(original.key,{taskId:id(2),revision:3},0),false);
  assert.equal(h.m.confirmDshRevoked(original.key,{taskId:id(1),revision:4},0),false);
  assert.equal(h.m.confirmDshRevoked(original.key,{taskId:id(1),revision:3},0),true);
  assert.equal(h.m.select(original.key).fixed,true);assert.equal(h.m.select(original.key).status,'revoked');
  assert.match(h.m.select(original.key).summary,/仍需核对/);
  assert.equal(h.m.select(original.key).rate,0);assert.equal(h.m.select(original.key).current,false);
  const v=h.step(8000);assert.ok(v.visible.some(c=>c.key===original.key));
  assert.equal(h.dismiss(original.key),true);
  assert.equal(h.m.confirmDshRevoked(original.key,{taskId:id(1),revision:3},8000),false);
  h.m.reset();assert.equal(h.m.confirmDshRevoked(original.key,{taskId:id(1),revision:3},8000),false);
});

test('fixed transition exactly at old temporary expiry is not lost even with a waiting card',()=>{
  const m=create({ttl:1000}), meta=sequence=>({scope:'page',sequence});
  m.ingest(dsh(1,'ready'),meta(1),0);m.ingest(dsh(2,'ready'),meta(2),0);
  m.ingest(dsh(3,'ready'),meta(3),0);m.ingest(dsh(4,'ready'),meta(4),0);
  const old=m.view(0).visible[2];
  // At t=1000 the displayed temporary cards expire; a queued task changes
  // to fixed in the same callback. Its real notification must still appear.
  m.ingest(dsh(4,'awaiting_permissions'),meta(5),1000);
  let v=m.view(1000);
  assert.ok(v.visible.some(c=>c.taskId===id(4)&&c.fixed));
  assert.equal(v.records.length,4);assert.equal(m.select(old.key).progress,1);
  // Exact expiry with unchanged current task identity in a separate page.
  const one=create({ttl:1000});
  one.ingest(dsh(11,'ready'),meta(1),0);const key=one.view(0).visible[0].key;
  one.ingest(dsh(11,'awaiting_permissions'),meta(2),1000);
  v=one.view(1000);
  assert.equal(v.visible[0].key,key);assert.equal(v.visible[0].fixed,true);assert.equal(v.records.length,1);
});

test('manual display admission: pending is not visible and ages only after a safe shared birthplace is used',()=>{
  const m=create({ttl:8000,manualAdmission:true}), scope='page', heightGap=56, distance=168;
  for(let n=1;n<=3;n++)m.ingest(dsh(n,'ready'),{scope,sequence:n},0);
  let v=m.view(0);
  assert.equal(v.visible.length,0);assert.equal(v.queued,3);
  assert.equal(v.next.taskId,id(1));assert.equal(v.next.progress,0);assert.equal(v.next.rate,0);
  function admitIfSpace(ms){
    const before=m.view(ms);
    const can=before.visible.length<3&&before.next&&
      before.visible.every(c=>c.fixed||distance*c.progress>=heightGap);
    if(can)assert.equal(m.admit(before.next.key,ms),true);
    return m.view(ms);
  }
  v=admitIfSpace(0);assert.equal(v.visible.length,1);
  const first=v.visible[0].key;
  assert.equal(v.visible[0].progress,0);assert.equal(v.queued,2);
  v=admitIfSpace(2600);assert.equal(v.visible.length,1);
  v=admitIfSpace(2667);assert.equal(v.visible.length,2);
  assert.equal(v.visible[0].key,first);assert.ok(v.visible[0].progress<1);
  assert.equal(v.visible[1].progress,0);assert.equal(v.visible[1].remainingMs,8000);
  assert.ok(distance*v.visible[0].progress>=heightGap);
  v=admitIfSpace(5334);assert.equal(v.visible.length,3);
  for(let i=1;i<3;i++)assert.ok(distance*(v.visible[i-1].progress-v.visible[i].progress)>=heightGap);
  assert.equal(v.visible[2].progress,0);
});
test('manual admission waits for exact next, held view, capacity, reset and does not duplicate',()=>{
  const m=create({ttl:1000,manualAdmission:true}), meta=sequence=>({scope:'page',sequence});
  m.ingest(dsh(1,'ready'),meta(1),0);
  const oldNext=m.view(0).next;
  m.ingest(dsh(2,'awaiting_permissions'),meta(2),1000);
  let v=m.view(1000);
  assert.equal(v.visible.length,0);assert.equal(v.next.taskId,id(2));
  assert.equal(v.records.find(c=>c.taskId===id(1)).remainingMs,1000);
  assert.equal(m.admit(oldNext.key,1000),false); // fixed priority overtook old candidate
  m.view(1000,{hold:true});
  assert.equal(m.admit(v.next.key,1000),false);
  v=m.view(10000,{hold:false});const fixed=v.next;
  assert.equal(m.admit(fixed.key,10000),true);
  assert.equal(m.admit(fixed.key,10000),false);
  v=m.view(10000);assert.equal(v.next.key,oldNext.key);
  assert.equal(m.admit(oldNext.key,10000),true);
  m.ingest(dsh(3,'ready'),meta(3),10000);
  assert.equal(m.admit(m.view(10000).next.key,10000),true);
  m.ingest(dsh(4,'ready'),meta(4),10000);
  const pending=m.view(10000).next;
  assert.equal(m.admit(pending.key,10000),false);
  assert.equal(m.view(10000).visible.length,3);
  assert.equal(m.dismiss(fixed.key,10000),true);
  // X only vacates; it cannot itself spend a new visual birth.
  v=m.view(10000);assert.equal(v.visible.length,2);assert.equal(v.queued,1);
  assert.equal(m.admit(pending.key,10000),true);
  assert.equal(m.view(10000).visible[2].progress,0);
  m.reset();
  assert.equal(m.admit(pending.key,10000),false);
  assert.equal(m.view(10000).records.length,0);
});
test('manual pressure accelerates only oldest displayed temporary and expired removal waits for actual new birth',()=>{
  const m=create({ttl:1000,manualAdmission:true}), meta=sequence=>({scope:'page',sequence});
  for(let n=1;n<=4;n++){
    m.ingest(dsh(n,'ready'),meta(n),0);
    if(n<=3)assert.equal(m.admit(m.view(0).next.key,0),true);
  }
  let v=m.view(0),old=v.visible[0],pending=v.next;
  assert.equal(v.visible.length,3);assert.equal(v.queued,1);
  assert.deepEqual(v.visible.map(c=>c.rate),[2,1,1]);
  v=m.view(499);assert.equal(v.visible[0].key,old.key);
  assert.equal(v.next.remainingMs,1000);
  v=m.view(500);assert.equal(v.visible.length,2);assert.equal(v.queued,1);
  assert.equal(v.next.key,pending.key);assert.equal(v.next.progress,0);
  // Visual gate is still closed for another 250ms. Do not age candidate.
  v=m.view(750);assert.equal(v.visible.length,2);
  assert.equal(v.next.progress,0);assert.equal(v.next.remainingMs,1000);
  assert.equal(m.admit(pending.key,750),true);
  v=m.view(750);assert.equal(v.visible.length,3);
  assert.equal(v.visible[2].key,pending.key);assert.equal(v.visible[2].progress,0);
  assert.equal(m.select(old.key).progress,1);assert.equal(v.records.length,4);
});
test('manual fixed conversion keeps already admitted node identity or waits if not yet born',()=>{
  const m=create({ttl:1000,manualAdmission:true}), meta=sequence=>({scope:'page',sequence});
  m.ingest(dsh(1,'ready'),meta(1),0);const first=m.view(0).next;
  m.admit(first.key,0);m.view(900);
  m.ingest(dsh(1,'awaiting_permissions'),meta(2),900);
  let v=m.view(99999);
  assert.equal(v.visible[0].key,first.key);assert.equal(v.visible[0].fixed,true);
  assert.equal(v.visible[0].rate,0);
  m.ingest(dsh(2,'ready'),meta(3),99999);const waiting=m.view(99999).next;
  m.ingest(dsh(2,'awaiting_permissions'),meta(4),100000);
  v=m.view(100000);
  assert.equal(v.next.key,waiting.key);assert.equal(v.next.fixed,true);assert.equal(v.visible.length,1);
  assert.equal(m.admit(v.next.key,100000),true);
  assert.equal(m.view(100000).visible.length,2);
});
test('manual false default is compatible and cannot force another admission',()=>{
  const m=create({ttl:1000});
  m.ingest(dsh(1,'ready'),{scope:'page',sequence:1},0);
  const v=m.view(0);assert.equal(v.visible.length,1);assert.equal(v.next,null);
  assert.equal(m.admit(v.visible[0].key,0),false);
});

test('native text-only mode never requires or creates a screen preview to display exact DSH text receipt',()=>{
  const h=harness(),t={taskId:id(5),revision:1,paused:false};
  h.feed({phase:'done',taskId:null,dshTask:t,dshTextOnly:true,receiptCurrent:false,replySource:'local_chat'});
  assert.equal(h.view().visible.length,0);
  h.feed({phase:'thinking',taskId:null,dshTask:t,dshTextOnly:true,receiptCurrent:false,dshTextTurn:{taskId:t.taskId,revision:1,turn:1,status:'waiting'}});
  assert.equal(h.view().visible[0].status,'text-wait');
  h.feed({phase:'done',taskId:null,dshTask:t,dshTextOnly:true,receiptCurrent:false,replySource:'dsh_text_reply',dshTextTurn:{taskId:t.taskId,revision:1,turn:1,status:'reply'}});
  assert.equal(h.view().visible[0].status,'text-reply');
  assert.equal(h.view().visible[0].fixed,true);
  assert.match(h.view().visible[0].summary,/不是工具或电脑操作回执/);
  const other={taskId:id(6),revision:1,paused:false};
  h.feed({phase:'done',taskId:null,dshTask:other,dshTextOnly:true,receiptCurrent:true,replySource:'dsh_text_reply'});
  assert.ok(!h.view().records.some(r=>r.taskId===other.taskId&&r.status==='text-reply'));
});

test('native progress rejects malformed or older events and does not multiply task list',()=>{
  const h=harness(),t={taskId:id(9),revision:1,paused:false};
  const state=(events,turn=1,status='waiting')=>({phase:status==='waiting'?'thinking':'done',taskId:null,dshTask:t,
    dshTextOnly:true,receiptCurrent:false,replySource:status==='waiting'?null:'dsh_text_reply',
    dshTextTurn:{taskId:t.taskId,revision:1,turn,status,events:events.map((stage,i)=>({sequence:i+1,stage}))}});
  h.feed(state(['accepted','handoff','sdk_received']));
  assert.equal(h.view().visible.length,3);assert.equal(h.view().records.length,1);
  assert.ok(h.view().visible.every(c=>!c.fixed));
  const keys=h.view().visible.map(c=>c.key);
  h.feed(state(['accepted','handoff','sdk_received']));assert.deepEqual(h.view().visible.map(c=>c.key),keys);
  h.feed(state(['accepted','model_step'])); // shorter/conflicting prefix
  assert.equal(h.view().visible.length,3);
  h.feed(state(['accepted','handoff','sdk_received','reply'],1,'reply'));
  assert.equal(h.view().records.length,1);
  assert.equal(h.view().records[0].status,'text-reply');
  h.feed(state(['accepted','handoff','sdk_received'],1));assert.equal(h.view().records[0].status,'text-reply');
  h.feed(state(['accepted'],2));assert.equal(h.view().records.length,1);
  assert.equal(h.view().records[0].turn,2);
  h.feed(state(['accepted','handoff','sdk_received','reply'],1,'reply'));
  assert.equal(h.view().records[0].turn,2);
  h.feed(state(['accepted','hidden_reasoning'],3));
  assert.equal(h.view().records.length,1);assert.equal(h.view().records[0].turn,2);
});

test('manual permanent-rail escape is an exact already observed fixed event, never ages or drops its earlier milestones',()=>{
  const m=create({ttl:1000,manualAdmission:true}), t={taskId:id(8),revision:1,paused:false};
  const s={phase:'done',taskId:null,receiptCurrent:false,dshTextOnly:true,replySource:'dsh_text_reply',
    dshTask:t,dshTextTurn:{taskId:t.taskId,revision:1,turn:1,status:'reply',
      events:['accepted','handoff','sdk_received','reply'].map((stage,i)=>({sequence:i+1,stage}))}};
  m.ingest(s,{scope:'page',sequence:1},0);
  let v=m.view(0),early=v.next,end=v.blockedFixed;
  assert.equal(early.status,'text-accepted');assert.equal(end.status,'text-reply');
  assert.equal(v.visible.length,0);assert.equal(v.queued,4);
  assert.equal(m.admit(end.key,0),false);  // normal admission remains in-order
  assert.equal(m.admitBlockedFixed(early.key,0),false);
  m.view(0,{hold:true});assert.equal(m.admitBlockedFixed(end.key,0),false);
  m.view(5000,{hold:false}); // independently verified geometry is renderer-side
  assert.equal(m.admitBlockedFixed(end.key,5000),true);
  v=m.view(20000);
  assert.deepEqual(v.visible.map(c=>c.key),[end.key]);
  assert.equal(v.next.key,early.key);assert.equal(v.next.remainingMs,1000);
  assert.equal(v.queued,3);assert.equal(v.blockedFixed,null);
  assert.equal(v.records[0].key,end.key);assert.equal(v.records[0].status,'text-reply');
  assert.equal(m.admit(early.key,20000),true);
  v=m.view(20000);
  assert.equal(v.visible[1].remainingMs,1000);
  assert.match(v.visible[1].summary,/先前阶段/);
  assert.equal(v.records[0].key,end.key);assert.equal(v.records[0].status,'text-reply');
});

// Natural result text is a short literal display-only projection.
const {naturalResultPreview,naturalTextFact}=require('../web/task-briefing.js');
test('natural preview binds exact source/turn and strips only actual source citations; no hidden query, raw source body or arbitrary URL',()=>{
  const taskId=id(201),p={taskId,revision:1,turn:2,status:'reply',events:[{sequence:1,stage:'accepted'},{sequence:2,stage:'reply'}]};
  const s={phase:'done',dshTextOnly:true,dshTextReceiver:'deepseek',taskId:null,receiptCurrent:false,replySource:'dsh_text_reply',
    dshTask:{taskId,revision:1,paused:false},dshTextTurn:p,
    continuousVoice:{scope:'native_dsh',mode:'chat',evidence:'ordered_pcm',controlAuthorized:false},
    dshNaturalTurn:{taskId,revision:1,turn:2,resultKind:'search',summary:'待核公开资料'}};
  const suffix='\nDeepSeek Search API 已返回本轮公开来源；实际查询：不应放到泡中的查询。\n• 标题 — https://example.org/exact\n  不应展示的来源正文';
  const prefix='DSH 文字建议 · DSH 模型整理（来源内容和结论仍需核对）：\n';
  const actual={...s,detail:prefix+'据所列公开来源，时间为1970年。[资料](https://example.org/exact)'+suffix};
  assert.ok(naturalTextFact(actual));
  assert.equal(naturalResultPreview(actual),'据所列公开来源，时间为1970年。资料');
  for(const wrong of [
    {...actual,dshNaturalTurn:{...actual.dshNaturalTurn,turn:3}},
    {...actual,dshNaturalTurn:{...actual.dshNaturalTurn,resultKind:'unverified'}},
    {...actual,detail:prefix+'没有真正引用的答案'+suffix},
    {...actual,detail:prefix+'资料 https://example.org/other'+suffix},
    {...actual,detail:prefix+'密码：不可显示 https://example.org/exact'+suffix},
    {...actual,dshTextReceiver:'local_fixture'},
    {...actual,continuousVoice:{...actual.continuousVoice,controlAuthorized:true}},
    {...actual,dshNaturalScopeRequestFixture:true}
  ])assert.equal(naturalResultPreview(wrong),'');
  const direct={...s,dshNaturalTurn:{...s.dshNaturalTurn,resultKind:'text'},
    detail:'DSH 文字建议 · 本轮仅 DSH 文字答复或计划，未取得公开查询回执，未操作电脑。\n'+('简短原文。'.repeat(12))};
  const result=naturalResultPreview(direct);
  assert.equal(Array.from(result).length,29);
  assert.equal(result,Array.from('简短原文。'.repeat(12)).slice(0,28).join('')+'…');
});

test('natural projection does not hide an independent exact local operation, nor trust a supplied old text fact',()=>{
  const h=harness();
  const localReceipt={...receipt(77),continuousVoice:{scope:'native_dsh',mode:'chat',evidence:'ordered_pcm',controlAuthorized:false}};
  h.feed(localReceipt);
  assert.equal(h.view().visible.length,1);
  assert.equal(h.view().visible[0].status,'verified');
  const taskId=id(203),p={taskId,revision:1,turn:2,status:'reply',events:[{sequence:1,stage:'accepted'},{sequence:2,stage:'reply'}]};
  const invalid={phase:'done',dshTextOnly:true,dshTextReceiver:'deepseek',taskId:null,receiptCurrent:false,replySource:'dsh_text_reply',
    dshTask:{taskId,revision:1,paused:false},dshTextTurn:{...p,turn:3},
    continuousVoice:{scope:'native_dsh',mode:'chat',evidence:'ordered_pcm',controlAuthorized:false},
    dshNaturalTurn:{taskId,revision:1,turn:2,resultKind:'text',summary:'原目标'}};
  assert.equal(naturalTextFact(invalid,p),null);
});
