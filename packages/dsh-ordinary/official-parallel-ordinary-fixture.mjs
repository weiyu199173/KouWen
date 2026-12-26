// Actual locked official alpha.2 AgentLoop and official SessionController.prompt.
// Two distinct top-level Agents/Sessions in one runtime, independent live
// ownership and exact scoped cancel. All words/models are synthetic, no device,
// external network, real configured user credential or installed Desktop.
import assert from 'node:assert/strict'
import {createRequire,syncBuiltinESMExports} from 'node:module'
import {pathToFileURL} from 'node:url'
import {join} from 'node:path'
import {mkdtempSync,rmSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {createHash,createHmac,randomBytes} from 'node:crypto'
const [repo,fixture]=process.argv.slice(2),req=createRequire(join(fixture,'package.json'))
let outside=0
const deny=()=>{outside++;throw Error('fixture forbids out-of-process work')}
const net=req('node:net'),tls=req('node:tls'),dns=req('node:dns'),dgram=req('node:dgram'),child=req('node:child_process')
net.Socket.prototype.connect=deny;net.connect=deny;net.createConnection=deny;tls.connect=deny;dgram.createSocket=deny
for(const k of ['lookup','lookupService','resolve','resolve4','resolve6','resolveAny']){if(typeof dns[k]==='function')dns[k]=deny;if(typeof dns.promises[k]==='function')dns.promises[k]=deny}
for(const k of ['spawn','spawnSync','exec','execSync','execFile','execFileSync','fork'])child[k]=deny
globalThis.fetch=deny;syncBuiltinESMExports()
const load=async n=>import(pathToFileURL(req.resolve(n)))
const {Context}=await load('@deepseek-ai/cordis')
const {mountAgentLoopTestDependencies,mountAgentLoopTestHarness}=await load('@deepseek-ai/dsh-agent-loop-testkit')
const {LlmAdapter}=await load('@deepseek-ai/dsh-llm')
const {SessionController}=await load('@deepseek-ai/dsh-api-session-controller')
const {SessionCommandController}=await import(pathToFileURL(join(fixture,'controller-src/commands.ts')))
const {ApiSessionAgentController}=await import(pathToFileURL(join(fixture,'controller-src/agent.ts')))
const {default:AttachmentStore}=await load('@deepseek-ai/dsh-attachment')
const {default:FileUploads}=await load('@deepseek-ai/dsh-client-file-upload')
const {ordinaryTurn,verifyOrdinaryGrant}=await import(pathToFileURL(join(repo,'packages/dsh-ordinary/index.mjs')))
const {installOrdinaryTaskOwners}=await import(pathToFileURL(join(repo,'packages/dsh-ordinary/ordinary-task-owner.mjs')))
const {createOrdinaryParallelRegistry,ordinaryLaneNames}=await import(pathToFileURL(join(repo,'packages/dsh-ordinary/ordinary-parallel-registry.mjs')))
const secret='a'.repeat(64),hash=x=>createHash('sha256').update(x,'utf8').digest('hex')
const provider='fictional-configured-provider',model='fictional-configured-model',ctx=new Context(),temp=mkdtempSync(join(tmpdir(),'kw-parallel-official-'))
const bodyA='fictional FIRST independent objective to cancel',bodyB='fictional SECOND independently continuing objective',bodyC='fictional continuation of SECOND objective'
const sleep=ms=>new Promise(r=>setTimeout(r,ms)),running=new Set(),starts=new Map(),created=[]
let releaseA=false,releaseB=false,peak=0,contextRetained=false,owners=null,lanes=null
const until=async(f,ms=7000)=>{const end=Date.now()+ms;while(!f()&&Date.now()<end)await sleep(10);assert.ok(f(),'actual fixture deadline')}
function signed(taskId,text,sessionId=null){const g={nonce:randomBytes(32).toString('hex'),taskId,revision:1,requestId:randomBytes(12).toString('hex'),goalHash:hash(text),source:'text',speech:null,sessionId};return {...g,mac:createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(['kouwen-ordinary-grant-v1',...Object.values(g)])).digest('hex')}}
try{
  await mountAgentLoopTestDependencies(ctx,{workingDirectory:true,systemPrompt:{includeHarnessIdentity:false,includeRuntimeContext:false}})
  const persistence=await load('@deepseek-ai/dsh-session-persistence-jsonl');await ctx.plugin(persistence,{root:join(temp,'sessions')})
  const {SubagentRuntime}=await load('@deepseek-ai/dsh-subagent');await ctx.plugin(SubagentRuntime,{})
  const textBlock=async function*(t){yield {type:'block-start',index:0,blockType:'text'};yield {type:'text-delta',index:0,text:t};yield {type:'block-end',index:0,block:{type:'text',text:t}};yield {type:'finish',reason:{kind:'stop'}}}
  class Adapter extends LlmAdapter{
    async resolveModel(p,m){return {provider:p,id:m,name:m,defaultMaxTokens:4096,reasoning:{efforts:[{id:'off',name:'off'},{id:'high',name:'high'}],defaultEffort:'high'}}}
    async *stream(r){
      const messages=JSON.stringify(r.messages),role=messages.includes(bodyC)?'C':messages.includes(bodyA)?'A':messages.includes(bodyB)?'B':'?';assert.notEqual(role,'?')
      if(role==='C')contextRetained=messages.includes(bodyB)&&!messages.includes(bodyA)
      starts.set(role,r.sessionId);running.add(r.sessionId);peak=Math.max(peak,running.size)
      try{
        if(role==='A'){while(!releaseA)await sleep(7);return}
        if(role==='B')while(!releaseB)await sleep(7)
        yield*textBlock(role==='B'?'only SECOND independent answer':'only SECOND continuation answer')
      }finally{running.delete(r.sessionId)}
    }
  }
  ctx.llm.registerAdapter([provider],new Adapter())
  const h=await mountAgentLoopTestHarness(ctx),attachments=Object.create(AttachmentStore.prototype),uploads=Object.assign(Object.create(FileUploads.prototype),{stagedFiles:new WeakMap()})
  const cc={effect:ctx.effect.bind(ctx),agents:ctx.agents,sessions:ctx.sessions,sessionProjections:ctx.sessionProjections,
    attachments,fileUploads:uploads,typertGateway:{getPendingRemoteEvents(){return []}},invocation:{peer:{principal:{kind:'owner'}}}}
  const api=new ApiSessionAgentController(cc),commands=new SessionCommandController(cc,api,temp),receiver={ctx:cc,commands}
  const w={id:'fictional-shared-workspace',defaultEnvironmentId:'fictional-local',sessionIds:[]}
  const controller={
    async create(r){const a=await h.create(r.sessionId,{provider,model,reasoningEffort:'high',maxTokens:4096},{cwd:temp});created.push(a.session.id);w.sessionIds.push(r.sessionId);return {sessionId:r.sessionId,agentPreset:'standard'}},
    async resolveAgent(id){return {agent:ctx.agents.get(id)}},
    prompt:(r,s)=>SessionController.prototype.prompt.call(receiver,r,s),
    async *follow({address},signal){const agent=ctx.agents.get(address.sessionId);let cursor=agent.session.seq-1;yield {type:'snapshot',header:{id:agent.session.id},cursor};while(!signal.aborted){for(const e of agent.session.snapshotEvents(0).filter(x=>x.seq>cursor)){cursor=e.seq;yield {type:'event',event:e}}await sleep(5)}},
    async state({sessionId}){const a=ctx.agents.get(sessionId);return {active:true,running:a.status==='running',cursor:a.session.seq-1,queue:a.inbox.hasPending?[{}]:[],pendingInput:[]}}
  }
  const bridge={sessionController:controller,workspaceRegistry:{async create(){return w},environments:{mainDirectory:()=>temp}},agents:ctx.agents,tools:ctx.tools,
    agentPresets:{presetForSession:()=> 'standard'},get:ctx.get.bind(ctx),on:ctx.on.bind(ctx)}
  owners=installOrdinaryTaskOwners(bridge,()=>true)
  lanes=createOrdinaryParallelRegistry({verify:g=>verifyOrdinaryGrant(g,secret),ownerCurrent:()=>true})
  const ga=signed('a'.repeat(32),bodyA),gb=signed('b'.repeat(32),bodyB),a=lanes.admit(ga),b=lanes.admit(gb)
  assert.ok(a&&b);assert.notEqual(ordinaryLaneNames(ga).socket,ordinaryLaneNames(gb).socket);assert.equal(lanes.activeCount(),2)
  assert.equal(lanes.admit(ga),null);assert.equal(lanes.admit(signed(ga.taskId,'not a new session for same task')),null)
  async function run(t,text){
    const frames=[];let owner=null
    const r=await ordinaryTurn(bridge,{g:t.grant,text,preset:'standard',workspace:temp,resumeSession:t.grant.sessionId,signal:t.controller.signal,
      send:x=>{if(!lanes.observe(t,x))return false;frames.push(x);return true},guard:()=>lanes.current(t),
      selectAgent:(agent,preset)=>owner=owners.open(agent,preset,t.grant,t.controller.signal)})
    const known=lanes.finish(t,r);owners.retire(owner,{known});return {r,known,frames}
  }
  const pa=run(a,bodyA),pb=run(b,bodyB)
  await until(()=>starts.has('A')&&starts.has('B'))
  assert.notEqual(starts.get('A'),starts.get('B'));assert.equal(peak,2)
  assert.equal(ctx.agents.get(starts.get('A')).status,'running');assert.equal(ctx.agents.get(starts.get('B')).status,'running')
  assert.equal(lanes.stop(ga.taskId,ga.revision,gb.requestId),false)
  assert.equal(lanes.stop(ga.taskId,ga.revision,ga.requestId),true)
  assert.equal(b.controller.signal.aborted,false);assert.equal(lanes.current(b),true)
  // Give the real ordinaryTurn abort the exact Agent before the fictional
  // first stream releases; never cancel the second Session's Agent.
  await sleep(120);releaseA=true
  const ra=await pa;assert.equal(ra.r.completed,false);assert.equal(ra.known,false);assert.equal(ra.frames.filter(x=>x.kind==='ordinary-answer').length,0)
  assert.equal(lanes.state(ga.taskId).status,'unknown');assert.equal(lanes.admit(signed(ga.taskId,'unknown old task must not reopen',starts.get('A'))),null)
  assert.equal(ctx.agents.get(starts.get('B')).status,'running');assert.equal(lanes.current(b),true)
  releaseB=true
  const rb=await pb;assert.equal(rb.r.completed,true);assert.equal(rb.known,true);assert.equal(rb.frames.at(-1).text,'only SECOND independent answer')
  assert.equal(lanes.state(gb.taskId).sessionId,starts.get('B'));assert.equal(lanes.activeCount(),0)
  assert.equal(lanes.admit(signed('c'.repeat(32),'foreign attempt to adopt other Session',starts.get('B'))),null)
  const gc=signed(gb.taskId,bodyC,starts.get('B')),c=lanes.admit(gc);assert.ok(c)
  const rc=await run(c,bodyC);assert.equal(rc.known,true);assert.equal(rc.r.id,rb.r.id);assert.equal(rc.frames.at(-1).text,'only SECOND continuation answer');assert.equal(contextRetained,true)
  const aa=ctx.agents.get(starts.get('A')),bb=ctx.agents.get(starts.get('B'))
  const userIds=agent=>agent.session.snapshotEvents(0).filter(e=>e.type==='user/message'&&e.data.source?.kind==='user').map(e=>e.data.source.rpcId)
  assert.deepEqual(userIds(aa),[ga.requestId]);assert.deepEqual(userIds(bb),[gb.requestId,gc.requestId]);assert.equal(created.length,2);assert.equal(outside,0)
  console.log(JSON.stringify({actualOfficialRootAgents:2,actualOriginalSessionController:true,simultaneousRootModelStreams:peak,distinctActualSessions:2,
    exactFirstStopNoFinal:true,otherRootContinued:true,onlySecondSameSessionContinuation:true,ownUserReceipts:3,foreignSessionDenied:true,external:outside}))
}finally{releaseA=releaseB=true;lanes?.close();owners?.close();await ctx.fiber.dispose();rmSync(temp,{recursive:true,force:true})}
