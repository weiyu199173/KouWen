// Ordinary-only early speech scope. No task grant. P7's original contract
// remains untouched; this verifies a distinct HMAC domain, then reuses its
// complete-grant shape validation and provider/PCM channel.
import {createHmac,timingSafeEqual} from 'node:crypto'
import {openSync,closeSync,readSync,fstatSync,writeFileSync,renameSync,constants} from 'node:fs'
import {join} from 'node:path'
import {exact} from './contract.mjs'
import {SPEECH_FIELDS,validateSpeechGrant,signSpeech} from './speech-contract.mjs'
const hex=(s,n=64)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/.test(s)
const sign=(secret,fields)=>hex(secret)?createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(fields)).digest('hex'):null
const equal=(a,b)=>hex(a)&&hex(b)&&timingSafeEqual(Buffer.from(a,'hex'),Buffer.from(b,'hex'))
const read=(path)=>{
  let fd
  try{
    fd=openSync(path,constants.O_RDONLY|constants.O_NOFOLLOW)
    const s=fstatSync(fd)
    if(!s.isFile()||s.uid!==process.getuid()||s.nlink!==1||(s.mode&0o777)!==0o600||s.size<=0||s.size>2048)return null
    const b=Buffer.alloc(2049),n=readSync(fd,b,0,b.length,0)
    if(n!==s.size||n>2048)return null
    const v=b.subarray(0,n).toString('utf8'),raw=JSON.parse(v)
    return JSON.stringify(raw)===v?raw:null
  }catch{return null}finally{if(fd!==undefined)closeSync(fd)}
}
export function readSpeechPreviewGrant(root,secret,now=Date.now()){
  const raw=read(join(root,'speech-preview-grant.json'))
  if(!exact(raw,[...SPEECH_FIELDS,'mac'])||
      !equal(raw.mac,sign(secret,['kouwen-speech-preview-grant-v1',...SPEECH_FIELDS.map(k=>raw[k])])))return null
  // The existing validator remains the authority for expiry, IDs, WAV
  // frame count and original body shape. A preview MAC is never accepted
  // by readSpeechGrant/P7; this equivalent is internal after v2 verification.
  return validateSpeechGrant({...raw,mac:signSpeech(secret,raw)},secret,now)
}
const sealFields=['kind','nonce','requestId','epoch','ordinal','frames','audioHash','goalHash']
export function previewSealCurrent(root,secret,g,goalHash,now=Date.now()){
  const r=read(join(root,'speech-preview-seal.json'))
  return !!g&&g.expiresAtMs>now&&hex(goalHash)&&exact(r,[...sealFields,'mac'])&&r.kind==='speech-preview-seal'&&
    r.goalHash===goalHash&&['nonce','requestId','epoch','ordinal','frames','audioHash'].every(k=>r[k]===g[k])&&
    equal(r.mac,sign(secret,['kouwen-speech-preview-seal-v1',...sealFields.map(k=>r[k])]))
}
export function publishSpeechPreviewStatus(root,secret,ready){
  if(typeof ready!=='boolean')throw Error('KOUWEN_SPEECH_DENIED')
  const proof=sign(secret,['kouwen-speech-preview-status-v1',ready])
  if(!proof)throw Error('KOUWEN_SPEECH_DENIED')
  const temporary=join(root,'speech-preview-status.tmp')
  const fd=openSync(temporary,constants.O_CREAT|constants.O_EXCL|constants.O_WRONLY|constants.O_NOFOLLOW,0o600)
  try{writeFileSync(fd,JSON.stringify({kind:'speech-preview-status',ready,proof}))}
  finally{closeSync(fd)}
  renameSync(temporary,join(root,'speech-preview-status.json'))
}
