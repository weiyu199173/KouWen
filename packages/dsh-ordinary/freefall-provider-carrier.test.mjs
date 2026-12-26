import test from 'node:test'
import assert from 'node:assert/strict'
import {createHmac} from 'node:crypto'
import {verifyFreefallProviderGrant} from './freefall-provider-carrier.mjs'
const secret='a'.repeat(64)
test('scoped original Freefall grant is bound to its exact root intent, Task, revision and input+goal hashes',()=>{
 const g={kind:'root-freefall-provider',nonce:'b'.repeat(64),requestId:'c'.repeat(24),taskId:'d'.repeat(32),revision:1,rootRequestId:'e'.repeat(24),inputHash:'1'.repeat(64),goalHash:'2'.repeat(64)}
 const sign=x=>({...x,mac:createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(['kouwen-root-freefall-provider-grant-v1',...Object.values(x)])).digest('hex')})
 const a=sign(g);assert.deepEqual(verifyFreefallProviderGrant(a,secret),a)
 for(const [k,v] of [['rootRequestId','f'.repeat(24)],['taskId','a'.repeat(32)],['revision',2],['inputHash','3'.repeat(64)],['goalHash','4'.repeat(64)]])
  assert.equal(verifyFreefallProviderGrant({...a,[k]:v},secret),null)
 assert.equal(verifyFreefallProviderGrant(sign({...g,kind:'root-desktop-visual'}),secret),null)
 assert.equal(verifyFreefallProviderGrant({...a,bearer:'external'},secret),null)
 assert.equal(verifyFreefallProviderGrant(a,'5'.repeat(64)),null)
})
