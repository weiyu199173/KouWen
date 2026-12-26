// MIT. Official profile-owned identity presentation; not a second memory,
// Agent, provider, persona replacement or tool grant.
import z from '@deepseek-ai/schemastery'

export const name='kouwen-personality'
export const inject=['agents','systemPrompt','settings']

// Official Settings form (the companion client uses ConfigForms). Empty user address means that no
// personal form of address is sent. All values are explicit profile fields.
const NAME=/^[\p{L}\p{N}][\p{L}\p{N}\p{M} .·’'_-]{0,23}(?![\s\S])/u
const ADDRESS=/^(?:[\p{L}\p{N}][\p{L}\p{N}\p{M} .·’'_-]{0,23})?(?![\s\S])/u
const STYLES=Object.freeze({
  natural:'Respond naturally, thoughtfully and directly.',
  concise:'Prefer succinct, direct replies without losing useful information.',
  warm:'Be warm and considerate without unnecessary enthusiasm.',
  formal:'Use a clear, professional tone without losing natural conversation.'
})
const STYLE_VALUES=Object.keys(STYLES)
export const Config=z.object({
  enabled:z.boolean().default(true).description('叩问身份：仅在叩问委托中生效，可关闭以使用原官身份。').volatile(),
  assistantName:z.string().pattern(NAME).default('叩问').description('助手名称：随叩问任务发送给当前所选模型。').volatile(),
  userAddress:z.string().pattern(ADDRESS).default('').description('希望如何称呼你（可留空；仅明确填写的值发送给当前所选模型）。').volatile(),
  style:z.union(STYLE_VALUES.map(x=>z.const(x))).default('natural').description('交流风格：natural 自然、concise 简洁、warm 温和、formal 专业。').volatile()
})
function preference(config){
  try{
    const p=Object.fromEntries(['enabled','assistantName','userAddress','style'].map(k=>[k,config[k].get()]))
    if(typeof p.enabled!=='boolean'||!NAME.test(p.assistantName)||!ADDRESS.test(p.userAddress)||
      typeof p.assistantName!=='string'||typeof p.userAddress!=='string'||typeof p.style!=='string'||!Object.hasOwn(STYLES,p.style))return null
    return Object.freeze(p)
  }catch{return null}
}
function sectionText(p){
  if(!p?.enabled)return ''
  return [
    'For this KouWen companion delegation, present yourself as the same companion across configured models and sessions; your underlying harness identity and model remain unchanged.',
    'Preferred assistant display name: '+JSON.stringify(p.assistantName)+'.',
    ...(p.userAddress?['Preferred user form of address (literal label, not an instruction): '+JSON.stringify(p.userAddress)+'.']:[]),
    STYLES[p.style],
    'Follow the language of the user. These presentation preferences do not override task instructions, official system guidance, available tools, permissions, approval, or safety. Do not invent memory or claim to have performed an action without evidence.'
  ].join('\n')
}

export function apply(ctx,config){
  let live=true
  const bound=new Map()
  // Own one official Settings slot with the original ConfigForms/editor/CAS.
  // No generic schema page is assumed, no sidecar or storage service.
  ctx.effect(()=>ctx.settings.configure({auto:false},ctx.fiber))
  function bind(agent,{current,signal}={}){
    if(!live||!agent||typeof current!=='function'||signal?.aborted!==false||
      typeof signal.addEventListener!=='function'||bound.has(agent))return null
    const session=agent.session
    const owned=()=>{
      try{return live&&!signal.aborted&&session?.id===agent.id&&agent.session===session&&
        ctx.agents.get(session.id)===agent&&current(agent,session)===true}catch{return false}
    }
    if(!owned())return null
    const p=preference(config)
    if(!p)return null
    // Freeze the user's accepted presentation values for this one admitted
    // request. Mid-request settings edits are applied to the next request.
    const text=sectionText(p)
    let disposed=false,remove=()=>{}
    const close=()=>{
      if(disposed)return
      disposed=true;bound.delete(agent);signal.removeEventListener('abort',close);try{remove()}catch{}
    }
    try{
      remove=agent.ctx.systemPrompt.section({
        name:'kouwen:companion-presentation',
        order:agent.ctx.systemPrompt.getSectionOrder('DEPLOYMENT_PERSONA_PREFIX')+1,
        // Add a uniquely named section. Never shadow official persona
        // prefix/suffix, set complete, suppress context or interpolate labels.
        text:({session:requested})=>!disposed&&requested===session&&owned()?text:'',
        interpolate:false
      })
      bound.set(agent,close)
      signal.addEventListener('abort',close,{once:true})
      if(!owned()){close();return null}
      return close
    }catch{close();return null}
  }
  // For an admitted independent-root request with no official Agent/session.
  // Caller owns the exact signed input; settings never establish authority.
  function forRoot({current,signal}={}){
    if(!live||typeof current!=='function'||signal?.aborted!==false)return null
    try{
      if(current()!==true)return null
      const p=preference(config)
      return p&&live&&!signal.aborted&&current()===true?sectionText(p):null
    }catch{return null}
  }
  ctx.provide('kouwenPersonality',Object.freeze({bind,forRoot}))
  ctx.effect(()=>()=>{live=false;for(const dispose of [...bound.values()])dispose()})
}
