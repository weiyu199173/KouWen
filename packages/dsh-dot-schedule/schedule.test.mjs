import test from 'node:test'
import assert from 'node:assert/strict'
import {apply,PRESET} from './index.mjs'
import {apply as guard} from './guard.mjs'
const sessionId='session-'+'a'.repeat(32),scheduleId='schedule-'+'b'.repeat(32),scope='c'.repeat(32)
function fixture({bind=true,entered=true}={}){
  const listeners=new Map(),services=new Map(),owner={},permit={},proof={listeners:[],onRetire(cb){this.listeners.push(cb)}}
  const workspace={id:'fictional-workspace',sessionIds:[]},events=[]
  let approved=true,localLive=true,delivery=false,receiptRow=null,stored=null,created=0,edits=0,settled=0,unknowns=0,revoked=0,cancelled=0,toolGuard=null
  const plan={title:'fictional once',prompt:'fictional text',timing:{kind:'at',at:new Date(Date.now()+60000).toISOString()},target:{kind:'session',sessionId}}
  const session={id:sessionId,seq:0,snapshotEvents:n=>events.slice(n)}
  const agent={session,status:'idle',ctx:{tools:{guard:f=>{toolGuard=f;return ()=>{}}}},cancel(){cancelled++}}
  const agentMap=new Map()
  const schedule={
    async create(p,id){created++;assert.deepEqual(p,plan);assert.equal(id,sessionId)
      if(!entered)throw Error('reply unknown')
      stored={id:scheduleId,kind:'at',title:p.title,prompt:p.prompt,target:p.target,scheduledAt:p.timing.at,
        involvedSessionIds:[sessionId],status:'active',createdAt:new Date().toISOString(),updatedAt:new Date().toISOString()};return {...stored}},
    async view({id}){assert.equal(id,scheduleId);return {...stored}},
    async history({id,limit}){assert.equal(id,scheduleId);assert.equal(limit,1);return {id,records:receiptRow?[receiptRow]:[]}},
    async edit(x,id){edits++;assert.equal(id,sessionId);assert.equal(x.id,scheduleId);assert.equal(x.expectedUpdatedAt,stored.updatedAt)
      assert.deepEqual(x.patch,{active:false});stored={...stored,status:'paused'};return {...stored}}
  }
  const controller={async create(c){assert.deepEqual(c,{workspaceId:workspace.id,sessionId,agentPreset:PRESET});workspace.sessionIds.push(sessionId);agentMap.set(sessionId,agent);return {sessionId,agentPreset:PRESET}},async resolveAgent(id){assert.equal(id,sessionId);return {agent}}}
  for(const [k,v] of Object.entries({schedule,sessionController:controller,agentPresets:{presetForSession:s=>s===session?PRESET:'ordinary'},agents:{get:id=>agentMap.get(id)},workspaceRegistry:{create:async p=>{assert.equal(p,'fictional');return workspace}}}))services.set(k,v)
  const ctx={agentPresets:services.get("agentPresets"),get:k=>services.get(k),provide:(k,v)=>services.set(k,v),
    on(k,fn){let l=listeners.get(k)??[];l.push(fn);listeners.set(k,l);return ()=>{const n=l.indexOf(fn);if(n>=0)l.splice(n,1)}},
    effect(){}}
  const scopedListeners=[]
  guard({...ctx,on(k,fn){assert.equal(k,'agent/pre-step');scopedListeners.push(fn)}})
  apply(ctx)
  const gate=ctx.get('kouwenDotSchedule')
  const bridge=gate.bind({owner,workspace:'fictional',ownerCurrent:(who,p)=>who===owner&&p===permit&&localLive,
    takeCreate:async(who,p)=>who===owner&&p===permit&&approved?plan:null,
    bindCreated:async(who,p)=>who===owner&&p===permit&&bind,
    markUnknown:async()=>{unknowns++},
    consumeDelivery:async(who,p,r)=>{assert.equal(who,owner);assert.equal(p,permit);assert.deepEqual(r,{scheduleId,sessionId,messageId:'fictional-message',scheduledAt:plan.timing.at,deliveredAt:receiptRow.deliveredAt,prompt:plan.prompt});if(delivery)return null;delivery=true;return proof},
    deliveryCurrent:(who,p)=>who===owner&&p===proof&&localLive&&delivery,
    settle:async(who,p,e,verified)=>{assert.equal(who,owner);assert.equal(p,proof);assert.equal(verified,false);settled++},
    revoke:async(who,p)=>{assert.equal(who,owner);assert.equal(p,permit);revoked++;localLive=false}})
  const signal=new AbortController().signal
  const create=()=>bridge.create(owner,{scope,permit,plan},signal)
  const message={id:'fictional-message',source:{kind:'schedule'},content:[{type:'text',text:['[SCHEDULE REMINDER]','This is a scheduled message from the user','schedule_id_json: '+JSON.stringify(scheduleId),'occurrence_at: '+plan.timing.at,'reminder_prompt_json: '+JSON.stringify(plan.prompt)].join('\n')}]}
  const p=()=>({agent,turn:1,step:1,signal,messages:[message]})
  const deliveryCommit=()=>{receiptRow={messageId:message.id,targetSessionId:sessionId,scheduledAt:plan.timing.at,deliveredAt:new Date(Date.parse(plan.timing.at)+1).toISOString(),prompt:plan.prompt};const {prompt,...lastDelivery}=receiptRow;stored={...stored,status:'ended',lastDelivery};for(const cb of [...(listeners.get('schedule/changed')??[])])cb()}
  const globalStep=()=>listeners.get('agent/pre-step')[0]
  return {ctx,bridge,gate,owner,permit,signal,plan,session,agent,p,create,deliveryCommit,globalStep,scopedListeners,events,retire:()=>{for(const f of proof.listeners)f()},
    deny:()=>approved=false,corrupt:()=>{stored.prompt='changed'},tool:()=>toolGuard({agent}),known:()=>({created,edits,settled,unknowns,revoked,cancelled,delivery})}
}
test('explicit create uses original service once, unpaired dedicated guard denies',async()=>{
  let captured
  guard({on:(k,f)=>{captured=f},get:()=>undefined})
  assert.deepEqual(await captured({},()=>{throw Error('no model without owner')}),{kind:'reject'})
  const f=fixture()
  assert.deepEqual(await f.create(),{status:'created',goalVerified:false})
  assert.equal((await f.create()).status,'unknown');assert.equal(f.known().created,1)
  assert.equal(await f.globalStep()({agent:{session:{} }},()=>true),true) // unrelated official not changed
})
test('official receipt must commit before only exact scheduled first step; later duplicate and foreign message denied',async()=>{
  const f=fixture();await f.create()
  const p=f.p(),promise=f.globalStep()(p,async()=>{return f.scopedListeners[0](p,()=>true)})
  await Promise.resolve();assert.equal(f.known().delivery,false)
  f.deliveryCommit()
  assert.equal(await promise,true);assert.equal(f.known().delivery,true)
  assert.equal(f.tool(),'KOUWEN_SCHEDULE_NOT_AUTHORIZED')
  assert.equal(await f.bridge.admit({...p,messages:[],step:2}),true)
  assert.equal(await f.bridge.admit({...p,turn:2}),false)
  assert.equal(await f.bridge.admit({...p,messages:[{...p.messages[0],source:{kind:'user'}}]}),false)
  await f.bridge.event(f.session,{type:'turn/end',data:{turn:1,reason:{kind:'completed'}}})
  assert.equal(f.known().settled,1);assert.equal(await f.bridge.admit(p),false)
})
test('foreign notice, edited prompt or unknown original create never gain schedule permission',async()=>{
  const f=fixture();await f.create();f.deliveryCommit()
  let p=f.p();const notice={id:'notice',source:{kind:'schedule'},content:[{type:'text',text:'[SCHEDULE CHANGE]'}]}
  assert.equal(await f.bridge.admit({...p,messages:[notice]}),false)
  f.corrupt();assert.equal(await f.bridge.admit(p),false)
  const bad=fixture({entered:false});assert.equal((await bad.create()).status,'unknown');assert.equal(bad.known().unknowns,1)
  assert.equal(await bad.bridge.admit(bad.p()),false);assert.equal((await bad.create()).status,'unknown');assert.equal(bad.known().created,1)
})
test('Stop revokes local before one CAS pause, never creates second or cancels unrelated agent',async()=>{
  const f=fixture();await f.create()
  assert.deepEqual(await f.bridge.stop(f.owner,f.permit,f.signal),{status:'paused_future_only',currentStopRequested:false,goalVerified:false})
  assert.equal(f.known().revoked,1);assert.equal(f.known().edits,1);assert.equal(f.known().cancelled,0)
  assert.equal(await f.bridge.admit(f.p()),false)
})

test('same current turn retirement plus explicit Stop attempts cancel once',async()=>{
  const f=fixture();await f.create();f.deliveryCommit()
  f.agent.status='running'
  f.events.push({type:'turn/start',seq:0,data:{turn:1}})
  const p=f.p();assert.equal(await f.bridge.admit(p),true)
  f.events.push({type:'user/message',seq:1,data:{turn:1,id:p.messages[0].id,source:{kind:'schedule'}}})
  f.retire();assert.equal(f.known().cancelled,1)
  assert.deepEqual(await f.bridge.stop(f.owner,f.permit,f.signal),{status:'no_future_timer',currentStopRequested:true,goalVerified:false})
  assert.equal(f.known().cancelled,1)
})
