// Actual official Desktop Client domain. Never calls create, prompt, or tools.
window.__ModuleLoader__.load({id:"@kouwen/dsh-ordinary",factory:()=>{
  const module={exports:{}},exports=module.exports
  Object.defineProperty(exports,Symbol.toStringTag,{value:"Module"})
  exports.name="kouwen-ordinary-navigation-client"
  exports.inject=["connection","uiWorkspace","sessions","workspaces","remoteAccess"]
  exports.apply=ctx=>{
    let closed=false,busy=false
    const channel='/kw-ordinary-navigation'
    async function poll(){
      const generation=ctx.connection.generation.getSnapshot()
      if(closed||busy||generation===undefined)return
      busy=true;const signal=AbortSignal.timeout(4000)
      const current=()=>!closed&&!signal.aborted&&ctx.connection.generation.getSnapshot()===generation
      try{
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
            ctx.uiWorkspace.openSession(id);opened=true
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
