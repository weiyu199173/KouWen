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
const {createHash,createHmac,timingSafeEqual}=await import('node:crypto')
const memory=await import(pathToFileURL(join(repo,'packages/dsh-memory-commands/index.mjs')))
const {selectedMemoryConfig,createNormalMemoryOwnerConnector,classifyNormalMemory}=memory
const st=lstatSync(profile,{bigint:true}),identity=[String(st.dev),String(st.ino)]
const selected=selectedMemoryConfig({DSH_KOUWEN_MEMORY_REPO:repo,DSH_KOUWEN_MEMORY_PROFILE:profile,DSH_KOUWEN_MEMORY_IDENTITY:identity.join(':')})
assert.ok(selected)
const owner={},secret='a'.repeat(64),ctx=new Context(),tickets=new WeakMap()
const hash=s=>createHash('sha256').update(s,'utf8').digest('hex')
const fields=['nonce','taskId','revision','requestId','goalHash']
const sign=g=>createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(['kouwen-ordinary-grant-v1',...fields.map(k=>g[k])])).digest('hex')
let serial=0,streams=0,released=false,arrive,release
const ready=new Promise(r=>arrive=r),held=new Promise(r=>release=r)
const provider='configured-fictional-provider',model='configured-fictional-model'
let connector
try{
  await mountAgentLoopTestDependencies(ctx,{systemPrompt:{includeHarnessIdentity:false,includeRuntimeContext:false,personaPrefix:'虚构正常官Chat'}})
  await ctx.plugin(CommandRuntime);await ctx.plugin(memory) // independent default command is dormant
  class Adapter extends LlmAdapter{
    async resolveModel(provider,model){return {provider,id:model,name:model,defaultMaxTokens:3072,reasoning:{efforts:[{id:'high',name:'high'}],defaultEffort:'high'}}}
    async *stream(req){
      streams++;assert.equal(req.provider,provider);assert.equal(req.model,model)
      assert.equal(req.maxTokens,3072);assert.equal(req.reasoningEffort,'high')
      if(streams===1){arrive();await held}
      yield {type:'block-start',index:0,blockType:'text'}
      yield {type:'text-delta',index:0,text:'虚构正常官任务结果'}
      yield {type:'block-end',index:0,block:{type:'text',text:'虚构正常官任务结果'}}
      yield {type:'finish',reason:{kind:'stop'}}
    }
  }
  ctx.llm.registerAdapter([provider],new Adapter());const h=await mountAgentLoopTestHarness(ctx)
  const a=await h.create('session-'+'1'.repeat(32),{provider,model,reasoningEffort:'high',maxTokens:3072},{cwd:dir})
  const b=await h.create('session-'+'2'.repeat(32),{provider,model,reasoningEffort:'high',maxTokens:3072},{cwd:dir})
  const attachments=Object.create(AttachmentStore.prototype),uploads=Object.assign(Object.create(FileUploads.prototype),{stagedFiles:new WeakMap()})
  const cc={effect:ctx.effect.bind(ctx),agents:ctx.agents,sessions:ctx.sessions,sessionProjections:ctx.sessionProjections,
    attachments,fileUploads:uploads,typertGateway:{getPendingRemoteEvents(){return []}},invocation:{peer:{principal:{kind:'owner'}}}}
  const api=new ApiSessionAgentController(cc),commands=new SessionCommandController(cc,api,dir),receiver={ctx:cc,commands}
  // Original ordinary carrier domain/fields (exact known WIP source shape).
  // Its physical same-peer/loader integration remains a separate actual test.
  const issued=(agent,text)=>{
    const n=++serial,g={nonce:n.toString(16).padStart(64,'0'),taskId:n.toString(16).padStart(32,'0'),revision:1,requestId:n.toString(16).padStart(24,'0'),goalHash:hash(text)}
    const raw=Object.freeze({...g,mac:sign(g)}),citation=Object.freeze({})
    tickets.set(raw,{agent,session:agent.session,text,citation,live:true})
    return {raw,citation}
  }
  connector=createNormalMemoryOwnerConnector({ctx,owner,selected,
    verifyCurrentRequest:(raw,bound)=>{const k=tickets.get(raw)
      if(!k?.live||k.agent!==bound.agent||k.session!==bound.session||k.text!==bound.text||
        !timingSafeEqual(Buffer.from(raw.mac,'hex'),Buffer.from(sign(raw),'hex')))return null
      return {...raw,sessionId:k.session.id}
    },
    currentOwner:(citation,bound)=>{const k=tickets.get(bound.raw);return !!k?.live&&k.citation===citation&&k.agent===bound.agent&&k.session===bound.session&&k.text===bound.text}
  })
  assert.ok(connector);assert.equal(connector.status(),'ready')
  async function one(agent,text,options={}){
    const grant=options.grant??issued(agent,text)
    if(options.revoked)tickets.get(grant.raw).live=false
    return connector.run(options.wrongOwner?{}:owner,{...grant,text,agent},AbortSignal.timeout(10000))
  }
  function check(r,kind='completed'){assert.equal(r.status,kind);assert.equal(r.modelPosts,0);if(kind==='completed'||kind==='rejected')assert.ok(r.documented&&r.commandId);return r.text??''}
  for(const q of ['记住了吗？','查找：天气','查询今天北京天气','忘记所有记忆','不记住任何内容'])
    assert.equal(classifyNormalMemory(q),null)
  const fact='虚构我喜欢暖铜',after='虚构我喜欢暖金'
  // Memory independent of any earlier official answer; a complete natural
  // preference ending with "记住" works on an exact new actual Agent.
  const original=issued(a,fact+'，记住')
  let r=await one(a,fact+'，记住',{grant:original});assert.ok(check(r).includes('保存'))
  assert.equal(streams,0);assert.equal(ownedCalls,1)
  assert.equal((await one(a,fact+'，记住',{grant:original})).status,'not_admitted')
  assert.equal((await one(a,'记住了吗？')).status,'not_admitted')
  assert.equal((await one(a,'虚构错误，记住',{revoked:true})).status,'not_admitted')
  assert.equal((await one(a,'虚构错误，记住',{wrongOwner:true})).status,'not_admitted')
  assert.equal(ownedCalls,1)
  // Start a real normal official model task, then independently read and
  // correct memory as actual native commands while that task is held.
  const actual=await SessionController.prototype.prompt.call(receiver,{sessionId:a.session.id,requestId:'f'.repeat(24),mode:'queue',content:[{type:'text',text:'虚构正常任务'}]},AbortSignal.timeout(5000))
  assert.equal(actual.accepted,true);await ready;assert.equal(a.status,'running');assert.equal(streams,1)
  r=await one(a,'虚构当前任务仍运行的另一条事实，记住');assert.ok(check(r).includes('保存'));assert.equal(a.status,'running')
  r=await one(a,'你还记得我喜欢什么颜色吗？')
  assert.ok(check(r).includes(fact));assert.equal(a.status,'running');assert.equal(streams,1)
  r=await one(a,'把关于暖铜的记忆改成：'+after)
  assert.ok(check(r).includes('更正'));assert.equal(a.status,'running')
  // Actual different official Session with no previous model reply sees
  // the single same archive, not prior Agent's command permission.
  r=await one(b,'你还记得我喜欢什么颜色吗？')
  assert.ok(check(r).includes(after));assert.ok(!r.text.includes(fact));assert.equal(streams,1)
  r=await one(b,'忘记我喜欢暖金');assert.ok(check(r).includes('已忘记'))
  r=await one(a,'还记得我喜欢什么颜色吗？');assert.ok(check(r).includes('没有找到'))
  assert.equal(a.status,'running')
  release();released=true;await a.whenIdle()
  const ordinary=a.session.snapshotEvents(0)
  assert.equal(ordinary.filter(e=>e.type==='assistant/message'&&e.data.message.source.provider===provider).length,1)
  assert.equal(ordinary.filter(e=>e.type==='turn/end'&&e.data.reason.kind==='completed').length,1)
  // New natural save after lookup/forget needs no old fixed stage.
  r=await one(a,'请帮我记住：虚构北窗项目');assert.ok(check(r).includes('保存'))
  r=await one(a,'把刚才那条记忆改成：虚构北窗项目已更正');assert.ok(check(r).includes('更正'))
  r=await one(a,'忘记刚才那条记忆');assert.ok(check(r).includes('已忘记'))
  // Existing different fictional note matches "共同"; add another then
  // explicit ambiguous forgetting must not mutate or publish old contents.
  r=await one(b,'虚构新共同记录，记住');assert.ok(check(r).includes('保存'))
  r=await one(b,'你还记得共同吗？');assert.ok(check(r).includes('匹配 2 条'));assert.ok(!r.text.includes('旧共同'))
  r=await one(b,'忘记共同');assert.ok(check(r,'rejected').includes('多条'));assert.ok(!r.text.includes('旧共同'))
  r=await one(b,'你还记得共同吗？');assert.ok(check(r).includes('匹配 2 条'))
  // Prove the former artificial 64-command test stop is gone. These are
  // explicit fictional local reads, each with a new authentic fixture
  // request. No provider request is added.
  for(let i=0;i<65;i++)assert.ok(check(await one(b,'你还记得虚构查无此记录吗？')).includes('没有找到'))
  assert.equal(streams,1);assert.equal(connector.status(),'ready');assert.equal(blocked,0)
  console.log(JSON.stringify({actualOfficialAgentLoop:true,actualNativeCommandRuntime:true,normalLocalMemoryNoModel:true,
    sameOriginalSqlite:true,memoryBeforeFirstOrdinaryResult:true,actualOtherTaskRunningDuringSaveReadCorrection:true,
    actualOrdinaryProviderAndReasoningUnchanged:true,crossSessionRead:true,explicitCorrectionAndForget:true,
    ambiguityDeniedWithoutDisclosure:true,queryQuestionNoWrite:true,ordinarySearchNotCaptured:true,replayAndRevokedDenied:true,
    moreThan64ActualExplicitReads:true,originalMemoryOperations:ownedCalls,ordinaryModelStreams:streams,realCarrier:false,external:0}))
}finally{
  if(!released)release?.()
  if(connector)await connector.close(owner)
  await ctx.fiber.dispose();rmSync(dir,{recursive:true,force:true})
}
