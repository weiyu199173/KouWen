import {test} from 'node:test'
import assert from 'node:assert/strict'
import {validateSpeechGrant,signSpeech,speechReady,speechFinalProof,speechGoalHash,validSpeechAudio,hashAudio} from '../speech-contract.mjs'
const secret='a'.repeat(64),now=1700000000000
test('one exact signed source grant and immutable selected audio',()=>{
  const bytes=Buffer.alloc(44+960),g={nonce:'b'.repeat(64),expiresAtMs:now+500,requestId:'c'.repeat(24),epoch:1,ordinal:1,frames:1,audioHash:hashAudio(bytes)}
  const signed={...g,mac:signSpeech(secret,g)}
  const actual=validateSpeechGrant(signed,secret,now)
  assert.ok(Object.isFrozen(actual));assert.deepEqual(actual,g)
  assert.ok(validSpeechAudio(actual,bytes));assert.equal(validSpeechAudio(actual,Buffer.alloc(1004,1)),false)
  assert.equal(validateSpeechGrant({...signed,epoch:2},secret,now),null)
  assert.equal(validateSpeechGrant(signed,secret,now+500),null)
  assert.equal(validateSpeechGrant({...signed,extra:true},secret,now),null)
  assert.equal(validateSpeechGrant(signed,'d'.repeat(64),now),null)
  const hash=speechGoalHash('虚构语句。')
  assert.notEqual(speechReady(secret,actual),speechFinalProof(secret,actual,hash))
  assert.notEqual(speechFinalProof(secret,actual,hash),speechFinalProof(secret,actual,'f'.repeat(64)))
})
