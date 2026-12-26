import test from 'node:test'
import assert from 'node:assert/strict'
import {createHmac,createHash} from 'node:crypto'
import {grant,signGrant,PROVIDER,MODEL} from '../contract.mjs'
import {handoffAllowed,exactOfficialCompletion} from '../joint-carrier.mjs'
const text='fictional goal'
function fixture(){
  const scope={epoch:'3'.repeat(32),text:{id:'1'.repeat(32),secret:'a'.repeat(64)},
    voice:{id:'2'.repeat(32),secret:'b'.repeat(64)},deadline:Date.now()+30000}
  const g=grant({nonce:'4'.repeat(64),taskId:'5'.repeat(32),revision:1,requestId:'6'.repeat(24),
    expiresAtMs:Date.now()+20000,goalHash:createHash('sha256').update(text).digest('hex'),provider:PROVIDER,
    model:MODEL,maxTokens:1024,reasoningEffort:'off'})
  const arm={...g,mac:signGrant(scope.text.secret,g)}
  const marker={kind:'kouwen-joint-text-complete-v1',epoch:scope.epoch,textPair:'kouwen-dsh-'+scope.text.id,
    voicePair:'kouwen-dsh-'+scope.voice.id,taskId:g.taskId,revision:g.revision,requestId:g.requestId,sessionId:'session-'+'7'.repeat(32)}
  marker.proof=createHmac('sha256',Buffer.from(scope.text.secret,'hex')).update(JSON.stringify(Object.values(marker))).digest('hex')
  return {scope,arm,marker}
}
test('exact dual root, current deadline, signed original task and one handoff',()=>{
  const {scope,arm,marker}=fixture()
  assert.ok(handoffAllowed(marker,scope,arm))
  for(const wrong of [{...marker,epoch:'8'.repeat(32)},{...marker,requestId:'8'.repeat(24)},
    {...marker,revision:2},{...marker,sessionId:'session-'+'8'.repeat(32)},{...marker,extra:true}])
    assert.equal(handoffAllowed(wrong,scope,arm),false)
  assert.equal(handoffAllowed(marker,{...scope,deadline:Date.now()-1},arm),false)
  assert.equal(handoffAllowed(marker,scope,{...arm,mac:'0'.repeat(64)}),false)
})
test('passive exact original official event identity + idle, foreign/unknown/changed denied',async()=>{
  const {marker,arm}=fixture()
  const c=new AbortController()
  const records=[
    {type:'turn/start',data:{turn:1}},
    {type:'user/message',data:{source:{kind:'user',rpcId:marker.requestId},content:[{type:'text',text}]}},
    {type:'step/start',data:{turn:1,step:1}},
    {type:'assistant/message',data:{turn:1,message:{role:'assistant',source:{kind:'model',provider:PROVIDER,model:MODEL}}}},
    {type:'turn/end',data:{turn:1,reason:{kind:'completed'}}}
  ].map((e,i)=>({type:'event',event:{...e,seq:i+1}}))
  const good={active:true,running:false,cursor:5,queue:[],pendingInput:[]}
  const fake=(read=records,state=()=>good)=>({
    async state(req,signal){assert.deepEqual(req,{sessionId:marker.sessionId});assert.equal(signal,c.signal);return state()},
    async events(req,signal){assert.deepEqual(req,{address:{kind:'session',sessionId:marker.sessionId},throughSeq:5,maxMessages:4});assert.equal(signal,c.signal);return {records:read,hasMore:false}}
  })
  assert.equal(await exactOfficialCompletion(fake(),marker,arm,c.signal),true)
  const foreign=structuredClone(records);foreign[1].event.data.source.rpcId='other'
  assert.equal(await exactOfficialCompletion(fake(foreign),marker,arm,c.signal),false)
  const incomplete=structuredClone(records);incomplete[4].event.data.reason.kind='aborted'
  assert.equal(await exactOfficialCompletion(fake(incomplete),marker,arm,c.signal),false)
  assert.equal(await exactOfficialCompletion(fake(records,()=>({...good,queue:null})),marker,arm,c.signal),false)
  let n=0;assert.equal(await exactOfficialCompletion(fake(records,()=>n++===0?good:{...good,cursor:6}),marker,arm,c.signal),false)
  c.abort();assert.equal(await exactOfficialCompletion(fake(),marker,arm,c.signal),false)
})
