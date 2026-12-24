'use strict';
// Original public Host label helper + actual shipped original DOM fixture.
// Fictional paths/URLs only. No native window, real API, or model.
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),{spawnSync}=require('node:child_process');
const root=path.resolve(process.env.XUKONG_NATURAL_SOURCE || path.join(__dirname,'../../..'));
const tests=path.join(root,'desktop/pet/tests');
const original=fs.readFileSync(path.join(tests,'test_pet_split.cjs'),'utf8');
const helpers=new Function('require','__dirname',original+
  '\nreturn {fixture,naturalScopeFixture,nativeTask,directDetail,bubbleText};')(
    name=>name==='node:test'?()=>{}:require(name),tests);
function hostLabel(goal){
  const r=spawnSync('python3',['-B','-c',
    'from desktop.assistant.natural_dsh import local_task_label\nimport sys,json\nprint(json.dumps(local_task_label(sys.stdin.read()),ensure_ascii=True))'],
    {cwd:root,input:goal,encoding:'utf8',env:{...process.env,PYTHONDONTWRITEBYTECODE:'1'},timeout:5000});
  assert.equal(r.status,0,'locked actual Python label helper must run');
  return JSON.parse(r.stdout);
}
function show(goal,answer){
  const {fixture,naturalScopeFixture,nativeTask,directDetail,bubbleText}=helpers;
  const f=fixture(),s=naturalScopeFixture(['accepted','reply'],'text',nativeTask,1,true,directDetail(answer));
  const label=s.dshNaturalTurn.summary=hostLabel(goal);
  f.observe(s);
  const cards=f.$('task-briefs').children;
  assert.equal(cards.length,1,'real format accepted natural fixed observation remains');
  assert.equal(cards[0].dataset.fixed,'true');
  assert.equal(f.commands.length,0,'projection never issues a command');
  return {label,visible:bubbleText(cards[0])};
}
test('natural goal local paths, including a path sliced before its full stem, never become floating private text',()=>{
  const goals=[
    '整理 /Users/虚构/记录',
    '请帮我查看给定文件的相关记录及内容/Users/虚构/记录'
  ];
  const rows=goals.map(goal=>show(goal,'这是原文字建议。'));
  assert.deepEqual(rows.map(v=>({hostLabelEmpty:v.label==='',leaked:/\/Users\/|\/Us…/.test(v.visible)})),
    goals.map(()=>({hostLabelEmpty:true,leaked:false})),
    'a private-looking full natural goal must be rejected before the Host truncates, and not appear in bubble');
  for(const row of rows)assert.match(row.visible,/文字答复已返回/);
});
test('natural direct result cannot expose a non-HTTP absolute URL; original terminal status still visible',()=>{
  const row=show('整理公开资料','请参考 ftp://example.org/pub');
  assert.doesNotMatch(row.visible,/ftp:\/\/|example\.org/);
  assert.match(row.visible,/文字答复已返回/);
});
