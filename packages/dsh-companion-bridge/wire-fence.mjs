import {AsyncLocalStorage} from 'node:async_hooks'
import {leaseFor,live,streamDenial,exact,PERSONA,MODEL,MAX_TOKENS,revisionChecks} from './contract.mjs'

// Verified alpha1 provider builds these exact Messages fields before calling
// its extension registry, then fetch(messagesURL, { redirect:'error', ... }).
export function wireBody(l,body){
  if(!l||!body||typeof body!=='object'||Array.isArray(body))return false
  const allowed=new Set(['model','stream','messages','max_tokens','thinking','system','tools','temperature','stop_sequences'])
  if(Object.keys(body).some(k=>!allowed.has(k))||body.model!==MODEL||body.stream!==true||
    body.max_tokens!==MAX_TOKENS||!exact(body.thinking,['type'])||body.thinking.type!=='disabled'||
    (body.system!==undefined&&body.system!==PERSONA)||
    (body.tools!==undefined&&(!Array.isArray(body.tools)||body.tools.length!==0))||
    (body.stop_sequences!==undefined&&(!Array.isArray(body.stop_sequences)||body.stop_sequences.length!==0))||
    (body.temperature!==undefined&&(!Number.isFinite(body.temperature)||body.temperature<0||body.temperature>2))||
    !Array.isArray(body.messages))return false
  const revision=revisionChecks(l)
  if(revision)return revision.wireMatches(body)
  if(body.messages.length!==1)return false
  const m=body.messages[0]
  return exact(m,['role','content'])&&m.role==='user'&&Array.isArray(m.content)&&m.content.length===1&&
    exact(m.content[0],['type','text'])&&m.content[0].type==='text'&&m.content[0].text===l.goal
}

export function installWireFence(ctx,endpoint){
  const scope=new AsyncLocalStorage(),marker=Symbol.for('cordis.original')
  // Locked Cordis traceable service getters return shadow-method proxies
  // that are freshly allocated. Own the actual service receiver instead.
  const getService=()=>{const view=ctx.deepseekLlmApiExtensions;return view?.[marker]??view}
  const service=getService()
  const originalFetch=globalThis.fetch,originalPrepare=service?.prepare,originalHeaders=service?.headers
  const prepareDescriptor=service&&Object.getOwnPropertyDescriptor(service,'prepare')
  const headersDescriptor=service&&Object.getOwnPropertyDescriptor(service,'headers')
  if(typeof originalFetch!=='function'||typeof originalPrepare!=='function'||typeof originalHeaders!=='function')throw Error('KOUWEN_WIRE_UNAVAILABLE')
  const hostname=new URL(endpoint).hostname
  let enabled=true
  const valid=l=>enabled&&live(l)&&l.signal?.aborted===false&&l.streamed===1
  const wrappedPrepare=async function(request){
    const l=leaseFor(request?.sessionId)
    if(!l)return originalPrepare.call(this,request)
    // Do not invoke official session-log/inventory extension providers for
    // this own text-only task; no extra fields may escape the actual base body.
    if(!intact()||scope.getStore()!==l||!valid(l)||l.wirePrepared!==0||
      request.hostname!==hostname||request.purpose!==undefined||request.signal?.aborted!==false||!wireBody(l,request.body))
      throw Error('KOUWEN_WIRE_DENIED')
    l.wirePrepared=1
    return {fields:{},accept:async()=>{}}
  }
  const wrappedHeaders=function(request){
    const l=leaseFor(request?.sessionId)
    if(!l)return originalHeaders.call(this,request)
    if(scope.getStore()!==l||!valid(l)||!intact()||l.wirePrepared!==1)throw Error('KOUWEN_WIRE_DENIED')
    return {}
  }
  const wrappedFetch=function(input,init){
    const l=scope.getStore()
    if(!l)return originalFetch.call(this,input,init)
    if(!intact()||!valid(l)||l.wirePrepared!==1||l.posts!==0||typeof input!=='string'||input!==endpoint||
      init?.method!=='POST'||init.redirect!=='error'||init.signal?.aborted!==false||
      typeof init.body!=='string'||Buffer.byteLength(init.body)>24576)throw Error('KOUWEN_WIRE_DENIED')
    const headers=init.headers
    const keys=Object.keys(headers??{})
    const allowedHeaders=new Set(['user-agent','content-type','accept','anthropic-version','x-deepseek-harness-user-id','x-deepseek-harness-session-id','x-api-key'])
    // The locked adapter constructs these lower-case fields itself. Check
    // credential presence only, never read or record the value.
    if(!headers||typeof headers!=='object'||Array.isArray(headers)||
      headers['x-deepseek-harness-session-id']!==l.id||!Object.hasOwn(headers,'x-api-key')||
      keys.some(k=>!allowedHeaders.has(k))||
      headers['content-type']!=='application/json'||headers.accept!=='text/event-stream'||headers['anthropic-version']!=='2023-06-01')throw Error('KOUWEN_WIRE_DENIED')
    let body
    try{body=JSON.parse(init.body)}catch{throw Error('KOUWEN_WIRE_DENIED')}
    if(JSON.stringify(body)!==init.body||!wireBody(l,body))throw Error('KOUWEN_WIRE_DENIED')
    l.posts=1
    // Leave the provider's official credential headers untouched and unread.
    // A local veto aborts this exact dispatch; already admitted remote work is
    // still unknown, never refunded/replayed.
    return originalFetch.call(this,input,{...init,signal:AbortSignal.any([init.signal,l.signal])})
  }
  function intact(){return enabled&&globalThis.fetch===wrappedFetch&&getService()===service&&service.prepare===wrappedPrepare&&service.headers===wrappedHeaders}
  function restore(key,wrapped,descriptor){
    if(service[key]!==wrapped)return
    if(descriptor)Object.defineProperty(service,key,descriptor)
    else delete service[key]
  }
  function dispose(){
    enabled=false
    if(globalThis.fetch===wrappedFetch)globalThis.fetch=originalFetch
    restore('prepare',wrappedPrepare,prepareDescriptor)
    restore('headers',wrappedHeaders,headersDescriptor)
  }
  try{
    service.prepare=wrappedPrepare;service.headers=wrappedHeaders;globalThis.fetch=wrappedFetch
    if(!intact())throw Error('KOUWEN_WIRE_UNAVAILABLE')
  }catch(error){dispose();throw error}
  async function* dispatch(l,req,next){
    const deny=code=>{l.streamGate=code;throw Error('KOUWEN_STREAM_DENIED')}
    if(!intact())deny('wire_fence_denied')
    const reason=streamDenial(l,req)
    if(reason!==null)deny(reason)
    const revision=revisionChecks(l)
    if(revision&&!revision.claim(req))deny('messages_denied')
    l.streamed=1;l.streamGate='admitted'
    let route=false
    try{route=await l.checkRoute()}catch(error){l.streamGate='route_or_current_denied';throw error}
    if(!route||!valid(l)||!intact()||req.signal.aborted)deny('route_or_current_denied')
    const source=await scope.run(l,()=>next())
    const iterator=scope.run(l,()=>source[Symbol.asyncIterator]())
    try{
      while(true){
        const result=await scope.run(l,()=>iterator.next())
        if(result.done)return
        yield result.value
      }
    }finally{await scope.run(l,()=>iterator.return?.())}
  }
  return {intact,dispose,dispatch}
}
