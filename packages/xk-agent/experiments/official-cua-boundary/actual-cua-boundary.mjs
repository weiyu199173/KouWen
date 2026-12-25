// Public official CUA client and locked official ToolsService; no platform helper,
// screen, real input, credentials, network, model, or personal profile.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { PassThrough } from 'node:stream'
import { createHash } from 'node:crypto'
import { readFileSync, realpathSync } from 'node:fs'
import { createRequire, syncBuiltinESMExports } from 'node:module'
import { pathToFileURL } from 'node:url'
import path from 'node:path'
import net from 'node:net'
import tls from 'node:tls'
import dns from 'node:dns'
import dgram from 'node:dgram'
import child from 'node:child_process'

const blocked = () => { throw Error('fixture external I/O is prohibited') }
net.Socket.prototype.connect = blocked
net.Server.prototype.listen = blocked
tls.connect = blocked
globalThis.fetch = blocked
dgram.createSocket = blocked
for (const key of ['spawn', 'spawnSync', 'exec', 'execSync', 'execFile', 'execFileSync', 'fork']) child[key] = blocked
for (const key of Object.keys(dns).filter(k => k.startsWith('resolve') || ['lookup','lookupService','reverse'].includes(k))) {
  if (typeof dns[key] === 'function') dns[key] = blocked
  if (typeof dns.promises[key] === 'function') dns.promises[key] = blocked
}
syncBuiltinESMExports()

const kit = realpathSync(process.env.KOUWEN_OFFICIAL_ALPHA_KIT)
const src = realpathSync(process.env.KOUWEN_OFFICIAL_CUA_NATIVE_CLIENT)
const bytes = readFileSync(src)
const blob = createHash('sha1').update('blob '+bytes.length+'\0').update(bytes).digest('hex')
assert.equal(blob, 'e8c8e4dc630d0ab96bfe086f658a8fe91d5c4d87')
const pkgRequire = createRequire(path.join(kit,'package.json'))
for (const name of ['dsh-tools','dsh-agent-loop-testkit']) {
  const manifest=JSON.parse(readFileSync(path.join(kit,'node_modules/@deepseek-ai',name,'package.json')))
  assert.equal(manifest.version,'0.4.0-alpha.1')
}
const load = async name => import(pathToFileURL(pkgRequire.resolve(name)).href)
const { NativeClient } = await import(pathToFileURL(src).href)
const config = {helperPath:'/fixture/never-executed',cwd:kit,timeoutMs:750,connectTimeoutMs:750,
  screenshotTimeoutMs:750,axTimeoutMs:750,maxRequestBytes:8192,maxResponseBytes:8192,
  graceMs:40,textEventIntervalMs:50,maxClickHoldMs:100}
const type = (e,code) => e?.code === code || e?.errors?.some(x=>type(x,code))
const params = Object.freeze({windowId:'fixture-owned-window',x:1,y:1})
function pipe() {
  const stdin=new PassThrough(), stdout=new PassThrough(), done=Promise.withResolvers()
  let closed=0, effects=0, requests=0
  const frames=[], admitted=Promise.withResolvers()
  let receive=()=>{}, buffered=''
  const send=frame=>stdout.write(JSON.stringify(frame)+'\n')
  stdin.on('data',chunk=>{
    buffered+=chunk.toString('utf8')
    let i
    while((i=buffered.indexOf('\n'))>=0) {
      const frame=JSON.parse(buffered.slice(0,i)); buffered=buffered.slice(i+1)
      frames.push(frame)
      if (frame.method) { ++requests; admitted.resolve(frame) }
      receive(frame)
    }
  })
  const chan={stdin,stdout,done:done.promise,close(){ if(!closed++){done.resolve()} },waitForClose(){return done.promise}}
  const client=new NativeClient({subprocess:{spawn:blocked}},config,()=>chan)
  return {client,frames,admitted:admitted.promise,send,observe(fn){receive=fn},mark(){effects++},
    get effects(){return effects},get requests(){return requests},get closed(){return closed}}
}

test('advisory prepare settlement dispatches: not a permission gate',async()=>{
  const p=pipe()
  let failedObservation=0
  p.observe(f=>{
    if(f.method) p.send({type:'prepare',requestId:f.id,wait:true,pointer:{x:1,y:1,gesture:{kind:'click',count:1,holdMs:0}}})
    else if(f.type==='dispatch'){p.mark();p.send({id:f.id,result:{reported:true}})}
  })
  try{
    // installCua's documented observer catches listener failures; model that
    // catch only. The NativeClient and its real dispatch control are actual.
    const result=await p.client.request('click',params,new AbortController().signal,undefined,async()=>{
      try{throw Error('fixture observer refuses')}catch{failedObservation++}
    })
    assert.deepEqual(result,{reported:true})
    assert.equal(failedObservation,1)
    assert.equal(p.requests,1);assert.equal(p.effects,1)
  }finally{await p.client.dispose()}
  assert.equal(p.client.cleanupSettled,true)
})

test('cancel rejects late helper success but cannot prove no physical effect',async()=>{
  const p=pipe(),stop=new AbortController()
  p.observe(f=>{
    if (f.method) p.mark()
    if(f.type==='cancel')p.send({id:f.id,result:{reported:true}})
  })
  try{
    const result=p.client.request('click',params,stop.signal)
    await p.admitted;stop.abort()
    await assert.rejects(result,e=>type(e,'NATIVE_CANCELLED'))
    assert.equal(p.requests,1);assert.equal(p.effects,1)
    assert.equal(p.frames.filter(f=>f.type==='cancel').length,1)
  }finally{await p.client.dispose()}
})
test('missing cancel ack invalidates helper; no blind repeat',async()=>{
  const p=pipe(),stop=new AbortController()
  try{
    const result=p.client.request('click',params,stop.signal)
    await p.admitted;stop.abort()
    await assert.rejects(result,e=>type(e,'NATIVE_CLEANUP'))
    assert.equal(p.client.disposed,true)
    await assert.rejects(p.client.request('click',params,new AbortController().signal),e=>type(e,'NATIVE_CLOSED'))
    assert.equal(p.requests,1);assert.equal(p.closed,1)
  }finally{await p.client.dispose()}
})

test('actual official tool policy: deny after allow; delayed wrapper requires caller Stop and final gate',async()=>{
  const {Context}=await load('@deepseek-ai/cordis')
  const {MemorySessionDataService,createLiveSession,registerScopedAgent}=await load('@deepseek-ai/dsh-agent-loop-testkit')
  const ctx=new Context()
  const p=pipe()
  p.observe(f=>{if(f.method){p.mark();p.send({id:f.id,result:{reported:true}})}})
  let live=false, held=null, lastCheck=false, policyAllows=0
  try{
    // The normal testkit helper selects persisted storage. This suite needs
    // its official in-memory provider instead, with the same native root.
    for(const name of ['dsh-llm','dsh-session-store']) await ctx.plugin((await load('@deepseek-ai/'+name)).default)
    await ctx.plugin(MemorySessionDataService)
    for(const name of ['dsh-session-projection','dsh-system-prompt','dsh-tools']) await ctx.plugin((await load('@deepseek-ai/'+name)).default)
    await ctx.plugin(await load('@deepseek-ai/dsh-tool-registry-native'))
    await ctx.plugin((await load('@deepseek-ai/dsh-agent')).default)
    const own=await registerScopedAgent(ctx,await createLiveSession(ctx,{id:'fixture-owned-1',meta:{cwd:kit}}))
    const other=await registerScopedAgent(ctx,await createLiveSession(ctx,{id:'fixture-other-1',meta:{cwd:kit}}))
    const name='fixture_boundary_click'
    ctx.tools.register({name,description:'In-memory fixture operation only',parameters:{type:'object',properties:{},additionalProperties:false},
      output:{schema:{type:'object',properties:{reported:{type:'boolean'}},required:['reported'],additionalProperties:false},
        render:(_,v)=>[{type:'text',text:JSON.stringify(v)}]},
      execute:async(_,exec)=>{
        if(lastCheck && !live)throw Error('fixture scope retired at actual receiver')
        return p.client.request('click',params,exec.signal)
      }})
    ctx.on('tools/pre-execute',async(exec,next)=>{
      if(exec.name!==name)return next()
      policyAllows++;return {kind:'allow'}
    },{global:true,prepend:true})
    const raw=Symbol.for('cordis.original')
    const same=agent=>(agent?.[raw]??agent)===(own?.[raw]??own)
    ctx.tools.guard(exec=>exec.name===name && (!live||!same(exec.agent))?'fixture task not current':undefined)
    ctx.on('tools/execute',async(exec,next)=>{
      if(exec.name===name && held){held.enter.resolve();await held.out.promise}
      return next()
    },{global:true,prepend:true})
    let counter=0
    const call=(agent,signal=new AbortController().signal)=>ctx.tools.execute({
      agent,signal,calls:[{type:'tool-call',id:'fixture-call-'+(++counter),name,arguments:'{}'}]})
    const deny=await call(own)
    assert.equal(deny.results[0].result.isError,true)
    live=true
    assert.equal((await call(other)).results[0].result.isError,true)
    assert.equal(p.requests,0)
    assert.equal(policyAllows,2)
    const delay=()=>held={enter:Promise.withResolvers(),out:Promise.withResolvers()}
    let d=delay(),pending=call(own)
    await d.enter.promise;live=false;d.out.resolve()
    assert.equal((await pending).results[0].result.isError,false)
    assert.equal(p.requests,1) // guard by itself cannot serialize later effect
    live=true
    const stop=new AbortController()
    d=delay();pending=call(own,stop.signal)
    await d.enter.promise;live=false;stop.abort();d.out.resolve()
    assert.equal((await pending).results[0].result.isError,true)
    assert.equal(p.requests,1)
    live=true;lastCheck=true
    d=delay();pending=call(own)
    await d.enter.promise;live=false;d.out.resolve()
    assert.equal((await pending).results[0].result.isError,true)
    assert.equal(p.requests,1)
    console.log(JSON.stringify({officialToolsGuard:true,wrongAgentDenied:true,prePolicyAllows:policyAllows,guardOnlyRaceRequests:1,callerAbortAddedRequests:0,lastReceiverCheckAddedRequests:0}))
  }finally{
    held?.out.resolve()
    await p.client.dispose()
    await ctx.fiber.dispose()
  }
})
