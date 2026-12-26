// Actual official Desktop Client domain. Never calls create, prompt, or tools.
window.__ModuleLoader__.load({id:"@kouwen/dsh-ordinary",factory:()=>{
  const module={exports:{}},exports=module.exports
  Object.defineProperty(exports,Symbol.toStringTag,{value:"Module"})
  exports.name="kouwen-ordinary-navigation-client"
  exports.inject=["connection","uiWorkspace","sessions","workspaces","remoteAccess"]
  exports.apply=ctx=>{
    let closed=false,busy=false,reportedApplied=false
    const channel='/kw-ordinary-navigation'
    async function poll(){
      if(closed||busy)return
      busy=true;const signal=AbortSignal.timeout(4000)
      let generation
      const current=()=>!closed&&!signal.aborted&&generation!==undefined&&ctx.connection.generation.getSnapshot()===generation
      try{
        // One authenticated fixed-stage observation before the connection
        // generation is ready. This cannot publish real navigation readiness.
        if(!reportedApplied){
          reportedApplied=true
          try{await ctx.connection.rpc.call(channel,'probe',{stage:'applied'},signal)}catch{}
        }
        generation=ctx.connection.generation.getSnapshot()
        if(!current())return
        const a=await ctx.connection.rpc.call(channel,'take',{},signal)
        if(!current()||a.ok!==true||typeof a.value?.ticket!=='string')return
        const ticket=a.value.ticket
        const b=await ctx.connection.rpc.call(channel,'claim',{ticket},signal)
        if(!current()||b.ok!==true||!/^session-[a-f0-9]{32}$/.test(b.value?.sessionId??''))return
        const id=b.value.sessionId
        let opened=false
        try{
          const row=ctx.sessions.list.getSnapshot().byId[id]
          const archived=ctx.workspaces.list.getSnapshot().archivedSessionIds
          if(current()&&row?.id===id&&Array.isArray(archived)&&!archived.includes(id)&&
            ctx.remoteAccess.source('session',id,'session/follow').getSnapshot()===true){
            ctx.uiWorkspace.openSession(id)
            // Official alpha.2 openSession synchronously owns the exact
            // mainView reference, selects that session and reveals it. Use
            // the official client-owned current retention readback, not merely
            // the fact that a void navigation method returned.
            const retained=ctx.sessions.retainInfo(id).getSnapshot().retainedBy.mainView
            opened=current()&&Number.isSafeInteger(retained)&&retained>0
          }
        }catch{}
        if(current())await ctx.connection.rpc.call(channel,'ack',{ticket,opened},signal)
      }catch{}finally{busy=false}
    }
    const timer=setInterval(()=>void poll(),700)
    ctx.effect(()=>()=>{closed=true;clearInterval(timer)})
    void poll()
  }
  return module.exports
}})
