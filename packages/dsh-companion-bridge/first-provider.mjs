// MIT. No-Session first decision on the installed official provider.
// rc.4 has no public inline-only image contract; never send its Files
// attachments or silently reduce a requested visual decision to text.
// This is a trusted in-process carrier, not a renderer endpoint or a grant.
import {createHash} from 'node:crypto'
import {exact,PROVIDER,MODEL} from './contract.mjs'

export const FIRST_ENDPOINT='https://api.deepseek.com/anthropic/v1/messages'
const ROW='llm-deepseek-api-key',PKG='@deepseek-ai/dsh-llm-deepseek-api-key'
// Public rc.4 apply fingerprint (not a whole module hash).
const APPLY='75fa63a79c2cdd11e33a9ba0bef003a448951967a8bf6f8066c9d6dd57d68a6e'
const PREPARE='9714ccd72e528ad4bef45277d919539af9b6bdfca0d3b705b0f7cf7a90dd3eac'
const SELECTION='3e8f459156a626dc83f70c2db199f3cb0a019f0b12e70d96104535efc649d0b3'
const raw=v=>v?.[Symbol.for('cordis.original')]??v
const sha=v=>createHash('sha256').update(v).digest('hex')
const deny=()=>Error('KOUWEN_FIRST_PROVIDER_DENIED')
const carriers=new WeakSet()
const bounded=(v,n)=>typeof v==='string'&&v.trim().length>0&&
  Buffer.byteLength(v)<=n&&!v.includes('\0')&&!/[\p{Cs}]/u.test(v)
const validCap=v=>Number.isInteger(v)&&v>=1&&v<=16384
const abortable=(promise,signal)=>new Promise((resolve,reject)=>{
  const stop=()=>reject(deny())
  signal.addEventListener('abort',stop,{once:true})
  Promise.resolve(promise).then(resolve,reject).finally(()=>signal.removeEventListener('abort',stop))
  if(signal.aborted)stop()
})
const configHash=sha(JSON.stringify(['kouwen-first-rc4-text-v1',ROW,PKG,APPLY,PREPARE,SELECTION,
  PROVIDER,MODEL,'off',FIRST_ENDPOINT,'no-session','inline-image-unsupported']))

// Only public nonsecret registry/service identity. Never inspect any entry
// configuration, credential reference, resolved authorization, or header value.
export function loadOfficialFirstServices(ctx){
  const llm=ctx.get('llm'),selection=ctx.get('agentDefaultModel'),
    auth=ctx.get('deepseekAuth'),loader=ctx.get('loader')
  if(!llm||typeof llm.prepareCall!=='function'||typeof llm.listProviders!=='function'||
     typeof llm.listConfigurableProviders!=='function'||
     !selection||typeof selection.currentSelection!=='function'||
     !auth||typeof auth.candidates!=='function'||typeof auth.routeKind!=='function'||
     !loader||typeof loader.entries!=='function'||typeof loader.resolve!=='function')throw deny()
  const method=(service,key,hash)=>sha(Function.prototype.toString.call(raw(service)[key]))===hash
  if(!method(llm,'prepareCall',PREPARE)||!method(selection,'currentSelection',SELECTION))throw deny()
  const entries=[...loader.entries()].filter(e=>e.options?.id===ROW&&e.options?.name===PKG)
  if(entries.length!==1)throw deny()
  const entry=entries[0],ns=entry.moduleNamespace,fiber=entry.fiber,id=entry.id
  if(entry.disabled!==false||!fiber||typeof id!=='string'||Object.prototype.toString.call(ns)!=='[object Module]'||
     ns.name!==ROW||typeof ns.apply!=='function'||sha(Function.prototype.toString.call(ns.apply))!==APPLY)throw deny()
  const current=()=>{
    try{
      const e=loader.resolve(id),s=selection.currentSelection()
      const rows=llm.listProviders().filter(p=>p.id===PROVIDER)
      const declared=llm.listConfigurableProviders().filter(p=>p.provider===PROVIDER)
      return raw(e)===raw(entry)&&e.options?.id===ROW&&e.options?.name===PKG&&
        e.disabled===false&&e.fiber===fiber&&e.moduleNamespace===ns&&
        raw(ctx.get('llm'))===raw(llm)&&raw(ctx.get('agentDefaultModel'))===raw(selection)&&
        raw(ctx.get('deepseekAuth'))===raw(auth)&&raw(ctx.get('loader'))===raw(loader)&&
        rows.length===1&&declared.length===1&&declared[0].settingsNs===ROW&&
        method(llm,'prepareCall',PREPARE)&&method(selection,'currentSelection',SELECTION)&&s?.provider===PROVIDER&&s.model===MODEL&&s.reasoningEffort==='off'&&
        auth.routeKind(PROVIDER)==='api-key'
    }catch{return false}
  }
  const candidate=()=>{
    if(!current())throw deny()
    const cs=auth.candidates({consumer:ROW,accepts:['api-key'],billing:'api-key',
      destination:{url:FIRST_ENDPOINT}})
    if(!Array.isArray(cs)||cs.length!==1||cs[0]?.kind!=='api-key'||
       cs[0].endpoint!==FIRST_ENDPOINT||'unresolved' in cs[0]||
       typeof cs[0].configured!=='function')throw deny()
    return cs[0]
  }
  const configured=async signal=>{
    signal.throwIfAborted()
    const c=candidate()
    if(await abortable(c.configured(),signal)!==true)throw deny()
    signal.throwIfAborted();candidate() // recheck identity/current exact destination
    return true
  }
  if(!current())throw deny()
  const recipientCurrent=()=>{try{candidate();return true}catch{return false}}
  return {llm,entry,current:recipientCurrent,configured}
}

// One reservation per original service per carrier, no automatic retries.
// The trusted parent must bind current() to actual owner/pair/profile/grant,
// exact task/request/revision and deadline, not a constant true. In absence
// of that carrier, no native mic activation may advertise readiness.
export function createOfficialFirstProvider(ctx,fence){
  const services=loadOfficialFirstServices(ctx)
  if(!fence||typeof fence.firstStream!=='function'||fence.intact()!==true||carriers.has(raw(services.llm)))throw deny()
  let closed=false,active=null
  const release=controller=>{
    if(active===controller)active=null
    if(closed&&active===null)carriers.delete(raw(services.llm))
  }
  const providerCurrent=()=>!closed&&services.current()&&fence.intact()===true
  const retire=()=>{active?.abort()}
  // All nonsecret setting/credential/provider-generation changes retire the
  // short request. No live task is fabricated; callers own receipt/authority.
  const changes=['loader/volatile-update','loader/partial-dispose','llm/adapters-updated',
    'credentials/reference-updated','credentials/record-updated']
  const dispose=[]
  try{
    if(typeof ctx.on!=='function')throw deny()
    for(const event of changes){
      const off=ctx.on(event,retire,{global:true})
      if(typeof off!=='function')throw deny()
      dispose.push(off)
    }
  }catch(e){for(const off of dispose.reverse())off();throw e}
  const describe=async signal=>{
    try{
      if(!(signal instanceof AbortSignal)||!providerCurrent())return null
      await services.configured(signal)
      if(!providerCurrent())return null
      return Object.freeze({provider:PROVIDER,model:MODEL,reasoningEffort:'off',
        endpoint:FIRST_ENDPOINT,configuration:configHash,text:true,inlineImage:false})
    }catch{return null}
  }
  async function reserve({configuration,signal,current,wantFrame,maxTokens}={}){
    const ownerCurrent=()=>{try{return current()===true}catch{return false}}
    if(configuration!==configHash||!(signal instanceof AbortSignal)||signal.aborted||
       typeof current!=='function'||wantFrame!==false||!validCap(maxTokens)||
       active!==null||!providerCurrent()||!ownerCurrent())return null
    const controller=new AbortController()
    active=controller
    // Preserve busy until iterator teardown, not merely cancellation.
    const live=AbortSignal.any([signal,controller.signal])
    const mine=()=>active===controller&&providerCurrent()&&!live.aborted&&ownerCurrent()
    let entered=false,started=false,retired=false
    const cancel=()=>{
      retired=true;controller.abort()
      if(!started)release(controller)
    }
    try{
      if(await describe(live)===null||!mine())throw deny()
    }catch{cancel();return null}
    const abortUnused=()=>{if(!started)cancel()}
    live.addEventListener('abort',abortUnused,{once:true})
    if(live.aborted){cancel();return null}
    // Consume synchronously, before exposing the generator to the caller.
    const stream=({system,text,frame}={})=>{
      if(entered)throw deny()
      if(retired||!mine()||frame!==null||!bounded(system,32768)||!bounded(text,16384)){
        cancel();throw deny()
      }
      entered=true
      const run=async function*(){
        try{
          // prepareCall may use original provider's own /models catalog
          // metadata (no task text/frame). Never run it for readiness.
          if(!mine())throw deny()
          await services.configured(live)
          if(!mine())throw deny()
          const prepared=await services.llm.prepareCall({provider:PROVIDER,model:MODEL,
            reasoningEffort:'off',maxTokens},live)
          if(!mine()||!exact(prepared?.config,['provider','model','reasoningEffort','maxTokens'])||
             prepared.config.provider!==PROVIDER||prepared.config.model!==MODEL||
             prepared.config.reasoningEffort!=='off'||prepared.config.maxTokens!==maxTokens||
             !prepared.inputModalities?.includes('text')||typeof prepared.stream!=='function')throw deny()
          await services.configured(live)
          if(!mine())throw deny()
          const stream=fence.firstStream({system,text,maxTokens,signal:live,current:mine},
            scopedSignal=>prepared.stream({...prepared.config,system,messages:[
              {role:'user',content:[{type:'text',text}]}
            ],signal:scopedSignal}))
          // Provisional text only. A valid complete terminal (untruncated
          // stop, no other blocks/tools) is required for the owner's receipt.
          let block=null,index=0,usage=false,finished=false,total=0
          for await(const chunk of stream){
            if(!mine()||finished)throw deny()
            switch(chunk?.type){
            case 'block-start':
              if(block!==null||usage||chunk.index!==index||index>=8||chunk.blockType!=='text')throw deny()
              block='';break
            case 'text-delta':
              if(block===null||chunk.index!==index||typeof chunk.text!=='string'||
                 chunk.text.includes('\0')||/[\p{Cs}]/u.test(chunk.text))throw deny()
              total+=Buffer.byteLength(chunk.text)
              if(total>16384)throw deny()
              block+=chunk.text
              if(chunk.text.length)yield Object.freeze({kind:'delta',text:chunk.text})
              break
            case 'block-end':
              if(block===null||chunk.index!==index||chunk.block?.type!=='text'||chunk.block.text!==block)throw deny()
              block=null;index++;break
            case 'usage':
              if(block!==null||usage||index===0)throw deny()
              usage=true;break
            case 'finish':
              if(block!==null||!usage||!total||chunk.reason?.kind!=='stop')throw deny()
              finished=true;break
            default:throw deny()
            }
          }
          if(!mine()||!finished)throw deny()
          yield Object.freeze({kind:'finish',reason:'stop'})
        }catch{throw deny()}finally{
          retired=true;live.removeEventListener('abort',abortUnused);controller.abort()
          release(controller)
        }
      }
      // Creating a stream consumes the reservation; returning before first
      // next still retires it explicitly (async generator finally alone
      // cannot run before its first next).
      const iterator=run()
      return {
        [Symbol.asyncIterator](){return this},
        next(){if(!started){if(!mine()){cancel();throw deny()}started=true;live.removeEventListener('abort',abortUnused)}return iterator.next()},
        async return(){cancel();try{return await iterator.return()}finally{if(!started)release(controller)}}
      }
    }
    return Object.freeze({stream,cancel})
  }
  function close(){
    if(closed)return
    closed=true;retire();for(const off of dispose.reverse())off()
    if(active===null)carriers.delete(raw(services.llm))
  }
  carriers.add(raw(services.llm))
  return Object.freeze({describe,reserve,close})
}
