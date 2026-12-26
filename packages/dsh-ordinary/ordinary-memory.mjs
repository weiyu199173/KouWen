// Optional original selected archive + actual loaded official companion
// command package. Never loads a guessed peer module or copies a database.
import {createHash} from 'node:crypto'
const API=Object.freeze({
  apply:'0cd9f8894bf9a50a1248c9b340eed291300466694fe5a80e46b8476415eac4be',
  selectedMemoryConfig:'4be1711cc71de606725546ae035a8b55294c8a5d709cf4ac0a1b39dc304cf148',
  classifyNormalMemory:'14ba29d3031d7c5fbf1b61d530f2bcd9c7692b79c18446320ce7a69665c5f30a',
  createNormalMemoryOwnerConnector:'002bb10d166869c7119e0074b5bdb59e7257f13cf249635120e761d193676b0f'
})
const sha=s=>createHash('sha256').update(s,'utf8').digest('hex')
const raw=x=>x?.[Symbol.for('cordis.original')]??x
export function checkedMemoryNamespace(ns){
  return Object.prototype.toString.call(ns)==='[object Module]'&&ns.name==='kouwen-memory-commands'&&
    Array.isArray(ns.inject)&&ns.inject.length===1&&ns.inject[0]==='commands'&&
    Object.entries(API).every(([k,h])=>typeof ns[k]==='function'&&sha(Function.prototype.toString.call(ns[k]))===h)
}
export function originalNormalMemoryModule(ctx){
  const loader=ctx.get('loader')
  if(!loader||typeof loader.entries!=='function'||typeof loader.resolve!=='function')return null
  const matches=[...loader.entries()].filter(e=>e.options?.id==='kouwen-memory-commands'&&e.options?.name==='@kouwen/dsh-memory-commands')
  if(matches.length!==1)return null
  const e=matches[0],fiber=e.fiber,ns=e.moduleNamespace
  if(e.disabled!==false||!fiber||typeof e.id!=='string'||!checkedMemoryNamespace(ns))return null
  const current=()=>{try{const now=loader.resolve(e.id);return raw(now)===raw(e)&&now.disabled===false&&now.fiber===fiber&&now.moduleNamespace===ns}catch{return false}}
  return current()?{ns,current}:null
}
export async function connectNormalMemory(ctx,mod,{verify,currentGrant,ownerCurrent}){
  if(!mod||!checkedMemoryNamespace(mod.ns)||!mod.current()||typeof verify!=='function'||typeof currentGrant!=='function'||typeof ownerCurrent!=='function')return null
  const selected=mod.ns.selectedMemoryConfig()
  if(!selected)return null
  const owner=Object.freeze({}),active=new WeakMap()
  const boundCurrent=(r,b)=>!!r&&!r.signal.aborted&&r.agent===b.agent&&r.session===b.session&&r.text===b.text&&
    (r.grant.sessionId===null||r.grant.sessionId===r.session.id)&&ctx.agents.get(r.session.id)===r.agent&&r.agent.session===r.session&&mod.current()&&ownerCurrent()===true&&
    verify(r.grant)===r.grant&&currentGrant(r.grant)===true
  let connector=null,closed=false
  const fiber=ctx.plugin({inject:['commands','agents'],apply(c){
    connector=mod.ns.createNormalMemoryOwnerConnector({ctx:c,owner,selected,
      verifyCurrentRequest:(grant,b)=>{
        const r=active.get(grant)
        return !closed&&boundCurrent(r,b)?{...grant,sessionId:r.session.id}:null
      },
      currentOwner:(citation,b)=>{
        const r=active.get(b.raw)
        return !closed&&r?.citation===citation&&boundCurrent(r,b)
      }})
  }})
  try{await fiber.await();if(!connector||!mod.current()||!ownerCurrent())throw Error()}
  catch{await fiber.dispose();return null}
  return Object.freeze({
    classify(text){return mod.ns.classifyNormalMemory(text)},
    async run(grant,text,agent,signal){
      const citation=Object.freeze({}),r={grant,text,agent,session:agent.session,signal,citation}
      if(closed||active.has(grant)||sha(text)!==grant.goalHash||!boundCurrent(r,r))return {status:'not_admitted'}
      active.set(grant,r)
      try{return await connector.run(owner,{raw:grant,text,agent,citation},signal)}
      finally{active.delete(grant)}
    },
    async close(){if(closed)return;closed=true;try{await connector.close(owner)}finally{await fiber.dispose()}}
  })
}
