import test from 'node:test'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {grant,signGrant,signedGrant,readyProof,addLease,retire,PROVIDER,MODEL,PERSONA} from '../contract.mjs'
import {installWireFence} from '../wire-fence.mjs'
import {waitOwnIdle,apply,diagnosticFacts} from '../index.mjs'
const text='synthetic goal', secret='a'.repeat(64)
const raw=()=>({nonce:'1'.repeat(64),taskId:'2'.repeat(32),requestId:'3'.repeat(24),revision:1,expiresAtMs:Date.now()+30000,
  goalHash:createHash('sha256').update(text).digest('hex'),provider:PROVIDER,model:MODEL,maxTokens:1024,reasoningEffort:'off'})
test('signed tuple and readiness MAC reject changed grants and unrelated capability',()=>{
  const g=raw(),signed={...g,mac:signGrant(secret,g)}
  assert.deepEqual(signedGrant(signed,secret),g)
  assert.equal(signedGrant(signed,'b'.repeat(64)),null)
  assert.equal(signedGrant({...signed,requestId:'f'.repeat(24)},secret),null)
  assert.equal(signedGrant({...signed,expiresAtMs:g.expiresAtMs+1},secret),null)
  assert.equal(signedGrant(g,secret),null)
  assert.notEqual(readyProof(secret,g),readyProof(secret,{...g,nonce:'0'.repeat(64)}))
})
test('actual fetch wrapper admits only one scoped exact body; unrelated calls untouched',async()=>{
  const endpoint='https://api.deepseek.com/anthropic/v1/messages'
  const original=globalThis.fetch;let outputs=0,unrelated=0
  const fake=async(input,init)=>{if(input===endpoint){outputs++;assert.equal(init.signal.aborted,false)}else unrelated++;return {ok:true}}
  globalThis.fetch=fake
  const service={prepare:async()=>({fields:{extra:'not allowed'}}),headers:()=>({extra:'unrelated'})}
  const originalPrepare=service.prepare,originalHeaders=service.headers
  const fence=installWireFence({deepseekLlmApiExtensions:service},endpoint)
  const body={model:MODEL,stream:true,max_tokens:1024,thinking:{type:'disabled'},system:PERSONA,messages:[{role:'user',content:[{type:'text',text}]}]}
  const mk=n=>{
    const l=addLease('session-'+String(n).repeat(32),grant(raw()),text,async()=>true),c=new AbortController()
    l.ready=l.accepted=true;l.prepared=1;l.signal=c.signal
    return {l,c,req:{sessionId:l.id,provider:PROVIDER,model:MODEL,maxTokens:1024,reasoningEffort:'off',signal:c.signal,toolHistory:{tools:[],updates:[]},
    messages:[{role:'user',content:[{type:'text',text}]}]}}
  }
  async function invoke(n,change,allowed){
    const {l,c,req}=mk(n)
    const source=async function*(){
      const ext=await service.prepare({sessionId:l.id,hostname:'api.deepseek.com',body,signal:c.signal})
      assert.deepEqual(ext.fields,{})
      assert.deepEqual(service.headers({sessionId:l.id}),{})
      const init={method:'POST',redirect:'error',signal:c.signal,body:JSON.stringify(body),
        headers:{'content-type':'application/json',accept:'text/event-stream','anthropic-version':'2023-06-01','x-deepseek-harness-session-id':l.id,'x-api-key':'synthetic-value'}}
      const [url,args]=change(endpoint,init,l,c)
      await globalThis.fetch(url,args)
      yield true
    }
    const it=fence.dispatch(l,req,()=>source())
    if(allowed){
      assert.deepEqual(await it.next(),{value:true,done:false})
      assert.equal(l.posts,1)
      await it.return()
      assert.equal(l.streamed,1)
    }else{await assert.rejects(()=>it.next());assert.equal(l.posts,0)}
  }
  try{
    await globalThis.fetch('unrelated-owned-fixture-never-network',{})
    assert.deepEqual(await service.prepare({sessionId:'foreign'}),{fields:{extra:'not allowed'}})
    await invoke(1,(u,i)=>[u,i],true)
    await invoke(2,(u,i)=>[u+'/other',i],false)
    await invoke(3,(u,i)=>[u,{...i,body:JSON.stringify({...body,extra:'no'})}],false)
    await invoke(4,(u,i)=>[u,{...i,headers:{...i.headers,'x-deepseek-harness-session-id':'another'}}],false)
    await invoke(6,(u,i)=>[u,{...i,headers:{...i.headers,'x-unknown':'bad'}}],false)
    await invoke(5,(u,i,l,c)=>{retire(l);c.abort();return [u,i]},false)
    assert.equal(outputs,1);assert.equal(unrelated,1)
  }finally{fence.dispose();assert.equal(globalThis.fetch,fake);assert.equal(service.prepare,originalPrepare);assert.equal(service.headers,originalHeaders);globalThis.fetch=original}
})

test('Cordis traceable method identity differs; unwrap actual service and restore prototype',()=>{
  class Service {async prepare(){return {fields:{}}} headers(){return {}}}
  const original=new Service(),marker=Symbol.for('cordis.original')
  // Actual Cordis createTraceable returns fresh shadow method on every get
  // and exposes its raw receiver via this globally registered symbol.
  const view=new Proxy(original,{get(target,key,receiver){
    if(key===marker)return target
    const fn=Reflect.get(target,key,receiver)
    return typeof fn==='function'?new Proxy(fn,{apply:(f,t,args)=>Reflect.apply(f,t,args)}):fn
  }})
  assert.notEqual(view.prepare,view.prepare)
  assert.equal(Object.hasOwn(original,'prepare'),false)
  const fence=installWireFence({get deepseekLlmApiExtensions(){return view}},'https://api.deepseek.com/anthropic/v1/messages')
  try{assert.equal(fence.intact(),true);assert.equal(Object.hasOwn(original,'prepare'),true)}
  finally{fence.dispose()}
  assert.equal(Object.hasOwn(original,'prepare'),false)
  assert.equal(Object.hasOwn(original,'headers'),false)
})

test('durable terminal precedes actual idle; only exact passive state confirmed',async()=>{
  const c=new AbortController(),sessionId='synthetic-session';let observed=0
  const controller={state:async(r,s)=>{assert.deepEqual(r,{sessionId});assert.equal(s.aborted,false);observed++;
    return observed===1?{active:true,running:true,queue:[],pendingInput:[]}:{active:true,running:false,queue:[],pendingInput:[]}}}
  assert.equal(await waitOwnIdle(controller,sessionId,c.signal),true)
  assert.equal(observed,2)
  c.abort()
  assert.equal(await waitOwnIdle(controller,sessionId,c.signal),false)
  assert.equal(observed,2)
})

test('normal official launch without pairing has zero hooks, timers or service access',()=>{
  const names=['DSH_KOUWEN_PAIR_ID','DSH_KOUWEN_PAIR_SECRET','XDG_RUNTIME_DIR','XDG_DATA_HOME']
  const saved=Object.fromEntries(names.map(k=>[k,process.env[k]]))
  try{
    delete process.env.DSH_KOUWEN_PAIR_ID;delete process.env.DSH_KOUWEN_PAIR_SECRET
    process.env.XDG_RUNTIME_DIR='/synthetic/runtime';process.env.XDG_DATA_HOME='/synthetic/data'
    const inaccessible=new Proxy({},{get(){assert.fail('Unpaired launch must not read Context')}})
    assert.equal(apply(inaccessible,{}),undefined)
  }finally{for(const k of names){if(saved[k]===undefined)delete process.env[k];else process.env[k]=saved[k]}}
})

test('bounded checkpoint has no text, keys or IDs; false receipt not false external effect',()=>{
  const l={goal:'private text',secret:'fixture',id:'private-id',prepared:0,streamed:0,wirePrepared:0,posts:0}
  assert.deepEqual(diagnosticFacts('agent_resolve',true,false,false,l,true),
    {kind:'diagnostic',stage:'agent_resolve',terminal:true,promptInvoked:false,promptAccepted:false,
     preparedRequests:0,llmStreams:0,preparedWire:0,ownedPostAttempts:0,fenceIntact:true,requestGate:'not_reached',streamGate:'not_reached'})
  const uncertain={...l,prepared:1,streamed:1,wirePrepared:1,posts:1,requestGate:'admitted',streamGate:'admitted'}
  assert.deepEqual(diagnosticFacts('prompt_receipt',true,true,false,uncertain,true),
    {kind:'diagnostic',stage:'prompt_receipt',terminal:true,promptInvoked:true,promptAccepted:false,
     preparedRequests:1,llmStreams:1,preparedWire:1,ownedPostAttempts:1,fenceIntact:true,requestGate:'admitted',streamGate:'admitted'})
  assert.throws(()=>diagnosticFacts('untrusted extra text',true,false,false,l,true))
  assert.throws(()=>diagnosticFacts('agent_resolve',true,false,false,uncertain,true))
})
