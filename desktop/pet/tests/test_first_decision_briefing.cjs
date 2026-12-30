'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {create,conversationFact}=require('../web/task-briefing.js');
const id=n=>n.toString(16).padStart(32,'0');
const record=(n,status,route,text='')=>({taskId:id(100+n),revision:1,requestId:id(n),status,text,...(route?{route}:{})});
const snapshot=(records,scope=id(999),old={})=>({...old,nativeFirstDecision:{scope,records}});
const old={phase:'thinking',dshTask:{taskId:id(50),revision:1,paused:false},dshPreview:{taskId:id(50),revision:1,status:'ready'}};
function harness(){const m=create({ttl:1000});let seq=0,now=0;return {m,feed:s=>m.ingest(s,{scope:'local-page',sequence:++seq},now),view:()=>m.view(now),step:ms=>{now+=ms;return m.view(now)}}}
test('first A/C/D receipts coexist and old lane remains genuine; no work completion implied',()=>{
 const h=harness();h.feed(snapshot([record(1,'computer_deferred','C'),record(2,'dsh_submitted','D'),record(3,'answer','A','完整答复')],id(999),old));
 const v=h.view();assert.equal(v.visible.length,3);assert.equal(v.queued,0);
 assert.equal(v.records.filter(x=>x.firstInput).length,3);
 assert.equal(v.records.find(x=>x.status==='first-computer_deferred').fixed,false);
 assert.ok(!v.visible.some(x=>x.status==='first-computer_deferred'));
 assert.equal(v.records.find(x=>x.status==='first-dsh_submitted').fixed,false);
 const a=v.records.find(x=>x.status==='first-answer');assert.equal(a.fixed,false);assert.equal(a.firstDetail,'完整答复');assert.equal(a.boundTaskId,id(103));
 assert.ok(v.records.some(x=>x.kind==='dsh'&&x.current));
 h.step(100000);assert.ok(!h.view().visible.some(x=>x.key===a.key));assert.equal(h.m.select(a.key).firstDetail,'完整答复');
 h.m.dismiss(a.key,100000);h.feed(snapshot([record(3,'answer','A','完整答复')],id(999),old));assert.ok(!h.view().visible.some(x=>x.key===a.key));
});
test('provisional cannot become work proof, genuine terminal replaces expired card, immutable terminal',()=>{
 const h=harness();h.feed(snapshot([record(1,'provisional','A','尚未完整')]));h.step(5000);
 assert.equal(h.view().visible.length,0);
 h.feed(snapshot([record(1,'answer','A','真实完整版')]));const a=h.view().visible[0];assert.equal(a.firstDetail,'真实完整版');
 h.feed(snapshot([record(1,'answer','A','冒充另一答复')]));assert.equal(h.m.select(a.key).firstDetail,'真实完整版');
});
test('scope change removes old first details without retiring original DSH',()=>{
 const h=harness();h.feed(snapshot([record(1,'answer','A','档案一答复')],id(999),old));
 let a=h.view().records.find(x=>x.firstInput);h.feed(snapshot([],id(1000),old));
 assert.equal(h.m.select(a.key),null);assert.ok(h.view().records.some(x=>x.kind==='dsh'));
});
test('corruption, wrong route or oversize records deny display without fake status',()=>{
 const h=harness();h.feed(snapshot([record(1,'computer_scheduled','A')],id(999),old));
 assert.equal(h.view().records.some(x=>x.firstInput),false);
 h.feed(snapshot([record(1,'answer','A','正文'),record(1,'answer','A','再次')],id(999),old));
 assert.equal(h.view().records.some(x=>x.firstInput),false);
 h.feed(snapshot([record(2,'answer','A','正文')],id(999),old));assert.equal(h.view().records.filter(x=>x.firstInput).length,1);
 h.feed({...old,nativeFirstDecision:{scope:'bad',records:[]}});assert.equal(h.view().records.some(x=>x.firstInput),false);
});

test('unclassified waiting is silent and exact unsent failure is transient',()=>{
 const h=harness();
 h.feed(snapshot([record(1,'queued'),record(2,'answer','A','另一个有效答复')],id(999),old));
 const q=h.view().records.find(x=>x.status==='first-queued');
 assert.ok(q);assert.equal(q.fixed,false);assert.match(q.firstDetail,/尚未发送模型/);
 assert.ok(!h.view().visible.some(x=>x.key===q.key));assert.equal(h.view().queued,0);
 h.feed(snapshot([record(1,'queue_retired'),record(2,'answer','A','另一个有效答复')],id(999),old));
 const r=h.m.select(q.key);assert.equal(r.status,'first-queue_retired');assert.equal(r.fixed,false);assert.equal(r.firstNotice,true);
 assert.match(r.firstDetail,/没有发送模型/);assert.ok(h.view().records.some(x=>x.kind==='dsh'&&x.current));
 h.step(1001);h.feed(snapshot([record(1,'queue_retired')],id(999),old));
 assert.ok(!h.view().visible.some(x=>x.key===q.key));
});

test('actual independent D observations retain task list with at most three visual slots',()=>{
 const h=harness();
 h.feed(snapshot([record(1,'dsh_submitted','D'),record(2,'dsh_running','D'),record(3,'answer','A','独立答复'),
                  record(4,'computer_scheduled','C'),record(5,'dsh_queued','D')],id(999),old));
 let v=h.view();assert.equal(v.visible.length,3);assert.equal(v.records.filter(x=>x.firstInput).length,5);
 const a=v.records.find(x=>x.taskId===id(1));assert.equal(a.fixed,false);
 assert.match(a.firstDetail,/结果待返回/);
 h.feed(snapshot([record(1,'dsh_completed','D','实际官方正文'),record(2,'dsh_stopping','D'),
                  record(3,'answer','A','独立答复'),record(4,'computer_scheduled','C'),record(5,'dsh_queued','D')],id(999),old));
 v=h.view();const completed=h.m.select(a.key);
 assert.equal(completed.status,'first-dsh_completed');assert.equal(completed.fixed,true);
 assert.match(completed.firstDetail,/实际官方正文/);assert.match(completed.firstDetail,/实际外部效果需核对/);
 assert.ok(!completed.summary.includes('实际官方正文'));
 const b=v.records.find(x=>x.taskId===id(2));assert.equal(b.fixed,false);
 h.feed(snapshot([record(1,'dsh_completed','D','实际官方正文'),record(2,'dsh_stop_unknown','D')],id(999),old));
 assert.equal(h.m.select(b.key).fixed,true);assert.match(h.m.select(b.key).firstDetail,/未确认原 DSH 停止/);
 assert.equal(h.m.select(a.key).status,'first-dsh_completed');
 assert.ok(h.view().records.some(x=>x.kind==='dsh'&&x.current));
});

test('deferred C updates disclose actual terminal without sticky operation notices',()=>{
 for(const [status,notice] of [['computer_update_unverified',true],['computer_update_expired',true],['computer_update_stopped',false],['computer_reobserved',false]]){
  const h=harness();h.feed(snapshot([record(1,'computer_deferred','C')]));
  h.feed(snapshot([record(1,status,'C')]));
  const r=h.view().records.find(x=>x.status==='first-'+status);
  assert.ok(r,status);assert.equal(r.fixed,false);assert.notEqual(r.status,'done');
  assert.equal(h.view().visible.some(x=>x.key===r.key),notice);
  h.step(1001);h.feed(snapshot([record(1,status,'C')]));
  assert.equal(h.view().visible.length,0);assert.equal(h.view().queued,0);
 }
});

test('all routine C states are detail-only; independent A/D and terminal latch remain',()=>{
 for(const status of ['computer_verified','computer_unknown','computer_stopped','computer_handoff']){
  const h=harness();
  const same=[record(2,'answer','A','独立回答'),record(3,'dsh_submitted','D')];
  h.feed(snapshot([record(1,'computer_running','C'),...same],id(999),old));
  const c=h.view().records.find(x=>x.status==='first-computer_running');
  assert.ok(c);assert.equal(c.fixed,false);assert.ok(!h.view().visible.some(x=>x.key===c.key));
  h.feed(snapshot([record(1,status,'C'),...same],id(999),old));
  const ended=h.m.select(c.key);
  assert.equal(ended.status,'first-'+status);assert.equal(ended.fixed,false);
  assert.ok(!h.view().visible.some(x=>x.key===c.key));
  assert.equal(h.view().records.find(x=>x.status==='first-answer').firstDetail,'独立回答');
  assert.equal(h.view().records.find(x=>x.status==='first-dsh_submitted').fixed,false);
  assert.ok(h.view().visible.length<=3);
  h.feed(snapshot([record(1,'computer_running','C'),...same],id(999),old));
  assert.equal(h.m.select(c.key).status,'first-'+status);
  assert.ok(!h.view().visible.some(x=>x.key===c.key));
 }
});

test('v2 old C/D exact admitted receipt binds request preview once, never A or later target',()=>{
 const h=harness(), q=id(1), exec=id(40);
 const waiting={...record(1,'waiting'),taskId:q,revision:1};
 h.feed(snapshot([waiting,record(2,'answer','A','独立回答')]));
 let first=h.view().records.find(x=>x.taskId===q);
 assert.equal(first.boundTaskId,q);assert.equal(first.boundRevision,1);
 const accepted={...record(1,'dsh_admitted','D'),taskId:exec,revision:2};
 h.feed(snapshot([accepted,record(2,'answer','A','独立回答')]));
 const bound=h.m.select(first.key);assert.equal(bound.status,'first-dsh_admitted');
 assert.equal(bound.boundTaskId,exec);assert.equal(bound.boundRevision,2);assert.equal(bound.fixed,false);
 assert.match(bound.firstDetail,/尚待原 DSH 提交回执/);
 assert.equal(h.view().records.filter(x=>x.taskId===q).length,1);
 h.feed(snapshot([{...accepted,status:'dsh_running'},record(2,'answer','A','独立回答')]));
 assert.equal(h.m.select(first.key).status,'first-dsh_running');
 // Neither a later different target nor stale request-shaped waiting
 // can change this genuine first claim identity or ordinary A.
 h.feed(snapshot([{...accepted,taskId:id(41),revision:3,status:'dsh_running'},record(2,'answer','A','独立回答')]));
 assert.equal(h.m.select(first.key).boundTaskId,exec);
 h.feed(snapshot([waiting,record(2,'answer','A','独立回答')]));
 assert.equal(h.m.select(first.key).boundRevision,2);
 assert.equal(h.view().records.find(x=>x.taskId===id(2)).firstDetail,'独立回答');
 const c=harness(), cp={...record(4,'queued'),taskId:id(4),revision:1};
 c.feed(snapshot([cp]));
 c.feed(snapshot([{...record(4,'computer_deferred','C'),taskId:id(90),revision:2}]));
 const cut=c.view().records.find(x=>x.taskId===id(4));
 assert.equal(cut.boundTaskId,id(90));assert.equal(cut.boundRevision,2);assert.equal(cut.status,'first-computer_deferred');
 const x=harness(), a={...record(3,'waiting'),taskId:id(3),revision:1};
 x.feed(snapshot([a]));
 x.feed(snapshot([{...record(3,'answer','A','不能更换'),taskId:id(55),revision:2}]));
 assert.equal(x.view().records.find(x=>x.taskId===id(3)).boundTaskId,id(3));
});

test('v2 genuine following revision and refused attempt display separately without fake duplicate',()=>{
 const h=harness(), task=id(80);
 const old={...record(1,'dsh_running','D'),taskId:task,revision:1};
 const candidate={...record(2,'waiting'),taskId:id(2),revision:1};
 h.feed(snapshot([old,candidate]));
 const failed={...record(2,'dsh_not_admitted','D'),taskId:task,revision:2};
 h.feed(snapshot([old,failed]));
 const v=h.view(), own=v.records.filter(r=>r.firstInput&&r.boundTaskId===task);
 assert.equal(own.length,2);
 assert.deepEqual(own.map(r=>[r.boundRevision,r.status]),[[1,'first-dsh_running'],[2,'first-dsh_not_admitted']]);
 assert.ok(v.visible.length<=3);
});

test('nine ordinary A replies each replace the prior notification and expire',()=>{
 for(const manualAdmission of [false,true]){
  const m=create({ttl:1000,manualAdmission});let seq=0,now=0,old;
  const scope='local-page',idScope=id(999);
  const feed=n=>{
    const rs=Array.from({length:Math.min(n,3)},(_,i)=>record(Math.max(1,n-2)+i,'answer','A','答复 '+(Math.max(1,n-2)+i)));
    m.ingest(snapshot(rs,idScope),{scope,sequence:++seq},++now);
    let v=m.view(now);while(manualAdmission&&v.next&&v.visible.length<3){
      assert.ok(m.admit(v.next.key,now));v=m.view(now);
    }
    return v;
  }
  for(let n=1;n<=9;n++){
    const v=feed(n);if(n===1)old=v.visible[0].key;
    assert.equal(v.visible.length,1);assert.equal(v.visible[0].firstDetail,'答复 '+n);assert.equal(v.visible[0].fixed,false);
    assert.ok(v.visible.every(x=>Number(x.firstDetail.slice(3))===n));
  }
  assert.equal(m.select(old).firstDetail,'答复 1'); // original receipt evidence retained
  now+=1001;assert.equal(m.view(now).visible.length,0);
  m.ingest(snapshot([record(9,'answer','A','答复 9')],idScope),{scope,sequence:++seq},++now);
  assert.equal(m.view(now).visible.length,0);assert.equal(m.view(now).queued,0);
 }
});
test('C Stop stays truthful detail, D terminal stays fixed while replacing A',()=>{
 const h=harness(),c=record(60,'computer_stopped','C'),d=record(61,'dsh_completed','D','任务终稿');
 h.feed(snapshot([c,d,record(1,'answer','A','答复一')]));
 const v=h.view(),old=v.visible.find(r=>r.status==='first-answer');
 h.m.view(0,{hold:true});
 h.feed(snapshot([c,d,record(2,'answer','A','答复二')]));
 assert.ok(!h.view().visible.some(r=>r.key===old.key));
 h.m.view(0,{hold:false});
 const final=h.view();assert.equal(final.visible.length,2);
 assert.ok(!final.visible.some(r=>r.status==='first-computer_stopped'));
 assert.ok(final.records.some(r=>r.status==='first-computer_stopped'&&!r.fixed));
 assert.ok(final.visible.some(r=>r.status==='first-dsh_completed'));
 assert.ok(final.visible.some(r=>r.firstDetail==='答复二'));
 assert.ok(!final.visible.some(r=>r.key===old.key));
});

test('conversation projection accepts only exact same-scope complete A and status-only C/D',()=>{
 const a={...record(1,'answer','A','完整 <b>正文</b>'),inputText:'问题'};
 const c={...record(2,'computer_handoff','C'),elapsedMs:2130};
 const d=record(3,'dsh_completed','D');
 const scope=id(999),snap=records=>({...snapshot([a],scope),nativeConversation:{scope,records}});
 const f=conversationFact(snap([a,c,d]));
 assert.deepEqual(f.records.map(x=>[x.route,x.question,x.reply,x.elapsedMs]),[
   ['A','问题','完整 <b>正文</b>',undefined],['C','','',2130],['D','','',undefined]]);
 for(const bad of [[{...a,status:'provisional'}],[{...a,inputText:''}],[{...a,elapsedMs:0}],
     [{...c,inputText:'不应传输'}],[{...c,text:'伪造操作正文'}],[{...c,status:'computer_running',elapsedMs:33}],
     [{...d,elapsedMs:2}],[{...d,officialUrl:'https://example.com/'}],[a,a]])assert.equal(conversationFact(snap(bad)),null);
 assert.equal(conversationFact({...snap([a]),nativeConversation:{scope:id(777),records:[a]}}),null);
 assert.equal(conversationFact(snapshot([a],scope)),null);
});
test('three pinned safety receipts cannot be evicted by A, and queued A expires',()=>{
 const h=harness(),c=record(60,'dsh_failed','D'),d=record(61,'dsh_completed','D'),d2=record(63,'dsh_stop_unknown','D');
 h.feed(snapshot([c,d,d2]));h.feed(snapshot([c,d,record(1,'answer','A','新聊天')]));
 assert.equal(h.view().visible.filter(x=>x.fixed).length,3);
 assert.ok(!h.view().visible.some(x=>x.status==='first-answer'));
 h.step(1001);assert.equal(h.view().queued,0);
 assert.equal(h.view().visible.filter(x=>x.fixed).length,3);
});

test('C verification detail never occupies a visible/queued slot or requires manual dismissal',()=>{
 for(const manualAdmission of [false,true]){
  const m=create({ttl:1000,manualAdmission});let seq=0,now=0;
  const scope=id(999),base=[record(2,'dsh_stop_unknown','D'),record(3,'answer','A','独立答复')];
  const feed=rs=>{
   m.ingest(snapshot(rs,scope),{scope:'local-page',sequence:++seq},now);
   let v=m.view(now);
   while(manualAdmission&&v.next&&v.visible.length<3){assert.ok(m.admit(v.next.key,now));v=m.view(now);}
   return v;
  };
  let v=feed([record(1,'computer_running','C'),...base]);
  const running=v.records.find(r=>r.status==='first-computer_running');
  assert.ok(running);assert.equal(v.visible.length,2);assert.ok(!v.visible.some(x=>x.key===running.key));
  v=feed([record(1,'computer_unknown','C'),...base]);
  assert.equal(v.visible.length,2);assert.equal(v.queued,0);assert.equal(v.next,null);
  assert.ok(v.visible.some(r=>r.status==='first-dsh_stop_unknown'&&r.fixed));
  assert.ok(v.visible.some(r=>r.status==='first-answer'&&r.firstDetail==='独立答复'));
  const unknown=m.select(running.key);
  assert.equal(unknown.status,'first-computer_unknown');assert.equal(unknown.fixed,false);
  assert.match(unknown.firstDetail,/证据不足.*请勿直接重试/);
  assert.equal(m.dismiss(unknown.key,now),false);
  const history=conversationFact({...snapshot([record(1,'computer_unknown','C')],scope),nativeConversation:{
   scope,records:[{...record(1,'computer_unknown','C'),elapsedMs:2410}]}});
  assert.equal(history.records[0].status,'computer_unknown');
  assert.equal(history.records[0].label,'操作结果待核对');
  assert.equal(history.records[0].elapsedMs,2410);
  now+=100;
  feed([record(1,'computer_unknown','C'),...base]); // normal repeated poll
  feed([record(1,'computer_running','C'),...base]); // stale receipt cannot reopen
  assert.equal(m.select(unknown.key).status,'first-computer_unknown');
  assert.ok(!m.view(now,{hold:true}).visible.some(r=>r.key===unknown.key));
  assert.equal(m.view(now,{hold:false}).queued,0);
 }
});
test('C processing and deliberate Stop are detail-only; only true failure warns transiently',()=>{
 for(const silent of ['computer_admitted','computer_deferred','computer_reobserved','computer_scheduled','computer_running',
    'computer_goal_queued','computer_goal_replacing','computer_goal_paused','computer_interrupted','computer_verified','computer_unknown',
    'computer_stopped','computer_handoff','computer_update_stopped']){
   const h=harness();h.feed(snapshot([record(1,silent,'C')]));
   const v=h.view();assert.equal(v.visible.length,0,silent);assert.equal(v.queued,0,silent);
   assert.equal(v.records.length,1);assert.equal(v.records[0].status,'first-'+silent);
 }
 for(const status of ['computer_update_unverified','computer_update_expired','blocked_visual','blocked_owner_input','provider_unavailable',
    'not_admitted','route_not_authorized','unknown','withdrawn_unknown']){
   const h=harness();h.feed(snapshot([record(1,'computer_deferred','C')]));
   h.feed(snapshot([record(1,status,'C')]));
   const v=h.view();assert.equal(v.visible.length,1,status);assert.equal(v.visible[0].status,'first-'+status);
   assert.equal(v.visible[0].fixed,false);assert.equal(v.visible[0].firstNotice,true);
   h.m.view(0,{hold:true});h.step(1001);h.feed(snapshot([record(1,status,'C')]));
   assert.equal(h.view().visible.length,0,status);assert.equal(h.view().queued,0,status);
 }
});

test('many actual C goal observations never form a rail backlog, before or after route, hold, Stop or stale poll',()=>{
 for(const manualAdmission of [false,true]){
  const m=create({ttl:1000,manualAdmission});let seq=0,now=0;
  const scope=id(999),base=[record(500,'dsh_completed','D'),record(501,'answer','A','独立真实答复')];
  const feed=rs=>{
   m.ingest(snapshot(rs,scope),{scope:'local-page',sequence:++seq},now);
   let v=m.view(now,{hold:false});while(manualAdmission&&v.next&&v.visible.length<3){assert.ok(m.admit(v.next.key,now));v=m.view(now);}
   assert.ok(!v.visible.some(x=>x.firstRoute==='C'||x.status==='first-queued'||x.status==='first-waiting'));
   assert.equal(v.queued,0);assert.equal(v.visible.length,2);
   return v;
  };
  // More than the 53 observations of the real report, with exact request IDs
  // and the actual 3-latest Host-shaped window. No synthetic work receipts.
  for(let n=1;n<=60;n++){
   for(const status of ['queued','waiting','computer_admitted','computer_scheduled','computer_running','computer_handoff']){
    const v=feed([record(n,status,status.startsWith('computer_')?'C':undefined),...base]);
    assert.equal(v.records.find(x=>x.taskId===id(n)).status,'first-'+status);
   }
   feed([record(n,'computer_running','C'),...base]); // late nonterminal cannot revive terminal handoff
  }
  assert.equal(feed(base).records.filter(x=>x.firstRoute==='C').length,60);
 }
});

test('transient first failure cannot accumulate or wait behind pinned D warnings',()=>{
 for(const manualAdmission of [false,true]){
  const m=create({ttl:1000,manualAdmission});let seq=0,now=0;
  const ds=[record(60,'dsh_failed','D'),record(61,'dsh_completed','D'),record(62,'dsh_stop_unknown','D')];
  const feed=rs=>{m.ingest(snapshot(rs),{scope:'local-page',sequence:++seq},now);let v=m.view(now);
   while(manualAdmission&&v.next&&v.visible.length<3){assert.ok(m.admit(v.next.key,now));v=m.view(now);}
   return v;};
  feed(ds);
  for(let i=1;i<=20;i++){
   const v=feed([...ds,record(i,'computer_update_unverified','C')]);assert.equal(v.queued,1);
   assert.equal(v.visible.filter(x=>x.fixed&&x.firstRoute==='D').length,3);
  }
  now+=1001;assert.equal(m.view(now,{hold:true}).queued,0);
  const v=feed(ds);assert.equal(v.visible.length,3);assert.ok(v.records.some(x=>x.firstNotice));
  assert.ok(m.dismiss(v.visible[0].key,now));assert.equal(m.view(now,{hold:false}).queued,0);
  assert.ok(!m.view(now).visible.some(x=>x.firstNotice));
 }
});

test('successful verified C is detail-only on both live transition and initial observation',()=>{
 for(const manualAdmission of [false,true])for(const fromRunning of [false,true]){
  const m=create({ttl:1000,manualAdmission});let seq=0,now=0;
  const scope=id(999),base=[record(2,'dsh_completed','D','任务终稿'),record(3,'answer','A','独立答复')];
  const feed=rs=>{
   m.ingest(snapshot(rs,scope),{scope:'local-page',sequence:++seq},now);
   let v=m.view(now);
   while(manualAdmission&&v.next&&v.visible.length<3){assert.ok(m.admit(v.next.key,now));v=m.view(now);}
   return v;
  };
  const c=record(1,'computer_running','C');
  if(fromRunning){const running=feed([c,...base]);assert.ok(running.records.some(r=>r.status==='first-computer_running'));assert.ok(!running.visible.some(r=>r.status==='first-computer_running'));}
  const done={...c,status:'computer_verified'};
  const v=feed([done,...base]);
  assert.equal(v.visible.length,2);assert.equal(v.queued,0);assert.equal(v.next,null);
  assert.ok(v.visible.some(r=>r.status==='first-dsh_completed'&&r.fixed));
  assert.ok(v.visible.some(r=>r.status==='first-answer'&&r.firstDetail==='独立答复'));
  const detail=v.records.find(r=>r.status==='first-computer_verified');
  assert.ok(detail);assert.equal(detail.fixed,false);
  assert.match(detail.firstDetail,/成功结束.*已核验实际操作结果/);
  assert.equal(m.dismiss(detail.key,now),false);
  const history=conversationFact({...snapshot([done],scope),nativeConversation:{
   scope,records:[{...done,elapsedMs:1830}]}});
  assert.equal(history.records[0].status,'computer_verified');
  assert.equal(history.records[0].label,'电脑任务已核验');
  assert.equal(history.records[0].elapsedMs,1830);
  now+=100;
  feed([done,...base]);feed([c,...base]); // repeated/stale poll
  assert.equal(m.select(detail.key).status,'first-computer_verified');
  assert.ok(!m.view(now,{hold:true}).visible.some(r=>r.key===detail.key));
  assert.equal(m.view(now,{hold:false}).queued,0);
 }
});


test("native owner technical unavailable is not an authorization prompt",()=>{
 const h=harness();h.feed(snapshot([record(9,"blocked_owner_input","C")]));
 assert.equal(h.view().visible[0].status,"first-blocked_owner_input");
 assert.equal(h.view().visible[0].fixed,false);
});


test("C3 goal pause stays in task detail and never claims completion",()=>{
 const h=harness();h.feed(snapshot([record(8,"computer_goal_paused","C")]));
 const v=h.view();assert.equal(v.visible.length,0);assert.equal(v.records[0].status,"first-computer_goal_paused");
});

test('C3 whole-goal feedback is detail only; nonverified state never supplies a result',()=>{
 const scope=id(999),c={...record(7,'computer_verified','C'),goalFeedback:'结果：96',elapsedMs:2100};
 const s={...snapshot([{...record(7,'computer_verified','C'),goalFeedback:c.goalFeedback}],scope),nativeConversation:{scope,records:[c]}};
 const f=conversationFact(s);assert.equal(f.records[0].reply,'结果：96');
 const h=harness();h.feed(s);assert.equal(h.view().visible.length,0);
 assert.equal(h.view().records.find(r=>r.firstInput).firstDetail,'结果：96');
 for(const wrong of [{...c,status:'computer_unknown'},{...c,goalFeedback:'bad\nline'},{...c,goalFeedback:''},{...c,route:'D'}]){
   assert.equal(conversationFact({...s,nativeConversation:{scope,records:[wrong]}}),null);
 }
});
