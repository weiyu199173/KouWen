// MIT. Duplex control only on the original authenticated ordinary-task peer.
// A fresh root proposal, complete input, current Session and previous revision
// are bound separately. This envelope never grants additional official tools.
import {createHash,createHmac,timingSafeEqual} from 'node:crypto'
export const AMEND_FIELDS=['kind','nonce','taskId','priorRevision','revision','requestId','sessionId','mode','goalHash','source','speech','rootExecution']
const hex=(s,n)=>typeof s==='string'&&new RegExp('^[a-f0-9]{'+n+'}$').test(s)
const positive=n=>Number.isSafeInteger(n)&&n>=1
const exact=(x,keys)=>x!==null&&typeof x==='object'&&Object.keys(x).length===keys.length&&keys.every(k=>Object.hasOwn(x,k))
const sha=x=>createHash('sha256').update(x,'utf8').digest('hex')
const mac=(k,a)=>createHmac('sha256',Buffer.from(k,'hex')).update(JSON.stringify(a)).digest('hex')
export function verifyOrdinaryAmendment(g,secret){
  if(!hex(secret,64)||!exact(g,[...AMEND_FIELDS,'goal','mac'])||g.kind!=='ordinary-amend'||
     !hex(g.nonce,64)||!hex(g.taskId,32)||!positive(g.priorRevision)||!positive(g.revision)||
     !hex(g.requestId,24)||typeof g.sessionId!=='string'||!/^session-[a-f0-9]{32}$/.test(g.sessionId)||
     !['queue','steer'].includes(g.mode)||g.revision!==(g.mode==='queue'?g.priorRevision:g.priorRevision+1)||
     !hex(g.goalHash,64)||typeof g.goal!=='string'||!g.goal.isWellFormed()||!g.goal.trim()||
     g.goal.trim()!==g.goal||Buffer.byteLength(g.goal)>8000||sha(g.goal)!==g.goalHash||
     !exact(g.rootExecution,['requestId','inputHash'])||!hex(g.rootExecution.requestId,24)||!hex(g.rootExecution.inputHash,64)||
     !hex(g.mac,64))return null
  const r=g.speech
  if(g.source==='text'){if(r!==null)return null}
  else if(g.source!=='voice'||!exact(r,['epoch','ordinal','nonce','requestId','goalHash'])||
    !positive(r.epoch)||!positive(r.ordinal)||!hex(r.nonce,64)||!hex(r.requestId,24)||r.goalHash!==g.rootExecution.inputHash)return null
  const expected=mac(secret,['kouwen-ordinary-active-amend-v1',...AMEND_FIELDS.map(k=>g[k])])
  return timingSafeEqual(Buffer.from(g.mac,'hex'),Buffer.from(expected,'hex'))?g:null
}
export function listenOrdinaryAmendments(socket,signal,admit,failed){
  if(typeof admit!=='function'||typeof failed!=='function')throw Error('missing original control owner')
  let bytes=Buffer.alloc(0),busy=false,closed=false
  const close=()=>{closed=true;socket.off('data',data);signal.removeEventListener('abort',close);bytes=Buffer.alloc(0)}
  const reject=()=>{if(!closed){close();failed()}}
  const data=chunk=>{
    if(closed||signal.aborted)return
    bytes=Buffer.concat([bytes,chunk]);if(bytes.length>32768)return reject()
    const end=bytes.indexOf(10)
    if(end===-1)return
    if(busy||end!==bytes.length-1)return reject() // no pipelined or ambiguous control
    let frame
    try{const raw=bytes.subarray(0,end).toString('utf8');frame=JSON.parse(raw);if(JSON.stringify(frame)!==raw)throw Error()}
    catch{return reject()}
    bytes=Buffer.alloc(0);busy=true
    Promise.resolve().then(()=>!closed&&!signal.aborted&&admit(frame)).then(ok=>{
      busy=false;if(ok!==true&&!closed)reject()
    },reject)
  }
  socket.on('data',data);signal.addEventListener('abort',close,{once:true});if(signal.aborted)close()
  return close
}
