// Deterministic shape tests only. Actual official pinned runtime integration
// must additionally exercise its native tool, scoped event dispatch and two
// root turns; these tests do not claim to instantiate an official Agent.
import assert from 'node:assert/strict'
import test from 'node:test'
import {openOfficialTreeOwner,COORDINATION_GUIDANCE} from './official-tree-owner.mjs'
const mk=()=>{
  const events=new Map(),agents=new Map(),session={id:'root',seq:4},ac=new AbortController()
  let current=true,stopAllowed=true,checks=0,drains=0,wait=async()=>false,drain=async()=>{},section=null
  const root={id:'root',session,status:'idle',inbox:{hasPending:false},whenIdle:async()=>{},
    ctx:{on(kind,f){assert.ok(['subagent/start','subagent/end'].includes(kind));events.set(kind,f);return()=>events.delete(kind)},
      systemPrompt:{getSectionOrder(n){assert.equal(n,'DEPLOYMENT_PERSONA_PREFIX');return 0},section(v){section=v;return()=>{section=null}}}}}
  agents.set(root.id,root)
  const service={rootOf(a){return a.root??a},async waitForTreeWork(a){assert.equal(a,root);checks++;return wait()},
    async drainDescendants(roots){assert.deepEqual(roots,[root]);drains++;return drain()}}
  const ctx={get(n){assert.equal(n,'subagents');return service},agents:{get:id=>agents.get(id)}}
  const owner=openOfficialTreeOwner(ctx,root,{current:(a,s)=>current&&a===root&&s===session,signal:ac.signal,stopCurrent:(a,s)=>stopAllowed&&a===root&&s===session})
  assert.ok(owner)
  function start(id,runId,parentSessionId=root.id,local=true){
    const info={id,runId,parentSessionId,local,provider:'fixture'}
    if(local)agents.set(id,{id,root})
    events.get('subagent/start')?.(info);return info
  }
  function end(info,stopReason='completed'){agents.delete(info.id);events.get('subagent/end')?.({...info,stopReason})}
  const notice=(id,m,stopReason='completed')=>({id:m,source:{kind:'subagent-settled',form:'notice',senderSessionId:id,stopReason}})
  const relay=(id,m)=>({id:m,source:{kind:'agent-message',form:'relay',senderSessionId:id}})
  return {root,session,ac,agents,owner,events,start,end,notice,relay,section:()=>section,
    setWait:f=>wait=f,setDrain:f=>drain=f,setCurrent:v=>current=v,setStop:v=>stopAllowed=v,checks:()=>checks,drains:()=>drains}
}
test('only same-root actual start and direct matching settled event admit one notice',async()=>{
  const f=mk(),child=f.start('child','run1')
  assert.equal(f.owner.admitContinuation([f.notice('child','early')]),false)
  assert.equal(f.owner.admitContinuation([f.relay('child','msg')]),true)
  assert.equal(f.owner.admitContinuation([f.relay('child','msg')]),false)
  f.end(child);assert.equal(f.owner.admitContinuation([f.notice('child','end','aborted')]),false)
  assert.equal(f.owner.admitContinuation([f.notice('child','end')]),true)
  assert.equal(f.owner.admitContinuation([f.notice('child','another')]),false)
  assert.equal(f.owner.admitContinuation([{id:'foreign',source:{kind:'user'}}]),false)
  assert.equal(f.owner.admitContinuation([{id:'goal',source:{kind:'goal'}}]),false)
  assert.deepEqual(await f.owner.waitForStable(),{state:'idle',seq:4,observedRuns:1,nonCompletedRuns:0});f.owner.close()
})
test('never report idle while an observed managed child is parked or unsettled',async()=>{
  const f=mk(),a=f.start('child','run1'),b=f.start('other','run2')
  f.end(a);assert.deepEqual(await f.owner.waitForStable(),{state:'pending'})
  f.end(b,'error');assert.deepEqual(await f.owner.waitForStable(),{state:'idle',seq:4,observedRuns:2,nonCompletedRuns:1});f.owner.close()
})
test('official child wait may wake the root; repeat until same idle seq',async()=>{
  const f=mk(),a=f.start('child','run1');let n=0
  f.setWait(async()=>{if(n++===0){f.end(a);f.session.seq++;return true}if(n===2){f.session.seq++;return false}return false})
  assert.deepEqual(await f.owner.waitForStable(),{state:'idle',seq:6,observedRuns:1,nonCompletedRuns:0})
  assert.equal(f.checks(),3);f.owner.close()
})
test('nested settlement belongs to its direct parent, not the lead',()=>{
  const f=mk(),a=f.start('parent','one'),b=f.start('nested','two','parent')
  f.end(b);assert.equal(f.owner.admitContinuation([f.notice('nested','n')]),false)
  assert.equal(f.owner.admitContinuation([f.relay('nested','relay')]),true)
  f.end(a);assert.equal(f.owner.admitContinuation([f.notice('parent','p')]),true);f.owner.close()
})
test('unknown lineage and old unobserved work must not fabricate completion',async()=>{
  const f=mk();f.setWait(async()=>true)
  assert.equal(f.owner.admitContinuation([f.relay('old','m')]),false)
  assert.deepEqual(await f.owner.waitForStable(),{state:'unknown'});f.owner.close()
  const g=mk();g.start('stranger','run','other-root')
  assert.deepEqual(await g.owner.waitForStable(),{state:'unknown'});g.owner.close()
})
test('retired or replaced original root cannot authorize continuations or completion',async()=>{
  const f=mk(),a=f.start('child','run1')
  f.setCurrent(false);f.end(a)
  assert.equal(f.owner.admitContinuation([f.notice('child','end')]),false)
  assert.deepEqual(await f.owner.waitForStable(),{state:'unknown'})
  f.agents.set('root',{id:'root'});assert.deepEqual(await f.owner.retireChildren(),{state:'not_admitted'})
  assert.equal(f.drains(),0);f.owner.close()
})
test('abort detaches own observers; exact authorized Stop awaits one root drain only',async()=>{
  const f=mk();f.start('child','run1')
  let resolve;f.setDrain(()=>new Promise(r=>resolve=r))
  f.setStop(false);assert.deepEqual(await f.owner.retireChildren(),{state:'not_admitted'});assert.equal(f.drains(),0)
  f.ac.abort();assert.equal(f.events.size,0);f.setStop(true)
  const stopping=f.owner.retireChildren();assert.equal(f.owner.retireChildren(),stopping);assert.equal(f.drains(),1)
  resolve();assert.deepEqual(await stopping,{state:'children_drained',requiresRootRelease:true})
})
test('unknown tree cleanup is sticky and never silently retried',async()=>{
  const f=mk();f.setDrain(async()=>{throw Error('fixture unknown')})
  assert.deepEqual(await f.owner.retireChildren(),{state:'unknown'})
  assert.deepEqual(await f.owner.retireChildren(),{state:'unknown'});assert.equal(f.drains(),1)
})

test('one additive semantic guidance section, only for exact current original Session',()=>{
  const f=mk(),s=f.section()
  assert.equal(s.name,'kouwen:coordination');assert.equal(s.complete,undefined);assert.equal(s.interpolate,false)
  assert.equal(s.text({session:f.session}),COORDINATION_GUIDANCE)
  assert.equal(s.text({session:{id:'root'}}),'')
  f.setCurrent(false);assert.equal(s.text({session:f.session}),'')
  f.ac.abort();assert.equal(f.section(),null)
})
