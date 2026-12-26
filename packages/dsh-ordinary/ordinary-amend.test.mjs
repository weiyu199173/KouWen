import assert from 'node:assert/strict'
import test from 'node:test'
import {createHash,createHmac} from 'node:crypto'
import {EventEmitter} from 'node:events'
import {AMEND_FIELDS,verifyOrdinaryAmendment,listenOrdinaryAmendments} from './ordinary-amend.mjs'
const secret='a'.repeat(64),goal='fictional complete updated objective'
const hash=x=>createHash('sha256').update(x).digest('hex')
function frame(mode='queue'){
 const g={kind:'ordinary-amend',nonce:'b'.repeat(64),taskId:'c'.repeat(32),priorRevision:1,revision:mode==='queue'?1:2,
  requestId:'d'.repeat(24),sessionId:'session-'+'e'.repeat(32),mode,goalHash:hash(goal),source:'text',speech:null,
  rootExecution:{requestId:'f'.repeat(24),inputHash:hash('fictional original user input')},goal}
 return {...g,mac:createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(['kouwen-ordinary-active-amend-v1',...AMEND_FIELDS.map(k=>g[k])])).digest('hex')}
}
test('actual source envelope binds exact same session, goal and revision transition',()=>{
 for(const mode of ['queue','steer']){const g=frame(mode);assert.equal(verifyOrdinaryAmendment(g,secret),g)
  for(const altered of [{goal:'different'},{sessionId:'session-'+'1'.repeat(32)},{mode:'queue',revision:2},{priorRevision:2},{source:'voice'},{rootExecution:{...g.rootExecution,inputHash:'0'.repeat(64)}}])
   assert.equal(verifyOrdinaryAmendment({...g,...altered},secret),null)
 }
})
test('duplex actual frame reader accepts fragmented single canonical line once and refuses pipelining',async()=>{
 const socket=new EventEmitter(),stop=new AbortController(),g=frame();let seen=[],failed=0
 listenOrdinaryAmendments(socket,stop.signal,x=>(seen.push(x),true),()=>failed++)
 const raw=Buffer.from(JSON.stringify(g)+'\n')
 socket.emit('data',raw.subarray(0,20));socket.emit('data',raw.subarray(20));await new Promise(r=>setImmediate(r))
 assert.deepEqual(seen,[g]);assert.equal(failed,0)
 socket.emit('data',Buffer.concat([raw,raw]));await new Promise(r=>setImmediate(r))
 assert.equal(failed,1);assert.equal(seen.length,1)
 socket.emit('data',raw);await new Promise(r=>setImmediate(r));assert.equal(seen.length,1)
})
