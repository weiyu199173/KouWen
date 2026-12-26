import test from 'node:test'
import assert from 'node:assert/strict'
import {createHmac} from 'node:crypto'
import {verifyRootModelGrant,verifyRootWebGrant} from './root-model-carrier.mjs'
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

test('new private web work signature binds actual original request, query and local task',()=>{
 const g=sign('kouwen-root-web-grant-v1',{kind:'root-web',nonce:'9'.repeat(64),requestId:id,taskId:'8'.repeat(32),revision:1,rootRequestId:'4'.repeat(24),inputHash:input,queryHash:goal})
 assert.ok(verifyRootWebGrant(g,key))
 for(const field of ['taskId','revision','rootRequestId','inputHash','queryHash']) {
   const changed=field==='revision'?2:field==='taskId'?'5'.repeat(32):field==='rootRequestId'?'6'.repeat(24):'5'.repeat(64)
   assert.equal(verifyRootWebGrant({...g,[field]:changed},key),null)
 }
 assert.equal(verifyRootModelGrant(g,key),null)
 assert.equal(verifyRootWebGrant({...g,query:'raw user query'},key),null)
})

test('one actual derived DSH proposal carries the exact original input and reply/work classification',async()=>{
 const {executionScopeFor}=await import('./root-model-carrier.mjs')
 const payload={text:'Fictional current-conversation greeting request'}
 const response={kind:'delegate',goal:'Fictional scoped reply goal',workMode:'reply'}
 const s=executionScopeFor(id,payload,response)
 assert.equal(s.userText,payload.text);assert.equal(s.workMode,'reply');assert.equal(s.requestId,id)
 assert.equal(s.inputHash,(await import('node:crypto')).createHash('sha256').update(payload.text).digest('hex'))
 assert.equal(s.goalHash,(await import('node:crypto')).createHash('sha256').update(response.goal).digest('hex'))
 assert.ok(Object.isFrozen(s))
 assert.equal(executionScopeFor(id,payload,{...response,workMode:'external-auto-send'}),null)
 assert.equal(executionScopeFor(id,payload,{...response,channel:'guessed'}),null)
 assert.equal(executionScopeFor(id,{text:'\0'},response),null)
 const old=executionScopeFor(id,payload,{kind:'delegate',goal:response.goal})
 assert.equal(old.workMode,'work');assert.equal(old.userText,payload.text)
})
