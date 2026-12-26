import test from 'node:test'
import assert from 'node:assert/strict'
import {createHmac} from 'node:crypto'
import {verifyRootModelGrant} from './root-model-carrier.mjs'
import {verifyOrdinaryGrant} from './index.mjs'
const key='a'.repeat(64),id='1'.repeat(24),input='b'.repeat(64),goal='c'.repeat(64)
const sign=(domain,g)=>({...g,mac:createHmac('sha256',Buffer.from(key,'hex')).update(JSON.stringify([domain,...Object.values(g)])).digest('hex')})
test('signed root input binds exact payload and current identity without raw content',()=>{
  const g=sign('kouwen-root-model-grant-v1',{nonce:'9'.repeat(64),requestId:id,payloadHash:input})
  assert.ok(verifyRootModelGrant(g,key))
  assert.equal(verifyRootModelGrant({...g,payloadHash:goal},key),null)
  assert.equal(verifyRootModelGrant({...g,requestId:'2'.repeat(24)},key),null)
  assert.equal(verifyRootModelGrant({...g,text:'not allowed'},key),null)
  assert.equal(verifyRootModelGrant(g,'3'.repeat(64)),null)
})
test('model-derived goal has separate domain from original speech input',()=>{
  const g={nonce:'9'.repeat(64),taskId:'8'.repeat(32),revision:1,requestId:id,goalHash:goal,source:'voice',
    speech:{epoch:1,ordinal:1,nonce:'7'.repeat(64),requestId:'2'.repeat(24),goalHash:input},sessionId:null,
    rootExecution:{requestId:'4'.repeat(24),inputHash:input}}
  const good=sign('kouwen-ordinary-root-execution-v1',g)
  assert.ok(verifyOrdinaryGrant(good,key))
  assert.equal(verifyOrdinaryGrant(sign('kouwen-ordinary-grant-v1',g),key),null)
  assert.equal(verifyOrdinaryGrant({...good,goalHash:input},key),null)
  assert.equal(verifyOrdinaryGrant(sign('kouwen-ordinary-root-execution-v1',{...g,speech:{...g.speech,goalHash:goal}}),key),null)
  assert.equal(verifyOrdinaryGrant({...good,rootExecution:{...g.rootExecution,requestId:id}},key),null)
  const legacy={...g};delete legacy.rootExecution
  assert.equal(verifyOrdinaryGrant(sign('kouwen-ordinary-grant-v1',legacy),key),null)
  const same={...legacy,goalHash:input}
  assert.ok(verifyOrdinaryGrant(sign('kouwen-ordinary-grant-v1',same),key))
})
