// Actual official alpha.1 controller + agent loop, exact production request
// and final serialized-wire gates, separately authenticated fixture finals.
// NO device, no real provider, no user profile. Reuses B's verified public
// dependency tree and networking guard. The model adapter is a fake owned
// transport; DeepSeek's merge shape is reproduced for this boundary test.
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {createServer,request as httpRequest} from 'node:http'
import {once} from 'node:events'
import {pathToFileURL} from 'node:url'
import {join} from 'node:path'
import {createInterface} from 'node:readline'
const kit=process.env.KOUWEN_ALPHA_FIXTURE
if(!kit)throw Error('Explicit existing guarded official alpha fixture path required')
const imported=p=>import(pathToFileURL(join(kit,p)).href)
const {allowOwnedPort,blockCount}=await imported('actual-revision-guard.mjs')
const {Context}=await import('@deepseek-ai/cordis')
const {mountAgentLoopTestDependencies,mountAgentLoopTestHarness}=await import('@deepseek-ai/dsh-agent-loop-testkit')
const {LlmAdapter}=await import('@deepseek-ai/dsh-llm')
const {SessionController}=await import('@deepseek-ai/dsh-api-session-controller')
const {SessionCommandController}=await imported('controller-src/commands.ts')
const {ApiSessionAgentController}=await imported('controller-src/agent.ts')
const {StateController}=await imported('controller-src/state/controller.ts')
const {default:AttachmentStore}=await import('@deepseek-ai/dsh-attachment')
const {default:FileUploads}=await import('@deepseek-ai/dsh-client-file-upload')
const {attachRevisionRuntime}=await import('../../revision-runtime.mjs')
const {apply:requestFence}=await import('../../request-fence.mjs')
const {installWireFence}=await import('../../wire-fence.mjs')
const {leaseFor,PERSONA,PROVIDER,MODEL}=await import('../../contract.mjs')
const {signSpeech,validateSpeechGrant,hashAudio,validSpeechAudio,speechGoalHash,speechFinalProof}=await import('../../speech-contract.mjs')
const {revisionSpeechOffer,revisionTaskOffer,revisionOnsetOffer}=await import('../../revision-speech-contract.mjs')
const {revisionOfficialSession}=await import('../../revision-official-session.mjs')
const HASH=s=>createHash('sha256').update(s).digest('hex')
const first='虚构语音目标甲',second='改为虚构语音目标乙',answer='虚构替身答复'
const text=t=>[{type:'text',text:t}]
const deadlinePromise=ms=>new Promise((_,reject)=>{const t=setTimeout(()=>reject(Error('fixture timeout')),ms);t.unref()})
const within=p=>Promise.race([p,deadlinePromise(5000)])
function wire(req){
  let system=req.system;let messages=[]
  for(const m of req.messages){
    assert.ok(m.content.every(b=>b.type==='text'))
    if(m.role==='system'){system=m.content.map(b=>b.text).join('\n\n');continue}
    const blocks=m.content.map(b=>({type:'text',text:b.text}))
    if(messages.at(-1)?.role===m.role)messages.at(-1).content.push(...blocks)
    else messages.push({role:m.role,content:blocks})
  }
  return {model:req.model,stream:true,messages,max_tokens:req.maxTokens,thinking:{type:'disabled'},system}
}
async function exercise(kind,pipe=null){
 const firstRecord=pipe?await pipe.take():null
 const ctx=new Context(),sid='session-'+({held:'a',settled:'b',foreign:'c',tamper:'d',stop:'e',onset:'f',joined:'1'}[kind]).repeat(32)
 const owner={},taskId=firstRecord?firstRecord.speech.taskId:'b'.repeat(32),secret='a'.repeat(64),proofs=new Map()
 let runtime,agent,held,posts=0,cancels=0,tools=0,streams=0,oldClosed=false,external=0
 let signalCurrent=true;const parent=new AbortController();const stopAt=performance.now()+(pipe?150000:10000)
 const events=[],sent=[],sockets=new Set();let releaseFirst
 const firstPost=new Promise(resolve=>releaseFirst=resolve)
 const server=createServer((req,res)=>{
  if(req.socket.remoteAddress!=='127.0.0.1'||req.method!=='POST'||req.url!=='/v1/messages'){external++;res.writeHead(400).end();return}
  let chunks=[],n=0;req.on('data',b=>{n+=b.length;if(n>24576)req.destroy();else chunks.push(b)})
  req.on('end',()=>{
   const body=JSON.parse(Buffer.concat(chunks).toString());posts++;sent.push(body)
   if(['held','stop','onset','joined'].includes(kind)&&posts===1){held=res;res.on('close',()=>oldClosed=true);releaseFirst();return}
   res.end(JSON.stringify({text:answer+posts}));if(posts===1)releaseFirst()
  })
 })
 server.on('connection',s=>{sockets.add(s);s.once('close',()=>sockets.delete(s))})
 server.listen(0,'127.0.0.1');await once(server,'listening');const port=server.address().port
 allowOwnedPort(port);const endpoint=`http://127.0.0.1:${port}/v1/messages`
 const priorFetch=globalThis.fetch
 // Only this owned numeric receiver. B's net guard also independently denies
 // all other connect/DNS/UDP/children and real fetch.
 globalThis.fetch=(url,init)=>{
  if(url!==endpoint||init.method!=='POST'||init.redirect!=='error')throw Error('nonfixture destination')
  return new Promise((resolve,reject)=>{
   const h=httpRequest({hostname:'127.0.0.1',port,path:'/v1/messages',method:'POST',agent:false,signal:init.signal,
     headers:{'Content-Type':'application/json','Content-Length':Buffer.byteLength(init.body)}},r=>{
    let b='';r.on('data',x=>b+=x);r.on('end',()=>{try{resolve(JSON.parse(b))}catch(e){reject(e)}});r.on('error',reject)
   });h.on('error',reject);h.end(init.body)
  })
 }
 const registry={prepare:async()=>({fields:{},accept:async()=>{}}),headers:()=>({})}
 let fence
 try{
  await mountAgentLoopTestDependencies(ctx,{systemPrompt:{includeHarnessIdentity:false,includeRuntimeContext:false,personaPrefix:PERSONA}})
  class Adapter extends LlmAdapter{
   async resolveModel(provider,model){return {provider,id:model,name:model,defaultMaxTokens:1024,reasoning:{efforts:[{id:'off',name:'off'}],defaultEffort:'off'}}}
   async *stream(req){
    streams++
    const body=wire(req)
    const extension=await registry.prepare({sessionId:sid,hostname:'127.0.0.1',body,signal:req.signal})
    assert.deepEqual(extension.fields,{})
    const headers=registry.headers({sessionId:sid})
    if(kind==='tamper')body.messages[0].content.push({type:'text',text:'伪造历史'})
    const payload=await globalThis.fetch(endpoint,{method:'POST',redirect:'error',signal:req.signal,body:JSON.stringify(body),headers:{...headers,
      'content-type':'application/json',accept:'text/event-stream','anthropic-version':'2023-06-01','x-api-key':'fixture-only','x-deepseek-harness-session-id':sid}})
    yield {type:'block-start',index:0,blockType:'text'};yield {type:'text-delta',index:0,text:payload.text}
    yield {type:'block-end',index:0,block:{type:'text',text:payload.text}};yield {type:'finish',reason:{kind:'stop'}}
   }
  }
  ctx.llm.registerAdapter([PROVIDER],new Adapter())
  const h=await mountAgentLoopTestHarness(ctx)
  agent=await h.create(sid,{provider:PROVIDER,model:MODEL,reasoningEffort:'off',maxTokens:1024},{cwd:process.cwd()})
  const session=agent.session
  const attachments=Object.create(AttachmentStore.prototype),uploads=Object.assign(Object.create(FileUploads.prototype),{stagedFiles:new WeakMap()})
  const cc={effect:ctx.effect.bind(ctx),agents:ctx.agents,sessions:ctx.sessions,sessionProjections:ctx.sessionProjections,attachments,fileUploads:uploads,typertGateway:{getPendingRemoteEvents(){return []}}}
  const api=new ApiSessionAgentController(cc),commands=new SessionCommandController(cc,api,process.cwd())
  const stateController=new StateController(cc,{usingObservation(){throw Error('cold denied')}})
  const receiver={ctx:cc,commands,stateController}
  const ctrl={prompt:(...x)=>SessionController.prototype.prompt.call(receiver,...x),state:(...x)=>SessionController.prototype.state.call(receiver,...x),
   cancel:(...x)=>{cancels++;return SessionController.prototype.cancel.call(receiver,...x)}}
  const services={...cc,sessionController:ctrl,deepseekLlmApiExtensions:registry,on:ctx.on.bind(ctx)}
  fence=installWireFence(services,endpoint)
  requestFence({on:(k,fn,opts)=>ctx.on(k,fn,{...opts,global:true,prepend:true})})
  ctx.on('llm/stream',(req,next)=>{const l=leaseFor(req.sessionId);return l?fence.dispatch(l,req,next):next()},{global:true,prepend:true})
  ctx.on('tools/pre-execute',()=>{tools++;return {kind:'deny',reason:'fixture-no-tools'}},{global:true,prepend:true})
  ctx.on('session/event',(s,e)=>{if(s===session)events.push({type:e.type,turn:e.data?.turn,reason:e.data?.reason?.kind})})
  let onsetProof={}
  if(!pipe)runtime=attachRevisionRuntime({ctx:services,agent,taskId,owner,deadline:stopAt,signal:parent.signal,current:()=>signalCurrent,
   checkRoute:async()=>true,fenceIntact:fence.intact,onsetCurrent:(p,s)=>p===onsetProof&&s.taskId===taskId&&s.revision===1&&s.sessionId===sid,
   finalCurrent:(p,s)=>proofs.has(p)&&JSON.stringify(proofs.get(p))===JSON.stringify(s)})
  // Two distinct locally selected synthetic PCM finals. Actual speech grant
  // hash/MAC/receipt contract, but no ASR inference and no real microphone.
  function reserve(revision,goal){
   const audio=Buffer.alloc(44+960*12);audio.write('RIFF');audio.writeUInt32LE(audio.length-8,4);audio.write('WAVEfmt ',8)
   audio.writeUInt32LE(16,16);audio.writeUInt16LE(1,20);audio.writeUInt16LE(1,22);audio.writeUInt32LE(16000,24)
   audio.writeUInt32LE(32000,28);audio.writeUInt16LE(2,32);audio.writeUInt16LE(16,34);audio.write('data',36);audio.writeUInt32LE(audio.length-44,40)
   for(let i=44;i<audio.length;i+=2)audio.writeInt16LE(revision===1?123:-123,i)
   const source={nonce:String(revision).repeat(64),expiresAtMs:Date.now()+5000,
    requestId:String(revision+2).repeat(24),epoch:1,ordinal:revision,frames:12,audioHash:hashAudio(audio)}
   const g=validateSpeechGrant({...source,mac:signSpeech(secret,source)},secret);assert.ok(g&&validSpeechAudio(g,audio))
   const goalHash=speechGoalHash(goal),proof=Object.freeze({g,proof:speechFinalProof(secret,g,goalHash)})
   const requestId=String(revision+4).repeat(24)
   proofs.set(proof,{taskId,revision,requestId,goalHash})
   const grant={nonce:String(revision+5).repeat(64),expiresAtMs:Date.now()+Math.max(1,Math.floor(stopAt-performance.now())-50),
    taskId,revision,requestId,goalHash,provider:PROVIDER,model:MODEL,maxTokens:1024,reasoningEffort:'off'}
   const t=runtime.accept(proof,grant,goal);assert.ok(t)
   assert.equal(runtime.accept(proof,grant,goal),null)
   return t
  }
  if(pipe){
   const record=firstRecord;assert.equal(record.kind,'first')
   const raw=record.speech;assert.equal(raw.taskId,taskId)
   // Actual fixture ASR software ran in the separate owned process. The
   // signed final is the only admitted text; the new production conductor
   // verifies it. In the installed plugin, speechObserved must compare to
   // that same runtime's runRevisionSpeechChannel observed final.
   const observed=[]
   const observe=r=>{
    const g=r.speech?.speech;if(!g||typeof r.final?.text!=='string')throw Error('fixture final')
    observed.push({nonce:g.nonce,ordinal:g.ordinal,final:r.final})
   }
   observe(record)
   runtime=revisionOfficialSession({ctx:services,agent,taskId,batchId:raw.batchId,secret,deadline:stopAt,signal:parent.signal,
    current:()=>signalCurrent,checkRoute:async()=>true,fenceIntact:fence.intact,speechObserved:(o,f)=>observed.some(x=>x.nonce===o.speech.nonce&&x.ordinal===o.speech.ordinal&&JSON.stringify(x.final)===JSON.stringify(f))})
   const a=runtime.take(record);assert.ok(a);assert.ok(await runtime.dispatch(a))
   await within(firstPost);const oldResult=runtime.result(a)
   const hostMode=process.env.KOUWEN_JOINED_HOST==='1'
   pipe.emit({kind:'first-held',actualOfficial:true,posts:1,cancels:0,revision:1,...hostMode?{sessionId:sid}: {}})
   const onset=await pipe.take();assert.equal(onset.kind,'onset');assert.ok(runtime.onset(onset.onset))
   assert.equal(await oldResult,null);assert.equal(posts,1);assert.equal(cancels,0)
   pipe.emit({kind:'onset-accepted',oldVeto:true,posts:1,cancels:0})
   const incoming=await pipe.take();assert.equal(incoming.kind,'second');observe(incoming)
   const b=runtime.take(incoming);assert.ok(b);assert.ok(await within(runtime.dispatch(b)))
   const done=await within(runtime.result(b));assert.ok(done&&done.sessionId===sid&&done.revision===2&&done.text===answer+2)
   assert.equal(await runtime.result(a),null);assert.equal(await runtime.result(b),null)
   assert.equal(posts,2);assert.equal(cancels,1);assert.equal(oldClosed,true);assert.equal(tools,0)
   assert.ok(events.some(e=>e.type==='turn/end'&&e.turn===1&&e.reason==='aborted'))
   if(held&&!held.writableEnded)held.end(JSON.stringify({text:'fixture late old'}))
   assert.equal(await runtime.result(a),null)
   assert.deepEqual(sent[1].messages,[{role:'user',content:[...text(record.final.text),...text(incoming.final.text)]}])
   if(hostMode)pipe.emit({kind:'answer',sessionId:sid,result:done}) // private original Host fixture receipt, not a log
   return {kind:'done',actualOfficial:true,authenticatedVoiceFinals:2,sameOfficialSession:true,posts,cancels,streams,
     knownOldTerminal:true,latestPublished:true,oldLatePublished:false,terminalTurns:events.filter(e=>e.type==='turn/end').length,
     realProvider:0,device:0}
  }
  const a=reserve(1,first);assert.ok(await runtime.dispatch(a))
  if(kind==='tamper'){
   await within(agent.whenIdle());assert.equal(posts,0);assert.equal(await runtime.result(a),null)
   return {actualOfficial:true,tamperedFinalBodyDenied:true,posts,streams,realProvider:0,device:0}
  }
  await within(firstPost)
  const oldResult=runtime.result(a)
  if(!['held','stop','onset'].includes(kind)){
   const done=await within(oldResult);assert.ok(done&&done.text===answer+1);assert.equal(await runtime.result(a),null)
  }
  if(kind==='stop'){
   parent.abort();await within(agent.whenIdle());assert.equal(await oldResult,null);assert.equal(runtime.onset(onsetProof),false);assert.equal(posts,1);assert.equal(cancels,0)
   return {actualOfficial:true,revokedNoLateReply:true,posts,cancels,streams,realProvider:0,device:0}
  }
  assert.equal(runtime.onset({}),false);assert.ok(runtime.onset(onsetProof));assert.equal(runtime.onset(onsetProof),false)
  if(kind==='onset'){
   assert.equal(cancels,0);assert.equal(posts,1);assert.equal(await oldResult,null)
   held.end(JSON.stringify({text:answer+'旧'}));await within(agent.whenIdle());assert.equal(await runtime.result(a),null);assert.equal(posts,1);assert.equal(cancels,0)
   return {actualOfficial:true,onsetWithoutFinalNoCancelOrPrompt:true,posts,cancels,streams,realProvider:0,device:0}
  }
  const b=reserve(2,second)
  if(kind==='foreign'){
   assert.ok((await ctrl.prompt({sessionId:sid,requestId:'f'.repeat(24),mode:'queue',content:text('独立手输冲突')},parent.signal)).accepted)
   await within(agent.whenIdle());assert.equal(await runtime.dispatch(b),false);assert.equal(posts,1);assert.equal(cancels,0)
   return {actualOfficial:true,foreignDenied:true,posts,cancels,streams,realProvider:0,device:0}
  }
  assert.ok(await within(runtime.dispatch(b)),JSON.stringify(runtime.report()))
  const done=await within(runtime.result(b));assert.ok(done&&done.sessionId===sid&&done.revision===2&&done.text===answer+2)
  assert.equal(await runtime.result(b),null);assert.equal(await runtime.result(a),null)
  if(kind==='held'){
   assert.equal(await oldResult,null);assert.equal(cancels,1);assert.equal(oldClosed,true)
   assert.ok(events.some(e=>e.type==='turn/end'&&e.turn===1&&e.reason==='aborted'))
   assert.deepEqual(sent[1].messages,[{role:'user',content:[...text(first),...text(second)]}])
  }else{
   assert.equal(cancels,0);assert.deepEqual(sent[1].messages,[{role:'user',content:text(first)},{role:'assistant',content:text(answer+1)},{role:'user',content:text(second)}])
  }
  assert.equal(posts,2);assert.equal(tools,0);assert.equal(runtime.report().accepted,2);assert.equal(runtime.report().attempts,2)
  return {actualOfficial:true,distinctFixtureAudioFinals:2,sameOfficialSession:true,posts,cancels,streams,knownOldTerminal:true,
    latestPublished:true,oldLatePublished:false,terminalTurns:events.filter(e=>e.type==='turn/end').length,realProvider:0,device:0}
 } catch(error){
  const l=leaseFor(sid)
  console.error({kind,posts,streams,cancels,events,report:runtime?.report(),lease:l&&{prepared:l.prepared,streamed:l.streamed,wirePrepared:l.wirePrepared,posts:l.posts,requestGate:l.requestGate,streamGate:l.streamGate,revoked:l.revoked,terminal:l.terminal}})
  throw error
 } finally {
  runtime?.close();parent.abort();fence?.dispose();globalThis.fetch=priorFetch
  for(const s of sockets)s.destroy();await new Promise(resolve=>server.close(resolve));await ctx.fiber.dispose()
  assert.equal(external,0);assert.equal(blockCount(),0)
 }
}
if(process.env.KOUWEN_JOINED_PIPE==='1'){
 // Explicit synthetic-only stdin fixture, not a user input interface.
 const lines=createInterface({input:process.stdin,crlfDelay:Infinity}),it=lines[Symbol.asyncIterator]()
 const pipe={take:async()=>{const n=await it.next();assert.ok(!n.done&&Buffer.byteLength(n.value)<=24576);return JSON.parse(n.value)},
  emit:r=>console.log(JSON.stringify(r))}
 try{pipe.emit({...await exercise('joined',pipe),blockedExternal:0})}finally{lines.close();process.stdin.destroy()}
}else for(const kind of ['held','settled','foreign','tamper','stop','onset'])console.log(JSON.stringify({variant:kind,...await exercise(kind),blockedExternal:0}))
