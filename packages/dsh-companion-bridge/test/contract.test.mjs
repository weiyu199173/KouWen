import test from 'node:test'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {grant,goal,addLease,live,streamAllowed,streamDenial,actualText,retire,leaseFor,PROVIDER,MODEL,PERSONA,MAX_TOKENS} from '../contract.mjs'
import {apply as requestFence} from '../request-fence.mjs'
import {routeChecker} from '../index.mjs'
const nonce='1'.repeat(64), taskId='2'.repeat(32), requestId='3'.repeat(24),text='一个虚构文字任务'
const raw=()=>({nonce,taskId,requestId,revision:1,expiresAtMs:Date.now()+30000,goalHash:createHash('sha256').update(text).digest('hex'),
  provider:PROVIDER,model:MODEL,maxTokens:MAX_TOKENS,reasoningEffort:'off'})
const wire={kind:'goal',nonce,taskId,revision:1,requestId,goal:text}
const id=n=>'session-'+String(n).repeat(32)
const l=n=>addLease(id(n),grant(raw()),text,async()=>true)
const request=lease=>({sessionId:lease.id,provider:PROVIDER,model:MODEL,maxTokens:MAX_TOKENS,reasoningEffort:'off',signal:{aborted:false},
  messages:[{role:'system',content:[{type:'text',text:PERSONA}]},{role:'user',content:[{type:'text',text}]}]})
test('current exact user goal, bounded grant and no hidden fields',()=>{
  const g=grant(raw());assert.equal(goal(g,wire),text)
  for(const changes of [{revision:2},{maxTokens:4096},{provider:'account'},{extra:1},{expiresAtMs:Date.now()+100000}])
    assert.equal(grant({...raw(),...changes}),null)
  assert.equal(goal(g,{...wire,goal:'different'}),null)
  assert.equal(goal(g,{...wire,nonce:'9'.repeat(64)}),null)
})
test('zero tools, one text request, no previous context',()=>{
  const a=l(4);a.ready=a.accepted=true;a.prepared=1
  assert.equal(streamAllowed(a,request(a)),true)
  // Actual official 0.4-alpha.1 zero-tool snapshot is not an array.
  assert.equal(streamAllowed(a,{...request(a),toolHistory:{tools:[],updates:[]}}),true)
  for(const history of [{tools:[{}],updates:[]},{tools:[],updates:[{}]},
    {tools:[],updates:[],extra:[]},{tools:[]},{updates:[]},Object.create({tools:[],updates:[]}),
    {tools:[],updates:Object.assign([],{extraneous:true})}])
    assert.equal(streamDenial(a,{...request(a),toolHistory:history}),'tool_history_denied')
  for(const changes of [{tools:[{name:'read'}]},{tools:undefined},{toolHistory:[{}]},
    {messages:[...request(a).messages,{role:'user',content:[{type:'text',text:'extra'}]}]},
    {messages:[{role:'system',content:[{type:'text',text:'runtime context'}]},...request(a).messages]},
    {maxTokens:2048},{purpose:'title'},{system:'extra'}])assert.equal(streamAllowed(a,{...request(a),...changes}),false)
  a.streamed=1;assert.equal(streamAllowed(a,request(a)),false)
})
test('preset reserves once before await and clamps without changing official selection',async()=>{
  const a=l(5);a.accepted=true;let requestHook
  requestFence({on:(name,fn)=>{if(name==='agent/request')requestHook=fn}})
  const ev={agent:{session:{id:a.id}},signal:{aborted:false}}
  const base={provider:PROVIDER,model:MODEL,reasoningEffort:'off',maxTokens:8192}
  assert.equal((await requestHook(ev,async()=>base)).maxTokens,1024)
  assert.equal(a.requestGate,'admitted')
  await assert.rejects(()=>requestHook(ev,async()=>base))
  assert.throws(()=>addLease(a.id,grant(raw()),text,async()=>true))
  retire(a);assert.equal(live(a),false)
  assert.equal(leaseFor(a.id).goal,null)
})
test('actual public model text only, no hidden or tool content',()=>{
  const m={role:'assistant',source:{kind:'model',provider:PROVIDER,model:MODEL},content:[{type:'text',text:'真实可核文字'}]}
  assert.equal(actualText(m),'真实可核文字')
  assert.equal(actualText({...m,content:[{type:'reasoning',text:'private'}]}),null)
})
test('official API-key route metadata only, never resolve credentials',async()=>{
  const ctx={deepseekAuth:{routeKind:()=> 'api-key',candidates:req=>{
    assert.deepEqual(req.accepts,['api-key'])
    assert.equal(req.destination.url,'https://api.deepseek.com/anthropic/v1/messages')
    return [{kind:'api-key',endpoint:req.destination.url,configured:async()=>true,resolve:()=>assert.fail('Do not read credential')}]
  }}}
  assert.equal(await routeChecker(ctx)(),true)
  ctx.deepseekAuth.routeKind=()=> 'account'
  assert.equal(await routeChecker(ctx)(),false)
})

test('official request denial reports fixed reason before LLM hook without model data',async()=>{
  const a=l(7);a.accepted=true;let hook
  requestFence({on:(name,fn)=>{if(name==='agent/request')hook=fn}})
  await assert.rejects(()=>hook({agent:{session:{id:a.id}},signal:{aborted:false}},async()=>({provider:'synthetic-private-other'})))
  assert.equal(a.prepared,1);assert.equal(a.requestGate,'provider_denied');assert.equal(a.streamGate,'not_reached')
})
