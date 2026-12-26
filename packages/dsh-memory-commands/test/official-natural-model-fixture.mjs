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
execFileSync('/usr/bin/python3',['-B','-E','-s','-c','from desktop.assistant import Assistant; import sys; Assistant(sys.argv[1])',profile],{cwd:repo,env})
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
const {createAccess,selectedMemoryConfig}=await import(pathToFileURL(join(repo,'packages/dsh-memory-commands/index.mjs')))
const {attachNaturalMemoryIngress}=await import(pathToFileURL(join(repo,'packages/dsh-memory-commands/natural-tool.mjs')))
const st=lstatSync(profile,{bigint:true}),identity=String(st.dev)+':'+String(st.ino)
const protectedEnv={DSH_KOUWEN_MEMORY_REPO:repo,DSH_KOUWEN_MEMORY_PROFILE:profile,DSH_KOUWEN_MEMORY_IDENTITY:identity}
assert.equal(selectedMemoryConfig({...protectedEnv,DSH_KOUWEN_MEMORY_IDENTITY:'0:0'}),null)
assert.equal(selectedMemoryConfig({KOUWEN_MEMORY_REPO:repo,KOUWEN_MEMORY_PROFILE:profile}),null)
const selected=selectedMemoryConfig(protectedEnv);assert.ok(selected)
const access=createAccess(selected)
assert.ok(access)
const owner=Object.freeze({}),ctx=new Context(),proofs=new Map(),plans=new Map(),streams=[],events=[],gates=[]
const provider='synthetic-owned',model='fictional-model'
const fact='虚构星桥偏好暖铜',after='虚构星桥偏好暖金',privateOther='虚构云窗另一条独立记录'
let serial=0,rootCount=0
const op=(operation)=>({operation})
const block=text=>[{type:'text',text}]
function exactResult(req){
  // Actual derived tool result enters the next model stream. Do not fabricate
  // a tool result inside this adapter; read the official message directly.
  const found=req.messages.filter(m=>m.role==='tool'&&String(m.toolCallId).startsWith('fictional-call-'+serial+'-'))
  if(found.length===0)throw Error('official tool result absent')
  return JSON.stringify(found.at(-1))
}
try{
  await mountAgentLoopTestDependencies(ctx,{systemPrompt:{includeHarnessIdentity:false,includeRuntimeContext:false,personaPrefix:'虚构软件测试'}})
  class FixtureAdapter extends LlmAdapter{
    async resolveModel(provider,model){return{provider,id:model,name:model,defaultMaxTokens:1024,reasoning:{efforts:[{id:'off',name:'off'}],defaultEffort:'off'}}}
    async *stream(req){
      const p=plans.get(req.sessionId)
      assert.ok(p);assert.equal(req.provider,provider);assert.equal(req.model,model)
      p.streams++
      streams.push(req.sessionId)
      if(p.streams===1){
        assert.ok(JSON.stringify(req.messages).includes(p.text))
        assert.equal((req.tools??[]).some(t=>t.name==='kouwen_memory'),p.hasTool)
        if(p.hasTool){
          p.beforeTool?.()
          for(let n=0;n<(p.duplicate?2:1);n++){
            yield {type:'block-start',index:n,blockType:'tool-call'}
            yield {type:'block-end',index:n,block:{type:'tool-call',id:'fictional-call-'+serial+'-'+n,name:'kouwen_memory',arguments:JSON.stringify(op(p.operation))}}
          }
          yield {type:'finish',reason:{kind:'tool-calls'}};return
        }
      }else if(p.hasTool){
        p.result=exactResult(req)
      }
      yield {type:'block-start',index:0,blockType:'text'}
      yield {type:'text-delta',index:0,text:'虚构模型已收到工具结果'}
      yield {type:'block-end',index:0,block:{type:'text',text:'虚构模型已收到工具结果'}}
      yield {type:'finish',reason:{kind:'stop'}}
    }
  }
  ctx.llm.registerAdapter([provider],new FixtureAdapter())
  const h=await mountAgentLoopTestHarness(ctx)
  const attachments=Object.create(AttachmentStore.prototype)
  const uploads=Object.assign(Object.create(FileUploads.prototype),{stagedFiles:new WeakMap()})
  // Synthetic owner principal at trusted test ingress only; no actual
  // Remote authentication claim. The original Controller constructs source.
  const cc={effect:ctx.effect.bind(ctx),agents:ctx.agents,sessions:ctx.sessions,sessionProjections:ctx.sessionProjections,
    attachments,fileUploads:uploads,typertGateway:{getPendingRemoteEvents(){return []}},
    invocation:{peer:{principal:{kind:'owner'}}}}
  const api=new ApiSessionAgentController(cc),commands=new SessionCommandController(cc,api,dir)
  const receiver={ctx:cc,commands}
  const prompt=(request,sig)=>SessionController.prototype.prompt.call(receiver,request,sig)
  async function newAgent(hasTool=true){
    const sid='session-'+String(++rootCount).padStart(32,'0')
    const agent=await h.create(sid,{provider,model,reasoningEffort:'off',maxTokens:1024},{cwd:dir})
    if(!hasTool)return {agent,hasTool}
    const gate=attachNaturalMemoryIngress({ctx,controller:{prompt},owner,agent,access,defineTool,current:(a,s)=>ctx.agents.get(s.id)===a&&a.session===s,
      receiptCurrent:(proof,binding)=>proofs.get(proof)===binding.sourceToken})
    gates.push(gate)
    assert.ok(ctx.tools.getAll(agent).includes(gate.definition))
    ctx.on('session/event',(s,e)=>{if(s===agent.session)events.push({type:e.type})})
    return {agent,gate,hasTool}
  }
  const first=await newAgent(),second=await newAgent(),third=await newAgent(false)
  assert.ok(!ctx.tools.getAll(third.agent).some(t=>t.name==='kouwen_memory'))
  async function one(a,text,operation,options={}){
    serial++
    const {agent,gate,hasTool}=a
    const p={text,operation,hasTool,streams:0,duplicate:!!options.duplicate}
    plans.set(agent.session.id,p)
    const requestId=String(serial).padStart(24,'0'),proof={},sourceToken={}
    const binding={agent,session:agent.session,owner,provider,model,reasoningEffort:'off',text,requestId,
      sourceToken,until:performance.now()+30000,allowModelRead:options.noRead!==true}
    let receipt=null
    const controllerAbort=new AbortController(),signal=AbortSignal.any([controllerAbort.signal,AbortSignal.timeout(5000)])
    if(options.cancelBeforeTool)p.beforeTool=()=>controllerAbort.abort()
    try{
      if(options.foreign)cc.invocation={peer:{principal:{kind:'peer',id:'fictional-non-owner'}}}
      if(options.grant!==false&&hasTool){
        proofs.set(proof,sourceToken)
        receipt=await gate.submit(owner,proof,binding,signal)
        assert.ok(options.cancelBeforeTool?['accepted','unknown'].includes(receipt.status):receipt.status===(options.foreign?'unknown':options.noRead?'not_admitted':'accepted'))
      }
      if(!receipt||receipt.status==='not_admitted'){
        // Exercise the actual official ordinary prompt without a memory
        // grant: the model may try the scoped descriptor but no DB access.
        const r=await prompt({sessionId:agent.session.id,requestId,mode:'queue',content:block(text)},signal)
        assert.equal(r.accepted,true)
      }
    }finally{cc.invocation={peer:{principal:{kind:'owner'}}}}
    await agent.whenIdle()
    proofs.delete(proof)
    assert.ok(p.streams>0&&p.streams<=2)
    if(hasTool)assert.ok(p.result,'actual model sees actual tool output')
    return p.result??''
  }
  let r=await one(first,'请记住：'+fact,'remember');assert.ok(r.includes('保存'))
  r=await one(first,'请记住：'+privateOther,'remember',{duplicate:true});assert.ok(r.includes('保存')||r.includes('未通过'))
  assert.equal(ownedCalls,2)
  // A different official root sees only a specifically requested original fact.
  r=await one(second,'你还记得虚构星桥吗？','find')
  assert.ok(r.includes(fact));assert.ok(!r.includes(privateOther))
  assert.equal(ownedCalls,3)
  r=await one(first,'请忘记第1条记忆','forget');assert.ok(r.includes('先在本会话'));assert.equal(ownedCalls,3)
  r=await one(second,'请把第1条记忆改成：'+after,'correct');assert.ok(r.includes('更正'));assert.equal(ownedCalls,4)
  r=await one(second,'你还记得虚构星桥吗？','find',{noRead:true});assert.ok(r.includes('未通过'));assert.ok(!r.includes(after));assert.equal(ownedCalls,4)
  r=await one(second,'你还记得虚构星桥吗？','remember');assert.ok(r.includes('未通过'));assert.equal(ownedCalls,4)
  r=await one(first,'你还记得虚构星桥吗？','find',{grant:false});assert.ok(r.includes('未通过'));assert.ok(!r.includes(after));assert.equal(ownedCalls,4)
  r=await one(third,'虚构普通对话','none',{grant:false});assert.equal(r,'');assert.equal(ownedCalls,4)
  r=await one(second,'你还记得虚构星桥吗？','find');assert.ok(r.includes(after));assert.equal(ownedCalls,5)
  r=await one(second,'请忘记第1条记忆','forget');assert.ok(r.includes('已忘记'));assert.equal(ownedCalls,6)
  r=await one(first,'你还记得虚构星桥吗？','find');assert.ok(r.includes('没有找到'));assert.ok(!r.includes(after));assert.equal(ownedCalls,7)
  // Authentic Controller source carries a real nonowner principal, even
  // though the synthetic trusted-caller grant was mistakenly issued.
  r=await one(second,'请记住：虚构外来记录','remember',{foreign:true})
  assert.ok(r.includes('未通过'));assert.equal(ownedCalls,7)
  // Real official RPC has idempotent old acknowledgement: it is not a
  // new local authorization and creates no new model stream.
  const oldRequest=String(1).padStart(24,'0'),before=streams.length
  const stale=await first.gate.submit(owner,{},{
    agent:first.agent,session:first.agent.session,owner,text:'请记住：'+fact,requestId:oldRequest,
    provider,model,reasoningEffort:'off',until:performance.now()+30000,allowModelRead:true
  },AbortSignal.timeout(5000))
  assert.equal(stale.status,'not_admitted')
  assert.equal((await prompt({sessionId:first.agent.session.id,requestId:oldRequest,mode:'queue',content:block('请记住：'+fact)},AbortSignal.timeout(5000))).accepted,true)
  await first.agent.whenIdle();assert.equal(streams.length,before);assert.equal(ownedCalls,7)
  // Original SQLite's actual CAS, not a model-supplied stamp: a second
  // official root modifies the note set after the first root's lookup.
  r=await one(second,'你还记得虚构云窗吗？','find');assert.ok(r.includes(privateOther));assert.equal(ownedCalls,8)
  r=await one(first,'请记住：虚构另一条新记忆','remember');assert.ok(r.includes('保存'));assert.equal(ownedCalls,9)
  r=await one(second,'请忘记第2条记忆','forget');assert.ok(r.includes('重新查找'));assert.equal(ownedCalls,10)
  r=await one(second,'你还记得虚构云窗吗？','find');assert.ok(r.includes(privateOther));assert.equal(ownedCalls,11)
  r=await one(second,'请记住：虚构已撤回不应保存','remember',{cancelBeforeTool:true});assert.ok(r.includes('未通过'));assert.equal(ownedCalls,11)
  assert.equal(first.gate.close(owner),true)
  assert.ok(!ctx.tools.getAll(first.agent).some(t=>t.name==='kouwen_memory'))
  assert.ok(ctx.tools.getAll(second.agent).includes(second.gate.definition))
  assert.equal(blocked,0)
  console.log(JSON.stringify({actualOfficialAgentLoop:true,actualControllerPrompt:true,actualToolRunContext:true,actualDerivedToolResult:true,
    roots:rootCount,syntheticModelStreams:streams.length,originalMemoryOperations:ownedCalls,actualToolResults:events.filter(e=>e.type==='tool/result').length,
    duplicateDenied:true,foreignNoGrantDenied:true,modelOperationMismatchDenied:true,readScopeDenied:true,crossSessionCasDenied:true,
    exactSingleFact:true,sameOriginalSqlite:true,corrected:true,forgotten:true,nonownerPrincipalDenied:true,oldRequestIdempotentNoNewWire:true,staleOriginalCasDenied:true,ownAgentRetiredOthersUnaffected:true,oldEnvAndWrongInodeDenied:true,abortBeforeActualToolDenied:true,realPeer:false,realApp:false,externalModel:0,blocked}))
}finally{
  for(const g of gates)g.close(owner)
  await ctx.fiber.dispose()
  await access.close();rmSync(dir,{recursive:true,force:true})
}
