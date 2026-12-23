'use strict';
const test=require('node:test'), assert=require('node:assert/strict'), fs=require('node:fs'), vm=require('node:vm');
const script=fs.readFileSync(require('node:path').join(__dirname,'../web/task-review.js'),'utf8');
// Drive the shipped private-page interactions, not a duplicate result presenter.
function owner(mode='input'){
  let now=1, tick=0, onRead;
  const timers=new Map(), els=new Map(), posts=[];
  const el=id=>{if(!els.has(id))els.set(id,{hidden:false});return els.get(id)};
  el('panel').dataset={petView:'detail',detailOwner:'current'};el('appearance-settings').hidden=true;
  const doc={getElementById:el,hasFocus:()=>true,hidden:false},win={};
  vm.runInNewContext(script,{window:win,document:doc,performance:{now:()=>now},
    setTimeout:(fn,ms)=>{timers.set(++tick,{fn,ms});return tick},clearTimeout:i=>timers.delete(i)});
  const api=win.XukongTaskReview,id={taskId:'a'.repeat(32),revision:1}, offerId='b'.repeat(32), scopeId='c'.repeat(32);
  const row={...id,scopeId,mode,remainingMs:5000,phase:'offered',uncertainInput:false,
             goal:'do-not-project',originalGoal:'do-not-project',target:'private-target'};
  function cmd(k,p,ack){
    posts.push(k);
    if(k==='dsh_preview_prepare')ack('accepted',{...id,offerId,goal:'do-not-project',originalGoal:'old'});
    if(k==='dsh_preview_start'||k==='dsh_scope_grant')ack('accepted');
    if(k==='dsh_scope_prepare')ack('accepted',row);
    if(k==='dsh_scope_read')onRead=ack;
    return true;
  }
  function draw(status,identity=id){
    api.drawDshPreview(identity,{...identity,status,scopeAvailable:true,scopeModes:['local','send','input']},cmd);
  }
  function click(name){const b=el(name);assert(!b.hidden&&!b.disabled,name);
    b.onpointerdown({isTrusted:true,button:0});b.onclick({isTrusted:true})}
  draw('ready');click('dsh-preview-prepare');draw('offered');click('dsh-preview-start');draw('awaiting_permissions');
  click('dsh-scope-'+mode);click('dsh-scope-grant');draw('scoped');
  const entry=[...timers].find(([,t])=>t.ms===0);timers.delete(entry[0]);entry[1].fn();
  assert.equal(typeof onRead,'function');
  return {el,doc,api,id,posts,draw,finish:(phase,outcome,additional={})=>onRead('accepted',{...row,phase,outcome,...additional}),
          brief:()=>api.scopeBrief(id),expire:()=>{now+=5100}};
}
for(const [mode,phase,outcome,extra,pattern] of [
  ['input','finished','user_verified',{},/用户已另行核实/],
  ['send','finished','user_verified',{},/尚未核实/],
  ['input','finished','user_verified',{uncertainInput:true},/可能已执行.*不要重试/],
  ['input','finished','input_outcome_unknown',{},/可能已执行.*不要重试/],
  ['input','finished','pending_previous_input',{},/先前输入.*不要重试/],
  ['input','finished','readback_target_changed',{},/已提交输入.*未能核实.*不要重试/],
  ['send','finished','readback_target_changed',{},/回执与本次输入限制不一致，无法核实/],
  ['input','finished','stopped',{},/中止.*未核实/],
  ['input','finished','needs_user',{},/需要澄清/],
  ['input','unavailable',null,{},/不可用.*未核实/],
  ['input','finished','not-a-product-outcome',{},/尚未核实/],
  ['local','local_viewed',null,{},/本机取得一张画面，未外发、未输入/]
])test('private scope brief: '+[mode,phase,outcome,extra.uncertainInput].join('/'),()=>{
  const v=owner(mode);assert.equal(v.brief(),'');v.finish(phase,outcome,extra);
  assert.match(v.brief(),pattern);assert.doesNotMatch(v.brief(),/do-not-project|private-target|[abc]{32}/);
  assert.equal(v.api.scopeBrief({...v.id,revision:2}), '');
  const n=v.posts.length;v.doc.hidden=true;assert.equal(v.brief(),'');v.doc.hidden=false;
  v.expire();assert.equal(v.brief(),'');assert.equal(v.posts.length,n);
});
test('disconnected view cannot offer forbidden modes, approval, or another input',()=>{
  const v=owner();v.finish('disconnected',null);
  assert.match(v.brief(),/失联.*许可已停/);
  for(const k of ['local','send','input','grant','accept','decline'])assert(v.el('dsh-scope-'+k).hidden,k);
  assert.equal(v.el('dsh-preview-cancel').hidden,false);
});
test('late private read cannot restore a withdrawn or changed view',()=>{
  for(const leave of [v=>v.api.leaveDshPreview(), v=>v.draw('ready',{...v.id,revision:2})]){
    const v=owner();leave(v);const n=v.posts.length;
    v.finish('finished','user_verified');assert.equal(v.brief(),'');assert.equal(v.posts.length,n);
  }
});

test('private late scope read cannot answer while another panel hides the genuine review',()=>{
  for(const hide of [v=>{v.el('panel').dataset.petView='settings';v.el('appearance-settings').hidden=false},
                     v=>{v.el('panel').dataset.petView='tasks'},
                     v=>{v.el('panel').dataset.detailOwner='stale'}]){
    const v=owner();hide(v);const count=v.posts.length;
    v.finish('finished','user_verified',{presenceId:'f'.repeat(32)});
    assert.equal(v.brief(),'');
    assert.equal(v.posts.length,count);
  }
});
