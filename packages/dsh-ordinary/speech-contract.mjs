// MIT. One complete, already locally selected voice snapshot on the same
// private launch pairing. A speech result does NOT create a DSH task.
import {createHash,createHmac,timingSafeEqual} from 'node:crypto'
import {openSync,closeSync,readSync,fstatSync,writeFileSync,renameSync,constants} from 'node:fs'
import {join} from 'node:path'
import {exact} from './contract.mjs'
// Ordinary-only transport follows the official alpha2 default 120s. P7 is unchanged.
export const ORDINARY_CLOUD_MAX_FRAMES=4000
export const SPEECH_FIELDS=Object.freeze(['nonce','expiresAtMs','requestId','epoch','ordinal','frames','audioHash'])
const hex=(s,n)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/.test(s)
const equal=(a,b)=>hex(a,64)&&hex(b,64)&&timingSafeEqual(Buffer.from(a,'hex'),Buffer.from(b,'hex'))
const sign=(secret,values)=>hex(secret,64)?createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(values)).digest('hex'):null
export const hashAudio=b=>createHash('sha256').update(b).digest('hex')
export const signSpeech=(secret,g)=>sign(secret,['kouwen-speech-grant-v1',...SPEECH_FIELDS.map(k=>g[k])])
export function validateSpeechGrant(raw,secret,now=Date.now()){
  if(!exact(raw,[...SPEECH_FIELDS,'mac'])||!hex(raw.nonce,64)||!hex(raw.requestId,24)||!hex(raw.audioHash,64)||
     !Number.isSafeInteger(raw.expiresAtMs)||raw.expiresAtMs<=now||raw.expiresAtMs-now>45000||
     !Number.isSafeInteger(raw.epoch)||raw.epoch<0||!Number.isSafeInteger(raw.ordinal)||raw.ordinal<1||
     !Number.isSafeInteger(raw.frames)||raw.frames<1||raw.frames>ORDINARY_CLOUD_MAX_FRAMES||
     !equal(raw.mac,signSpeech(secret,raw)))return null
  const {mac,...plain}=raw;return Object.freeze(plain)
}
export function readSpeechGrant(root,secret){
  let fd
  try{
    fd=openSync(join(root,'speech-grant.json'),constants.O_RDONLY|constants.O_NOFOLLOW)
    const s=fstatSync(fd)
    if(!s.isFile()||s.uid!==process.getuid()||s.nlink!==1||(s.mode&0o777)!==0o600||s.size>2048)return null
    const b=Buffer.alloc(2049),n=readSync(fd,b,0,b.length,0)
    if(n!==s.size||n>2048)return null
    const text=b.subarray(0,n).toString('utf8').trim(),raw=JSON.parse(text)
    return JSON.stringify(raw)===text?validateSpeechGrant(raw,secret):null
  }catch{return null}finally{if(fd!==undefined)closeSync(fd)}
}
export const speechReady=(secret,g)=>sign(secret,['kouwen-speech-ready-v1',g.nonce,g.requestId,g.epoch,g.ordinal,g.audioHash])
export const speechGoalHash=text=>createHash('sha256').update(text,'utf8').digest('hex')
export const speechFinalProof=(secret,g,goalHash)=>sign(secret,['kouwen-speech-final-v1',g.nonce,g.requestId,g.audioHash,goalHash])
export function validSpeechAudio(g,audio){
  return Buffer.isBuffer(audio)&&audio.length===44+g.frames*960&&equal(hashAudio(audio),g.audioHash)
}

// Same private launch pair, availability only: NOT audio/task consent.
export function speechProviderStatus(secret,ready){
  if(typeof ready!=='boolean')throw Error('KOUWEN_SPEECH_DENIED')
  const proof=sign(secret,['kouwen-speech-provider-status-v1',ready])
  if(!proof)throw Error('KOUWEN_SPEECH_DENIED')
  return {kind:'speech-provider-status',ready,proof}
}
export function publishSpeechProviderStatus(root,secret,ready){
  const temporary=join(root,'speech-provider-status.tmp')
  const fd=openSync(temporary,constants.O_CREAT|constants.O_EXCL|constants.O_WRONLY|constants.O_NOFOLLOW,0o600)
  try{writeFileSync(fd,JSON.stringify(speechProviderStatus(secret,ready)))}
  finally{closeSync(fd)}
  renameSync(temporary,join(root,'speech-provider-status.json'))
}
