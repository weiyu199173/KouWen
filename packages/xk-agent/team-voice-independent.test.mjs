/* Independent pure contract for the opt-in, fake-only natural voice Team
 * producer/admission. Synthetic notifications, no SDK dispatch, actual
 * models, audio, GUI, network or hardware. Do not run this as a product path.
 * This deliberately requires the new source; the pre-recovery baseline is
 * expected to reject it. No skip or mock replacement of production gates. */
import test from 'node:test'
import assert from 'node:assert/strict'
import { createTreeProjection, toBriefingView } from './team-projection.mjs'
import { createTeamAdmission, TEAM_TOOLS } from './team-admission.mjs'

const source='dsh_voice_team_fixture'
const root='session-'+'a'.repeat(32), child='session-'+'b'.repeat(32)
const other='session-'+'c'.repeat(32)
const owner={taskId:'d'.repeat(32),revision:2,turn:3}
const old={...owner,revision:1,turn:2}
const reply={message:{content:[{type:'text',text:'fictional public answer'}]},interrupted:false}
const done={reason:{kind:'completed'}}
function lane(mode=source,{step=true}={}){
  const p=createTreeProjection({rootSessionId:root,owner,source:mode})
  assert.equal(p.bindReceipt('exact-local-receipt'),true)
  const seq=new Map()
  const ev=(id,type,data={})=>{
    const n=(seq.get(id)??0)+1;seq.set(id,n)
    return p.accept({method:'session.event',params:{sessionId:id,event:{seq:n,type,data}}})
  }
  const r=(type,data={})=>ev(root,type,data)
  const start=(id=child)=>p.accept({method:'subagent.started',params:{parentSessionId:root,childSessionId:id}})
  const settle=(id=child,status='ok')=>p.accept({method:'subagent.finished',
    params:{parentSessionId:root,childSessionId:id,agentId:id,provider:'spawn',status}})
  const task=(revision,status,ownerId, id='task-1')=>r('team/task',{version:2,teamId:root,
    task:{id,revision,status,blockedBy:[],...(ownerId?{ownerId}:{})}})
  assert.equal(r('agent/inbox/spliced',{inserted:[{id:'stale-receipt'}]}),false)
  assert.equal(r('agent/inbox/spliced',{inserted:[{id:'exact-local-receipt'}]}),true)
  if(step)assert.equal(r('step/start'),true)
  const proof={owner,rootSessionId:root,treeWait:true,rootReply:true}
  return {p,r,ev,start,settle,task,proof,finish:(patch={})=>p.finish({...proof,...patch})}
}
const stages=p=>p.snapshot().events.map(x=>x.stage)
function collaborative(x,id=child,taskId='task-1'){
  assert.ok(x.task(1,'pending',undefined,taskId))
  assert.ok(x.start(id));assert.ok(x.ev(id,'step/start'))
  assert.ok(x.task(2,'in_progress',id,taskId))
  assert.ok(x.task(3,'completed',id,taskId));assert.ok(x.settle(id))
}
const publicEnd=x=>{assert.ok(x.r('assistant/message',reply));assert.ok(x.r('turn/end',done))}
test('new direct 0/0 is genuine public root answer, never fictional child work or review',()=>{
  const x=lane()
  assert.deepEqual(stages(x.p),['root_received','root_step'])
  assert.equal(x.finish(),false)
  publicEnd(x)
  assert.equal(x.finish({treeWait:false}),false)
  assert.equal(x.finish({owner:old}),false)
  assert.equal(x.finish(),true)
  const s=x.p.snapshot()
  assert.equal(s.status,'fixture-complete')
  assert.deepEqual(s.children,[]);assert.deepEqual(s.teamTasks,[])
  assert.deepEqual(stages(x.p),['root_received','root_step','root_complete'])
  const view=toBriefingView(s,owner,source)
  assert.ok(view);assert.equal(view.taskRow.children,0);assert.equal(view.taskRow.teamTasks,0)
  assert.equal(view.facts.at(-1).fixed,true)
  assert.doesNotMatch(view.facts.at(-1).title,/汇总|子智能体|团队协作/)
  assert.equal(toBriefingView(s,old,source),null)
  assert.equal(toBriefingView(s,owner),null)
  assert.equal(x.start(),false)
})
test('direct needs actual step and uninterrupted pure public text, later completed turn and tree wait',()=>{
  const skipped=lane(source,{step:false});skipped.r('assistant/message',reply);skipped.r('turn/end',done);assert.equal(skipped.finish(),false)
  for(const payload of [
    {message:{content:[{type:'tool-call',name:'subagent',arguments:'{}'}]},interrupted:false},
    {message:{content:[...reply.message.content,{type:'tool-call',name:'subagent',arguments:'{}'}]},interrupted:false},
    {message:{content:[{type:'text',text:' '}]},interrupted:false},
    {...reply,interrupted:true}
  ]){
    const x=lane();x.r('assistant/message',payload);x.r('turn/end',done)
    assert.equal(x.finish(),false)
    assert(!stages(x.p).includes('root_complete'))
  }
  const noEnd=lane();noEnd.r('assistant/message',reply);assert.equal(noEnd.finish(),false)
  const wrongEnd=lane();wrongEnd.r('assistant/message',reply);wrongEnd.r('turn/end',{reason:{kind:'error'}})
  assert.equal(wrongEnd.finish(),false)
})
test('new 1/1 earns actual child/ledger transitions and parent review only after final public text',()=>{
  const x=lane();collaborative(x)
  assert.ok(x.r('step/start'))
  assert(!stages(x.p).includes('root_review'))
  publicEnd(x);assert.ok(x.finish())
  const s=x.p.snapshot(),view=toBriefingView(s,owner,source)
  assert.ok(view);assert.equal(s.status,'fixture-complete')
  assert.deepEqual(stages(x.p),['root_received','root_step','task_pending','child_created','child_working',
    'task_working','task_completed','child_settled','root_review','root_complete'])
  assert.equal(s.children[0].state,'settled')
  assert.equal(s.teamTasks[0].status,'completed');assert.equal(s.teamTasks[0].teamTaskRevision,3)
  assert.equal(s.teamTasks[0].ownerId,s.children[0].id)
  assert(!JSON.stringify(view).includes('fictional public answer'))
  assert(!JSON.stringify(view).includes(root))
  assert(!JSON.stringify(view).includes(child))
  const forged=structuredClone(s)
  forged.events=forged.events.filter(e=>e.stage!=='task_completed').map((e,i)=>({...e,sequence:i+1}))
  assert.equal(toBriefingView(forged,owner,source),null)
})
test('review cannot be followed by hidden work or a newer unreviewed end',()=>{
  for(const more of [
    x=>x.r('step/start'),
    x=>x.start(other),
    x=>x.task(4,'in_progress',child)
  ]){
    const x=lane();collaborative(x);x.r('assistant/message',reply)
    assert(stages(x.p).includes('root_review'))
    more(x);x.r('turn/end',done)
    assert.equal(x.finish(),false)
  }
})
test('new source never turns excessive child/task or incomplete/invalid lifecycles into success',()=>{
  const extraChild=lane();collaborative(extraChild)
  assert.equal(extraChild.start(other),false);publicEnd(extraChild);assert.equal(extraChild.finish(),false)
  const extraTask=lane();collaborative(extraTask)
  assert.equal(extraTask.task(1,'pending',undefined,'task-2'),false);publicEnd(extraTask);assert.equal(extraTask.finish(),false)
  for(const kind of ['skip-claim','lead-owner','no-working','child-failed','pending']){
    const x=lane();x.task(1,'pending');x.start()
    if(kind!=='no-working')x.ev(child,'step/start')
    if(kind!=='skip-claim'&&kind!=='pending')x.task(2,'in_progress',kind==='lead-owner'?root:child)
    if(kind!=='pending')x.task(kind==='skip-claim'?2:3,'completed',kind==='lead-owner'?root:child)
    x.settle(child,kind==='child-failed'?'error':'ok');publicEnd(x)
    assert.equal(x.finish(),false,kind)
  }
})
test('legacy local 2/2 completion remains strict, terminal source must not be inferred',()=>{
  const one=lane('dsh_local_fixture');collaborative(one);publicEnd(one);assert.equal(one.finish(),false)
  const two=lane('dsh_local_fixture');collaborative(two);collaborative(two,other,'task-2')
  publicEnd(two);assert.equal(two.finish(),true)
  const s=two.p.snapshot()
  assert.ok(toBriefingView(s,owner))
  assert.equal(toBriefingView(s,owner,source),null)
  assert.equal(toBriefingView({...s,source},owner,source),null)
})
test('unrelated/unknown events cannot mint authority; after exact withdrawal no late facts',()=>{
  const x=lane()
  assert.equal(x.ev(other,'assistant/message',reply),false)
  assert.equal(x.r('unrecognized/notice',{arbitrary:true}),false)
  assert.equal(x.finish(),false)
  assert.equal(x.p.withdraw(old),false)
  assert.equal(x.p.withdraw(owner),true)
  const s=x.p.snapshot()
  assert.equal(x.start(),false);assert.equal(x.r('assistant/message',reply),false)
  assert.equal(x.r('turn/end',done),false);assert.equal(x.finish(),false)
  assert.deepEqual(x.p.snapshot(),s)
  assert.equal(s.status,'withdrawn-locally')
})

const grant=(patch={})=>({source,receiver:'loopback',consent:'fictional',
  grantId:'aaaa0000-0000-0000-0000-000000000000',owner,rootSessionId:root,
  maxStreams:10,maxSessions:2,maxSpawnAttempts:1,maxTaskCreates:1,maxToolCalls:32,
  durationMs:10000,maxBytesPerStream:4096,...patch})
const gate=patch=>createTeamAdmission(grant(patch),{clock:()=>0})
const req=(id=root,patch={})=>({provider:'deepseek-official',model:'deepseek-flash',maxTokens:512,
  reasoningEffort:'off',tools:TEAM_TOOLS.map(name=>({name})),messages:[{role:'user',content:[{type:'text',text:'fictional'}]}],
  signal:new AbortController().signal,sessionId:id,...patch})
const life=id=>({id,runId:'run-'+id,parentSessionId:root,provider:'spawn',local:true})
const tool=(name,id=root)=>({name,agent:{session:{id}},signal:new AbortController().signal})
test('new grant is explicit fake-only 1 child/task; legacy and real grant contracts do not inherit it',()=>{
  assert.equal(gate().snapshot().source,source)
  for(const patch of [{receiver:'https://api.deepseek.com/anthropic'},{consent:'exact-local-goal-and-cost'},
    {maxStreams:11},{maxSessions:3},{maxSpawnAttempts:2},{maxTaskCreates:2},{maxToolCalls:33},
    {source:'dsh_local_fixture'},{source:'deepseek_team'},{unknown:true}])assert.throws(()=>gate(patch))
})
test('root and actual registered child share 10 attempts in this round without replenishment',()=>{
  const g=gate()
  assert.equal(g.admitStream(req()),true)
  assert.equal(g.admitStream(req(child)),false)
  assert.ok(g.admitTool(tool('subagent')));assert.equal(g.admitTool(tool('subagent')),false)
  assert.ok(g.admitTool(tool('team_task_create')));assert.equal(g.admitTool(tool('team_task_create')),false)
  assert.ok(g.registerChild(life(child)));assert.ok(g.admitStream(req(child)))
  assert.equal(g.admitTool(tool('subagent',child)),false)
  assert.equal(g.admitTool(tool('team_task_create',child)),false)
  assert.equal(g.admitTool(tool('bash',child)),false)
  assert.ok(g.admitTool(tool('team_task_update',child)))
  assert.equal(g.admitStream(req(other)),false)
  for(let i=0;i<8;i++)assert.ok(g.admitStream(req(i%2?child:root)))
  assert.equal(g.admitStream(req(root)),false);assert.equal(g.admitStream(req(child)),false)
  assert.equal(g.snapshot().streams,10)
  assert.ok(g.settleChild(life(child)))
  assert.equal(g.admitStream(req(child)),false)
  g.close();assert.equal(g.admitStream(req(root)),false)
  assert.equal(g.snapshot().streams,10)
})
test('an unapproved second child or unexpected envelope fails closed',()=>{
  const g=gate()
  for(const patch of [{model:'other'},{maxTokens:1024},{reasoningEffort:'high'},
    {messages:[{content:[{type:'image'}]}]},{messages:[{content:[{type:'file'}]}]},
    {messages:[{content:[{type:'tool-call',name:'unknown',arguments:'{}'}]}]},
    {tools:[{name:'search'}]}])assert.equal(g.admitStream(req(root,patch)),false)
  assert.equal(g.snapshot().streams,0)
  assert.ok(g.registerChild(life(child)))
  assert.equal(g.registerChild(life(other)),false)
  assert.equal(g.admitStream(req(root)),false)
  assert.equal(g.snapshot().closed,true)
})

/* Additional direct contradictions actually reproduced against 24df2e1.
 * These are distinct new sequence numbers/lifecycles, not stale duplicates or
 * unrelated SDK notifications. All five originally reached false completion. */
for(const [description,prepare] of [
  ['an interrupted new root message after direct text',x=>{
    x.r('assistant/message',reply);x.r('assistant/message',{...reply,interrupted:true});x.r('turn/end',done)
  }],
  ['an interrupted new root message after child review',x=>{
    collaborative(x);x.r('assistant/message',reply);x.r('assistant/message',{...reply,interrupted:true});x.r('turn/end',done)
  }],
  ['an errored terminal followed by another completed terminal',x=>{
    x.r('assistant/message',reply);x.r('turn/end',{reason:{kind:'error'}});x.r('turn/end',done)
  }],
  ['a settled child starting new work before parent review',x=>{
    collaborative(x);x.ev(child,'step/start');publicEnd(x)
  }],
  ['new root public text and end after a completed terminal',x=>{
    publicEnd(x);x.r('assistant/message',reply);x.r('turn/end',done)
  }]
]){
  test('contradictory current lifecycle is not complete: '+description,()=>{
    const x=lane();prepare(x);assert.equal(x.finish(),false)
    assert(!stages(x.p).includes('root_complete'))
  })
}

test('an end event without a registered exact child and run cannot invent a settled child',()=>{
  const g=gate()
  assert.equal(g.settleChild({parentSessionId:root}),false)
  assert.equal(g.snapshot().childStarts,0);assert.equal(g.snapshot().childSettled,0)
  assert.equal(g.snapshot().closed,true)
})
