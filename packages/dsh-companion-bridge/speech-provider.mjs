// MIT. A short-lived provider registration inside the *existing* official
// SpeechToText service. Not a second ASR client, Agent or credential store.
// The original provider owns WAV validation, multipart, HTTP and response.
// No entrypoint invokes this yet without the explicit companion speech lease.
import {createHash} from 'node:crypto'
const PROVIDER_ID='kouwen-approved-deepseek-asr'
const ASR_URL='https://api.deepseek.com/v1/tools/asr'
const MAX_FRAMES=666
const MAX_PCM=MAX_FRAMES*960
const path='/v1/tools/asr'
const readinessStages=new Set(['services_missing','official_row_missing','official_row_inactive',
  'official_provider_identity','official_provider_changed','api_key_route_missing','api_key_candidate_missing','api_key_not_configured'])
const err=stage=>Object.assign(Error('KOUWEN_SPEECH_SCOPE_DENIED'),readinessStages.has(stage)?{readinessStage:stage}:{})
export function speechReadinessStage(error){
  return readinessStages.has(error?.readinessStage)?error.readinessStage:'unconfirmed'
}
function exactShape(r){
  return r!==null&&typeof r==='object'&&r.consumer==='speech-to-text-deepseek'&&
    Array.isArray(r.accepts)&&r.accepts.length===2&&r.accepts[0]==='account'&&r.accepts[1]==='api-key'&&
    (r.billing==='account'||r.billing==='api-key')&&
    r.destination!==null&&typeof r.destination==='object'&&
    Object.keys(r.destination).length===1&&r.destination.path===path&&
    Object.keys(r).length===4
}
function readCurrent(check,signal){
  signal.throwIfAborted()
  if(check()!==true)throw err()
}
// Use the official Loader's already-loaded module namespace. This is the
// existing Voice Input row in the original Desktop Host, not a package
// import from the companion's optional peer or a second runtime.
const OFFICIAL_ROW='speech-to-text-deepseek'
const OFFICIAL_PACKAGE='@deepseek-ai/dsh-speech-to-text-deepseek'
// Exact public 0.4.0-rc.1 stable Linux shipped apply function source fingerprint;
// the original complete AppImage and provider lib SHA were independently
// verified. This fingerprint is not a whole-module source hash.
const APPLY_HASH='d6e646f62f7abab6679f9df0ed1cca0ce0abbb54453ae26ae202982fbeb456d1'
const raw=value=>value?.[Symbol.for('cordis.original')]??value
function sameEntry(a,b){return raw(a)===raw(b)}
export function loadOfficialSpeechServices(ctx){
  const speechToText=ctx.get('speechToText'),deepseekAuth=ctx.get('deepseekAuth'),loader=ctx.get('loader')
  if(!speechToText||typeof speechToText.register!=='function'||typeof speechToText.resolve!=='function'||
     typeof speechToText.transcribe!=='function'||!deepseekAuth||typeof deepseekAuth.candidates!=='function'||
     typeof deepseekAuth.routeKind!=='function'||!loader||typeof loader.entries!=='function'||
     typeof loader.resolve!=='function')throw err('services_missing')
  // Read only fixed public plugin row identity, never any row config.
  // EntryTree.entries includes nested official bundle subtrees.
  const matches=[...loader.entries()].filter(e=>e.options?.id===OFFICIAL_ROW&&e.options?.name===OFFICIAL_PACKAGE)
  if(matches.length!==1)throw err('official_row_missing')
  const entry=matches[0],fiber=entry.fiber,moduleNamespace=entry.moduleNamespace,id=entry.id
  const providerApply=moduleNamespace?.apply
  if(entry.disabled!==false||!fiber)throw err('official_row_inactive')
  if(typeof id!=='string'||Object.prototype.toString.call(moduleNamespace)!=='[object Module]'||
     moduleNamespace.name!==OFFICIAL_ROW||typeof providerApply!=='function'||
     createHash('sha256').update(Function.prototype.toString.call(providerApply)).digest('hex')!==APPLY_HASH)throw err('official_provider_identity')
  const providerCurrent=()=>{
    try{
      const e=loader.resolve(id)
      return sameEntry(e,entry)&&e.options?.id===OFFICIAL_ROW&&e.options?.name===OFFICIAL_PACKAGE&&
        e.disabled===false&&e.fiber===fiber&&e.moduleNamespace===moduleNamespace&&
        raw(ctx.get('speechToText'))===raw(speechToText)&&raw(ctx.get('deepseekAuth'))===raw(deepseekAuth)&&
        raw(ctx.get('loader'))===raw(loader)
    }catch{return false}
  }
  if(!providerCurrent())throw err('official_provider_changed')
  return {speechToText,deepseekAuth,providerApply,providerCurrent,providerEntry:entry}
}

// Only the explicitly approved API-key route at this exact absolute URL.
// Do not inspect or copy the authorization's headers/reference/value: the
// official provider receives the original official service's authorization.
export function scopedApiKeyCandidates(auth,request,endpoint,signal,current){
  if(!exactShape(request))throw err()
  readCurrent(current,signal)
  if(request.billing==='account')return [] // no account lookup or fallback
  if(auth.routeKind('deepseek-official')!=='api-key')throw err('api_key_route_missing')
  const candidates=auth.candidates({consumer:request.consumer,accepts:['api-key'],
    billing:'api-key',destination:{url:endpoint}})
  if(!Array.isArray(candidates)||candidates.length!==1)throw err('api_key_candidate_missing')
  const c=candidates[0]
  if(c?.kind!=='api-key'||c.endpoint!==endpoint||'unresolved' in c||
     typeof c.configured!=='function'||typeof c.resolve!=='function')throw err('api_key_candidate_missing')
  return [{
    kind:'api-key',endpoint,
    async configured(){
      readCurrent(current,signal)
      const yes=await c.configured()
      readCurrent(current,signal)
      return yes===true
    },
    async resolve(caller){
      readCurrent(current,signal);caller.throwIfAborted()
      const result=await c.resolve(AbortSignal.any([signal,caller]))
      readCurrent(current,signal);caller.throwIfAborted()
      if(result===undefined)return undefined
      if(result?.kind!=='api-key'||result.endpoint!==endpoint)throw err()
      return result
    }
  }]
}
function safeText(text){
  return typeof text==='string'&&text.trim().length>0&&Array.from(text.trim()).length<=2000&&
    !/[\p{Cc}\p{Cf}\p{Cs}\p{Zl}\p{Zp}]/u.test(text.trim())
}
async function transcribe(
  {speechToText,deepseekAuth,providerApply,providerCurrent},
  {audio,frames,signal,current:sourceCurrent},endpoint
){
  if(typeof sourceCurrent!=='function'||!(signal instanceof AbortSignal)||typeof providerApply!=='function'||
     !Buffer.isBuffer(audio)||!Number.isInteger(frames)||frames<1||frames>MAX_FRAMES||
     audio.byteLength!==44+frames*960)throw err()
  const current=()=>sourceCurrent()===true&&(providerCurrent===undefined||providerCurrent()===true)
  readCurrent(current,signal)
  // Scope the published official plugin's original apply() to this one
  // registration. It captures a local view, not a mutation of deepseekAuth,
  // official provider selection, global fetch, or other sessions.
  const dispose=[]
  const local={
    speechToText:{register(provider){
      if(provider.info?.id!==PROVIDER_ID)throw err()
      return speechToText.register(provider)
    }},
    deepseekAuth:{candidates(request){
      return scopedApiKeyCandidates(deepseekAuth,request,endpoint,signal,current)
    }},
    // This short-lived registration is retired by the same companion
    // controller on source/credential/config withdrawal. The original
    // provider's readiness subscriptions need not leak a second listener.
    on(){return ()=>{}},
    effect(factory){const fn=factory();if(typeof fn==='function')dispose.push(fn)}
  }
  let result
  try{
    providerApply(local,{providerId:PROVIDER_ID,timeoutMs:30000,maxRequestBytes:MAX_PCM+44,
      maxDurationSeconds:20,maxResponseBytes:65536})
    readCurrent(current,signal)
    const spec=speechToText.resolve({providerId:PROVIDER_ID,audio,language:'auto'})
    if(spec.provider?.info?.id!==PROVIDER_ID||spec.audio!==audio)throw err()
    readCurrent(current,signal)
    result=await speechToText.transcribe(spec,signal)
    readCurrent(current,signal)
    if(!safeText(result?.text)||!Number.isFinite(result.audioSeconds)||result.audioSeconds<0||
       !Number.isFinite(result.inferenceSeconds)||result.inferenceSeconds<0)throw err()
  }finally{
    for(const fn of dispose.reverse())await fn()
  }
  readCurrent(current,signal)
  return result.text.trim()
}
// Verified non-secret ASR scope, before capture. No resolve()/API call or
// credential reference/value is read. The actual provider fingerprint is
// already independently constrained by loadOfficialSpeechServices.
export async function describeNativeListeningRecipient(services,signal){
  if(services.providerCurrent()!==true)throw err('official_provider_changed')
  if(services.deepseekAuth.routeKind('deepseek-official')!=='api-key')throw err('api_key_route_missing')
  const current=()=>services.providerCurrent()===true&&services.deepseekAuth.routeKind('deepseek-official')==='api-key'
  readCurrent(current,signal)
  const [candidate]=scopedApiKeyCandidates(services.deepseekAuth,
    {consumer:'speech-to-text-deepseek',accepts:['account','api-key'],billing:'api-key',destination:{path}},
    ASR_URL,signal,current)
  if(!candidate||await candidate.configured()!==true)throw err('api_key_not_configured')
  readCurrent(current,signal)
  const provider='deepseek-official',endpoint=ASR_URL
  const configuration=createHash('sha256').update(JSON.stringify([
    'kouwen-native-speech-receiver-v2',provider,endpoint,'api-key',OFFICIAL_ROW,OFFICIAL_PACKAGE])).digest('hex')
  return Object.freeze({provider,endpoint,configuration})
}
// Actual approved recipient is fixed, never configurable by renderer/model.
export function transcribeApprovedOfficialSpeech(services,scope){
  return transcribe(services,scope,ASR_URL)
}
// Used only by the owned fixture harness (which separately blocks external
// network). The sole supported substitute is numeric local /v1/tools/asr.
export function transcribeOwnedSpeechFixture(services,scope,origin){
  if(typeof origin!=='string'||!/^http:\/\/127\.0\.0\.1:[1-9][0-9]{0,4}$/.test(origin)||
     Number(origin.split(':').at(-1))>65535)throw err()
  return transcribe(services,scope,origin+path)
}
