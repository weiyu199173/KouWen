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

test('actual adapter refuses legacy 800-character speech before output device or provider synthesis',async()=>{
 const {createClarificationTts}=await import('./clarification-tts.mjs')
 const text='甲'.repeat(800),owner={},requestId='f'.repeat(24),signal=new AbortController().signal
 let begins=0,synths=0,kind='clarify'
 const service={snapshot:()=>({selected:'deepseek-tts',providers:[{id:'deepseek-tts',availability:{phase:'ready'},audio:{encoding:'pcm-s16le',sampleRate:24000},voices:['tide'],maxCharacters:2000}]}),resolve:()=>{synths++;throw Error('must not synthesize')}}
 const ctx={get:k=>({readAloud:{},kouwenClarificationSpeech:{getSnapshot:()=>({revision:1,value:{enabled:true,voice:'tide'}})},textToSpeech:service})[k]}
 const adapter=createClarificationTts(ctx,{owner,enabled:()=>true,current:()=>true,claim:()=>({requestId,kind,text}),digest})
 assert.equal(adapter.available(),true)
 const sink={begin:()=>{begins++;return true},chunk:()=>true,end:()=>true,abort:()=>{},current:()=>true}
 for(kind of ['clarify','reply'])assert.deepEqual(await adapter.run(owner,{requestId,textHash:digest(text)},signal,sink),{kind:'clarification-tts',status:'not_admitted'})
 assert.equal(begins,0);assert.equal(synths,0)
 adapter.close()
})
