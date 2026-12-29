// MIT. Original rc.4 DSH Session observation; no model, Session creation,
// provider request, disk history enumeration or competing task runner.
import {createHash} from 'node:crypto'
import {exact} from './contract.mjs'
import {loadOfficialDshServices} from './official-dsh-executor.mjs'
import {workspaceWitness} from './workspace-scope.mjs'

const sha=s=>createHash('sha256').update(s).digest('hex')
const raw=v=>v?.[Symbol.for('cordis.original')]??v
const deny=()=>Error('KOUWEN_DSH_OBSERVATION_DENIED')
const hex=(v,n)=>typeof v==='string'&&v.length===n&&/^[0-9a-f]+$/.test(v)
const req=v=>typeof v==='string'&&/^[0-9a-f]{24,64}$/.test(v)
const token=v=>typeof v==='string'&&v.length>0&&Buffer.byteLength(v)<=512&&!/[\p{Cc}\p{Cf}\p{Cs}\s]/u.test(v)
const uint=(v,n=0)=>Number.isSafeInteger(v)&&v>=n
const SCOPE=['profileRef','projectRef','taskId','revision','authorityEpoch','ownerGeneration',
  'requestId','goalHash','sessionId','createdAt','messageId','insertionSeq','workspaceId','workspacePath',
  'agentPreset','provider','model','reasoningEffort','endpoint','configuration']
const ID=['profileRef','projectRef','taskId','revision','authorityEpoch','ownerGeneration',
  'requestId','goalHash','sessionId','createdAt','messageId','insertionSeq','configuration']
const PAGE=256, BUDGET=4096, CACHE=64, ANSWER_BYTES=8192
const unavailable=(status='unavailable')=>({status,proof:null,answer:null})
export function checkedObservationScope(scope){
  if(!exact(scope,SCOPE)||![scope.profileRef,scope.taskId,scope.messageId,scope.workspaceId,
       scope.agentPreset,scope.model].every(token)||!(scope.projectRef===null||token(scope.projectRef))||
     !(scope.reasoningEffort===null||token(scope.reasoningEffort))||
     ![scope.revision,scope.createdAt].every(v=>uint(v,1))||
     ![scope.authorityEpoch,scope.ownerGeneration].every(v=>uint(v))||
     !(scope.insertionSeq===null||uint(scope.insertionSeq))||
     !req(scope.requestId)||!hex(scope.goalHash,64)||!hex(scope.configuration,64)||
     typeof scope.sessionId!=='string'||!/^session-[0-9a-f]{32}$/.test(scope.sessionId)||
     typeof scope.workspacePath!=='string'||!scope.workspacePath.startsWith('/')||
     scope.workspacePath.includes('\0')||Buffer.byteLength(scope.workspacePath)>4096||
     !['deepseek-official','deepseek-account'].includes(scope.provider)||
     typeof scope.endpoint!=='string'||!scope.endpoint.startsWith('https://')||
     Buffer.byteLength(scope.endpoint)>512||scope.agentPreset==='kouwen-native-text')throw deny()
  return Object.freeze({...scope})
}
function ownedMessage(m,s){
  if(m?.id!==s.messageId&&m?.source?.rpcId!==s.requestId)return false
  if(m?.id!==s.messageId||m?.role!=='user'||m?.source?.kind!=='user'||m.source.rpcId!==s.requestId||
     !Array.isArray(m.content)||m.content.length!==1||m.content[0]?.type!=='text'||
     typeof m.content[0].text!=='string'||sha(m.content[0].text)!==s.goalHash)throw deny()
  return true
}
function readable(message){
  if(message?.role!=='assistant'||message.source?.kind!=='model'||!Array.isArray(message.content))return null
  const parts=[]
  for(const block of message.content){
    // Only the actual visible text. Never reasoning, tool arguments,
    // images, internal error messages, paths or raw tool results.
    if(block?.type==='text'){
      if(typeof block.text!=='string'||/[\u0000\p{Cs}]/u.test(block.text))return null
      parts.push(block.text)
    }
  }
  const text=parts.join('')
  let bytes=0,out=''
  for(const ch of text){
    const n=Buffer.byteLength(ch)
    if(bytes+n>ANSWER_BYTES)return {text:out,truncated:true}
    out+=ch;bytes+=n
  }
  return {text:out,truncated:false}
}

function newFold(scope){
  return {cursor:scope.insertionSeq??0,anchored:false,position:null,insertSeq:null,
    open:null,lastTurn:null,assigned:null,entered:null,terminal:null,conflict:false}
}
function mark(st,status,event,turn,stage,reason,answer=null,toolFailures=false){
  st.terminal={status,eventSeq:event.seq,turn,stage,reason,answer,toolFailures}
}
function splice(st,scope,event){
  const e=event.data
  if(!e||!['next-turn','next-step'].includes(e.target)||!uint(e.start)||
     !(e.removedCount===undefined||uint(e.removedCount,1))||
     !(e.outcome===undefined||e.outcome==='canceled')||!Array.isArray(e.inserted))throw deny()
  const inserted=[]
  for(let i=0;i<e.inserted.length;i++)if(ownedMessage(e.inserted[i],scope))inserted.push(i)
  if(inserted.length>1)throw deny()
  if(!st.anchored&&scope.insertionSeq!==null&&event.seq===scope.insertionSeq&&inserted.length!==1)throw deny()
  if(inserted.length&&!st.anchored){
    if(scope.insertionSeq!==null&&event.seq!==scope.insertionSeq||e.target!=='next-turn')throw deny()
    st.anchored=true;st.insertSeq=event.seq
  }
  const p=st.position,remove=e.removedCount??0
  if(p&&p.target===e.target){
    if(p.index>=e.start&&p.index<e.start+remove){
      st.position=null
      if(e.outcome==='canceled'){
        if(st.entered!==null||st.terminal!==null)throw deny()
        // Replacement is not a user Stop: the prior exact pending text
        // was discarded in favor of an inserted own/other revision.
        mark(st,e.inserted.length?'superseded':'stopped',event,null,'pending-remove',
          e.inserted.length?'superseded':'canceled')
      }else{
        if(!st.open||st.entered!==null||st.terminal!==null||e.target!=='next-turn')throw deny()
        st.assigned={turn:st.open.turn,seq:event.seq}
        st.open.claimed=true
      }
    }else if(p.index>=e.start+remove)p.index+=e.inserted.length-remove
  }
  if(inserted.length){
    if(st.position||st.terminal!==null||st.entered!==null)throw deny()
    // Original driver may requeue an unopened claim on interruption. It
    // is again pending, not completed or externally stopped.
    st.position={target:e.target,index:e.start+inserted[0]}
    st.assigned=null
    st.insertSeq=event.seq
    if(st.open)st.open.claimed=false
  }
}
function foldEvent(st,s,event){
  if(event.seq!==st.cursor)throw deny()
  if(s.insertionSeq!==null&&event.seq===s.insertionSeq&&event.type!=='agent/inbox/spliced')throw deny()
  const e=event.data
  switch(event.type){
    case 'agent/inbox/spliced':splice(st,s,event);break
    case 'turn/start':
      if(!uint(e?.turn,1)||st.open||st.lastTurn!==null&&e.turn<=st.lastTurn)throw deny()
      st.open={turn:e.turn,start:event.seq,step:null,lastStep:0,claimed:false,entered:false,
        foreign:false,mismatch:false,lastAssistant:null,tools:new Set(),toolFailures:false}
      st.lastTurn=e.turn
      break
    case 'step/start':
      if(st.open){
        if(e.turn!==st.open.turn||!uint(e.step,1)||st.open.step!==null||e.step<=st.open.lastStep)throw deny()
        st.open.step=e.step;st.open.lastStep=e.step
      }
      break
    case 'user/message':{
      const mine=ownedMessage(e,s)
      if(mine){
        if(!st.anchored||!st.open||!st.open.claimed||st.position!==null||st.open.step===null||
           st.entered!==null||st.assigned?.turn!==st.open.turn||st.terminal!==null)throw deny()
        st.entered={turn:st.open.turn,seq:event.seq}
        st.open.entered=true
      }else if(st.open&&(e?.source?.kind==='user'||e?.source?.kind==='retry')){
        st.open.foreign=true
      }
      break
    }
    case 'assistant/message':
      if(st.open&&(st.open.claimed||st.open.entered)){
        if(e.turn!==st.open.turn||e.step!==st.open.step)throw deny()
        if(e.message?.source?.kind!=='model'||e.message.source.provider!==s.provider||
           e.message.source.model!==s.model)st.open.mismatch=true
        st.open.lastAssistant=e.interrupted===true?null:readable(e.message)
        // Like the original ToolCallRecovery projection, assistant blocks
        // establish pending calls even if a dispatch was never reached.
        for(const block of e.message?.content??[])if(block.type==='tool-call'){
          if(typeof block.id!=='string'||st.open.tools.has(block.id))throw deny()
          st.open.tools.add(block.id)
        }
      }
      break
    case 'tool/call':
      if(st.open&&(st.open.claimed||st.open.entered)){
        if(e.turn!==st.open.turn||e.step!==st.open.step||typeof e.callId!=='string'||!st.open.tools.has(e.callId))throw deny()
      }
      break
    case 'tool/result':
      if(st.open&&(st.open.claimed||st.open.entered)){
        if(e.turn!==st.open.turn||typeof e.message?.toolCallId!=='string'||
           e.message.source?.callId!==e.message.toolCallId||event.surfaceOp!=='append'||
           !st.open.tools.delete(e.message.toolCallId))throw deny()
        if(e.message.isError===true)st.open.toolFailures=true
      }
      break
    case 'step/end':
      if(st.open){
        if(e.turn!==st.open.turn||e.step!==st.open.step)throw deny()
        st.open.step=null
      }
      break
    case 'turn/end':
      if(st.open){
        const o=st.open
        if(o.turn!==e.turn||o.step!==null)throw deny()
        if(o.claimed||o.entered){
          if(st.terminal!==null)throw deny()
          const reason=e.reason?.kind
          if(o.foreign||o.mismatch)
            mark(st,'unknown',event,o.turn,'turn-end',o.foreign?'mixed-user-input':'model-mismatch')
          else if(o.entered&&reason==='completed'&&o.lastAssistant!==null&&o.tools.size===0)
            mark(st,'completed',event,o.turn,'turn-end','completed',o.lastAssistant,o.toolFailures)
          else if(reason==='aborted')
            mark(st,'stopped',event,o.turn,'turn-end','aborted',null,o.toolFailures)
          else if(['error','blocked','max-tokens'].includes(reason))
            mark(st,'failed',event,o.turn,'turn-end',reason,null,o.toolFailures)
          else mark(st,'unknown',event,o.turn,'turn-end',reason==='interrupted'?'interrupted':'incomplete-turn')
        }
        st.open=null
      }
      break
  }
  st.cursor++
}
function projection(st,s,cut){
  if(!st.anchored||st.cursor!==cut)return unavailable()
  let p=st.terminal
  if(!p&&st.position!==null)p={status:'queued',eventSeq:st.insertSeq,turn:null,stage:'pending',reason:'pending',
                             answer:null,toolFailures:false}
  if(!p&&st.open&&(st.open.claimed||st.open.entered)){
    p={status:'running',eventSeq:st.entered?.seq??st.assigned?.seq,turn:st.open.turn,
       stage:st.open.entered?'entered':'claimed',reason:st.open.entered?'entered':'claimed',
       answer:null,toolFailures:false}
  }
  if(!p||!uint(p.eventSeq)||p.eventSeq>=cut)return unavailable()
  const answer=p.answer?.text??null
  return {status:p.status,proof:{
    ...Object.fromEntries(ID.map(k=>[k,s[k]])),cutSeq:cut,eventSeq:p.eventSeq,turn:p.turn,
    stage:p.stage,reason:p.reason,answerHash:answer===null?null:sha(answer),
    answerTruncated:p.answer?.truncated??false,toolFailures:p.toolFailures
  },answer}
}

// One original authenticated owner scope/receipt at a time. Cache only a
// derived cursor per exact request, never tasks, permissions or old history.
// A long log is read incrementally across bounded polls; eviction only
// causes reread and never makes a receipt or grants execution.
export function createOfficialDshObserver(ctx,owner){
  if(typeof owner?.current!=='function'||typeof owner?.stopCurrent!=='function'||typeof owner?.consumeStop!=='function')throw deny()
  const svc=loadOfficialDshServices(ctx),cache=new Map()
  let closed=false,busy=false
  const binding=s=>JSON.stringify(s)
  function lookup(s,signal,stopId=null){
    if(closed||!(signal instanceof AbortSignal)||signal.aborted||svc.current()!==true||
       (stopId===null?owner.current(s):owner.stopCurrent(s,stopId))!==true)throw deny()
    const scopeWitness=workspaceWitness(svc.workspaces,s.workspaceId,s.workspacePath)
    const workspace=scopeWitness?.workspace,session=svc.sessions.get(s.sessionId),agent=svc.agents.get(s.sessionId)
    const current=()=>{try{
      if(closed||signal.aborted||svc.current()!==true||
         (stopId===null?owner.current(s):owner.stopCurrent(s,stopId))!==true||
         !workspace||scopeWitness.current()!==true||
         !workspace.sessionIds.includes(s.sessionId)||svc.workspaces.archivedSessionIds.includes(s.sessionId)||
         !session||!agent||agent.id!==s.sessionId||raw(agent.session)!==raw(session)||
         raw(svc.sessions.get(s.sessionId))!==raw(session)||raw(svc.agents.get(s.sessionId))!==raw(agent)||
         session.id!==s.sessionId||session.header?.id!==s.sessionId||session.header.createdAt!==s.createdAt||
         session.header.cwd!==s.workspacePath||session.header.isSeeded!==false||
         session.header.parentSession!==undefined||session.header.origin!==undefined||
         svc.presets.composedPreset(agent.ctx)!==s.agentPreset)return false
      const m=agent.model.current()
      return m?.provider===s.provider&&m.model===s.model&&(m.reasoningEffort??null)===s.reasoningEffort
    }catch{return false}}
    if(!current()||typeof session.readEvents!=='function'||typeof session.isOwnSeq!=='function')throw deny()
    return {session,agent,current}
  }
  async function read(scope,signal,stopId=null){
    const s=checkedObservationScope(scope),w=lookup(s,signal,stopId),key=binding(s)
    const cut=w.session.seq
    if(!uint(cut)||s.insertionSeq!==null&&s.insertionSeq>=cut)throw deny()
    let entry=cache.get(key)
    if(!entry||entry.session!==w.session||entry.state.cursor>cut)entry={session:w.session,state:newFold(s)}
    const st=entry.state
    try{
      const limit=Math.min(cut,st.cursor+BUDGET)
      while(st.cursor<limit){
        const from=st.cursor,to=Math.min(limit,from+PAGE),page=await w.session.readEvents(from,to)
        if(!w.current()||!Array.isArray(page)||page.length!==to-from)throw deny()
        for(const event of page){
          if(!w.session.isOwnSeq(event.seq))throw deny()
          foldEvent(st,s,event)
        }
      }
      if(!w.current())throw deny()
      cache.delete(key);cache.set(key,entry)
      while(cache.size>CACHE)cache.delete(cache.keys().next().value)
      // Snapshot may be older than a concurrently appended event; the
      // exact cut is part of the proof. For Stop actual live cut must
      // additionally equal session.seq immediately before the side effect.
      return {s,w,st,cut,view:projection(st,s,cut)}
    }catch(error){cache.delete(key);throw error}
  }
  async function observe(s,signal){
    if(busy||closed)return unavailable()
    busy=true
    try{return (await read(s,signal)).view}
    catch{return unavailable()}
    finally{busy=false}
  }
  async function stop(scope,stopId,signal){
    if(busy||closed||!req(stopId))return unavailable('not_admitted')
    busy=true
    let attempted=false
    try{
      const {s,w,st,cut,view}=await read(scope,signal,stopId)
      if(view.proof&&['stopped','superseded','completed','failed'].includes(view.status))return view
      // Public rc.4 exact pending message removal only. SessionController
      // cancel accepts sessionId, not expected turn/eventSeq, and returns
      // accepted before abort settlement. KeepInbox preserves queued work
      // for a later wake, not a guarantee that neighboring work executes.
      // A log projection and whole-Agent whenIdle are not live signal tokens.
      // Never spend an unsupported active stopId or call broad cancellation.
      // A later exact turn/end(aborted) may be independently observed.
      if(view.status!=='queued'||st.position===null||w.session.seq!==cut)return unavailable('unknown')
      const pending=[...w.agent.inbox.nextTurn,...w.agent.inbox.nextStep].filter(m=>ownedMessage(m,s))
      if(pending.length!==1||typeof w.agent.inbox.remove!=='function'||!w.current()||
         owner.consumeStop(s,stopId)!==true||!w.current()||w.session.seq!==cut)return unavailable('not_admitted')
      attempted=true
      if(w.agent.inbox.remove(s.messageId)!==true)return unavailable('unknown')
      const after=w.session.seq
      if(!uint(after)||after<=cut||after-cut>PAGE)return unavailable('unknown')
      const verified=await read(s,signal,stopId)
      if(!w.current()||verified.view.status!=='stopped'||
         verified.view.proof?.stage!=='pending-remove'||verified.view.proof.eventSeq<cut)
        return unavailable('unknown')
      return verified.view
    }catch{return unavailable(attempted?'unknown':'not_admitted')}
    finally{busy=false}
  }
  return {observe,stop,close(){closed=true;cache.clear()}}
}
