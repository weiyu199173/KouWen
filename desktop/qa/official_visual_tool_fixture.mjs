// Exact companion protocol + actual public official ToolsService fixture.
// No production plugin registration, external service, provider, or device.
// The Python owner supplies a trusted memory transport or a private Unix
// socket of the new isolated fixture only. Ordinary P7 never imports this.
import assert from 'node:assert/strict'
import { createRequire,syncBuiltinESMExports } from 'node:module'
import { createHash } from 'node:crypto'
import { readFileSync,realpathSync } from 'node:fs'
import { pathToFileURL } from 'node:url'
import path from 'node:path'
import readline from 'node:readline'
import net from 'node:net'
import tls from 'node:tls'
import dns from 'node:dns'
import dgram from 'node:dgram'
import child from 'node:child_process'
import { signedGrant,readyProof } from '../../packages/dsh-companion-bridge/contract.mjs'
const root=process.argv[2]?realpathSync(process.argv[2]):null
const socketPath=root?path.join(root,'bridge.sock'):null
const deny=()=>{throw Error('external fixture I/O denied')}
const connect=net.Socket.prototype.connect
net.Socket.prototype.connect=function(...args){
  const first=Array.isArray(args[0])?args[0][0]:args[0]
  if(!socketPath||!(first===socketPath||first?.path===socketPath))deny()
  return connect.apply(this,args)
}
net.Server.prototype.listen=deny;tls.connect=deny;globalThis.fetch=deny;dgram.createSocket=deny
for(const k of ['spawn','spawnSync','exec','execSync','execFile','execFileSync','fork'])child[k]=deny
for(const k of Object.keys(dns).filter(k=>k.startsWith('resolve')||['lookup','lookupService','reverse'].includes(k))){
  if(typeof dns[k]==='function')dns[k]=deny
  if(typeof dns.promises[k]==='function')dns.promises[k]=deny
}
syncBuiltinESMExports()
const secret=process.env.KOUWEN_TEST_PAIR_SECRET
// Not a credential; only the isolated fixture's published fake pairing secret.
assert.equal(secret,'a'.repeat(64))
const kit=realpathSync(process.env.KOUWEN_OFFICIAL_ALPHA_KIT)
const req=createRequire(path.join(kit,'package.json'))
const load=async name=>import(pathToFileURL(req.resolve('@deepseek-ai/'+name)).href)
const manifest=JSON.parse(readFileSync(path.join(kit,'node_modules/@deepseek-ai/dsh-tools/package.json')))
assert.equal(manifest.version,'0.4.0-alpha.1')
const stdout=x=>console.log(JSON.stringify(x))
const controls=readline.createInterface({input:process.stdin,crlfDelay:Infinity})
const initial=Promise.withResolvers(),incoming=[],waiting=[]
const push=x=>waiting.length?waiting.shift().resolve(x):incoming.push(x)
const take=()=>incoming.length?Promise.resolve(incoming.shift()):(()=>{const p=Promise.withResolvers();waiting.push(p);return p.promise})()
const controlInbox=[],controlWait=[]
const ctrlPush=x=>controlWait.length?controlWait.shift().resolve(x):controlInbox.push(x)
const ctrlTake=()=>controlInbox.length?Promise.resolve(controlInbox.shift()):(()=>{const p=Promise.withResolvers();controlWait.push(p);return p.promise})()
controls.on('line',line=>{
  const m=JSON.parse(line)
  if(m.kind==='arm'){assert.equal(root,null);initial.resolve(m.arm)}
  else if(m.kind==='host-frame'){assert.equal(root,null);push(m.frame)}
  else ctrlPush(m)
})
let socket=null,closed=false
controls.once('close',()=>{closed=true;push(null);ctrlPush({kind:'quit'})})
let arm
if(root){
  const deadline=Date.now()+8000
  while(Date.now()<deadline){
    try{arm=JSON.parse(readFileSync(path.join(root,'grant.json')));break}catch{await new Promise(r=>setTimeout(r,40))}
  }
  assert.ok(arm)
  socket=net.createConnection({path:socketPath})
  let buffer=''
  socket.on('data',chunk=>{buffer+=chunk.toString('utf8');let i;while((i=buffer.indexOf('\n'))>=0){push(JSON.parse(buffer.slice(0,i)));buffer=buffer.slice(i+1)}})
  socket.once('close',()=>{closed=true;push(null);ctrlPush({kind:'quit'})})
}else arm=await initial.promise
const grant=signedGrant(arm,secret);assert.ok(grant)
const send=frame=>{
  if(closed)throw Error('fixture pair retired')
  if(socket)socket.write(JSON.stringify(frame)+'\n')
  else stdout({kind:'peer-frame',frame})
}
const common={taskId:grant.taskId,revision:grant.revision,requestId:grant.requestId}
send({kind:'ready',...common,nonce:grant.nonce,protocol:'kouwen-text-v2',proof:readyProof(secret,grant)})
const goal=await take()
assert.deepEqual({...goal,goal:undefined},{kind:'goal',...common,nonce:grant.nonce,goal:undefined})
assert.equal(createHash('sha256').update(goal.goal).digest('hex'),grant.goalHash)
const sessionId='session-'+'4'.repeat(32),identity={...common,sessionId,epoch:grant.nonce}
const matches=m=>m&&Object.entries(identity).every(([k,v])=>m[k]===v)
const {Context}=await load('cordis')
const {MemorySessionDataService,createLiveSession,registerScopedAgent}=await load('dsh-agent-loop-testkit')
const ctx=new Context()
const stop=new AbortController()
let cap=null,used=false,callResult=null
try{
  for(const name of ['dsh-llm','dsh-session-store'])await ctx.plugin((await load(name)).default)
  await ctx.plugin(MemorySessionDataService)
  for(const name of ['dsh-session-projection','dsh-system-prompt','dsh-tools'])await ctx.plugin((await load(name)).default)
  await ctx.plugin(await load('dsh-tool-registry-native'))
  await ctx.plugin((await load('dsh-agent')).default)
  const agent=await registerScopedAgent(ctx,await createLiveSession(ctx,{id:sessionId,meta:{cwd:kit}}))
  const name='fixture_exact_owned_window_click',callId='b'.repeat(24)
  const raw=Symbol.for('cordis.original')
  const own=x=>(x?.[raw]??x)===(agent?.[raw]??agent)
  const valid=()=>!closed&&!stop.signal.aborted&&cap!==null&&!used
  ctx.tools.register({name,description:'Synthetic approved owned-window operation, never physical input',
    parameters:{type:'object',properties:{x:{type:'integer'},y:{type:'integer'}},required:['x','y'],additionalProperties:false},
    output:{schema:{type:'object',properties:{outcome:{type:'string'},readbackAvailable:{type:'boolean'},sourceClosed:{type:'boolean'},goalVerified:{type:'boolean'}},required:['outcome','readbackAvailable','sourceClosed','goalVerified'],additionalProperties:false},
      render:(_,v)=>[{type:'text',text:JSON.stringify(v)}]},
    execute:async(args,exec)=>{
      assert.ok(own(exec.agent)&&valid()&&!exec.signal.aborted&&exec.callId===callId)
      used=true
      const cancel=()=>{if(!closed)send({kind:'visual-cancel',...identity,callId})}
      exec.signal.addEventListener('abort',cancel,{once:true})
      try{
        send({kind:'visual-click',...identity,callId,proof:cap,
          decision:JSON.stringify({action:'click',x:args.x,y:args.y,evidence:'synthetic approved target',expected:'local fixture change'})})
        const r=await take()
        assert.ok(matches(r)&&r.kind==='visual-result'&&r.callId===callId&&r.goalVerified===false)
        assert.ok(['unverified','input_outcome_unknown','stopped','stale_review','pending_previous_input','interrupted'].includes(r.outcome))
        const v={outcome:r.outcome,readbackAvailable:r.readbackAvailable,sourceClosed:r.sourceClosed,goalVerified:false}
        callResult=v
        return v
      }finally{exec.signal.removeEventListener('abort',cancel)}
    }})
  ctx.tools.guard(exec=>exec.name===name&&(!own(exec.agent)||!valid())?'No current explicitly granted fixture scope':undefined)
  ctx.on('tools/pre-execute',async(exec,next)=>exec.name===name?{kind:'allow'}:next(),{global:true,prepend:true})
  send({kind:'session',...common,sessionId})
  for(const stage of ['input_accepted','model_step'])send({kind:'progress',...common,sessionId,stage})
  stdout({kind:'fixture-ready'})
  let running=null
  while(!closed){
    const cmd=await ctrlTake()
    if(cmd.kind==='quit')break
    if(cmd.kind==='status'){
      assert.equal(running,null)
      send({kind:'visual-status',...identity})
      const r=await take();assert.ok(matches(r)&&r.kind==='visual-status')
      cap=r.ready===true&&typeof r.proof==='string'&&/^[a-f0-9]{32}$/.test(r.proof)?r.proof:null
      stdout({kind:'fixture-status',ready:cap!==null})
    }else if(cmd.kind==='invoke'){
      assert.equal(running,null)
      running=ctx.tools.execute({agent,signal:stop.signal,calls:[{type:'tool-call',id:callId,name,arguments:'{"x":7,"y":5}'}]}).then(result=>{
        stdout({kind:'fixture-tool-result',error:result.results[0].result.isError,used,aborted:stop.signal.aborted,result:callResult})
      })
    }else if(cmd.kind==='abort')stop.abort()
    else throw Error('unknown fixture command')
  }
  if(running){stop.abort();await running}
}finally{controls.close();if(socket)socket.destroy();await ctx.fiber.dispose()}
