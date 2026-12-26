// Same official runtime, repeated *separately* admitted complete utterances.
// Uses the existing alpha1/alpha2-byte-identical provider and signed channel.
// A speech receipt is not an ordinary task grant. No task/model/UI here.
import {lstatSync,realpathSync} from 'node:fs'
import {join} from 'node:path'
import {exact} from './contract.mjs'
import {readSpeechGrant,publishSpeechProviderStatus} from './speech-contract.mjs'
import {runSpeechChannel} from './speech-bridge.mjs'
import {loadOfficialSpeechServices,transcribeApprovedOfficialSpeech} from './speech-provider.mjs'

const REF=['epoch','ordinal','nonce','requestId','goalHash']
const hex=(x,n)=>typeof x==='string'&&x.length===n&&/^[a-f0-9]+$/.test(x)
function refMatches(g,ref,goalHash){
  return exact(ref,REF)&&Number.isSafeInteger(ref.epoch)&&Number.isSafeInteger(ref.ordinal)&&
    hex(ref.nonce,64)&&hex(ref.requestId,24)&&hex(ref.goalHash,64)&&ref.goalHash===goalHash&&
    ['epoch','ordinal','nonce','requestId'].every(k=>ref[k]===g[k])
}
function newer(a,b){return b===null||a.epoch>b.epoch||a.epoch===b.epoch&&a.ordinal>b.ordinal}

// A single latest receipt, not an unbounded history or reused nonce set.
// The signed parent channel additionally checks the original local source.
export function createSpeechReceipts(){
  let latest=null,active=null,done=null
  return Object.freeze({
    begin(g){
      if(active||!newer(g,latest))return false
      latest=g;active=g;done=null;return true
    },
    finish(g,goalHash,current){
      if(active!==g)return false
      active=null
      const proof=()=>{try{return typeof current==='function'&&current()===true}catch{return false}}
      done=proof()&&hex(goalHash,64)?{g,goalHash,proof}:null
      return !!done
    },
    invalidate(){active=null;done=null},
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

export function startOrdinarySpeech(ctx,{root,secret,ownerCurrent}){
  if(typeof ownerCurrent!=='function'||!hex(secret,64))throw Error('KOUWEN_SPEECH_DENIED')
  const receipts=createSpeechReceipts()
  let closed=false,active=null,services=null,status=null
  const owner=()=>{try{return !closed&&ownerCurrent()===true&&privateDir(root)}catch{return false}}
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
    try{publishSpeechProviderStatus(root,secret,ready);status=ready}catch{status=null}
  }
  function revoke(){
    receipts.invalidate()
    if(active)active.controller.abort()
    services=null
    if(owner())publish(false)
  }
  for(const event of ['loader/volatile-update','llm/adapters-updated','credentials/reference-updated','credentials/record-updated'])
    ctx.on(event,revoke,{global:true})
  ctx.on('loader/partial-dispose',entry=>{
    if(services&&(entry===services.providerEntry||!services.providerCurrent()))revoke()
  },{global:true})
  async function run(g,path,s){
    const controller=new AbortController(),ticket={g,controller}
    active=ticket
    try{
      const goalHash=await runSpeechChannel(g,secret,path,controller,scope=>
        transcribeApprovedOfficialSpeech(s,{...scope,current:()=>owner()&&scope.current()&&s.providerCurrent()}))
      receipts.finish(g,goalHash,()=>owner()&&s.providerCurrent()&&s.deepseekAuth.routeKind('deepseek-official')==='api-key')
    }catch{receipts.finish(g,null,()=>false)}
    finally{if(active===ticket)active=null}
  }
  function poll(){
    if(!owner()){revoke();return}
    if(active)return
    services=provider();publish(services!==null)
    if(!services)return
    const path=join(root,'speech.sock')
    if(!socketOwned(path))return
    const g=readSpeechGrant(root,secret)
    if(g&&receipts.begin(g))void run(g,path,services)
  }
  return Object.freeze({
    poll,
    claim(ref,goalHash){
      if(!owner()||!services?.providerCurrent())return false
      return receipts.claim(ref,goalHash)
    },
    close(){closed=true;revoke()}
  })
}
