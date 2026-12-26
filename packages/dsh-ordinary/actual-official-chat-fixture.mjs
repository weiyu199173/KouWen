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
const [repo,fixture,memoryFlag]=process.argv.slice(2)
const continuationTest=memoryFlag==='--continuation',memoryTest=memoryFlag==='--memory'||continuationTest,presetTest=memoryFlag==='--preset'||continuationTest
const local=memoryTest?mkdtempSync(join(tmpdir(),'kw-ordinary-owned-memory-')):null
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
let streams=0,tools=0,attempts=new Map(),actual=[],disposers=[],memory=null,activeGrant=null,desiredPreset='chat',checkedPresets=new Map(),officialApprovalDenials=0,permit=true,continuationId=null
try{
  await mountAgentLoopTestDependencies(ctx,{systemPrompt:{includeHarnessIdentity:false,includeRuntimeContext:false,personaPrefix:'Fictional ordinary test'}})
  if(presetTest)ctx.on('tools/pre-execute',(e,next)=>{
    if(e.name==='bash'&&(continuationTest?!permit:actual.length===2)){officialApprovalDenials++;return Promise.resolve({kind:'deny',reason:'fictional original official denial'})}
    return next()
  },{global:true,prepend:true})
  class Adapter extends LlmAdapter{
    async resolveModel(p,m){return {provider:p,id:m,name:m,defaultMaxTokens:4096,reasoning:{efforts:[{id:'off',name:'off'},{id:'high',name:'high'}],defaultEffort:'high'}}}
    async *stream(r){
      assert.equal(r.provider,provider);assert.equal(r.model,model);assert.equal(r.maxTokens,4096);assert.equal(r.reasoningEffort,'high')
      streams++;const n=(attempts.get(r.sessionId)??0)+1;attempts.set(r.sessionId,n)
      if(n===1||continuationTest&&n===3){
        if(continuationTest&&n===3){
          const history=JSON.stringify(r.messages)
          assert.ok(history.includes('Fictional first public question'))
          assert.ok(history.includes('Fictional follow-up with current permission'))
          assert.ok(!history.includes('虚构联验偏好是紫色'),'local memory must not become model context')
        }
        assert.ok(r.tools.some(t=>t.name===(presetTest?'bash':'web_search')))
        yield {type:'block-start',index:0,blockType:'tool-call'}
        yield {type:'block-end',index:0,block:{type:'tool-call',id:'fictional-search',name:presetTest?'bash':'web_search',arguments:presetTest?'{"command":"fictional-no-execution"}':'{"query":"fictional public topic"}'}}
        yield {type:'finish',reason:{kind:'tool-calls'}};return
      }
      assert.ok(r.messages.some(m=>m.role==='tool'))
      const t='Fictional answer from actual official model loop.'
      yield {type:'block-start',index:0,blockType:'text'}
      yield {type:'text-delta',index:0,text:t}
      yield {type:'block-end',index:0,block:{type:'text',text:t}}
      yield {type:'finish',reason:{kind:'stop'}}
    }
  }
  ctx.llm.registerAdapter([provider],new Adapter())
  const h=await mountAgentLoopTestHarness(ctx),attachments=Object.create(AttachmentStore.prototype)
  const uploads=Object.assign(Object.create(FileUploads.prototype),{stagedFiles:new WeakMap()})
  const cc={effect:ctx.effect.bind(ctx),agents:ctx.agents,sessions:ctx.sessions,sessionProjections:ctx.sessionProjections,
    attachments,fileUploads:uploads,typertGateway:{getPendingRemoteEvents(){return []}},invocation:{peer:{principal:{kind:'owner'}}}}
  const api=new ApiSessionAgentController(cc),commands=new SessionCommandController(cc,api,fixture),receiver={ctx:cc,commands}
  const w={id:'fictional-workspace',defaultEnvironmentId:'fictional-local',sessionIds:[]}
  const {AgentPresetRegistry}=await load('@deepseek-ai/dsh-agent-preset-registry')
  // Actual official default resolver, with two controlled roster definitions
  // (not a pretend installed official profile).
  const roster=Object.create(AgentPresetRegistry.prototype)
  Object.assign(roster,{config:{default:'chat',selectedDefault:{get:()=> 'standard'}},
    definitions:new Map([['chat',{}],['standard',{}]]),diagnostic:async()=>undefined})
  if(presetTest){
    assert.deepEqual(officialPresetRequest('default'),{})
    assert.equal((await roster.resolve(undefined)).id,'standard')
    const st=lstatSync(fixture,{bigint:true});assert.ok(selectedWorkspace(fixture,String(st.dev)+':'+String(st.ino)))
    assert.equal(selectedWorkspace(fixture,String(st.dev)+':0'),false)
  }
  const controller={
    async create(r){
      assert.equal(r.workspaceId,w.id)
      if(desiredPreset==='default')assert.equal(Object.hasOwn(r,'agentPreset'),false)
      else assert.equal(r.agentPreset,desiredPreset)
      const selected=(await roster.resolve(r.agentPreset)).id
      const agent=await h.create(r.sessionId,{provider,model,reasoningEffort:'high',maxTokens:4096},{cwd:fixture})
      disposers.push(agent.ctx.tools.register(defineTool({name:presetTest?'bash':'web_search',description:'Fictional actual native tool test',parameters:presetTest?{command:{type:'string',required:true}}:{query:{type:'string',required:true}},output:{schema:{type:'string'},render:(_args,v)=>[{type:'text',text:v}]},
        async execute(){tools++;return 'fictional locally supplied search evidence'}})))
      w.sessionIds.push(r.sessionId);checkedPresets.set(r.sessionId,selected);return {sessionId:r.sessionId,agentPreset:selected}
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
  if(memoryTest){
    const profile=join(local,'state.sqlite3')
    execFileSync('/usr/bin/python3',['-B','-E','-s','-c','from desktop.assistant import Assistant; import sys; Assistant(__import__("pathlib").Path(sys.argv[1]))',profile],{cwd:repo,env:{PATH:'/usr/bin:/bin',LANG:'C.UTF-8'}})
    const f=lstatSync(profile,{bigint:true})
    Object.assign(process.env,{DSH_KOUWEN_MEMORY_PROFILE:profile,DSH_KOUWEN_MEMORY_REPO:repo,DSH_KOUWEN_MEMORY_IDENTITY:String(f.dev)+':'+String(f.ino)})
    const {CommandRuntime}=await load('@deepseek-ai/dsh-commands');await ctx.plugin(CommandRuntime)
    const ns=await import(pathToFileURL(join(repo,'packages/dsh-memory-commands/index.mjs')))
    const {connectNormalMemory}=await import(pathToFileURL(join(repo,'packages/dsh-ordinary/ordinary-memory.mjs')))
    memory=await connectNormalMemory(ctx,{ns,current:()=>true},{verify:g=>verifyOrdinaryGrant(g,secret),currentGrant:g=>activeGrant===g,ownerCurrent:()=>true})
    assert.ok(memory)
  }
  const bridge={sessionController:controller,workspaceRegistry:{async create(){return w},environments:{mainDirectory:id=>{assert.equal(id,w.defaultEnvironmentId);return fixture}}},agents:ctx.agents,tools:ctx.tools,agentPresets:{presetForSession:s=>checkedPresets.get(s.id)}}
  for(const [i,text] of (continuationTest?['Fictional first public question','虚构联验偏好是紫色，记住','查找我记忆中虚构联验偏好','Fictional follow-up with current permission','Fictional explicit independent question']:memoryTest?['Fictional first public question','虚构联验偏好是紫色，记住','查找我记忆中虚构联验偏好','Fictional second distinct public question']:['Fictional first public question','Fictional second distinct public question']).entries()){
    desiredPreset=presetTest?(i===0?'standard':'default'):'chat'
    permit=!continuationTest||i>=3
    const n=i+1,sessionId=continuationTest&&i>0&&i<4?continuationId:null
    const g={nonce:String(n).repeat(64),taskId:String(continuationTest&&i<4?1:n).repeat(32),revision:1,requestId:String(n).repeat(24),goalHash:hash(text),source:"text",speech:null,sessionId}
    const signed={...g,mac:createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(['kouwen-ordinary-grant-v1',...Object.values(g)])).digest('hex')}
    const checked=verifyOrdinaryGrant(signed,secret);assert.ok(checked);assert.equal(verifyOrdinaryGrant({...signed,goalHash:'0'.repeat(64)},secret),null)
    activeGrant=checked;const frames=[],result=await ordinaryTurn(bridge,{g:checked,text,memory,preset:desiredPreset,resumeSession:sessionId,workspace:fixture,signal:AbortSignal.timeout(5000),send:r=>(frames.push(r),true),guard:()=>true,selectAgent:a=>actual.push(a)})
    assert.equal(result.completed,true,JSON.stringify(frames.map(x=>x.kind)))
    if(continuationTest&&i===0)continuationId=result.id
    if(sessionId!==null)assert.equal(result.id,sessionId)
    if(memoryTest&&(i===1||i===2)){
      assert.equal(frames.at(-1).kind,'ordinary-memory-answer');assert.equal(frames.at(-1).status,'completed')
      assert.equal(frames.at(-1).modelPosts,0)
      assert.equal(actual.at(-1).session.snapshotEvents(0).filter(e=>e.type==='command/done'&&e.data.commandId===frames.at(-1).commandId).length,1)
      if(i===2)assert.match(frames.at(-1).text,/虚构联验偏好是紫色/)
    }else {
      assert.equal(frames.at(-1).kind,'ordinary-answer');assert.equal(frames.at(-1).queueIdleKnown,true)
      assert.deepEqual(frames.filter(x=>x.kind==='progress').map(x=>x.stage),['input_accepted','model_step'])
      assert.equal(actual.at(-1).session.snapshotEvents(0).filter(e=>e.type==='user/message'&&e.data.source.rpcId===g.requestId).length,1)
    }
  }
  if(continuationTest){
    assert.equal(streams,6);assert.equal(tools,2);assert.equal(officialApprovalDenials,1)
    assert.equal(actual.slice(0,4).every(a=>a===actual[0]),true);assert.notEqual(actual[0],actual[4]);assert.equal(w.sessionIds.length,2)
    assert.equal((await ordinaryTurn(bridge,{g:{requestId:'9'.repeat(24)},text:'fictional foreign',resumeSession:'session-'+'9'.repeat(32),workspace:fixture,signal:AbortSignal.timeout(1000),send:()=>true,guard:()=>true,selectAgent:()=>{throw Error('foreign session entered')}})).completed,false)
  }else{assert.equal(streams,4);assert.equal(tools,presetTest?1:2);assert.equal(officialApprovalDenials,presetTest?1:0);assert.notEqual(actual[0].session.id,actual[1].session.id)}
  assert.equal(outside,0)
  console.log(JSON.stringify({actualAgentLoop:true,actualSessionPrompt:true,actualNativeTool:true,configuredModel:true,configuredReasoning:true,streams,tools,officialApprovalDenials,presetSelection:presetTest?'standard-and-real-default':'chat',distinctSessions:new Set(actual.map(a=>a.session.id)).size,continuationTurns:continuationTest?4:0,localMemoryCommands:memoryTest?2:0,external:outside,installedDesktop:false,actualUnix:false}))
}finally{await memory?.close();for(const d of disposers)d();await ctx.fiber.dispose();if(local)rmSync(local,{recursive:true,force:true})}
