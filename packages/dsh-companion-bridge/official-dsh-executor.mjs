// MIT. Trusted D route carrier on the original installed official Session
// service, separately from the no-Session first decision and old text preview.
// No credentials, custom DSH runtime, model request, task-data API or new socket.
// The authenticated original owner must provide a persisted exact D reservation.
import {createHash} from 'node:crypto'
import {exact} from './contract.mjs'
import {workspaceWitness} from './workspace-scope.mjs'

const sha=s=>createHash('sha256').update(s).digest('hex')
const raw=v=>v?.[Symbol.for('cordis.original')]??v
const deny=()=>Error('KOUWEN_DSH_SCOPE_DENIED')
const ref=v=>typeof v==='string'&&/^session-[0-9a-f]{32}$/.test(v)
const requestId=v=>typeof v==='string'&&/^[0-9a-f]{24,64}$/.test(v)
const digest=v=>typeof v==='string'&&/^[0-9a-f]{64}$/.test(v)
const token=v=>typeof v==='string'&&v.length>0&&Buffer.byteLength(v)<=512&&!/[\p{Cc}\p{Cf}\p{Cs}\s]/u.test(v)
const uint=(v,n=0)=>Number.isSafeInteger(v)&&v>=n
const text=v=>typeof v==='string'&&v.trim()===v&&v.length>0&&Buffer.byteLength(v)<=4096&&
  !/[\p{Cc}\p{Cf}\p{Cs}]/u.test(v.replaceAll('\n','').replaceAll('\r','').replaceAll('\t',''))
const CREATE='332ae9a459582e51308751fdf2ac1d89e41913b1bda89df9de9e8cbd52ceb458'
const RESOLVE='fa626b98790edee1bb29866f991e260037ab39cba23b67a24f880b6ab4bb0b37'
const MESSAGE='2c4929c2c18e511aa0fefe216eb50e703191057bb15ba1412ddcfdcc8bfc020f'
const matches=(fn,hash)=>typeof fn==='function'&&sha(Function.prototype.toString.call(fn))===hash
const CAP=32768, PAGE=256, MAX_LANES=8
// Original paired grants expire within 90s. Keep the local secondary
// replay witness longer than that actual validity, then retire it; the
// original Host's durable exact consume remains mandatory indefinitely.
const REPLAY_MS=120000
const executors=new WeakSet()

function checkedScope(value,goal){
  if(!exact(value,['relation','profileRef','projectRef','taskId','revision',
      'authorityEpoch','ownerGeneration','requestId','goalHash','sessionId','createdAt',
      'workspaceId','workspacePath','agentPreset','provider','model','reasoningEffort','configuration','prior'])||
     !['new','continue','revise'].includes(value.relation)||
     ![value.profileRef,value.taskId,value.workspaceId,value.agentPreset,value.model].every(token)||
     !(value.projectRef===null||token(value.projectRef))||
     !(value.reasoningEffort===null||token(value.reasoningEffort))||
     !uint(value.revision,1)||!uint(value.authorityEpoch)||!uint(value.ownerGeneration)||
     !requestId(value.requestId)||!digest(value.configuration)||!digest(value.goalHash)||!text(goal)||sha(goal)!==value.goalHash||
     !ref(value.sessionId)||typeof value.workspacePath!=='string'||!value.workspacePath.startsWith('/')||
     value.workspacePath.includes('\0')||Buffer.byteLength(value.workspacePath)>4096||
     !['deepseek-official','deepseek-account'].includes(value.provider)||value.agentPreset==='kouwen-native-text')throw deny()
  if(value.relation==='new'){
    // Candidate ID is minted/stored once by original owner before this call;
    // never allocate another ID in the plugin, even on ambiguous failure.
    if(value.revision!==1||value.prior!==null||value.createdAt!==null)throw deny()
  }else if(!uint(value.createdAt)||!exact(value.prior,['requestId','goalHash','revision'])||
      !requestId(value.prior.requestId)||value.prior.requestId===value.requestId||
      !digest(value.prior.goalHash)||!uint(value.prior.revision,1)||
      value.revision!==value.prior.revision+1)throw deny()
  return Object.freeze({...value,prior:value.prior===null?null:Object.freeze({...value.prior})})
}

function exactRow(loader,name,verify){
  const rows=[...loader.entries()].filter(e=>e.options?.name===name)
  if(rows.length!==1)throw deny()
  const entry=rows[0],ns=entry.moduleNamespace,fiber=entry.fiber,id=entry.id
  if(entry.disabled!==false||!fiber||typeof id!=='string'||Object.prototype.toString.call(ns)!=='[object Module]'||
     !verify(ns))throw deny()
  const current=()=>{try{
    const e=loader.resolve(id)
    return raw(e)===raw(entry)&&e.options?.name===name&&e.disabled===false&&
      e.fiber===fiber&&e.moduleNamespace===ns&&verify(ns)
  }catch{return false}}
  return {ns,current}
}

// Reuse original loader namespace, original official API and live Agent.
// Never import an alternative package from a hidden runtime.
export function loadOfficialDshServices(ctx){
  const keys=['sessionController','workspaceRegistry','agentPresets','sessionPersistence','sessions','agents','loader']
  const services=Object.fromEntries(keys.map(k=>[k,ctx.get(k)]))
  const {sessionController:controller,workspaceRegistry:workspaces,agentPresets:presets,
    sessionPersistence:persistence,sessions,agents,loader}=services
  if(!controller||!workspaces||!presets||!persistence||!sessions||!agents||!loader||
     typeof loader.entries!=='function'||typeof loader.resolve!=='function'||
     typeof workspaces.get!=='function'||typeof presets.resolve!=='function'||
     typeof presets.composedPreset!=='function'||typeof persistence.stat!=='function'||
     typeof sessions.get!=='function'||typeof agents.get!=='function'||
     typeof agents.turnBoundaryOf!=='function')throw deny()
  const api=exactRow(loader,'@deepseek-ai/dsh-api-session-controller',ns=>
    typeof ns.SessionController==='function'&&raw(controller) instanceof ns.SessionController&&
    matches(raw(controller).create,CREATE)&&matches(raw(controller).resolveAgent,RESOLVE))
  const messages=exactRow(loader,'@deepseek-ai/dsh-llm',ns=>matches(ns.createUserMessage,MESSAGE))
  const current=()=>{try{
    return api.current()&&messages.current()&&keys.every(k=>raw(ctx.get(k))===raw(services[k]))
  }catch{return false}}
  if(!current())throw deny()
  return {current,controller,workspaces,presets,persistence,sessions,agents,createUserMessage:messages.ns.createUserMessage}
}

const result=(status,session_ref=null,proof=null)=>Object.freeze({status,session_ref,proof})
const ordinary=(s,id,path)=>s?.id===id&&s.header?.id===id&&s.header.cwd===path&&
  s.header.isSeeded===false&&s.header.parentSession===undefined&&s.header.origin===undefined&&uint(s.header.createdAt)

function ownedMessage(m,id,hash){
  return m?.role==='user'&&m.source?.kind==='user'&&m.source.rpcId===id&&
    typeof m.id==='string'&&Array.isArray(m.content)&&m.content.length===1&&
    m.content[0]?.type==='text'&&typeof m.content[0].text==='string'&&sha(m.content[0].text)===hash
}
function messagesOf(event){
  return event.type==='agent/inbox/spliced'?event.data.inserted:
    event.type==='user/message'?[event.data]:[]
}
// Read only this exact owned Session through the current public asynchronous
// event API. Do not use deprecated snapshotEvents or private promptReceipts.
// Require unchanged committed cut before last synchronous submission. Any
// matching rpcId with a different text/id is a conflict, never a new prompt.
async function inspectRequests(session,scope,live){
  const end=session.seq
  if(!uint(end)||end>CAP)throw deny()
  const wanted=new Map([[scope.requestId,scope.goalHash]])
  if(scope.prior)wanted.set(scope.prior.requestId,scope.prior.goalHash)
  const hits=new Map(),claimed=new Set()
  let anyUser=false,priorSeen=false,foreignAfterPrior=false
  for(let from=0;from<end;from+=PAGE){
    const to=Math.min(from+PAGE,end),page=await session.readEvents(from,to)
    if(!live()||!Array.isArray(page)||page.length!==to-from)throw deny()
    for(let i=0;i<page.length;i++){
      const event=page[i]
      if(event.seq!==from+i)throw deny()
      if(!session.isOwnSeq(event.seq))continue
      for(const m of messagesOf(event)){
        const id=m?.source?.rpcId
        if(m?.role==='user'){
          anyUser=true
          if(event.type==='agent/inbox/spliced'){
            if(priorSeen&&id!==scope.prior?.requestId&&id!==scope.requestId&&
               (m.source?.kind==='user'||m.source?.kind==='retry'))foreignAfterPrior=true
            if(id===scope.prior?.requestId)priorSeen=true
          }
        }
        if(!wanted.has(id))continue
        if(!ownedMessage(m,id,wanted.get(id))||hits.has(id)&&hits.get(id)!==m.id)throw deny()
        hits.set(id,m.id)
        if(event.type==='user/message')claimed.add(id)
      }
    }
  }
  return {end,hits,claimed,anyUser,foreignAfterPrior}
}

// owner.current(scope) attests exact *real* D claim and owner/project/
// revision/epoch; owner.consume(scope) atomically spends the persisted
// request/candidate reservation. Never supply a literal-true production
// callback or invoke directly from an untrusted renderer. The actual
// authenticated Host/native↔Node transport remains a prerequisite.
export function createOfficialDshExecutor(ctx,owner){
  if(typeof owner?.current!=='function'||typeof owner?.consume!=='function')throw deny()
  const svc=loadOfficialDshServices(ctx),seen=new Map(),active=new Map()
  const identity=raw(svc.controller)
  if(executors.has(identity))throw deny()
  executors.add(identity)
  let closed=false
  const current=scope=>{try{
    if(closed||svc.current()!==true||owner.current(scope)!==true)return false
    const scopeWitness=workspaceWitness(svc.workspaces,scope.workspaceId,scope.workspacePath)
    const workspace=scopeWitness?.workspace
    return !!scopeWitness&&scopeWitness.current()&&
      !svc.workspaces.archivedSessionIds.includes(scope.sessionId)&&
      (scope.relation==='new'||workspace.sessionIds.includes(scope.sessionId))
  }catch{return false}}
  const release=()=>{if(closed&&active.size===0)executors.delete(identity)}
  async function dispatch(value,goal,signal){
    let scope
    try{scope=checkedScope(value,goal)}catch{return result('not_admitted')}
    const now=performance.now()
    for(const [id,expires] of seen)if(expires<=now)seen.delete(id)
    if(!(signal instanceof AbortSignal)||signal.aborted||!current(scope)||
       seen.has(scope.requestId)||active.has(scope.sessionId)||active.size>=MAX_LANES)
      return result('not_admitted')
    const marker=new AbortController()
    active.set(scope.sessionId,marker)
    const live=()=>active.get(scope.sessionId)===marker&&!marker.signal.aborted&&!signal.aborted&&current(scope)
    let attempted=false
    let workspace=null,scopeWitness=null
    const workspaceCurrent=member=>live()&&workspace&&scopeWitness?.current()===true&&
      Array.isArray(workspace.sessionIds)&&!svc.workspaces.archivedSessionIds.includes(scope.sessionId)&&
      workspace.sessionIds.includes(scope.sessionId)===member
    try{
      scopeWitness=workspaceWitness(svc.workspaces,scope.workspaceId,scope.workspacePath)
      workspace=scopeWitness?.workspace
      if(!workspaceCurrent(scope.relation!=='new'))return result('not_admitted')
      // A repeated, withdrawn, or ambiguous request never creates or asks again.
      seen.set(scope.requestId,performance.now()+REPLAY_MS)
      if(owner.consume(scope)!==true)return result('not_admitted')
      const preset=await svc.presets.resolve(scope.agentPreset)
      if(!live()||preset?.id!==scope.agentPreset||preset.broken!==undefined)throw deny()
      const stored=await svc.persistence.stat(scope.sessionId,{signal})
      if(!live())throw deny()
      if(scope.relation==='new'){
        if(stored!==undefined||svc.sessions.get(scope.sessionId)!==undefined||
           svc.agents.get(scope.sessionId)!==undefined||!workspaceCurrent(false))throw deny()
        attempted=true // create may commit before it returns or throws
        const created=await svc.controller.create({workspaceId:scope.workspaceId,
          sessionId:scope.sessionId,agentPreset:scope.agentPreset})
        if(!workspaceCurrent(true)||created?.sessionId!==scope.sessionId||
           created.agentPreset!==scope.agentPreset)throw deny()
      }else if(!stored||stored.header?.id!==scope.sessionId||
          stored.header.createdAt!==scope.createdAt||stored.header.cwd!==scope.workspacePath||
          !workspaceCurrent(true))throw deny()
      // Resolve/resume only the confirmed exact existing Session.
      if(!workspaceCurrent(true))throw deny()
      // Pending revision never resumes an inactive/cold agent merely to
      // change work. Only an explicit continue may resolve/resume it.
      const found=scope.relation==='revise'?{agent:svc.agents.get(scope.sessionId)}:
        await svc.controller.resolveAgent(scope.sessionId)
      const agent=found?.agent,session=agent?.session
      const agentCurrent=()=>{try{
        if(!workspaceCurrent(true)||!agent||agent.id!==scope.sessionId||
           raw(svc.agents.get(scope.sessionId))!==raw(agent)||raw(svc.sessions.get(scope.sessionId))!==raw(session)||
           !ordinary(session,scope.sessionId,scope.workspacePath)||
           (scope.relation!=='new'&&session.header.createdAt!==scope.createdAt)||
           svc.presets.composedPreset(agent.ctx)!==scope.agentPreset)return false
        const m=agent.model.current()
        return m?.provider===scope.provider&&m.model===scope.model&&(m.reasoningEffort??null)===scope.reasoningEffort
      }catch{return false}}
      if(!agentCurrent()||found.error!==undefined||typeof session.readEvents!=='function'||
         typeof session.isOwnSeq!=='function'||typeof agent.followup!=='function'||
         typeof agent.inbox?.replace!=='function')throw deny()
      const cut=await inspectRequests(session,scope,agentCurrent)
      if(!agentCurrent()||session.seq!==cut.end||cut.hits.has(scope.requestId)||cut.foreignAfterPrior)throw deny()
      const priorId=scope.prior?cut.hits.get(scope.prior.requestId):undefined
      if(scope.relation!=='new'&&!priorId)throw deny()
      const ownPending=()=>[...agent.inbox.nextTurn,...agent.inbox.nextStep]
      if(scope.relation==='new'){
        const boundary=svc.agents.turnBoundaryOf(session)
        if(agent.status!=='idle'||ownPending().length!==0||cut.anyUser||boundary.lastTurn!==0||
           boundary.openTurnStartSeq!==null)throw deny()
      }
      const message=svc.createUserMessage({content:[{type:'text',text:goal}],
        source:{kind:'user',rpcId:scope.requestId}})
      if(!ownedMessage(message,scope.requestId,scope.goalHash))throw deny()
      let pending=null
      if(scope.relation==='revise'){
        // Exact pending own message only. A claimed active turn cannot be
        // safely steered through public rc.4: steer may defer after abort,
        // and there is no expected-turn/active-abort CAS. Never fallback.
        if(cut.claimed.has(scope.prior.requestId))throw deny()
        const matches=agent.inbox.nextTurn.filter(m=>m.id===priorId&&
          ownedMessage(m,scope.prior.requestId,scope.prior.goalHash))
        if(matches.length!==1||agent.inbox.nextStep.some(m=>m.id===priorId))throw deny()
        pending=matches[0]
      }
      // Last gate, createUserMessage already prepared. No intervening await
      // or second model between this check and the real original inbox call.
      if(!agentCurrent()||session.seq!==cut.end)throw deny()
      attempted=true
      if(pending!==null){
        if(agent.inbox.replace(pending.id,message)!==true)throw deny()
      }else agent.followup(message)
      const after=session.seq
      if(!uint(after)||after<=cut.end||after-cut.end>CAP)throw deny()
      const committed=await session.readEvents(cut.end,after)
      const inserted=committed.filter(e=>session.isOwnSeq(e.seq)&&e.type==='agent/inbox/spliced'&&
        e.data.inserted.some(m=>m.id===message.id&&ownedMessage(m,scope.requestId,scope.goalHash)))
      if(inserted.length!==1||!agentCurrent())throw deny()
      // Accepted original inbox entry, not completed tool/action or disk
      // durability. Original persistence may buffer. Host records proof on
      // its existing task ledger; no generic external receipt/fallback.
      return result('submitted',scope.sessionId,Object.freeze({
        taskId:scope.taskId,revision:scope.revision,requestId:scope.requestId,
        goalHash:scope.goalHash,createdAt:session.header.createdAt,messageId:message.id,
        // Actual own pending insertion anchor for bounded later observation.
        insertionSeq:inserted[0].seq
      }))
    }catch{
      return attempted?result('unknown',scope.sessionId):result('not_admitted')
    }finally{if(active.get(scope.sessionId)===marker)active.delete(scope.sessionId);release()}
  }
  function close(){closed=true;for(const marker of active.values())marker.abort();release()}
  return {current,dispatch,close}
}
