/** Locked DSH official middleware. A single isolated harness owns this
 * capability ledger (root and in-process descendants share it).
 * No production provider is enabled by this preparatory module.
 * Counts before SDK model-stream dispatch; not dollars, actual billed
 * token counts, network transport attempts, or OS sandbox boundaries.
 */
import { writeFileSync, renameSync } from 'node:fs'
import { isAbsolute } from 'node:path'
import { randomUUID } from 'node:crypto'

export const name='kouwen-team-admission'
export const inject=['llm','tools','subagents']
export const TEAM_TOOLS=Object.freeze(['subagent','team_task_create','team_task_get','team_task_list','team_task_update'])
const allowed=new Set(TEAM_TOOLS)
const bounded=(n,min,max)=>Number.isSafeInteger(n)&&n>=min&&n<=max
const string=v=>typeof v==='string'&&v.length>0&&v.length<=256
const ownKeys=(v,keys)=>v&&typeof v==='object'&&!Array.isArray(v)&&
  Object.keys(v).length===keys.length&&keys.every(k=>Object.hasOwn(v,k))
const sameOwner=o=>ownKeys(o,['taskId','revision','turn'])&&/^[a-f0-9]{32}$/.test(o.taskId)&&
  bounded(o.revision,1,Number.MAX_SAFE_INTEGER)&&bounded(o.turn,1,Number.MAX_SAFE_INTEGER)
const knownBlock=(b)=>{
  if(!b||typeof b!=='object')return false
  if(b.type==='text')return typeof b.text==='string'
  if(b.type==='tool-call')return allowed.has(b.name)&&typeof b.arguments==='string'
  if(b.type==='tool-addition'||b.type==='tool-removal')return allowed.has(b.toolName)
  return false // image/file/unknown/unsolicited reasoning are never sent by this profile
}
const validTools=tools=>Array.isArray(tools)&&tools.length===allowed.size&&
  new Set(tools.map(t=>t?.name)).size===allowed.size&&tools.every(t=>allowed.has(t?.name))
export function createTeamAdmission(grant,{clock=()=>performance.now(),publish=()=>{}}={}){
  const voiceFixture=grant?.source==='dsh_voice_team_fixture'
  if(!ownKeys(grant,['source','receiver','consent','grantId','owner','rootSessionId','maxStreams','maxSessions','maxSpawnAttempts','maxTaskCreates',
    'maxToolCalls','durationMs','maxBytesPerStream'])||
    !(((grant.source==='dsh_local_fixture'||voiceFixture)&&grant.receiver==='loopback'&&grant.consent==='fictional')||
      (grant.source==='deepseek_team'&&grant.receiver==='https://api.deepseek.com/anthropic'&&grant.consent==='exact-local-goal-and-cost'&&grant.maxSpawnAttempts===2))||!/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/.test(grant.grantId)||
    !sameOwner(grant.owner)||!/^session-[a-f0-9]{32}$/.test(grant.rootSessionId)||
    !bounded(grant.maxStreams,1,voiceFixture?10:20)||grant.maxSessions!==(voiceFixture?2:3)||
    !(voiceFixture?grant.maxSpawnAttempts===1:bounded(grant.maxSpawnAttempts,1,3))||grant.maxTaskCreates!==(voiceFixture?1:2)||
    !bounded(grant.maxToolCalls,1,voiceFixture?32:64)||!bounded(grant.durationMs,1000,60000)||
    !bounded(grant.maxBytesPerStream,4096,262144)||typeof clock!=='function'||typeof publish!=='function')
    throw Error('Invalid local Team capability')
  const limit=Object.freeze({...grant,owner:Object.freeze({...grant.owner})})
  const start=clock()
  if(!Number.isFinite(start))throw Error('Invalid Team clock')
  const deadline=start+limit.durationMs
  let last=start,closed=false,streams=0,deniedStreams=0,toolCalls=0,deniedTools=0,spawnAttempts=0,taskCreates=0
  const root=limit.rootSessionId,children=new Map(),ended=new Set()
  const sessions=new Set()
  const snapshot=()=>Object.freeze({schema:1,grantId:limit.grantId,source:limit.source,streams,deniedStreams,
    modelSessions:sessions.size,childStarts:children.size,childSettled:ended.size,toolCalls,deniedTools,spawnAttempts,taskCreates,closed})
  const send=()=>publish(snapshot())
  function live(signal){
    const now=clock()
    if(!Number.isFinite(now)||now<last){closed=true;return false}
    last=now
    return !closed&&now<deadline&&signal?.aborted===false
  }
  const activeId=id=>id===root||(children.has(id)&&!ended.has(id))
  function registerChild(info){
    // Exact official lifecycle, never infer child authority from a random
    // session id which happened to ask for a stream.
    if(!info||info.provider!=='spawn'||info.parentSessionId!==root||info.local!==true||
      !string(info.id)||!string(info.runId)||info.id===root||children.has(info.id)||children.size>=limit.maxSessions-1){
      close();return false
    }
    children.set(info.id,info.runId);send();return true
  }
  function settleChild(info){
    if(!info||info.parentSessionId!==root||children.get(info.id)!==info.runId||ended.has(info.id)||
       voiceFixture&&(!string(info.id)||!string(info.runId)||!children.has(info.id))){
      close();return false
    }
    ended.add(info.id);send();return true
  }
  function admitStream(request){
    // All checks and reservation are synchronous; calling next() only after
    // this returns true cannot let parallel children share one allowance.
    let valid=false
    try {
      const size=Buffer.byteLength(JSON.stringify({messages:request.messages,tools:request.tools,toolHistory:request.toolHistory}),'utf8')
      valid=live(request.signal)&&request.provider==='deepseek-official'&&request.model==='deepseek-flash'&&
        request.maxTokens===512&&request.reasoningEffort==='off'&&request.purpose===undefined&&
        string(request.sessionId)&&activeId(request.sessionId)&&request.system===undefined&&validTools(request.tools)&&
        (request.toolHistory===undefined||Array.isArray(request.toolHistory.tools)&&
          request.toolHistory.tools.every(t=>allowed.has(t?.name))&&Array.isArray(request.toolHistory.updates)&&
          request.toolHistory.updates.every(u=>Array.isArray(u.additions)&&u.additions.every(t=>allowed.has(t?.name))))&&
        Array.isArray(request.messages)&&request.messages.every(m=>Array.isArray(m?.content)&&m.content.every(knownBlock))&&
        size<=limit.maxBytesPerStream&&streams<limit.maxStreams&&
        (sessions.has(request.sessionId)||sessions.size<limit.maxSessions)
    }catch{/* malformed request denied */}
    if(!valid){deniedStreams++;send();return false}
    sessions.add(request.sessionId);streams++;send();return true
  }
  function admitTool(exec){
    const id=exec?.agent?.session?.id
    const tool=exec?.name
    const valid=live(exec?.signal)&&sessions.has(id)&&activeId(id)&&exec.host===undefined&&exec.parent===undefined&&
      allowed.has(tool)&&toolCalls<limit.maxToolCalls&&
      (tool!=='subagent'||id===root&&spawnAttempts<limit.maxSpawnAttempts)&&
      (tool!=='team_task_create'||id===root&&taskCreates<limit.maxTaskCreates)
    if(!valid){deniedTools++;send();return false}
    toolCalls++
    if(tool==='subagent')spawnAttempts++
    if(tool==='team_task_create')taskCreates++
    send();return true
  }
  function close(){closed=true;send()}
  return Object.freeze({snapshot,admitStream,admitTool,registerChild,settleChild,current:live,close})
}

/** Official Cordis plugin loaded only by our separate prepared Team profile.
 * The current caller is local QA. Real-source permits intentionally refuse,
 * pending provider egress/account authorization and full lifecycle evidence.
 */
export function apply(ctx,config){
  if(!ownKeys(config,['grant','evidenceFile'])||!isAbsolute(config.evidenceFile||''))
    throw Error('Invalid Team admission plugin configuration')
  const file=config.evidenceFile
  // Disposable, trusted private directory; report contains only counts and
  // one caller-created nonce. Never log prompts, tool args, or session ids.
  const save=snapshot=>{
    const temp=file+'.'+randomUUID()
    writeFileSync(temp,JSON.stringify(snapshot),{mode:0o600,flag:'wx'})
    renameSync(temp,file)
  }
  const admission=createTeamAdmission(config.grant,{publish:save})
  ctx.on('llm/stream',(request,next)=>{
    if(!admission.admitStream(request)||!admission.current(request.signal))throw Error('KOUWEN_TEAM_STREAM_DENIED')
    return next()
  },{global:true})
  ctx.on('tools/pre-execute',async(exec,next)=>{
    if(!admission.admitTool(exec))return {kind:'deny',reason:'KOUWEN_TEAM_TOOL_DENIED'}
    const decision=await next()
    return admission.current(exec.signal)?decision:{kind:'cancel'}
  },{global:true})
  ctx.on('subagent/start',info=>admission.registerChild(info),{global:true})
  ctx.on('subagent/end',info=>admission.settleChild(info),{global:true})
  save(admission.snapshot()) // only after all hooks registered
  ctx.on('dispose',()=>admission.close())
}
