import test from 'node:test'
import assert from 'node:assert/strict'
import {createHmac} from 'node:crypto'
import {verifyOrdinaryGrant} from './index.mjs'
const secret='a'.repeat(64),goalHash='b'.repeat(64)
const common={nonce:'c'.repeat(64),taskId:'d'.repeat(32),revision:1,requestId:'e'.repeat(24),goalHash}
const ref={epoch:1048577,ordinal:2,nonce:'f'.repeat(64),requestId:'1'.repeat(24),goalHash}
const signed=g=>({...g,mac:createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(['kouwen-ordinary-grant-v1',...Object.values(g)])).digest('hex')})
test('normal authenticated source is signed, exact voice hash, text cannot carry speech reference',()=>{
  const typed=signed({...common,source:'text',speech:null,sessionId:null}),voice=signed({...common,source:'voice',speech:ref,sessionId:null})
  assert.ok(verifyOrdinaryGrant(typed,secret));assert.ok(verifyOrdinaryGrant(voice,secret))
  assert.equal(verifyOrdinaryGrant({...voice,source:'text'},secret),null)
  assert.equal(verifyOrdinaryGrant(signed({...common,source:'text',speech:ref,sessionId:null}),secret),null)
  assert.equal(verifyOrdinaryGrant(signed({...common,source:'voice',speech:null,sessionId:null}),secret),null)
  assert.equal(verifyOrdinaryGrant(signed({...common,source:'voice',speech:{...ref,goalHash:'0'.repeat(64)},sessionId:null}),secret),null)
})

test('continuation is part of the exact owner signature',()=>{const sid='session-'+'a'.repeat(32),g=signed({...common,source:'text',speech:null,sessionId:sid});assert.ok(verifyOrdinaryGrant(g,secret));assert.equal(verifyOrdinaryGrant({...g,sessionId:null},secret),null);assert.equal(verifyOrdinaryGrant(signed({...common,source:'text',speech:null,sessionId:'foreign'}),secret),null)})
