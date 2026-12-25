// MIT. Explicit TWO complete finals, one dedicated official session. This
// is an internal continuation engine for an already authenticated paired
// Host. It does not mint consent, read audio, launch an app, or install an
// official profile. Existing P7 single-final launcher never imports it.
import {createHash} from 'node:crypto'
import {revisionBoundary} from './revision-contract.mjs'
import {addRevisionLease,actualText,exact,grant,live,retire,settle,PERSONA} from './contract.mjs'
const hash=text=>createHash('sha256').update(text,'utf8').digest('hex')
const digest=x=>hash(JSON.stringify(x))
const empty=x=>Array.isArray(x)&&x.length===0
const textBlock=x=>exact(x,['type','text'])&&x.type==='text'&&typeof x.text==='string'
const fail=()=>{throw Error('KOUWEN_REVISION_DENIED')}
const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms))

// Validate the locked alpha.1 serializer's *actual* adjacent-role merge,
// never feed it a rewritten history or trust caller-provided old messages.
// No text leaves the existing official adapter by means of this helper.
function modelShape(req){
  let system=req.system
  const history=[]
  for(const m of req.messages){
    if(!Array.isArray(m?.content)||!m.content.length||!m.content.every(textBlock))return null
    if(m.role==='system'){
      if(system!==undefined||history.length||m.content.length!==1||m.content[0].text!==PERSONA)return null
      system=PERSONA;continue
    }
    if(m.role!=='user'&&m.role!=='assistant')return null
    history.push(m)
  }
  if(system!==undefined&&system!==PERSONA)return null
  const wire=[]
  for(const m of history){
    const blocks=m.content.map(b=>({type:'text',text:b.text}))
    if(wire.at(-1)?.role===m.role)wire.at(-1).content.push(...blocks)
    else wire.push({role:m.role,content:blocks})
  }
  return {history,system,wire}
}
function prepareChecks(gate,owner,ticket,allowed){
  let expected=null,system
  return Object.freeze({
    current:allowed,
    prepared:e=>gate.prepareRequest(owner,ticket,e),
    matches(req){const shape=modelShape(req);return !!shape&&gate.canWire(owner,ticket,{...req,messages:shape.history})},
    claim(req){
      const shape=modelShape(req)
      if(!shape||expected!==null||!gate.allowWire(owner,ticket,{...req,messages:shape.history}))return false
      expected=digest(shape.wire);system=shape.system;return true
    },
    wireMatches(body){
      return expected!==null&&body.system===system&&Array.isArray(body.messages)&&
        body.messages.every(m=>exact(m,['role','content'])&&['user','assistant'].includes(m.role)&&
          Array.isArray(m.content)&&m.content.length>0&&m.content.every(textBlock))&&digest(body.messages)===expected
    },
    clear(){expected=null;system=undefined},
  })
}

/** Install exact official Agent/session event observers for the *already
 * created fresh own* session. The paired caller must provide finalCurrent
 * and onsetCurrent from real local capture+Host receipts and an independent
 * explicit two-final authority callback; merely calling this function is
 * not a permission grant. No caller may pass a generic claim from the UI.
 * The existing request-fence and wire-fence must be installed; verify via
 * fenceIntact. No new context/model call, no auto-resume, no generic cancel.
 */
export function attachRevisionRuntime({ctx,agent,taskId,owner,deadline,signal,current,finalCurrent,onsetCurrent,checkRoute,fenceIntact}){
  if(!ctx||!agent||typeof ctx.on!=='function'||typeof ctx.agents?.get!=='function'||
     typeof ctx.typertGateway?.getPendingRemoteEvents!=='function'||!(signal instanceof AbortSignal)||signal.aborted||
     ![current,finalCurrent,onsetCurrent,checkRoute,fenceIntact].every(x=>typeof x==='function'))fail()
  const session=agent.session,id=session?.id,controller=ctx.sessionController
  if(!['prompt','state','cancel'].every(k=>typeof controller?.[k]==='function')||
     !Number.isSafeInteger(session.seq)||ctx.agents.get(id)!==agent||agent.status!=='idle'||
     !empty(agent.inbox?.nextTurn)||!empty(agent.inbox?.nextStep))fail()
  const rows=[],used=new Set(),batch=new AbortController()
  let timer=null
  let selected=null,closed=false,seenClaim=null,dispatchBusy=false
  const pending=()=>{
    const items=ctx.typertGateway.getPendingRemoteEvents()
    if(!Array.isArray(items))fail()
    return items.filter(x=>String(x.agentId)===id)
  }
  const own=()=>{try{return !closed&&!signal.aborted&&performance.now()<deadline&&current()===true&&fenceIntact()===true&&ctx.agents.get(id)===agent&&agent.session===session}catch{return false}}
  const finalStill=r=>{try{return finalCurrent(r.proof,{taskId,revision:r.ticket.revision,requestId:r.ticket.requestId,goalHash:r.ticket.goalHash})===true}catch{return false}}
  if(!own()||!empty(pending()))fail()
  const gate=revisionBoundary({owner,agent,session,taskId,sessionId:id,baselineCursor:session.seq-1,deadline,
    clock:()=>performance.now(),current:own,finalCurrent})
  const row=t=>rows.find(r=>r.ticket===t)
  const usable=()=>own()&&!gate.report().foreign&&!gate.report().unknown
  function poison(){gate.unknownEffect(owner);for(const r of rows){retire(r.lease);r.abort?.abort();r.answer=null}return false}
  const reject=()=>Promise.resolve({kind:'reject'})
  const removeEvent=ctx.on('session/event',(s,e)=>{
    if(s!==session)return
    try{
      if(!gate.observe(owner,s,e)){poison();return}
      if(e.type==='turn/end'){
        const r=rows.find(x=>x.claim?.turn===e.data?.turn)
        if(r){r.terminal=true;r.endKind=e.data.reason?.kind}
      }else if(e.type==='assistant/message'){
        const r=rows.find(x=>x.claim?.turn===e.data?.turn&&x.claim?.step===e.data?.step)
        if(r&&!r.retired&&e.data.interrupted!==true)r.answer=actualText(e.data.message)
      }
    }catch{poison()}
  })
  const removePreStep=ctx.on('agent/pre-step',(e,next)=>{
    if(e?.agent?.session?.id!==id)return next()
    const rpc=e.messages?.length===1?e.messages[0]?.source?.rpcId:null
    const r=rows.find(x=>x.ticket.requestId===rpc)??selected
    if(!r||e.agent!==agent||!usable()){poison();return reject()}
    const admitted=gate.preStep(owner,r.ticket,e)
    if(admitted||r.retired){r.claim=e;seenClaim=r}
    if(!admitted)return reject()
    return next()
  },{global:true,prepend:true})
  function close(){
    if(closed)return
    closed=true;gate.close(owner);batch.abort();clearTimeout(timer)
    for(const r of rows){retire(r.lease);r.abort?.abort();r.answer=null;r.text=null;r.proof=null;r.claim=null}
    seenClaim=null
    used.clear()
    // The production dedicated preset and retained revoked lease still deny
    // any future request on this exact session. Other sessions untouched.
    removeEvent?.();removePreStep?.();signal.removeEventListener('abort',close)
  }
  signal.addEventListener('abort',close,{once:true})
  timer=setTimeout(close,Math.max(1,Math.ceil(deadline-performance.now())))
  timer.unref?.()
  function onset(proof){
    if(!usable()||selected===null||selected.retired||rows.length!==1)return false
    try{if(onsetCurrent(proof,{taskId,revision:selected.ticket.revision,sessionId:id})!==true)return false}catch{return poison()}
    if(!gate.retireForOnset(owner))return false
    selected.retired=true;retire(selected.lease);selected.answer=null
    // Immediately veto all old result display and further wire admissions.
    // Do not cancel a broad session solely because an onset was witnessed.
    return true
  }
  function accept(proof,g,text){
    if(!usable()||proof===null||typeof proof!=='object'||used.has(proof)||typeof text!=='string'||typeof g!=='object'||g===null||
       g.taskId!==taskId||g.revision!==rows.length+1||g.revision>2||hash(text)!==g.goalHash||
       !grant({...g,revision:1})||g.expiresAtMs-Date.now()>deadline-performance.now()+25||
       (selected&&!selected.retired))return null
    let ticket
    try{ticket=gate.reserve(owner,proof,g)}catch{poison();return null}
    if(!ticket)return null
    const r={ticket,proof,g:Object.freeze({...g}),text,lease:null,abort:null,retired:false,claim:null,terminal:false,
      endKind:null,answer:null,published:false,attempted:false,accepted:false,cancelRequested:false}
    rows.push(r);used.add(proof);selected=r
    return ticket
  }
  function readNow(r){
    const claim=r?.claim
    return {agent:ctx.agents.get(id),session:agent.session,seq:session.seq,turn:claim?.turn,step:claim?.step,
      signal:claim?.signal,running:agent.status==='running',queue:[...agent.inbox.nextTurn,...agent.inbox.nextStep],pendingInput:pending()}
  }
  async function state(){return controller.state({sessionId:id},AbortSignal.any([signal,batch.signal,AbortSignal.timeout(3500)]))}
  function idleExact(r,s){
    const n=readNow(r)
    return usable()&&n.agent===agent&&n.session===session&&s?.cursor===n.seq-1&&s.active===true&&
      s.running===false&&!n.running&&empty(s.queue)&&empty(s.pendingInput)&&empty(n.queue)&&empty(n.pendingInput)&&gate.confirmIdle(owner,r.ticket,s)
  }
  async function drainOld(r){
    if(!r.attempted)return true
    const limit=Math.min(deadline,performance.now()+3500)
    while(usable()&&performance.now()<limit){
      const s=await state()
      if(!usable())return false
      if(r.terminal){
        if(idleExact(r,s))return true
        // Narrow first route: no asynchronous item-removal race, no
        // auto-resume, no cancelling a different manually queued prompt.
        if(s?.running===false&&(!empty(s.queue)||!empty(s.pendingInput)))return poison()
      }else if(r.claim&&!r.cancelRequested&&seenClaim===r&&s?.running===true&&empty(s.queue)&&empty(s.pendingInput)){
        const ok=gate.cancelExact(owner,r.ticket,s,()=>readNow(r),req=>controller.cancel(req))
        if(ok)r.cancelRequested=true
        else if(!usable())return false
      }
      await wait(25)
    }
    return poison()
  }
  async function dispatch(ticket){
    const r=row(ticket)
    if(!usable()||r!==selected||r.retired||r.attempted||dispatchBusy)return false
    dispatchBusy=true
    try{
      const previous=rows.length===2?rows[0]:null
      if(previous&&!await drainOld(previous))return false
      if(!usable()||selected!==r||r.retired||!finalStill(r))return poison()
      const prompt=gate.beginPrompt(owner,ticket,r.text)
      if(!prompt)return poison()
      const checks=prepareChecks(gate,owner,ticket,()=>usable()&&selected===r&&!r.retired&&finalStill(r))
      r.abort=new AbortController()
      r.lease=addRevisionLease(id,r.g,r.text,checkRoute,previous?.lease??null,checks)
      r.lease.signal=AbortSignal.any([signal,batch.signal,r.abort.signal]);r.lease.deadline=Math.min(r.lease.deadline,deadline)
      r.lease.ready=r.lease.accepted=true;r.attempted=true
      const receipt=await controller.prompt(prompt,r.lease.signal)
      r.text=null
      r.accepted=gate.promptReceipt(owner,ticket,receipt)
      return r.accepted&&usable()&&!r.retired
    }catch{return poison()}
    finally{dispatchBusy=false}
  }
  async function result(ticket){
    const r=row(ticket)
    if(!r?.accepted||r.published)return null
    try{
      while(usable()&&r===selected&&!r.retired&&!r.published&&finalStill(r)&&performance.now()<deadline){
        if(r.terminal){
          const s=await state()
          if(finalStill(r)&&idleExact(r,s)&&gate.publishable(owner,ticket)&&r.lease.posts===1&&r.lease.wirePrepared===1&&
             typeof r.answer==='string'&&r.answer.length){
            if(r.published)return null
            const answer=r.answer;r.published=true;r.answer=null
            settle(r.lease)
            return Object.freeze({taskId,revision:ticket.revision,requestId:ticket.requestId,sessionId:id,text:answer,actualTerminal:true,queueIdleKnown:true,modelPosts:1})
          }
          if(!usable()||r!==selected||r.retired)return null
          if(s?.running===false){poison();return null}
        }
        await wait(25)
      }
    }catch{poison()}
    return null
  }
  return Object.freeze({accept,onset,dispatch,result,close,report:()=>gate.report(),
    progress:ticket=>{const r=row(ticket);return r&&usable()&&!r.retired?Object.freeze({promptAccepted:r.accepted===true,modelStep:r.claim!==null&&r.lease?.prepared===1}):null}})
}
