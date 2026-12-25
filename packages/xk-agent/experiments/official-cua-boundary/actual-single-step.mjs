// Fixture only. Inherited stdio owned by the Python test, never production
// pair / credential / network / model. Actual official ToolsService/Agent scope.
import assert from 'node:assert/strict'
import { createRequire, syncBuiltinESMExports } from 'node:module'
import { realpathSync } from 'node:fs'
import { pathToFileURL } from 'node:url'
import path from 'node:path'
import net from 'node:net'
import tls from 'node:tls'
import dns from 'node:dns'
import dgram from 'node:dgram'
import child from 'node:child_process'
import readline from 'node:readline'
const deny=()=>{throw Error('external fixture I/O denied')}
net.Socket.prototype.connect=deny;net.Server.prototype.listen=deny;tls.connect=deny
globalThis.fetch=deny;dgram.createSocket=deny
for(const k of ['spawn','spawnSync','exec','execSync','execFile','execFileSync','fork'])child[k]=deny
for(const k of Object.keys(dns).filter(k=>k.startsWith('resolve')||['lookup','lookupService','reverse'].includes(k))){
  if(typeof dns[k]==='function')dns[k]=deny
  if(typeof dns.promises[k]==='function')dns.promises[k]=deny
}
syncBuiltinESMExports()
const kit=realpathSync(process.env.KOUWEN_OFFICIAL_ALPHA_KIT)
const req=createRequire(path.join(kit,'package.json'))
const load=async name=>import(pathToFileURL(req.resolve('@deepseek-ai/'+name)).href)
const lines=readline.createInterface({input:process.stdin,crlfDelay:Infinity})
let grant=await new Promise(resolve=>lines.once('line',x=>resolve(JSON.parse(x))))
assert.deepEqual(Object.keys(grant).sort(),['mode','nonce','revision','sessionId','taskId'].sort())
assert.match(grant.taskId,/^[a-f0-9]{32}$/);assert.equal(grant.revision,1)
assert.match(grant.nonce,/^[a-f0-9]{32}$/);assert.match(grant.sessionId,/^fixture-[a-f0-9]{32}$/)
assert.ok(['step','foreign'].includes(grant.mode))
const id={taskId:grant.taskId,revision:grant.revision,sessionId:grant.sessionId,nonce:grant.nonce,callId:'fixture-owned-call'}
const emit=(kind,fields={})=>console.log(JSON.stringify({kind,...id,...fields}))
const matches=m=>Object.entries(id).every(([k,v])=>m[k]===v)
const stop=new AbortController(),answer=Promise.withResolvers()
let invoked=false
lines.on('line',line=>{
  const m=JSON.parse(line);assert.ok(matches(m))
  if(m.kind==='abort')stop.abort()
  else if(m.kind==='settled')answer.resolve(m.outcome)
  else throw Error('invalid fixture frame')
})
lines.once('close',()=>{stop.abort();if(invoked)answer.resolve('stopped')})
const {Context}=await load('cordis')
const {MemorySessionDataService,createLiveSession,registerScopedAgent}=await load('dsh-agent-loop-testkit')
const ctx=new Context()
try{
  for(const name of ['dsh-llm','dsh-session-store'])await ctx.plugin((await load(name)).default)
  await ctx.plugin(MemorySessionDataService)
  for(const name of ['dsh-session-projection','dsh-system-prompt','dsh-tools'])await ctx.plugin((await load(name)).default)
  await ctx.plugin(await load('dsh-tool-registry-native'))
  await ctx.plugin((await load('dsh-agent')).default)
  const own=await registerScopedAgent(ctx,await createLiveSession(ctx,{id:grant.sessionId,meta:{cwd:kit}}))
  const foreign=await registerScopedAgent(ctx,await createLiveSession(ctx,{id:'fixture-foreign',meta:{cwd:kit}}))
  const name='fixture_one_bound_click'
  const raw=Symbol.for('cordis.original')
  const same=a=>(a?.[raw]??a)===(own?.[raw]??own)
  const shape={type:'object',properties:{x:{type:'integer'},y:{type:'integer'}},required:['x','y'],additionalProperties:false}
  ctx.tools.register({name,description:'Synthetic owned-window click only',parameters:shape,
    output:{schema:{type:'string'},render:(_,value)=>[{type:'text',text:value}]},
    execute:async(args,exec)=>{
      assert.ok(same(exec.agent));assert.equal(exec.callId,id.callId)
      assert.equal(exec.signal.aborted,false);assert.equal(invoked,false);invoked=true
      const cancel=()=>emit('cancel')
      exec.signal.addEventListener('abort',cancel,{once:true})
      try{
        emit('invoke',{decision:JSON.stringify({action:'click',x:args.x,y:args.y,evidence:'fixture control',expected:'fixture local change'})})
        return await answer.promise
      }finally{exec.signal.removeEventListener('abort',cancel)}
    }})
  ctx.on('tools/pre-execute',async(exec,next)=>exec.name===name?{kind:'allow'}:next(),{global:true,prepend:true})
  ctx.tools.guard(exec=>exec.name===name&&(!same(exec.agent)||stop.signal.aborted||invoked)?'fixture pair not current':undefined)
  const result=await ctx.tools.execute({agent:grant.mode==='foreign'?foreign:own,signal:stop.signal,
    calls:[{type:'tool-call',id:id.callId,name,arguments:'{"x":7,"y":5}'}]})
  emit('finished',{invoked,error:result.results[0].result.isError,aborted:stop.signal.aborted})
}finally{
  lines.close()
  await ctx.fiber.dispose()
}
