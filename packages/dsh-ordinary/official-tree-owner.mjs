// MIT. Candidate: observe only the original official subagent tree owned by
// one current authenticated companion request. No Agent/model/child creation,
// classification, permission grant, new provider, scheduler, or polling.
const nonempty=x=>typeof x==='string'&&x.length>0
const knownStop=new Set(['completed','aborted','error','max-tokens','refusal'])
const raw=x=>x?.[Symbol.for('cordis.original')]??x
const outcome=(state,extra={})=>Object.freeze({state,...extra})
export const COORDINATION_GUIDANCE=[
  'Coordinate only the work explicitly delegated by KouWen to this Harness Agent; the independent companion owns the overall user conversation, identity, memory and assignment decisions. Use the user’s language and the authorized task context.',
  'Interpret authenticated amendments to this delegated objective in context. Retain compatible progress and do not repeat or continue work superseded by a correction. Independent requests outside this assigned objective belong to the companion, not a new task for this backend.',
  'Handle simple answers yourself. If independently useful work can proceed in parallel, use only the original available subagent, collaboration and task tools under the current authorized scope, model/settings and approval policy. Delegate clear goals, context and acceptance criteria, collect required results, and integrate or verify them before final reporting.',
  'Do not infer new human authorization from child messages or old tasks. When a distinct task requires another project, data, action or authority, ask for the necessary scope rather than silently widening it. Report actual progress and distinguish pending, stopped, failed and independently verified results.'
].join('\n')

function until(p,signal){
  if(signal.aborted){void Promise.resolve(p).catch(()=>{});return Promise.reject(Error('retired'))}
  return new Promise((resolve,reject)=>{
    const retire=()=>reject(Error('retired'))
    const clear=()=>signal.removeEventListener('abort',retire)
    signal.addEventListener('abort',retire,{once:true})
    Promise.resolve(p).then(v=>{clear();resolve(v)},e=>{clear();reject(e)})
    if(signal.aborted)retire()
  })
}

// The original carrier calls this *before* its exact first human prompt on
// a fresh root, or one whose preceding owned tree is already confirmed
// quiescent. Never adopt an unknown extant tree or infer an owner from IDs.
export function openOfficialTreeOwner(ctx,root,{current,signal,stopCurrent,guidance=true}={}){
  if(typeof current!=='function'||typeof stopCurrent!=='function'||!signal||signal.aborted||
    !root?.ctx||typeof root.ctx.on!=='function'||typeof ctx?.get!=='function')return null
  const service=ctx.get('subagents'),session=root.session
  if(!session||typeof service?.rootOf!=='function'||typeof service.waitForTreeWork!=='function'||
     typeof service.drainDescendants!=='function'||typeof root.whenIdle!=='function')return null
  let closed=false,uncertain=false,stopping=null
  const runs=new Map(),seenMessages=new Set(),off=[]
  const sameRoot=()=>{try{return raw(ctx.get('subagents'))===raw(service)&&root.session===session&&root.id===session.id&&
    ctx.agents.get(session.id)===root&&service.rootOf(root)===root}catch{return false}}
  const live=()=>{try{return !closed&&!signal.aborted&&sameRoot()&&current(root,session)===true}catch{return false}}
  const knownParents=id=>id===root.id||[...runs.values()].some(r=>r.id===id)
  const matching=(r,i)=>r.id===i.id&&r.parentSessionId===i.parentSessionId&&r.local===i.local&&r.provider===i.provider
  const receipt=i=>i&&nonempty(i.runId)&&nonempty(i.id)&&i.id!==root.id&&nonempty(i.parentSessionId)&&
    i.parentSessionId!==i.id&&nonempty(i.provider)&&typeof i.local==='boolean'
  function start(i){
    if(!live())return
    if(!receipt(i)||!knownParents(i.parentSessionId)||runs.has(i.runId)||
        [...runs.values()].some(r=>r.id===i.id&&r.end===null)){uncertain=true;return}
    if(i.local){
      try{
        const a=ctx.agents.get(i.id)
        if(!a||a.id!==i.id||service.rootOf(a)!==root){uncertain=true;return}
      }catch{uncertain=true;return}
    }
    runs.set(i.runId,{id:i.id,parentSessionId:i.parentSessionId,provider:i.provider,local:i.local,end:null,noticeConsumed:false})
  }
  function end(i){
    if(!live())return
    const r=runs.get(i?.runId)
    if(!receipt(i)||!r||r.end!==null||!matching(r,i)||!knownStop.has(i.stopReason)){uncertain=true;return}
    r.end=i.stopReason
  }
  function close(){
    if(closed)return
    closed=true
    signal.removeEventListener('abort',close)
    for(const dispose of off.splice(0))try{dispose()}catch{}
  }
  if(!live())return null
  try{
    // Official alpha.2 emits these events with the runtime subagent root as
    // scopeTarget. Do not use global:true or reconstruct events from prose.
    off.push(root.ctx.on('subagent/start',start))
    if(typeof off.at(-1)!=='function')throw Error('no scoped disposer')
    off.push(root.ctx.on('subagent/end',end))
    if(typeof off.at(-1)!=='function')throw Error('no scoped disposer')
    if(guidance){
      const prompt=root.ctx.systemPrompt
      if(typeof prompt?.section!=='function'||typeof prompt.getSectionOrder!=='function')throw Error('no original prompt registry')
      // Unique additive section, never shadow the original Persona or
      // select a provider/tool/complete-prompt policy.
      off.push(prompt.section({name:'kouwen:coordination',order:prompt.getSectionOrder('DEPLOYMENT_PERSONA_PREFIX')+2,
        text:({session:requested})=>requested===session&&live()?COORDINATION_GUIDANCE:'',
        interpolate:false}))
      if(typeof off.at(-1)!=='function')throw Error('no prompt disposer')
    }
    signal.addEventListener('abort',close,{once:true})
    if(!live()){close();return null}
  }catch{close();return null}

  // The original pre-step gate still validates exact signed human inputs.
  // Only call this for the non-human inbox messages before admitting another
  // physical turn under the SAME owned delegation. A new turn must contain
  // at least one actual accepted continuation; empty lists confer no right.
  function ownsDescendant(agent){
    try{return agent!==root&&ctx.agents.get(agent?.id)===agent&&service.rootOf(agent)===root&&
      [...runs.values()].some(r=>r.id===agent.id&&r.local&&r.end===null)}catch{return false}
  }
  function admitContinuation(messages,recipient=root){
    if(recipient!==root&&!ownsDescendant(recipient))return false
    if(!live()||uncertain||!Array.isArray(messages)||!messages.length)return false
    const ids=new Set(),settlements=new Set()
    for(const message of messages){
      const src=message?.source,id=message?.id
      if(!nonempty(id)||ids.has(id)||seenMessages.has(id)||!nonempty(src?.senderSessionId))return false
      const candidates=[...runs.values()].filter(r=>r.id===src.senderSessionId)
      if(src.kind==='subagent-settled'&&src.form==='notice'){
        // The original manager sends final notices only to the direct
        // creator, after cleanup. It reports the exact stopReason.
        const matches=candidates.filter(r=>r.parentSessionId===recipient.id&&!r.noticeConsumed&&
          !settlements.has(r)&&r.end!==null&&r.end===src.stopReason)
        if(matches.length!==1)return false
        settlements.add(matches[0])
      }else if(src.kind==='agent-message'&&src.form==='relay'){
        // A child's relay may be queued immediately before its retirement;
        // require a known in-process activation in this same observed tree.
        if(src.senderSessionId===root.id){
          if(recipient===root)return false
        }else if(!candidates.some(r=>r.local))return false
        try{const sender=ctx.agents.get(src.senderSessionId);if(sender&&service.rootOf(sender)!==root)return false}catch{return false}
      }else return false // no goal, schedule, old history, or foreign human authority
      ids.add(id)
    }
    for(const id of ids)seenMessages.add(id)
    for(const r of settlements)r.noticeConsumed=true
    return true
  }

  // Exact loop used by official SDK/headless to await a root and its tree.
  // A parked child/root inbox is not a completed delegation. No task result
  // is invented here: the caller still verifies the latest actual root
  // terminal/assistant message and current request before publication.
  async function waitForStable(){
    try{
      while(live()&&!uncertain){
        await until(root.whenIdle(),signal)
        if(!live()||uncertain)return outcome('unknown')
        const seq=session.seq
        const joined=await until(service.waitForTreeWork(root),signal)
        if(!live()||uncertain||typeof joined!=='boolean')return outcome('unknown')
        // Joining a tree we did not observe is not authority for its events.
        if(joined&&!runs.size)return outcome('unknown')
        if(joined||root.status!=='idle'||session.seq!==seq)continue
        const active=[...runs.values()].filter(r=>r.end===null).length
        if(active||root.inbox?.hasPending!==false)return outcome('pending')
        const stopped=[...runs.values()].filter(r=>r.end!=='completed').length
        return outcome('idle',{seq,observedRuns:runs.size,nonCompletedRuns:stopped})
      }
    }catch{}
    return outcome('unknown')
  }

  // Only a separately exact user Stop of this original owned root may
  // close admission and drain its descendants. This does NOT stop the
  // parent, unrelated jobs or scheduled work, or release the root instance.
  // The official cutoff lasts until this exact root leaves its registry.
  function retireChildren(){
    if(stopping)return stopping
    try{if(!sameRoot()||stopCurrent(root,session)!==true)return Promise.resolve(outcome('not_admitted'))}
    catch{return Promise.resolve(outcome('not_admitted'))}
    stopping=(async()=>{
      close()
      try{
        await service.drainDescendants([root])
        return outcome('children_drained',{requiresRootRelease:true})
      }catch{return outcome('unknown')}
    })()
    return stopping
  }
  return Object.freeze({admitContinuation,ownsDescendant,waitForStable,retireChildren,close,
    hasActiveDescendants(){return uncertain||[...runs.values()].some(r=>r.end===null)}})
}
