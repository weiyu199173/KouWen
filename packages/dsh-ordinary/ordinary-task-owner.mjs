// MIT. Scope only an already admitted exact original Agent, its actual
// official subagent tree, and the original selected workspace. This is not
// a task engine; all actual planning and tool policy remains official.
import {createHash} from 'node:crypto'
import {openOfficialTreeOwner} from './official-tree-owner.mjs'
const hash=x=>createHash('sha256').update(x,'utf8').digest('hex')
export function installOrdinaryTaskOwners(ctx,workspaceCurrent){
  const owned=new Map()
  const ownerOf=agent=>{
    const direct=owned.get(agent?.session?.id)
    if(direct)return direct
    try{const root=ctx.get('subagents')?.rootOf(agent);return owned.get(root?.session?.id)}catch{return null}
  }
  function current(a,agent=a.agent){
    try{return a.live&&!a.signal.aborted&&!a.foreign&&workspaceCurrent()&&
      ctx.agents.get(a.agent.session.id)===a.agent&&ctx.agentPresets?.presetForSession(a.agent.session)===a.preset&&
      (agent===a.agent||a.tree?.ownsDescendant(agent)===true)}catch{return false}
  }
  const disposeStep=ctx.on('agent/pre-step',async(p,next)=>{
    const a=ownerOf(p?.agent)
    if(!a)return next()
    if(!current(a,p.agent)||p.signal.aborted)return {kind:'reject'}
    const messages=p.messages
    if(!Array.isArray(messages))return {kind:'reject'}
    const human=messages.filter(m=>m.source?.kind==='user')
    if(p.agent===a.agent){
      if(!a.turns.size){
        if(human.length!==1||messages.length!==1||human[0].source.rpcId!==a.grant.requestId||
           !Array.isArray(human[0].content)||human[0].content.length!==1||human[0].content[0]?.type!=='text'||
           typeof human[0].content[0].text!=='string'||hash(human[0].content[0].text)!==a.grant.goalHash){
          a.foreign=true;return {kind:'reject'}
        }
        a.turns.add(p.turn)
      }else{
        if(human.length){a.foreign=true;return {kind:'reject'}}
        if(messages.length){
          if(a.tree?.admitContinuation(messages)!==true)return {kind:'reject'}
          a.turns.add(p.turn)
        }else if(!a.turns.has(p.turn))return {kind:'reject'}
      }
    }else{
      if(human.length){a.foreign=true;return {kind:'reject'}}
      let turns=a.childTurns.get(p.agent)
      if(!turns){turns=new Set();a.childTurns.set(p.agent,turns)}
      if(messages.length){
        if(a.tree?.admitContinuation(messages,p.agent)!==true)return {kind:'reject'}
        turns.add(p.turn)
      }else if(!turns.has(p.turn))return {kind:'reject'}
    }
    const decision=await next()
    return current(a,p.agent)&&!p.signal.aborted?decision:{kind:'reject'}
  },{global:true,prepend:true})
  const disposeTool=ctx.tools.guard(exec=>{
    const a=ownerOf(exec?.agent)
    if(a&&!current(a,exec.agent))return 'KOUWEN_ORDINARY_SCOPE_RETIRED'
  })
  function open(agent,preset,grant,signal){
    if(owned.has(agent.session.id))throw Error('previous actual owner unresolved')
    const a={agent,preset,grant,signal,live:true,foreign:false,turns:new Set(),childTurns:new Map(),tree:null}
    owned.set(agent.session.id,a)
    try{
      const service=ctx.get('subagents')
      if(service){
        a.tree=openOfficialTreeOwner(ctx,agent,{current:()=>current(a),signal,
          stopCurrent:()=>!a.foreign&&owned.get(agent.session.id)===a&&ctx.agents.get(agent.session.id)===agent})
        if(!a.tree)throw Error('official tree owner unavailable')
      }
      return a
    }catch(e){owned.delete(agent.session.id);throw e}
  }
  function retire(a,{known=false}={}){
    if(!a)return
    a.live=false
    // Keep unknown owned Agent guarded. Never detach a still-running tree
    // merely because the original transport was closed.
    if(known&&owned.get(a.agent.session.id)===a){a.tree?.close();owned.delete(a.agent.session.id)}
  }
  return Object.freeze({open,retire,current,close(){
    for(const a of owned.values()){a.live=false;a.tree?.close()}
    disposeStep?.();disposeTool?.()
  }})
}
