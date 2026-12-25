import {leaseFor,live,PROVIDER,MODEL,MAX_TOKENS,revisionChecks} from './contract.mjs'
export const name='kouwen-request-fence'
export function apply(ctx){
  // Only the dedicated official AgentPreset, never the user's other modes.
  ctx.on('agent/request',async(event,next)=>{
    const l=leaseFor(event?.agent?.session?.id)
    const deny=code=>{if(l)l.requestGate=code;throw Error('KOUWEN_SCOPE_DENIED')}
    if(!live(l)||!l.accepted||l.prepared!==0||event.signal?.aborted!==false)deny('scope_denied')
    const revision=revisionChecks(l)
    if(revision&&!revision.prepared(event))deny('scope_denied')
    l.prepared=1;l.requestGate='original_prepare'
    let base
    try{base=await next()}catch(error){l.requestGate='original_failed';throw error}
    if(!live(l))deny('scope_retired')
    if(base?.provider!==PROVIDER)deny('provider_denied')
    if(base.model!==MODEL)deny('model_denied')
    if(base.reasoningEffort!=='off')deny('reasoning_denied')
    let route=false
    try{route=await l.checkRoute()}catch(error){l.requestGate='route_denied';throw error}
    if(!route)deny('route_denied')
    if(!live(l)||event.signal.aborted)deny('scope_retired')
    l.requestGate='admitted'
    return {...base,maxTokens:MAX_TOKENS}
  })
  ctx.on('agent/request-finish',(event,next)=>{
    if(leaseFor(event?.agent?.session?.id))return undefined
    return next()
  },{prepend:true})
}
