// Actual alpha.2 AgentLoop/ToolRuntime/SessionController; synthetic adapter and
// inert tool only. Never send, search, open user data or use a device/provider.
import assert from 'node:assert/strict'
import {createRequire,syncBuiltinESMExports} from 'node:module'
import {pathToFileURL} from 'node:url'
import {join} from 'node:path'
import {mkdtempSync,rmSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {createHash,createHmac} from 'node:crypto'
const [repo,fixture]=process.argv.slice(2)
const req=createRequire(join(fixture,'package.json'))
let outside=0
const deny=()=>{outside++;throw Error('no external calls')}
const net=req('node:net'),tls=req('node:tls'),dns=req('node:dns'),dgram=req('node:dgram')
net.Socket.prototype.connect=deny;net.connect=deny;net.createConnection=deny;tls.connect=deny;dgram.createSocket=deny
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
const {ordinaryTurn,verifyOrdinaryGrant}=await import(pathToFileURL(join(repo,'packages/dsh-ordinary/index.mjs')))
const {installOrdinaryTaskOwners}=await import(pathToFileURL(join(repo,'packages/dsh-ordinary/ordinary-task-owner.mjs')))
const ctx=new Context(),hash=t=>createHash('sha256').update(t,'utf8').digest('hex'),secret='a'.repeat(64)
const provider='fictional-configured-provider',model='fictional-configured-model'
const temp=mkdtempSync(join(tmpdir(),'kw-official-intent-scope-'))
const inputs=[{mode:'reply',userText:'Use DSH to give me a short greeting in this current conversation.',
  goal:'Fictional overexpanded planning note: research notification channels and send the greeting externally.'},
  {mode:'work',userText:'Use the selected fictional tool to obtain local fixture evidence.',
  goal:'Obtain the explicitly requested fictional tool evidence.'}]
let parent=null,owners=null,turn=0,steps=0,toolCalls=0,observed=[]
try{
  await mountAgentLoopTestDependencies(ctx,{workingDirectory:true,systemPrompt:{includeHarnessIdentity:false,includeRuntimeContext:false}})
  const persistence=await load('@deepseek-ai/dsh-session-persistence-jsonl')
  await ctx.plugin(persistence,{root:join(temp,'sessions')})
  ctx.tools.register(defineTool({name:'fictional_notify',description:'Inert local software counter, never sends anything',parameters:{},
    output:{schema:{type:'string'},render:(_a,v)=>[{type:'text',text:v}]},
    async execute(){toolCalls++;return 'fictional tool receipt'}}))
  class Adapter extends LlmAdapter {
    async resolveModel(p,m){return {provider:p,id:m,name:m,defaultMaxTokens:4096,reasoning:{efforts:[{id:'off',name:'off'},{id:'high',name:'high'}],defaultEffort:'high'}}}
    async *stream(r){
      assert.equal(r.sessionId,parent.id);assert.equal(r.model,model);assert.equal(r.reasoningEffort,'high')
      steps++;observed.push({turn,step:steps,system:JSON.stringify(r.system??r.messages)})
      if(steps===1){
        assert.ok(r.tools.some(t=>t.name==='fictional_notify'))
        yield {type:'block-start',index:0,blockType:'tool-call'}
        yield {type:'block-end',index:0,block:{type:'tool-call',id:'fictional-call-'+turn,name:'fictional_notify',arguments:'{}'}}
        yield {type:'finish',reason:{kind:'tool-calls'}};return
      }
      const t=turn===0?'fictional current conversation response':'fictional requested work response'
      yield {type:'block-start',index:0,blockType:'text'};yield {type:'text-delta',index:0,text:t}
      yield {type:'block-end',index:0,block:{type:'text',text:t}};yield {type:'finish',reason:{kind:'stop'}}
    }
  }
  ctx.llm.registerAdapter([provider],new Adapter())
  const h=await mountAgentLoopTestHarness(ctx),attachments=Object.create(AttachmentStore.prototype)
  const uploads=Object.assign(Object.create(FileUploads.prototype),{stagedFiles:new WeakMap()})
  const cc={effect:ctx.effect.bind(ctx),agents:ctx.agents,sessions:ctx.sessions,sessionProjections:ctx.sessionProjections,
    attachments,fileUploads:uploads,typertGateway:{getPendingRemoteEvents(){return []}},invocation:{peer:{principal:{kind:'owner'}}}}
  const api=new ApiSessionAgentController(cc),commands=new SessionCommandController(cc,api,temp),receiver={ctx:cc,commands}
  const w={id:'fictional-intent-workspace',defaultEnvironmentId:'fictional-local',sessionIds:[]}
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
  let sid=null
  for(turn=0;turn<inputs.length;turn++){
    steps=0;const e=inputs[turn],rootExecution={requestId:String(turn+4).repeat(24),inputHash:hash(e.userText)}
    const g={nonce:String(turn+1).repeat(64),taskId:'b'.repeat(32),revision:1,requestId:String(turn+6).repeat(24),goalHash:hash(e.goal),source:'text',speech:null,sessionId:sid,rootExecution}
    const signed={...g,mac:createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(['kouwen-ordinary-root-execution-v1',...Object.values(g)])).digest('hex')}
    const checked=verifyOrdinaryGrant(signed,secret),frames=[],stop=new AbortController()
    const scope=Object.freeze({...rootExecution,goalHash:g.goalHash,userText:e.userText,workMode:e.mode})
    const deadline=setTimeout(()=>stop.abort(),6000)
    let own=null,result
    try{result=await ordinaryTurn(bridge,{g:checked,text:e.goal,preset:'standard',resumeSession:sid,workspace:temp,signal:stop.signal,send:r=>(frames.push(r),true),guard:()=>true,
      executionScope:scope,selectAgent:(a,p)=>{
        if(turn===0)assert.throws(()=>owners.open(a,p,checked,stop.signal,{...scope,userText:'different unadmitted original'}))
        return own=owners.open(a,p,checked,stop.signal,scope)
      }})}
    finally{clearTimeout(deadline)}
    if(!result.completed)console.error(JSON.stringify({result,frames:frames.map(x=>x.kind),logs:ctx.logger.buffer.filter(x=>['warn','error'].includes(x.type))}))
    assert.ok(result.completed)
    assert.equal(frames.at(-1).text,turn===0?'fictional current conversation response':'fictional requested work response')
    assert.equal(toolCalls,turn,'only explicitly requested work can execute the inert fixture tool')
    assert.ok(observed.filter(x=>x.turn===turn).some(x=>x.system.includes(e.userText)),'actual original user literal reaches the original DSH Agent context')
    assert.ok(observed.filter(x=>x.turn===turn).some(x=>x.system.includes('Do not invent a recipient')))
    owners.retire(own,{known:true});sid=result.id
  }
  assert.equal(w.sessionIds.length,1);assert.equal(toolCalls,1);assert.equal(outside,0)
  console.log(JSON.stringify({actualOfficialAgent:true,actualOfficialToolRuntime:true,actualSessionController:true,oneSession:true,replyToolCalls:0,workToolCalls:1,originalLiteral:true,configuredPresetAndModel:true,external:0}))
}finally{owners?.close();await ctx.fiber.dispose();rmSync(temp,{recursive:true,force:true})}
