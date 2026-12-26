// MIT. Multi-occurrence adapter to the original official Schedule service.
// No timer or rule evaluation: official service alone decides and dispatches.
// Own functions receive the existing authenticated local Dot owner and CAS.
const exact=(x,k)=>x&&typeof x==='object'&&!Array.isArray(x)&&Object.keys(x).length===k.length&&k.every(n=>Object.hasOwn(x,n))
const canon=s=>typeof s==='string'&&/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$/.test(s)&&Number.isFinite(Date.parse(s))&&new Date(Date.parse(s)).toISOString()===s
const sid=s=>typeof s==='string'&&/^session-[a-f0-9-]{20,64}$/.test(s)
const sch=s=>typeof s==='string'&&/^schedule-[a-f0-9-]{20,64}$/.test(s)
const string=(v,n)=>typeof v==='string'&&v.isWellFormed()&&v.trim()===v&&v.length>0&&!v.includes('\0')&&Buffer.byteLength(v)<=n
const yes=(f,...a)=>{try{return f(...a)===true}catch{return false}}
const raw=x=>x?.[Symbol.for('cordis.original')]??x
const same=(a,b)=>raw(a)===raw(b)
const rec=new Set(['every','daily','weekly','cron','rrule'])
const preset='kouwen-dot-scheduled'
const unknown=()=>Object.freeze({status:'unknown',goalVerified:false})
const stable=o=>Array.isArray(o)?o.map(stable):o&&typeof o==='object'?Object.fromEntries(Object.keys(o).sort().map(k=>[k,stable(o[k])])):o
const equal=(a,b)=>JSON.stringify(stable(a))===JSON.stringify(stable(b))
const frozen=o=>Object.freeze(JSON.parse(JSON.stringify(o)))
const currentService=(ctx,s)=>same(ctx.get('schedule'),s)
const pairedRule=r=>{
  if(!r||typeof r!=='object')return false
  const k=r.kind
  if(k==='at')return exact(r,['kind','at'])&&canon(r.at)
  if(k==='after'||k==='every')return exact(r,['kind',k+'_seconds'])&&Number.isSafeInteger(r[k+'_seconds'])&&r[k+'_seconds']>=(k==='every'?60:1)
  if(k==='daily'||k==='weekly'||k==='cron'){
    const v=r[k],fields=k==='weekly'?['time','time_zone','weekdays']:k==='daily'?['time','time_zone']:['expression','time_zone']
    return exact(r,['kind',k])&&exact(v,fields)&&string(v.time_zone,128)&&(k==='cron'?string(v.expression,512):string(v.time,16))&&
      (k!=='weekly'||Array.isArray(v.weekdays)&&v.weekdays.length>0&&v.weekdays.every(d=>Number.isInteger(d)&&d>=1&&d<=7)&&new Set(v.weekdays).size===v.weekdays.length)
  }
  return k==='rrule'&&exact(r,['kind','rrule'])&&string(r.rrule,4096)
}
const validPlan=p=>exact(p,['title','prompt','timing','target'])&&string(p.title,480)&&[...p.title].length<=120&&string(p.prompt,8000)&&pairedRule(p.timing)&&
  ((exact(p.target,['kind','sessionId'])&&p.target.kind==='session'&&sid(p.target.sessionId))||
   (exact(p.target,['kind','create'])&&['new','new_once'].includes(p.target.kind)&&equal(p.target.create,{agentPreset:preset})))
const recordRule=row=>{
  const k=row.kind,names={at:[],after:['afterSeconds'],every:['everySeconds'],daily:['time','timeZone'],
    weekly:['time','timeZone','weekdays'],cron:['expression','timeZone'],rrule:['rrule']}[k]
  if(!names||names.some(n=>!Object.hasOwn(row,n)))throw Error()
  return {kind:k,...Object.fromEntries(names.map(n=>[n,row[n]]))}
}
function initialRow(row,plan,target){
  if(!sch(row?.id)||row.status!=='active'||row.kind!==plan.timing.kind||row.title!==plan.title||row.prompt!==plan.prompt||
    !canon(row.scheduledAt)||!canon(row.createdAt)||!canon(row.updatedAt)||row.updatedAt<row.createdAt||
    row.lastDelivery!==undefined||!Array.isArray(row.involvedSessionIds))return null
  const actual=row.target
  if(target.kind==='new_once'){
    if(!exact(actual,['kind','create','sessionId'])||actual.kind!=='new_once'||!sid(actual.sessionId)||!equal(actual.create,target.create)||
      !equal(row.involvedSessionIds,[actual.sessionId]))return null
  }else if(!equal(actual,target)||!equal(row.involvedSessionIds,target.kind==='session'?[target.sessionId]:[]))return null
  if(plan.timing.kind==='at'&&row.scheduledAt!==plan.timing.at)return null
  try{return frozen({rule:recordRule(row),target:actual,firstDueMs:Date.parse(row.scheduledAt),nextDueMs:Date.parse(row.scheduledAt)})}catch{return null}
}
function match(row,b,{paused=false}={}){
  if(row?.id!==b.id||row.title!==b.plan.title||row.prompt!==b.plan.prompt||!canon(row.scheduledAt)||!canon(row.updatedAt)||
      !(paused?['active','ended','paused']:['active','ended']).includes(row.status))return false
  try{if(!equal(recordRule(row),b.stored.rule))return false}catch{return false}
  const t=b.stored.target,r=row.target
  return equal(t,r)||t.kind==='new_once'&&exact(r,['kind','sessionId'])&&r.kind==='session'&&r.sessionId===t.sessionId
}
function parseFrame(m){
  if(m?.source?.kind!=='schedule'||typeof m.id!=='string'||!Array.isArray(m.content)||m.content.length!==1||
    m.content[0]?.type!=='text'||typeof m.content[0].text!=='string')return null
  const lines=m.content[0].text.split('\n'),origin='This is a scheduled message from the user'
  try{
    let rows
    if(lines.length===5&&lines[0]==='[SCHEDULE REMINDER]'&&lines[1]===origin&&lines[2].startsWith('schedule_id_json: ')&&
         lines[3].startsWith('occurrence_at: ')&&lines[4].startsWith('reminder_prompt_json: ')){
      const id=JSON.parse(lines[2].slice(18)),at=lines[3].slice(15),prompt=JSON.parse(lines[4].slice(22))
      if(lines[2]!=='schedule_id_json: '+JSON.stringify(id)||lines[4]!=='reminder_prompt_json: '+JSON.stringify(prompt))return null
      rows=[{schedule_id:id,occurrence_at:at,reminder_prompt:prompt}]
    }else if(lines.length===3&&lines[0]==='[SCHEDULE REMINDER BATCH]'&&lines[1]===origin&&lines[2].startsWith('reminders_json: ')){
      rows=JSON.parse(lines[2].slice(16));if('reminders_json: '+JSON.stringify(rows)!==lines[2])return null
    }else return null
    if(!Array.isArray(rows)||!rows.length||rows.some(r=>!exact(r,['schedule_id','occurrence_at','reminder_prompt'])||!sch(r.schedule_id)||!canon(r.occurrence_at)||!string(r.reminder_prompt,8000))||new Set(rows.map(r=>r.schedule_id)).size!==rows.length)return null
    return rows
  }catch{return null}
}
const receiptSame=(a,b)=>a&&b&&['messageId','targetSessionId','scheduledAt','deliveredAt'].every(k=>a[k]===b[k])
const actualAgent=(ctx,a)=>a&&sid(a.session?.id)&&same(ctx.get('agents')?.get(a.session.id),a)&&
  ctx.get('agentPresets')?.presetForSession(a.session)===preset&&typeof a.ctx?.tools?.guard==='function'
function notice(ctx,signal){
  let dispose=()=>{},abort=()=>{}
  const promise=new Promise(resolve=>{
    const done=()=>{dispose();signal.removeEventListener('abort',abort);resolve()}
    dispose=ctx.on('schedule/changed',done);abort=done
    signal.addEventListener('abort',abort,{once:true});if(signal.aborted)done()
  })
  return {promise,close(){dispose();signal.removeEventListener('abort',abort)}}
}
export function createModernScheduleRuntime(ctx,options){
  const {owner,workspace,ownerCurrent,takeCreate,bindCreated,markUnknown,restoreCreated,
    consumeDelivery,deliveryCurrent,settle,abandon,revoke,authorizeTool,verifyCurrent}=options
  const s=ctx.get('schedule'),controller=ctx.get('sessionController'),workspaces=ctx.get('workspaceRegistry')
  let closed=false
  const byId=new Map(),byScope=new Map(),turns=new Map(),agentGuards=new WeakMap(),guardDisposers=new Set(),admitting=new Set()
  const live=b=>!closed&&b&&b.ready&&!b.stopped&&byScope.get(b.scope)===b&&currentService(ctx,s)&&yes(ownerCurrent,owner,b.permit)
  const baseLive=b=>!closed&&!b.stopped&&currentService(ctx,s)&&yes(ownerCurrent,owner,b.permit)
  function installGuard(a){
    const identity=raw(a)
    if(agentGuards.has(identity))return true
    if(!actualAgent(ctx,a))return false
    const dispose=a.ctx.tools.guard(exec=>{
      const t=turns.get(a.session.id)
      if(!t||!same(t.agent,a)||!turnCurrent(t)||!t.parts.every(x=>typeof authorizeTool==='function'&&yes(authorizeTool,owner,x.proof,exec)))
        return 'KOUWEN_SCHEDULE_NOT_AUTHORIZED'
    })
    if(typeof dispose!=='function')return false
    agentGuards.set(identity,dispose);guardDisposers.add(dispose);return true
  }
  function turnCurrent(t){
    return turns.get(t.sessionId)===t&&!t.aborted&&actualAgent(ctx,t.agent)&&
      t.parts.every(x=>live(x.b)&&yes(deliveryCurrent,owner,x.proof))
  }
  async function create(who,{scope,permit,plan},signal){
    if(who!==owner||closed||signal?.aborted!==false||byScope.has(scope)||!validPlan(plan)||!yes(ownerCurrent,owner,permit))return unknown()
    const b={scope,permit,plan:frozen(plan),id:null,stored:null,ready:false,stopped:false}
    byScope.set(scope,b);let attempted=false
    try{
      if(!equal(await takeCreate(owner,permit),plan)||signal.aborted||!baseLive(b))throw Error()
      let target=plan.target,actor
      if(target.kind==='session'){
        const found=(await controller.resolveAgent(target.sessionId))?.agent
        if(!actualAgent(ctx,found)||!installGuard(found))throw Error()
        actor=target.sessionId
      }else{
        const w=await workspaces.create(workspace)
        if(!w||!string(w.id,512)||!baseLive(b)||signal.aborted)throw Error()
        target={kind:target.kind,create:{agentPreset:preset,workspaceId:w.id}}
      }
      if(!baseLive(b)||signal.aborted)throw Error()
      attempted=true
      const row=await s.create({...plan,target},actor,signal)
      b.id=row?.id
      b.stored=initialRow(row,plan,target)
      if(!b.stored||!baseLive(b)||signal.aborted)throw Error()
      const observed=await s.view({id:b.id})
      if(!baseLive(b)||signal.aborted||!match(observed,b)||observed.updatedAt!==row.updatedAt||observed.status!=='active'||observed.lastDelivery!==undefined)throw Error()
      if(await bindCreated(owner,permit,row)!==true||!baseLive(b)||signal.aborted)throw Error()
      if(byId.has(b.id))throw Error()
      byId.set(b.id,b);b.ready=true
      return Object.freeze({status:'created',goalVerified:false})
    }catch{b.stopped=true;try{await markUnknown(owner,permit,attempted)}catch{}return unknown()}
  }
  async function restore(who,{scope,permit,plan,officialId,stored},signal){
    if(who!==owner||closed||signal?.aborted!==false||byScope.has(scope)||byId.has(officialId)||!sch(officialId)||
        !validPlan(plan)||!stored||typeof restoreCreated!=='function'||!yes(ownerCurrent,owner,permit))return unknown()
    const b={scope,permit,plan:frozen(plan),id:officialId,stored:frozen(stored),ready:false,stopped:false}
    byScope.set(scope,b)
    try{
      const row=await s.view({id:officialId})
      if(!baseLive(b)||signal.aborted||!match(row,b)||row.status!=='active')throw Error()
      // No create or prompt, only reconcile the original current persisted row.
      if(await restoreCreated(owner,permit,row)!==true||!baseLive(b)||signal.aborted)throw Error()
      b.stored=frozen({...b.stored,target:row.target,nextDueMs:Date.parse(row.scheduledAt)})
      byId.set(b.id,b);b.ready=true
      return Object.freeze({status:'restored',goalVerified:false})
    }catch{b.stopped=true;return unknown()}
  }
  async function readReceipt(b,item,m,actual,signal){
    const until=AbortSignal.any([signal,AbortSignal.timeout(3000)])
    while(!until.aborted&&live(b)){
      const wake=notice(ctx,until)
      try{
        const first=await s.view({id:b.id})
        if(until.aborted||!live(b)||!match(first,b))return null
        const r=first.lastDelivery
        if(r?.messageId===m.id){
          if(r.targetSessionId!==actual||r.scheduledAt!==item.occurrence_at||!canon(r.deliveredAt)||
              r.deliveredAt<r.scheduledAt||item.reminder_prompt!==b.plan.prompt||
              (first.target.kind==='session'&&first.target.sessionId!==actual)||
              !['session','new'].includes(first.target.kind))return null
          const h=await s.history({id:b.id,limit:1})
          if(until.aborted||!live(b)||h?.id!==b.id||h.records?.length!==1||!receiptSame(h.records[0],r)||h.records[0].prompt!==b.plan.prompt)return null
          const last=await s.view({id:b.id})
          if(until.aborted||!live(b)||!match(last,b)||last.updatedAt!==first.updatedAt||!receiptSame(last.lastDelivery,r))return null
          return frozen({scheduleId:b.id,sessionId:actual,messageId:m.id,scheduledAt:r.scheduledAt,
              deliveredAt:r.deliveredAt,prompt:b.plan.prompt,record:last})
        }
        if(first.status==='ended')return null
        await wake.promise
      }finally{wake.close()}
    }
    return null
  }
  function cancelOwn(t){
    if(t.cancelRequested)return true
    if(!actualAgent(ctx,t.agent)||t.agent.status!=='running')return false
    try{
      const events=t.agent.session.snapshotEvents(0)
      if(!Array.isArray(events)||events.some((e,i)=>e.seq!==i))return false
      let open=null,matching=false,foreign=false
      for(const e of events){const d=e.data
        if(e.type==='turn/start'){open=d?.turn;matching=false;foreign=false}
        else if(e.type==='turn/end'&&d?.turn===open)open=null
        else if(open!==null&&e.type==='user/message'&&d.source?.kind!=='runtime-context'){
          if(matching||d.id!==t.messageId||d.source?.kind!=='schedule')foreign=true
          else matching=true
        }
      }
      if(open!==t.turn||foreign||!matching)return false
      t.cancelRequested=true
      try{t.agent.cancel({kind:'user'},{keepInbox:true})}catch{}
      return true
    }catch{return false}
  }
  function abortTurn(t){t.aborted=true;return cancelOwn(t)}
  const handles=p=>{
    if(turns.has(p?.agent?.session?.id))return true
    const rows=Array.isArray(p?.messages)&&p.messages.length===1?parseFrame(p.messages[0]):null
    return !!rows&&rows.some(r=>byId.has(r.schedule_id))
  }
  async function admit(p){
    const a=p?.agent,id=a?.session?.id
    if(closed||!actualAgent(ctx,a)||!Number.isSafeInteger(p.turn)||!Number.isSafeInteger(p.step)||p.signal?.aborted!==false||
        !Array.isArray(p.messages))return false
    const old=turns.get(id)
    if(old){
      if(!same(old.agent,a)||old.turn!==p.turn||!turnCurrent(old)||typeof verifyCurrent!=='function')return false
      if(!(p.messages.length===0||p.messages.length===1&&p.messages[0].id===old.messageId&&equal(parseFrame(p.messages[0]),old.frame)))return false
      for(const x of old.parts)if(await verifyCurrent(owner,x.proof)!==true||!turnCurrent(old)||p.signal.aborted)return false
      return turnCurrent(old)&&!p.signal.aborted
    }
    if(admitting.has(id)||p.messages.length!==1)return false
    const m=p.messages[0],rows=parseFrame(m)
    if(!rows||!rows.every(i=>live(byId.get(i.schedule_id)))||!installGuard(a))return false
    if(rows.length>1&&rows.some(r=>!rec.has(byId.get(r.schedule_id).plan.timing.kind)))return false
    admitting.add(id);const t={agent:a,sessionId:id,turn:p.turn,messageId:m.id,frame:rows,parts:[],aborted:false,cancelRequested:false}
    try{
      for(const item of rows){
        const b=byId.get(item.schedule_id)
        const r=await readReceipt(b,item,m,id,p.signal)
        if(!r||!live(b)||p.signal.aborted)throw Error()
        const proof=await consumeDelivery(owner,b.permit,r)
        if(!proof||!live(b)||p.signal.aborted||!yes(deliveryCurrent,owner,proof))throw Error()
        t.parts.push({b,proof,r})
        b.stored=frozen({...b.stored,target:r.record.target,nextDueMs:Date.parse(r.record.scheduledAt)})
      }
      turns.set(id,t)
      for(const x of t.parts)if(typeof x.proof.onRetire==='function')x.proof.onRetire(()=>abortTurn(t))
      if(!turnCurrent(t)||p.signal.aborted)throw Error()
      return true
    }catch{
      if(turns.get(id)===t)turns.delete(id)
      for(const x of t.parts)try{await abandon?.(owner,x.proof)}catch{}
      return false
    }finally{admitting.delete(id)}
  }
  function currentStep(p){const t=turns.get(p?.agent?.session?.id);return !!t&&same(t.agent,p.agent)&&t.turn===p.turn&&p.signal?.aborted===false&&turnCurrent(t)}
  async function event(session,e){
    const t=turns.get(session?.id)
    if(!t||!same(session,t.agent.session)||e?.type!=='turn/end'||e.data?.turn!==t.turn)return
    try{for(const {proof,b} of t.parts)if(live(b)&&yes(deliveryCurrent,owner,proof)){
          try{await settle(owner,proof,{kind:'official-turn-end',reason:e.data.reason?.kind??'unknown'},false)}catch{}
        }}finally{if(turns.get(t.sessionId)===t)turns.delete(t.sessionId)}
  }
  async function stop(who,permit,signal){
    if(who!==owner)return unknown()
    const b=byScope.get(permit.scope)
    if(!b||b.permit!==permit)return unknown()
    try{await revoke(owner,permit)}catch{}
    b.stopped=true
    for(const t of turns.values())if(t.parts.some(x=>x.b===b))abortTurn(t)
    try{
      if(!b.id||signal?.aborted!==false||!currentService(ctx,s))return unknown()
      const first=await s.view({id:b.id})
      if(!match(first,b,{paused:true})||signal.aborted)return unknown()
      if(first.status!=='active')return {status:'no_future_timer',goalVerified:false}
      const edited=await s.edit({id:b.id,action:'update',patch:{active:false},expectedUpdatedAt:first.updatedAt},undefined,signal)
      if(!match(edited,b,{paused:true})||edited.status!=='paused'||signal.aborted)return unknown()
      const check=await s.view({id:b.id})
      if(!match(check,b,{paused:true})||check.status!=='paused'||check.updatedAt!==edited.updatedAt||signal.aborted)return unknown()
      // Pausing the actual timer is NOT a claim of successful task cancellation.
      return {status:'paused_future_only',goalVerified:false}
    }catch{return unknown()}
  }
  return Object.freeze({create,restore,admit,currentStep,event,handles,stop,close(who){
    if(who!==owner)return false
    closed=true
    for(const t of turns.values())abortTurn(t)
    for(const dispose of guardDisposers)try{dispose()}catch{}
    guardDisposers.clear();return true
  }})
}
