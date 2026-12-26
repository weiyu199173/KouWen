'use strict';
// Independent projected/DOM contract. All state rows below are exact-shaped
// synthetic public enum fixtures, not actual user interaction or SDK output.
// The original task-briefing.js/pet.js and existing split-DOM harness run.
// No commands, network, models, devices, physical GUI or production changes.
const test=require('node:test'), assert=require('node:assert/strict');
const fs=require('node:fs'), path=require('node:path');
const api=require('../web/task-briefing.js');
const SOURCE='dsh_voice_team_fixture', ID='a'.repeat(32), SCOPE='b'.repeat(32);
const LEGACY='dsh_local_fixture', REAL='deepseek_team';
const events=items=>items.map(([stage,fields={}],i)=>({sequence:i+1,stage,...fields}));
const stages=['root_received','root_step'];
function tree({source=SOURCE,taskId=ID,revision=1,turn=1,count=1,complete=true}={}){
  const children=[],teamTasks=[],ev=stages.map(x=>[x]);
  for(let i=1;i<=count;i++){
    const childId='child-'+i,teamTaskId='task-'+i, c={childId},
      t=rev=>({teamTaskId,teamTaskRevision:rev});
    children.push({id:childId,state:complete?'settled':'working',taskIds:[teamTaskId]});
    teamTasks.push({teamTaskId,teamTaskRevision:complete?3:2,status:complete?'completed':'in_progress',
      ownerId:childId,blockedBy:[],ready:false});
    ev.push(['task_pending',t(1)],['child_created',c],['child_working',c],['task_working',t(2)]);
    if(complete)ev.push(['task_completed',t(3)],['child_settled',c]);
  }
  if(complete){if(count)ev.push(['root_review']);ev.push(['root_complete']);}
  return {schema:1,source,taskId,revision,turn,
    status:complete?(source===REAL?'team-complete':'fixture-complete'):'observing',
    root:{id:'lead',state:complete?'settled':'working'},children,teamTasks,events:events(ev),projectionIncomplete:false};
}
function snapshot(t,detail='合成当前正文'){
  const reply=['fixture-complete','team-complete'].includes(t.status);
  return {phase:reply?'done':'thinking',detail,taskId:null,receiptCurrent:false,
    dshTextOnly:true,dshTeamMode:true,dshTextReceiver:t.source===REAL?'deepseek':'local_fixture',
    ...(t.source===SOURCE?{dshNaturalTeamFixture:true}:{}),
    replySource:reply?'dsh_text_reply':null,dshTask:{taskId:t.taskId,revision:t.revision,paused:false},
    dshTextTurn:{taskId:t.taskId,revision:t.revision,turn:t.turn,status:reply?'reply':'waiting',
      events:events((reply?['accepted','handoff','reply']:['accepted','handoff']).map(x=>[x]))},
    dshTeamTurn:t};
}
function record(t,ordinal){
  const reply=['fixture-complete','team-complete'].includes(t.status);
  return {ordinal,taskId:t.taskId,revision:t.revision,turn:t.turn,kind:'team',
    receiver:t.source===REAL?'deepseek':'local_fixture',...(t.source===SOURCE?{teamSource:SOURCE}:{}),
    status:reply?'reply':'observing',events:reply?['accepted','handoff','reply']:['accepted','handoff'],
    team:t,observedAt:1735000000+ordinal};
}
const hist=(...rec)=>({schema:1,scope:SCOPE,records:rec,hasMore:false});
function stripEvent(ev,stage){return ev.filter(e=>e.stage!==stage).map((e,i)=>({...e,sequence:i+1}));}
function advance(model,now,n=60){for(let i=0;i<n;i++){const v=model.view(now+=100);assert(v.visible.length<=3)}return now;}
function fixture(){
  const source=fs.readFileSync(path.join(__dirname,'test_pet_split.cjs'),'utf8')
    .split("test('idle only the existing summon;")[0];
  assert(source.includes('function fixture(size={})')&&!source.includes("test('idle only"));
  return new Function('require','__dirname',source+'\nreturn fixture;')(require,__dirname)();
}
const text=el=>[el.textContent,...(el.children||[]).map(text)].join(' ');
function settleDOM(f,n=130){for(let i=0;i<n;i++){f.step(300);assert(f.$('task-briefs').children.length<=3)}}
const fixed=(f,pattern)=>f.$('task-briefs').children.find(x=>x.dataset.fixed==='true'&&pattern.test(text(x)));

test('new 0/0 direct answer has exact source and no fictitious child/review or teamwork caption',()=>{
  const t=tree({count:0}),s=snapshot(t),f=api.teamFact(s);
  assert(f);assert.equal(f.source,SOURCE);assert.equal(f.children.length,0);assert.equal(f.teamTasks.length,0);
  assert.deepEqual(f.events.map(e=>e.stage),['root_received','root_step','root_complete']);
  const model=api.create({ttl:30});assert(model.ingest(s,{scope:SCOPE,sequence:1},0));
  const now=advance(model,0),card=model.view(now).visible.find(c=>c.fixed);
  assert(card);assert.equal(card.status,'team-root_complete');assert.match(card.title,/文字答复/);
  assert.doesNotMatch(card.title,/汇总|子智能体|团队协作/);
  const h=api.historyFact(hist(record(t,1)));assert(h);
  assert.equal(h.records[0].team.source,SOURCE);
  assert.match(api.historyStatus(h.records[0]),/文字答复/);
  assert.doesNotMatch(api.historyDetail(h.records[0]),/团队文字汇总曾返回|主智能体汇总中|文字已汇总/);
});
test('new 1/1 and legacy strict 2/2 / real 1/1 remain source-specific exact projections',()=>{
  for(const t of [tree(),tree({source:LEGACY,count:2}),tree({source:REAL,count:1})]){
    const f=api.teamFact(snapshot(t));
    assert(f);assert.equal(f.source,t.source);assert.equal(f.children.length,t.children.length);
    assert.equal(f.teamTasks.at(-1).teamTaskRevision,3);
  }
  for(const t of [tree({source:LEGACY,count:0}),tree({source:LEGACY,count:1}),tree({source:REAL,count:0}),tree({count:2})])
    assert.equal(api.teamFact(snapshot(t)),null);
  const s=snapshot(tree());
  for(const patch of [{dshNaturalTeamFixture:false},{dshNaturalTeamFixture:undefined},{dshNaturalTeamFixture:1},
      {dshTextReceiver:'deepseek'},{dshTeamMode:false},{dshTextOnly:false}]){
    assert.equal(api.teamFact({...s,...patch}),null);
    const m=api.create({ttl:30});m.ingest({...s,...patch},{scope:SCOPE,sequence:1},0);
    const v=m.view(advance(m,0));
    assert(!v.visible.some(c=>c.status==='team-root_complete'));
  }
  for(const src of [LEGACY,REAL])assert.equal(api.teamFact({...snapshot(tree({source:src,count:src===LEGACY?2:1})),dshNaturalTeamFixture:true}),null);
  for(const patch of [{revision:2},{turn:2},{taskId:'f'.repeat(32)},{source:LEGACY}]){
    assert.equal(api.teamFact({...s,dshTeamTurn:{...s.dshTeamTurn,...patch}}),null);
  }
});
test('new terminal rows and genuine event lifecycle must match; no fake review, ownership or late work',()=>{
  const direct=tree({count:0});
  direct.events=events([['root_received'],['root_step'],['root_review'],['root_complete']]);
  assert.equal(api.teamFact(snapshot(direct)),null);
  const valid=tree();
  const bad=[];
  let t=structuredClone(valid);t.children[0].taskIds=[];t.teamTasks[0].ownerId='lead';bad.push(t);
  t=structuredClone(valid);t.events=stripEvent(t.events,'child_working');bad.push(t);
  t=structuredClone(valid);t.events=stripEvent(t.events,'task_working');bad.push(t);
  t=structuredClone(valid);t.events.at(-3).stage='child_working';bad.push(t);
  t=structuredClone(valid);t.teamTasks[0].teamTaskRevision=4;
  t.events.splice(t.events.length-1,0,{stage:'task_update',teamTaskId:'task-1',teamTaskRevision:4});
  t.events=t.events.map((e,i)=>({...e,sequence:i+1}));bad.push(t);
  for(const row of bad)assert.equal(api.teamFact(snapshot(row)),null);
});
test('mixed historical valid explicit sources survive, old rows not re-labeled, forged source or terminal rejected',()=>{
  const direct=tree({count:0,revision:1,turn:1}),team=tree({revision:2,turn:2});
  const old=tree({source:LEGACY,count:2,taskId:'c'.repeat(32)}),real=tree({source:REAL,count:1,taskId:'d'.repeat(32)});
  const r=[record(team,4),record(direct,3),record(real,2),record(old,1)];
  const h=api.historyFact(hist(...r));assert(h);
  assert.deepEqual(h.records.map(x=>x.team.source),[SOURCE,SOURCE,REAL,LEGACY]);
  assert.equal(h.records[0].taskId,h.records[1].taskId);
  assert.notEqual(h.records[0].key,h.records[1].key);
  assert(h.records.every(x=>x.team.observedOnly===true));
  for(const patch of [{teamSource:undefined},{teamSource:null},{teamSource:'unknown'},{teamSource:LEGACY},
      {receiver:'deepseek'},{kind:'text'}]){
    const bad=[{...r[0],...patch},...r.slice(1)];assert.equal(api.historyFact(hist(...bad)),null);
  }
  for(const row of [r[2],r[3]])assert.equal(api.historyFact(hist({...row,teamSource:SOURCE})),null);
  const noTree={...r[0],team:null};assert.equal(api.historyFact(hist(noTree)),null);
  const wrong=structuredClone(r[0]);wrong.team.revision=1;
  assert.equal(api.historyFact(hist(wrong)),null);
});
test('shared three-card model retains old fixed observations, same short child/task ids remain exact rev/turn',()=>{
  const m=api.create({ttl:30}),one=snapshot(tree()),two=snapshot(tree({revision:2,turn:2}));
  m.ingest(one,{scope:SCOPE,sequence:1},0);let now=advance(m,0);
  const fixed1=m.view(now).visible.filter(x=>x.fixed);assert.equal(fixed1.length,2);
  m.ingest(two,{scope:SCOPE,sequence:2},++now);now=advance(m,now);
  const items=m.view(now);assert.equal(items.visible.length,3);assert(items.queued>0);
  assert(fixed1.every(x=>items.visible.some(y=>y.key===x.key)));
  const oldTask=fixed1.find(x=>x.teamTaskId==='task-1'),newTask=items.visible.find(x=>x.teamTaskId==='task-1'&&x.revision===2);
  assert(oldTask&&newTask);assert.notEqual(oldTask.key,newTask.key);
  assert.equal(m.select(oldTask.key).current,false);assert.equal(m.select(newTask.key).current,true);
  assert.equal(m.select(oldTask.key).turn,1);assert.equal(m.select(newTask.key).turn,2);
  assert.equal(items.records.length,2);
  now+=5000;assert.equal(m.view(now).visible.length,3);
  assert(m.dismiss(oldTask.key,now));now=advance(m,now);
  const final=m.view(now);assert.equal(final.records.length,2);
  assert(!final.visible.some(x=>x.key===oldTask.key));
  assert(final.visible.some(c=>c.status==='team-root_complete'&&c.revision===2&&c.current));
  m.ingest(one,{scope:SCOPE,sequence:3},++now);
  assert(!m.view(now).visible.some(c=>c.key===oldTask.key));
  assert(!m.view(now).records.some(c=>c.current&&c.revision===1));
});
test('original pet DOM opens correct historical and current details; X only dismisses a notice',()=>{
  const a=tree(),b=tree({revision:2,turn:2});
  const sa=snapshot(a,'OLDER_SYNTHETIC_REPLY'),sb=snapshot(b,'CURRENT_SYNTHETIC_REPLY');
  sa.dshTaskHistory=hist(record(a,1));sb.dshTaskHistory=hist(record(b,2),record(a,1));
  const f=fixture(),{$}=f;f.observe(sa);settleDOM(f);
  const old= fixed(f,/子任务已登记完成.*修订 1/);
  const oldRoot=fixed(f,/已汇总.*修订 1/);
  assert(old&&oldRoot);
  f.observe(sb);settleDOM(f,180);
  const parent=$('task-briefs');assert(parent.children.includes(old)&&parent.children.includes(oldRoot));
  assert.equal(parent.children.length,3);
  assert.equal($('observed-task-list').children.length,2);
  const posts=f.commands.length;
  old.children[0].onclick({isTrusted:true});
  assert.equal($('panel').dataset.petView,'tasks');assert.equal($('task-history-detail').hidden,false);
  assert.match($('task-history-detail').textContent,/记录 1 \/ 修订 1 \/ 轮 1/);
  assert.doesNotMatch($('task-history-detail').textContent,/CURRENT_SYNTHETIC_REPLY/);
  f.click('close-panel');assert.equal(f.commands.length,posts);
  const retainedCurrent=fixed(f,/子任务已登记完成.*修订 2/);assert(retainedCurrent);
  const retained=[oldRoot,retainedCurrent], retainedYs=retained.map(x=>x.style.getPropertyValue("--brief-y"));
  const queue=()=>Number($("task-list-hint").textContent.match(/(\d+) 条待显示/)[1]);
  const beforeQueue=queue();
  console.log("BEFORE_X",JSON.stringify({cards:parent.children.map(x=>({text:text(x),fixed:x.dataset.fixed,y:x.style.getPropertyValue("--brief-y")})),queue:beforeQueue,commands:f.commands.length}));
  old.children[1].onclick({isTrusted:true});
  assert(!parent.children.includes(old));assert(parent.children.includes(oldRoot));
  assert.equal(f.commands.length,posts);settleDOM(f,180);
  const current=fixed(f,/子任务已登记完成.*修订 2/);
  const currentRoot=fixed(f,/已汇总.*修订 2/);
  assert(current&&currentRoot);assert.equal(current,retainedCurrent);assert(retained.every((x,i)=>parent.children.includes(x)&&x.style.getPropertyValue("--brief-y")===retainedYs[i]));assert.equal(queue(),beforeQueue-1);assert.equal(f.commands.length,0);
  console.log("AFTER_X",JSON.stringify({cards:parent.children.map(x=>({text:text(x),fixed:x.dataset.fixed,y:x.style.getPropertyValue("--brief-y")})),queue:queue(),commands:f.commands.length,retainedSame:true}));
  current.children[0].onclick({isTrusted:true});
  assert.equal($('panel').dataset.detailOwner,'current');
  assert.match($('detail').textContent,/CURRENT_SYNTHETIC_REPLY/);
  assert.equal($('team-detail').hidden,false);
  assert.match($('team-root-state').textContent,/本机虚构/);
  assert.doesNotMatch($('team-root-state').textContent,/DeepSeek/);
  assert.match($('team-event-scope').textContent,/所见修订 3/);
  f.click('close-panel');current.children[1].onclick({isTrusted:true});
  assert(!parent.children.includes(current));assert.equal(f.commands.length,posts);
  assert.equal($('observed-task-list').children.length,2);
});

test('original direct-answer detail is local text, never a pretend team review',()=>{
  const t=tree({count:0}),s=snapshot(t,'DIRECT_FICTIONAL_TEXT');
  s.dshTaskHistory=hist(record(t,1));
  const f=fixture(),{$}=f;f.observe(s);settleDOM(f);
  const c=fixed(f,/文字答复/);assert(c);
  assert.doesNotMatch(text(c),/汇总|子智能体 [12]|子任务 [12]/);
  c.children[0].onclick({isTrusted:true});
  assert.equal($('panel').dataset.detailOwner,'current');
  assert.match($('detail').textContent,/DIRECT_FICTIONAL_TEXT/);
  // A 0/0 detail may omit the separate Team tree or explicitly explain
  // that none was created; neither can present a pretend completed review.
  if(!$('team-detail').hidden){
    assert.match($('team-root-state').textContent,/本机虚构/);
    assert.doesNotMatch($('team-root-state').textContent,/汇总|DeepSeek/);
    assert.doesNotMatch(text($('team-child-list')),/子智能体 [12]/);
    assert.doesNotMatch(text($('team-task-list')),/子任务 [12]/);
  }
  assert.equal(f.commands.length,0);
});
