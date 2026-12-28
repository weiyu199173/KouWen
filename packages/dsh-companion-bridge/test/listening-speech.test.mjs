import {test} from 'node:test'
import assert from 'node:assert/strict'
import {setImmediate as tick} from 'node:timers/promises'
import {createListeningSpeechLane} from '../speech-bridge.mjs'
import {signListeningSpeech,validateListeningSpeechGrant,listeningSpeechReady,listeningSpeechFinal,
  signSpeech,validateSpeechGrant,speechReady,hashAudio,validSpeechAudio} from '../speech-contract.mjs'
import {runOfficialSpeechFixture} from '../../../desktop/qa/official_speech_provider_probe.mjs'
const secret='a'.repeat(64)
function wav(frames){
  const n=frames*960,b=Buffer.alloc(44+n)
  b.write('RIFF',0);b.writeUInt32LE(n+36,4);b.write('WAVEfmt ',8);b.writeUInt32LE(16,16)
  b.writeUInt16LE(1,20);b.writeUInt16LE(1,22);b.writeUInt32LE(16000,24);b.writeUInt32LE(32000,28)
  b.writeUInt16LE(2,32);b.writeUInt16LE(16,34);b.write('data',36);b.writeUInt32LE(n,40);return b
}
function signed(n,generation=1,epoch=1,ordinal=n,audio=wav(25)){
  const raw={nonce:n.toString(16).repeat(64),expiresAtMs:Date.now()+30000,requestId:n.toString(16).repeat(24),
    generation,epoch,ordinal,frames:(audio.length-44)/960,audioHash:hashAudio(audio)}
  return {raw,grant:validateListeningSpeechGrant({...raw,mac:signListeningSpeech(secret,raw)},secret)}
}
test('separate generation, nonce and receipt MAC; old wire cannot admit new grant',()=>{
  const {raw,grant}=signed(1)
  assert.ok(Object.isFrozen(grant));assert.ok(validSpeechAudio(grant,wav(25)))
  const g={...raw,mac:signListeningSpeech(secret,raw)}
  for(const change of [{generation:2},{epoch:2},{ordinal:2},{requestId:'b'.repeat(24)},{frames:26},
      {nonce:'b'.repeat(64)},{expiresAtMs:Date.now()-1},{extra:true}])
    assert.equal(validateListeningSpeechGrant({...g,...change},secret),null)
  assert.equal(validateSpeechGrant(g,secret),null)
  const {generation,...legacy}=raw
  assert.equal(validateListeningSpeechGrant({...legacy,mac:signSpeech(secret,legacy)},secret),null)
  assert.notEqual(listeningSpeechReady(secret,grant),speechReady(secret,grant))
  assert.notEqual(listeningSpeechFinal(secret,grant,'f'.repeat(64)),listeningSpeechFinal(secret,{...grant,generation:2},'f'.repeat(64)))
})
test('repeatable lane drains the active provider, rejects reuse and survives a prior failure',async()=>{
  const seen=[],spent=new Set(),held=[]
  let wake=0
  const lane=createListeningSpeechLane({
    consume:g=>{if(spent.has(g.nonce))return false;spent.add(g.nonce);return true},
    run:async(g,path,controller)=>{seen.push({g,path,signal:controller.signal});await new Promise((resolve,reject)=>held.push({resolve,reject}))},
    wake:()=>wake++
  })
  const a=signed(1).grant,b=signed(2).grant,c=signed(3,2,1,1).grant
  assert.equal(lane.accept(a,'x'),true)
  assert.equal(lane.accept(b,'x'),false)
  assert.equal(spent.size,1)
  held[0].reject(Error('synthetic result unknown'));await tick()
  assert.equal(lane.busy(),false)
  assert.equal(lane.accept(a,'x'),false)
  assert.equal(lane.accept(signed(4,1,2,3).grant,'x'),false)
  assert.equal(lane.accept(b,'x'),true);held[1].resolve();await tick()
  assert.equal(lane.accept(c,'x'),true)
  lane.revoke();assert.equal(seen[2].signal.aborted,true)
  assert.equal(lane.busy(),true)
  assert.equal(lane.accept(signed(5,3,1,1).grant,'x'),false)
  held[2].resolve();await tick()
  assert.equal(lane.busy(),false);assert.equal(wake,2);assert.equal(spent.size,3)
})
test('three ordered scoped original providers, cancellation between successful turns, no real endpoint',async t=>{
  const modules=process.env.XK_VERIFIED_OFFICIAL_SPEECH_MODULES
  if(!modules)return t.skip('exact official module fixture required')
  const seen=[],spent=new Set(),results=[]
  const lane=createListeningSpeechLane({
    consume:g=>{if(spent.has(g.nonce))return false;spent.add(g.nonce);return true},
    run:async(g,path,controller)=>{
      const n=g.frames-24,mode=n===2?'scoped_withdraw':'scoped_complete',audio=wav(g.frames)
      assert.ok(validSpeechAudio(g,audio))
      try{
        const r=await runOfficialSpeechFixture(modules,mode,audio,controller.signal)
        assert.equal(r.actualOfficialService,true);assert.equal(r.actualOfficialProvider,true);assert.equal(r.scopedProvider,true)
        assert.equal(r.ownedPosts,1);assert.equal(r.validated,1);assert.equal(r.realProvider,0);assert.equal(r.device,0)
        results.push(r.returned)
      }catch(e){seen.push(e);throw e}
    },
    wake:()=>{}
  })
  for(let i=1;i<=3;i++){
    assert.ok(lane.accept(signed(i,1,1,i,wav(24+i)).grant,'fixture-only'))
    for(let k=0;k<3000&&lane.busy();k++)await new Promise(r=>setTimeout(r,2))
    assert.equal(lane.busy(),false)
  }
  assert.deepEqual(seen,[])
  assert.deepEqual(results,[true,false,true])
})
