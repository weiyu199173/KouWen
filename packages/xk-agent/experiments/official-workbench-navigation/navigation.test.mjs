// Actual JS adapter/official API shape contract. The transport and Client
// services below are deliberately in-memory substitutes, NOT actual DSH peers,
// loaded official UI/bundles, native user gestures, or a production grant.
import test from 'node:test'
import assert from 'node:assert/strict'
import {installNavigationHost,NAV_CHANNEL,NAV_TTL_MS} from './host.mjs'
import {createNavigationClient} from './client.mjs'

function fixture(){
  const owner={},runtime={},source=new AbortController(),peer={signal:source.signal},
    other={signal:new AbortController().signal}
  let state=null,time=100,handler=null,dispose=0,generation={id:1},calls=[],opens=[]
  let listeners=new Set(),allowed=true,known=true,archived=false,hold=null
  const host=installNavigationHost({
    connection:{rpc:{handle(channel,h){assert.equal(channel,NAV_CHANNEL);handler=h;return async()=>{dispose++}}}},
    effect(){}
  },{owner,runtime,peer,readCurrent:()=>state,now:()=>time})
  function fact(id='real-fixture-returned-id',rev=1){
    state=Object.freeze({runtime,peer,task:{},revision:rev,turn:{},selection:1,
      returnedSessionId:id,gesture:{}})
    return state
  }
  const signal=new AbortController().signal
  const rpc=async(endpoint,payload,admitted=peer,s=signal)=>handler(endpoint,payload,s,admitted)
  const ctx={
    connection:{
      generation:{getSnapshot:()=>generation,subscribe(fn){listeners.add(fn);return()=>listeners.delete(fn)}},
      rpc:{async call(channel,endpoint,payload,signal){
        assert.equal(channel,NAV_CHANNEL);calls.push({endpoint,payload})
        const value=await rpc(endpoint,payload,peer,signal)
        if(hold?.endpoint===endpoint)await hold.wait()
        return value
      }}
    },
    sessions:{list:{getSnapshot:()=>({byId:known?{'real-fixture-returned-id':{id:'real-fixture-returned-id'}}:{}})}},
    workspaces:{list:{getSnapshot:()=>({archivedSessionIds:archived?['real-fixture-returned-id']:[]})}},
    remoteAccess:{source(kind,id,action){
      assert.deepEqual([kind,id,action],['session','real-fixture-returned-id','session/follow'])
      return {getSnapshot:()=>allowed}
    }},
    uiWorkspace:{openSession(id){opens.push(id)}},
    effect(){}
  }
  const client=createNavigationClient(ctx)
  function gate(endpoint){
    let enter,release
    const entered=new Promise(r=>{enter=r}),out=new Promise(r=>{release=r})
    hold={endpoint,wait:async()=>{enter();await out}}
    return {entered,release}
  }
  return {owner,runtime,source,peer,other,host,client,ctx,fact,rpc,signal,calls,opens,gate,
    expire:()=>{time+=NAV_TTL_MS},replaceState:v=>{state=v},disposals:()=>dispose,
    changeGeneration:v=>{generation=v;for(const fn of listeners)fn()},
    allowed:v=>{allowed=v},known:v=>{known=v},archived:v=>{archived=v}}
}
const denied=r=>assert.equal(r.ok,false)
test('actual client adapter only opens current known returned ID; no default, no task capability or repeated open',async()=>{
  const f=fixture()
  assert.equal(await f.client.navigateOnce(f.signal),false)
  assert.deepEqual(f.opens,[])
  assert.equal(f.host.offer(f.owner,f.fact()),true)
  assert.equal(await f.client.navigateOnce(f.signal),true)
  assert.deepEqual(f.opens,['real-fixture-returned-id'])
  assert.deepEqual(f.calls.map(c=>c.endpoint),['take','take','claim'])
  assert.deepEqual(f.calls[2].payload,{ticket:f.calls[2].payload.ticket})
  assert.equal(Object.hasOwn(f.calls[2].payload,'sessionId'),false)
  assert.equal(await f.client.navigateOnce(f.signal),false)
  assert.equal(f.opens.length,1)
  await f.host.close()
})
test('only trusted owner offer and exact admitted Peer; client cannot supply sessionId or invoke another endpoint',async()=>{
  const f=fixture(),fact=f.fact()
  assert.equal(f.host.offer({},fact),false)
  assert.equal(f.host.offer(f.owner,{...fact}),false)
  assert.equal(f.host.offer(f.owner,fact),true)
  denied(await f.rpc('take',{},f.other))
  denied(await f.rpc('take',{sessionId:'evil'}))
  denied(await f.rpc('prompt',{}))
  const taken=await f.rpc('take',{})
  assert.deepEqual(Object.keys(taken.value),['ticket'])
  denied(await f.rpc('claim',{ticket:taken.value.ticket},f.other))
  denied(await f.rpc('claim',{ticket:taken.value.ticket,sessionId:'evil'}))
  assert.deepEqual(await f.rpc('claim',{ticket:taken.value.ticket}),{ok:true,value:{sessionId:'real-fixture-returned-id'}})
  denied(await f.rpc('claim',{ticket:taken.value.ticket}))
  assert.equal(f.host.offer(f.owner,fact),false)
  await f.host.close()
})
test('old ticket cannot select corrected or replaced task; current offer cannot revive prior gesture',async()=>{
  const f=fixture(),original=f.fact()
  assert.equal(f.host.offer(f.owner,original),true)
  const old=(await f.rpc('take',{})).value.ticket
  const updated=f.fact('real-fixture-returned-id',2)
  denied(await f.rpc('claim',{ticket:old}))
  assert.equal(f.host.offer(f.owner,updated),true)
  const next=(await f.rpc('take',{})).value.ticket
  denied(await f.rpc('claim',{ticket:old}))
  assert.equal(f.host.withdraw(f.owner),true)
  denied(await f.rpc('claim',{ticket:next}))
  f.replaceState(original)
  assert.equal(f.host.offer(f.owner,original),false)
  await f.host.close()
})
test('short deadline, stale current or exact Peer disconnection permanently refuses pending receipt',async()=>{
  const f=fixture()
  assert.equal(f.host.offer(f.owner,f.fact()),true)
  const expired=(await f.rpc('take',{})).value.ticket
  f.expire();denied(await f.rpc('claim',{ticket:expired}))
  assert.equal(f.host.offer(f.owner,f.fact()),true)
  denied(await f.rpc('take',{},f.other))
  const disconnected=(await f.rpc('take',{})).value.ticket
  f.source.abort()
  denied(await f.rpc('claim',{ticket:disconnected}))
  assert.equal(f.host.offer(f.owner,f.fact()),false)
  await f.host.close();assert.equal(f.disposals(),1)
})
test('late claim across official client connection generation loss does not open or retransmit',async()=>{
  const f=fixture()
  assert.equal(f.host.offer(f.owner,f.fact()),true)
  const gate=f.gate('claim'),attempt=f.client.navigateOnce(f.signal)
  await gate.entered
  f.changeGeneration(undefined);f.changeGeneration({id:2})
  gate.release()
  assert.equal(await attempt,false)
  assert.deepEqual(f.opens,[])
  assert.equal(f.calls.length,2)
  assert.equal(await f.client.navigateOnce(f.signal),false)
  await f.host.close()
})
test('unknown, archived or access-denied Session never reaches official UI; disposal cancels in-flight',async()=>{
  for(const setup of [f=>f.known(false),f=>f.archived(true),f=>f.allowed(false)]){
    const f=fixture()
    assert.equal(f.host.offer(f.owner,f.fact()),true)
    setup(f);assert.equal(await f.client.navigateOnce(f.signal),false)
    assert.deepEqual(f.opens,[]);await f.host.close()
  }
  const f=fixture()
  assert.equal(f.host.offer(f.owner,f.fact()),true)
  const gate=f.gate('take'),attempt=f.client.navigateOnce(f.signal)
  await gate.entered;f.client.close();gate.release()
  assert.equal(await attempt,false);assert.deepEqual(f.opens,[])
  assert.equal(f.calls.length,1);await f.host.close()
})
