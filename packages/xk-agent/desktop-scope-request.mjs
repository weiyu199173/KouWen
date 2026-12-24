/** Explicit owned local QA only: a model may ask a human to consider a
 * desktop scope. This is metadata, NOT a device, input, media or task grant.
 * It has no desktop/provider/Host callback or effect executor. */
import {defineTool} from '@deepseek-ai/dsh-tools'
import {writeFileSync,renameSync} from 'node:fs'
import {randomUUID} from 'node:crypto'
import {isAbsolute} from 'node:path'

export const name='kouwen-desktop-scope-request'
export const inject=['llm','tools']
export const REQUEST_TOOL='request_desktop_scope'
export const REQUEST_ACK='已记录本轮范围核对请求。没有授予权限、读取屏幕或执行输入；等待本人明确核对。'
export const validNeed=v=>v==='observe'||v==='operate'
const keys=(v,names)=>v&&typeof v==='object'&&!Array.isArray(v)&&
  Object.keys(v).length===names.length&&names.every(k=>Object.hasOwn(v,k))
const validArgs=v=>keys(v,['need'])&&validNeed(v.need)
const validRoot=id=>typeof id==='string'&&/^session-[a-f0-9]{32}$/.test(id)
const validCall=id=>typeof id==='string'&&/^[A-Za-z0-9_-]{1,160}$/.test(id)
const knownBlock=b=>b&&(
  b.type==='text'&&typeof b.text==='string'||
  b.type==='tool-call'&&b.name===REQUEST_TOOL&&typeof b.arguments==='string'||
  (b.type==='tool-addition'||b.type==='tool-removal')&&b.toolName===REQUEST_TOOL)

/** Gate uses actual immutable rc4 root/call/token/definition identities.
 * Only the settled normalized official result plus complete root turn can
 * become a private suggestion metadata field. No ordinary model prose. */
export function createDesktopRequestGate(rootSessionId,definition,{publish=()=>{}}={}){
  if(!validRoot(rootSessionId)||!definition||definition.name!==REQUEST_TOOL||typeof publish!=='function')
    throw Error('Invalid desktop-request fixture gate')
  let streams=0,toolAttempts=0,executed=false,settled=false,denied=0,need=null,reservation=null
  const snapshot=()=>Object.freeze({schema:1,streams,toolAttempts,executed,settled,denied,need})
  const report=()=>publish(snapshot())
  const reject=()=>{denied++;report();return false}
  const live=signal=>denied===0&&signal?.aborted===false
  const exact=exec=>live(exec?.signal)&&exec?.agent?.session?.id===rootSessionId&&
    exec.name===REQUEST_TOOL&&exec.definition===definition&&
    validCall(exec.callId)&&exec.rootCallId===exec.callId&&typeof exec.token==='symbol'&&
    exec.toolStep!==undefined&&exec.toolStep!==null&&exec.host===undefined&&exec.parent===undefined&&
    validArgs(exec.arguments)
  const reserved=exec=>exact(exec)&&reservation!==null&&exec.token===reservation.token&&
    exec.callId===reservation.callId&&exec.arguments.need===reservation.need
  function admitStream(req){
    let ok=false
    try{
      ok=live(req.signal)&&req.sessionId===rootSessionId&&req.provider==='deepseek-official'&&
        req.model==='deepseek-flash'&&req.maxTokens===512&&req.reasoningEffort==='off'&&req.purpose===undefined&&
        Array.isArray(req.tools)&&(req.tools.length===1&&req.tools[0]?.name===REQUEST_TOOL||streams===1&&req.tools.length===0)&&
        (req.toolHistory===undefined||Array.isArray(req.toolHistory.tools)&&req.toolHistory.tools.every(t=>t?.name===REQUEST_TOOL)&&
          Array.isArray(req.toolHistory.updates)&&req.toolHistory.updates.every(u=>Array.isArray(u.additions)&&u.additions.every(t=>t?.name===REQUEST_TOOL)))&&
        Array.isArray(req.messages)&&req.messages.every(m=>Array.isArray(m?.content)&&m.content.every(knownBlock))&&
        Buffer.byteLength(JSON.stringify({messages:req.messages,tools:req.tools,toolHistory:req.toolHistory}))<=65536&&
        (streams===0&&toolAttempts===0||streams===1&&settled&&toolAttempts===1)
    }catch{/* never admit malformed local request */}
    if(!ok)return reject()
    streams++;report();return true
  }
  function admitTool(exec){
    if(streams!==1||toolAttempts!==0||!exact(exec))return reject()
    reservation=Object.freeze({token:exec.token,callId:exec.callId,need:exec.arguments.need})
    toolAttempts++;report();return true
  }
  function execute(args,exec){
    if(streams!==1||toolAttempts!==1||executed||!reserved(exec)||!validArgs(args)||args.need!==reservation.need){
      reject();throw Error('Desktop scope request denied')
    }
    executed=true;report();return REQUEST_ACK
  }
  function settle(exec,result){
    if(!reserved(exec)||!executed||settled||result?.isError!==false||result.value!==REQUEST_ACK||
      !Array.isArray(result.content)||result.content.length!==1||result.content[0]?.type!=='text'||
      result.content[0].text!==REQUEST_ACK||result.additionalContexts!==undefined)return reject()
    settled=true;need=reservation.need;report();return true
  }
  return Object.freeze({snapshot,admitStream,admitTool,execute,settle})
}

/** Exact durable root result guard from locked rc4 BatchSettlement:
 * tool/call carries callId/name/arguments (raw JSON); tool/result carries the
 * corresponding tool message. Only its fixed canonical success may promote
 * this read-only request. No IDs, raw args or result prose are emitted. */
export function confirmedScopeRequest(result,root,evidence){
  if(!validRoot(root)||result?.sessionId!==root||result.finishReason!=='completed'||
    typeof result.finalResponse!=='string'||!result.finalResponse.trim()||!Array.isArray(result.events)||
    !keys(evidence,['schema','streams','toolAttempts','executed','settled','denied','need'])||
    evidence.schema!==1||evidence.denied!==0)return null
  // Lock rc4 Activity.record starts at the matching inbox receipt and
  // returns this root's events in wire order. No later successful frame may
  // override a prior failed/interrupted terminal in this single-use session.
  let prior=-1
  for(const event of result.events){
    if(!event||!Number.isSafeInteger(event.seq)||event.seq<=prior)return null
    prior=event.seq
  }
  // rc4 inbox.claim drains the one user receipt before step/start. This
  // legitimate empty deletion is NOT another receipt. Permit exactly that
  // own next-turn claim, not new insertion, canceled input, or old work.
  const inbox=result.events.filter(e=>e.type==='agent/inbox/spliced')
  const receipt=inbox[0],claim=inbox[1],rd=receipt?.data,cd=claim?.data
  const user=rd?.inserted?.[0]
  const oneUser=m=>m?.role==='user'&&m.source?.kind==='user'&&typeof m.id==='string'&&m.id.length>0&&
    Array.isArray(m.content)&&m.content.length===1&&m.content[0]?.type==='text'&&typeof m.content[0].text==='string'&&m.content[0].text.trim()
  if(inbox.length!==2||receipt!==result.events[0]||rd?.target!=='next-turn'||rd.start!==0||
    rd.removedCount!==undefined||rd.outcome!==undefined||!Array.isArray(rd.inserted)||rd.inserted.length!==1||!oneUser(user)||
    cd?.target!=='next-turn'||cd.start!==0||cd.removedCount!==1||cd.outcome!==undefined||
    !Array.isArray(cd.inserted)||cd.inserted.length!==0)return null
  const starts=result.events.filter(e=>e.type==='turn/start'),terminals=result.events.filter(e=>e.type==='turn/end')
  const steps=result.events.filter(e=>e.type==='step/start'),stepEnds=result.events.filter(e=>e.type==='step/end')
  const users=result.events.filter(e=>e.type==='user/message')
  if(starts.length!==1||terminals.length!==1||steps.length!==evidence.streams||stepEnds.length!==steps.length||!steps.length||
    users.length!==1||!oneUser(users[0].data)||users[0].data.id!==user.id||users[0].data.content[0].text!==user.content[0].text||
    !(receipt.seq<starts[0].seq&&starts[0].seq<claim.seq&&claim.seq<steps[0].seq&&steps[0].seq<users[0].seq))return null
  const turn=starts[0].data?.turn
  if(!Number.isSafeInteger(turn)||turn<0||result.events.some(e=>
    ['turn/start','step/start','step/end','assistant/message','tool/call','tool/result','turn/end'].includes(e.type)&&e.data?.turn!==turn))return null
  const terminal=terminals[0]
  const final=result.events.findLast(e=>e.type==='assistant/message')
  if(result.events.some(e=>e.seq>terminal.seq&&['turn/start','step/start','assistant/message','tool/call','tool/result'].includes(e.type)))return null
  const content=final?.data?.message?.content
  if(terminal?.data?.reason?.kind!=='completed'||!Number.isSafeInteger(terminal.seq)||
    !Number.isSafeInteger(final?.seq)||final.seq>=terminal.seq||users[0].seq>=final.seq||stepEnds.at(-1).seq<=final.seq||stepEnds.at(-1).seq>=terminal.seq||final.data?.interrupted===true||
    !Array.isArray(content)||!content.length||!content.every(b=>b?.type==='text'&&typeof b.text==='string')||
    !content.some(b=>b.text.trim())||content.map(b=>b.text).join('')!==result.finalResponse)return null
  const calls=result.events.filter(e=>e.type==='tool/call'),results=result.events.filter(e=>e.type==='tool/result')
  if(evidence.streams===1&&evidence.toolAttempts===0&&evidence.executed===false&&evidence.settled===false&&
    evidence.need===null&&calls.length===0&&results.length===0)return Object.freeze({need:null})
  if(evidence.streams!==2||evidence.toolAttempts!==1||evidence.executed!==true||evidence.settled!==true||
    !validNeed(evidence.need)||calls.length!==1||results.length!==1)return null
  const call=calls[0],returned=results[0],message=returned.data?.message
  const args=typeof call.data?.arguments==='string'&&/^\s*\{\s*"need"\s*:\s*"(observe|operate)"\s*\}\s*$/.exec(call.data.arguments)
  if(call.data?.name!==REQUEST_TOOL||!validCall(call.data.callId)||!args||args[1]!==evidence.need||
    !Number.isSafeInteger(call.seq)||!Number.isSafeInteger(returned.seq)||call.seq>=returned.seq||returned.seq>=final.seq||
    message?.role!=='tool'||message.toolCallId!==call.data.callId||message.isError!==false||
    !Array.isArray(message.content)||message.content.length!==1||message.content[0]?.type!=='text'||message.content[0].text!==REQUEST_ACK)
    return null
  return Object.freeze({need:evidence.need})
}

export function apply(ctx,config){
  if(!keys(config,['rootSessionId','evidenceFile'])||!validRoot(config.rootSessionId)||!isAbsolute(config.evidenceFile))
    throw Error('Invalid local desktop proposal configuration')
  let gate
  const definition=defineTool({
    name:REQUEST_TOOL,
    description:'Request the human to consider a desktop scope only if the complete current goal needs it. Use observe for screen observation or operate for possible computer input. This tool does not authorize, capture, send, or execute anything. Do not use it for ordinary text answers or when the goal can be answered without a desktop. Do not replace the user goal.',
    parameters:{need:{type:'string',required:true,enum:['observe','operate'],description:'Requested type, not an authorization or operation'}},
    output:{schema:{type:'string'},render:(_args,value)=>[{type:'text',text:value}]},
    async execute(args,exec){return gate.execute(args,exec)}
  })
  const publish=value=>{
    const path=config.evidenceFile+'.'+randomUUID()
    writeFileSync(path,JSON.stringify(value),{flag:'wx',mode:0o600})
    renameSync(path,config.evidenceFile)
  }
  gate=createDesktopRequestGate(config.rootSessionId,definition,{publish})
  ctx.tools.register(definition)
  ctx.on('llm/stream',(req,next)=>{
    if(!gate.admitStream(req))throw Error('KOUWEN_DESKTOP_REQUEST_STREAM_DENIED')
    return next()
  },{global:true})
  ctx.on('tools/pre-execute',async(exec,next)=>{
    if(!gate.admitTool(exec))return {kind:'deny',reason:'KOUWEN_DESKTOP_REQUEST_TOOL_DENIED'}
    const decision=await next()
    return exec.signal.aborted?{kind:'cancel'}:decision
  },{global:true})
  ctx.on('tools/result',(exec,result)=>{gate.settle(exec,result)},{global:true})
  publish(gate.snapshot())
}
