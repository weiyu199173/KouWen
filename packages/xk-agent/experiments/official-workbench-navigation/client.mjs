// Dormant official Client adapter: the eventual built client plugin may call
// navigateOnce for an explicitly requested navigation. No polling, automatic
// selection, DOM patch, prompt, tool, model, new session, or default caller.
const CHANNEL='/kw-workbench-navigation'
const TTL_MS=5000
const sessionId=value=>typeof value==='string'&&/^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$/.test(value)
const exact=(value,keys)=>value!==null&&typeof value==='object'&&!Array.isArray(value)&&
  Object.keys(value).length===keys.length&&keys.every(key=>Object.hasOwn(value,key))
const result=(r,keys)=>exact(r,['ok','value'])&&r.ok===true&&exact(r.value,keys)?r.value:null
const token=value=>typeof value==='string'&&/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/.test(value)

// Official published Client services from the locked Web composition.
// This function is not a published/built dsh.client plugin or default entry.
export function createNavigationClient(ctx){
  const connection=ctx.connection,ui=ctx.uiWorkspace,access=ctx.remoteAccess,
    sessions=ctx.sessions,workspaces=ctx.workspaces
  let closed=false,inFlight=null
  function close(){closed=true;inFlight?.abort()}
  ctx.effect(()=>close)
  async function navigateOnce(signal){
    if(closed||inFlight!==null||signal?.aborted!==false)return false
    let stop=()=>{},timer=null,controller=null
    try{
      const generation=connection.generation.getSnapshot()
      if(!generation||!Number.isSafeInteger(generation.id)||generation.id<1)return false
      controller=new AbortController();inFlight=controller
      const combined=AbortSignal.any([signal,controller.signal])
      const start=performance.now()
      const current=()=>!closed&&inFlight===controller&&!combined.aborted&&
        ctx.connection===connection&&ctx.uiWorkspace===ui&&ctx.remoteAccess===access&&
        ctx.sessions===sessions&&ctx.workspaces===workspaces&&
        connection.generation.getSnapshot()?.id===generation.id&&
        performance.now()-start<TTL_MS
      stop=connection.generation.subscribe(()=>{
        if(!current())controller.abort()
      })
      timer=setTimeout(()=>controller.abort(),TTL_MS)
      if(!current())return false
      const taken=result(await connection.rpc.call(CHANNEL,'take',{},combined),['ticket'])
      if(!current()||!taken||!token(taken.ticket))return false
      const claimed=result(await connection.rpc.call(CHANNEL,'claim',{ticket:taken.ticket},combined),['sessionId'])
      if(!current()||!claimed||!sessionId(claimed.sessionId))return false
      const id=claimed.sessionId
      const rows=sessions.list.getSnapshot().byId
      const archived=workspaces.list.getSnapshot().archivedSessionIds
      if(!Object.hasOwn(rows,id)||rows[id]?.id!==id||!Array.isArray(archived)||archived.includes(id)||
          access.source('session',id,'session/follow').getSnapshot()!==true||!current())return false
      // Only this official method changes selection. true means called, not
      // painted, not Agent activation, not a new prompt, not task success.
      ui.openSession(id)
      return true
    }catch{return false}
    finally{
      if(timer!==null)clearTimeout(timer)
      try{stop()}catch{}
      if(controller!==null&&inFlight===controller){controller.abort();inFlight=null}
    }
  }
  return Object.freeze({navigateOnce,close})
}
