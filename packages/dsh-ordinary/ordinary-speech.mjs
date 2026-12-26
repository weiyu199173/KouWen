// Same official runtime: ordinary-only speculative pause transcription,
// promoted solely by an exact native hard-seal receipt. Old P7 source is untouched.
// Uses the existing alpha1/alpha2-byte-identical provider and signed channel.
// A speech receipt is not an ordinary task grant. No task/model/UI here.
import {lstatSync,realpathSync} from 'node:fs'
import {join} from 'node:path'
import {exact} from './contract.mjs'
import {readSpeechGrant,publishSpeechProviderStatus} from './speech-contract.mjs'
import {runSpeechChannel} from './speech-bridge.mjs'
import {readSpeechPreviewGrant,previewSealCurrent,publishSpeechPreviewStatus} from './speech-preview-contract.mjs'
import {loadOfficialSpeechServices,transcribeApprovedOfficialSpeech} from './speech-provider.mjs'
import {startSpeechVoiceIntent} from './freefall-speech-intent.mjs'

const REF=['epoch','ordinal','nonce','requestId','goalHash']
const hex=(x,n)=>typeof x==='string'&&x.length===n&&/^[a-f0-9]+$/.test(x)
function refMatches(g,ref,goalHash){
  return exact(ref,REF)&&Number.isSafeInteger(ref.epoch)&&Number.isSafeInteger(ref.ordinal)&&
    hex(ref.nonce,64)&&hex(ref.requestId,24)&&hex(ref.goalHash,64)&&ref.goalHash===goalHash&&
    ['epoch','ordinal','nonce','requestId'].every(k=>ref[k]===g[k])
}
function newer(a,b){return b===null||a.epoch>b.epoch||a.epoch===b.epoch&&a.ordinal>b.ordinal}
function sameUtterance(a,b){return !!a&&!!b&&a.epoch===b.epoch&&a.ordinal===b.ordinal}

// A single latest receipt and attempted speculative grant, not an unbounded
// history or reused nonce set. Keep the attempt even if the ASR result was
// unknown or the credentials were revoked: the identical waveform must not
// make a second paid request by entering the final lane.
export function createSpeechReceipts(){
  let latest=null,active=null,done=null,preview=null,attemptedWaves=new Set()
  // The original EarlyTranscriber can discard one result after real speech
  // resumes and later transcribe a longer prefix of the same utterance.
  // The trusted reader's append-only wave attestation is independently
  // constrained by signed frame count and a new sent-wave hash. Remember
  // all wave attempts only within the one latest utterance (<=4000 frames).
  const extendsPreview=g=>sameUtterance(g,preview)&&g.frames>preview.frames&&!attemptedWaves.has(g.audioHash)
  const canPreview=g=>!active&&newer(g,latest)&&(newer(g,preview)||extendsPreview(g))
  function begin(g,sealed){
    if(active||!newer(g,latest))return false
    if(sealed?g!==preview:preview!==null&&!newer(g,preview)&&!extendsPreview(g))return false
    latest=g;active=g;done=null;return true
  }
  return Object.freeze({
    canPreview,
    beginPreview(g){
      if(!canPreview(g))return false
      if(!sameUtterance(g,preview))attemptedWaves=new Set()
      attemptedWaves.add(g.audioHash);preview=g;return true
    },
    begin(g){return begin(g,false)},
    beginSealed(g){return begin(g,true)},
    finish(g,goalHash,current){
      if(active!==g)return false
      active=null
      const proof=()=>{try{return typeof current==='function'&&current()===true}catch{return false}}
      done=proof()&&hex(goalHash,64)?{g,goalHash,proof}:null
      return !!done
    },
    invalidate(){active=null;done=null},
    current(){return done?.proof()?done:null},
    claim(ref,goalHash){
      if(active&&refMatches(active,ref,goalHash))return null
      if(!done||!refMatches(done.g,ref,goalHash)||done.goalHash!==goalHash)return false
      const valid=done.proof();done=null;return valid
    }
  })
}
function privateDir(root){
  try{
    const s=lstatSync(root)
    return realpathSync(root)===root&&s.isDirectory()&&s.uid===process.getuid()&&(s.mode&0o777)===0o700
  }catch{return false}
}
function socketOwned(path){
  try{
    const s=lstatSync(path)
    return s.isSocket()&&s.uid===process.getuid()&&(s.mode&0o777)===0o600
  }catch{return false}
}

// Actual ordinary receipt manager transition. Until the exact signed
// prospective PCM's hard-seal fact exists, the preview cannot become a
// normal claimable speech receipt.
export function promoteSealedPreview(receipts,root,secret,p,now=Date.now()){
  if(!p||typeof p.proof!=='function'||!yesProof(p.proof)||!previewSealCurrent(root,secret,p.g,p.goalHash,now))return false
  return receipts.beginSealed(p.g)&&receipts.finish(p.g,p.goalHash,p.proof)
}
function yesProof(f){try{return f()===true}catch{return false}}

export function startOrdinarySpeech(ctx,{root,secret,ownerCurrent,originalVoiceIntent=false}){
  if(typeof ownerCurrent!=='function'||!hex(secret,64)||typeof originalVoiceIntent!=='boolean')throw Error('KOUWEN_SPEECH_DENIED')
  const receipts=createSpeechReceipts()
  let closed=false,active=null,services=null,status=null,previewDone=null
  const owner=()=>{try{return !closed&&ownerCurrent()===true&&privateDir(root)}catch{return false}}
  const voiceIntent=originalVoiceIntent?startSpeechVoiceIntent(ctx,{root,secret,ownerCurrent:()=>owner()&&services?.providerCurrent()===true,currentPreview:()=>previewDone,currentFinal:()=>receipts.current()}):null
  function provider(){
    try{
      // No account token, Key lookup, model request or configuration read
      // performed by the readiness observation.
      const s=loadOfficialSpeechServices(ctx)
      return s.providerCurrent()&&s.deepseekAuth.routeKind('deepseek-official')==='api-key'?s:null
    }catch{return null}
  }
  function publish(ready){
    if(status===ready)return
    try{publishSpeechProviderStatus(root,secret,ready);status=ready}catch{status=null;return}
    // Optional preview readiness cannot retire a healthy complete channel.
    try{publishSpeechPreviewStatus(root,secret,ready)}catch{}
  }
  function revoke(){
    receipts.invalidate();previewDone=null;voiceIntent?.poll()
    if(active)active.controller.abort()
    services=null
    if(owner())publish(false)
  }
  for(const event of ['loader/volatile-update','llm/adapters-updated','credentials/reference-updated','credentials/record-updated'])
    ctx.on(event,revoke,{global:true})
  ctx.on('loader/partial-dispose',entry=>{
    if(services&&(entry===services.providerEntry||!services.providerCurrent()))revoke()
  },{global:true})
  async function run(g,path,s,preview=false){
    const controller=new AbortController(),ticket={g,controller,preview}
    active=ticket
    const proof=()=>owner()&&s.providerCurrent()&&s.deepseekAuth.routeKind('deepseek-official')==='api-key'
    try{
      const goalHash=await runSpeechChannel(g,secret,path,controller,scope=>
        transcribeApprovedOfficialSpeech(s,{...scope,current:()=>owner()&&scope.current()&&s.providerCurrent()}))
      if(preview){
        // Do not call receipts.begin/finish on a speculative result.
        // It cannot be used by the ordinary task receiver yet.
        if(proof())previewDone={g,goalHash,proof}
      }else receipts.finish(g,goalHash,proof)
    }catch{if(!preview)receipts.finish(g,null,()=>false)}
    finally{if(active===ticket)active=null}
  }
  function promote(){
    const p=previewDone
    if(!p)return false
    if(!p.proof()||p.g.expiresAtMs<=Date.now()){previewDone=null;return false}
    if(!previewSealCurrent(root,secret,p.g,p.goalHash))return false
    previewDone=null
    return promoteSealedPreview(receipts,root,secret,p)
  }
  function poll(){
    if(!owner()){revoke();return}
    voiceIntent?.poll()
    if(active)return
    services=provider();publish(services!==null)
    if(!services)return
    promote()
    const path=join(root,'speech.sock')
    if(socketOwned(path)){
      const g=readSpeechGrant(root,secret)
      if(g&&receipts.begin(g)){previewDone=null;void run(g,path,services);return}
    }
    const previewPath=join(root,'speech-preview.sock')
    if(!socketOwned(previewPath))return
    const g=readSpeechPreviewGrant(root,secret)
    if(g&&receipts.beginPreview(g)){
      previewDone=null;void run(g,previewPath,services,true)
    }
  }
  return Object.freeze({
    poll,
    claim(ref,goalHash){
      if(!owner()||!services?.providerCurrent())return false
      if(active?.preview&&refMatches(active.g,ref,goalHash))return null
      promote()
      return receipts.claim(ref,goalHash)
    },
    close(){closed=true;voiceIntent?.close();revoke()}
  })
}

