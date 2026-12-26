// Actual official alpha.2 ScheduleService, Cordis, AgentLoop and Session JSONL.
// Isolated fictional schedule domain (memory), workspace/controller test
// seams create actual official Agents, synthetic LLM adapter; no real endpoint.
import assert from 'node:assert/strict'
import {createRequire,syncBuiltinESMExports} from 'node:module'
import {pathToFileURL} from 'node:url'
import {join} from 'node:path'
import {mkdtempSync,rmSync,readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {tmpdir} from 'node:os'
const [root,graph,flag]=process.argv.slice(2)
assert.ok(flag===undefined||flag==='--official-rc1-candidate')
const req=createRequire(join(graph,'package.json'))
assert.equal(req('@deepseek-ai/dsh-schedule/package.json').version,flag==='--official-rc1-candidate'?'0.4.0-rc.1':'0.4.0-alpha.2')
assert.equal(createHash('sha256').update(readFileSync(req.resolve('@deepseek-ai/dsh-schedule'))).digest('hex'),
  'e3a9135f0ba7397b307bab50b77a09a17a9be8b572dedbdb6772e140802e9977')
let external=0
const deny=()=>{external++;throw Error('no external service')}
const net=req('node:net'),tls=req('node:tls'),dns=req('node:dns'),dgram=req('node:dgram')
net.Socket.prototype.connect=deny;net.connect=deny;net.createConnection=deny;tls.connect=deny;dgram.createSocket=deny
for(const k of ['lookup','lookupService','resolve','resolve4','resolve6','resolveAny']){if(typeof dns[k]==='function')dns[k]=deny;if(typeof dns.promises[k]==='function')dns.promises[k]=deny}
globalThis.fetch=deny;syncBuiltinESMExports()
const load=async n=>import(pathToFileURL(req.resolve(n)))
const {Context}=await load('@deepseek-ai/cordis')
const {mountAgentLoopTestDependencies,mountAgentLoopTestHarness}=await load('@deepseek-ai/dsh-agent-loop-testkit')
const {LlmAdapter}=await load('@deepseek-ai/dsh-llm')
const {RemoteError}=await load('@deepseek-ai/dsh-typert-protocol')
const persistence=await load('@deepseek-ai/dsh-session-persistence-jsonl')
const {ScheduleService,scheduleDomain}=await load('@deepseek-ai/dsh-schedule')
const {apply}=await import(pathToFileURL(join(root,'packages/dsh-dot-schedule/index.mjs')))
const {apply:scopedGuard}=await import(pathToFileURL(join(root,'packages/dsh-dot-schedule/guard.mjs')))
const dir=mkdtempSync(join(tmpdir(),'kw-fictional-official-schedule-'))
const ctx=new Context(),provider='fictional',model='fictional',owner={}
const rows=new Map(),agents=new Map(),leases=new Map(),receipts=[],settled=[],created=[],stops=[]
let streams=0
const own=()=>true
const w={id:'fictional-workspace',sessionIds:[]}
let h
try{
  await mountAgentLoopTestDependencies(ctx,{systemPrompt:{includeHarnessIdentity:false,includeRuntimeContext:false}})
  await ctx.plugin(persistence,{root:join(dir,'logs'),compression:'none'})
  class Adapter extends LlmAdapter{
    async resolveModel(p,m){return {provider:p,id:m,name:m,defaultMaxTokens:4096,reasoning:{efforts:[{id:'off',name:'off'}],defaultEffort:'off'}}}
    async *stream(r){
      assert.equal(r.provider,provider);assert.equal(r.model,model);streams++
      const text='Fictional scheduled response.'
      yield {type:'block-start',index:0,blockType:'text'}
      yield {type:'text-delta',index:0,text}
      yield {type:'block-end',index:0,block:{type:'text',text}}
      yield {type:'finish',reason:{kind:'stop'}}
    }
  }
  ctx.llm.registerAdapter([provider],new Adapter())
  h=await mountAgentLoopTestHarness(ctx)
  // Fixture-only diagnostics of the genuine SessionStore flush, no
  // substitute success. Exact failure retained for investigation.
  const actualStore=ctx.sessions[Symbol.for('cordis.original')]??ctx.sessions
  const originalFlush=actualStore.flush
  actualStore.flush=async function(session){try{const ok=await originalFlush.call(this,session);return ok}catch(e){console.error('fictional-flush-failure',e?.name,e?.message);throw e}}
  ctx.provide('workspaceRegistry',{archivedSessionIds:[],get:id=>id===w.id?w:undefined,create:async()=>w})
  ctx.provide('agentPresets',{presetForSession:s=>agents.has(s.id)?'kouwen-dot-scheduled':null})
  ctx.provide('sessionController',{
    async create(spec){
      assert.equal(spec.agentPreset,'kouwen-dot-scheduled');assert.equal(spec.workspaceId,w.id)
      const a=await h.create(spec.sessionId,{provider,model,reasoningEffort:'off',maxTokens:4096},{cwd:dir})
      agents.set(a.session.id,a);w.sessionIds.push(a.session.id);scopedGuard(a.ctx)
      return {sessionId:a.session.id,agentPreset:spec.agentPreset}
    },
    async resolveAgent(id){const agent=ctx.agents.get(id);return agent?{agent}:{error:new RemoteError('session/not-found','fictional reserved session not created yet')}}
  })
  // Actual ScheduleService itself validates each put with official
  // scheduleTaskSchema; this explicitly replaces only the storage medium.
  const table={entries:()=>rows.entries(),get:id=>rows.get(id),put:async(id,v)=>{rows.set(id,v)},delete:async id=>rows.delete(id)}
  ctx.provide('storageDomain',{async open(spec){assert.equal(spec.name,scheduleDomain.name);return {table:n=>{assert.equal(n,'tasks');return table},close:async()=>{}}}})
  await ctx.plugin(ScheduleService,{deliveryHistoryDays:30,deliveryHistoryRecords:200,newSessionIntervalSeconds:60})
  apply(ctx)
  const live=new Set()
  const bridge=ctx.get('kouwenDotSchedule').bind({owner,workspace:dir,ownerCurrent:(w,p)=>w===owner&&live.has(p),
    takeCreate:async(w,p)=>w===owner?p.plan:null,
    bindCreated:async(w,p,row)=>{assert.equal(w,owner);created.push(row);return true},
    restoreCreated:async()=>false,markUnknown:async()=>{throw Error('unexpected create unknown')},
    consumeDelivery:async(w,p,r)=>{
      assert.equal(w,owner);assert.equal(r.record.kind,p.plan.timing.kind);assert.equal(r.prompt,p.plan.prompt)
      assert.equal((await ctx.schedule.history({id:r.scheduleId,limit:1})).records[0].messageId,r.messageId)
      const proof={r,p,live:true,onRetire(){}}
      leases.set(proof,true);receipts.push(r);return proof
    },
    deliveryCurrent:(w,proof)=>w===owner&&leases.get(proof)===true&&live.has(proof.p),
    verifyCurrent:async(w,proof)=>w===owner&&leases.get(proof)===true&&live.has(proof.p),
    settle:async(w,proof,e,verified)=>{assert.equal(w,owner);assert.equal(verified,false);assert.equal(e.kind,'official-turn-end');leases.delete(proof);settled.push(proof.r);return true},
    abandon:async()=>{throw Error('unexpected partial batch')},
    revoke:async(w,p)=>{assert.equal(w,owner);live.delete(p);stops.push(p);return true}})
  assert.ok(bridge)
  const signal=new AbortController().signal
  let seq=0
  async function plan(timing,target={kind:'new_once',create:{agentPreset:'kouwen-dot-scheduled'}}){
    const scope=(++seq).toString(16).padStart(32,'0'),p={scope,version:2,plan:{title:'Fictional '+seq,prompt:'Fictional test instruction '+seq,timing,target}}
    live.add(p)
    const result=await bridge.create(owner,{scope,permit:p,plan:p.plan,version:2},signal)
    assert.equal(result.status,'created',JSON.stringify({kind:timing.kind,result}))
    return {p,row:created.at(-1)}
  }
  const wait=async f=>{const until=Date.now()+8000;while(!f()&&Date.now()<until)await new Promise(r=>setTimeout(r,20));if(!f())console.error(JSON.stringify({actualRows:[...rows.values()].map(x=>({status:x.status,target:x.target.kind,lastDelivery:!!x.lastDelivery,pending:!!x.pendingDelivery})),agents:[...agents.values()].map(a=>({status:a.status,events:a.session.snapshotEvents(0).map(e=>({type:e.type,reason:e.data?.reason?.kind,source:e.data?.source?.kind}))})),streams,receipts:receipts.length,settled:settled.length,external}));assert.ok(f(),'actual Schedule receipt/turn required')}
  const first=await plan({kind:'after',after_seconds:2})
  assert.equal(first.row.kind,'after');assert.equal(first.row.target.kind,'new_once')
  await wait(()=>settled.length===1)
  assert.equal(streams,1);assert.equal(receipts.length,1)
  const target=receipts[0].sessionId
  assert.equal((await ctx.schedule.view({id:first.row.id})).target.sessionId,target)
  // Two due recurring rules share the same existing target and real official
  // batch message, while a new target really creates a different Session.
  const when=new Date(Date.now()+3500)
  const wall=when.toISOString().slice(11,23)
  const day=when.getUTCDay()||7
  const a=await plan({kind:'daily',daily:{time:wall,time_zone:'UTC'}},{kind:'session',sessionId:target})
  const b=await plan({kind:'weekly',weekly:{time:wall,time_zone:'UTC',weekdays:[day]}},{kind:'session',sessionId:target})
  const c=await plan({kind:'at',at:new Date(Date.now()+4000).toISOString()},{kind:'new',create:{agentPreset:'kouwen-dot-scheduled'}})
  // Remaining official rule types really normalize in the original service.
  // Paused before due, so there are no extra fictional model calls.
  const d=await plan({kind:'every',every_seconds:60})
  const e=await plan({kind:'cron',cron:{expression:'0 1 * * *',time_zone:'UTC'}})
  const f=await plan({kind:'rrule',rrule:'DTSTART;TZID=UTC:20300101T090000\nRRULE:FREQ=WEEKLY;BYDAY=MO'})
  for(const item of [d,e,f])assert.equal((await bridge.stop(owner,item.p,signal)).status,'paused_future_only')
  await wait(()=>settled.length===4)
  assert.equal(streams,3);assert.equal(receipts.length,4)
  const bat=receipts.filter(r=>r.scheduleId===a.row.id||r.scheduleId===b.row.id)
  assert.equal(bat.length,2);assert.equal(bat[0].messageId,bat[1].messageId);assert.equal(bat[0].sessionId,target)
  assert.notEqual(receipts.find(r=>r.scheduleId===c.row.id).sessionId,target)
  for(const item of [a,b])assert.equal((await bridge.stop(owner,item.p,signal)).status,'paused_future_only')
  assert.equal(stops.length,5);assert.equal(external,0)
  console.log(JSON.stringify({officialService:true,sevenRules:created.map(x=>x.kind),actualSessions:agents.size,
    actualDeliveryReceipts:receipts.length,actualBatch:true,actualSyntheticModelStreams:streams,actualStops:stops.length,external}))
}finally{try{await ctx.fiber.dispose()}finally{rmSync(dir,{recursive:true,force:true})}}
