import {test} from 'node:test'
import assert from 'node:assert/strict'
import {signNativeListening,validateNativeListeningGrant,validateListeningSpeechGrant,
  nativeListeningReady,nativeListeningFinal,nativeListeningStatus,hashAudio} from '../speech-contract.mjs'
import {describeNativeListeningRecipient} from '../speech-provider.mjs'
const secret='a'.repeat(64)
test('native scope revision and actual recipient binding signed; synthetic domain rejected',()=>{
  const audio=Buffer.alloc(44+960),g={nonce:'b'.repeat(64),expiresAtMs:Date.now()+20000,requestId:'c'.repeat(24),
    generation:2,epoch:1,ordinal:3,frames:1,audioHash:hashAudio(audio),scopeRevision:4,receiverConfiguration:'d'.repeat(64)}
  const raw={...g,mac:signNativeListening(secret,g)},grant=validateNativeListeningGrant(raw,secret)
  assert.deepEqual(grant,g);assert.ok(Object.isFrozen(grant))
  assert.equal(validateListeningSpeechGrant(raw,secret),null)
  for(const change of [{scopeRevision:5},{receiverConfiguration:'e'.repeat(64)},{generation:3},{ordinal:4},{requestId:'f'.repeat(24)}])
    assert.equal(validateNativeListeningGrant({...raw,...change},secret),null)
  assert.notEqual(nativeListeningReady(secret,grant),nativeListeningFinal(secret,grant,'e'.repeat(64)))
  assert.notEqual(nativeListeningFinal(secret,grant,'e'.repeat(64)),nativeListeningFinal(secret,{...grant,scopeRevision:5},'e'.repeat(64)))
  const recipient={provider:'deepseek-official',endpoint:'https://api.deepseek.com/v1/tools/asr',configuration:'d'.repeat(64)}
  assert.equal(nativeListeningStatus(secret,recipient).ready,true)
  assert.equal(nativeListeningStatus(secret,null).ready,false)
  assert.throws(()=>nativeListeningStatus(secret,{...recipient,endpoint:'https://example.invalid/asr'}))
})
test('native recipient preflight reads only configured flag at fixed original endpoint',async()=>{
  const ctrl=new AbortController();let configured=true,route='api-key',calls=0
  const services={providerCurrent:()=>true,deepseekAuth:{
    routeKind:name=>{assert.equal(name,'deepseek-official');return route},
    candidates:r=>{
      assert.equal(r.destination.url,'https://api.deepseek.com/v1/tools/asr')
      assert.deepEqual(r.accepts,['api-key'])
      return [{kind:'api-key',endpoint:r.destination.url,configured:async()=>{calls++;return configured},
        resolve:async()=>assert.fail('readiness must not resolve a credential')}]
    }
  }}
  const a=await describeNativeListeningRecipient(services,ctrl.signal)
  assert.equal(a.provider,'deepseek-official');assert.equal(a.endpoint,'https://api.deepseek.com/v1/tools/asr')
  assert.equal(a.configuration.length,64)
  assert.deepEqual(a,await describeNativeListeningRecipient(services,ctrl.signal))
  assert.equal(calls,2)
  configured=false;await assert.rejects(()=>describeNativeListeningRecipient(services,ctrl.signal))
  route='account';await assert.rejects(()=>describeNativeListeningRecipient(services,ctrl.signal))
})
