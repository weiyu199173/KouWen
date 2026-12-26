// MIT. Adapter for an exact accepted independent-root clarification.
// It borrows the mounted official TTS registry and explicit KouWen voice; it is
// not a new credential/provider, a renderer remote, or an enabled device.
const id=x=>typeof x==='string'&&/^[0-9a-f]{24,64}$/.test(x)
const hash=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x)
const exact=(x,keys)=>x&&typeof x==='object'&&!Array.isArray(x)&&Object.keys(x).length===keys.length&&keys.every(k=>Object.hasOwn(x,k))
const answer=status=>Object.freeze({kind:'clarification-tts',status})
const raw=x=>x?.[Symbol.for('cordis.original')]??x
function shortSafeQuestion(text){
 if(typeof text!=='string'||!text.isWellFormed()||!text.trim()||
   /[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]/u.test(text)||
   /(?:密码|口令|密钥|令牌|验证码|私钥|凭据|身份证|银行卡|password|secret|bearer|api[ _-]?key|token|https?:|file:|@|\b(?:sk|pk|ghp|gho|xox[baprs])-|[A-Za-z0-9_-]{16,}|\d{8,}|\/Users\/|\/home\/|\/tmp\/|[A-Za-z]:[\/\\])/iu.test(text))return false
 // The original accepted speech is safety-checked without truncation.
 // Ordinary output has a separate short-sentence admission gate; only
 // an expressly requested detailed spoken candidate uses provider limits.
 return true
}
export function rootSpeechPreference(ctx){
 try{
  const own=ctx.get('kouwenClarificationSpeech')?.getSnapshot?.(),v=own?.value
  if(!exact(own,['revision','value'])||!Number.isSafeInteger(own.revision)||own.revision<0||
     typeof v?.enabled!=='boolean'||!['tide','stella'].includes(v.voice))return null
  // Legacy accepted boolean migrates only to system or off.
  if(exact(v,['enabled','voice']))return Object.freeze({revision:own.revision,mode:v.enabled?'system':'off',voice:v.voice,systemVoice:'default',rate:0})
  if(!exact(v,['enabled','voice','mode','systemVoice','rate'])||!['system','cloud','off'].includes(v.mode)||
     !['default','male1','female1'].includes(v.systemVoice)||!Number.isSafeInteger(v.rate)||v.rate< -100||v.rate>100)return null
  return Object.freeze({revision:own.revision,mode:v.enabled?v.mode:'off',voice:v.voice,systemVoice:v.systemVoice,rate:v.rate})
 }catch{return null}
}
export function createClarificationTts(ctx,{owner,enabled,current,claim,digest}){
 if(!owner||![enabled,current,claim,digest].every(x=>typeof x==='function'))throw Error('trusted native clarification ingress required')
 let active=null,closed=false
 const spent=new Set()
 const selected=()=>{
   try{
     if(closed||enabled()!==true||!ctx.get('readAloud'))return null
     const own=rootSpeechPreference(ctx)
     if(!own||own.mode!=='cloud')return null
     const voice=own.voice,service=ctx.get('textToSpeech'),snapshot=service?.snapshot?.()
     const p=snapshot?.providers?.find(p=>p.id===snapshot.selected)
     return p?.id==='deepseek-tts'&&p.availability?.phase==='ready'&&p.audio?.encoding==='pcm-s16le'&&
       Number.isSafeInteger(p.audio.sampleRate)&&p.audio.sampleRate>0&&Array.isArray(p.voices)&&p.voices.includes(voice)&&
       Number.isSafeInteger(p.maxCharacters)&&p.maxCharacters>0?{service,p,voice,revision:own.revision}:null
   }catch{return null}
 }
 const stop=a=>{
   if(!a||a.controller.signal.aborted)return
   a.controller.abort()
   if(a.opened&&!a.aborted){a.aborted=true;try{a.sink.abort()}catch{}}
 }
 return Object.freeze({
   available(){return selected()!==null},
   stop(who){if(who!==owner)return false;stop(active);return true},
   close(){closed=true;stop(active)},
   async run(who,request,signal,sink){
     const view=selected()
     if(who!==owner||active||!view||!signal||signal.aborted||!exact(request,['requestId','textHash'])||
       !id(request.requestId)||!hash(request.textHash)||spent.has(request.requestId)||
       !sink||!['begin','chunk','end','abort','current'].every(k=>typeof sink[k]==='function'))return answer('not_admitted')
     const permitted=()=>{try{return !closed&&enabled()===true&&current(request)===true&&signal.aborted===false}catch{return false}}
     if(!permitted())return answer('not_admitted')
     // Claim only the exact current Host-accepted clarify receipt, not raw
     // user text, a renderer-provided phrase, another reply or a model note.
     let accepted
     try{accepted=claim(owner,request)}catch{return answer('not_admitted')}
     const text=accepted?.text
     if(!exact(accepted,['requestId','kind','text'])||accepted.requestId!==request.requestId||!['clarify','reply','work_status','detailed_reply'].includes(accepted.kind)||!shortSafeQuestion(text)||
       accepted.kind!=='detailed_reply'&&Array.from(text).length>120||text.length>view.p.maxCharacters||digest(text)!==request.textHash||!permitted())return answer('not_admitted')
     spent.add(request.requestId)
     const a={controller:new AbortController(),sink,opened:false,aborted:false};active=a
     const check=()=>{
       try{const now=selected();return permitted()&&now!==null&&raw(now.service)===raw(view.service)&&
         now.p.id===view.p.id&&now.p.audio.sampleRate===view.p.audio.sampleRate&&now.voice===view.voice&&now.revision===view.revision&&
         (!a.opened||sink.current()===true)&&!a.controller.signal.aborted}catch{return false}
     }
     const retire=()=>{if(!check())stop(a)}
     const timer=setInterval(retire,50);signal.addEventListener('abort',()=>stop(a),{once:true,signal:a.controller.signal})
     let tail=null,bytes=0
     try{
       if(!check())return answer('not_admitted')
       // This trusted actual output sink must first acquire the separate
       // self-audio/microphone suppression witness. No audio request or
       // charges before that positive local witness.
       a.opened=await sink.begin(view.p.audio.sampleRate,view.voice,a.controller.signal)===true
       if(!a.opened||!check())return answer(a.controller.signal.aborted?'withdrawn':'not_admitted')
       const spec=view.service.resolve({text,voice:view.voice}) // per-read preference, never configure DSH
       if(spec.provider.info.id!==view.p.id||spec.voice!==view.voice||!check())return answer('not_admitted')
       for await(const incoming of view.service.synthesize(spec,a.controller.signal)){
         if(!check())return answer('withdrawn')
         if(!(incoming instanceof Uint8Array))return answer('unknown')
         let data=incoming;if(tail!==null){data=new Uint8Array(incoming.length+1);data[0]=tail;data.set(incoming,1)}tail=null
         if(data.byteLength%2){tail=data.at(-1);data=data.subarray(0,data.byteLength-1)}
         if(data.byteLength){if(await sink.chunk(data,a.controller.signal)!==true||!check())return answer('withdrawn');bytes+=data.byteLength}
       }
       if(!check())return answer('withdrawn')
       // Clean PCM EOF cannot establish that the service spoke every word.
       // A sink end acknowledgment is not user hearing or audio quality.
       if(!bytes||tail!==null||await sink.end(a.controller.signal)!==true||!check())return answer('unknown')
       a.opened=false
       return answer('stream_ended')
     }catch{return answer(a.controller.signal.aborted||!permitted()?'withdrawn':'unknown')}
     finally{
       clearInterval(timer);stop(a)
       if(a.opened&&!a.aborted){a.aborted=true;try{a.sink.abort()}catch{}}
       if(active===a)active=null
     }
   }
 })
}
