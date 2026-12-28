// MIT. Public pinned official DSH receiver metadata, independent of the
// direct first model. No prepareCall, Key/ref/header read or model request.
import {createHash} from 'node:crypto'
const sha=s=>createHash('sha256').update(s).digest('hex')
const raw=v=>v?.[Symbol.for('cordis.original')]??v
export const DSH_MESSAGES_ENDPOINT='https://api.deepseek.com/anthropic/v1/messages'
const ROUTES=Object.freeze({
  'deepseek-official':Object.freeze({row:'llm-deepseek-api-key',pkg:'@deepseek-ai/dsh-llm-deepseek-api-key',
    apply:'75fa63a79c2cdd11e33a9ba0bef003a448951967a8bf6f8066c9d6dd57d68a6e',kind:'api-key'}),
  'deepseek-account':Object.freeze({row:'llm-deepseek-account',pkg:'@deepseek-ai/dsh-llm-deepseek-account',
    apply:'13bc91a5f12fd3a865e3ef59121b7b268bfae47c6b2950c5f80ffeb8e7e1c8a0',kind:'account'})
})
const ACCOUNT_PKG='@deepseek-ai/dsh-deepseek-account'
const ACCOUNT_STATE='99c5004e04d1dfb3a360e551b8d98fdb9ecb0103acc1ba7eaa47b2959da002a0'
const SELECT='3e8f459156a626dc83f70c2db199f3cb0a019f0b12e70d96104535efc649d0b3'
const match=(method,hash)=>typeof method==='function'&&sha(Function.prototype.toString.call(method))===hash
const bounded=v=>typeof v==='string'&&v.length>0&&Buffer.byteLength(v)<=512&&!/[\p{Cc}\p{Cf}\p{Cs}\s]/u.test(v)
const denied=()=>Error('KOUWEN_DSH_RECEIVER_DENIED')
const abortable=(promise,signal)=>new Promise((resolve,reject)=>{
  const stop=()=>reject(denied())
  signal.addEventListener('abort',stop,{once:true})
  Promise.resolve(promise).then(resolve,reject).finally(()=>signal.removeEventListener('abort',stop))
  if(signal.aborted)stop()
})

// Source of truth: public Fiber.effectiveConfig is the live activation
// input (including volatile updates), unlike raw row options which may
// retain rejected values. Read individual *non-secret* fields only.
// DSH auth candidates bind absolute destinations by ORIGIN, not path;
// this independent baseURL check is necessary for the exact receiver.
function endpointOf(fiber){
  const config=fiber.effectiveConfig
  if(fiber.state!==2||!config||typeof config!=='object')throw denied()
  const read=key=>{
    const field=config[key]
    if(field===undefined||typeof field==='string')return field
    if(field&&typeof field.get==='function'){
      const value=field.get()
      if(value===undefined||typeof value==='string')return value
    }
    throw denied()
  }
  const launch=fiber.ctx.get('launchEnvironment')
  const base=read('baseURL')??(launch==null?process.env.DEEPSEEK_BASE_URL:
    launch.get('DEEPSEEK_BASE_URL')?.value)??'https://api.deepseek.com/anthropic'
  if(typeof base!=='string')throw denied()
  const normalized=base.replace(/\/+$/u,'')
  const root=new URL(normalized).pathname.endsWith('/v1')?normalized:normalized+'/v1'
  if(root+'/messages'!==DSH_MESSAGES_ENDPOINT)throw denied()
  const thinking=read('thinking')??null,effort=read('reasoningEffort')??null
  if(![null,'enabled','disabled'].includes(thinking)||![null,'off','low','high','max'].includes(effort))throw denied()
  return {thinking,effort}
}
// Account's candidates.configured() resolves an actual request credential
// in rc.4. Do NOT call it. Use the original account service's public
// credential-free getState() status, plus exact actual official origins.
function accountWitness(ctx,loader){
  const account=ctx.get('deepseekAccount')
  const rows=[...loader.entries()].filter(e=>e.options?.name===ACCOUNT_PKG)
  if(!account||rows.length!==1)throw denied()
  const entry=rows[0],id=entry.id,fiber=entry.fiber,ns=entry.moduleNamespace
  const current=()=>{
    try{
      const e=loader.resolve(id),f=fiber.ctx.fiber,c=f.effectiveConfig
      return raw(e)===raw(entry)&&entry.disabled===false&&e.options?.name===ACCOUNT_PKG&&
        e.fiber===fiber&&e.moduleNamespace===ns&&Object.prototype.toString.call(ns)==='[object Module]'&&
        typeof ns.DeepSeekAccount==='function'&&raw(account) instanceof ns.DeepSeekAccount&&
        raw(ctx.get('deepseekAccount'))===raw(account)&&match(raw(account).getState,ACCOUNT_STATE)&&
        f.state===2&&c?.inferenceOrigin==='https://api.deepseek.com'&&
        c.platformOrigin==='https://platform.deepseek.com'&&c.harnessOrigin==='https://harness.deepseek.com'&&
        c.allowLoopbackHttp===false&&c.rewriteBrowserOrigin===false
    }catch{return false}
  }
  if(!current())throw denied()
  return {current,async configured(signal){
    if(!current()||signal.aborted)return false
    const state=await abortable(account.getState(),signal)
    return current()&&!signal.aborted&&state?.status==='credential-stored'
  }}
}
export async function openOfficialDshReceiver(ctx,signal){
  try{
    if(!(signal instanceof AbortSignal)||signal.aborted)return null
    const llm=ctx.get('llm'),selection=ctx.get('agentDefaultModel'),auth=ctx.get('deepseekAuth'),loader=ctx.get('loader')
    if(!llm||!selection||!auth||!loader||!match(raw(selection).currentSelection,SELECT)||
       typeof llm.listProviders!=='function'||typeof llm.listConfigurableProviders!=='function'||
       typeof loader.entries!=='function'||typeof loader.resolve!=='function'||
       typeof auth.routeKind!=='function'||typeof auth.candidates!=='function')return null
    const initial=selection.currentSelection(),provider=initial?.provider,spec=ROUTES[provider]
    if(!spec)return null
    const {row:ROW,pkg:PKG,apply:APPLY,kind}=spec
    const account=kind==='account'?accountWitness(ctx,loader):null
    const rows=[...loader.entries()].filter(e=>e.options?.id===ROW&&e.options?.name===PKG)
    if(rows.length!==1)return null
    const entry=rows[0],ns=entry.moduleNamespace,fiber=entry.fiber,id=entry.id
    const facts=()=>{
      if(signal.aborted)return null
      const e=loader.resolve(id)
      if(raw(e)!==raw(entry)||entry.disabled!==false||e.options?.id!==ROW||e.options?.name!==PKG||
         e.fiber!==fiber||e.moduleNamespace!==ns||Object.prototype.toString.call(ns)!=='[object Module]'||
         ns.name!==ROW||!match(ns.apply,APPLY)||raw(ctx.get('llm'))!==raw(llm)||
         raw(ctx.get('agentDefaultModel'))!==raw(selection)||raw(ctx.get('deepseekAuth'))!==raw(auth)||
         raw(ctx.get('loader'))!==raw(loader)||!match(raw(selection).currentSelection,SELECT)||
         auth.routeKind(provider)!==kind||account!==null&&!account.current())return null
      const m=selection.currentSelection(),registered=llm.listProviders().filter(p=>p.id===provider),
        declared=llm.listConfigurableProviders().filter(p=>p.provider===provider)
      if(registered.length!==1||declared.length!==1||declared[0].settingsNs!==ROW||
         m?.provider!==provider||!bounded(m.model)||![undefined,'off','low','high','max'].includes(m.reasoningEffort))return null
      const policy=endpointOf(fiber.ctx.fiber)
      const model=m.model,reasoningEffort=m.reasoningEffort??null
      const parts=['kouwen-official-dsh-receiver-rc4-v2',ROW,PKG,APPLY,SELECT,
        provider,model,reasoningEffort,policy.thinking,policy.effort,DSH_MESSAGES_ENDPOINT]
      // Do not change the old exact API-key digest when enabling a different
      // specifically selected account route. Account identity policy is distinct.
      if(account!==null)parts.push(ACCOUNT_PKG,ACCOUNT_STATE,'credential-stored','https://platform.deepseek.com')
      return Object.freeze({provider,model,reasoningEffort,endpoint:DSH_MESSAGES_ENDPOINT,
        configuration:sha(JSON.stringify(parts))})
    }
    const d=facts()
    if(!d)return null
    const candidates=auth.candidates({consumer:ROW,accepts:[kind],billing:kind,destination:{url:d.endpoint}})
    if(!Array.isArray(candidates)||candidates.length!==1||candidates[0]?.kind!==kind||
       candidates[0].endpoint!==d.endpoint||'unresolved' in candidates[0])return null
    if(account!==null){if(await account.configured(signal)!==true)return null}
    else if(typeof candidates[0].configured!=='function'||
       await abortable(candidates[0].configured(),signal)!==true)return null
    const after=facts()
    return after?.configuration===d.configuration?Object.freeze({descriptor:after,current:()=>{
      try{return facts()?.configuration===after.configuration}catch{return false}
    }}):null
  }catch{return null}
}

export async function describeOfficialDshReceiver(ctx,signal){return (await openOfficialDshReceiver(ctx,signal))?.descriptor??null}
