import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readdir} from 'node:fs/promises'
import {pair} from './d-only-peer-fixture.mjs'
import {ownerDOnlyReady,ownerReady,reviewedDDescriptorSha256} from '../native-owner-bridge.mjs'
const missing=()=>{throw Error('synthetic service unavailable')}

test('exclusive metadata-only D pair no first/speech/legacy hooks or goal admission',async()=>{
  const before=globalThis.fetch
  const p=await pair(missing)
  try{
    assert.equal(globalThis.fetch,before)
    assert.deepEqual(p.calls,[],'no DSH query at bridge setup')
    assert.equal(p.events.includes('llm/stream'),false)
    assert.equal(p.events.includes('tools/pre-execute'),false)
    assert.equal(p.events.includes('agent/request-finish'),false)
    await p.exchange('first',{synthetic:'no first text'},{reject:true})
    for(const op of ['d','d-status','d-stop'])await p.exchange(op,{synthetic:'not authorized'},{reject:true})
    assert.deepEqual(p.calls,[],'metadata-only rejected prior to loading services')
    assert.deepEqual(await readdir(p.root),[])
    const status=await p.exchange('status',{})
    assert.equal(status.kind,'status')
    assert.deepEqual(status.data,{first:null,dService:false,dReceiver:null})
    assert.ok(p.calls.length>0)
    assert.ok(p.calls.every(k=>!k.toLowerCase().includes('speech')&&!k.toLowerCase().includes('transcri')))
    assert.equal((await readdir(p.root)).some(x=>x.includes('speech')||x.includes('listening')),false)
  }finally{await p.close()}
})

test('mode/old flag or malformed reviewed digest cannot downgrade to legacy pairing',async()=>{
  for(const flags of [{DSH_KOUWEN_NATIVE_LISTENING:'1'},{DSH_KOUWEN_DIRECT_FIRST:'0'},
      {DSH_KOUWEN_VOICE_PREVIEW:'1'},{DSH_KOUWEN_LISTENING_PREVIEW:'1'},{DSH_KOUWEN_D_SCOPE_SHA256:'bad'},
      {DSH_KOUWEN_NATIVE_D_ONLY:'0'},{DSH_KOUWEN_NATIVE_D_ONLY:undefined,DSH_KOUWEN_D_SCOPE_SHA256:'a'.repeat(64)}]){
    const p=await pair(missing,{flags})
    try{assert.deepEqual(p.events,[]);assert.deepEqual(p.calls,[])}
    finally{await p.close()}
  }
})

test('reviewed D ready binds mode and digest; forged grant or payload never reaches service',async()=>{
  const p=await pair(missing,{scopeSha256:'b'.repeat(64)})
  try{
    await p.exchange('status',{}, {reject:true,corruptGrant:true})
    assert.deepEqual(p.calls,[])
    const denied=await p.exchange('status',{}, {corruptPayload:true})
    assert.equal(denied.kind,'error');assert.equal(denied.data.status,'not_admitted')
    assert.deepEqual(p.calls,[])
    await p.exchange('first',{payload:'not sent'},{reject:true})
    assert.deepEqual(p.calls,[])
    const status=await p.exchange('status',{})
    assert.equal(status.data.first,null)
  }finally{await p.close()}
})

test('reviewed descriptor key binds exact workspace, role, configured recipient and mode',()=>{
  const d={workspaceId:'w',workspacePath:'/fixture/目录',agentPreset:'workbench',provider:'deepseek-official',
    model:'deepseek-flash',reasoningEffort:'off',endpoint:'https://api.deepseek.com/anthropic/v1/messages',configuration:'c'.repeat(64)}
  const digest=reviewedDDescriptorSha256(d)
  assert.match(digest,/^[0-9a-f]{64}$/)
  assert.notEqual(reviewedDDescriptorSha256({...d,workspacePath:'/other'}),digest)
  assert.notEqual(reviewedDDescriptorSha256({...d,agentPreset:'other'}),digest)
  assert.notEqual(reviewedDDescriptorSha256({...d,configuration:'d'.repeat(64)}),digest)
  assert.equal(reviewedDDescriptorSha256({...d,rawAudio:'none'}),null)
  assert.equal(reviewedDDescriptorSha256({...d,agentPreset:'kouwen-native-text'}),null)
  const secret='a'.repeat(64),g={nonce:'b'.repeat(64),requestId:'d'.repeat(32),op:'status',payloadHash:'e'.repeat(64)}
  const old=ownerReady(secret,g),setup=ownerDOnlyReady(secret,g,null),reviewed=ownerDOnlyReady(secret,g,digest)
  assert.notEqual(old.proof,setup.proof);assert.notEqual(setup.proof,reviewed.proof)
})
