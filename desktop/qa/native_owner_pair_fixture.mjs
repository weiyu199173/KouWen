// Owned paired loopback software fixture. No official Desktop app, real
// credential, model, device, external fetch, workspace or D Session launch.
import {join} from 'node:path'
import {lstatSync} from 'node:fs'
import assert from 'node:assert/strict'
import {Context} from '../../packages/xk-agent/node_modules/@deepseek-ai/cordis/lib/index.js'
import {LlmRuntime} from '../../packages/xk-agent/node_modules/@deepseek-ai/dsh-llm/lib/index.js'
import {AgentDefaultModelConfig} from '../../packages/xk-agent/node_modules/@deepseek-ai/dsh-agent-default-model/lib/index.js'
import {DeepSeekAdapter,resolveAdapterOptions} from '../../packages/xk-agent/node_modules/@deepseek-ai/dsh-llm-deepseek/lib/index.js'
import * as official from '../../packages/xk-agent/node_modules/@deepseek-ai/dsh-llm-deepseek-api-key/lib/index.js'
import {installWireFence} from '../../packages/dsh-companion-bridge/wire-fence.mjs'
import {createNativeOwnerLane,readOwnerGrant} from '../../packages/dsh-companion-bridge/native-owner-bridge.mjs'
const root=process.argv[2],secret=process.env.KOUWEN_OWNER_FIXTURE_SECRET
delete process.env.KOUWEN_OWNER_FIXTURE_SECRET
const endpoint='https://api.deepseek.com/anthropic/v1/messages'
const runtime=new Context()
runtime.plugin(LlmRuntime);await runtime.start?.()
const llm=runtime.llm
globalThis.fetch=async(url,init)=>{
  // Replacement is owned in-memory fixture, never forwards to real fetch.
  assert.equal(url,endpoint)
  assert.equal(init.method,'POST')
  const b=JSON.parse(init.body)
  assert.equal(b.model,'deepseek-flash');assert.equal(b.system,'synthetic route contract')
  assert.equal(JSON.parse(b.messages[0].content[0].text).utterance,'synthetic final')
  const frames=[
    {type:'message_start',message:{id:'fixture',type:'message',role:'assistant',content:[],model:'deepseek-flash',stop_reason:null,stop_sequence:null,usage:{input_tokens:3,output_tokens:0}}},
    {type:'content_block_start',index:0,content_block:{type:'text',text:''}},
    {type:'content_block_delta',index:0,delta:{type:'text_delta',text:'synthetic result'}},
    {type:'content_block_stop',index:0},
    {type:'message_delta',delta:{stop_reason:'end_turn',stop_sequence:null},usage:{output_tokens:2}},
    {type:'message_stop'}]
  return new Response(frames.map(x=>'data: '+JSON.stringify(x)+'\n\n').join(''),{headers:{'content-type':'text/event-stream'}})
}
const extension={prepare:async()=>{throw Error('unexpected extension')},headers:()=>{throw Error('unexpected headers')}}
const auth={routeKind:()=> 'api-key',candidates:()=>[{kind:'api-key',endpoint,configured:async()=>true}]}
const selection=Object.create(AgentDefaultModelConfig.prototype)
selection.config={provider:{get:()=> 'deepseek-official'},model:{get:()=> 'deepseek-flash'},reasoningEffort:{get:()=> 'off'}}
const row={options:{id:'llm-deepseek-api-key',name:'@deepseek-ai/dsh-llm-deepseek-api-key'},id:'row',
  disabled:false,fiber:{},moduleNamespace:official}
const loader={entries:()=>[row],resolve:()=>row}
const ctx={get:k=>({llm,agentDefaultModel:selection,deepseekAuth:auth,loader})[k],
  deepseekLlmApiExtensions:extension,on(){return()=>{}}}
const options=resolveAdapterOptions({thinking:'disabled'})
const adapter=new DeepSeekAdapter({providerName:'DeepSeek API',options:()=>options,
  connect:async()=>options,resolveAuth:async()=>({headers:{'x-api-key':'fixture-only'}}),
  resolveUserId:()=> 'fixture',prepareExtensions:r=>extension.prepare(r),resolveHeaders:r=>extension.headers(r)})
runtime.effect(()=>llm.registerAdapter(['deepseek-official'],adapter))
runtime.effect(()=>llm.registerConfigurableProviders([{provider:'deepseek-official',displayName:'DeepSeek API',settingsNs:'llm-deepseek-api-key',settingsPath:[]}]))
const fence=installWireFence(ctx,endpoint),consumed=new Set()
const lane=createNativeOwnerLane(ctx,fence,{secret,consume:g=>{
  if(consumed.has(g.nonce))return false;consumed.add(g.nonce);return true},wake:()=>poll()})
function poll(){
  if(lane.busy())return
  try{
    const path=join(root,'bridge.sock'),s=lstatSync(path)
    if(!s.isSocket()||s.uid!==process.getuid()||(s.mode&0o777)!==0o600)return
    const g=readOwnerGrant(join(root,'grant.json'),secret)
    if(g)lane.accept(g,path)
  }catch{}
}
const timer=setInterval(poll,10)
process.on('SIGTERM',()=>{clearInterval(timer);lane.close();fence.dispose();process.exit(0)})
