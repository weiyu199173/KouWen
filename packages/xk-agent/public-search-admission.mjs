/** An explicit official-DSH public-search profile's *local* admission.
 * No business goals are enumerated. A complete natural user utterance is
 * delivered intact; model can answer/plan without tools or choose web_search.
 */
import {writeFileSync,renameSync} from 'node:fs'
import {randomUUID} from 'node:crypto'
import {isAbsolute} from 'node:path'
export const name='kouwen-public-search-admission'
export const inject=['llm','tools']
const keys=(v,names)=>v&&typeof v==='object'&&!Array.isArray(v)&&
  Object.keys(v).length===names.length&&names.every(k=>Object.hasOwn(v,k))
const validPort=n=>Number.isSafeInteger(n)&&n>0&&n<65536
export function validPublicSearch(v){
  return keys(v,['searchPort','token','searchAllowed'])&&validPort(v.searchPort)&&
    typeof v.token==='string'&&/^kw-search-[A-Za-z0-9_-]{40,64}$/.test(v.token)&&typeof v.searchAllowed==='boolean'
}
const TOOL='web_search'
const knownBlock=b=>b&&(
  b.type==='text'&&typeof b.text==='string'||
  b.type==='tool-call'&&b.name===TOOL&&typeof b.arguments==='string'||
  (b.type==='tool-addition'||b.type==='tool-removal')&&b.toolName===TOOL)
export function apply(ctx,config){
  if(!keys(config,['rootSessionId','evidenceFile','searchAllowed'])||
     !/^session-[a-f0-9]{32}$/.test(config.rootSessionId)||!isAbsolute(config.evidenceFile)||
     typeof config.searchAllowed!=='boolean')throw Error('Invalid public-search admission')
  let streams=0,tools=0,denied=0
  const report=()=>{
    const tmp=config.evidenceFile+'.'+randomUUID()
    writeFileSync(tmp,JSON.stringify({streams,tools,denied}),{flag:'wx',mode:0o600})
    renameSync(tmp,config.evidenceFile)
  }
  ctx.on('llm/stream',(req,next)=>{
    let valid=false
    try {
      valid=req.signal?.aborted===false&&req.sessionId===config.rootSessionId&&req.provider==='deepseek-official'&&
        req.model==='deepseek-flash'&&req.maxTokens===1024&&req.reasoningEffort==='off'&&req.purpose===undefined&&
        // Locked rc.4's original agent omits the tools property when its
        // registry is empty. Only the explicitly NO-search profile may
        // interpret genuine absence as zero tools. Do not treat own
        // undefined/null, inherited properties, or any nonempty list as zero.
        (config.searchAllowed
          ? Array.isArray(req.tools)&&(req.tools.length===0||req.tools.length===1&&req.tools[0]?.name===TOOL)
          : !('tools' in req)&&req.tools===undefined||
            Object.hasOwn(req,'tools')&&Array.isArray(req.tools)&&req.tools.length===0)&&
        Array.isArray(req.messages)&&req.messages.every(m=>Array.isArray(m?.content)&&m.content.every(
          config.searchAllowed?knownBlock:b=>b?.type==='text'&&typeof b.text==='string'))&&
        Buffer.byteLength(JSON.stringify({messages:req.messages,tools:req.tools,toolHistory:req.toolHistory}))<=65536&&
        streams<2&&(streams===0||tools===1)
    }catch{/* malformed local request is never admitted */}
    if(!valid){denied++;report();throw Error('KOUWEN_PUBLIC_STREAM_DENIED')}
    streams++;report();return next()
  },{global:true})
  ctx.on('tools/pre-execute',async(exec,next)=>{
    if(!config.searchAllowed||exec?.agent?.session?.id!==config.rootSessionId||
       exec?.name!==TOOL||exec?.signal?.aborted!==false||exec.host!==undefined||exec.parent!==undefined||tools!==0){
      denied++;report();return {kind:'deny',reason:'KOUWEN_PUBLIC_TOOL_DENIED'}
    }
    tools++;report();const decision=await next()
    return exec.signal.aborted?{kind:'cancel'}:decision
  },{global:true})
  report()
}
