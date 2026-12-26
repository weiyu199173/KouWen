// Actual locked official alpha1 AgentLoop, tools registry, SessionController
// prompt + executor. Testkit Session store is in memory; all data fictional,
// and model chunks synthetic in-process. No official App, peer or external API.
import assert from 'node:assert/strict'
import {createRequire,syncBuiltinESMExports} from 'node:module'
import {mkdtempSync,rmSync,realpathSync,lstatSync} from 'node:fs'
import {join} from 'node:path'
import {tmpdir} from 'node:os'
import {pathToFileURL} from 'node:url'
import {execFileSync} from 'node:child_process'
const [repo]=process.argv.slice(2)
assert.ok(repo&&realpathSync(repo)===repo)
const require=createRequire(import.meta.url)
const cp=require('node:child_process'),net=require('node:net'),tls=require('node:tls'),dns=require('node:dns'),dgram=require('node:dgram')
const dir=mkdtempSync(join(tmpdir(),'kw-memory-model-')),profile=join(dir,'state.sqlite3')
const pyArgs=['-B','-E','-s','-m','desktop.assistant.official_memory']
const env={PATH:'/usr/bin:/bin',LANG:'C.UTF-8'}
execFileSync('/usr/bin/python3',['-B','-E','-s','-c','from desktop.assistant import Assistant; import sys; a=Assistant(sys.argv[1]);a.handle("记住：虚构旧共同记录不能返回")',profile],{cwd:repo,env})
let blocked=0,ownedCalls=0
const deny=()=>{blocked++;throw Error('fixture external operation denied')}
const originalSpawn=cp.spawn
cp.spawn=function(file,args,opts){
  if(file!=='/usr/bin/python3'||JSON.stringify(args)!==JSON.stringify(pyArgs)||opts?.cwd!==repo||
    JSON.stringify(opts.env)!==JSON.stringify(env)||JSON.stringify(opts.stdio)!==JSON.stringify(['pipe','pipe','ignore']))return deny()
  ownedCalls++;return originalSpawn.call(this,file,args,opts)
}
for(const k of ['spawnSync','exec','execSync','execFile','execFileSync','fork'])cp[k]=deny
net.Socket.prototype.connect=deny;net.connect=deny;net.createConnection=deny;tls.connect=deny;net.Server.prototype.listen=deny
dgram.createSocket=deny
for(const k of Object.keys(dns))if((k==='lookup'||k==='lookupService'||k.startsWith('resolve')||k==='reverse')&&typeof dns[k]==='function')dns[k]=deny
for(const k of Object.keys(dns.promises))if((k==='lookup'||k==='lookupService'||k.startsWith('resolve')||k==='reverse')&&typeof dns.promises[k]==='function')dns.promises[k]=deny
globalThis.fetch=deny
syncBuiltinESMExports()
const {Context}=await import('@deepseek-ai/cordis')
const {mountAgentLoopTestDependencies,mountAgentLoopTestHarness}=await import('@deepseek-ai/dsh-agent-loop-testkit')
const {LlmAdapter}=await import('@deepseek-ai/dsh-llm')
const {SessionController}=await import('@deepseek-ai/dsh-api-session-controller')
const {defineTool}=await import('@deepseek-ai/dsh-tools')
const {SessionCommandController}=await import('./controller-src/commands.ts')
const {ApiSessionAgentController}=await import('./controller-src/agent.ts')
const {default:AttachmentStore}=await import('@deepseek-ai/dsh-attachment')
const {default:FileUploads}=await import('@deepseek-ai/dsh-client-file-upload')

const {CommandRuntime}=await import('@deepseek-ai/dsh-commands')
const memoryPlugin=await import(pathToFileURL(join(repo,'packages/dsh-memory-commands/index.mjs')))
const {selectedMemoryConfig,createLocalMemoryOwnerConnector,publishMemoryOwnerReady,runLocalMemorySocket}=memoryPlugin
assert.equal(typeof runLocalMemorySocket,'function')
const {signLocalMemoryGrant,verifyLocalMemoryGrant}=await import(pathToFileURL(join(repo,'packages/dsh-memory-commands/owner-connector.mjs')))
const {exchangeLocalMemory,memoryReadyMac,memoryGoalMac,memoryReceiptMac}=await import(pathToFileURL(join(repo,'packages/dsh-memory-commands/owner-memory-socket.mjs')))
const p7=await import(pathToFileURL(join(repo,'packages/dsh-companion-bridge/contract.mjs')))
const carrier=await import(pathToFileURL(join(repo,'packages/dsh-companion-bridge/joint-carrier.mjs')))
const {createHash,createHmac}=await import('node:crypto')
const {readFileSync}=await import('node:fs')
const st=lstatSync(profile,{bigint:true}),identity=[String(st.dev),String(st.ino)]
const selected=selectedMemoryConfig({DSH_KOUWEN_MEMORY_REPO:repo,DSH_KOUWEN_MEMORY_PROFILE:profile,DSH_KOUWEN_MEMORY_IDENTITY:identity.join(':')})
assert.ok(selected)
const owner={},secret='a'.repeat(64),ctx=new Context(),connectors=[],citations=new WeakMap(),priorByAgent=new WeakMap()
const hash=s=>createHash('sha256').update(s,'utf8').digest('hex')
const provider=p7.PROVIDER,model=p7.MODEL
let streams=0,next=0,commandResults=0
function rawGrant(agent,text,fields={}){
  const n=++next
  const g={nonce:n.toString(16).padStart(64,'0'),expiresAtMs:Date.now()+30000,taskId:priorByAgent.get(agent).taskId,revision:priorByAgent.get(agent).revision,
    requestId:n.toString(16).padStart(24,'0'),sessionId:agent.session.id,goalHash:hash(text),device:identity[0],inode:identity[1],...fields}
  return {...g,mac:signLocalMemoryGrant(secret,g)}
}
try{
  await mountAgentLoopTestDependencies(ctx,{systemPrompt:{includeHarnessIdentity:false,includeRuntimeContext:false,personaPrefix:p7.PERSONA}})
  await ctx.plugin(CommandRuntime)
  await ctx.plugin(memoryPlugin) // no explicit owner service: default dormant
  class Adapter extends LlmAdapter{
    async resolveModel(provider,model){return {provider,id:model,name:model,defaultMaxTokens:1024,reasoning:{efforts:[{id:'off',name:'off'}],defaultEffort:'off'}}}
    async *stream(req){
      streams++;assert.equal(req.provider,provider);assert.equal(req.model,model)
      assert.ok(!req.tools||req.tools.length===0)
      yield {type:'block-start',index:0,blockType:'text'}
      yield {type:'text-delta',index:0,text:'虚构原任务回答'}
      yield {type:'block-end',index:0,block:{type:'text',text:'虚构原任务回答'}}
      yield {type:'finish',reason:{kind:'stop'}}
    }
  }
  ctx.llm.registerAdapter([provider],new Adapter())
  const h=await mountAgentLoopTestHarness(ctx)
  const attachments=Object.create(AttachmentStore.prototype)
  const uploads=Object.assign(Object.create(FileUploads.prototype),{stagedFiles:new WeakMap()})
  const cc={effect:ctx.effect.bind(ctx),agents:ctx.agents,sessions:ctx.sessions,sessionProjections:ctx.sessionProjections,
    attachments,fileUploads:uploads,typertGateway:{getPendingRemoteEvents(){return []}},invocation:{peer:{principal:{kind:'owner'}}}}
  const api=new ApiSessionAgentController(cc),commands=new SessionCommandController(cc,api,dir),receiver={ctx:cc,commands}
  async function prior(n){
    const sid='session-'+String(n).repeat(32),agent=await h.create(sid,{provider,model,reasoningEffort:'off',maxTokens:1024},{cwd:dir})
    const text='虚构先前明确文字任务'+n,g={nonce:String(n).repeat(64),expiresAtMs:Date.now()+30000,taskId:String(n).repeat(32),
      revision:1,requestId:String(n).repeat(24),goalHash:hash(text),provider,model,maxTokens:1024,reasoningEffort:'off'}
    const signed={...g,mac:p7.signGrant(secret,g)},checked=p7.signedGrant(signed,secret)
    assert.ok(checked);assert.equal(p7.goal(checked,{kind:'goal',nonce:g.nonce,taskId:g.taskId,revision:g.revision,requestId:g.requestId,goal:text}),text)
    const result=await SessionController.prototype.prompt.call(receiver,{sessionId:sid,requestId:g.requestId,mode:'queue',content:[{type:'text',text}]},AbortSignal.timeout(5000))
    assert.equal(result.accepted,true);await agent.whenIdle()
    const events=agent.session.snapshotEvents(0)
    assert.equal(events.filter(e=>e.type==='user/message'&&e.data.source.rpcId===g.requestId).length,1)
    assert.equal(events.filter(e=>e.type==='assistant/message'&&e.data.message.source.provider===provider).length,1)
    assert.equal(events.filter(e=>e.type==='turn/end'&&e.data.reason.kind==='completed').length,1)
    const marker={taskId:checked.taskId,revision:checked.revision,requestId:checked.requestId,sessionId:sid}
    // Actual official prompt, actual Session events and cursor; the eager
    // public state/events observation seam is supplied by this in-memory
    // official testkit, not an actual desktop/real Unix peer.
    const observation={
      async state(){return {active:true,running:agent.status==='running',cursor:agent.session.seq-1,queue:[],pendingInput:[]}},
      async events(){return {hasMore:false,records:agent.session.snapshotEvents(0).map(event=>({type:'event',event}))}}
    }
    assert.equal(await carrier.exactOfficialCompletion(observation,marker,signed,AbortSignal.timeout(2000)),true)
    const cite={};citations.set(cite,{agent,session:agent.session,base:agent.session.seq,cursor:agent.session.seq,
      ticket:checked,marker,selected,citation:cite})
    priorByAgent.set(agent,checked)
    return {agent,cite,signed}
  }
  const a=await prior(1),b=await prior(2)
  assert.equal(streams,2)
  function connector(){
    const c=createLocalMemoryOwnerConnector({ctx,owner,secret,selected,currentOwner:(cite,bound,phase)=>{
      const old=citations.get(cite)
      return !!old&&ctx.agents.get(old.marker.sessionId)===old.agent&&old.ticket.expiresAtMs>Date.now()&&
        carrier.exactMemoryBinding(old,cite,bound,phase)
    }})
    assert.ok(c);connectors.push(c);return c
  }
  const c=connector()
  assert.ok(publishMemoryOwnerReady({root:dir,secret,epoch:'3'.repeat(32),taskId:a.signed.taskId,revision:1,
    originalRequestId:a.signed.requestId,sessionId:a.agent.session.id,connector:c}))
  const ready=JSON.parse(readFileSync(join(dir,'memory-owner-ready.json'),'utf8'))
  const mac=createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(['kouwen-memory-owner-ready-v1',
    ready.epoch,ready.taskId,ready.revision,ready.originalRequestId,ready.sessionId,ready.device,ready.inode])).digest('hex')
  assert.equal(ready.mac,mac);assert.deepEqual([ready.device,ready.inode],identity)
  assert.equal(publishMemoryOwnerReady({root:dir,secret,epoch:'3'.repeat(32),taskId:a.signed.taskId,revision:1,
    originalRequestId:a.signed.requestId,sessionId:a.agent.session.id,connector:c}),false)
  async function exchange(conn,agent,citation,text,{raw=rawGrant(agent,text),badGoal=false,wrongOwner=false}={}){
    let reply=null,ready=null
    const signal=AbortSignal.timeout(5000)
    const status=await exchangeLocalMemory({raw,secret,owner:wrongOwner?{}:owner,connector:conn,agent,citation,signal,exchange:{
      async sendReadyReadGoal(h){ready=h;assert.equal(h.mac,memoryReadyMac(secret,raw));return {kind:'memory_goal',
        nonce:raw.nonce,taskId:raw.taskId,revision:raw.revision,requestId:raw.requestId,sessionId:raw.sessionId,
        goal:badGoal?'虚构篡改内容':text,mac:memoryGoalMac(secret,raw)}},
      async sendReceipt(r){assert.equal(r.mac,memoryReceiptMac(secret,r));assert.equal(r.modelPosts,0);reply=r;if(r.commandId)commandResults++}
    }})
    if(reply?.commandId){
      const old=citations.get(citation)
      assert.equal(carrier.exactMemoryEvents(agent.session,old.cursor,'after'),true)
      old.cursor=agent.session.seq
    }
    return {status,reply,ready,raw}
  }
  assert.equal(verifyLocalMemoryGrant(secret,a.signed),null)
  const text='请记住：虚构星桥偏好暖铜',raw=rawGrant(a.agent,text)
  assert.equal((await exchange(c,a.agent,a.cite,text,{raw,badGoal:true})).status,'not_admitted')
  assert.equal((await exchange(c,a.agent,b.cite,text)).status,'not_admitted')
  assert.equal((await exchange(c,a.agent,a.cite,text,{wrongOwner:true})).status,'not_admitted')
  assert.equal((await exchange(c,a.agent,a.cite,text,{raw:rawGrant(a.agent,text,{inode:'0'})})).status,'not_admitted')
  assert.equal(ownedCalls,0)
  const save=await exchange(c,a.agent,a.cite,text,{raw});assert.equal(save.status,'completed');assert.ok(save.reply.text.includes('保存'));assert.equal(c.status(),'find')
  assert.equal((await exchange(c,a.agent,a.cite,text,{raw})).status,'not_admitted')
  assert.equal((await exchange(c,a.agent,a.cite,'你还记得虚构旧共同吗？')).status,'not_admitted')
  const recall=await exchange(c,a.agent,a.cite,'你还记得虚构星桥吗？')
  assert.equal(recall.status,'completed');assert.ok(recall.reply.text.includes('虚构星桥偏好暖铜'));assert.ok(!recall.reply.text.includes('旧共同'))
  assert.equal(c.status(),'spent');assert.equal(ownedCalls,2);assert.equal(streams,2)
  assert.equal((await exchange(c,a.agent,a.cite,'你还记得虚构星桥吗？')).status,'not_admitted')
  // Native actual original history contains one save receipt and one exact
  // current newly saved fact, not any old note or assistant message.
  const aEvents=a.agent.session.snapshotEvents(citations.get(a.cite).base)
  assert.equal(aEvents.filter(e=>e.type==='command/run').length,2)
  assert.equal(aEvents.filter(e=>e.type==='command/done').length,2)
  assert.ok(!JSON.stringify(aEvents).includes('旧共同'))
  await c.close(owner)
  // A different actually completed official session may select the same
  // original archive; if the new query collides with a prior stored note,
  // only generic rejection is allowed before native command/done logs it.
  const c2=connector()
  const saved=await exchange(c2,b.agent,b.cite,'请记住：虚构新的共同记录')
  assert.equal(saved.status,'completed')
  const collision=await exchange(c2,b.agent,b.cite,'你还记得共同吗？')
  assert.equal(collision.status,'rejected');assert.ok(!collision.reply.text.includes('旧共同'))
  assert.equal(ownedCalls,4);assert.equal(streams,2)
  const bEvents=b.agent.session.snapshotEvents(citations.get(b.cite).base)
  assert.ok(!JSON.stringify(bEvents).includes('旧共同'))
  assert.equal(blocked,0)
  console.log(JSON.stringify({actualOriginalSignedGrantVerified:true,actualOfficialControllerPrior:true,actualOfficialCommandRuntime:true,
    actualCarrierOriginalSessionCitation:true,actualCarrierExactCommandEventBoundary:true,
    actualSameSessionCommandReceipts:commandResults,originalSqliteOperations:ownedCalls,priorActualModelStreams:streams,
    memoryModelStreams:0,exactNewFactRead:true,oldCollisionDeniedBeforeLog:true,wrongOwnerCitationDenied:true,
    wrongInodeDenied:true,replayDenied:true,badGoalDenied:true,authenticatedWireShape:true,
    actualUnix:false,actualPeer:false,realApp:false,externalModel:0,blocked}))
}finally{for(const c of connectors)await c.close(owner);await ctx.fiber.dispose();rmSync(dir,{recursive:true,force:true})}
