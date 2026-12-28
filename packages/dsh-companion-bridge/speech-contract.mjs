// MIT. One complete, already locally selected voice snapshot on the same
// private launch pairing. A speech result does NOT create a DSH task.
import {createHash,createHmac,timingSafeEqual} from 'node:crypto'
import {openSync,closeSync,readSync,fstatSync,writeFileSync,renameSync,constants} from 'node:fs'
import {join} from 'node:path'
import {exact} from './contract.mjs'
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
     !Number.isSafeInteger(raw.frames)||raw.frames<1||raw.frames>666||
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


// Distinct repeatable, transcript-only protocol. Neither generation nor
// sequence carries permission to create or continue an official task.
export const LISTENING_FIELDS=Object.freeze(['nonce','expiresAtMs','requestId','generation','epoch','ordinal','frames','audioHash'])
export const signListeningSpeech=(secret,g)=>sign(secret,['kouwen-listening-speech-grant-v2',...LISTENING_FIELDS.map(k=>g[k])])
export function validateListeningSpeechGrant(raw,secret,now=Date.now()){
  if(!exact(raw,[...LISTENING_FIELDS,'mac'])||!hex(raw.nonce,64)||!hex(raw.requestId,24)||!hex(raw.audioHash,64)||
     !Number.isSafeInteger(raw.expiresAtMs)||raw.expiresAtMs<=now||raw.expiresAtMs-now>45000||
     !Number.isSafeInteger(raw.generation)||raw.generation<1||
     !Number.isSafeInteger(raw.epoch)||raw.epoch<0||!Number.isSafeInteger(raw.ordinal)||raw.ordinal<1||
     !Number.isSafeInteger(raw.frames)||raw.frames<1||raw.frames>666||
     !equal(raw.mac,signListeningSpeech(secret,raw)))return null
  const {mac,...plain}=raw;return Object.freeze(plain)
}
export function readListeningSpeechGrant(root,secret){
  let fd
  try{
    fd=openSync(join(root,'listening-speech-grant.json'),constants.O_RDONLY|constants.O_NOFOLLOW)
    const s=fstatSync(fd)
    if(!s.isFile()||s.uid!==process.getuid()||s.nlink!==1||(s.mode&0o777)!==0o600||s.size>2048)return null
    const b=Buffer.alloc(2049),n=readSync(fd,b,0,b.length,0)
    if(n!==s.size||n>2048)return null
    const text=b.subarray(0,n).toString('utf8').trim(),raw=JSON.parse(text)
    return JSON.stringify(raw)===text?validateListeningSpeechGrant(raw,secret):null
  }catch{return null}finally{if(fd!==undefined)closeSync(fd)}
}
const listeningBinding=g=>[g.nonce,g.requestId,g.generation,g.epoch,g.ordinal,g.frames,g.audioHash]
export const listeningSpeechReady=(secret,g)=>sign(secret,['kouwen-listening-speech-ready-v2',...listeningBinding(g)])
export const listeningSpeechFinal=(secret,g,goalHash)=>sign(secret,['kouwen-listening-speech-final-v2',...listeningBinding(g),goalHash])
export const listeningSpeechStatus=(secret,ready)=>{
  if(typeof ready!=='boolean')throw Error('KOUWEN_LISTENING_DENIED')
  const proof=sign(secret,['kouwen-listening-speech-provider-status-v2',ready])
  if(!proof)throw Error('KOUWEN_LISTENING_DENIED')
  return {kind:'listening-speech-provider-status',ready,proof}
}
export function publishListeningSpeechStatus(root,secret,ready){
  const temporary=join(root,'listening-speech-provider-status.tmp')
  const fd=openSync(temporary,constants.O_CREAT|constants.O_EXCL|constants.O_WRONLY|constants.O_NOFOLLOW,0o600)
  try{writeFileSync(fd,JSON.stringify(listeningSpeechStatus(secret,ready)))}finally{closeSync(fd)}
  renameSync(temporary,join(root,'listening-speech-provider-status.json'))
}


// Real explicit native listening is a distinct signed scope in the same
// v2 transcript transport. The old v1 and synthetic v2 remain unchanged.
export const NATIVE_LISTENING_FIELDS=Object.freeze([...LISTENING_FIELDS,'scopeRevision','receiverConfiguration'])
export const signNativeListening=(secret,g)=>sign(secret,['kouwen-native-listening-speech-grant-v2',...NATIVE_LISTENING_FIELDS.map(k=>g[k])])
export function validateNativeListeningGrant(raw,secret,now=Date.now()){
  if(!exact(raw,[...NATIVE_LISTENING_FIELDS,'mac'])||
     !Number.isSafeInteger(raw.scopeRevision)||raw.scopeRevision<1||!hex(raw.receiverConfiguration,64)||
     !equal(raw.mac,signNativeListening(secret,raw)))return null
  // Reuse the exact existing v2 segment/time/frame/nonce validation; the
  // independent native MAC also authenticates the durable scope revision.
  const g=Object.fromEntries(LISTENING_FIELDS.map(k=>[k,raw[k]]))
  if(!validateListeningSpeechGrant({...g,mac:signListeningSpeech(secret,g)},secret,now))return null
  const {mac,...plain}=raw;return Object.freeze(plain)
}
export function readNativeListeningGrant(root,secret){
  let fd
  try{
    fd=openSync(join(root,'listening-speech-grant.json'),constants.O_RDONLY|constants.O_NOFOLLOW)
    const s=fstatSync(fd)
    if(!s.isFile()||s.uid!==process.getuid()||s.nlink!==1||(s.mode&0o777)!==0o600||s.size>2048)return null
    const b=Buffer.alloc(2049),n=readSync(fd,b,0,b.length,0)
    if(n!==s.size||n>2048)return null
    const text=b.subarray(0,n).toString('utf8').trim(),raw=JSON.parse(text)
    return JSON.stringify(raw)===text?validateNativeListeningGrant(raw,secret):null
  }catch{return null}finally{if(fd!==undefined)closeSync(fd)}
}
const nativeListeningBinding=g=>[...listeningBinding(g),g.scopeRevision,g.receiverConfiguration]
export const nativeListeningReady=(secret,g)=>sign(secret,['kouwen-native-listening-speech-ready-v2',...nativeListeningBinding(g)])
export const nativeListeningFinal=(secret,g,goalHash)=>sign(secret,['kouwen-native-listening-speech-final-v2',...nativeListeningBinding(g),goalHash])

export function nativeListeningStatus(secret,recipient){
  const ready=recipient!==null
  if(ready&&(!exact(recipient,['provider','endpoint','configuration'])||
      recipient.provider!=='deepseek-official'||recipient.endpoint!=='https://api.deepseek.com/v1/tools/asr'||
      !hex(recipient.configuration,64)))throw Error('KOUWEN_NATIVE_LISTENING_DENIED')
  const proof=sign(secret,['kouwen-native-listening-provider-status-v2',ready,
    recipient?.provider??null,recipient?.endpoint??null,recipient?.configuration??null])
  if(!proof)throw Error('KOUWEN_NATIVE_LISTENING_DENIED')
  return {kind:'native-listening-provider-status',ready,recipient,proof}
}
export function publishNativeListeningStatus(root,secret,recipient){
  const temporary=join(root,'native-listening-provider-status.tmp')
  const fd=openSync(temporary,constants.O_CREAT|constants.O_EXCL|constants.O_WRONLY|constants.O_NOFOLLOW,0o600)
  try{writeFileSync(fd,JSON.stringify(nativeListeningStatus(secret,recipient)))}finally{closeSync(fd)}
  renameSync(temporary,join(root,'native-listening-provider-status.json'))
}
