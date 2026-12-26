// Actual alpha1 AgentLoop and durable Session event implementation with a
// synthetic schedule catalog/receipt, not a claim that current Schedule
// service was installed. No timer, network, user profile or actual model.
import assert from 'node:assert/strict'
import {createRequire,syncBuiltinESMExports} from 'node:module'
import {pathToFileURL} from 'node:url'
import {join} from 'node:path'
const [repo]=process.argv.slice(2)
const require=createRequire(import.meta.url)
const net=require('node:net'),tls=require('node:tls'),dns=require('node:dns'),cp=require('node:child_process'),udp=require('node:dgram')
let blocked=0
const deny=()=>{blocked++;throw Error('fixture external action denied')}
net.Socket.prototype.connect=deny;net.connect=deny;net.createConnection=deny;net.Server.prototype.listen=deny
tls.connect=deny;udp.createSocket=deny;globalThis.fetch=deny
for(const key of ['spawn','spawnSync','exec','execSync','execFile','execFileSync','fork'])cp[key]=deny
for(const target of [dns,dns.promises])for(const k of Object.keys(target))if((k==='lookup'||k==='lookupService'||k.startsWith('resolve')||k==='reverse')&&typeof target[k]==='function')target[k]=deny
syncBuiltinESMExports()
const {Context}=await import('@deepseek-ai/cordis')
const {mountAgentLoopTestDependencies,mountAgentLoopTestHarness}=await import('@deepseek-ai/dsh-agent-loop-testkit')
const {LlmAdapter,createUserMessage}=await import('@deepseek-ai/dsh-llm')
const {observeBoundSchedule,currentDeliveryTurn}=await import(pathToFileURL(join(repo,'packages/xk-agent/experiments/native-schedule/observe-current.mjs')))
const ctx=new Context(),owner={},proof={},approval={}
let streams=0,edits=0,allows=true,held=false,arrived,release
const hold=()=>{held=true;const ready=new Promise(r=>arrived=r),gate=new Promise(r=>release=r);return {ready,gate}}
let barrier
try{
  await mountAgentLoopTestDependencies(ctx,{systemPrompt:{includeHarnessIdentity:false,includeRuntimeContext:false,personaPrefix:'虚构自动化观察测试'}})
  class Fixture extends LlmAdapter{
    async resolveModel(provider,model){return{provider,id:model,name:model,defaultMaxTokens:1024,reasoning:{efforts:[{id:'off',name:'off'}],defaultEffort:'off'}}}
    async *stream(req){
      streams++;assert.ok(req.signal)
      if(held){held=false;arrived();await barrier.gate}
      yield {type:'block-start',index:0,blockType:'text'}
      yield {type:'text-delta',index:0,text:'虚构模型轮次返回'}
      yield {type:'block-end',index:0,block:{type:'text',text:'虚构模型轮次返回'}}
      yield {type:'finish',reason:{kind:'stop'}}
    }
  }
  ctx.llm.registerAdapter(['fixture'],new Fixture())
  const h=await mountAgentLoopTestHarness(ctx)
  const agent=await h.create('session-123',{provider:'fixture',model:'fictional',reasoningEffort:'off',maxTokens:1024},{cwd:process.cwd()})
  const scope={scheduleId:'schedule-1',sessionId:agent.session.id,baseSeq:agent.session.seq}
  const now=new Date().toISOString()
  let row={id:scope.scheduleId,title:'虚构标题不可外送',prompt:'虚构计划正文不可外送',kind:'every',
    target:{kind:'session',sessionId:agent.session.id},status:'active',updatedAt:now,scheduledAt:now}
  const service={
    async view({id}){assert.equal(id,scope.scheduleId);return structuredClone(row)},
    async history({id,limit}){assert.equal(id,scope.scheduleId);assert.equal(limit,1);return {id,records:row.lastDelivery?[{...row.lastDelivery,prompt:'虚构旧正文不可外送'}]:[]}},
    async edit(req,actor,signal){edits++;assert.equal(actor,scope.sessionId);assert.deepEqual(req,{id:scope.scheduleId,action:'update',patch:{active:false},expectedUpdatedAt:row.updatedAt});assert.equal(signal.aborted,false)
      row={...row,status:'paused',updatedAt:new Date(Date.parse(row.updatedAt)+1).toISOString()};return structuredClone(row)}
  }
  const bound=observeBoundSchedule({owner,proof,scope,service,getLiveSession:id=>id===agent.session.id?agent.session:null,
    scopeCurrent:(a,p,s)=>allows&&a===owner&&p===proof&&s.scheduleId===scope.scheduleId&&s.sessionId===agent.session.id,
    authorizePause:(a,p)=>a===owner&&p===approval})
  const signal=()=>AbortSignal.timeout(5000)
  let status=await bound.read(owner,signal());assert.equal(status.delivery,'none');assert.equal(status.goalVerified,false)
  assert.ok(!JSON.stringify(status).includes('不可外送'))
  // Actual official Agent receives the identical source shape used by
  // ScheduleRuntime.send; the catalog acknowledgement is the explicit fixture.
  const message=createUserMessage({content:[{type:'text',text:'虚构计划收件'}],source:{kind:'schedule'}})
  row.lastDelivery={messageId:message.id,targetSessionId:agent.session.id,scheduledAt:now,deliveredAt:now}
  row.executionActive=true
  barrier=hold()
  agent.followup(message);await barrier.ready
  status=await bound.read(owner,signal())
  assert.equal(status.delivery,'inbox_delivery_confirmed');assert.equal(status.sessionTurn,'turn_observed_running')
  assert.equal(status.goalVerified,false);assert.equal(status.canPauseFuture,false)
  assert.equal((await bound.pauseFuture(owner,status.witness,approval,signal())).status,'manage_current_session')
  assert.equal(edits,0)
  release();await agent.whenIdle();delete row.executionActive
  status=await bound.read(owner,signal())
  assert.equal(status.sessionTurn,'turn_observed_completed');assert.equal(status.goalVerified,false)
  const stale=status.witness
  row.updatedAt=new Date(Date.parse(row.updatedAt)+2).toISOString()
  assert.equal((await bound.pauseFuture(owner,stale,approval,signal())).status,'unknown');assert.equal(edits,0)
  status=await bound.read(owner,signal())
  assert.equal((await bound.pauseFuture(owner,status.witness,{},signal())).status,'unknown');assert.equal(edits,0)
  status=await bound.read(owner,signal())
  assert.equal((await bound.pauseFuture(owner,status.witness,approval,signal())).status,'paused_future_only');assert.equal(edits,1)
  assert.equal((await bound.pauseFuture(owner,status.witness,approval,signal())).status,'unknown')
  // Real current Session receives a separate schedule message and a real
  // foreign steering input in the same actual turn: no per-task completion.
  const base=agent.session.seq
  const second=createUserMessage({content:[{type:'text',text:'虚构另一计划收件'}],source:{kind:'schedule'}})
  barrier=hold();agent.followup(second);await barrier.ready
  agent.steer(createUserMessage({content:[{type:'text',text:'虚构人工新输入'}],source:{kind:'user',rpcId:'fictional-foreign'}}))
  release();await agent.whenIdle()
  const secondReceipt={messageId:second.id,targetSessionId:agent.session.id,scheduledAt:now,deliveredAt:now}
  assert.equal(currentDeliveryTurn(agent.session,{sessionId:agent.session.id,baseSeq:base},secondReceipt),'ambiguous_turn')
  const other={...secondReceipt,targetSessionId:'other-session'}
  row.lastDelivery=other
  assert.equal((await bound.read(owner,signal())).status,'unknown')
  allows=false;assert.equal((await bound.read(owner,signal())).status,'unknown')
  assert.equal(bound.close(owner),true)
  assert.equal(blocked,0)
  console.log(JSON.stringify({actualOfficialAgentLoop:true,actualOfficialSessionLog:true,syntheticScheduleCatalog:true,
    actualModelStreams:streams,ownerBoundRead:true,durableReceiptOnly:true,sharedTurnNotGoalVerified:true,
    activePauseRejected:true,staleCasRejected:true,explicitFuturePauseFixture:edits===1,
    foreignTargetDenied:true,revokedOwnerDenied:true,steeringAmbiguity:true,realScheduleService:false,external:0}))
}finally{release?.();await ctx.fiber.dispose()}
