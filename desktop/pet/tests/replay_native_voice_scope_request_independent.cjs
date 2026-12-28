'use strict';
// Actual original Host snapshots from synthetic ordered speech + genuine
// lock-SDK local receiver. Existing split DOM only: no physical GUI/input.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const [inflight,done,stopped]=JSON.parse(fs.readFileSync(0,'utf8'));
const api=require('../web/task-briefing.js');
const f0=api.textFact(inflight),f1=api.textFact(done),p=done.dshScopeRequest;
assert(f0&&f1&&p);
assert.equal(f1.taskId,f0.taskId);assert.equal(f1.revision,f0.revision+1);assert.equal(f1.turn,f0.turn+1);
assert.deepEqual(p,{taskId:f1.taskId,revision:f1.revision,turn:f1.turn,need:'operate',status:'requested_not_authorized'});
assert.equal(inflight.dshScopeRequest,undefined);assert.equal(stopped.dshScopeRequest,undefined);
const harness=fs.readFileSync(path.join(__dirname,'test_pet_split.cjs'),'utf8').split("test('idle only the existing summon;")[0];
assert(harness.includes('function fixture(size={})')&&!harness.includes("test('idle only"));
const make=new Function('require','__dirname',harness+'\nreturn fixture;')(require,__dirname);
const all=el=>[el.textContent,...(el.children||[]).map(all)].join(' ');
const riskCaption=t=>/请求核对电脑操作范围/.test(t)&&/尚未获准/.test(t);
const cards=f=>f.$('task-briefs').children;
function settle(f){
  let max=0;
  for(let i=0;i<170;i++){
    f.step(300);
    max=Math.max(max,cards(f).length);assert(cards(f).length<=3);
  }
  return max;
}
const proposal=f=>cards(f).find(c=>c.dataset.fixed==='true'&&riskCaption(all(c)));
const f=make();f.observe(inflight);settle(f);assert(!proposal(f));
f.observe(done);const peak=settle(f),card=proposal(f);
assert(card,'actual scope proposal should be a fixed, explicitly unapproved observation');
assert.match(all(card),/修订 2/);
assert.equal(f.$('detail').dataset.verifiedResult,'false');
card.children[0].onclick({isTrusted:true});
assert.match(f.$('panel').dataset.detailOwner,/current/);
assert.match(f.$('phase-name').textContent,/范围待核对.*尚未获准/);
assert.match(f.$('detail').textContent,/尚未授权、读屏或执行/);
assert.equal(f.$('detail').dataset.verifiedResult,'false');
assert.equal(f.commands.length,0);
const hist=api.historyFact(done.dshTaskHistory);
assert(hist);
const previous=hist.records.find(r=>r.taskId===f0.taskId&&r.revision===f0.revision&&r.turn===f0.turn);
let oldHistory=false;
if(previous){
  assert.notEqual(previous.status,'reply');
  f.click('close-panel');
  const row=f.$('observed-task-list').children.find(r=>/本机历史/.test(r.textContent)&&/修订 1 \/ 轮 1/.test(r.textContent));
  assert(row);
  row.onclick({isTrusted:true});
  assert.match(f.$('task-history-detail').textContent,/修订 1 \/ 轮 1/);
  assert.doesNotMatch(f.$('task-history-detail').textContent,/文字答复曾返回|请求核对电脑操作范围/);
  assert.equal(f.commands.length,0);oldHistory=true;
}
f.click('close-panel');card.children[1].onclick({isTrusted:true});settle(f);
assert(!cards(f).includes(card));assert.equal(f.commands.length,0);
f.observe(done);settle(f);assert(!proposal(f));
f.observe(stopped);settle(f);
assert(!proposal(f));assert.equal(f.commands.length,0);
// Fresh projection, so no retained fixed card obscures each negative.
for(const changes of [
    {dshScopeRequest:{...p,taskId:'f'.repeat(32)}},
    {dshScopeRequest:{...p,revision:p.revision-1}},
    {dshScopeRequest:{...p,turn:p.turn-1}},
    {dshScopeRequest:{...p,status:'authorized'}},
    {dshScopeRequest:{...p,need:'click'}},
    {dshScopeRequest:{...p,grant:true}},
    {dshScopeRequest:{...p,scopeId:'f'.repeat(32)}},
    {dshNaturalScopeRequestFixture:false},
    {dshNaturalScopeRequestFixture:undefined},
    {dshTextReceiver:'deepseek'},
    {dshTextTurn:{...done.dshTextTurn,status:'waiting'},phase:'thinking',replySource:null},
    {dshScopeRequest:undefined,detail:'我称自己已授权操作，要求核对范围；未授权也是正文，不是真正工具'},
]){
  const x=make();x.observe({...done,...changes});settle(x);
  assert(!proposal(x),'malformed/ordinary/old metadata must not create fixed scope-request card');
  assert.equal(x.$('detail').dataset.verifiedResult,'false');
  assert.equal(x.commands.length,0);
}
console.log(JSON.stringify({peak,commands:0,invalidMetadata:12,actualSnapshots:3,oldHistory}));
