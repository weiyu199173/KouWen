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
// Actual locked rc4 Activity shape: one receipt insert, then one own
// next-turn claim deletion (not another user insertion), then the actual
// matching user message in the first step. This is synthetic data, not SDK traffic.
const turn=1
const te=(seq,type,data={})=>event(seq,type,{turn,...data})
const message=()=>({id:'fixture-receipt',role:'user',source:{kind:'user'},content:[{type:'text',text:'虚构目标'}]})
const receipt=()=>event(0,'agent/inbox/spliced',{target:'next-turn',start:0,inserted:[message()]})
const claim=()=>event(2,'agent/inbox/spliced',{target:'next-turn',start:0,removedCount:1,inserted:[]})
const initial=()=>[receipt(),te(1,'turn/start'),claim(),te(3,'step/start',{step:1}),event(5,'user/message',message())]
const final=(seq,text=publicText,step=1)=>te(seq,'assistant/message',{step,interrupted:false,message:{role:'assistant',content:[{type:'text',text}]}})
const ending=(seq,kind='completed')=>te(seq,'turn/end',{reason:{kind}})
const direct=()=>({sessionId:root,finishReason:'completed',finalResponse:publicText,
  events:[...initial(),final(8),te(10,'step/end',{step:1}),ending(11)]})
const toolRun=(need='observe')=>({sessionId:root,finishReason:'completed',finalResponse:publicText,
  events:[...initial(),te(6,'assistant/message',{step:1,interrupted:false,message:{role:'assistant',content:[{type:'tool-call',id:'toolu_request_1',name:REQUEST_TOOL,arguments:JSON.stringify({need})}]}}),
    te(7,'tool/call',{step:1,callId:'toolu_request_1',name:REQUEST_TOOL,arguments:JSON.stringify({need})}),
    te(8,'tool/result',{step:1,message:{role:'tool',toolCallId:'toolu_request_1',isError:false,content:[{type:'text',text:REQUEST_ACK}]}}),
    te(9,'step/end',{step:1}),te(11,'step/start',{step:2}),final(14,publicText,2),te(15,'step/end',{step:2}),ending(16)]})
const find=(r,type)=>r.events.find(e=>e.type===type)
const last=(r,type)=>r.events.findLast(e=>e.type===type)
const resequence=r=>{r.events=r.events.map((e,i)=>({...e,seq:i}))}
const invalid=r=>assert.equal(confirmedScopeRequest(r,root,toolProof),null)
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
    const r=toolRun();find(r,'tool/call').data.arguments=raw
    assert.equal(confirmedScopeRequest(r,root,toolProof),null)
  }
  for(const patch of [{toolCallId:'wrong'},{isError:true},{content:[{type:'text',text:'pretend approval'}]}]){
    const r=toolRun();find(r,'tool/result').data.message={...find(r,'tool/result').data.message,...patch}
    assert.equal(confirmedScopeRequest(r,root,toolProof),null)
  }
  assert.equal(confirmedScopeRequest({...toolRun(),sessionId:foreign},root,toolProof),null)
  const interrupted=toolRun();last(interrupted,'assistant/message').data.interrupted=true
  assert.equal(confirmedScopeRequest(interrupted,root,toolProof),null)
  const noTerminal=toolRun();noTerminal.events.pop()
  assert.equal(confirmedScopeRequest(noTerminal,root,toolProof),null)
  assert.equal(confirmedScopeRequest({...toolRun(),finishReason:'error'},root,toolProof),null)
  for(const patch of [{denied:1},{settled:false},{executed:false},{need:'operate'}])
    assert.equal(confirmedScopeRequest(toolRun(),root,{...toolProof,...patch}),null)
})
const contradictions=[
 ['missing matched initial root receipt',r=>{r.events[0]=event(1,'session/idle')}],
 ['nonmonotonic or duplicated root sequence',r=>{r.events[1].seq=r.events[0].seq}],
 ['earlier error terminal superseded by completed',r=>{r.events.splice(-2,0,ending(14,'error'));resequence(r)}],
 ['fresh root work after real completed terminal',r=>{r.events.push(te(17,'step/start'),final(18),ending(19))}],
 ['finalResponse differs from final actual public text',r=>{r.finalResponse='different unverified reply'}],
 ['second new inbox after terminal',r=>{r.events.push(event(17,'agent/inbox/spliced',{target:'next-turn',start:0,inserted:[message()]}))}]
]
for(const [label,mutate] of contradictions)test('contradictory terminal proof rejected: '+label,()=>{
  const r=toolRun();mutate(r);assert.equal(confirmedScopeRequest(r,root,toolProof),null)
})
test('unrelated post-terminal idle metadata does not invent or invalidate real single root result',()=>{
  const r=toolRun();r.events.push(event(17,'session/idle'))
  assert.deepEqual(confirmedScopeRequest(r,root,toolProof),{need:'observe'})
})

test('real next-turn empty claim is allowed, missing/same-shaped extra/foreign claim cannot stand in for it',()=>{
  invalid(({...toolRun(),events:toolRun().events.filter(e=>e.seq!==2)}))
  for(const patch of [{target:'now'},{start:1},{removedCount:0},{removedCount:2},{inserted:[message()]},{outcome:'discarded'}]){
    const r=toolRun();r.events[2].data={...r.events[2].data,...patch};invalid(r)
  }
  const r=toolRun();r.events.push({...claim(),seq:17});invalid(r)
})
test('inserted user receipt must be exact and match unique actual first-step user/message',()=>{
  for(const patch of [{source:{kind:'system'}},{role:'assistant'},{id:'other-receipt'},{content:[{type:'text',text:'other goal'}]},{content:[{type:'image'}]}]){
    const r=toolRun();find(r,'user/message').data={...find(r,'user/message').data,...patch};invalid(r)
  }
  for(const patch of [{target:'now'},{start:1},{removedCount:0},{outcome:'canceled'},{inserted:[message(),message()]},{inserted:[{...message(),source:{kind:'tool'}}]}]){
    const r=toolRun();r.events[0].data={...r.events[0].data,...patch};invalid(r)
  }
  const missing=toolRun();missing.events=missing.events.filter(e=>e.type!=='user/message');invalid(missing)
  const duplicate=toolRun();duplicate.events.splice(5,0,event(5,'user/message',message()));resequence(duplicate);invalid(duplicate)
})
test('first receipt, claim, actual user and step are ordered and root event turns cannot conflict',()=>{
  for(const type of ['turn/start','step/start','step/end','assistant/message','tool/call','tool/result','turn/end']){
    const r=toolRun();find(r,type).data.turn=turn+1;invalid(r)
  }
  const earlyUser=toolRun();[earlyUser.events[3],earlyUser.events[4]]=[earlyUser.events[4],earlyUser.events[3]];resequence(earlyUser);invalid(earlyUser)
  const earlyClaim=toolRun();[earlyClaim.events[1],earlyClaim.events[2]]=[earlyClaim.events[2],earlyClaim.events[1]];resequence(earlyClaim);invalid(earlyClaim)
  const noLastEnd=toolRun();noLastEnd.events=noLastEnd.events.filter(e=>e.seq!==15);invalid(noLastEnd)
  const outside=toolRun();last(outside,'step/end').seq=17;outside.events.sort((a,b)=>a.seq-b.seq);invalid(outside)
})
