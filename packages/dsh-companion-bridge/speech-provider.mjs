// MIT. A short-lived provider registration inside the *existing* official
// SpeechToText service. Not a second ASR client, Agent or credential store.
// The original provider owns WAV validation, multipart, HTTP and response.
// No entrypoint invokes this yet without the explicit companion speech lease.
const PROVIDER_ID='kouwen-approved-deepseek-asr'
const ASR_URL='https://api.deepseek.com/v1/tools/asr'
const MAX_FRAMES=666
const MAX_PCM=MAX_FRAMES*960
const path='/v1/tools/asr'
const err=()=>Error('KOUWEN_SPEECH_SCOPE_DENIED')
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
// Resolve the *existing installed official provider* from this companion's
// actual package location, not a second ASR or credential store. Importing
// the module does not register, send, inspect credentials, or open a device.
export async function loadOfficialSpeechProvider(){
  const {apply}=await import('@deepseek-ai/dsh-speech-to-text-deepseek')
  if(typeof apply!=='function')throw err()
  return apply
}
export async function loadOfficialSpeechServices(ctx){
  const speechToText=ctx.get('speechToText'),deepseekAuth=ctx.deepseekAuth
  if(!speechToText||typeof speechToText.register!=='function'||typeof speechToText.resolve!=='function'||
     typeof speechToText.transcribe!=='function'||!deepseekAuth||typeof deepseekAuth.candidates!=='function'||
     typeof deepseekAuth.routeKind!=='function')throw err()
  const providerApply=await loadOfficialSpeechProvider()
  return {speechToText,deepseekAuth,providerApply}
}

// Only the explicitly approved API-key route at this exact absolute URL.
// Do not inspect or copy the authorization's headers/reference/value: the
// official provider receives the original official service's authorization.
export function scopedApiKeyCandidates(auth,request,endpoint,signal,current){
  if(!exactShape(request))throw err()
  readCurrent(current,signal)
  if(request.billing==='account')return [] // no account lookup or fallback
  if(auth.routeKind('deepseek-official')!=='api-key')throw err()
  const candidates=auth.candidates({consumer:request.consumer,accepts:['api-key'],
    billing:'api-key',destination:{url:endpoint}})
  if(!Array.isArray(candidates)||candidates.length!==1)throw err()
  const c=candidates[0]
  if(c?.kind!=='api-key'||c.endpoint!==endpoint||'unresolved' in c||
     typeof c.configured!=='function'||typeof c.resolve!=='function')throw err()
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
  {speechToText,deepseekAuth,providerApply},
  {audio,frames,signal,current},endpoint
){
  if(typeof current!=='function'||!(signal instanceof AbortSignal)||typeof providerApply!=='function'||
     !Buffer.isBuffer(audio)||!Number.isInteger(frames)||frames<1||frames>MAX_FRAMES||
     audio.byteLength!==44+frames*960)throw err()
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
