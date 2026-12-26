// Actual published official alpha.2 LlmRuntime/Cordis prepared-call/stream,
// synthetic explicit selected model preference and model chunks. No Agent,
// Session, external network, child, application, account or user data.
import assert from 'node:assert/strict'
import {createRequire,syncBuiltinESMExports} from 'node:module'
import {pathToFileURL} from 'node:url'
import {join} from 'node:path'
import {readFileSync,realpathSync,mkdtempSync,copyFileSync,symlinkSync,rmSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {createHash} from 'node:crypto'
import {createIndependentRootModel} from './independent-root-model.mjs'
const [fixture]=process.argv.slice(2)
assert.ok(fixture&&realpathSync(fixture)===fixture)
const req=createRequire(join(fixture,'package.json'))
const lock=JSON.parse(readFileSync(join(fixture,'package-lock.json'),'utf8'))
assert.equal(Object.keys(lock.packages).length-1,12)
for(const [path,p] of Object.entries(lock.packages))if(path){
  assert.ok(p.integrity?.startsWith('sha512-')&&p.resolved?.startsWith('https://registry.npmjs.org/'))
  assert.equal(JSON.parse(readFileSync(join(fixture,path,'package.json'),'utf8')).version,p.version)
}
const sha=path=>createHash('sha256').update(readFileSync(join(fixture,'node_modules',path))).digest('hex')
assert.equal(sha('@deepseek-ai/dsh-llm/lib/index.js'),'b23434626938745477f239bec0910eacf9fc935853a08340fd0f5ba4014a9614')
assert.equal(sha('@deepseek-ai/cordis/lib/index.js'),'5941791d9e44c93c53f8a41c69401cf9fe34298dbec47cf0e4144df944f99853')
let external=0
const deny=()=>{external++;throw Error('isolated model software fixture denies external operations')}
const net=req('node:net'),dns=req('node:dns'),tls=req('node:tls'),dgram=req('node:dgram'),cp=req('node:child_process')
net.Socket.prototype.connect=deny;net.createConnection=deny;net.connect=deny;net.Server.prototype.listen=deny;tls.connect=deny;dgram.createSocket=deny
for(const k of Object.keys(dns))if((k==='lookup'||k==='lookupService'||k.startsWith('resolve')||k==='reverse')&&typeof dns[k]==='function')dns[k]=deny
for(const k of Object.keys(dns.promises))if((k==='lookup'||k==='lookupService'||k.startsWith('resolve')||k==='reverse')&&typeof dns.promises[k]==='function')dns.promises[k]=deny
for(const k of ['spawn','spawnSync','exec','execSync','execFile','execFileSync','fork'])cp[k]=deny
globalThis.fetch=deny;syncBuiltinESMExports()
const load=async n=>import(pathToFileURL(req.resolve(n)))
const {Context}=await load('@deepseek-ai/cordis')
const {default:LlmRuntime,LlmAdapter}=await load('@deepseek-ai/dsh-llm')
const ctx=new Context(),owner={}
let selected={provider:'fictional-a',model:'fictional-model-a',reasoningEffort:'high'}
const observed=[],resolutions=[]
let active=null,adapter=null,failMode=false,retireMode=false,current=true
let persona={enabled:true,assistantName:'虚构星球',userAddress:'虚构称呼',style:'warm'},personality
// The actual candidate module, copied byte-identically to an isolated
// loader directory, reads fictional official configuration-shaped refs.
// Earlier fixture separately proves real official persisted ConfigForms.
const personalityTmp=mkdtempSync(join(tmpdir(),'kw-root-personality-'))
copyFileSync(new URL('../dsh-personality/index.mjs',import.meta.url),join(personalityTmp,'index.mjs'))
symlinkSync(join(fixture,'node_modules'),join(personalityTmp,'node_modules'),'dir')
const personalityPlugin=await import(pathToFileURL(join(personalityTmp,'index.mjs')))
const config=Object.fromEntries(Object.keys(persona).map(k=>[k,{get:()=>persona[k]}]))
personalityPlugin.apply({effect:()=>{},provide:(k,v)=>{assert.equal(k,'kouwenPersonality');personality=v}},config)
assert.equal(personality.forRoot({current:()=>false,signal:new AbortController().signal}),null)
try{
  await ctx.plugin(LlmRuntime)
  // Actual installed official DefaultModel reads these fields in its normal
  // profile; this fixture deliberately provides only a synthetic selection
  // instead of booting the complete official App/profile/Agent services.
  ctx.provide('agentDefaultModel',{currentSelection:()=>({...selected})})
  ctx.provide('kouwenPersonality',personality)
  class FictionalAdapter extends LlmAdapter{
    async resolveModel(provider,model){resolutions.push([provider,model]);return {
      provider,id:model,name:model,defaultMaxTokens:4096,reasoning:{efforts:[{id:'high',name:'High'},{id:'medium',name:'Medium'}],defaultEffort:'high'}
    }}
    async *stream(req){
      assert.equal(req.provider,selected.provider);assert.equal(req.model,selected.model)
      assert.equal(req.reasoningEffort,selected.reasoningEffort);assert.equal(req.maxTokens,4096)
      assert.equal(req.sessionId,undefined);assert.equal(req.toolHistory,undefined);assert.deepEqual(req.tools,[])
      assert.equal(req.messages.length,1);assert.equal(req.messages[0].role,'user');assert.equal(req.messages[0].id,undefined);assert.equal(req.messages[0].source,undefined)
      assert.deepEqual(JSON.parse(req.messages[0].content[0].text),active.payload)
      if(persona.enabled){assert.ok(req.system.includes(persona.assistantName));assert.ok(req.system.includes(persona.userAddress));assert.ok(req.system.includes('permissions'))}
      else assert.ok(!req.system.includes('虚构称呼'))
      observed.push({provider:req.provider,model:req.model,effort:req.reasoningEffort,maxTokens:req.maxTokens})
      yield {type:'block-start',index:0,blockType:'reasoning'}
      yield {type:'reasoning-delta',index:0,text:'fictional reasoning not delivered'}
      yield {type:'block-end',index:0,block:{type:'reasoning',text:'fictional reasoning not delivered'}}
      const reply=failMode?'{"kind":"delegate"':active.payload.schedule?'{"kind":"schedule","title":"虚构计划","goal":"虚构文本","at":"2030-12-26T08:00:00.000Z"}':'{"kind":"reply","message":"虚构独立答复"}'
      if(active.payload.schedule)assert.ok(req.system.includes('A proposal never creates a schedule'))
      yield {type:'block-start',index:1,blockType:'text'}
      yield {type:'text-delta',index:1,text:reply}
      if(retireMode)current=false
      yield {type:'block-end',index:1,block:{type:'text',text:reply}}
      yield {type:'finish',reason:{kind:failMode?'max-tokens':'stop'}}
    }
  }
  ctx.llm.registerAdapter(['fictional-a','fictional-b'],new FictionalAdapter())
  adapter=createIndependentRootModel(ctx,{owner,verifyCurrentInput:r=>r===active,current:r=>current&&r===active})
  assert.ok(adapter);assert.equal(ctx.get('agents'),undefined);assert.equal(ctx.get('sessions'),undefined)
  const one=n=>({requestId:n.toString(16).padStart(24,'0'),payload:{text:'虚构明确用户输入',history:[],task:null}})
  active=one(1);assert.equal((await adapter.run({},active,new AbortController().signal)).status,'not_admitted')
  assert.equal(observed.length,0)
  let r=await adapter.run(owner,active,new AbortController().signal)
  assert.deepEqual(r,{kind:'root-model-text',status:'completed',text:'{"kind":"reply","message":"虚构独立答复"}'})
  assert.equal((await adapter.run(owner,active,new AbortController().signal)).status,'not_admitted')
  persona={...persona,assistantName:'虚构新星',style:'formal'}
  selected={provider:'fictional-b',model:'fictional-model-b',reasoningEffort:'medium'}
  active=one(2);r=await adapter.run(owner,active,new AbortController().signal);assert.equal(r.status,'completed')
  persona={...persona,enabled:false}
  active=one(3);failMode=true;r=await adapter.run(owner,active,new AbortController().signal);assert.deepEqual(r,{kind:'root-model-text',status:'unknown'})
  active=one(4);failMode=false;retireMode=true;r=await adapter.run(owner,active,new AbortController().signal);assert.deepEqual(r,{kind:'root-model-text',status:'unknown'})
  current=true;retireMode=false;active=one(5)
  active.payload.schedule={nowUtc:'2030-12-25T08:00:00.000Z',timeZone:'Asia/Shanghai'}
  r=await adapter.run(owner,active,new AbortController().signal)
  assert.equal(JSON.parse(r.text).kind,'schedule');assert.equal(r.status,'completed')
  assert.equal(observed.length,5);assert.equal(observed[0].provider,'fictional-a');assert.equal(observed[1].provider,'fictional-b')
  assert.equal(observed[1].effort,'medium');assert.equal(external,0);assert.equal(ctx.get('agents'),undefined);assert.equal(ctx.get('sessions'),undefined)
  console.log(JSON.stringify({actualOfficialAlpha2LlmRuntime:true,actualCordisAlpha4:true,actualPrepareCallAndStream:true,
    selectedRouteAndEffortPreserved:true,officialAdapterDefaultTokensPreserved:true,noSessionOrAgentService:true,
    syntheticModelStreams:observed.length,routeChangeBetweenRequests:true,exactOwnerReplayDenied:true,
    staleAndNonStopUnknown:true,rawReasoningNotReturned:true,actualPersonalityRootSection:true,changedSettingNextTurn:true,disabledSettingOmitted:true,actualScheduleProposalOnly:true,external:0,actualApp:false,actualProviderNetwork:false}))
}finally{adapter?.close();await ctx.fiber.dispose();rmSync(personalityTmp,{recursive:true,force:true})}
