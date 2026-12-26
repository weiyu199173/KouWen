// MIT. Independent already-signed ordinary top-level task/lane bookkeeping.
// Not a model, planner, Agent loop, tool policy or native authority. The same
// original ordinaryTurn and actual official taskOwners produce the evidence.
import {createHash} from 'node:crypto'
const hex=(s,n)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/.test(s)
const sid=s=>typeof s==='string'&&/^session-[a-f0-9]{32}$/.test(s)
const positive=n=>Number.isSafeInteger(n)&&n>=1
const shape=g=>g&&hex(g.taskId,32)&&hex(g.requestId,24)&&hex(g.nonce,64)&&positive(g.revision)&&(g.sessionId===null||sid(g.sessionId))
const digest=s=>createHash('sha256').update(s,'utf8').digest('hex')
export function ordinaryLaneNames(g){
  if(!shape(g))return null
  // Short deterministic pathname, not authority: Unix socket pathname
  // capacity is small even in the existing private runtime directory.
  // Collisions are rejected, never overwrite a foreign/stale lane. The full
  // signed task/revision/request/nonce still must match before admission.
  const base='o-'+digest(g.taskId+':'+g.requestId+':'+g.nonce).slice(0,16)
  return Object.freeze({socket:base+'.sock',grant:base+'.json'})
}

export function createOrdinaryParallelRegistry({verify,ownerCurrent}={}){
  if(typeof verify!=='function'||typeof ownerCurrent!=='function')throw Error('exact ordinary pairing required')
  const tasks=new Map(),active=new Map(),sessions=new Map(),spent=new Set(),paths=new Set()
  let closed=false
  const owns=()=>{try{return !closed&&ownerCurrent()===true}catch{return false}}
  const current=t=>owns()&&active.get(t?.grant?.taskId)===t&&!t.controller.signal.aborted
  function admit(raw){
    const g=verify(raw)
    if(!owns()||!shape(g)||spent.has(g.nonce)||spent.has(g.requestId)||active.has(g.taskId))return null
    const names=ordinaryLaneNames(g)
    if(paths.has(names.socket)||paths.has(names.grant))return null
    const last=tasks.get(g.taskId)
    if(g.sessionId===null){if(last)return null}
    else if(!last||last.status!=='completed'||last.sessionId!==g.sessionId||last.revision!==g.revision)return null
    // Never a new Session for an unknown task or an alien manual Session.
    if(g.sessionId!==null&&sessions.get(g.sessionId)!==g.taskId)return null
    const grant=Object.freeze({...g,speech:g.speech===null?null:Object.freeze({...g.speech}),
      ...(g.rootExecution?{rootExecution:Object.freeze({...g.rootExecution})}:{})})
    const t={grant,names,controller:new AbortController(),sessionId:null,terminal:null,stopping:false}
    spent.add(g.nonce);spent.add(g.requestId);paths.add(names.socket);paths.add(names.grant)
    active.set(g.taskId,t);tasks.set(g.taskId,{revision:g.revision,sessionId:g.sessionId,status:'running'})
    return t
  }
  function observe(t,r){
    if(!current(t)||!r||typeof r!=='object'||!sid(r.sessionId))return false
    if(r.kind==='session'){
      if(t.sessionId!==null||t.grant.sessionId!==null&&t.grant.sessionId!==r.sessionId)return false
      const old=sessions.get(r.sessionId)
      if(old!==undefined&&old!==t.grant.taskId)return false
      t.sessionId=r.sessionId;sessions.set(r.sessionId,t.grant.taskId)
      tasks.set(t.grant.taskId,{revision:t.grant.revision,sessionId:r.sessionId,status:'running'})
      return true
    }
    if(t.sessionId!==r.sessionId||t.terminal!==null)return false
    if(r.kind==='ordinary-answer'){
      if(r.actualTerminal!==true||r.queueIdleKnown!==true||typeof r.text!=='string'||!r.text.trim())return false
      t.terminal='model';return true
    }
    if(r.kind==='ordinary-memory-answer'){
      if(!['completed','rejected'].includes(r.status)||r.documented!==true||r.modelPosts!==0||typeof r.commandId!=='string'||!r.commandId)return false
      t.terminal='local';return true
    }
    return r.kind==='progress' // actual ordinaryTurn performs its own event validation
  }
  function stop(taskId,revision,requestId){
    const t=active.get(taskId)
    if(!current(t)||t.grant.revision!==revision||t.grant.requestId!==requestId)return false
    t.stopping=true;t.controller.abort();return true // request only, not a result
  }
  function finish(t,result){
    if(active.get(t?.grant?.taskId)!==t)return false
    const known=current(t)&&result?.completed===true&&result.id===t.sessionId&&t.terminal!==null&&
      (t.terminal==='local'?result.localMemory===true:result.localMemory!==true)
    const {taskId,revision}=t.grant
    active.delete(taskId);paths.delete(t.names.socket);paths.delete(t.names.grant)
    tasks.set(taskId,{revision,sessionId:t.sessionId??t.grant.sessionId,status:known?'completed':'unknown'})
    t.controller.abort() // only this completed/unknown transport, never the other Agent
    return known
  }
  function state(taskId){const a=tasks.get(taskId);return a?Object.freeze({...a}):null}
  return Object.freeze({admit,observe,current,stop,finish,state,activeCount:()=>active.size,close(){
    closed=true;for(const t of active.values()){t.stopping=true;t.controller.abort()}
    active.clear();tasks.clear();sessions.clear();spent.clear();paths.clear()
  }})
}
