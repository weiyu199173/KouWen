import {rc1,fixtureModule,fixtureModuleUrl,fixtureWorkspace} from './official-fixture-runtime.mjs'
// Independent public official DSH receiver metadata, no real credential,
// model, configured app, or network. Effective config/status synthetic.
import assert from 'node:assert/strict'
const plugin=await fixtureModule('dsh-llm-deepseek-api-key')
const {AgentDefaultModelConfig}=await fixtureModule('dsh-agent-default-model')
import {openOfficialDshReceiver,describeOfficialDshReceiver,DSH_MESSAGES_ENDPOINT} from '../official-dsh-receiver.mjs'
let base='https://api.deepseek.com/anthropic',fallback=undefined,model='deepseek-v4-pro',effort='max',configured=true
const config={baseURL:{get:()=>base},thinking:{get:()=> 'enabled'},reasoningEffort:{get:()=> 'high'}}
for(const k of ['apiKeyEnv','reference','key'])Object.defineProperty(config,k,{get(){assert.fail('Never read credential config')}})
const fiber={state:2,effectiveConfig:config,ctx:{get:()=>({get:key=>{
  assert.equal(key,'DEEPSEEK_BASE_URL');return fallback===undefined?undefined:{value:fallback}
}})}}
fiber.ctx.fiber=fiber
const entry={options:{id:'llm-deepseek-api-key',name:'@deepseek-ai/dsh-llm-deepseek-api-key'},id:'provider',disabled:false,moduleNamespace:plugin,fiber}
const llm={listProviders:()=>[{id:'deepseek-official'}],listConfigurableProviders:()=>[{provider:'deepseek-official',settingsNs:'llm-deepseek-api-key'}]}
const selection=Object.create(AgentDefaultModelConfig.prototype)
selection.config={provider:{get:()=> 'deepseek-official'},model:{get:()=>model},reasoningEffort:{get:()=>effort}}
const auth={routeKind:()=> 'api-key',candidates:r=>{
  assert.equal(r.destination.url,DSH_MESSAGES_ENDPOINT)
  const c={kind:'api-key',endpoint:DSH_MESSAGES_ENDPOINT,configured:async()=>configured}
  for(const k of ['reference','resolve','headers'])Object.defineProperty(c,k,{get(){assert.fail('Never read authorization')}})
  return [c]
}}
const loader={entries:()=>[entry],resolve:()=>entry}
const ctx={get:k=>({llm,agentDefaultModel:selection,deepseekAuth:auth,loader})[k]}
const signal=new AbortController().signal
const witness=await openOfficialDshReceiver(ctx,signal)
assert.ok(witness);assert.equal(witness.descriptor.model,'deepseek-v4-pro')
assert.equal(witness.descriptor.reasoningEffort,'max');assert.equal(witness.descriptor.endpoint,DSH_MESSAGES_ENDPOINT)
assert.equal(witness.current(),true)
base='https://api.deepseek.com/other-path'
assert.equal(witness.current(),false);assert.equal(await describeOfficialDshReceiver(ctx,signal),null)
base=undefined;fallback='https://api.deepseek.com/anthropic/v1/'
assert.deepEqual(await describeOfficialDshReceiver(ctx,signal),witness.descriptor)
effort='low';const change=await describeOfficialDshReceiver(ctx,signal)
assert.notEqual(change.configuration,witness.descriptor.configuration)
assert.equal(change.reasoningEffort,'low')
model='deepseek-flash';assert.notEqual((await describeOfficialDshReceiver(ctx,signal)).configuration,change.configuration)
configured=false;assert.equal(await describeOfficialDshReceiver(ctx,signal),null)
console.log('independent official D receiver metadata fixture: PASS')
