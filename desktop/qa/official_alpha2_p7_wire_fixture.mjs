// MIT. Actual published alpha.2 Desktop Cordis/extension registry, extracted
// from the full verified official AppImage by the operator. Test only: a
// synthetic request and in-process fetch substitute, never an actual model,
// session, network destination, profile, application or device.
import assert from 'node:assert/strict'
import {readFile,realpath} from 'node:fs/promises'
import {createHash} from 'node:crypto'
import {isAbsolute,join} from 'node:path'
import {pathToFileURL} from 'node:url'
import {addLease,grant,retire,PROVIDER,MODEL,PERSONA} from '../../packages/dsh-companion-bridge/contract.mjs'
import {installWireFence} from '../../packages/dsh-companion-bridge/wire-fence.mjs'

const root=process.argv[2]
assert.equal(process.argv.length,3);assert.ok(isAbsolute(root)&&await realpath(root)===root)
async function verified(name,checksum){
  const filename=join(root,'@deepseek-ai',name,'lib/index.js')
  assert.equal(await realpath(filename),filename)
  assert.equal(createHash('sha256').update(await readFile(filename)).digest('hex'),checksum)
  return pathToFileURL(filename).href
}
const core=await verified('cordis','5941791d9e44c93c53f8a41c69401cf9fe34298dbec47cf0e4144df944f99853')
const extensions=await verified('dsh-deepseek-llm-api-extensions','e12c1a084922d24512df1701331193d25fcceb084b66d06962fb060ae9e80a05')
const {Context}=await import(core)
const {default:Registry}=await import(extensions)
const ctx=new Context()
const endpoint='http://127.0.0.1:9/v1/messages',text='synthetic scope only'
const initialFetch=globalThis.fetch
let posts=0,foreign=0,ownedExtensionCalls=0,secondDenied=false,stopDenied=false,fence
const fake=async (url,init)=>{
  assert.equal(url,endpoint);assert.equal(init.method,'POST');assert.equal(init.signal.aborted,false)
  posts++;assert.equal(posts,1)
  return {ok:true}
}
globalThis.fetch=fake
const controller=new AbortController()
const rawGrant={nonce:'1'.repeat(64),taskId:'2'.repeat(32),requestId:'3'.repeat(24),revision:1,
  expiresAtMs:Date.now()+30000,goalHash:createHash('sha256').update(text).digest('hex'),
  provider:PROVIDER,model:MODEL,maxTokens:1024,reasoningEffort:'off'}
const lease=addLease('session-'+'4'.repeat(32),grant(rawGrant),text,async()=>true)
lease.ready=lease.accepted=true;lease.prepared=1;lease.signal=controller.signal
const body={model:MODEL,stream:true,max_tokens:1024,thinking:{type:'disabled'},system:PERSONA,
  messages:[{role:'user',content:[{type:'text',text}]}]}
const request={sessionId:lease.id,provider:PROVIDER,model:MODEL,maxTokens:1024,reasoningEffort:'off',
  signal:controller.signal,toolHistory:{tools:[],updates:[]},messages:body.messages}
try{
  await ctx.plugin(Registry).await()
  await ctx.plugin({inject:['deepseekLlmApiExtensions'],apply(c){
    c.deepseekLlmApiExtensions.register('fixture_only',{async prepare(r){
      if(r.sessionId===lease.id)ownedExtensionCalls++;else foreign++
      return {value:'synthetic field'}
    }})
    c.deepseekLlmApiExtensions.registerHeader('x-deepseek-harness-fixture-only',{value:()=> 'synthetic header'})
  }}).await()
  const view=ctx.deepseekLlmApiExtensions,raw=view[Symbol.for('cordis.original')]
  assert.ok(raw);assert.notEqual(view.prepare,view.prepare)
  const descriptors=['prepare','headers'].map(k=>Object.getOwnPropertyDescriptor(raw,k))
  const before=await view.prepare({sessionId:'foreign',signal:controller.signal})
  assert.equal(before.fields.fixture_only,'synthetic field')
  assert.equal(view.headers({sessionId:'foreign'})['x-deepseek-harness-fixture-only'],'synthetic header')
  fence=installWireFence(ctx,endpoint);assert.equal(fence.intact(),true)
  const after=await ctx.deepseekLlmApiExtensions.prepare({sessionId:'foreign',signal:controller.signal})
  assert.equal(after.fields.fixture_only,'synthetic field')
  assert.equal(ctx.deepseekLlmApiExtensions.headers({sessionId:'foreign'})['x-deepseek-harness-fixture-only'],'synthetic header')
  async function* source(){
    const req={sessionId:lease.id,hostname:'127.0.0.1',body,signal:controller.signal}
    assert.deepEqual((await ctx.deepseekLlmApiExtensions.prepare(req)).fields,{})
    assert.deepEqual(ctx.deepseekLlmApiExtensions.headers(req),{})
    const init={method:'POST',redirect:'error',signal:controller.signal,body:JSON.stringify(body),
      headers:{'content-type':'application/json',accept:'text/event-stream','anthropic-version':'2023-06-01',
        'x-deepseek-harness-session-id':lease.id,'x-api-key':'synthetic-only'}}
    await globalThis.fetch(endpoint,init)
    await assert.rejects(async()=>globalThis.fetch(endpoint,init));secondDenied=true
    yield true
    retire(lease);controller.abort()
    await assert.rejects(async()=>globalThis.fetch(endpoint,init));stopDenied=true
  }
  const it=fence.dispatch(lease,request,()=>source())
  assert.deepEqual(await it.next(),{value:true,done:false})
  assert.deepEqual(await it.next(),{value:undefined,done:true})
  assert.equal(posts,1);assert.equal(lease.posts,1);assert.equal(foreign,2)
  assert.equal(ownedExtensionCalls,0);assert.ok(secondDenied&&stopDenied)
  fence.dispose();fence=null
  assert.equal(globalThis.fetch,fake)
  assert.deepEqual(['prepare','headers'].map(k=>Object.getOwnPropertyDescriptor(raw,k)),descriptors)
  console.log(JSON.stringify({actualAlpha2Cordis:true,actualAlpha2Registry:true,oneOwnedSyntheticPost:posts,
    sameBody:true,unrelatedOriginal:true,secondDenied,stopDenied,exactRestore:true,actualModel:0,realProvider:0,device:0}))
}finally{
  fence?.dispose();globalThis.fetch=initialFetch;await ctx.fiber.dispose()
}
