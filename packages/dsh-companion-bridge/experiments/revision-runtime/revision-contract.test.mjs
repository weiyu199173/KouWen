// Synthetic actual alpha.1 protocol shapes only; no actual app/API/GUI/audio.
import test from 'node:test'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {revisionBoundary} from '../../revision-contract.mjs'
const hash=s=>createHash('sha256').update(s).digest('hex')
const sessionId='session-'+'a'.repeat(32),taskId='b'.repeat(32)
const content=text=>[{type:'text',text}]
const msg=(ticket,text)=>({role:'user',source:{kind:'user',rpcId:ticket.requestId},content:content(text)})
const ans=text=>({role:'assistant',source:{kind:'model',provider:'deepseek-official',model:'deepseek-flash'},content:content(text)})
function fixture(){
  const owner={},session={id:sessionId},agent={session},proofs=new Map()
  let current=true,now=0,seq=-1
  const gate=revisionBoundary({owner,session,agent,sessionId,taskId,deadline:100,
    clock:()=>now,current:()=>current,finalCurrent:(proof,scope)=>proofs.has(proof)&&JSON.stringify(proofs.get(proof))===JSON.stringify(scope)})
  function final(revision,text){
    const proof={},requestId=String(revision).repeat(24),goalHash=hash(text)
    proofs.set(proof,{taskId,revision,requestId,goalHash})
    return gate.reserve(owner,proof,{revision,requestId,goalHash})
  }
  const event=(type,data)=>gate.observe(owner,session,{seq:++seq,type,data})
  const state=(running=false,queue=[],pendingInput=[])=>({active:true,running,cursor:seq,queue,pendingInput})
  const step=(t,text,turn,ctrl)=>({agent,turn,step:1,signal:ctrl.signal,messages:[msg(t,text)]})
  const request=(ctrl,messages)=>({sessionId,signal:ctrl.signal,provider:'deepseek-official',model:'deepseek-flash',
    maxTokens:1024,reasoningEffort:'off',messages})
  function prepared(t,text,turn,ctrl,history=[msg(t,text)]){
    assert.ok(gate.beginPrompt(owner,t,text))
    assert.equal(event('turn/start',{turn}),true)
    const e=step(t,text,turn,ctrl)
    assert.ok(gate.preStep(owner,t,e))
    assert.ok(gate.prepareRequest(owner,t,e))
    assert.ok(event('user/message',msg(t,text)))
    assert.ok(gate.allowWire(owner,t,request(ctrl,history)))
    assert.ok(gate.promptReceipt(owner,t,{accepted:true}))
  }
  const read=(ctrl,turn)=>({agent,session,seq:seq+1,turn,step:1,signal:ctrl.signal,running:true,queue:[],pendingInput:[]})
  return {gate,owner,session,agent,final,event,state,step,request,prepared,read,
    get seq(){return seq},expire(){now=100},revoke(){current=false}}
}
const firstText='整理虚构甲',secondText='改为整理虚构乙'
test('exact active correction keeps one official session; old visible veto, no cancellation before final; real-style cancel ack not terminal',()=>{
  const f=fixture(),g=f.gate,o=f.owner,a=f.final(1,firstText),c1=new AbortController()
  f.prepared(a,firstText,1,c1)
  assert.ok(g.retireForOnset(o))
  assert.equal(g.report().accepted,1)
  assert.equal(g.publishable(o,a),false)
  assert.equal(g.allowWire(o,a,f.request(c1,[msg(a,firstText)])),false)
  let calls=0
  const cancel=p=>{assert.deepEqual(p,{sessionId});calls++;c1.abort();return {accepted:true}}
  assert.equal(g.cancelExact(o,a,f.state(true),()=>f.read(c1,1),cancel),false)
  const b=f.final(2,secondText);assert.ok(b)
  assert.equal(g.beginPrompt(o,b,secondText),null)
  assert.equal(g.cancelExact(o,a,{...f.state(true),cursor:f.seq-1},()=>f.read(c1,1),cancel),false)
  assert.equal(g.cancelExact(o,a,f.state(true),()=>({...f.read(c1,1),seq:f.seq+2}),cancel),false)
  assert.equal(g.cancelExact(o,a,f.state(true),()=>({...f.read(c1,1),agent:{session:f.session}}),cancel),false)
  assert.equal(g.cancelExact(o,a,f.state(true,[{rpcId:'foreign'}]),()=>f.read(c1,1),cancel),false)
  assert.equal(calls,0)
  assert.ok(g.cancelExact(o,a,f.state(true),()=>f.read(c1,1),cancel))
  assert.equal(calls,1)
  assert.equal(g.cancelExact(o,a,f.state(true),()=>f.read(c1,1),cancel),false)
  assert.equal(g.beginPrompt(o,b,secondText),null)  // accepted cancel not actual turn end
  assert.ok(f.event('assistant/message',{turn:1,step:1,message:ans('旧结果片段'),interrupted:true}))
  assert.ok(f.event('turn/end',{turn:1,reason:{kind:'aborted',reason:{kind:'user'}}}))
  assert.equal(g.confirmIdle(o,a,f.state(true)),false)
  assert.equal(g.confirmIdle(o,a,{...f.state(),queue:null}),false)
  assert.ok(g.confirmIdle(o,a,f.state()))
  const command=g.beginPrompt(o,b,secondText)
  assert.deepEqual(command,{sessionId,requestId:b.requestId,mode:'queue',content:content(secondText)})
  const c2=new AbortController()
  assert.ok(f.event('turn/start',{turn:2}))
  const e=f.step(b,secondText,2,c2)
  assert.ok(g.preStep(o,b,e));assert.ok(g.prepareRequest(o,b,e))
  assert.ok(f.event('user/message',msg(b,secondText)))
  assert.ok(g.allowWire(o,b,f.request(c2,[msg(a,firstText),ans('旧结果片段'),msg(b,secondText)])))
  assert.ok(g.promptReceipt(o,b,{accepted:true}))
  assert.ok(f.event('assistant/message',{turn:2,step:1,message:ans('新结果')}))
  assert.ok(f.event('turn/end',{turn:2,reason:{kind:'completed'}}))
  assert.equal(g.publishable(o,b),false)
  assert.ok(g.confirmIdle(o,b,f.state()))
  assert.ok(g.publishable(o,b))
  assert.equal(g.publishable(o,a),false)
  assert.ok(g.retireForOnset(o))
  assert.equal(f.final(3,'第三次'),null)
  assert.deepEqual(g.report().accepted,2);assert.equal(g.report().attempts,2)
})
test('prebind/no-wire and old returned queue item; exact removal ACK still not enough',()=>{
  const f=fixture(),g=f.gate,o=f.owner,a=f.final(1,firstText)
  assert.ok(g.beginPrompt(o,a,firstText))
  assert.ok(g.retireForOnset(o))
  const b=f.final(2,secondText),c=new AbortController()
  assert.equal(g.beginPrompt(o,b,secondText),null)
  assert.ok(f.event('turn/start',{turn:1}))
  assert.equal(g.preStep(o,a,f.step(a,firstText,1,c)),false)
  assert.ok(f.event('turn/end',{turn:1,reason:{kind:'blocked'}}))
  const q={id:'exact-old-item',rpcId:a.requestId,placement:'queued',content:content(firstText)}
  assert.equal(g.takeOldRemoval(o,a,f.state(false,[{...q,rpcId:'other'}])),null)
  assert.equal(g.takeOldRemoval(o,a,f.state(false,[{...q,content:content('编辑过的内容')} ])),null)
  assert.equal(g.takeOldRemoval(o,a,f.state(false,[q,{id:'other'}])),null)
  assert.deepEqual(g.takeOldRemoval(o,a,f.state(false,[q])),{sessionId,itemId:q.id,action:{kind:'remove'}})
  assert.equal(g.takeOldRemoval(o,a,f.state(false,[q])),null)
  assert.equal(g.confirmIdle(o,a,f.state()),false)
  assert.ok(g.removalReceipt(o,a,{accepted:true}))
  assert.equal(g.confirmIdle(o,a,f.state(false,[q])),false)
  assert.ok(g.confirmIdle(o,a,f.state()))
  assert.ok(g.beginPrompt(o,b,secondText))
  assert.equal(g.report().attempts,0)
})
test('uninvoked accepted revision can retire without API; final identity/cap nonrefund',()=>{
  const f=fixture(),g=f.gate,o=f.owner,a=f.final(1,firstText)
  assert.equal(g.reserve({}, {}, {revision:2,requestId:'2'.repeat(24),goalHash:hash(secondText)}),null)
  assert.ok(g.retireForOnset(o))
  const b=f.final(2,secondText)
  assert.equal(g.beginPrompt(o,a,firstText),null)
  assert.equal(g.beginPrompt(o,b,'另一个目标'),null)
  assert.ok(g.beginPrompt(o,b,secondText))
  assert.equal(g.beginPrompt(o,b,secondText),null)
  assert.equal(g.report().accepted,2)
  assert.equal(g.report().attempts,0)
})
test('foreign official manual message/claim and unknown cancellation fail closed, no broad retry',()=>{
  for(const mode of ['foreign','unknown','async']){
    const f=fixture(),g=f.gate,o=f.owner,a=f.final(1,firstText),c=new AbortController()
    f.prepared(a,firstText,1,c);assert.ok(g.retireForOnset(o));const b=f.final(2,secondText)
    let calls=0
    if(mode==='foreign'){
      assert.equal(f.event('user/message',{role:'user',source:{kind:'user',rpcId:'f'.repeat(24)},content:content('另一用户目标')}),false)
    }else{
      const bad=p=>{calls++;if(mode==='unknown')throw Error('unknown');return Promise.resolve({accepted:true})}
      assert.equal(g.cancelExact(o,a,f.state(true),()=>f.read(c,1),bad),false)
    }
    assert.equal(g.cancelExact(o,a,f.state(true),()=>f.read(c,1),()=>{calls++;return {accepted:true}}),false)
    assert.equal(g.beginPrompt(o,b,secondText),null)
    assert.equal(calls,mode==='foreign'?0:1)
  }
})
test('same goal, new rpcId mandatory; foreign claimed rpc/extra or fabricated history denied without wire',()=>{
  for(const mode of ['rpc','history','signal']){
    const f=fixture(),g=f.gate,o=f.owner,a=f.final(1,firstText),c=new AbortController()
    assert.ok(g.retireForOnset(o));const b=f.final(2,firstText)
    assert.notEqual(a.requestId,b.requestId);assert.equal(a.goalHash,b.goalHash)
    assert.ok(g.beginPrompt(o,b,firstText));assert.ok(f.event('turn/start',{turn:1}))
    const e=f.step(b,firstText,1,c)
    if(mode==='rpc'){
      assert.equal(g.preStep(o,b,{...e,messages:[msg(a,firstText)]}),false)
    }else{
      assert.ok(g.preStep(o,b,e));assert.ok(g.prepareRequest(o,b,e));assert.ok(f.event('user/message',msg(b,firstText)))
      assert.equal(g.allowWire(o,b,mode==='signal'?f.request(new AbortController(),[msg(b,firstText)]):
        f.request(c,[msg(a,firstText),msg(b,firstText)])),false)
    }
    assert.equal(g.report().attempts,0)
    assert.equal(g.allowWire(o,b,f.request(c,[msg(b,firstText)])),false)
  }
})
test('explicit stop, deadline and owner loss cannot resurrect a late receipt',()=>{
  for(const mode of ['close','expire','revoke']){
    const f=fixture(),g=f.gate,o=f.owner,a=f.final(1,firstText),c=new AbortController()
    f.prepared(a,firstText,1,c)
    if(mode==='close')assert.ok(g.close(o));else f[mode]()
    assert.equal(f.event('assistant/message',{turn:1,step:1,message:ans('晚答案')}),false)
    assert.equal(g.publishable(o,a),false)
    assert.equal(g.retireForOnset(o),false)
    assert.equal(f.final(2,secondText),null)
  }
})
test('omitted new durable event and old replay cannot establish cancel/receipt authority',()=>{
  const f=fixture(),g=f.gate,o=f.owner,a=f.final(1,firstText),c=new AbortController()
  f.prepared(a,firstText,1,c)
  assert.equal(g.observe(o,f.session,{seq:f.seq,type:'user/message',data:msg(a,firstText)}),false)
  assert.equal(g.report().unknown,false)
  assert.equal(g.observe(o,f.session,{seq:f.seq+2,type:'turn/end',data:{turn:1,reason:{kind:'completed'}}}),false)
  assert.equal(g.report().unknown,true)
  assert.equal(g.publishable(o,a),false)
  assert.equal(g.retireForOnset(o),false)
})
