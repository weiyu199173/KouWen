// MIT. Separate private two-final speech/task envelope. Original P7
// signedGrant and speech grant remain one-shot. Only the explicit isolated dual-final mode uses this contract; a signed
// envelope is not raw-audio consent.
import {createHmac,timingSafeEqual} from 'node:crypto'
import {exact,grant} from './contract.mjs'
import {validateSpeechGrant,speechGoalHash,speechReady,speechFinalProof,validSpeechAudio} from './speech-contract.mjs'
const HEX=(x,n)=>typeof x==='string'&&x.length===n&&/^[0-9a-f]+$/.test(x)
const same=(a,b)=>HEX(a,64)&&HEX(b,64)&&timingSafeEqual(Buffer.from(a,'hex'),Buffer.from(b,'hex'))
const sign=(secret,values)=>HEX(secret,64)?createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(values)).digest('hex'):null
const taskFields=['nonce','expiresAtMs','taskId','revision','requestId','goalHash','provider','model','maxTokens','reasoningEffort']
const onsetFields=['batchId','taskId','revision','requestId','epoch','ordinal']
export function revisionSpeechOffer(raw,secret,context,now=Date.now()){
  if(!context||!exact(raw,['batchId','taskId','revision','speech','mac'])||!HEX(raw.batchId,32)||!HEX(raw.taskId,32)||
     raw.batchId!==context.batchId||raw.taskId!==context.taskId||raw.revision!==context.revision||![1,2].includes(raw.revision))return null
  const g=validateSpeechGrant(raw.speech,secret,now)
  if(!g||raw.revision===2&&(!Number.isSafeInteger(context.epoch)||!Number.isSafeInteger(context.ordinal)||
     !Number.isSafeInteger(context.previousOrdinal)||context.previousOrdinal<1||!HEX(context.previousNonce,64)||!HEX(context.previousRequestId,24)||
     g.epoch!==context.epoch||g.ordinal!==context.ordinal||g.ordinal<=context.previousOrdinal||
     g.nonce===context.previousNonce||g.requestId===context.previousRequestId)||
     !same(raw.mac,sign(secret,['kouwen-revision-speech-v1',raw.batchId,raw.taskId,raw.revision,raw.speech.mac])))return null
  return Object.freeze({batchId:raw.batchId,taskId:raw.taskId,revision:raw.revision,speech:g})
}
export function revisionSpeechFixtureReceipt(offer,secret,wav,text){
  // Explicit software protocol substitute only; actual paired receiver uses
  // runSpeechChannel's same ready/final envelope over exact Unix peer.
  const g=offer?.speech
  if(!g||!validSpeechAudio(g,wav)||typeof text!=='string'||!text||text.trim()!==text||Array.from(text).length>2000||/[\p{Cc}\p{Cf}\p{Cs}\p{Zl}\p{Zp}]/u.test(text))return null
  const goalHash=speechGoalHash(text)
  return {ready:{kind:'speech-ready',nonce:g.nonce,requestId:g.requestId,protocol:'kouwen-speech-v1',proof:speechReady(secret,g)},
    final:{kind:'speech-final',nonce:g.nonce,requestId:g.requestId,frames:g.frames,audioHash:g.audioHash,goalHash,text,
      proof:speechFinalProof(secret,g,goalHash)}}
}
export function revisionTaskOffer(raw,secret,offer,final,now=Date.now()){
  if(!offer||!exact(raw,['batchId','speechNonce','epoch','ordinal','audioHash','grant','mac'])||
     !exact(final,['kind','nonce','requestId','frames','audioHash','goalHash','text','proof']))return null
  const s=offer.speech,g=raw.grant
  if(raw.batchId!==offer.batchId||raw.speechNonce!==s.nonce||raw.epoch!==s.epoch||raw.ordinal!==s.ordinal||raw.audioHash!==s.audioHash||
     final.kind!=='speech-final'||final.nonce!==s.nonce||final.requestId!==s.requestId||final.frames!==s.frames||final.audioHash!==s.audioHash||
     typeof final.text!=='string'||!final.text||final.text.trim()!==final.text||Array.from(final.text).length>2000||/[\p{Cc}\p{Cf}\p{Cs}\p{Zl}\p{Zp}]/u.test(final.text)||
     final.goalHash!==speechGoalHash(final.text)||!same(final.proof,speechFinalProof(secret,s,final.goalHash))||
     !exact(g,taskFields)||g.taskId!==offer.taskId||g.revision!==offer.revision||g.goalHash!==final.goalHash||!grant({...g,revision:1},now)||
     !same(raw.mac,sign(secret,['kouwen-revision-task-v1',raw.batchId,s.nonce,s.epoch,s.ordinal,s.audioHash,...taskFields.map(k=>g[k])])))return null
  return Object.freeze({...g})
}
export function revisionOnsetOffer(raw,secret,firstTask,firstSpeech){
  if(!firstTask||!firstSpeech||!exact(raw,[...onsetFields,'mac'])||raw.batchId!==firstSpeech.batchId||raw.taskId!==firstTask.taskId||
     raw.revision!==1||firstTask.revision!==1||firstSpeech.revision!==1||firstSpeech.taskId!==firstTask.taskId||raw.requestId!==firstTask.requestId||raw.epoch!==firstSpeech.speech.epoch||
     !Number.isSafeInteger(raw.ordinal)||raw.ordinal<=firstSpeech.speech.ordinal||
     !same(raw.mac,sign(secret,['kouwen-revision-onset-v1',...onsetFields.map(k=>raw[k])])))return null
  return Object.freeze({...raw})
}
