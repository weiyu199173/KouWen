import test from 'node:test'
import assert from 'node:assert/strict'
import { createTeamAdmission, TEAM_TOOLS } from './team-admission.mjs'
const root='session-'+'a'.repeat(32),child='session-'+'b'.repeat(32),foreign='session-'+'c'.repeat(32)
const owner={taskId:'a'.repeat(32),revision:2,turn:3}
const permit=(extra={})=>({source:'dsh_local_fixture',receiver:'loopback',consent:'fictional',grantId:'aaaa0000-0000-0000-0000-000000000000',
  owner,rootSessionId:root,maxStreams:3,maxSessions:3,maxSpawnAttempts:2,maxTaskCreates:2,
  maxToolCalls:5,durationMs:1000,maxBytesPerStream:4096,...extra})
const request=(id=root,extra={})=>({provider:'deepseek-official',model:'deepseek-flash',maxTokens:512,
  reasoningEffort:'off',tools:TEAM_TOOLS.map(name=>({name})),messages:[{role:'user',content:[{type:'text',text:'fictional'}]}],
  signal:new AbortController().signal,sessionId:id,...extra})
const lifecycle=(id,extra={})=>({id,runId:'run-'+id,provider:'spawn',parentSessionId:root,local:true,...extra})
const tool=(name,id=root,extra={})=>({name,agent:{session:{id}},signal:new AbortController().signal,...extra})

test('default false: only exact trusted local fixture grant, no real-provider or editable unbounded config',()=>{
  for(const patch of [{source:'deepseek'},{source:'production'},{maxStreams:21},{maxSpawnAttempts:4},{maxSessions:4},
    {durationMs:0},{rootSessionId:'wrong'},{owner:{...owner,turn:0}},{grantId:'invalid'},{extra:true}])
    assert.throws(()=>createTeamAdmission(permit(patch),{clock:()=>0}))
})
test('formal source accepts only the specific official receiver with one exact-goal-and-cost consent and total spawn limit',()=>{
  const approved=permit({source:'deepseek_team',receiver:'https://api.deepseek.com/anthropic',consent:'exact-local-goal-and-cost'})
  const gate=createTeamAdmission(approved,{clock:()=>0})
  assert.equal(gate.snapshot().source,'deepseek_team')
  for(const bad of [{receiver:'loopback'},{receiver:'https://other'},{consent:'fictional'},{maxSpawnAttempts:3}])
    assert.throws(()=>createTeamAdmission({...approved,...bad},{clock:()=>0}))
})
test('root + exact officially created child share one stream allowance; no refund or renewal',()=>{
  const gate=createTeamAdmission(permit(),{clock:()=>0})
  assert.equal(gate.admitStream(request(foreign)),false)
  assert.equal(gate.admitStream(request()),true)
  assert.equal(gate.admitStream(request(child)),false)
  assert.equal(gate.registerChild(lifecycle(child)),true)
  assert.equal(gate.admitStream(request(child)),true)
  assert.equal(gate.admitStream(request()),true)
  assert.equal(gate.admitStream(request(child)),false)
  assert.equal(gate.snapshot().streams,3)
  assert.equal(gate.snapshot().deniedStreams,3)
  assert.equal(gate.snapshot().modelSessions,2)
})
test('foreign/mismatched child cannot mint model authority; terminal child cannot re-enter',()=>{
  const gate=createTeamAdmission(permit(),{clock:()=>0})
  assert.equal(gate.registerChild(lifecycle(child)),true)
  assert.equal(gate.admitStream(request(child)),true)
  assert.equal(gate.settleChild(lifecycle(child)),true)
  assert.equal(gate.admitStream(request(child)),false)
  assert.equal(gate.registerChild(lifecycle(foreign,{parentSessionId:child})),false)
  assert.equal(gate.admitStream(request()),false)
  assert.equal(gate.snapshot().closed,true)
})
test('wrong route/model, media, unknown tools/history, excessive request envelope or reasoning rejected',()=>{
  const gate=createTeamAdmission(permit(),{clock:()=>0})
  for(const patch of [{provider:'foreign'},{model:'other'},{maxTokens:1024},{reasoningEffort:'high'},
    {purpose:'aux'},{system:'secondary'},{tools:[{name:'bash'}]},{toolHistory:{tools:[{name:'fs'}],updates:[]}},
    {messages:[{content:[{type:'image'}]}]},{messages:[{content:[{type:'file'}]}]},
    {messages:[{content:[{type:'reasoning',text:'private'}]}]},
    {messages:[{content:[{type:'tool-call',name:'unknown',arguments:'{}'}]}]},
    {messages:[{content:[{type:'text',text:'x'.repeat(4500)}]}]}])
    assert.equal(gate.admitStream(request(root,patch)),false)
  assert.equal(gate.snapshot().streams,0)
})
test('tool permit never authorizes system tools; only root can spawn/create and total attempts do not reset',()=>{
  const gate=createTeamAdmission(permit(),{clock:()=>0})
  assert.equal(gate.admitTool(tool('subagent')),false)
  assert.equal(gate.admitStream(request()),true)
  assert.equal(gate.registerChild(lifecycle(child)),true)
  assert.equal(gate.admitStream(request(child)),true)
  assert.equal(gate.admitTool(tool('bash')),false)
  assert.equal(gate.admitTool(tool('subagent',child)),false)
  assert.equal(gate.admitTool(tool('team_task_create',child)),false)
  assert.equal(gate.admitTool(tool('team_task_update',child)),true)
  assert.equal(gate.admitTool(tool('subagent')),true)
  assert.equal(gate.admitTool(tool('subagent')),true)
  assert.equal(gate.admitTool(tool('subagent')),false)
  assert.equal(gate.admitTool(tool('team_task_create')),true)
  assert.equal(gate.admitTool(tool('team_task_create')),true)
  assert.equal(gate.admitTool(tool('team_task_create')),false)
  assert.equal(gate.admitTool(tool('team_task_list')),false)
  assert.equal(gate.snapshot().toolCalls,5)
})
test('expiry, owner cancellation, backwards clock and explicit closure deny without replenishment',()=>{
  let now=0
  const gate=createTeamAdmission(permit(),{clock:()=>now})
  const signal=new AbortController()
  assert.equal(gate.admitStream(request(root,{signal:signal.signal})),true)
  signal.abort()
  assert.equal(gate.admitStream(request(root,{signal:signal.signal})),false)
  now=1000
  assert.equal(gate.admitStream(request()),false)
  now=999
  assert.equal(gate.admitStream(request()),false)
  gate.close();assert.equal(gate.admitStream(request()),false)
  assert.equal(gate.snapshot().streams,1)
})
