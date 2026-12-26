// Actual official ConfigEditor + Settings + Loader/profile patch, scoped
// system-prompt registry, AgentLoop and original ordinaryTurn/official prompt.
// Provider chunks and workspace/create/follow/peer are software substitutes.
// Only temporary fictional profile; all external communications denied.
import assert from 'node:assert/strict'
import {createRequire,syncBuiltinESMExports} from 'node:module'
import {pathToFileURL} from 'node:url'
import {join} from 'node:path'
import {mkdtempSync,mkdirSync,writeFileSync,copyFileSync,symlinkSync,rmSync,readFileSync,realpathSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {createHash,createHmac} from 'node:crypto'
import {runInThisContext} from 'node:vm'

const [repo,fixture]=process.argv.slice(2)
assert.ok(repo&&fixture&&realpathSync(repo)===repo&&realpathSync(fixture)===fixture)
const tmp=realpathSync(mkdtempSync(join(tmpdir(),'kw-personality-only-')))
const home=join(tmp,'home'),dir=join(home,'profile'),module=join(tmp,'personality.mjs')
mkdirSync(home,{mode:0o700})
copyFileSync(join(repo,'packages/dsh-personality/index.mjs'),module)
symlinkSync(join(fixture,'node_modules'),join(tmp,'node_modules'))
process.env.HOME=home;process.env.DSH_HOME=home;process.env.XDG_CONFIG_HOME=home;process.env.XDG_DATA_HOME=home
const req=createRequire(join(fixture,'package.json')),load=async n=>import(pathToFileURL(req.resolve(n)))
let external=0
const deny=()=>{external++;throw Error('fictional fixture forbids external operations')}
const net=req('node:net'),tls=req('node:tls'),dns=req('node:dns'),dgram=req('node:dgram'),cp=req('node:child_process')
net.Socket.prototype.connect=deny;net.connect=deny;net.createConnection=deny;net.Server.prototype.listen=deny;tls.connect=deny;dgram.createSocket=deny
for(const k of Object.keys(dns))if((k==='lookup'||k==='lookupService'||k.startsWith('resolve')||k==='reverse')&&typeof dns[k]==='function')dns[k]=deny
for(const k of Object.keys(dns.promises))if((k==='lookup'||k==='lookupService'||k.startsWith('resolve')||k==='reverse')&&typeof dns.promises[k]==='function')dns.promises[k]=deny
for(const k of ['spawn','spawnSync','exec','execSync','execFile','execFileSync','fork'])cp[k]=deny
globalThis.fetch=deny;syncBuiltinESMExports()
const candidate=await import(pathToFileURL(module))
const {Context}=await load('@deepseek-ai/cordis')
const {default:Loader}=await load('@deepseek-ai/cordis-plugin-loader')
const {default:Settings}=await load('@deepseek-ai/dsh-settings')
const {default:Editor}=await load('@deepseek-ai/dsh-config-editor')
const {default:DefaultModel}=await load('@deepseek-ai/dsh-agent-default-model')
const {initProfile,mountRootInclude,readProfilePatches}=await load('@deepseek-ai/dsh-app-boot')
const {mountAgentLoopTestDependencies,mountAgentLoopTestHarness}=await load('@deepseek-ai/dsh-agent-loop-testkit')
const {LlmAdapter}=await load('@deepseek-ai/dsh-llm')
const {SessionController}=await load('@deepseek-ai/dsh-api-session-controller')
const {defineTool}=await load('@deepseek-ai/dsh-tools')
const {scopeOf}=await load('@deepseek-ai/dsh-scope')
const {SessionCommandController}=await import(pathToFileURL(join(fixture,'controller-src/commands.ts')))
const {ApiSessionAgentController}=await import(pathToFileURL(join(fixture,'controller-src/agent.ts')))
const {default:AttachmentStore}=await load('@deepseek-ai/dsh-attachment')
const {default:FileUploads}=await load('@deepseek-ai/dsh-client-file-upload')
const {ordinaryTurn,verifyOrdinaryGrant}=await import(pathToFileURL(join(repo,'packages/dsh-ordinary/index.mjs')))

const p1='fictional-provider-a',p2='fictional-provider-b',m1='fictional-model-a',m2='fictional-model-b'
const originalPrefix='Fictional existing official persona prefix.',originalSuffix='Fictional existing official persona suffix.'
const ns='kouwen-personality',secret='a'.repeat(64)
const hash=t=>createHash('sha256').update(t,'utf8').digest('hex')
let serial=0,ctx=null,requests=[],actual=[],disposers=[]
const profile={name:'test',startedBundles:['test-bundle'],dir,patchPath:join(dir,'cordis.patch.yml'),installAnchor:join(home,'package.json'),cwd:home,home,overlayPaths:[],telemetryDisabledEnv:undefined}
const descriptor=()=>ctx.settings.describe({redactSecrets:true}).find(x=>x.ns===ns)
const select=()=>ctx.agentDefaultModel.currentSelection()
const edits=async(v,r=descriptor().revision)=>ctx.settings.mutate(ns,Object.entries(v).map(([k,value])=>({op:'set',path:[k],value})),r)
const inspect=()=>ctx.get('kouwenPersonality')
try{
  initProfile(dir,['test-bundle'])
  const bundle=join(dir,'node_modules','test-bundle');mkdirSync(bundle,{recursive:true})
  writeFileSync(join(home,'package.json'),'{"name":"fixture-only"}\n')
  writeFileSync(join(bundle,'package.json'),JSON.stringify({name:'test-bundle',version:'1.0.0',dsh:{bundle:{patch:'cordis.patch.yml'}}}))
  writeFileSync(join(bundle,'cordis.patch.yml'),JSON.stringify([{insert:[
    {id:ns,name:'cordis:personality',config:{}},
    {id:'default-model',name:'cordis:model',config:{provider:p1,model:m1,reasoningEffort:'high'}}
  ]}]))
  writeFileSync(join(dir,'cordis.yml'),'[]\n')
  async function start(){
    ctx=new Context();ctx.baseUrl=pathToFileURL(home).href+'/'
    await mountAgentLoopTestDependencies(ctx,{systemPrompt:{personaPrefix:originalPrefix,personaSuffix:originalSuffix}})
    await ctx.plugin(Loader);ctx.provide('profileContext',profile)
    ctx.provide('appReady',{onReady:f=>{f();return()=>{}}})
    ctx.loader.builtins.personality=candidate;ctx.loader.builtins.model=DefaultModel
    await ctx.plugin(Editor);await ctx.plugin(Settings)
    await mountRootInclude(ctx,join(dir,'cordis.yml'),readProfilePatches('dsh',profile));await ctx.loader.await()
    const row=descriptor();assert.ok(row);assert.equal(row.autoGenerate,false);assert.ok(inspect())
    class Adapter extends LlmAdapter{
      async resolveModel(p,m){return {provider:p,id:m,name:m,defaultMaxTokens:4096,reasoning:{efforts:[{id:'high',name:'high'},{id:'medium',name:'medium'}],defaultEffort:'high'}}}
      async *stream(r){
        requests.push({sessionId:r.sessionId,provider:r.provider,model:r.model,effort:r.reasoningEffort,maxTokens:r.maxTokens,
          prompt:r.messages.filter(x=>x.role==='system').flatMap(x=>x.content.filter(b=>b.type==='text').map(b=>b.text)).join('\n'),
          tools:r.tools.map(x=>x.name)})
        const t='Fictional reply.'
        yield {type:'block-start',index:0,blockType:'text'};yield {type:'text-delta',index:0,text:t}
        yield {type:'block-end',index:0,block:{type:'text',text:t}};yield {type:'finish',reason:{kind:'stop'}}
      }
    }
    ctx.llm.registerAdapter([p1,p2],new Adapter())
    const h=await mountAgentLoopTestHarness(ctx)
    const attachments=Object.create(AttachmentStore.prototype),uploads=Object.assign(Object.create(FileUploads.prototype),{stagedFiles:new WeakMap()})
    const cc={effect:ctx.effect.bind(ctx),agents:ctx.agents,sessions:ctx.sessions,sessionProjections:ctx.sessionProjections,
      attachments,fileUploads:uploads,typertGateway:{getPendingRemoteEvents(){return []}},invocation:{peer:{principal:{kind:'owner'}}}}
    const api=new ApiSessionAgentController(cc),commands=new SessionCommandController(cc,api,home),receiver={ctx:cc,commands}
    const workspace={id:'fictional-workspace',sessionIds:[]}
    const controller={
      async create(r){try{
        assert.equal(r.agentPreset,'chat');const a=await h.create(r.sessionId,{...select()},{cwd:home})
        workspace.sessionIds.push(r.sessionId)
        disposers.push(a.ctx.tools.register(defineTool({name:'web_search',description:'Synthetic allowed tool',parameters:{query:{type:'string',required:true}},output:{schema:{type:'string'},render:(_args,v)=>[{type:'text',text:v}]},async execute(){throw Error('not called')}})))
        return {sessionId:r.sessionId,agentPreset:'chat'}
      }catch(e){console.error('fixture create',e);throw e}},
      resolveAgent:async id=>({agent:ctx.agents.get(id)}),
      prompt:(r,s)=>SessionController.prototype.prompt.call(receiver,r,s),
      async *follow({address},signal){const a=ctx.agents.get(address.sessionId);let cursor=a.session.seq-1
        yield {type:'snapshot',header:{id:a.session.id},cursor}
        while(!signal.aborted){for(const e of a.session.snapshotEvents(0).filter(x=>x.seq>cursor)){cursor=e.seq;yield{type:'event',event:e}}await new Promise(r=>setTimeout(r,1))}
      },
      async state({sessionId}){const a=ctx.agents.get(sessionId);return {active:true,running:a.status==='running',queue:a.inbox.hasPending?[{}]:[],pendingInput:[]}}
    }
    return {controller,workspace}
  }
  async function submit(runtime,{use=true,authorized=true,retired=false,completePreset=false}={}){
    const n=++serial,text='Fictional explicit request '+n
    const g={nonce:n.toString(16).padStart(64,'0'),taskId:n.toString(16).padStart(32,'0'),revision:1,requestId:n.toString(16).padStart(24,'0'),goalHash:hash(text),source:'text',speech:null}
    const grant=verifyOrdinaryGrant({...g,mac:createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(['kouwen-ordinary-grant-v1',...Object.values(g)])).digest('hex')},secret)
    assert.ok(grant)
    const ac=new AbortController(),frames=[]
    let close=null,owned=null
    try{
      const response=await ordinaryTurn({sessionController:runtime.controller,workspaceRegistry:{create:async()=>runtime.workspace},agents:ctx.agents,tools:ctx.tools},{
        g:grant,text,workspace:home,signal:ac.signal,send:r=>(frames.push(r),true),guard:()=>!ac.signal.aborted,
        selectAgent:a=>{try{
          owned=a;actual.push(a)
          if(completePreset)disposers.push(a.ctx.systemPrompt.section({name:'fictional:complete',order:0,text:'Fictional explicitly complete official user preset.',complete:true}))
          if(use){
            close=inspect().bind(a,{current:(agent,s)=>authorized&&owned===agent&&s===agent.session,signal:ac.signal})
            assert.equal(typeof close,authorized?'function':'object')
            if(!authorized)assert.equal(close,null)
            if(authorized)assert.equal(inspect().bind(a,{current:()=>true,signal:ac.signal}),null)
            if(retired)owned=null
          }
        }catch(e){console.error('fixture bind',e);throw e}}
      })
      assert.equal(response.completed,true,JSON.stringify(frames.map(f=>f.kind)));assert.equal(frames.at(-1)?.kind,'ordinary-answer')
      const r=requests.at(-1);assert.equal(r.sessionId,response.id);assert.equal(r.maxTokens,4096);assert.ok(r.tools.includes('web_search'))
      if(completePreset)assert.equal(r.prompt,'Fictional explicitly complete official user preset.')
      else assert.ok(r.prompt.includes(originalPrefix)&&r.prompt.includes(originalSuffix))
      return r
    }finally{ac.abort();close?.();const a=actual.at(-1)
      if(a){const assembly=await ctx.systemPrompt.assemble({scope:scopeOf(a.ctx),session:a.session})
        const retired=assembly.sections.find(s=>s.name==='kouwen:companion-presentation')
        if(retired){assert.equal(retired.retire,true);assert.equal(retired.text,'The earlier instructions from kouwen:companion-presentation no longer apply.')}}}
  }
  async function stop(){for(const d of disposers.splice(0))d();await ctx.fiber.dispose();ctx=null}
  // Browser entry registration and actual Settings host write through a thin
  // in-process ConfigForms substitute. Renderer/native UI not launched.
  let registration=null,disposeRegistration,acceptedWrites=0
  const form={getSnapshot(){const r=descriptor();return {status:'ready',writable:true,revision:r.revision,value:r.value}},
    async mutate(ops,revision){try{await ctx.settings.mutate(ns,ops,revision);acceptedWrites++;return true}catch{return false}}}
  let loaded
  globalThis.window={__ModuleLoader__:{load(m){loaded=m}}}
  try{runInThisContext(readFileSync(join(repo,'packages/dsh-personality/client.js'),'utf8'))}finally{delete globalThis.window}
  const client=loaded.factory(n=>{if(n==='react')return {createElement(){}};if(n==='@deepseek-ai/dsh-client-ui-primitives/client')return {Button(){}};throw Error('unexpected module')})
  const env={configForms:{get(n){assert.equal(n,ns);return form},whileServed(names,fn){assert.deepEqual(names,[ns]);return fn()}},slots:{
    inject(slot,fn){assert.equal(slot,'settings.section');return fn()},register(entry,page){registration={entry,page};return()=>{registration=null}}
  },effect(f){disposeRegistration=f()}}
  client.apply(env);assert.equal(registration.entry.id,ns);assert.equal(registration.entry.order,22)
  const save=registration.entry.inject().savePersonality
  let runtime=await start()
  assert.deepEqual(descriptor().value,{enabled:true,assistantName:'叩问',userAddress:'',style:'natural'})
  const defaultRequest=await submit(runtime);assert.ok(defaultRequest.prompt.includes('Preferred assistant display name: "叩问"'))
  assert.ok(!defaultRequest.prompt.includes('Preferred user form of address'))
  assert.equal(defaultRequest.provider,p1);assert.equal(defaultRequest.model,m1);assert.equal(defaultRequest.effort,'high')
  const rev=descriptor().revision
  assert.equal(await save({...descriptor().value,assistantName:'虚构星门',userAddress:'虚构阿舟',style:'concise'},rev),true)
  assert.equal(acceptedWrites,1)
  assert.equal(await save({...descriptor().value,assistantName:'迟到设置'},rev),false)
  assert.equal(acceptedWrites,1)
  const before=readFileSync(profile.patchPath,'utf8')
  assert.ok(before.includes('虚构星门')&&before.includes('虚构阿舟'))
  await assert.rejects(edits({style:'formal'},rev));assert.equal(readFileSync(profile.patchPath,'utf8'),before)
  await assert.rejects(edits({assistantName:'{{secret}}'}));assert.equal(readFileSync(profile.patchPath,'utf8'),before)
  await assert.rejects(edits({userAddress:'虚构阿舟\n'}));assert.equal(readFileSync(profile.patchPath,'utf8'),before)
  await ctx.settings.mutate('default-model',[{op:'set',path:['provider'],value:p2},{op:'set',path:['model'],value:m2},{op:'set',path:['reasoningEffort'],value:'medium'}])
  let changed=await submit(runtime);assert.equal(changed.provider,p2);assert.equal(changed.model,m2);assert.equal(changed.effort,'medium')
  assert.ok(changed.prompt.includes('虚构星门')&&changed.prompt.includes('虚构阿舟')&&changed.prompt.includes('Prefer succinct'))
  const unrelated=await submit(runtime,{use:false});assert.ok(!unrelated.prompt.includes('虚构星门')&&!unrelated.prompt.includes('虚构阿舟'))
  const denied=await submit(runtime,{authorized:false});assert.ok(!denied.prompt.includes('虚构星门')&&!denied.prompt.includes('虚构阿舟'))
  const late=await submit(runtime,{retired:true});assert.ok(!late.prompt.includes('虚构星门')&&!late.prompt.includes('虚构阿舟'))
  const complete=await submit(runtime,{completePreset:true});assert.ok(!complete.prompt.includes('虚构星门'))
  await stop();runtime=await start()
  assert.equal(descriptor().value.assistantName,'虚构星门');assert.equal(descriptor().value.userAddress,'虚构阿舟')
  changed=await submit(runtime);assert.equal(changed.provider,p2);assert.equal(changed.model,m2);assert.equal(changed.effort,'medium')
  assert.ok(changed.prompt.includes('虚构星门')&&changed.prompt.includes('虚构阿舟'))
  await edits({enabled:false})
  const disabled=await submit(runtime);assert.ok(!disabled.prompt.includes('虚构阿舟')&&!disabled.prompt.includes('Preferred assistant display name'))
  disposeRegistration();assert.equal(registration,null)
  assert.equal(requests.length,8);assert.equal(new Set(requests.map(r=>r.sessionId)).size,8);assert.equal(external,0)
  console.log(JSON.stringify({actualOfficialSettings:true,actualProfileEditor:true,actualScopedPromptRegistry:true,syntheticClientSlotAndCAS:true,
    actualOrdinaryTurn:true,actualOfficialAgentLoop:true,actualModelRequestCount:requests.length,actualOfficialSessionPrompt:true,
    preservedOriginalPrefixSuffix:true,originalModelAndReasoningChanges:true,keepsTool:true,profileRestart:true,
    staleAndInvalidSettingsRejected:true,unrelatedAndUnauthenticatedAgentNoPersona:true,retiredBeforePromptNoPersona:true,officialCompletePersonaPreserved:true,retiredScopeOnlyOfficialRetirementNotice:true,explicitDisable:true,
    oldMemoryRead:false,external,actualInstalledApp:false,actualUnix:false}))
}finally{if(ctx){for(const d of disposers)d();await ctx.fiber.dispose()}rmSync(tmp,{recursive:true,force:true})}
