// Public rc.4 actual account status method, synthetic nonsecret route data.
// No real account/configuration, model, network or credential resolution.
import assert from 'node:assert/strict'
import * as plugin from '../../xk-agent/node_modules/@deepseek-ai/dsh-llm-deepseek-account/lib/index.js'
import * as accountNs from '../../xk-agent/node_modules/@deepseek-ai/dsh-deepseek-account/lib/index.js'
import {AgentDefaultModelConfig} from '../../xk-agent/node_modules/@deepseek-ai/dsh-agent-default-model/lib/index.js'
import {openOfficialDshReceiver,describeOfficialDshReceiver,DSH_MESSAGES_ENDPOINT} from '../official-dsh-receiver.mjs'
let stored=true,readCount=0,model='deepseek-v4-pro',effort='max',route='deepseek-account'
const config={baseURL:'https://api.deepseek.com/anthropic',thinking:'enabled',reasoningEffort:'high'}
const accountConfig={inferenceOrigin:'https://api.deepseek.com',platformOrigin:'https://platform.deepseek.com',
  harnessOrigin:'https://harness.deepseek.com',allowLoopbackHttp:false,rewriteBrowserOrigin:false}
for(const c of [config,accountConfig])for(const k of ['requestHeaders','accountRequestHeaders','apiKey','reference','key'])
  Object.defineProperty(c,k,{get(){assert.fail('Never read credential config')}})
const fiberOf=effectiveConfig=>{const f={state:2,effectiveConfig,ctx:{get:()=>null}};f.ctx.fiber=f;return f}
const entry={options:{id:'llm-deepseek-account',name:'@deepseek-ai/dsh-llm-deepseek-account'},id:'provider',disabled:false,moduleNamespace:plugin,fiber:fiberOf(config)}
const accountEntry={options:{name:'@deepseek-ai/dsh-deepseek-account'},id:'account',disabled:false,moduleNamespace:accountNs,fiber:fiberOf(accountConfig)}
const llm={listProviders:()=>[{id:'deepseek-account'}],listConfigurableProviders:()=>[{provider:'deepseek-account',settingsNs:'llm-deepseek-account'}]}
const selection=Object.create(AgentDefaultModelConfig.prototype)
selection.config={provider:{get:()=>route},model:{get:()=>model},reasoningEffort:{get:()=>effort}}
const account=Object.create(accountNs.DeepSeekAccount.prototype)
// The real official getState method reads its own local storage internally.
// This is only its synthetic credential-store fixture (not production code).
Object.defineProperty(account,'ctx',{value:{credentials:{readRecord:async()=>{
  readCount++;return stored?{kind:'grant',payload:{version:1,token:'synthetic-value-only',issuer:'https://platform.deepseek.com'}}:undefined
}}}})
Object.defineProperty(account,'origin',{value:'https://platform.deepseek.com'})
for(const k of ['resolveRequestCredential','resolveToken','getPlatformSession'])
  Object.defineProperty(account,k,{get(){assert.fail('Never resolve account credential')}})
let endpoint=DSH_MESSAGES_ENDPOINT,unresolved=false
const auth={routeKind:p=>p==='deepseek-account'?'account':undefined,candidates:r=>{
  assert.equal(r.destination.url,DSH_MESSAGES_ENDPOINT);assert.deepEqual(r.accepts,['account']);assert.equal(r.billing,'account')
  const c={kind:'account',endpoint}
  if(unresolved)c.unresolved='connection'
  for(const k of ['configured','resolve','reference','headers','credentialHeaders'])
    Object.defineProperty(c,k,{get(){assert.fail('Never inspect account candidate credential methods')}})
  return [c]
}}
const loader={entries:()=>[entry,accountEntry],resolve:id=>id==='provider'?entry:accountEntry}
const ctx={get:k=>({llm,agentDefaultModel:selection,deepseekAuth:auth,deepseekAccount:account,loader})[k]}
const signal=new AbortController().signal
const witness=await openOfficialDshReceiver(ctx,signal)
assert.ok(witness);assert.equal(witness.descriptor.provider,'deepseek-account');assert.equal(readCount,1)
assert.equal(witness.descriptor.model,'deepseek-v4-pro');assert.equal(witness.descriptor.reasoningEffort,'max')
assert.equal(witness.descriptor.endpoint,DSH_MESSAGES_ENDPOINT);assert.equal(witness.current(),true)
stored=false;assert.equal(await describeOfficialDshReceiver(ctx,signal),null)
stored=true;assert.deepEqual(await describeOfficialDshReceiver(ctx,signal),witness.descriptor)
accountConfig.inferenceOrigin='https://example.invalid';assert.equal(witness.current(),false);assert.equal(await describeOfficialDshReceiver(ctx,signal),null)
accountConfig.inferenceOrigin='https://api.deepseek.com';accountConfig.rewriteBrowserOrigin=true
assert.equal(await describeOfficialDshReceiver(ctx,signal),null);accountConfig.rewriteBrowserOrigin=false
endpoint='https://api.deepseek.com/other';assert.equal(await describeOfficialDshReceiver(ctx,signal),null)
endpoint=DSH_MESSAGES_ENDPOINT;unresolved=true;assert.equal(await describeOfficialDshReceiver(ctx,signal),null)
unresolved=false;effort='high';const changed=await describeOfficialDshReceiver(ctx,signal)
assert.ok(changed);assert.notEqual(changed.configuration,witness.descriptor.configuration)
assert.equal(witness.current(),false)
route='deepseek-official';assert.equal(await describeOfficialDshReceiver(ctx,signal),null)
route='deepseek-account';accountEntry.disabled=true;assert.equal(await describeOfficialDshReceiver(ctx,signal),null)
console.log('independent official account receiver metadata fixture: PASS')
