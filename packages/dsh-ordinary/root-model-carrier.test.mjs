import test from 'node:test'
import assert from 'node:assert/strict'
import {createHmac} from 'node:crypto'
import {verifyRootModelGrant,verifyRootWebGrant} from './root-model-carrier.mjs'
import {verifyOrdinaryGrant} from './index.mjs'
const key='a'.repeat(64),id='1'.repeat(24),input='b'.repeat(64),goal='c'.repeat(64)
const sign=(domain,g)=>({...g,mac:createHmac('sha256',Buffer.from(key,'hex')).update(JSON.stringify([domain,...Object.values(g)])).digest('hex')})
test('signed root input binds exact payload and current identity without raw content',()=>{
  const g=sign('kouwen-root-model-grant-v1',{nonce:'9'.repeat(64),requestId:id,payloadHash:input})
  assert.ok(verifyRootModelGrant(g,key))
  assert.equal(verifyRootModelGrant({...g,payloadHash:goal},key),null)
  assert.equal(verifyRootModelGrant({...g,requestId:'2'.repeat(24)},key),null)
  assert.equal(verifyRootModelGrant({...g,text:'not allowed'},key),null)
  assert.equal(verifyRootModelGrant(g,'3'.repeat(64)),null)
})
test('model-derived goal has separate domain from original speech input',()=>{
  const g={nonce:'9'.repeat(64),taskId:'8'.repeat(32),revision:1,requestId:id,goalHash:goal,source:'voice',
    speech:{epoch:1,ordinal:1,nonce:'7'.repeat(64),requestId:'2'.repeat(24),goalHash:input},sessionId:null,
    rootExecution:{requestId:'4'.repeat(24),inputHash:input}}
  const good=sign('kouwen-ordinary-root-execution-v1',g)
  assert.ok(verifyOrdinaryGrant(good,key))
  assert.equal(verifyOrdinaryGrant(sign('kouwen-ordinary-grant-v1',g),key),null)
  assert.equal(verifyOrdinaryGrant({...good,goalHash:input},key),null)
  assert.equal(verifyOrdinaryGrant(sign('kouwen-ordinary-root-execution-v1',{...g,speech:{...g.speech,goalHash:goal}}),key),null)
  assert.equal(verifyOrdinaryGrant({...good,rootExecution:{...g.rootExecution,requestId:id}},key),null)
  const legacy={...g};delete legacy.rootExecution
  assert.equal(verifyOrdinaryGrant(sign('kouwen-ordinary-grant-v1',legacy),key),null)
  const same={...legacy,goalHash:input}
  assert.ok(verifyOrdinaryGrant(sign('kouwen-ordinary-grant-v1',same),key))
})

test('new private web work signature binds actual original request, query and local task',()=>{
 const g=sign('kouwen-root-web-grant-v1',{kind:'root-web',nonce:'9'.repeat(64),requestId:id,taskId:'8'.repeat(32),revision:1,rootRequestId:'4'.repeat(24),inputHash:input,queryHash:goal})
 assert.ok(verifyRootWebGrant(g,key))
 for(const field of ['taskId','revision','rootRequestId','inputHash','queryHash']) {
   const changed=field==='revision'?2:field==='taskId'?'5'.repeat(32):field==='rootRequestId'?'6'.repeat(24):'5'.repeat(64)
   assert.equal(verifyRootWebGrant({...g,[field]:changed},key),null)
 }
 assert.equal(verifyRootModelGrant(g,key),null)
 assert.equal(verifyRootWebGrant({...g,query:'raw user query'},key),null)
})

test('exact private control witness preserves and narrows the existing unclaimed desktop proposal only',async()=>{
 const {bindExistingDesktopControl}=await import('./root-model-carrier.mjs')
 const control={rootRequestId:'4'.repeat(24),inputHash:input,goalHash:goal,taskId:'8'.repeat(32),revision:1}
 const g=sign('kouwen-root-model-control-grant-v1',{nonce:'9'.repeat(64),requestId:id,payloadHash:'5'.repeat(64),visualControl:control})
 assert.ok(verifyRootModelGrant(g,key))
 assert.equal(verifyRootModelGrant({...g,visualControl:{...control,taskId:'7'.repeat(32)}},key),null)
 assert.equal(verifyRootModelGrant(sign('kouwen-root-model-grant-v1',{nonce:g.nonce,requestId:g.requestId,payloadHash:g.payloadHash,visualControl:control}),key),null)
 const v={requestId:control.rootRequestId,inputHash:input,goalHash:goal,taskId:null,revision:null,lane:null,ordinal:1,busy:false}
 assert.equal(bindExistingDesktopControl(v,{...control,goalHash:'6'.repeat(64)}),false);assert.equal(v.taskId,null)
 assert.equal(bindExistingDesktopControl(v,control),true)
 assert.equal(v.taskId,control.taskId);assert.equal(v.revision,1);assert.equal(v.ordinal,1);assert.equal(v.lane,null)
 assert.equal(bindExistingDesktopControl(v,{...control,revision:2}),false)
 assert.equal(bindExistingDesktopControl({...v,lane:'selected'},control),false)
 assert.equal(bindExistingDesktopControl(undefined,control),false)
 assert.equal(bindExistingDesktopControl(v,control),true)
})

test('targeted parallel continuation and steer create exactly their compatible claim type, never unknown Stop/replay',async()=>{
 const {ordinaryExecutionCandidate}=await import('./root-model-carrier.mjs')
 const payload={text:'fictional user input',parallelTasks:[{target:'p1',goal:'fictional ongoing',state:'active'},
  {target:'p2',goal:'fictional settled',state:'completed'},{target:'p3',goal:'fictional unsettled',state:'unknown'}]}
 const proposal=(kind,target)=>({kind,target,goal:'fictional exact goal'})
 const q=ordinaryExecutionCandidate(id,payload,proposal('continue_parallel','p2'))
 assert.ok(q);assert.equal(q.kind,'continue');assert.equal(q.requestId,id);assert.equal(Object.keys(q).length,4)
 assert.equal(ordinaryExecutionCandidate(id,payload,proposal('revise_parallel','p1')).kind,'revise')
 for(const p of [proposal('revise_parallel','p2'),proposal('continue_parallel','p3'),proposal('continue_parallel','p4'),
    {kind:'stop_parallel',target:'p1'},proposal('independent','p1')])assert.equal(ordinaryExecutionCandidate(id,payload,p),null)
})

test('complete legacy long replies/questions stay in text and require explicit user detail to enter speech',async()=>{
 const {spokenCandidate}=await import('./root-model-carrier.mjs')
 const long='甲'.repeat(800),short='虚构短答。',ordinary={voiceReply:true}
 for(const kind of ['reply','clarify'])assert.equal(spokenCandidate(id,ordinary,{kind,message:long}),null)
 const p={kind:'reply',message:long,spoken:short}
 const a=spokenCandidate(id,ordinary,p);assert.equal(a.text,short);assert.equal(a.kind,'reply');assert.equal(p.message,long)
 const detailed={kind:'reply',message:long,spoken:long,spokenDetailed:true}
 assert.equal(spokenCandidate(id,ordinary,detailed),null)
 assert.equal(spokenCandidate(id,{...ordinary,detailedSpeech:true},detailed).text,long)
 assert.equal(spokenCandidate(id,{...ordinary,detailedSpeech:true},detailed).kind,'detailed_reply')
 assert.equal(spokenCandidate(id,{voiceReply:false,detailedSpeech:true},detailed),null)
})

test('original active native literal and derived routing proof remain exact, never unrelated text',async()=>{
 const {currentDesktopControlLiteral}=await import('./root-model-carrier.mjs')
 const {createHash}=await import('node:crypto')
 const hash=x=>createHash('sha256').update(x).digest('hex')
 const literal='fictional actual user words',route='fictional derived routing text'
 const c={inputHash:hash(literal),goalHash:hash(route)}
 const payload=goal=>({task:{goal,state:'active'},capabilities:{visual:true}})
 assert.equal(currentDesktopControlLiteral(payload(literal),c),true)
 assert.equal(currentDesktopControlLiteral(payload(route),c),true)
 assert.equal(currentDesktopControlLiteral(payload('unrelated fictional words'),c),false)
 assert.equal(currentDesktopControlLiteral({...payload(literal),capabilities:{visual:false}},c),false)
})
