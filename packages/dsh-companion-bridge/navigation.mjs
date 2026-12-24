// Dormant exact-pair navigation only. No default caller, new task, prompt,
// model, tool, new server or arbitrary session selector. Reuses the original
// official Connection and UiWorkspace services when their real owner is proved.
export const NAV_CHANNEL='/kw-workbench-navigation'
const TTL=5000
const exact=(v,keys)=>v!==null&&typeof v==='object'&&!Array.isArray(v)&&
  Object.keys(v).length===keys.length&&keys.every(k=>Object.hasOwn(v,k))
const hex=(s,n)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/.test(s)
const session=s=>typeof s==='string'&&/^session-[a-f0-9]{32}$/.test(s)
const unavailable=()=>({ok:false,error:{code:'navigation/unavailable',message:'Navigation unavailable',details:{}}})
const raw=x=>x?.[Symbol.for('cordis.original')]??x
const same=(a,b)=>a!=null&&raw(a)===raw(b)

// The actual desktop authentication plugin creates its own Peer under its
// Cordis fiber. connection.browserPeer is another in-process owner. The
// caller must supply the actual official module function and scopeOf from
// that same verified runtime; names or owner principal alone are insufficient.
export function officialDesktopPeerCheck(ctx,authenticationApply,scopeOf){
  if(typeof authenticationApply!=='function'||typeof scopeOf!=='function')throw Error('Desktop identity unavailable')
  let admitted=null,admittedSignal=null
  return peer=>{
    try{
      if(!peer||peer.signal?.aborted!==false||peer.principal?.kind!=='owner'||
        same(peer,ctx.connection.browserPeer)||!same(scopeOf(peer.ctx),peer))return false
      const runtime=ctx.registry.get(authenticationApply)
      if(!runtime||runtime.callback!==authenticationApply||runtime.fibers.length!==1)return false
      const [fiber]=runtime.fibers
      const owned=peer.ctx.fiber
      if(!Number.isSafeInteger(fiber?.uid)||!Number.isSafeInteger(owned?.uid)||!same(fiber.runtime,runtime)||
        !same(owned?.parent?.fiber,fiber))return false
      if(admitted!==null&&(!same(admitted,peer)||admittedSignal!==peer.signal))return false
      admitted=peer;admittedSignal=peer.signal
      return true
    }catch{return false}
  }
}

// One explicitly selected receipt supplied by the trusted local task bridge.
// Never register a peer from an arbitrary client, take a client-supplied
// sessionId, offer on ordinary model events, or reuse an uncertain delivery.
export function createNavigationHost({owner,readCurrent,verifyDesktopPeer,now=()=>performance.now()}){
  if(!owner||typeof readCurrent!=='function'||typeof verifyDesktopPeer!=='function')throw Error('Navigation owner required')
  let pending=null,closed=false
  const used=new WeakSet(),usedGestures=new WeakSet()
  const current=item=>{
    try{
      const t=now(),fact=readCurrent()
      return !closed&&fact===item.fact&&item.fact.gesture===item.gesture&&
        Number.isFinite(t)&&t>=item.opened&&t<item.expires
    }catch{return false}
  }
  function offer(caller,fact){
    if(caller!==owner||closed||pending!==null)return false
    try{
      if(!Object.isFrozen(fact)||used.has(fact)||!fact.gesture||!Object.isFrozen(fact.gesture)||usedGestures.has(fact.gesture)||
        !hex(fact.taskId,32)||!Number.isSafeInteger(fact.revision)||fact.revision<1||
        !hex(fact.requestId,24)||!session(fact.sessionId))return false
      const opened=now(),item={fact,gesture:fact.gesture,opened,expires:opened+TTL}
      if(!current(item))return false
      used.add(fact);usedGestures.add(fact.gesture);pending=item;return true
    }catch{return false}
  }
  async function claim(endpoint,payload,signal,peer){
    try{
      const item=pending
      // No arbitrary target or ability to arm from RPC args. Ineligible
      // peers cannot consume the legitimate owner's one click.
      if(endpoint!=='claim'||!exact(payload,[])||signal?.aborted!==false||!item||
        !verifyDesktopPeer(peer)||pending!==item)return unavailable()
      pending=null
      if(!current(item)||signal.aborted||!verifyDesktopPeer(peer))return unavailable()
      return {ok:true,value:{sessionId:item.fact.sessionId}}
    }catch{return unavailable()}
  }
  return Object.freeze({offer,claim,withdraw(caller){if(caller!==owner)return false;pending=null;return true},
    close(){closed=true;pending=null}})
}

// Explicit one-shot caller only; no automatic navigation on added/status.
// The actual DSH data services already maintain their normal list snapshots.
// No additional session list/history fetch, no re-prompt, no fallback ID.
export function createNavigationClient(ctx){
  let closed=false,active=null
  return Object.freeze({
    close(){closed=true;active?.abort()},
    async navigateOnce(signal){
      if(closed||active||signal?.aborted!==false)return false
      let unsubscribe=null,controller=null
      try{
        const connection=ctx.connection, ui=ctx.uiWorkspace, sessions=ctx.sessions,
          workspaces=ctx.workspaces, access=ctx.remoteAccess
        const generation=connection.generation.getSnapshot()
        if(!Number.isSafeInteger(generation?.id)||generation.id<1)return false
        controller=new AbortController();active=controller
        const stop=AbortSignal.any([signal,controller.signal,AbortSignal.timeout(TTL)])
        const current=()=>!closed&&active===controller&&!stop.aborted&&same(ctx.connection,connection)&&
          same(ctx.uiWorkspace,ui)&&same(ctx.sessions,sessions)&&same(ctx.workspaces,workspaces)&&
          same(ctx.remoteAccess,access)&&connection.generation.getSnapshot()?.id===generation.id
        unsubscribe=connection.generation.subscribe(()=>{if(!current())controller.abort()})
        if(!current())return false
        const r=await connection.rpc.call(NAV_CHANNEL,'claim',{},stop)
        if(!current()||!exact(r,['ok','value'])||r.ok!==true||!exact(r.value,['sessionId'])||!session(r.value.sessionId))return false
        const id=r.value.sessionId
        const rows=sessions.list.getSnapshot().byId
        const archived=workspaces.list.getSnapshot().archivedSessionIds
        if(!Object.hasOwn(rows,id)||rows[id]?.id!==id||!Array.isArray(archived)||archived.includes(id)||
          access.source('session',id,'session/follow').getSnapshot()!==true||!current())return false
        ui.openSession(id)
        return true // called original navigation; not a paint or model receipt
      }catch{return false}finally{
        try{unsubscribe?.()}catch{}
        if(active===controller){controller?.abort();active=null}
      }
    }
  })
}
