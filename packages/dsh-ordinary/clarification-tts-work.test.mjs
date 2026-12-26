import test from 'node:test'
import assert from 'node:assert/strict'
import {createHash,createHmac} from 'node:crypto'
import {verifyClarificationTtsGrant,clarificationTtsFrame,WORK_SPEECH_TEXT} from './root-clarification-tts-carrier.mjs'
const secret='a'.repeat(64),digest=s=>createHash('sha256').update(s).digest('hex')
const sign=(domain,g)=>({...g,mac:createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify([domain,...Object.values(g)])).digest('hex')})
test('actual local fixed work receipt is separate signed domain, no arbitrary text or task substitution',()=>{
 const receipt={rootRequestId:'b'.repeat(24),taskId:'c'.repeat(32),revision:1,status:'visual_no_input'}
 const g={kind:'root-clarification-tts',nonce:'d'.repeat(64),requestId:'e'.repeat(24),textHash:digest(WORK_SPEECH_TEXT[receipt.status]),receipt}
 const signed=sign('kouwen-root-clarification-tts-work-grant-v1',g)
 assert.ok(verifyClarificationTtsGrant(signed,secret))
 assert.equal(verifyClarificationTtsGrant(sign('kouwen-root-clarification-tts-grant-v1',g),secret),null)
 assert.equal(verifyClarificationTtsGrant({...signed,receipt:{...receipt,revision:2}},secret),null)
 assert.equal(verifyClarificationTtsGrant(sign('kouwen-root-clarification-tts-work-grant-v1',{...g,textHash:digest('arbitrary')}),secret),null)
 assert.equal(verifyClarificationTtsGrant(sign('kouwen-root-clarification-tts-work-grant-v1',{...g,receipt:{...receipt,status:'invented_ok'}}),secret),null)
 const old={...g};delete old.receipt
 assert.notEqual(clarificationTtsFrame(secret,g,'start').proof,clarificationTtsFrame(secret,old,'start').proof)
})
