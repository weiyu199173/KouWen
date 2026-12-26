import {test} from 'node:test'
import assert from 'node:assert/strict'
import {createHash,createHmac} from 'node:crypto'
import {createOrdinaryParallelRegistry,ordinaryLaneNames} from './ordinary-parallel-registry.mjs'
import {verifyOrdinaryGrant,advanceOrdinaryLanes} from './index.mjs'
import {verifyOrdinaryAmendment,AMEND_FIELDS} from './ordinary-amend.mjs'
const secret='a'.repeat(64),sha=t=>createHash('sha256').update(t).digest('hex')
const mac=a=>createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(a)).digest('hex')
const sid=d=>'session-'+d.repeat(32)
function grant(d,r,{voice=false,sessionId=null,revision=1}={}){
 const text='fictional '+r,rootExecution={requestId:(r==='a'?'e':r).repeat(24),inputHash:sha(text)}
 const speech=voice?{epoch:1,ordinal:2,nonce:'3'.repeat(64),requestId:'4'.repeat(24),goalHash:rootExecution.inputHash}:null
 const g={nonce:r.repeat(64),taskId:d.repeat(32),revision,requestId:r.repeat(24),goalHash:sha(text),source:voice?'voice':'text',speech,sessionId,rootExecution}
 g.mac=mac(['kouwen-ordinary-root-execution-v1',...Object.values(g)]);return g
}
const frames=(g,id,kind,extra={})=>({kind,sessionId:id,taskId:g.taskId,revision:g.revision,requestId:g.requestId,...extra})
const registry=()=>createOrdinaryParallelRegistry({verify:g=>verifyOrdinaryGrant(g,secret),verifyAmend:g=>verifyOrdinaryAmendment(g,secret),ownerCurrent:()=>true})
test('production poll starts a second exact independent task without waiting for first DSH or disabling microphone',()=>{
 const lanes=registry(),active=new Map(),started=[],lost=new Set();let speech=0
 const ga=grant('1','a'),gb=grant('2','b',{voice:true})
 const candidate=g=>({g,path:ordinaryLaneNames(g).socket,name:ordinaryLaneNames(g).grant})
 const tick=candidates=>advanceOrdinaryLanes({lanes,active,candidates,ownerCurrent:()=>true,
   liveLane:l=>lanes.current(l.t)&&!lost.has(l.t.grant.taskId),run:l=>started.push(l),speechPoll:()=>speech++})
 tick([candidate(ga)]);assert.equal(started.length,1);assert.equal(speech,1)
 tick([candidate(ga),candidate(gb)]);assert.equal(started.length,2);assert.equal(lanes.activeCount(),2)
 assert.equal(speech,1) // only exact pending voice receipt, not other active text
 const [a,b]=started;b.voicePending=false
 tick([candidate(ga),candidate(gb)]);assert.equal(started.length,2);assert.equal(speech,2)
 assert.notEqual(a.path,b.path)
 lost.add(gb.taskId);tick([])
 assert.equal(b.t.controller.signal.aborted,true);assert.equal(a.t.controller.signal.aborted,false);assert.equal(lanes.current(a.t),true)
 lanes.close()
})
test('signed own-session steer advances only one task revision; foreign/old receipts and stops rejected',()=>{
 const lanes=registry(),ga=grant('5','c'),gb=grant('6','d'),a=lanes.admit(ga),b=lanes.admit(gb)
 assert.ok(a&&b);assert.ok(lanes.observe(a,frames(ga,sid('5'),'session')));assert.ok(lanes.observe(b,frames(gb,sid('6'),'session')))
 const goal='fictional amended second task',amend={kind:'ordinary-amend',nonce:'7'.repeat(64),taskId:gb.taskId,priorRevision:1,revision:2,
   requestId:'8'.repeat(24),sessionId:sid('6'),mode:'steer',goalHash:sha(goal),source:'text',speech:null,
   rootExecution:{requestId:'9'.repeat(24),inputHash:sha(goal)},goal}
 amend.mac=mac(['kouwen-ordinary-active-amend-v1',...AMEND_FIELDS.map(k=>amend[k])])
 assert.equal(lanes.canAmend(a,amend),null)
 let registered=0
 assert.equal(lanes.amend(b,amend,()=>{registered++;return true}),true);assert.equal(registered,1)
 assert.equal(lanes.canAmend(b,amend),null)
 assert.equal(lanes.stop(gb.taskId,1,gb.requestId),false)
 assert.equal(lanes.observe(b,frames(gb,sid('6'),'ordinary-answer',{text:'old',actualTerminal:true,queueIdleKnown:true})),false)
 assert.equal(lanes.observe(b,frames(amend,sid('6'),'progress',{stage:'model_step'})),false)
 assert.ok(lanes.observe(b,frames(amend,sid('6'),'ordinary-amend-accepted',{mode:'steer',priorRevision:1})))
 assert.ok(lanes.observe(b,frames(amend,sid('6'),'progress',{stage:'model_step'})))
 assert.ok(lanes.observe(a,frames(ga,sid('5'),'ordinary-answer',{text:'first',actualTerminal:true,queueIdleKnown:true})))
 assert.ok(lanes.finish(a,{completed:true,id:sid('5'),revision:1}))
 assert.ok(lanes.observe(b,frames(amend,sid('6'),'ordinary-answer',{text:'second',actualTerminal:true,queueIdleKnown:true})))
 assert.ok(lanes.finish(b,{completed:true,id:sid('6'),revision:2}))
 assert.equal(lanes.state(gb.taskId).revision,2)
 assert.equal(lanes.admit(grant('5','f',{sessionId:sid('6')})),null)
 const c=lanes.admit(grant('6','f',{sessionId:sid('6'),revision:2}));assert.ok(c)
 lanes.close()
})

test('peer closes after already witnessed actual terminal; known result not erased, explicit earlier Stop stays unknown',()=>{
 const lanes=registry(),g=grant('a','b'),t=lanes.admit(g)
 assert.ok(lanes.observe(t,frames(g,sid('a'),'session')))
 assert.ok(lanes.observe(t,frames(g,sid('a'),'ordinary-answer',{text:'actual terminal',actualTerminal:true,queueIdleKnown:true})))
 t.controller.abort() // local recipient can close immediately after receiving terminal
 assert.equal(lanes.finish(t,{completed:true,id:sid('a'),revision:1}),true)
 assert.equal(lanes.state(g.taskId).status,'completed')
 const x=grant('c','d'),u=lanes.admit(x)
 assert.ok(lanes.observe(u,frames(x,sid('c'),'session')))
 assert.ok(lanes.stop(x.taskId,x.revision,x.requestId))
 assert.equal(lanes.observe(u,frames(x,sid('c'),'ordinary-answer',{text:'late',actualTerminal:true,queueIdleKnown:true})),false)
 assert.equal(lanes.finish(u,{completed:true,id:sid('c'),revision:1}),false)
 assert.equal(lanes.state(x.taskId).status,'unknown')
 lanes.close()
})
