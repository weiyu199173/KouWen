import assert from 'node:assert/strict'
import test from 'node:test'
import {createIndependentRootModel,ROOT_SYSTEM} from './independent-root-model.mjs'
const payload=()=>({text:'虚构当前用户消息',history:[],task:null})
function fixture({chunks,prepareHook}={}){
  const owner={},ac=new AbortController(),input={requestId:'a'.repeat(24),payload:payload()}
  let permitted=true,current=true,route={provider:'configured',model:'actual-choice',reasoningEffort:'high'},calls=[],prepare=[]
  const defaults={currentSelection:()=>({...route})}
  const llm={async prepareCall(selection,signal){
    assert.equal(signal.aborted,false);prepare.push(selection)
    await prepareHook?.(()=>{route={...route,model:'new-choice'}})
    return {config:{...selection,maxTokens:4096},async *stream(options){
      calls.push(options)
      if(chunks){yield*chunks(()=>{current=false});return}
      yield {type:'block-start',index:0,blockType:'reasoning'}
      yield {type:'reasoning-delta',index:0,text:'not forwarded'}
      yield {type:'block-end',index:0,block:{type:'reasoning',text:'not forwarded'}}
      yield {type:'text-delta',index:1,text:'{"kind":"reply","message":"虚构回答"}'}
      yield {type:'finish',reason:{kind:'stop'}}
    }}
  }}
  const ctx={get:n=>({llm,agentDefaultModel:defaults})[n]}
  const adapter=createIndependentRootModel(ctx,{owner,verifyCurrentInput:r=>permitted&&r===input,current:r=>current&&r===input})
  assert.ok(adapter)
  return {owner,input,adapter,ac,calls,prepare,allow:v=>permitted=v,current:v=>current=v}
}
test('one selected original model call, no session, no tool, provider defaults unchanged',async()=>{
  const f=fixture()
  const r=await f.adapter.run(f.owner,f.input,f.ac.signal)
  assert.deepEqual(r,{kind:'root-model-text',status:'completed',text:'{"kind":"reply","message":"虚构回答"}'})
  assert.deepEqual(f.prepare,[{provider:'configured',model:'actual-choice',reasoningEffort:'high'}])
  const q=f.calls[0];assert.equal(q.provider,'configured');assert.equal(q.model,'actual-choice');assert.equal(q.reasoningEffort,'high');assert.equal(q.maxTokens,4096)
  assert.equal(q.sessionId,undefined);assert.equal(q.agent,undefined);assert.equal(q.system,ROOT_SYSTEM);assert.deepEqual(q.tools,[])
  assert.deepEqual(JSON.parse(q.messages[0].content[0].text),f.input.payload)
  assert.equal(await f.adapter.run(f.owner,f.input,f.ac.signal).then(x=>x.status),'not_admitted')
  assert.equal(f.calls.length,1)
})
test('no owner/authorization or extra payload fields means no provider metadata or stream',async()=>{
  const f=fixture()
  assert.equal((await f.adapter.run({},f.input,f.ac.signal)).status,'not_admitted')
  f.allow(false);assert.equal((await f.adapter.run(f.owner,f.input,f.ac.signal)).status,'not_admitted')
  f.allow(true);f.input.payload.notes=['not requested'];assert.equal((await f.adapter.run(f.owner,f.input,f.ac.signal)).status,'not_admitted')
  assert.equal(f.prepare.length,0);assert.equal(f.calls.length,0)
})
test('route change after prepare never dispatches or retries',async()=>{
  const f=fixture({prepareHook:change=>change()})
  assert.equal((await f.adapter.run(f.owner,f.input,f.ac.signal)).status,'unknown')
  assert.equal(f.calls.length,0)
  assert.equal((await f.adapter.run(f.owner,f.input,f.ac.signal)).status,'not_admitted')
  assert.equal(f.prepare.length,1)
})
test('stale input during stream, tool output, missing or non-stop terminal never reaches Host',async()=>{
  for(const chunks of [
    async function*(retire){yield {type:'text-delta',index:0,text:'old'};retire();yield {type:'finish',reason:{kind:'stop'}}},
    async function*(){yield {type:'block-start',index:0,blockType:'tool-call'};yield {type:'finish',reason:{kind:'stop'}}},
    async function*(){yield {type:'text-delta',index:0,text:'partial'}},
    async function*(){yield {type:'text-delta',index:0,text:'partial'};yield {type:'finish',reason:{kind:'max-tokens'}}}
  ]){
    const f=fixture({chunks});assert.deepEqual(await f.adapter.run(f.owner,f.input,f.ac.signal),{kind:'root-model-text',status:'unknown'})
    assert.equal((await f.adapter.run(f.owner,f.input,f.ac.signal)).status,'not_admitted');assert.equal(f.calls.length,1)
  }
})

test('close immediately aborts in-flight original preparation and never dispatches afterward',async()=>{
  let release,entered
  const atPrepare=new Promise(r=>entered=r),held=new Promise(r=>release=r)
  const f=fixture({prepareHook:async()=>{entered();await held}})
  const inFlight=f.adapter.run(f.owner,f.input,f.ac.signal)
  await atPrepare;f.adapter.close();release()
  assert.equal((await inFlight).status,'unknown');assert.equal(f.calls.length,0)
})
