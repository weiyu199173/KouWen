// Physical paired protocol fixture, not the official Schedule runtime.
// Fictional storage/Agent service shapes; no real schedule, API or devices.
import assert from 'node:assert/strict'
import {writeFileSync,existsSync,realpathSync} from 'node:fs'
import {join,basename} from 'node:path'
import {createHmac} from 'node:crypto'
import {createRequire,syncBuiltinESMExports} from 'node:module'
const [root]=process.argv.slice(2),key=process.env.FICTIONAL_ROOT_TEST_SECRET
assert.ok(root&&realpathSync(root)===root&&/^[a-f0-9]{64}$/.test(key))
const req=createRequire(import.meta.url),net=req('node:net'),dns=req('node:dns'),tls=req('node:tls'),dgram=req('node:dgram'),cp=req('node:child_process')
const deny=()=>{throw Error('fixture external operation denied')}
const connect=net.Socket.prototype.connect
net.Socket.prototype.connect=function(...args){
  if(args[0]?.path!==join(root,'schedule-owner.sock')&&(!Array.isArray(args[0])||args[0][0]?.path!==join(root,'schedule-owner.sock')))return deny()
  return connect.apply(this,args)
}
net.Server.prototype.listen=deny;tls.connect=deny;dgram.createSocket=deny;globalThis.fetch=deny
for(const d of [dns,dns.promises])for(const k of Object.keys(d))if((k==='lookup'||k==='lookupService'||k.startsWith('resolve')||k==='reverse')&&typeof d[k]==='function')d[k]=deny
for(const k of ['spawn','spawnSync','exec','execSync','execFile','execFileSync','fork'])cp[k]=deny
syncBuiltinESMExports()
const {apply,PRESET}=await import('./index.mjs')
const {apply:guard}=await import('./guard.mjs')
const services=new Map(),listeners=new Map(),workspace={id:'fictional-workspace',sessionIds:[]},agents=new Map(),events=[]
let row=null,receipt=null,agent=null,requested=false
const schedule={
  async create(p,id){
    assert.equal(p.target.sessionId,id)
    row={id:'schedule-'+'1'.repeat(32),kind:'at',target:p.target,title:p.title,prompt:p.prompt,scheduledAt:p.timing.at,status:'active',
      involvedSessionIds:[id],createdAt:new Date().toISOString(),updatedAt:new Date().toISOString()}
    return {...row}
  },
  async view({id}){assert.equal(id,row.id);return {...row}},
  async history({id,limit}){assert.equal(id,row.id);assert.equal(limit,1);return {id,records:receipt?[receipt]:[]}},
  async edit(x,id){assert.equal(id,row.target.sessionId);assert.equal(x.id,row.id);assert.equal(x.expectedUpdatedAt,row.updatedAt)
    assert.deepEqual(x.patch,{active:false});row={...row,status:'paused'};return {...row}}
}
const registry={presetForSession:s=>s===agent?.session?PRESET:'ordinary'}
const controller={async create({workspaceId,sessionId,agentPreset}){
  assert.equal(workspaceId,workspace.id);assert.equal(agentPreset,PRESET)
  const session={id:sessionId,seq:0,snapshotEvents:n=>events.slice(n)}
  agent={session,status:'idle',ctx:{tools:{guard:()=>()=>{}}},cancel(){writeFileSync(join(root,'fixture-cancelled'),'',{flag:'wx',mode:0o600})}}
  agents.set(sessionId,agent);workspace.sessionIds.push(sessionId)
  return {sessionId,agentPreset}
},async resolveAgent(id){return {agent:agents.get(id)}}}
for(const [k,v] of Object.entries({schedule,sessionController:controller,agentPresets:registry,agents:{get:id=>agents.get(id)},workspaceRegistry:{create:async()=>workspace}}))services.set(k,v)
const ctx={agentPresets:registry,get:k=>services.get(k),provide:(k,v)=>services.set(k,v),
  on(k,fn){let l=listeners.get(k)??[];l.push(fn);listeners.set(k,l);return ()=>{const n=l.indexOf(fn);if(n>=0)l.splice(n,1)}},effect(){}}
const scoped=[];guard({...ctx,on(k,f){scoped.push(f)}});apply(ctx)
const carrier=ctx.get('kouwenDotSchedule').connectOwner({root,secret:key,workspace:'fictional',ownerCurrent:()=>true})
assert.ok(carrier)
const proof=createHmac('sha256',Buffer.from(key,'hex')).update(JSON.stringify(['kouwen-ordinary-ready-v1',basename(root)])).digest('hex')
writeFileSync(join(root,'ordinary-ready.json'),JSON.stringify({kind:'ordinary-ready',proof}),{flag:'wx',mode:0o600})
setInterval(()=>{
  carrier.poll()
  // Test driver supplies a synthetic original official delivery, not a timer
  // or real user operation. It gets permission only from the actual port.
  if(row?.status==='active'&&!requested&&existsSync(join(root,'fixture-deliver'))){
    requested=true;agent.status='running'
    const at=row.scheduledAt,mid='fictional-message'
    receipt={messageId:mid,targetSessionId:row.target.sessionId,scheduledAt:at,deliveredAt:new Date().toISOString(),prompt:row.prompt}
    const {prompt,...lastDelivery}=receipt;row={...row,status:'ended',lastDelivery}
    const m={id:mid,source:{kind:'schedule'},content:[{type:'text',text:['[SCHEDULE REMINDER]','This is a scheduled message from the user','schedule_id_json: '+JSON.stringify(row.id),'occurrence_at: '+at,'reminder_prompt_json: '+JSON.stringify(row.prompt)].join('\n')}]}
    events.push({seq:0,type:'turn/start',data:{turn:1}})
    const p={agent,turn:1,step:1,signal:new AbortController().signal,messages:[m]}
    void listeners.get('agent/pre-step')[0](p,async()=>scoped[0](p,()=>true)).then(ok=>{
      if(ok===true){events.push({seq:1,type:'user/message',data:{turn:1,id:mid,source:{kind:'schedule'}}});writeFileSync(join(root,'fixture-admitted'),'',{flag:'wx',mode:0o600})}
    })
  }
},30)
