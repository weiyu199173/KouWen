// Dormant official Connection adapter. No web route is installed by default.
// The sole caller must own the actual runtime, its dedicated workbench Peer,
// and the native selected-task/returned SessionId fact. Wire clients cannot
// register a peer, offer a navigation, create a task or supply a SessionId.
import {randomUUID} from 'node:crypto'
import {performance} from 'node:perf_hooks'
export const NAV_CHANNEL='/kw-workbench-navigation'
export const NAV_TTL_MS=5000
export const navSessionId=value=>typeof value==='string'&&/^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$/.test(value)
const opaque=v=>v!==null&&typeof v==='object'
const exact=(value,keys)=>opaque(value)&&!Array.isArray(value)&&Object.keys(value).length===keys.length&&keys.every(k=>Object.hasOwn(value,k))
const denied=()=>({ok:false,error:{code:'navigation/unavailable',message:'Navigation unavailable',details:{}}})
const success=value=>({ok:true,value})

export function installNavigationHost(ctx,{owner,runtime,peer,readCurrent,now=()=>performance.now()}){
  if(!opaque(owner)||!opaque(runtime)||!opaque(peer)||!peer.signal||
      peer.signal.aborted!==false||typeof readCurrent!=='function')throw Error('Owned workbench required')
  const peerSignal=peer.signal
  let closed=false,pending=null,disposeRoute,closeResult
  const usedFacts=new WeakSet()
  function stillCurrent(item){
    if(closed||peer.signal!==peerSignal||peerSignal.aborted!==false)return false
    try{
      const current=readCurrent(),time=now()
      return Number.isFinite(time)&&time>=item.openAt&&time<item.expiresAt&&current===item.fact&&
        current.runtime===runtime&&current.peer===peer&&current.task===item.task&&
        current.revision===item.revision&&current.turn===item.turn&&
        current.selection===item.selection&&current.returnedSessionId===item.sessionId&&
        current.gesture===item.gesture
    }catch{return false}
  }
  function clear(){pending=null}
  // The actual Peer is fixed by the trusted runtime, NEVER by the first RPC.
  async function handler(endpoint,payload,signal,admittedPeer){
    try{
      if(closed||admittedPeer!==peer||peerSignal.aborted!==false||signal?.aborted!==false)return denied()
      const item=pending
      if(!item)return denied()
      if(!stillCurrent(item)){clear();return denied()}
      if(endpoint==='take'&&exact(payload,[])&&item.ticket===null){
        item.ticket=randomUUID()
        return success({ticket:item.ticket})
      }
      if(endpoint==='claim'&&exact(payload,['ticket'])&&typeof payload.ticket==='string'&&
          item.ticket!==null&&payload.ticket===item.ticket){
        // Consume before reporting. Never replay an uncertain delivery.
        clear()
        if(!stillCurrent(item)||signal.aborted)return denied()
        return success({sessionId:item.sessionId})
      }
      return denied()
    }catch{clear();return denied()}
  }
  function offer(caller,fact){
    if(caller!==owner||closed||peerSignal.aborted!==false)return false
    try{
      if(!opaque(fact)||!Object.isFrozen(fact)||usedFacts.has(fact)||
          fact.runtime!==runtime||fact.peer!==peer||!opaque(fact.task)||!opaque(fact.turn)||
          !opaque(fact.gesture)||!Number.isSafeInteger(fact.revision)||fact.revision<1||
          !Number.isSafeInteger(fact.selection)||fact.selection<0||!navSessionId(fact.returnedSessionId))return false
      const openAt=now()
      const item={fact,task:fact.task,revision:fact.revision,turn:fact.turn,
        selection:fact.selection,gesture:fact.gesture,sessionId:fact.returnedSessionId,
        openAt,expiresAt:openAt+NAV_TTL_MS,ticket:null}
      if(!Number.isFinite(openAt)||!stillCurrent(item))return false
      usedFacts.add(fact)
      pending=item
      return true
    }catch{return false}
  }
  function withdraw(caller){if(caller!==owner)return false;clear();return true}
  function close(){
    if(closed)return closeResult
    closed=true;clear()
    peerSignal.removeEventListener('abort',onPeerEnd)
    try{closeResult=Promise.resolve(disposeRoute?.())}catch(error){closeResult=Promise.reject(error)}
    return closeResult
  }
  const onPeerEnd=()=>{void close()?.catch(()=>{})}
  disposeRoute=ctx.connection.rpc.handle(NAV_CHANNEL,handler)
  peerSignal.addEventListener('abort',onPeerEnd,{once:true})
  if(peerSignal.aborted)onPeerEnd()
  ctx.effect(()=>()=>close())
  return Object.freeze({offer,withdraw,close})
}
