import {leaseFor,live,PROVIDER,MODEL,MAX_TOKENS} from './contract.mjs'
export const name='kouwen-request-fence'
export function apply(ctx){
  // Only the dedicated official AgentPreset, never the user's other modes.
  ctx.on('agent/request',async(event,next)=>{
    const l=leaseFor(event?.agent?.session?.id)
    if(!live(l)||!l.accepted||l.prepared!==0||event.signal?.aborted!==false)throw Error('KOUWEN_SCOPE_DENIED')
    l.prepared=1
    const base=await next()
    if(!live(l)||base?.provider!==PROVIDER||base.model!==MODEL||base.reasoningEffort!=='off'||
       !await l.checkRoute()||!live(l)||event.signal.aborted)throw Error('KOUWEN_SCOPE_DENIED')
    return {...base,maxTokens:MAX_TOKENS}
  })
  ctx.on('agent/request-finish',(event,next)=>{
    if(leaseFor(event?.agent?.session?.id))return undefined
    return next()
  },{prepend:true})
}
