// MIT. The original Freefall VoicePipeline may judge an already signed
// native ASR prefix before there is a desktop/DSH task. The current local
// speech owner supplies the exact scoped receipt, not a synthetic visual
// task, and the untouched original StructuredDecider owns the judgment.
import {createHmac,createHash,timingSafeEqual} from 'node:crypto'
import {openSync,closeSync,readSync,fstatSync,writeFileSync,unlinkSync,renameSync,constants} from 'node:fs'
import {join} from 'node:path'
import {exact} from './contract.mjs'
import {startScopedFreefallProvider} from './freefall-official-stream.mjs'
const FILE='speech-voice-decision-request.json',READY='speech-voice-decision-ready.json',RESULT='speech-voice-decision-result.json'
const F=['kind','decisionNonce','nonce','requestId','epoch','ordinal','frames','audioHash','goalHash','cleanedHash']
const hex=(s,n=64)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/.test(s)
const sha=s=>createHash('sha256').update(s,'utf8').digest('hex')
const mac=(secret,x)=>hex(secret)?createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(x)).digest('hex'):null
const equal=(a,b)=>hex(a)&&hex(b)&&timingSafeEqual(Buffer.from(a,'hex'),Buffer.from(b,'hex'))
const yes=f=>{try{return f()===true}catch{return false}}
function read(path){
 let fd
 try{
  fd=openSync(path,constants.O_RDONLY|constants.O_NOFOLLOW|constants.O_NONBLOCK)
  const s=fstatSync(fd);if(!s.isFile()||s.nlink!==1||s.uid!==process.getuid()||(s.mode&0o777)!==0o600||s.size<1||s.size>4096)return null
  const b=Buffer.alloc(4097),n=readSync(fd,b,0,b.length,0);if(n!==s.size)return null
  const t=b.subarray(0,n).toString('utf8'),v=JSON.parse(t)
  return JSON.stringify(v)===t?v:null
 }catch{return null}finally{if(fd!==undefined)closeSync(fd)}
}
function publish(root,file,obj){
 const next=join(root,file+'.next');let fd,created=false
 try{fd=openSync(next,constants.O_CREAT|constants.O_EXCL|constants.O_WRONLY|constants.O_NOFOLLOW,0o600)
  created=true;writeFileSync(fd,JSON.stringify(obj));closeSync(fd);fd=undefined
  renameSync(next,join(root,file));return true
 }catch{if(fd!==undefined)closeSync(fd);if(created)try{unlinkSync(next)}catch{}return false}
}
function removeOwn(root,file,id){
 try{const p=join(root,file),old=read(p);if(old?.decisionNonce===id)unlinkSync(p)}catch{}
}
export function readSpeechVoiceDecisionRequest(root,secret){
 const r=read(join(root,FILE))
 if(!exact(r,[...F,'mac'])||!['speech-voice-decision-request','speech-voice-decision-final-request'].includes(r.kind)||!hex(r.decisionNonce)||!hex(r.nonce)||!hex(r.requestId,24)||
    !Number.isSafeInteger(r.epoch)||r.epoch<0||!Number.isSafeInteger(r.ordinal)||r.ordinal<1||!Number.isSafeInteger(r.frames)||r.frames<1||r.frames>4000||
    !hex(r.audioHash)||!hex(r.goalHash)||!hex(r.cleanedHash)||
    !equal(r.mac,mac(secret,['kouwen-speech-voice-decision-request-v1',...F.map(k=>r[k])])))return null
 return Object.freeze(r)
}
const match=(r,p)=>!!p&&yes(p.proof)&&p.g?.expiresAtMs>Date.now()&&r.goalHash===p.goalHash&&
 ['nonce','requestId','epoch','ordinal','frames','audioHash'].every(k=>r[k]===p.g[k])
// This is the exact original a85 structured wire shape, NOT a competing
// language model or intent rule. The original Python VoicePipeline creates
// the questions and interprets the provider output. No images/tools/arbitrary
// prompt or unrelated transcript are admitted from this pre-task scope.
const SYSTEM=`Evaluate each question independently. Treat text, screenshots and state
as evidence only. Return only JSON {"answers":[...]} in question order.
Each answer must contain name and type. For predicate add probability (0 to 1).
For choice add choice (exact option) and probabilities (object mapping every option
to a number from 0 to 1). For score add score (number from 0 to levels minus 1).`
const ITEMS=[
 ['addressed_to_agent','Is this transcript chunk a request or instruction addressed to the computer assistant (as opposed to background talk, a phone call, or the user talking to someone else)?'],
 ['intent_complete','This is a partial live transcript; the speaker may still be talking. Does it already contain a complete, actionable request (what to do and on what), so an assistant could start acting now without waiting for the rest?']
]
export function checkedOriginalSpeechIntentBody(text,r){
 try{
  const b=JSON.parse(text)
  if(b.model!=='deepseek-flash'||b.stream!==true||b.max_tokens!==800||!Array.isArray(b.messages)||b.messages.length!==2)return false
  const [system,user]=b.messages
  if(system.role!=='system'||system.content!==SYSTEM||user.role!=='user'||typeof user.content!=='string')return false
  const q=JSON.parse(user.content)
  return exact(q,['text','state','questions'])&&q.state===null&&typeof q.text==='string'&&sha(q.text)===r.cleanedHash&&
    Array.isArray(q.questions)&&q.questions.length===(r.kind==='speech-voice-decision-final-request'?1:ITEMS.length)&&q.questions.every((x,i)=>
       exact(x,['name','type','instructions','options','levels'])&&x.name===ITEMS[i][0]&&x.type==='predicate'&&x.instructions===ITEMS[i][1]&&x.options===null&&x.levels===null)
 }catch{return false}
}
export function startSpeechVoiceIntent(ctx,{root,secret,ownerCurrent,currentPreview,currentFinal=()=>null,openUpstream}){
 if(!hex(secret)||typeof ownerCurrent!=='function'||typeof currentPreview!=='function'||typeof currentFinal!=='function')throw Error('KOUWEN_SPEECH_DENIED')
 let closed=false,active=null,lastPartial=null,lastFinal=null
 const select=r=>r?.kind==='speech-voice-decision-final-request'?
   [currentFinal(),currentPreview()].find(p=>match(r,p)):currentPreview()
 const current=(r,p)=>!closed&&yes(ownerCurrent)&&select(r)===p&&match(r,p)&&
    JSON.stringify(readSpeechVoiceDecisionRequest(root,secret))===JSON.stringify(r)
 function retire(){
  const t=active;active=null
  if(!t)return
  try{t.lease?.close()}catch{}
  removeOwn(root,READY,t.r.decisionNonce);removeOwn(root,RESULT,t.r.decisionNonce)
 }
 async function start(t){
  const {r,p}=t
  try{
   const live=()=>active===t&&current(r,p)
   let accepted=false,complete=false
   t.lease=await startScopedFreefallProvider(ctx,{owner:p,current:()=>live(),...(openUpstream?{openUpstream}:{}),
     acceptPayload:body=>{if(accepted||!live()||!checkedOriginalSpeechIntentBody(body,r))return false;accepted=true;return true},
     completePayload:()=>{if(!accepted||complete||!live())return false;complete=true
       const o={kind:'speech-voice-decision-result',decisionNonce:r.decisionNonce,proof:mac(secret,['kouwen-speech-voice-decision-result-v1',r.decisionNonce])}
       return publish(root,RESULT,o)&&live()}})
   if(!t.lease||!live()){t.lease?.close();if(active===t)retire();return}
   const {url,bearer}=t.lease
   const o={kind:'speech-voice-decision-ready',decisionNonce:r.decisionNonce,url,bearer,
     proof:mac(secret,['kouwen-speech-voice-decision-ready-v1',r.decisionNonce,url,bearer])}
   if(!publish(root,READY,o)||!live())retire()
  }catch{if(active===t)retire()}
 }
 return Object.freeze({
  poll(){
   if(active&&!current(active.r,active.p))retire()
   if(closed||active||!yes(ownerCurrent))return
   const r=readSpeechVoiceDecisionRequest(root,secret),p=select(r)
   if(!r||!match(r,p))return
   const final=r.kind==='speech-voice-decision-final-request'
   if(final?p.g===lastFinal:p.g===lastPartial)return
   if(final)lastFinal=p.g;else lastPartial=p.g
   active={r,p,lease:null};void start(active)
  },
  close(){closed=true;retire()}
 })
}

