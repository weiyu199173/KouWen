
import assert from 'node:assert/strict'
import {Context} from '../../xk-agent/node_modules/@deepseek-ai/cordis/lib/index.js'
import {AgentDefaultModelConfig} from '../../xk-agent/node_modules/@deepseek-ai/dsh-agent-default-model/lib/index.js'
import {LlmRuntime} from '../../xk-agent/node_modules/@deepseek-ai/dsh-llm/lib/index.js'
import {DeepSeekAdapter,resolveAdapterOptions} from '../../xk-agent/node_modules/@deepseek-ai/dsh-llm-deepseek/lib/index.js'
import * as official from '../../xk-agent/node_modules/@deepseek-ai/dsh-llm-deepseek-api-key/lib/index.js'
import {createOfficialFirstProvider,FIRST_ENDPOINT} from '../first-provider.mjs'
import {installWireFence} from '../wire-fence.mjs'
const runtime=new Context()
runtime.plugin(LlmRuntime)
await runtime.start?.()
const llm=runtime.llm
const messages=[
  {type:'message_start',message:{id:'synthetic',type:'message',role:'assistant',content:[],model:'deepseek-flash',stop_reason:null,stop_sequence:null,usage:{input_tokens:3,output_tokens:0}}},
  {type:'content_block_start',index:0,content_block:{type:'text',text:''}},
  {type:'content_block_delta',index:0,delta:{type:'text_delta',text:'synthetic decision'}},
  {type:'content_block_stop',index:0},
  {type:'message_delta',delta:{stop_reason:'end_turn',stop_sequence:null},usage:{output_tokens:2}},
  {type:'message_stop'}
]
const originalFetch=globalThis.fetch
let posts=0,mode='valid',posted
const enteredPost=()=>new Promise(resolve=>{posted=resolve})
globalThis.fetch=async(url,init)=>{
  assert.equal(url,FIRST_ENDPOINT)
  posts++;posted?.();posted=undefined
  const body=JSON.parse(init.body)
  assert.equal(body.model,'deepseek-flash')
  assert.equal(body.system,'trusted route contract')
  assert.deepEqual(body.messages,[{role:'user',content:[{type:'text',text:'synthetic final'}]}])
  assert.equal(body.thinking.type,'disabled')
  assert.equal(init.headers['x-deepseek-harness-session-id'],undefined)
  if(mode==='pending')return new Promise((resolve,reject)=>{
    if(init.signal.aborted)return reject(Error('synthetic abort'))
    init.signal.addEventListener('abort',()=>reject(Error('synthetic abort')),{once:true})
  })
  if(mode==='cut')return new Response(messages.slice(0,3).map(x=>'data: '+JSON.stringify(x)+'\n\n').join(''),{headers:{'content-type':'text/event-stream'}})
  return new Response(messages.map(x=>'data: '+JSON.stringify(x)+'\n\n').join(''),{headers:{'content-type':'text/event-stream'}})
}
const service={prepare:async()=>{throw Error('unexpected unscoped extension')},headers:()=>{throw Error('unexpected unscoped headers')}}
let selected={provider:'deepseek-official',model:'deepseek-flash',reasoningEffort:'off'}
let configured=true,recipient=FIRST_ENDPOINT
const auth={routeKind:()=> 'api-key',candidates:r=>{
  assert.deepEqual(r,{consumer:'llm-deepseek-api-key',accepts:['api-key'],billing:'api-key',destination:{url:FIRST_ENDPOINT}})
  const candidate={kind:'api-key',endpoint:recipient,configured:async()=>configured}
  for(const k of ['reference','resolve','headers'])Object.defineProperty(candidate,k,{get(){throw Error('never read credential reference/resolver')}})
  return [candidate]
}}
const row={options:{id:'llm-deepseek-api-key',name:'@deepseek-ai/dsh-llm-deepseek-api-key'},id:'row',disabled:false,fiber:{},moduleNamespace:official}
const loader={entries:()=>[row],resolve:id=>row}
const handlers=new Map()
const ctx={get(k){return {llm,agentDefaultModel:{},deepseekAuth:auth,loader}[k]},deepseekLlmApiExtensions:service,
  on(name,cb){handlers.set(name,cb);return()=>handlers.delete(name)}}
const selection=Object.create(AgentDefaultModelConfig.prototype)
selection.config={provider:{get:()=>selected.provider},model:{get:()=>selected.model},reasoningEffort:{get:()=>selected.reasoningEffort}}
ctx.get=k=>({llm,agentDefaultModel:selection,deepseekAuth:auth,loader}[k])
const connection=resolveAdapterOptions({thinking:'disabled'})
let preparations=0,credentialCalls=0
const adapter=new DeepSeekAdapter({
  providerName:'DeepSeek API',options:()=>connection,connect:async()=>{preparations++;return connection},
  resolveAuth:async()=>{credentialCalls++;return {headers:{'x-api-key':'synthetic-only-never-external'}}},
  resolveUserId:()=> 'synthetic',
  prepareExtensions:r=>service.prepare(r),resolveHeaders:r=>service.headers(r)
})
runtime.effect(()=>llm.registerAdapter(['deepseek-official'],adapter))
runtime.effect(()=>llm.registerConfigurableProviders([{provider:'deepseek-official',displayName:'DeepSeek API',settingsNs:'llm-deepseek-api-key',settingsPath:[]}]))
const fence=installWireFence(ctx,FIRST_ENDPOINT)
const carrier=createOfficialFirstProvider(ctx,fence)
const controller=new AbortController()
const d=await carrier.describe(controller.signal)
assert.equal(d.inlineImage,false);assert.equal(preparations,0);assert.equal(posts,0)
let current=true
const args={signal:controller.signal,current:()=>current,configuration:d.configuration,wantFrame:false,maxTokens:1024}
assert.equal(await carrier.reserve({...args,wantFrame:true}),null)
const r=await carrier.reserve(args);assert.ok(r)
assert.equal(await carrier.reserve(args),null)
const input={system:'trusted route contract',text:'synthetic final',frame:null}
const got=[]
for await(const e of r.stream(input))got.push(e)
assert.deepEqual(got,[{kind:'delta',text:'synthetic decision'},{kind:'finish',reason:'stop'}])
assert.equal(posts,1);assert.equal(preparations,1);assert.equal(credentialCalls,1)
assert.throws(()=>r.stream(input))
const r2=await carrier.reserve(args);assert.ok(r2)
current=false
assert.throws(()=>r2.stream(input))
current=true
assert.equal(posts,1)
const r3=await carrier.reserve(args);assert.ok(r3);mode='cut'
await assert.rejects(async()=>{for await(const _ of r3.stream(input)){}},/KOUWEN_FIRST_PROVIDER_DENIED/)
assert.equal(posts,2)
const r4=await carrier.reserve(args);assert.ok(r4)
handlers.get('credentials/record-updated')()
assert.throws(()=>r4.stream(input))
assert.equal(posts,2)
const r5=await carrier.reserve(args);assert.ok(r5)
assert.throws(()=>r5.stream({...input,frame:Buffer.from('not approved')}))
assert.equal(posts,2)
mode='pending'
const r6=await carrier.reserve(args);assert.ok(r6)
const seen=enteredPost()
const pending=assert.rejects(async()=>{for await(const _ of r6.stream(input)){}},/KOUWEN_FIRST_PROVIDER_DENIED/)
await seen
assert.equal(await carrier.reserve(args),null)
handlers.get('credentials/record-updated')()
await pending
assert.equal(posts,3)
mode='valid'
const r7=await carrier.reserve(args);assert.ok(r7)
recipient=FIRST_ENDPOINT+'/changed'
assert.throws(()=>r7.stream(input))
recipient=FIRST_ENDPOINT
assert.equal(posts,3)
const r8=await carrier.reserve(args);assert.ok(r8)
const unused=r8.stream(input);await unused.return()
const r9=await carrier.reserve(args);assert.ok(r9);r9.cancel()
assert.equal(posts,3)
configured=false;assert.equal(await carrier.describe(controller.signal),null)
configured=true;selected={...selected,model:'other'};assert.equal(await carrier.describe(controller.signal),null)
carrier.close()
selected={...selected,model:"deepseek-flash"}
const reopened=createOfficialFirstProvider(ctx,fence)
assert.ok(await reopened.describe(controller.signal))
assert.throws(()=>createOfficialFirstProvider(ctx,fence))
reopened.close()
assert.equal(posts,3);assert.equal(preparations,3);assert.equal(credentialCalls,3)
// Direct negative checks of the same fence: arbitrary new extension/file URL,
// alternate session, extra message, and two sends cannot reach transport.
const body={model:'deepseek-flash',stream:true,max_tokens:1024,thinking:{type:'disabled'},
  system:'trusted route contract',messages:[{role:'user',content:[{type:'text',text:'synthetic final'}]}]}
const wireRequest={system:body.system,text:'synthetic final',maxTokens:1024,
  signal:controller.signal,current:()=>true}
async function badWire(change){
  await assert.rejects(async()=>{
    for await(const _ of fence.firstStream(wireRequest,signal=>(async function*(){
      const request={hostname:'api.deepseek.com',body,signal}
      await service.prepare(request)
      assert.deepEqual(service.headers({signal}),{})
      const init={method:'POST',redirect:'error',signal,body:JSON.stringify(body),
        headers:{'content-type':'application/json',accept:'text/event-stream',
          'anthropic-version':'2023-06-01','x-api-key':'synthetic-only'}}
      await change(FIRST_ENDPOINT,init)
      yield {}
    })())){}
  },/KOUWEN_FIRST_WIRE_DENIED/)
}
await badWire((url,init)=>fetch(url.replace('/messages','/files'),init))
await badWire((url,init)=>fetch(url,{...init,body:JSON.stringify({...body,tools:[{}]})}))
await badWire((url,init)=>fetch(url,{...init,headers:{...init.headers,'x-deepseek-harness-session-id':'fake'}}))
assert.equal(posts,3)
await badWire(async(url,init)=>{await fetch(url,init);await fetch(url,init)})
assert.equal(posts,4)
fence.dispose();globalThis.fetch=originalFetch
console.log('official rc.4 first provider fixture: PASS (3 provider POST: completed, truncated, withdrawn; all unapproved wire attempts denied; second POST denied)')
