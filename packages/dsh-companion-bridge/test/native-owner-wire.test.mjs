import {signOwnerGrant,checkedOwnerGrant,ownerReady,ownerPayload,ownerReply,firstPayload} from '../native-owner-bridge.mjs'
import assert from 'node:assert/strict'
import {createHash as requireHash,createHmac as requireHmac} from 'node:crypto'
const sha=v=>(requireHash('sha256').update(v).digest('hex'))
const secret='a'.repeat(64),nonce='b'.repeat(64),requestId='c'.repeat(24)
const payload={}
const g={kind:'owner-v3',nonce,requestId,op:'status',payloadHash:sha('{}'),expiresAtMs:101}
const raw={...g,mac:signOwnerGrant(secret,g)}
assert.deepEqual(checkedOwnerGrant(raw,secret,100),g)
assert.equal(checkedOwnerGrant({...raw,op:'d'},secret,100),null)
assert.equal(checkedOwnerGrant(raw,secret,101),null)
const proof=requireHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(['kouwen-owner-admit-v3',nonce,requestId,'status',g.payloadHash])).digest('hex')
assert.deepEqual(ownerPayload(secret,g,{payload,proof}),{})
assert.equal(ownerPayload(secret,g,{payload:{foreign:true},proof}),null)
assert.equal(ownerReady(secret,g).protocol,'kouwen-native-owner-v3')
assert.equal(ownerReply(secret,g,1,'status',{first:null,dService:false}).seq,1)
const binding={v:1,op:'reserve',profile_ref:'profile',task_id:'actual-task',revision:1,
  utterance_id:'u',utterance_revision:0,source_epoch:1,authority_epoch:1,owner_generation:1,
  request_id:requestId,provider_name:'actual:provider',deadline_ns:123,source:'text',
  project_ref:null,dsh_session_ref:null,text_hash:sha('synthetic'),context_hash:sha(''),
  context_allowed:false,want_frame:false,clock_ref:'host',request_seq:1}
const first={binding,ownerProviderName:'actual:provider',configuration:'d'.repeat(64),maxTokens:1024,
  system:'contract',text:JSON.stringify({utterance:'synthetic'})}
assert.equal(firstPayload(first,{requestId}),true)
assert.equal(firstPayload({...first,binding:{...binding,want_frame:true}},{requestId}),false)
assert.equal(firstPayload({...first,text:JSON.stringify({utterance:'tampered'})},{requestId}),false)
assert.equal(firstPayload({...first,ownerProviderName:'other'},{requestId}),false)
assert.equal(firstPayload({...first,text:JSON.stringify({utterance:'synthetic',authorized_context:'foreign'})},{requestId}),false)
console.log('wire checks PASS')

for(const op of ['d-status','d-stop']){
  const grant={...g,op};const signed={...grant,mac:signOwnerGrant(secret,grant)}
  assert.deepEqual(checkedOwnerGrant(signed,secret,100),grant)
  assert.equal(checkedOwnerGrant({...signed,op:'d'},secret,100),null)
}
console.log('D lifecycle same authenticated wire ops PASS')
