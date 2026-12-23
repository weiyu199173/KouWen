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
  assert.equal(h.view().visible[0].status,'offered');
  assert.equal(h.view().visible[0].fixed,false);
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
  assert.equal(h.view().visible[0].status,'offered');
});
test('fixed priority can displace automatic without forgetting the latter',()=>{
  const h=harness(1000);
  h.feed(dsh(1,'ready'));h.feed(dsh(2,'ready'));h.feed(dsh(3,'ready'));
  h.step(600);
  h.feed(dsh(4,'awaiting_permissions'));
  let v=h.view();
  assert.equal(v.visible.length,3);assert.equal(v.queued,1);
  assert.ok(v.visible.some(c=>c.fixed));
  h.step(400);
  v=h.view();
  assert.equal(v.visible.length,2);assert.equal(v.queued,0);
  assert.ok(v.visible.some(c=>c.taskId===id(1)));
  assert.equal(h.step(400).visible.length,1);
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
