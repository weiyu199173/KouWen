// Software-only actual official AgentLoop/ToolRuntime/SessionController.prompt.
// Run inside an independently integrity-checked official npm fixture module root.
// The create/workspace/follow/state seams observe the genuine created test Agent;
// no claim of an installed Desktop or Unix peer. All model/tool content fictional.
import assert from 'node:assert/strict'
import {createRequire,syncBuiltinESMExports} from 'node:module'
import {pathToFileURL} from 'node:url'
import {join} from 'node:path'
import {mkdtempSync,lstatSync,rmSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {execFileSync} from 'node:child_process'
import {createHash,createHmac} from 'node:crypto'
const [repo,fixture,mode="queue"]=process.argv.slice(2)
const req=createRequire(join(fixture,'package.json'))
let outside=0
const deny=()=>{outside++;throw Error('no external calls')}
const net=req('node:net'),tls=req('node:tls'),dns=req('node:dns'),dgram=req('node:dgram')
net.Socket.prototype.connect=deny;net.connect=deny;net.createConnection=deny;tls.connect=deny
dgram.createSocket=deny
for(const k of ['lookup','lookupService','resolve','resolve4','resolve6','resolveAny']){if(typeof dns[k]==='function')dns[k]=deny;if(typeof dns.promises[k]==='function')dns.promises[k]=deny}
globalThis.fetch=deny;syncBuiltinESMExports()
const load=async n=>import(pathToFileURL(req.resolve(n)))
const {Context}=await load('@deepseek-ai/cordis')
const {mountAgentLoopTestDependencies,mountAgentLoopTestHarness}=await load('@deepseek-ai/dsh-agent-loop-testkit')
const {LlmAdapter}=await load('@deepseek-ai/dsh-llm')
const {SessionController}=await load('@deepseek-ai/dsh-api-session-controller')
const {defineTool}=await load('@deepseek-ai/dsh-tools')
const {SessionCommandController}=await import(pathToFileURL(join(fixture,'controller-src/commands.ts')))
const {ApiSessionAgentController}=await import(pathToFileURL(join(fixture,'controller-src/agent.ts')))
const {default:AttachmentStore}=await load('@deepseek-ai/dsh-attachment')
const {default:FileUploads}=await load('@deepseek-ai/dsh-client-file-upload')
const {ordinaryTurn,verifyOrdinaryGrant,selectedWorkspace,officialPresetRequest}=await import(pathToFileURL(join(repo,'packages/dsh-ordinary/index.mjs')))
const ctx=new Context()
const hash=t=>createHash('sha256').update(t,'utf8').digest('hex'),secret='a'.repeat(64)
const provider='fictional-configured-provider',model='fictional-configured-model'

const {verifyOrdinaryAmendment,AMEND_FIELDS}=await import('./ordinary-amend.mjs')
const {installOrdinaryTaskOwners}=await import(pathToFileURL(join(repo,'packages/dsh-ordinary/ordinary-task-owner.mjs')))
const body='fictional initial objective', amendedGoal='fictional independently requested revised information'
const finalAnswer='actual amended final answer', staleAnswer='old answer that must not replace a newer input'
const temp=mkdtempSync(join(tmpdir(),'kw-official-amend-software-'))
let parent=null,models=0,toolEntered=0,owners=null,stop=null,control=null,amended=false,release
let ready
const firstReady=new Promise(r=>ready=r),firstRelease=new Promise(r=>release=r)
try{
  assert.ok(['queue','steer','steer-stop'].includes(mode))
  const steering=mode.startsWith('steer')
  await mountAgentLoopTestDependencies(ctx,{workingDirectory:true,systemPrompt:{includeHarnessIdentity:false,includeRuntimeContext:false}})
  const persistence=await load('@deepseek-ai/dsh-session-persistence-jsonl')
  await ctx.plugin(persistence,{root:join(temp,'sessions')})
  ctx.tools.register(defineTool({name:'fictional_held',description:'Fictional inert software fixture',parameters:{},
    output:{schema:{type:'string'},render:(_a,v)=>[{type:'text',text:v}]},
    async execute(){toolEntered++;ready();await firstRelease;return 'fictional prior tool receipt'}}))
  const textBlock=async function*(t){yield {type:'block-start',index:0,blockType:'text'}
    yield {type:'text-delta',index:0,text:t};yield {type:'block-end',index:0,block:{type:'text',text:t}}
    yield {type:'finish',reason:{kind:'stop'}}}
  class Adapter extends LlmAdapter {
    async resolveModel(p,m){return {provider:p,id:m,name:m,defaultMaxTokens:4096,reasoning:{efforts:[{id:'off',name:'off'},{id:'high',name:'high'}],defaultEffort:'high'}}}
    async *stream(r){
      assert.equal(r.sessionId,parent.id);models++
      if(models===1){
        if(steering){
          assert.ok(r.tools.some(t=>t.name==='fictional_held'))
          yield {type:'block-start',index:0,blockType:'tool-call'}
          yield {type:'block-end',index:0,block:{type:'tool-call',id:'fictional-held-call',name:'fictional_held',arguments:'{}'}}
          yield {type:'finish',reason:{kind:'tool-calls'}};return
        }
        ready();await firstRelease;yield*textBlock(staleAnswer);return
      }
      if(JSON.stringify(r.messages).includes(amendedGoal)){
        if(mode==='steer-stop'){stop.abort();await new Promise(r=>setTimeout(r,20));return}
        yield*textBlock(finalAnswer);return}
      yield*textBlock(staleAnswer)
    }
  }
  ctx.llm.registerAdapter([provider],new Adapter())
  const h=await mountAgentLoopTestHarness(ctx),attachments=Object.create(AttachmentStore.prototype)
  const uploads=Object.assign(Object.create(FileUploads.prototype),{stagedFiles:new WeakMap()})
  const cc={effect:ctx.effect.bind(ctx),agents:ctx.agents,sessions:ctx.sessions,sessionProjections:ctx.sessionProjections,
    attachments,fileUploads:uploads,typertGateway:{getPendingRemoteEvents(){return []}},invocation:{peer:{principal:{kind:'owner'}}}}
  const api=new ApiSessionAgentController(cc),commands=new SessionCommandController(cc,api,temp),receiver={ctx:cc,commands}
  const w={id:'fictional-tree-workspace',defaultEnvironmentId:'fictional-local',sessionIds:[]}
  const controller={
    async create(r){
      parent=await h.create(r.sessionId,{provider,model,reasoningEffort:'high',maxTokens:4096},{cwd:temp})
      w.sessionIds.push(r.sessionId);return {sessionId:r.sessionId,agentPreset:'standard'}
    },
    async resolveAgent(id){return {agent:ctx.agents.get(id)}},
    prompt:(r,s)=>SessionController.prototype.prompt.call(receiver,r,s),
    async *follow({address},signal){
      const agent=ctx.agents.get(address.sessionId);let cursor=agent.session.seq-1
      yield {type:'snapshot',header:{id:agent.session.id},cursor}
      while(!signal.aborted){
        for(const e of agent.session.snapshotEvents(0).filter(x=>x.seq>cursor)){cursor=e.seq;yield {type:'event',event:e}}
        await new Promise(r=>setTimeout(r,5))
      }
    },
    async state({sessionId}){const a=ctx.agents.get(sessionId);return {active:true,running:a.status==='running',cursor:a.session.seq-1,queue:a.inbox.hasPending?[{}]:[],pendingInput:[]}}
  }
  const bridge={sessionController:controller,workspaceRegistry:{async create(){return w},environments:{mainDirectory:()=>temp}},agents:ctx.agents,tools:ctx.tools,
    agentPresets:{presetForSession:()=> 'standard'},get:ctx.get.bind(ctx),on:ctx.on.bind(ctx)}
  owners=installOrdinaryTaskOwners(bridge,()=>true)
  const g={nonce:'a'.repeat(64),taskId:'b'.repeat(32),revision:1,requestId:'c'.repeat(24),goalHash:hash(body),source:'text',speech:null,sessionId:null}
  const signed={...g,mac:createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(['kouwen-ordinary-grant-v1',...Object.values(g)])).digest('hex')}
  const checked=verifyOrdinaryGrant(signed,secret),frames=[];stop=new AbortController()
  const deadline=setTimeout(()=>{release();stop.abort()},10000)
  let owner=null,result
  const amendment=(async()=>{
    await firstReady
    try{
      if(typeof control!=='function')return false // reproducible old original source red
      const u={kind:'ordinary-amend',nonce:'1'.repeat(64),taskId:g.taskId,priorRevision:1,revision:steering?2:1,
        requestId:'2'.repeat(24),sessionId:parent.id,mode:steering?'steer':'queue',goalHash:hash(amendedGoal),source:'text',speech:null,
        rootExecution:{requestId:'3'.repeat(24),inputHash:hash('fictional original complete amended input')},goal:amendedGoal}
      const wire={...u,mac:createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(['kouwen-ordinary-active-amend-v1',...AMEND_FIELDS.map(k=>u[k])])).digest('hex')}
      const verified=verifyOrdinaryAmendment(wire,secret);assert.ok(verified)
      amended=await control(verified);return amended
    }finally{release()}
  })()
  try{
    result=await ordinaryTurn(bridge,{g:checked,text:body,preset:'standard',workspace:temp,signal:stop.signal,send:r=>(frames.push(r),true),guard:()=>true,
      onControl:f=>control=f,registerAmend:(a,u)=>owners.registerAmend(a,u),selectAgent:(a,p)=>owner=owners.open(a,p,checked,stop.signal)})
    await amendment
  }finally{clearTimeout(deadline);release()}
  if((!result.completed&&mode!=='steer-stop')||!amended)console.error(JSON.stringify({result,amended,frames:frames.map(x=>[x.kind,x.requestId,x.stage]),events:parent?.session.snapshotEvents(0).map(x=>[x.type,x.data?.source?.rpcId,x.data?.reason?.kind]),models,toolEntered,foreign:owner?.foreign,turns:[...owner?.turns??[]]}))
  assert.equal(amended,true,'current original session did not accept active signed amendment')
  if(mode==='steer-stop'){
    assert.equal(result.completed,false);assert.equal(frames.filter(x=>x.kind==='ordinary-answer').length,0)
    await parent.whenIdle();assert.equal(parent.status,'idle');assert.equal(models,2);assert.equal(outside,0)
    assert.ok(parent.session.snapshotEvents(0).some(x=>x.type==='turn/end'&&x.data.reason.kind==='aborted'))
    console.log(JSON.stringify({actualOfficialController:true,actualAgentLoop:true,mode,sessionCount:w.sessionIds.length,rootStreams:models,actualStop:true,finalAnswers:0,external:outside}))
    owners.retire(owner,{known:false})
  }else{
  assert.equal(result.completed,true)
  assert.equal(result.id,parent.id)
  assert.equal(result.revision,steering?2:1)
  assert.equal(frames.filter(x=>x.kind==='ordinary-answer').length,1)
  assert.equal(frames.at(-1).text,finalAnswer);assert.equal(frames.at(-1).requestId,'2'.repeat(24))
  assert.equal(frames.filter(x=>x.kind==='ordinary-amend-accepted').length,1)
  assert.equal(models,2);assert.equal(toolEntered,steering?1:0);assert.equal(w.sessionIds.length,1);assert.equal(outside,0)
  console.log(JSON.stringify({actualOfficialController:true,actualAgentLoop:true,mode,sessionCount:w.sessionIds.length,rootStreams:models,actualInertToolCalls:toolEntered,revision:result.revision,finalAnswers:1,external:outside}))
  owners.retire(owner,{known:true})
  }
}finally{owners?.close();await ctx.fiber.dispose();rmSync(temp,{recursive:true,force:true})}
