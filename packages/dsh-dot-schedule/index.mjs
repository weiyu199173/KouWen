// MIT. Independent Dot authority adapter over the *official* Schedule service.
// No timer, recurring evaluator, second scheduler, prompt retry or private
// data store here. Dedicated preset remains closed without its live owner.
import {startScheduleOwnerCarrier} from './owner-carrier.mjs'
import {createModernScheduleRuntime} from './official-runtime.mjs'
export const name='kouwen-dot-schedule'
export const inject=['agentPresets','agents','sessionController','workspaceRegistry','schedule']
export const PRESET='kouwen-dot-scheduled'
const exact=(x,k)=>x&&typeof x==='object'&&!Array.isArray(x)&&Object.keys(x).length===k.length&&k.every(n=>Object.hasOwn(x,n))
const canon=s=>typeof s==='string'&&/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$/.test(s)&&Number.isFinite(Date.parse(s))&&new Date(Date.parse(s)).toISOString()===s
const sid=s=>typeof s==='string'&&/^session-[0-9a-f]{32}$/.test(s)
const scopeId=s=>typeof s==='string'&&/^[0-9a-f]{32}$/.test(s)
const sch=s=>typeof s==='string'&&/^schedule-[0-9a-f-]{20,64}$/.test(s)
const string=(v,n)=>typeof v==='string'&&v.isWellFormed()&&v.trim()===v&&v.length>0&&!v.includes('\0')&&Buffer.byteLength(v)<=n
const rejected=()=>({kind:'reject'})
const unknown=()=>Object.freeze({status:'unknown',goalVerified:false})
const yes=(f,...a)=>{try{return f(...a)===true}catch{return false}}
const raw=x=>x?.[Symbol.for('cordis.original')]??x
const same=(a,b)=>raw(a)===raw(b)
const validPlan=p=>exact(p,['title','prompt','timing','target'])&&string(p.title,480)&&[...p.title].length<=120&&string(p.prompt,8000)&&
  exact(p.timing,['kind','at'])&&p.timing.kind==='at'&&canon(p.timing.at)&&
  exact(p.target,['kind','sessionId'])&&p.target.kind==='session'&&sid(p.target.sessionId)
const target=(row,b)=>row?.id===b.id&&row.target?.kind==='session'&&row.target.sessionId===b.sessionId&&
  row.kind==='at'&&row.title===b.plan.title&&row.prompt===b.plan.prompt&&row.scheduledAt===b.plan.timing.at&&
  ['active','ended','paused'].includes(row.status)&&canon(row.updatedAt)&&Array.isArray(row.involvedSessionIds)&&
  row.involvedSessionIds.length===1&&row.involvedSessionIds[0]===b.sessionId
const receipt=(a,b)=>a&&b&&a.messageId===b.messageId&&a.targetSessionId===b.targetSessionId&&a.scheduledAt===b.scheduledAt&&a.deliveredAt===b.deliveredAt
// Exact documented MIT alpha.2 domain.ts:1160–1169 one-shot framing.
// This only validates an actual official inbox message, never constructs or
// pushes one; timing and actual dispatch remain the original service.
const frame=(id,at,prompt)=>['[SCHEDULE REMINDER]','This is a scheduled message from the user',
  'schedule_id_json: '+JSON.stringify(id),'occurrence_at: '+at,'reminder_prompt_json: '+JSON.stringify(prompt)].join('\n')
const currentService=(ctx,s)=>same(ctx.get('schedule'),s)
function exactMessage(m,b,r){
  return m?.id===r.messageId&&m.source?.kind==='schedule'&&Array.isArray(m.content)&&m.content.length===1&&
    m.content[0]?.type==='text'&&m.content[0].text===frame(b.id,b.plan.timing.at,b.plan.prompt)
}

// Only fixed, exact current own schedule observation. The initial pre-step
// can start before the official durable delivery receipt is committed. Wait
// on the original schedule/changed event, not an independent timer for work.
// A short receipt wait retires ambiguous arrivals; do not re-prompt them.
function receiptEvent(ctx,signal){
  let dispose=()=>{},abort=()=>{}
  const promise=new Promise(resolve=>{
    const done=()=>{dispose();signal.removeEventListener('abort',abort);resolve()}
    dispose=ctx.on('schedule/changed',done);abort=done
    signal.addEventListener('abort',abort,{once:true});if(signal.aborted)done()
  })
  return {promise,close(){dispose();signal.removeEventListener('abort',abort)}}
}
async function readReceipt(ctx,s,b,m,live,signal){
  const until=AbortSignal.any([signal,AbortSignal.timeout(3000)])
  while(!until.aborted&&live()){
    const event=receiptEvent(ctx,until)
    try{
      const first=await s.view({id:b.id})
      if(until.aborted||!live()||!target(first,b)||first.status==='paused')return null
      const r=first.lastDelivery
      if(r!==undefined){
        if(!canon(r.scheduledAt)||!canon(r.deliveredAt)||r.scheduledAt!==b.plan.timing.at||
          r.targetSessionId!==b.sessionId||r.messageId!==m.id||Date.parse(r.deliveredAt)<Date.parse(r.scheduledAt)||!exactMessage(m,b,r))return null
        const history=await s.history({id:b.id,limit:1})
        if(until.aborted||!live()||history?.id!==b.id||history.records?.length!==1||
          !receipt(history.records[0],r)||history.records[0].prompt!==b.plan.prompt)return null
        const last=await s.view({id:b.id})
        if(until.aborted||!live()||!target(last,b)||last.status!==first.status||last.updatedAt!==first.updatedAt||!receipt(last.lastDelivery,r))return null
        return Object.freeze({scheduleId:b.id,sessionId:b.sessionId,messageId:r.messageId,
          scheduledAt:r.scheduledAt,deliveredAt:r.deliveredAt,prompt:b.plan.prompt})
      }
      if(first.status!=='active')return null
      await event.promise
    }finally{event.close()}
  }
  return null
}
function ownsRunning(b){
  try{
    if(!b.delivery||b.agent.status!=='running')return false
    const events=b.agent.session.snapshotEvents(b.baseSeq)
    if(!Array.isArray(events)||events.some((e,i)=>e.seq!==b.baseSeq+i))return false
    let open=null,matched=false,foreign=false
    for(const e of events){const d=e.data
      if(e.type==='turn/start'){open=d?.turn;matched=false;foreign=false}
      else if(e.type==='turn/end'&&d?.turn===open)open=null
      else if(open!==null&&e.type==='user/message'&&d.source?.kind!=='runtime-context'){
        if(matched||d.id!==b.delivery.messageId||d.source?.kind!=='schedule')foreign=true
        else matched=true
      }
    }
    return open===b.turn&&!foreign&&(matched||b.proof!==null)
  }catch{return false}
}

// This class is private in-process plumbing for a verified original RootOwner
// connection. No Remote methods, renderer route or model-supplied authority.
export function createOfficialScheduleBridge(ctx,{owner,workspace,ownerCurrent,takeCreate,bindCreated,markUnknown,
  consumeDelivery,deliveryCurrent,settle,revoke,authorizeTool,restoreCreated,abandon,verifyCurrent}={}){
  if(!owner||typeof workspace!=='string'||![ownerCurrent,takeCreate,bindCreated,markUnknown,consumeDelivery,deliveryCurrent,settle,revoke].every(f=>typeof f==='function'))return null
  const s=ctx.get('schedule'),controller=ctx.get('sessionController'),registry=ctx.get('agentPresets'),agents=ctx.get('agents'),workspaces=ctx.get('workspaceRegistry')
  if(!s||![s.create,s.view,s.history,s.edit].every(f=>typeof f==='function')||typeof controller?.create!=='function'||
    typeof controller?.resolveAgent!=='function'||typeof registry?.presetForSession!=='function'||typeof agents?.get!=='function'||typeof workspaces?.create!=='function')return null
  const modern=createModernScheduleRuntime(ctx,{owner,workspace,ownerCurrent,takeCreate,bindCreated,markUnknown,
    restoreCreated,consumeDelivery,deliveryCurrent,settle,abandon,revoke,authorizeTool,verifyCurrent})
  let closed=false
  const bindings=new Map()
  const live=b=>!closed&&b.stopped===false&&bindings.get(b.sessionId)===b&&currentService(ctx,s)&&yes(ownerCurrent,owner,b.permit)&&
    same(agents.get(b.sessionId),b.agent)&&b.agent.session.id===b.sessionId&&registry.presetForSession(b.agent.session)===PRESET
  const sameRequest=(p,q)=>JSON.stringify(p)===JSON.stringify(q)
  function cancelOwn(b){
    // A close/revoke notice and the user's official pause can race. Once a
    // Stop was attempted for this exact turn, never repeat it automatically.
    if(b.cancelRequested)return true
    if(!same(agents.get(b.sessionId),b.agent)||!ownsRunning(b))return false
    b.cancelRequested=true
    try{b.agent.cancel({kind:'user'},{keepInbox:true})}catch{}
    return true
  }
  async function create(who,{scope,permit,plan}={},signal){
    if(who!==owner||closed||signal?.aborted!==false||!scopeId(scope)||!permit||!validPlan(plan)||Date.parse(plan.timing.at)<=Date.now()||
      bindings.has(plan.target.sessionId)||!yes(ownerCurrent,owner,permit))return unknown()
    let actual=null,b=null,createEntered=false
    const sessionId=plan.target.sessionId
    // takeCreate is original persisted CAS, not a clock or an Agent approval.
    try{
      const committed=await takeCreate(owner,permit)
      if(!sameRequest(committed,plan)||signal.aborted||!yes(ownerCurrent,owner,permit))throw Error()
      const w=await workspaces.create(workspace)
      if(!w||typeof w.id!=='string'||!Array.isArray(w.sessionIds)||w.sessionIds.includes(sessionId)||signal.aborted||!yes(ownerCurrent,owner,permit))throw Error()
      const created=await controller.create({workspaceId:w.id,sessionId,agentPreset:PRESET})
      if(created?.sessionId!==sessionId||created.agentPreset!==PRESET||!w.sessionIds.includes(sessionId)||signal.aborted||!yes(ownerCurrent,owner,permit))throw Error()
      const a=await controller.resolveAgent(sessionId)
      const agent=a?.agent
      if(!agent||agent.session.id!==sessionId||!same(agents.get(sessionId),agent)||
        registry.presetForSession(agent.session)!==PRESET||typeof agent.ctx?.tools?.guard!=='function')throw Error()
      // The permanently mounted dedicated preset also has a deny-by-default
      // guard. Verify this exact runtime bridge is discoverable before create.
      if(ctx.get('kouwenDotSchedule')?.availableFor?.(sessionId,agent)!==true)throw Error()
      b={permit,scope,plan:Object.freeze(JSON.parse(JSON.stringify(plan))),sessionId,agent,baseSeq:agent.session.seq,
        id:null,ready:false,stopped:false,delivery:null,turn:null,proof:null,cancelRequested:false,disposeGuard:null}
      if(!Number.isSafeInteger(b.baseSeq)||b.baseSeq<0)throw Error()
      bindings.set(sessionId,b)
      b.disposeGuard=agent.ctx.tools.guard(exec=>{
        if(!live(b)||!b.proof||!yes(deliveryCurrent,owner,b.proof)||
          typeof authorizeTool!=='function'||!yes(authorizeTool,owner,b.proof,exec))return 'KOUWEN_SCHEDULE_NOT_AUTHORIZED'
      })
      if(typeof b.disposeGuard!=='function'||!live(b)||signal.aborted)throw Error()
      createEntered=true
      actual=await s.create(b.plan,sessionId,signal)
      if(!sch(actual?.id))throw Error()
      b.id=actual.id
      if(!live(b)||signal.aborted||!target(actual,b)||actual.status!=='active'||actual.lastDelivery!==undefined||
        !canon(actual.createdAt)||Date.parse(actual.updatedAt)<Date.parse(actual.createdAt))throw Error()
      const observed=await s.view({id:b.id})
      if(!live(b)||signal.aborted||!target(observed,b)||observed.status!=='active'||observed.updatedAt!==actual.updatedAt||observed.lastDelivery!==undefined)throw Error()
      if(await bindCreated(owner,permit,actual)!==true||!live(b)||signal.aborted)throw Error()
      b.ready=true
      return Object.freeze({status:'created',goalVerified:false})
    }catch{
      if(b)b.stopped=true
      // Never repeat create, including a possibly committed lost response.
      try{await markUnknown(owner,permit,createEntered===true)}catch{}
      return unknown()
    }
  }
  async function admit(p){
    const b=bindings.get(p?.agent?.session?.id)
    if(!b||!same(p.agent,b.agent)||!live(b)||!b.ready||!Number.isSafeInteger(p.turn)||!Number.isSafeInteger(p.step)||
      p.signal?.aborted!==false||!Array.isArray(p.messages))return false
    // An exact initial claimed scheduled delivery, never ordinary user text
    // or official SCHEDULE CHANGE notice. Additional messages are a veto.
    if(b.proof){
      if(p.turn!==b.turn||!yes(deliveryCurrent,owner,b.proof))return false
      return p.messages.length===0||p.messages.length===1&&exactMessage(p.messages[0],b,b.delivery)
    }
    if(p.messages.length!==1||p.messages[0]?.source?.kind!=='schedule'||typeof p.messages[0]?.id!=='string')return false
    if(b.admitting)return false
    b.admitting=true
    try{
      const r=await readReceipt(ctx,s,b,p.messages[0],()=>live(b)&&b.ready,p.signal)
      if(!r||!live(b)||p.signal.aborted)return false
      const proof=await consumeDelivery(owner,b.permit,r)
      if(!proof||!live(b)||p.signal.aborted||!yes(deliveryCurrent,owner,proof))return false
      b.proof=proof;b.delivery=r;b.turn=p.turn
      if(typeof proof.onRetire==='function')proof.onRetire(()=>{
        b.stopped=true
        try{cancelOwn(b)}catch{}
      })
      return !b.stopped
    }catch{return false}finally{b.admitting=false}
  }
  function currentStep(p){
    const b=bindings.get(p?.agent?.session?.id)
    return !!b&&same(p.agent,b.agent)&&live(b)&&b.proof!==null&&b.turn===p.turn&&p.signal?.aborted===false&&yes(deliveryCurrent,owner,b.proof)
  }
  async function event(session,e){
    const b=bindings.get(session?.id)
    if(!b||!same(session,b.agent.session)||!b.proof||e?.type!=='turn/end'||e.data?.turn!==b.turn)return
    // Official turn end is never independent verification of a real effect.
    try{if(live(b)&&yes(deliveryCurrent,owner,b.proof))await settle(owner,b.proof,{kind:'official-turn-end',reason:e.data.reason?.kind},false)}
    catch{}finally{b.stopped=true}
  }
  async function stop(who,permit,signal){
    if(who!==owner)return unknown()
    const b=[...bindings.values()].find(x=>x.permit===permit)
    // Original owner may withdraw even when live scope or network is gone.
    try{await revoke(owner,permit)}catch{}
    if(!b)return unknown()
    b.stopped=true
    let currentStopped=false
    try{
      currentStopped=cancelOwn(b)
      if(!b.id||signal?.aborted!==false||!currentService(ctx,s))return unknown()
      const first=await s.view({id:b.id})
      if(!target(first,b)||signal.aborted)return unknown()
      if(first.status!=='active')return Object.freeze({status:'no_future_timer',currentStopRequested:currentStopped,goalVerified:false})
      if(first.executionActive===true)return Object.freeze({status:'current_stop_unconfirmed',currentStopRequested:currentStopped,goalVerified:false})
      const edited=await s.edit({id:b.id,action:'update',patch:{active:false},expectedUpdatedAt:first.updatedAt},b.sessionId,signal)
      if(!target(edited,b)||edited.status!=='paused'||signal.aborted)return unknown()
      const check=await s.view({id:b.id})
      if(!target(check,b)||check.status!=='paused'||check.updatedAt!==edited.updatedAt||signal.aborted)return unknown()
      return Object.freeze({status:'paused_future_only',currentStopRequested:currentStopped,goalVerified:false})
    }catch{return unknown()}
  }
  return Object.freeze({
    create:(who,g,signal)=>g?.version===2?modern.create(who,g,signal):create(who,g,signal),
    restore:(who,g,signal)=>modern.restore(who,g,signal),
    admit:p=>modern.handles(p)?modern.admit(p):admit(p),
    currentStep:p=>modern.handles(p)?modern.currentStep(p):currentStep(p),
    event:async(session,e)=>{await modern.event(session,e);await event(session,e)},
    stop:(who,permit,signal)=>permit?.version===2?modern.stop(who,permit,signal):stop(who,permit,signal),
    close(who){
    if(who!==owner)return false
    modern.close(who);closed=true
    for(const b of bindings.values()){
      b.stopped=true
      try{cancelOwn(b)}catch{}
    }
    return true
  }})
}

export function apply(ctx){
  // Always installed before the dedicated preset can run. With no exact
  // independent RootOwner pairing (including reboot), both guards refuse.
  // No environment-based authority and no default schedule or model call.
  let bridge=null,live=true,boundOwner=null,carrier=null
  const service=Object.freeze({
    availableFor:(id,agent)=>live&&sid(id)&&agent?.session?.id===id&&ctx.agentPresets.presetForSession(agent.session)===PRESET,
    admit:p=>bridge===null?false:bridge.admit(p),
    currentStep:p=>bridge!==null&&bridge.currentStep(p),
    connectOwner(options){if(!live||carrier!==null)return null;carrier=startScheduleOwnerCarrier(service,options);return carrier},
    bind(options){
      if(!live||bridge!==null)return null
      const actual=createOfficialScheduleBridge(ctx,options)
      if(!actual)return null
      bridge=actual;boundOwner=options.owner
      return actual
    }
  })
  ctx.provide('kouwenDotSchedule',service)
  ctx.on('agent/pre-step',async(p,next)=>{
    if(ctx.agentPresets.presetForSession(p.agent.session)!==PRESET)return next()
    if(await service.admit(p)!==true)return rejected()
    const decision=await next()
    return service.currentStep(p)===true?decision:rejected()
  },{global:true,prepend:true})
  ctx.on('session/event',(session,e)=>{void bridge?.event(session,e)},{global:true})
  ctx.effect(()=>()=>{live=false;carrier?.close();bridge?.close(boundOwner);bridge=null;boundOwner=null})
}
