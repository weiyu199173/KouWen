// Actual official alpha.1 Cordis and Loader in an isolated public-module
// fixture. No real official App/task/API/device. Verify reuse of the same
// loaded P7 namespace and exact global fence restoration across two slots.
import assert from 'node:assert/strict'
import {readFile,realpath,mkdir,mkdtemp,writeFile,rm} from 'node:fs/promises'
import {isAbsolute,join} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createHash,createHmac} from 'node:crypto'
import * as carrier from './joint-carrier.mjs'
import {originalP7,startOriginalSlot} from './joint-carrier.mjs'
import {grant,signGrant,PROVIDER,MODEL} from './contract.mjs'
const [modules]=process.argv.slice(2)
assert.equal(process.argv.length,3);assert.ok(isAbsolute(modules)&&await realpath(modules)===modules)
async function mod(name,sha){
  const path=join(modules,'@deepseek-ai',name,'lib/index.js')
  assert.equal(await realpath(path),path)
  assert.equal(createHash('sha256').update(await readFile(path)).digest('hex'),sha)
  return pathToFileURL(path).href
}
const {Context}=await import(await mod('cordis','e1c06fb64e717b9f8969313879f4396bcbc2bc34a8279e617106f05cc4ed2a0b'))
const {default:Loader}=await import(await mod('cordis-plugin-loader','fe8ee29a990bf89af0bafc64e37d3a3a25fc94ab6bfcb7837306071d0c59b508'))
const {default:Registry}=await import(pathToFileURL(join(modules,'@deepseek-ai','dsh-deepseek-llm-api-extensions','lib/index.js')))
const ctx=new Context()
const savedFetch=globalThis.fetch
let reads=0
globalThis.fetch=()=>{reads++;throw Error('external/network forbidden')}
const fakeFetch=globalThis.fetch
let first,second,joint,readyCallbacks=false,fixtureRoot
try{
  await ctx.plugin(Loader,{baseUrl:pathToFileURL(join(modules,'fixture.mjs')).href}).await()
  await ctx.plugin(Registry).await()
  ctx.provide('appReady',{onReady(fn){if(readyCallbacks)queueMicrotask(()=>void fn());return ()=>{}}})
  let fakeSession=null
  ctx.provide('sessionController',{
    async state(r){assert.equal(r.sessionId,fakeSession?.session);return {active:true,running:false,queue:[],pendingInput:[],cursor:5}},
    async events(r){assert.equal(r.address.sessionId,fakeSession?.session);return {hasMore:false,records:fakeSession.records}}
  })
  for(const key of ['workspaceRegistry','agents','llm','tools','deepseekAuth'])ctx.provide(key,{})
  // This fixture has no real commands/owner; loading the exact official
  // memory bundle must remain dormant while exposing the pinned root API.
  ctx.provide('commands',{})
  const mid=await ctx.loader.create({id:'kouwen-memory-commands',name:'@kouwen/dsh-memory-commands',config:{}})
  await ctx.loader.await()
  const memory=carrier.originalMemoryModule(ctx)
  assert.equal(memory.ns,ctx.loader.resolve(mid).moduleNamespace)
  assert.equal(memory.current(),true)
  const id=await ctx.loader.create({id:'kouwen-companion-bridge',name:'@kouwen/dsh-companion-bridge',config:{}})
  await ctx.loader.await()
  const namespace=ctx.loader.resolve(id).moduleNamespace,original=originalP7(ctx)
  assert.equal(original.fn,namespace.apply)
  assert.equal(globalThis.fetch,fakeFetch) // ordinary original bundle unpaired
  first=await startOriginalSlot(ctx,original,{id:'1'.repeat(32),secret:'a'.repeat(64)},false)
  assert.notEqual(globalThis.fetch,fakeFetch)
  assert.equal(await first.retire(),true);first=null
  assert.equal(globalThis.fetch,fakeFetch)
  second=await startOriginalSlot(ctx,original,{id:'2'.repeat(32),secret:'b'.repeat(64)},true)
  assert.notEqual(globalThis.fetch,fakeFetch)
  assert.equal(await second.retire(),true);second=null
  assert.equal(globalThis.fetch,fakeFetch)
  assert.equal(reads,0)
  for(const k of ['DSH_KOUWEN_PAIR_ID','DSH_KOUWEN_PAIR_SECRET','DSH_KOUWEN_VOICE_PREVIEW'])assert.equal(process.env[k],undefined)
  // Actual new carrier apply, real Loader + real child P7 fibers. AppReady,
  // first official durable events and local prior receipt are explicit
  // controlled substitutes; there is never an actual task/provider here.
  const runtime=process.env.XDG_RUNTIME_DIR
  fixtureRoot=await mkdtemp(join(runtime,'joint-carrier-'))
  const priorRuntime=process.env.XDG_RUNTIME_DIR
  process.env.XDG_RUNTIME_DIR=fixtureRoot
  const textroot=join(fixtureRoot,'kouwen-dsh-'+'1'.repeat(32))
  const voiceroot=join(fixtureRoot,'kouwen-dsh-'+'2'.repeat(32))
  for(const p of [textroot,voiceroot])await mkdir(p,{mode:0o700})
  const epoch='3'.repeat(32),deadline=Date.now()+30000,text='synthetic goal',secret='a'.repeat(64)
  const vars={DSH_KOUWEN_JOINT_EPOCH:epoch,DSH_KOUWEN_JOINT_TEXT_ID:'1'.repeat(32),DSH_KOUWEN_JOINT_TEXT_SECRET:secret,
    DSH_KOUWEN_JOINT_VOICE_ID:'2'.repeat(32),DSH_KOUWEN_JOINT_VOICE_SECRET:'b'.repeat(64),DSH_KOUWEN_JOINT_DEADLINE:String(deadline)}
  for(const [k,v] of Object.entries(vars))process.env[k]=v
  const mac=(s,values)=>createHmac('sha256',Buffer.from(s,'hex')).update(JSON.stringify(values)).digest('hex')
  async function readEventually(path){
    for(let i=0;i<100;i++){
      try{return JSON.parse(await readFile(path,'utf8'))}catch(e){if(e.code!=='ENOENT')throw e}
      await new Promise(r=>setTimeout(r,30))
    }
    throw Error('controlled carrier did not report readiness')
  }
  readyCallbacks=true
  joint=ctx.plugin(carrier);await joint.await()
  const status=await readEventually(join(textroot,'joint-ready.json'))
  assert.equal(status.proof,mac(secret,[status.kind,status.epoch,status.textPair,status.voicePair,status.deadline]))
  assert.equal(status.epoch,epoch);assert.equal(status.deadline,deadline)
  assert.notEqual(globalThis.fetch,fakeFetch)
  const previousFetch=globalThis.fetch
  const g=grant({nonce:'4'.repeat(64),taskId:'5'.repeat(32),revision:1,requestId:'6'.repeat(24),expiresAtMs:Date.now()+20000,
    goalHash:createHash('sha256').update(text).digest('hex'),provider:PROVIDER,model:MODEL,maxTokens:1024,reasoningEffort:'off'})
  const session='session-'+'7'.repeat(32)
  fakeSession={session,records:[
    {type:'turn/start',data:{turn:1}},
    {type:'user/message',data:{source:{kind:'user',rpcId:g.requestId},content:[{type:'text',text}]}},
    {type:'step/start',data:{turn:1,step:1}},
    {type:'assistant/message',data:{turn:1,message:{role:'assistant',source:{kind:'model',provider:PROVIDER,model:MODEL}}}},
    {type:'turn/end',data:{turn:1,reason:{kind:'completed'}}}
  ].map((e,i)=>({type:'event',event:{...e,seq:i+1}}))}
  const oldArm={...g,mac:signGrant(secret,g)}
  const handoff={kind:'kouwen-joint-text-complete-v1',epoch,textPair:status.textPair,voicePair:status.voicePair,
    taskId:g.taskId,revision:g.revision,requestId:g.requestId,sessionId:session}
  handoff.proof=mac(secret,Object.values(handoff))
  await writeFile(join(textroot,'grant.json'),JSON.stringify(oldArm),{flag:'wx',mode:0o600})
  await writeFile(join(textroot,'used-'+g.nonce),'',{flag:'wx',mode:0o600})
  await writeFile(join(textroot,'joint-handoff.json'),JSON.stringify(handoff),{flag:'wx',mode:0o600})
  // Voice provider deliberately absent: original actual P7 status false is
  // the truthful preflight; no capture/ASR or model can start from this test.
  const voice=await readEventually(join(voiceroot,'speech-provider-status.json'))
  assert.equal(voice.ready,false);assert.equal(voice.proof,mac('b'.repeat(64),['kouwen-speech-provider-status-v1',false]))
  assert.notEqual(globalThis.fetch,previousFetch)
  await joint.dispose();joint=null;await new Promise(r=>setTimeout(r,30))
  assert.equal(globalThis.fetch,fakeFetch);assert.equal(reads,0)
  for(const k of Object.keys(vars))assert.equal(process.env[k],undefined)
  process.env.XDG_RUNTIME_DIR=priorRuntime
  console.log(JSON.stringify({actualCordis:true,actualLoader:true,sameOriginalP7Namespace:true,sequentialSlots:true,carrierActualApply:true,signedReady:true,voicePreflightFalse:true,
    exactRestore:true,unpairedNoop:true,realProvider:0,device:0,actualOfficialTask:0}))
}finally{
  if(joint)await joint.dispose()
  if(fixtureRoot)await rm(fixtureRoot,{recursive:true,force:true})
  if(first)await first.retire()
  if(second)await second.retire()
  await ctx.fiber.dispose();globalThis.fetch=savedFetch
}
