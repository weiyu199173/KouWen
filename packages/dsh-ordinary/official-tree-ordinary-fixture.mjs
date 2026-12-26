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
const [repo,fixture,mode="complete"]=process.argv.slice(2)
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

const {installOrdinaryTaskOwners}=await import(pathToFileURL(join(repo,'packages/dsh-ordinary/ordinary-task-owner.mjs')))
const wholeAnswer='final actual synthesis from child. '+'甲'.repeat(12000)+' original final tail'
const temp=mkdtempSync(join(tmpdir(),'kw-official-tree-software-'))
let parent=null,streams=new Map(),children=[],owners=null,childActive=0,peak=0,stop=null,ends=[]
try{
  await mountAgentLoopTestDependencies(ctx,{workingDirectory:true,systemPrompt:{includeHarnessIdentity:false,includeRuntimeContext:false}})
  const persistence=await load('@deepseek-ai/dsh-session-persistence-jsonl')
  await ctx.plugin(persistence,{root:join(temp,'sessions')})
  const {SubagentRuntime}=await load('@deepseek-ai/dsh-subagent')
  await ctx.plugin(SubagentRuntime,{})
  const spawn=await load('@deepseek-ai/dsh-subagent-spawn-in-process')
  await ctx.plugin(spawn,{providerName:'spawn'})
  const subagentTool=await load('@deepseek-ai/dsh-tool-subagent')
  await ctx.plugin(subagentTool,{provider:'spawn',toolName:'subagent',maxDepth:1,
    agentOptions:{provider,model,reasoningEffort:'high',maxTokens:4096}})
  const textBlock=async function*(t){
    yield {type:'block-start',index:0,blockType:'text'}
    yield {type:'text-delta',index:0,text:t}
    yield {type:'block-end',index:0,block:{type:'text',text:t}}
    yield {type:'finish',reason:{kind:'stop'}}
  }
  class Adapter extends LlmAdapter {
    async resolveModel(p,m){return {provider:p,id:m,name:m,defaultMaxTokens:4096,reasoning:{efforts:[{id:'off',name:'off'},{id:'high',name:'high'}],defaultEffort:'high'}}}
    async *stream(r){
      const n=(streams.get(r.sessionId)||0)+1;streams.set(r.sessionId,n)
      if(r.sessionId!==parent?.id){
        children.push(r.sessionId);const ix=children.length
        childActive++;peak=Math.max(peak,childActive)
        try{
          if(mode==='stop'){stop.abort();return}
          await new Promise(resolve=>setTimeout(resolve,150))
          yield*textBlock('fictional actual child result '+ix);return
        }finally{childActive--}
      }
      if(n===1){
        assert.ok(r.tools.some(t=>t.name==='subagent'))
        for(const index of [0,1]){
          yield {type:'block-start',index,blockType:'tool-call'}
          yield {type:'block-end',index,block:{type:'tool-call',id:'fictional-delegate-'+index,name:'subagent',arguments:JSON.stringify({description:'Fictional analysis '+index,prompt:'Return fictional child result '+index})}}
        }
        yield {type:'finish',reason:{kind:'tool-calls'}};return
      }
      if(JSON.stringify(r.messages).includes('fictional actual child result 1')&&JSON.stringify(r.messages).includes('fictional actual child result 2')){
        yield*textBlock(wholeAnswer);return
      }
      yield*textBlock('provisional parent response while child runs')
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
  ctx.on('subagent/end',i=>ends.push(i.stopReason),{global:true})
  owners=installOrdinaryTaskOwners(bridge,()=>true)

  const body='fictional task requiring independent analysis'
  const g={nonce:'a'.repeat(64),taskId:'b'.repeat(32),revision:1,requestId:'c'.repeat(24),goalHash:hash(body),source:'text',speech:null,sessionId:null}
  const signed={...g,mac:createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(['kouwen-ordinary-grant-v1',...Object.values(g)])).digest('hex')}
  const checked=verifyOrdinaryGrant(signed,secret),frames=[];stop=new AbortController()
  const deadline=setTimeout(()=>stop.abort(),10000)
  let owner=null,result
  try{
    result=await ordinaryTurn(bridge,{g:checked,text:body,preset:'standard',workspace:temp,signal:stop.signal,send:r=>(frames.push(r),true),guard:()=>true,
      selectAgent:(a,p)=>owner=owners.open(a,p,checked,stop.signal)})
  }finally{clearTimeout(deadline)}
  if(!result.completed&&mode!=='stop'){
    console.error('actual software diagnostic',ctx.logger.buffer.filter(x=>['warn','error'].includes(x.type)))
    console.error(JSON.stringify({result,frames:frames.map(x=>x.kind),events:parent?.session.snapshotEvents(0).map(x=>({type:x.type,source:x.data?.source?.kind,reason:x.data?.reason?.kind})),streams:[...streams.values()],children:children.length,foreign:owner?.foreign,turns:[...owner?.turns??[]]}))
  }
  if(mode==='stop'){
    assert.equal(result.completed,false)
    assert.equal(frames.filter(x=>x.kind==='ordinary-answer').length,0)
    assert.ok(children.length>=1)
    assert.ok(children.every(id=>ctx.agents.get(id)===undefined))
    assert.equal(childActive,0)
    console.log(JSON.stringify({actualOfficialParent:true,actualOfficialChild:true,actualStop:true,physicalChildrenRetired:children.length,finalAnswers:0,external:outside}))
  }else{
    assert.equal(result.completed,true)
    assert.equal(frames.at(-1).text,wholeAnswer)
    assert.equal(children.length,2);assert.equal(peak,2);assert.ok(streams.get(parent.id)>=3)
    assert.deepEqual(ends,['completed','completed'])
    assert.equal(frames.filter(x=>x.kind==='ordinary-answer').length,1)
    console.log(JSON.stringify({actualOfficialParent:true,actualOfficialChild:true,actualNativeTool:true,rootStreams:streams.get(parent.id),childStreams:children.length,concurrentChildren:peak,answerBytes:Buffer.byteLength(frames.at(-1).text),finalAfterTree:true,external:outside}))
  }
  assert.equal(outside,0);owners.retire(owner,{known:mode!=='stop'})
}finally{owners?.close();await ctx.fiber.dispose();rmSync(temp,{recursive:true,force:true})}
