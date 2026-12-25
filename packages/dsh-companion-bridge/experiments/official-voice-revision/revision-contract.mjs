// MIT. Experimental, not loaded by the installed bridge. No audio, provider,
// socket, model, renderer or real controller. A trusted paired Host must own
// the session, immutable final receipts and local authority before wiring it.
// Mirrors the alpha.1 public state/prompt and actual pre-step/event shapes.
import {createHash} from 'node:crypto'

const hex=(v,n)=>typeof v==='string'&&v.length===n&&/^[a-f0-9]+$/.test(v)
const hash=s=>createHash('sha256').update(s,'utf8').digest('hex')
const object=v=>v!==null&&typeof v==='object'
const textBlocks=blocks=>Array.isArray(blocks)&&blocks.length>0&&
  blocks.every(b=>object(b)&&Object.keys(b).length===2&&b.type==='text'&&typeof b.text==='string')
const messageHash=blocks=>textBlocks(blocks)?hash(JSON.stringify(blocks.map(b=>({type:'text',text:b.text})))):null
const exactUser=(m,t)=>object(m)&&m.role==='user'&&m.source?.kind==='user'&&
  m.source.rpcId===t.requestId&&Array.isArray(m.content)&&m.content.length===1&&
  textBlocks(m.content)&&hash(m.content[0].text)===t.goalHash
const integer=v=>Number.isSafeInteger(v)&&v>=0
const empty=v=>Array.isArray(v)&&v.length===0

/**
 * One pre-created own official session, maximum two accepted complete turns.
 * The caller, not this pure contract, supplies the actual paired/source
 * final witness and revocation proof. A revision is spent at Host acceptance,
 * never refunded after failure or reset. No API is called automatically.
 */
export function revisionBoundary({owner,agent,session,taskId,sessionId,baselineCursor=-1,deadline,clock,current,finalCurrent}){
  if(!object(owner)||!object(agent)||!object(session)||agent.session!==session||session.id!==sessionId||
     !/^session-[a-f0-9]{32}$/.test(sessionId)||!hex(taskId,32)||
     (!Number.isSafeInteger(baselineCursor)||baselineCursor<-1)||!Number.isFinite(deadline)||typeof clock!=='function'||typeof current!=='function'||
     typeof finalCurrent!=='function')throw Error('invalid fixture')
  const turns=[],history=[]
  let closed=false,unknown=false,foreign=false,lastSeq=baselineCursor,attempts=0
  const owned=o=>o===owner&&!closed&&!unknown&&!foreign&&clock()<deadline&&current()===true&&
    agent.session===session&&session.id===sessionId
  const row=t=>turns.find(r=>r.ticket===t)
  const latest=()=>turns.at(-1)
  const fail=()=>{unknown=true;return false}
  const live=(o,t)=>{const r=row(t);return owned(o)&&!!r&&r===latest()&&!r.retired&&!r.terminal}
  const readyBefore=r=>r&&((r.previous===null)||r.previous.drained===true)
  const report=()=>Object.freeze({accepted:turns.length,attempts,closed,unknown,foreign,
    revision:latest()?.ticket.revision??null})
  function retireForOnset(o){
    if(!owned(o))return false
    const r=latest()
    if(!r||r.retired)return false
    r.retired=true                  // immediate local old-result fence
    if(!r.invoked)r.drained=true     // positively never invoked official prompt
    return true
  }
  function reserve(o,final,{revision,requestId,goalHash}={}){
    if(!owned(o)||turns.length>=2||revision!==turns.length+1||!hex(requestId,24)||
       !hex(goalHash,64)||turns.some(r=>r.ticket.requestId===requestId)||
       (latest()&&!latest().retired)||finalCurrent(final,{taskId,revision,requestId,goalHash})!==true)return null
    const ticket=Object.freeze({taskId,revision,requestId,goalHash,sessionId})
    turns.push({ticket,previous:latest()??null,retired:false,invoked:false,ack:false,
      claim:null,prepared:false,userSeen:false,wire:false,answer:false,terminal:null,
      drained:false,cancelAttempted:false,queueRemoveAttempted:false})
    return ticket
  }
  // In this first conservative slice the new request is queue mode AFTER a
  // known old terminal and idle/clean inbox. Official steer is not immediate
  // cancellation and can park after a failed step. Do not pretend otherwise.
  function beginPrompt(o,t,text){
    const r=row(t)
    if(!live(o,t)||!readyBefore(r)||r.invoked||typeof text!=='string'||
       !text.trim()||text!==text.trim()||/[\u0000-\u001f\u007f]/.test(text.replaceAll('\n',''))||Buffer.byteLength(text)>8192||hash(text)!==t.goalHash)return null
    r.invoked=true
    return {sessionId,requestId:t.requestId,mode:'queue',content:[{type:'text',text}]}
  }
  function promptReceipt(o,t,receipt){
    const r=row(t)
    if(!owned(o)||!r?.invoked||r.ack)return false
    if(receipt?.accepted!==true)return fail()
    r.ack=true  // inbox acceptance only, may occur after pre-step callback
    return true
  }
  // Actual same-Agent pre-step event contains its claimed input, position and
  // exact step signal. This is stronger than guessing from a later UI/text.
  function preStep(o,t,e){
    const r=row(t),prior=r?.previous?.claim
    if(!owned(o)||!r?.invoked||r.terminal||e?.agent!==agent)return false
    if(r.claim||r.started!==e.turn||!integer(e.turn)||e.turn<1||e.step!==1||
      (prior&&(e.turn<=prior.turn||e.signal===prior.signal))||!(e.signal instanceof AbortSignal)||e.signal.aborted||
      !Array.isArray(e.messages)||e.messages.length!==1||!exactUser(e.messages[0],t)){foreign=true;return false}
    r.claim={turn:e.turn,step:e.step,signal:e.signal}
    if(r.retired){r.rejectedPreStep=true;return false} // exact old no-wire claim
    return live(o,t)
  }
  function matchesStep(r,e){
    const c=r?.claim
    return c&&e?.agent===agent&&e.turn===c.turn&&e.step===c.step&&e.signal===c.signal&&!c.signal.aborted
  }
  function prepareRequest(o,t,e){
    const r=row(t)
    if(!live(o,t))return false
    if(!matchesStep(r,e)||r.prepared)return fail()
    r.prepared=true
    return true
  }
  // Call only for a live session/event observation (not a caller-claimed
  // event). The actual synchronous event path and cursor must be wired later.
  function observe(o,s,e){
    if(!owned(o)||s!==session||!integer(e?.seq)||e.seq<=lastSeq)return false
    if(e.seq!==lastSeq+1)return fail() // observed fresh durable log cannot skip
    lastSeq=e.seq
    const d=e.data
    if(e.type==='user/message'){
      // Runtime-context/header handling stays in the original exact wire
      // fence. For this narrow synthetic contract any other user content
      // is not authority, and prevents new dispatch rather than accepting it.
      const r=turns.find(x=>exactUser(d,x.ticket))
      if(!r?.claim||r.userSeen||r.terminal||!r.prepared){
        foreign=true;return false
      }
      r.userSeen=true
      history.push({role:'user',digest:messageHash(d.content)})
    }else if(e.type==='assistant/message'){
      const r=turns.find(x=>x.claim?.turn===d?.turn&&x.claim?.step===d?.step)
      const m=d?.message,b=messageHash(m?.content)
      if(!r?.wire||r.terminal||r.answer||m?.role!=='assistant'||m.source?.kind!=='model'||
         m.source.provider!=='deepseek-official'||m.source.model!=='deepseek-flash'||!b){
        foreign=true;return false
      }
      r.answer=d.interrupted===true?'interrupted':'formed'
      history.push({role:'assistant',digest:b})
    }else if(e.type==='turn/start'){
      // After one prompt, an unexplained second official turn is foreign.
      const r=turns.find(x=>x.invoked&&!x.terminal&&x.started===undefined)
      if(!r||!integer(d?.turn)||d.turn<1){
        foreign=true;return false
      }
      r.started=d.turn
    }else if(e.type==='turn/end'){
      // A terminal of the old turn is not a terminal of the replacement.
      const r=turns.find(x=>x.claim?.turn===d?.turn)
      if(!r||r.terminal)return fail()
      const kind=d?.reason?.kind
      if(kind==='completed')r.terminal={kind,seq:e.seq}
      else if(kind==='aborted'&&r.cancelAttempted&&d.reason.reason?.kind==='user')r.terminal={kind,seq:e.seq}
      else if(kind==='blocked'&&r.retired&&r.rejectedPreStep&&!r.wire)r.terminal={kind,seq:e.seq}
      else return fail()
    }else if(e.type==='tool/call'||e.type==='tool/result'){
      foreign=true;return false
    }
    return true
  }
  // Both original stream guard and final serialized payload MUST still apply.
  // This adds history provenance; it never rewrites or reconstructs history.
  function allowWire(o,t,req){
    const r=row(t)
    if(!live(o,t))return false
    if(!r.prepared||!r.userSeen||r.wire||attempts>=2||req?.sessionId!==sessionId||
       req.signal!==r.claim.signal||req.signal.aborted||req.provider!=='deepseek-official'||
       req.model!=='deepseek-flash'||req.maxTokens!==1024||req.reasoningEffort!=='off'||
       (req.tools!==undefined&&!empty(req.tools))||!Array.isArray(req.messages)||
       req.messages.length!==history.length)return fail()
    const expected=history
    for(let i=0;i<expected.length;i++){
      const m=req.messages[i]
      if(m?.role!==expected[i].role||messageHash(m.content)!==expected[i].digest)return fail()
    }
    r.wire=true;attempts++             // never refunded, not cost/actual service evidence
    return true
  }
  // Exact old live identity, fresh state cursor, no other queue or approval.
  // The real adapter needs a SYNCHRONOUS current-agent and pending-input
  // recheck, same JS turn as original SessionController.cancel. Not an
  // asynchronous check-then-act or a general session cancel capability.
  function cancelExact(o,t,state,readNow,cancelNow){
    const r=row(t)
    if(!owned(o)||!r?.retired||latest()?.previous!==r||!r.claim||r.terminal||r.cancelAttempted||
       typeof readNow!=='function'||typeof cancelNow!=='function'||
       state?.active!==true||state.running!==true||state.cursor!==lastSeq||
       !empty(state.queue)||!empty(state.pendingInput))return false
    let n
    try{n=readNow()}catch{return fail()}
    if(!owned(o)||n?.agent!==agent||n.session!==session||n.seq!==lastSeq+1||
       n.turn!==r.claim.turn||n.step!==r.claim.step||n.signal!==r.claim.signal||
       n.signal.aborted||n.running!==true||!empty(n.queue)||!empty(n.pendingInput))return false
    r.cancelAttempted=true
    try{
      const v=cancelNow({sessionId})
      if(v?.accepted!==true||typeof v?.then==='function')return fail()
      return true // only cancellation REQUEST admission; no remote undo
    }catch{return fail()}
  }
  // If an uncommitted old claim returns to the queue, only the exact old
  // pending occurrence can be requested for removal. Never auto resume.
  function takeOldRemoval(o,t,state){
    const r=row(t)
    if(!owned(o)||!r?.retired||!r.terminal||r.drained||r.queueRemoveAttempted||
       state?.active!==true||state.running!==false||state.cursor!==lastSeq||
       !empty(state.pendingInput)||!Array.isArray(state.queue)||state.queue.length!==1)return null
    const q=state.queue[0]
    if(typeof q.id!=='string'||!q.id||q.rpcId!==t.requestId||
       !Array.isArray(q.content)||q.content.length!==1||!textBlocks(q.content)||hash(q.content[0].text)!==t.goalHash)return null
    r.queueRemoveAttempted=true
    // Caller must recheck the live item/owner synchronously before invoking
    // actual updateQueue; no authority or automatic invocation here.
    return {sessionId,itemId:q.id,action:{kind:'remove'}}
  }
  function removalReceipt(o,t,receipt){
    const r=row(t)
    if(!owned(o)||!r?.queueRemoveAttempted||r.queueRemoveAck)return false
    if(receipt?.accepted!==true)return fail()
    r.queueRemoveAck=true
    return true
  }
  function confirmIdle(o,t,state){
    const r=row(t)
    if(!owned(o)||!r?.terminal||(r.queueRemoveAttempted&&!r.queueRemoveAck)||state?.active!==true||state.running!==false||
       state.cursor!==lastSeq||state.cursor<r.terminal.seq||!empty(state.queue)||!empty(state.pendingInput))return false
    r.drained=true
    return true
  }
  function publishable(o,t){
    const r=row(t)
    return owned(o)&&!!r&&r===latest()&&!r.retired&&r.ack&&r.userSeen&&r.wire&&
      r.answer==='formed'&&r.terminal?.kind==='completed'&&r.drained===true
  }
  function unknownEffect(o){if(o!==owner)return false;unknown=true;return true}
  function close(o){if(o!==owner)return false;closed=true;return true}
  return Object.freeze({reserve,retireForOnset,beginPrompt,promptReceipt,preStep,
    prepareRequest,observe,allowWire,cancelExact,takeOldRemoval,removalReceipt,confirmIdle,
    publishable,unknownEffect,close,report})
}
