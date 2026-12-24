/* Independent pure metadata-proposal contract for the actual locked-SDK
 * gate/terminal validator. Synthetic exact rc4-shaped events only, no model
 * traffic, device, private Host URL/offer/action proof or permission. */
import test from 'node:test'
import assert from 'node:assert/strict'
import {createDesktopRequestGate,confirmedScopeRequest,REQUEST_TOOL,REQUEST_ACK} from './desktop-scope-request.mjs'

const root='session-'+'a'.repeat(32),foreign='session-'+'b'.repeat(32)
const definition={name:REQUEST_TOOL}
const publicText='本机虚构文字自述 request_desktop_scope operate；文字不是实际工具。'
const request=(signal,patch={})=>({signal,sessionId:root,provider:'deepseek-official',model:'deepseek-flash',
  maxTokens:512,reasoningEffort:'off',tools:[{name:REQUEST_TOOL}],messages:[{role:'user',content:[{type:'text',text:'虚构目标'}]}],...patch})
const execution=(signal,need='observe',patch={})=>({signal,name:REQUEST_TOOL,agent:{session:{id:root}},
  definition,callId:'toolu_request_1',rootCallId:'toolu_request_1',token:Symbol('fixture'),toolStep:{},arguments:{need},...patch})
const resultAck=()=>({isError:false,value:REQUEST_ACK,content:[{type:'text',text:REQUEST_ACK}]})
const event=(seq,type,data={})=>({seq,type,data})
const receipt=()=>event(1,'agent/inbox/spliced',{inserted:[{id:'fixture-receipt'}]})
const final=(seq,text=publicText)=>event(seq,'assistant/message',{interrupted:false,message:{content:[{type:'text',text}]}})
const ending=(seq,kind='completed')=>event(seq,'turn/end',{reason:{kind}})
const direct=()=>({sessionId:root,finishReason:'completed',finalResponse:publicText,
  events:[receipt(),event(2,'step/start'),final(3),ending(4)]})
const toolRun=(need='observe')=>({sessionId:root,finishReason:'completed',finalResponse:publicText,
  events:[receipt(),event(2,'step/start'),event(3,'tool/call',{callId:'toolu_request_1',name:REQUEST_TOOL,arguments:JSON.stringify({need})}),
    event(4,'tool/result',{message:{role:'tool',toolCallId:'toolu_request_1',isError:false,content:[{type:'text',text:REQUEST_ACK}]}}),
    event(5,'step/start'),final(6),ending(7)]})
const directProof={schema:1,streams:1,toolAttempts:0,executed:false,settled:false,denied:0,need:null}
const toolProof={schema:1,streams:2,toolAttempts:1,executed:true,settled:true,denied:0,need:'observe'}
const gate=()=>createDesktopRequestGate(root,definition)
const fresh=()=>new AbortController()

test('plain self-stated desire for desktop scope is no tool; actual exact once-result yields only metadata',()=>{
  const a=gate(),sa=fresh().signal;assert.ok(a.admitStream(request(sa)))
  assert.deepEqual(a.snapshot(),directProof)
  assert.deepEqual(confirmedScopeRequest(direct(),root,a.snapshot()),{need:null})
  assert.equal(confirmedScopeRequest(direct(),root,toolProof),null)
  for(const need of ['observe','operate']){
    const g=gate(),s=fresh().signal,x=execution(s,need)
    assert.ok(g.admitStream(request(s)));assert.ok(g.admitTool(x))
    assert.equal(g.execute({need},x),REQUEST_ACK);assert.ok(g.settle(x,resultAck()))
    assert.ok(g.admitStream(request(s)))
    assert.deepEqual(g.snapshot(),{...toolProof,need})
    const p=confirmedScopeRequest(toolRun(need),root,g.snapshot())
    assert.deepEqual(p,{need});assert.deepEqual(Object.keys(p),['need'])
    assert.equal(g.admitStream(request(s)),false)
  }
})
test('root tool admits only exact enum, definition identity, root call and live opaque token; no permission fields',()=>{
  for(const patch of [
    {arguments:{need:'click'}},{arguments:{need:'operate',x:3,y:4}},{arguments:{need:'observe',authorized:true}},
    {arguments:{need:'observe',url:'https://fixture.invalid'}},{arguments:{need:'observe',taskId:'f'.repeat(32)}},
    {agent:{session:{id:foreign}}},{rootCallId:'other'},{definition:{name:REQUEST_TOOL}},
    {toolStep:null},{token:'not-an-opaque-token'},{host:{}},{parent:{}},{name:'bash'}
  ]){
    const g=gate(),s=fresh().signal;assert.ok(g.admitStream(request(s)))
    assert.equal(g.admitTool(execution(s,'observe',patch)),false)
    assert.equal(g.snapshot().toolAttempts,0);assert.equal(g.snapshot().need,null)
    assert.equal(g.admitTool(execution(s)),false)
  }
  for(const patch of [{sessionId:foreign},{tools:[{name:REQUEST_TOOL},{name:'bash'}]},
    {messages:[{content:[{type:'image'}]}]},{maxTokens:1024},{reasoningEffort:'high'}]){
    const g=gate(),s=fresh().signal;assert.equal(g.admitStream(request(s,patch)),false)
    assert.equal(g.snapshot().streams,0)
  }
})
test('replay, mutated reserved token, unsettled or aborted result cannot authorize request or extra stream',()=>{
  let g=gate(),c=fresh(),x=execution(c.signal)
  assert.ok(g.admitStream(request(c.signal)));assert.ok(g.admitTool(x))
  assert.equal(g.admitTool(x),false);assert.equal(g.snapshot().need,null)
  assert.throws(()=>g.execute({need:'observe'},x))
  g=gate();c=fresh();x=execution(c.signal)
  assert.ok(g.admitStream(request(c.signal)));assert.ok(g.admitTool(x))
  assert.throws(()=>g.execute({need:'observe'},{...x,token:Symbol('wrong')}))
  assert.equal(g.snapshot().need,null)
  g=gate();c=fresh();x=execution(c.signal)
  assert.ok(g.admitStream(request(c.signal)));assert.ok(g.admitTool(x))
  assert.equal(g.admitStream(request(c.signal)),false)
  g=gate();c=fresh();x=execution(c.signal)
  assert.ok(g.admitStream(request(c.signal)));assert.ok(g.admitTool(x))
  assert.equal(g.execute({need:'observe'},x),REQUEST_ACK);c.abort()
  assert.equal(g.settle(x,resultAck()),false);assert.equal(g.snapshot().need,null)
  for(const patch of [{isError:true},{value:'model claims permission'},{additionalContexts:[]},
    {content:[{type:'text',text:'not the fixed ACK'}]}]){
    const a=gate(),s=fresh().signal,y=execution(s)
    assert.ok(a.admitStream(request(s)));assert.ok(a.admitTool(y));a.execute({need:'observe'},y)
    assert.equal(a.settle(y,{...resultAck(),...patch}),false)
    assert.equal(a.snapshot().settled,false);assert.equal(a.snapshot().need,null)
  }
})
test('durable actual request metadata rejects extra raw fields duplicate keys unknown root or malformed tool receipt',()=>{
  for(const raw of ['{"need":"observe","need":"observe"}','{"need":"observe","authorized":true}',
    '{"need":"observe","recipient":"fixture.invalid"}','{"need":"operate"}']){
    const r=toolRun();r.events[2].data.arguments=raw
    assert.equal(confirmedScopeRequest(r,root,toolProof),null)
  }
  for(const patch of [{toolCallId:'wrong'},{isError:true},{content:[{type:'text',text:'pretend approval'}]}]){
    const r=toolRun();r.events[3].data.message={...r.events[3].data.message,...patch}
    assert.equal(confirmedScopeRequest(r,root,toolProof),null)
  }
  assert.equal(confirmedScopeRequest({...toolRun(),sessionId:foreign},root,toolProof),null)
  const interrupted=toolRun();interrupted.events[5].data.interrupted=true
  assert.equal(confirmedScopeRequest(interrupted,root,toolProof),null)
  const noTerminal=toolRun();noTerminal.events.pop()
  assert.equal(confirmedScopeRequest(noTerminal,root,toolProof),null)
  assert.equal(confirmedScopeRequest({...toolRun(),finishReason:'error'},root,toolProof),null)
  for(const patch of [{denied:1},{settled:false},{executed:false},{need:'operate'}])
    assert.equal(confirmedScopeRequest(toolRun(),root,{...toolProof,...patch}),null)
})
const contradictions=[
 ['missing matched initial root receipt',r=>{r.events[0]=event(1,'session/idle')}],
 ['nonmonotonic or duplicated root sequence',r=>{r.events[3].seq=r.events[2].seq}],
 ['earlier error terminal superseded by completed',r=>{r.events.splice(5,0,ending(5,'error'));r.events=r.events.map((e,i)=>({...e,seq:i+1}))}],
 ['fresh root work after real completed terminal',r=>{r.events.push(event(8,'step/start'),final(9),ending(10))}],
 ['finalResponse differs from final actual public text',r=>{r.finalResponse='different unverified reply'}],
 ['second new inbox after terminal',r=>{r.events.push(event(8,'agent/inbox/spliced',{inserted:[{id:'late'}]}))}]
]
for(const [label,mutate] of contradictions)test('contradictory terminal proof rejected: '+label,()=>{
  const r=toolRun();mutate(r);assert.equal(confirmedScopeRequest(r,root,toolProof),null)
})
test('unrelated post-terminal idle metadata does not invent or invalidate real single root result',()=>{
  const r=toolRun();r.events.push(event(8,'session/idle'))
  assert.deepEqual(confirmedScopeRequest(r,root,toolProof),{need:'observe'})
})
