'use strict';
// Consumes actual snapshots from the real locked SDK + original Host test,
// not a hand-built tree. Only the existing original pet DOM test harness
// substitutes native rendering and trusted click events. No external IO.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const api=require('../web/task-briefing.js');
const snapshots=JSON.parse(fs.readFileSync(0,'utf8'));
assert.equal(snapshots.length,2);
const [direct,team]=snapshots;
const a=api.teamFact(direct),b=api.teamFact(team);
assert(a&&b);assert.equal(a.source,'dsh_voice_team_fixture');assert.equal(b.source,a.source);
assert.equal(a.taskId,b.taskId);assert.equal(b.revision,a.revision+1);assert(b.turn>a.turn);
assert.deepEqual([a.children.length,a.teamTasks.length,b.children.length,b.teamTasks.length],[0,0,1,1]);
const hist=api.historyFact(team.dshTaskHistory);
assert(hist);assert.deepEqual(hist.records.map(r=>r.team.source),['dsh_voice_team_fixture','dsh_voice_team_fixture','dsh_local_fixture']);
assert.equal(hist.records[1].taskId,a.taskId);assert.equal(hist.records[1].turn,a.turn);
assert.equal(hist.records[0].taskId,b.taskId);assert.equal(hist.records[0].turn,b.turn);
const harness=fs.readFileSync(path.join(__dirname,'test_pet_split.cjs'),'utf8').split("test('idle only the existing summon;")[0];
assert(harness.includes('function fixture(size={})')&&!harness.includes("test('idle only"));
const f=new Function('require','__dirname',harness+'\nreturn fixture;')(require,__dirname)(),{$}=f;
const text=el=>[el.textContent,...(el.children||[]).map(text)].join(' ');
let peak=0;
function settle(n=150){
  for(let i=0;i<n;i++){f.step(300);const count=$('task-briefs').children.length;peak=Math.max(peak,count);assert(count<=3);}
}
const fixed=pattern=>$('task-briefs').children.find(el=>el.dataset.fixed==='true'&&pattern.test(text(el)));
f.observe(direct);settle();
const old=fixed(/文字答复.*修订 1/);assert(old);
assert.doesNotMatch(text(old),/团队协作|汇总|子智能体 [12]|子任务 [12]/);
const posts=f.commands.length;
old.children[0].onclick({isTrusted:true});
assert.equal($('panel').dataset.detailOwner,'current');
assert.match($('detail').textContent,/本机虚构直接答复/);
assert.equal($('team-detail').hidden,true);
f.click('close-panel');
f.observe(team);settle();
assert($('task-briefs').children.includes(old));assert.equal($('task-briefs').children.length,3);
assert.equal($('observed-task-list').children.length,3);
old.children[0].onclick({isTrusted:true});
assert.equal($('panel').dataset.petView,'tasks');assert.equal($('task-history-detail').hidden,false);
assert.match($('task-history-detail').textContent,/文字答复曾返回/);
assert.match($('task-history-detail').textContent,/修订 1 \/ 轮 1/);
assert.doesNotMatch($('task-history-detail').textContent,/GATEWAY_ROOT_REVIEW_COMPLETE|团队文字汇总曾返回/);
f.click('close-panel');
old.children[1].onclick({isTrusted:true});settle();
assert(!$('task-briefs').children.includes(old));
const current=fixed(/子任务已登记完成.*修订 2/),root=fixed(/已汇总.*修订 2/);
assert(current&&root);
current.children[0].onclick({isTrusted:true});
assert.equal($('panel').dataset.detailOwner,'current');
assert.match($('detail').textContent,/GATEWAY_ROOT_REVIEW_COMPLETE/);
assert.equal($('team-detail').hidden,false);
assert.match($('team-root-state').textContent,/本机虚构/);
assert.doesNotMatch($('team-root-state').textContent,/DeepSeek/);
assert.match($('team-event-scope').textContent,/所见修订 3/);
assert.match(text($('team-task-list')),/子智能体 1/);
f.click('close-panel');current.children[1].onclick({isTrusted:true});
assert(!$('task-briefs').children.includes(current));assert($('task-briefs').children.includes(root));
assert.equal($('observed-task-list').children.length,3);
assert.equal(f.commands.length,posts);
console.log(JSON.stringify({actualSnapshotReplay:true,visiblePeak:peak,historyRows:hist.records.length,domCommands:f.commands.length-posts}));
