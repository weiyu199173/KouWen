'use strict';
// Feed actual synthetic Host snapshots from audit_new_root.py into the
// original shipped pet.js and task-briefing.js using the repo's test DOM.
// No real browser, input, command send, or API.
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path'),assert=require('node:assert/strict');
const candidate=path.resolve(process.argv[2]), snapshots=JSON.parse(fs.readFileSync(process.argv[3],'utf8'));
const mode=process.argv[4];
assert(['complete','stop'].includes(mode));
const fixtureSource=fs.readFileSync(path.join(candidate,'desktop/pet/tests/test_pet_split.cjs'),'utf8')
 .split("test('idle only the existing summon;")[0]
 .replace("const web=path.join(__dirname,'../web')", "const web=path.join("+JSON.stringify(candidate)+",'desktop/pet/web')");
const fixture=new Function('require','__dirname',fixtureSource+'\nreturn fixture;')(require,__dirname);
const f=fixture(),{$}=f, parent=$('task-briefs'), step=()=>{for(let i=0;i<100;i++){f.step(300);assert(parent.children.length<=3)}};
const text=el=>[el.textContent,...(el.children||[]).map(text)].join(' ');
const id=s=>s.dshTask?.taskId;
const terminal=s=>s.dshTextTurn?.status==='reply'&&s.dshNaturalTurn?.resultKind!==undefined;
const projected=f.window.XukongTaskBriefing.create();
let seq=0;
for(const s of snapshots)assert(projected.ingest(s,{scope:'synthetic-same-pet',sequence:++seq},seq*10));
const cards=projected.view(4000),roots=new Set(cards.records.map(x=>x.taskId));
const last=snapshots.at(-1);
assert.equal(last.dshTask.revision,mode==='complete'?2:1);
assert.equal(roots.size,mode==='complete'?2:3);
assert(cards.records.some(x=>x.current&&x.taskId===id(last)));
assert(cards.records.some(x=>!x.current&&x.taskId!==id(last)));
let earlier,savedOld;
if(mode==='complete'){
  earlier=snapshots.find(s=>terminal(s));
  f.observe(earlier);step();
  savedOld=parent.children.find(x=>x.dataset.fixed==='true'&&text(x).includes('文字答复已返回'));
  assert(savedOld,'previous complete fixed card must exist');
} else {
  const active=snapshots[0],stopped=snapshots[1];
  assert(active.dshTask&&!stopped.dshTask);
  f.observe(active);step();
  f.click('stop');const command=f.commands[0];
  assert.equal(command.detail.kind,'dsh_stop');assert.equal(command.detail.taskId,id(active));
  f.observe(stopped);command.hostAck('accepted');step();
  savedOld=parent.children.find(x=>x.dataset.fixed==='true'&&text(x).includes('已撤销'));
  assert(savedOld,'old Stop receipt must remain a fixed observation');
  earlier=active;
}
for(const s of snapshots.filter((s,i)=>mode==='complete'?id(s)!==id(earlier):i>1)){
  f.observe(s);step();
  assert(parent.children.includes(savedOld),'old fixed is not automatically removed by next root');
}
const priorPosts=f.commands.length;
savedOld.children[0].onclick({isTrusted:true});
assert.equal($('panel').dataset.petView,'tasks');
assert.equal($('task-history-detail').hidden,false);
assert(!String($('task-history-detail').textContent).includes('synthetic-qa-'+(mode==='complete'?'B2':'C')));
const distinct=[...new Set(last.dshTaskHistory.records.map(r=>r.taskId))];
assert.equal(distinct.length,mode==='complete'?2:3);
assert($('observed-task-list').children.length>=distinct.length);
f.click('close-panel');
assert.equal(f.commands.length,priorPosts);
// Explicit X only when needed; previous fixed was retained until this step.
savedOld.children[1].onclick({isTrusted:true});
assert(!parent.children.includes(savedOld));
assert.equal(f.commands.length,priorPosts);
step();
const current=parent.children.find(x=>x.dataset.fixed==='true'&&text(x).includes('已取得公开来源')&&
  text(x).includes(mode==='complete'?'红树林':'候鸟'));
if(!current)throw Error('current fixed source reply not yet visible after explicit X; queue remains evidence');
current.children[0].onclick({isTrusted:true});
assert.equal($('panel').dataset.detailOwner,'current');
assert($('detail').textContent.includes('synthetic-qa-'+(mode==='complete'?'B2':'C')));
f.click('close-panel');current.children[1].onclick({isTrusted:true});
assert.equal(f.commands.length,priorPosts);
console.log(JSON.stringify({mode,distinctObservedRoots:roots.size,actualHostHistoryRoots:distinct.length,
 priorFixedPreserved:true,manualXNoCommand:true,currentDetailOnly:true,oldDetailsNotNew:true,maxAtMost3:true,actualNativeWindow:0}));
