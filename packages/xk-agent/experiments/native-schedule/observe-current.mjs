// Internal read/pause projection over the existing official Schedule service.
// No scheduler, table, timer, model invocation, automatic resume, or UI.
// A Schedule receipt confirms durable inbox delivery only. One message can
// serve several tasks; even a completed official turn is not goal verification.
const states=new Set(['active','paused','ended'])
const reasons=new Set(['completed','aborted','blocked','error','max-tokens'])
const time=s=>typeof s==='string'&&Number.isFinite(Date.parse(s))
const unknown=()=>Object.freeze({status:'unknown',goalVerified:false})
const sameTarget=(r,s)=>r?.id===s.scheduleId&&r.target?.kind==='session'&&r.target.sessionId===s.sessionId&&states.has(r.status)
const receiptOk=(r,s)=>r&&typeof r.messageId==='string'&&r.messageId.length>0&&r.targetSessionId===s.sessionId&&time(r.scheduledAt)&&time(r.deliveredAt)
const sameReceipt=(a,b)=>!!a&&!!b&&a.messageId===b.messageId&&a.targetSessionId===b.targetSessionId&&
  a.scheduledAt===b.scheduledAt&&a.deliveredAt===b.deliveredAt
const version=r=>r.updatedAt??null
const snapshotSame=(a,b,s)=>sameTarget(a,s)&&sameTarget(b,s)&&a.status===b.status&&version(a)===version(b)&&
  a.executionActive===b.executionActive&&(!a.lastDelivery&&!b.lastDelivery||sameReceipt(a.lastDelivery,b.lastDelivery))

// Pure current Session evidence; caller must provide the exact live Session
// object without activating/loading an unrelated task. Reads only a bounded
// suffix registered when the owner accepted this Schedule.
export function currentDeliveryTurn(session,scope,receipt){
  if(!session||session.id!==scope.sessionId||!Number.isSafeInteger(scope.baseSeq)||scope.baseSeq<0||
    !Number.isSafeInteger(session.seq)||session.seq<scope.baseSeq||session.seq-scope.baseSeq>2048)return 'unknown'
  const events=session.snapshotEvents(scope.baseSeq)
  if(!Array.isArray(events)||events.length!==session.seq-scope.baseSeq||events.some((e,i)=>e.seq!==scope.baseSeq+i))return 'unknown'
  let open=null,matched=null,duplicate=false,foreign=false,phase='delivered_only'
  for(const e of events){
    const d=e.data
    if(e.type==='turn/start'){
      if(open!==null)return 'unknown'
      open={turn:d?.turn,step:0,sole:true,hasReceipt:false}
    }else if(e.type==='step/start'&&open&&d?.turn===open.turn){
      if(!Number.isSafeInteger(d.step)||d.step<=open.step)return 'unknown'
      open.step=d.step
    }else if(e.type==='user/message'&&d?.id===receipt.messageId){
      if(matched||!open||!open.step||d.source?.kind!=='schedule'){duplicate=true;continue}
      matched=open;open.hasReceipt=true;phase='turn_observed_running'
      if(!open.sole)foreign=true
    }else if(e.type==='user/message'&&open&&d?.source?.kind!=='runtime-context'){
      if(open.hasReceipt)foreign=true
      open.sole=false
    }else if(e.type==='turn/end'){
      if(!open||d?.turn!==open.turn)return 'unknown'
      if(open===matched)phase=reasons.has(d.reason?.kind)?'turn_observed_'+d.reason.kind:'unknown'
      open=null
    }
  }
  return duplicate||foreign?'ambiguous_turn':phase
}

// Integrated in the original trusted owner/task bridge, not a public Remote.
// Only one existing, owner-bound Schedule target is visible. The opaque
// scope and current checker come from original authorization, not a model-
// or UI-supplied arbitrary scheduleId. No catalog scan/cross-project access.
export function observeBoundSchedule({owner,proof,scope,service,getLiveSession,scopeCurrent,authorizePause}){
  if(!owner||!scope||typeof scope.scheduleId!=='string'||typeof scope.sessionId!=='string'||
    !Number.isSafeInteger(scope.baseSeq)||scope.baseSeq<0||!service||typeof getLiveSession!=='function'||
    typeof scopeCurrent!=='function'||typeof authorizePause!=='function')throw TypeError('bound official schedule required')
  const s=Object.freeze({...scope})
  let closed=false,busy=false,latest=null
  const live=()=>{try{return !closed&&scopeCurrent(owner,proof,s)===true}catch{return false}}
  async function read(who,signal){
    if(who!==owner||signal?.aborted||!live())return unknown()
    latest=null
    try{
      const first=await service.view({id:s.scheduleId})
      if(!live()||signal?.aborted||!sameTarget(first,s))return unknown()
      let delivery='none',turn='not_observed'
      if(first.lastDelivery!==undefined){
        if(!receiptOk(first.lastDelivery,s))return unknown()
        const h=await service.history({id:s.scheduleId,limit:1})
        if(!live()||signal?.aborted||h?.id!==s.scheduleId||!Array.isArray(h.records)||
          h.records.length!==1||!sameReceipt(h.records[0],first.lastDelivery))return unknown()
        delivery='inbox_delivery_confirmed'
        const session=getLiveSession(s.sessionId)
        turn=currentDeliveryTurn(session,s,first.lastDelivery)
        if(turn==='delivered_only'&&first.executionActive===true)turn='queued_or_running_unattributed'
      }
      const last=await service.view({id:s.scheduleId})
      if(!live()||signal?.aborted||!snapshotSame(first,last,s))return unknown()
      const witness=Object.freeze({})
      latest={witness,version:version(last)}
      return Object.freeze({status:last.status,delivery,sessionTurn:turn,goalVerified:false,
        executingOrQueued:last.executionActive===true,canPauseFuture:last.status==='active'&&last.executionActive!==true,witness})
    }catch{return unknown()}
  }
  // Explicit pause of a future timer only, from a currently observed CAS.
  // Like the official Automation UI, refuse while queued/running; direct the
  // user to the same existing Session Stop. No broad cancel or blind retry.
  async function pauseFuture(who,witness,approval,signal){
    if(who!==owner||busy||!live()||signal?.aborted||!latest||latest.witness!==witness)return unknown()
    const old=latest;latest=null;busy=true
    try{
      if(authorizePause(owner,approval,s,witness)!==true)return unknown()
      const first=await service.view({id:s.scheduleId})
      if(!live()||signal?.aborted||!sameTarget(first,s)||version(first)!==old.version)return unknown()
      if(first.status!=='active')return Object.freeze({status:'not_active',goalVerified:false})
      if(first.executionActive===true)return Object.freeze({status:'manage_current_session',goalVerified:false})
      const edited=await service.edit({id:s.scheduleId,action:'update',patch:{active:false},expectedUpdatedAt:old.version},s.sessionId,signal)
      if(!live()||signal?.aborted||!sameTarget(edited,s)||edited.status!=='paused')return unknown()
      const after=await service.view({id:s.scheduleId})
      if(!live()||signal?.aborted||!snapshotSame(edited,after,s))return unknown()
      return Object.freeze({status:'paused_future_only',goalVerified:false})
    }catch{return unknown()}finally{busy=false}
  }
  return Object.freeze({read,pauseFuture,close(who){if(who!==owner)return false;closed=true;latest=null;return true}})
}
