import assert from 'node:assert/strict'
import {test} from 'node:test'
import {officialDesktopPeerCheck,createNavigationHost,createNavigationClient,NAV_CHANNEL} from '../navigation.mjs'
const sid='session-'+'a'.repeat(32)
const owner=Object.freeze({})
const gesture=Object.freeze({})
const fact=Object.freeze({taskId:'1'.repeat(32),revision:1,requestId:'2'.repeat(24),sessionId:sid,gesture})
const sig=()=>new AbortController().signal

// Exact shapes read from official alpha tag (not the real package runtime).
function fixture(){
  const apply=()=>{}
  const fiber={uid:1}
  const runtime={callback:apply,fibers:[fiber]}
  fiber.runtime=runtime
  const peer={principal:{kind:'owner'},signal:sig(),ctx:{fiber:{uid:2,parent:{fiber}}}}
  const browserPeer={...peer,signal:sig()}
  let scoped=peer
  const ctx={registry:{get:fn=>fn===apply?runtime:undefined},connection:{browserPeer}}
  const verify=officialDesktopPeerCheck(ctx,apply,()=>scoped)
  return {ctx,runtime,fiber,peer,browserPeer,verify,wrongScope(){scoped={}}}
}
test('exact official authentication fiber and scope, not generic owner',()=>{
  const f=fixture(),other={...f.peer,ctx:{fiber:{uid:3,parent:{fiber:{uid:4}}}}}
  assert.equal(f.verify(f.browserPeer),false)
  assert.equal(f.verify(other),false)
  assert.equal(f.verify(f.peer),true)
  f.peer.signal=sig();assert.equal(f.verify(f.peer),false)
  const g=fixture();g.fiber.uid=null;assert.equal(g.verify(g.peer),false)
  const h=fixture();h.runtime.fibers.push({});assert.equal(h.verify(h.peer),false)
  const i=fixture();i.wrongScope();assert.equal(i.verify(i.peer),false)
})
test('one click only: exact authenticated peer and receipt, no arbitrary target/replay',async()=>{
  const f=fixture()
  let current=fact
  const h=createNavigationHost({owner,readCurrent:()=>current,verifyDesktopPeer:f.verify,now:()=>10})
  assert.equal((await h.claim('claim',{},sig(),f.peer)).ok,false)
  assert.equal(h.offer({},fact),false)
  assert.equal(h.offer(owner,fact),true)
  assert.equal((await h.claim('claim',{sessionId:'session-'+'b'.repeat(32)},sig(),f.peer)).ok,false)
  assert.equal((await h.claim('claim',{},sig(),f.browserPeer)).ok,false)
  assert.deepEqual(await h.claim('claim',{},sig(),f.peer),{ok:true,value:{sessionId:sid}})
  assert.equal((await h.claim('claim',{},sig(),f.peer)).ok,false)
  assert.equal(h.offer(owner,fact),false)
  h.close()
})
test('expiry, old fact, withdrawal, invalid generation all refuse',async()=>{
  const f=fixture();let t=10,current=fact
  const h=createNavigationHost({owner,readCurrent:()=>current,verifyDesktopPeer:f.verify,now:()=>t})
  assert(h.offer(owner,fact))
  current={...fact}
  assert.equal((await h.claim('claim',{},sig(),f.peer)).ok,false)
  current=Object.freeze({...fact,gesture:Object.freeze({})})
  assert(h.offer(owner,current));t+=5000
  assert.equal((await h.claim('claim',{},sig(),f.peer)).ok,false)
  current=Object.freeze({...fact,gesture:Object.freeze({})})
  assert(h.offer(owner,current));assert(h.withdraw(owner));assert.equal((await h.claim('claim',{},sig(),f.peer)).ok,false)
})
function clientFixture(call){
  let id=1,archived=[],access=true,rows={[sid]:{id:sid}},listeners=new Set(),opened=[]
  const ctx={connection:{generation:{getSnapshot:()=>({id}),subscribe:f=>{listeners.add(f);return()=>listeners.delete(f)}},
    rpc:{call}},sessions:{list:{getSnapshot:()=>({byId:rows})}},
    workspaces:{list:{getSnapshot:()=>({archivedSessionIds:archived})}},
    remoteAccess:{source:(kind,target,verb)=>{assert.deepEqual([kind,target,verb],['session',sid,'session/follow']);return{getSnapshot:()=>access}}},
    uiWorkspace:{openSession:id=>opened.push(id)}}
  return {ctx,opened,archive(){archived=[sid]},withdraw(){access=false},replace(){id++;for(const f of listeners)f()},
    absent(){rows={}},listeners}
}
test('client uses only original openSession, zero automatic action and no arbitrary target',async()=>{
  const f=fixture();const h=createNavigationHost({owner,readCurrent:()=>fact,verifyDesktopPeer:f.verify})
  const b=clientFixture((channel,endpoint,payload,signal)=>{assert.equal(channel,NAV_CHANNEL);return h.claim(endpoint,payload,signal,f.peer)})
  const c=createNavigationClient(b.ctx)
  assert.deepEqual(b.opened,[])
  assert(h.offer(owner,fact))
  assert(await c.navigateOnce(sig()));assert.deepEqual(b.opened,[sid])
  assert.equal(await c.navigateOnce(sig()),false)
  assert.deepEqual(b.opened,[sid]);assert.equal(b.listeners.size,0)
})
test('client denies absent/archived/unreadable selection, old response and close',async()=>{
  const response={ok:true,value:{sessionId:sid}}
  for(const op of ['archive','withdraw','absent']){
    const b=clientFixture(async()=>response);b[op]()
    assert.equal(await createNavigationClient(b.ctx).navigateOnce(sig()),false);assert.deepEqual(b.opened,[])
  }
  for(const op of ['replace','close']){
    let finish
    const b=clientFixture(()=>new Promise(resolve=>finish=resolve)), c=createNavigationClient(b.ctx)
    const result=c.navigateOnce(sig())
    op==='close'?c.close():b.replace();finish(response)
    assert.equal(await result,false);assert.deepEqual(b.opened,[]);assert.equal(b.listeners.size,0)
  }
})
