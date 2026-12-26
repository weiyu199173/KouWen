// Exact alpha.2 published official Settings, ConfigEditor, Loader and real
// private profile patch/restart. Client ConfigForms transport and React slot
// are explicitly in-process substitutes; no native app, account, TTS or API.
import assert from 'node:assert/strict'
import {createRequire,syncBuiltinESMExports} from 'node:module'
import {pathToFileURL} from 'node:url'
import {join,dirname} from 'node:path'
import {mkdtempSync,mkdirSync,writeFileSync,copyFileSync,symlinkSync,rmSync,readFileSync,realpathSync,lstatSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {runInThisContext} from 'node:vm'
import {createHash} from 'node:crypto'
const [candidateDir,fixture,versionFlag]=process.argv.slice(2)
assert.ok(versionFlag===undefined||versionFlag==='--official-rc1-candidate')
assert.ok(candidateDir&&fixture&&realpathSync(candidateDir)===candidateDir&&realpathSync(fixture)===fixture)
const tmp=realpathSync(mkdtempSync(join(tmpdir(),'kw-clarification-prefs-only-')))
const home=join(tmp,'home'),dir=join(home,'profile'),data=join(home,'data'),candidatePath=join(tmp,'candidate')
mkdirSync(home,{mode:0o700});mkdirSync(data,{mode:0o700});mkdirSync(candidatePath,{mode:0o700})
for(const file of ['index.mjs','appearance.mjs','appearance-file.mjs','client.js'])copyFileSync(join(candidateDir,file),join(candidatePath,file))
symlinkSync(join(fixture,'node_modules'),join(tmp,'node_modules'))
Object.assign(process.env,{HOME:home,DSH_HOME:home,XDG_CONFIG_HOME:home,XDG_DATA_HOME:data})
const req=createRequire(join(fixture,'package.json')),load=async n=>import(pathToFileURL(req.resolve(n)))
if(versionFlag==='--official-rc1-candidate'){
  const pins={
    '@deepseek-ai/cordis':['4.3.0','lib/index.js','5941791d9e44c93c53f8a41c69401cf9fe34298dbec47cf0e4144df944f99853'],
    '@deepseek-ai/schemastery':['3.21.0','lib/index.cjs','aca1c1a47c7b6034feee01501aefca3e6dd97a0bac4fe334fd30647ae5a9e480'],
    '@deepseek-ai/dsh-settings':['0.4.0-rc.1','lib/index.js','a5a49667701ca1d82ac6ec735b897d4ae85fc721c47033be8ef07ef458c6851b'],
    '@deepseek-ai/dsh-config-editor':['0.4.0-rc.1','lib/index.js','344dc25df017178e8ee6be56d0b96ef93deefc9531ea87da5dd3b044e37b0d3c']}
  for(const [name,[version,entry,sha]] of Object.entries(pins)){
    const manifest=req(name+'/package.json');assert.equal(manifest.version,version)
    const path=join(dirname(req.resolve(name+'/package.json')),entry)
    assert.equal(createHash('sha256').update(readFileSync(path)).digest('hex'),sha)
  }
  const manifest=JSON.parse(readFileSync(join(candidateDir,'package.json'),'utf8'))
  assert.equal(manifest.name,'@kouwen/dsh-appearance-settings');assert.equal(manifest.version,'0.1.0-preview.7-rc1.1')
  assert.deepEqual(manifest.engines,{dsh:'0.4.0-rc.1'});assert.deepEqual(manifest.peerDependencies,{'@deepseek-ai/schemastery':'3.21.0'})
}
let external=0
const deny=()=>{external++;throw Error('fictional fixture forbids external operation')}
const net=req('node:net'),tls=req('node:tls'),dns=req('node:dns'),dgram=req('node:dgram'),cp=req('node:child_process')
net.Socket.prototype.connect=deny;net.connect=deny;net.createConnection=deny;net.Server.prototype.listen=deny;tls.connect=deny;dgram.createSocket=deny
for(const k of Object.keys(dns))if((k==='lookup'||k==='lookupService'||k.startsWith('resolve')||k==='reverse')&&typeof dns[k]==='function')dns[k]=deny
for(const k of Object.keys(dns.promises))if((k==='lookup'||k==='lookupService'||k.startsWith('resolve')||k==='reverse')&&typeof dns.promises[k]==='function')dns.promises[k]=deny
for(const k of ['spawn','spawnSync','exec','execSync','execFile','execFileSync','fork'])cp[k]=deny
globalThis.fetch=deny;syncBuiltinESMExports()
const candidate=await import(pathToFileURL(join(candidatePath,'index.mjs')))
const {Context}=await load('@deepseek-ai/cordis')
const {default:Loader}=await load('@deepseek-ai/cordis-plugin-loader')
const {default:Settings}=await load('@deepseek-ai/dsh-settings')
const {default:Editor}=await load('@deepseek-ai/dsh-config-editor')
const {initProfile,mountRootInclude,readProfilePatches}=await load('@deepseek-ai/dsh-app-boot')
const {default:z}=await load('@deepseek-ai/schemastery')
const ns='kouwen-appearance',unrelated='fictional-other-tts-settings',appearance={translucency:85,intensity:100,reduce:false,follow:true}
const profile={name:'test',startedBundles:['test-bundle'],dir,patchPath:join(dir,'cordis.patch.yml'),installAnchor:join(home,'package.json'),cwd:home,home,overlayPaths:[],telemetryDisabledEnv:undefined}
let ctx=null,registration=null,unregister=null,accepted=0
const descriptor=(name=ns)=>ctx.settings.describe({redactSecrets:true}).find(x=>x.ns===name)
const value=()=>descriptor().value
const pref=()=>ctx.get('kouwenClarificationSpeech').getSnapshot()
const cache=join(data,'kouwen','appearance','accepted.json')
function expect(voice,enabled,mode=enabled?'system':'off'){
 assert.deepEqual(pref()?.value,{enabled,voice,mode,systemVoice:'default',rate:0})
 assert.deepEqual(ctx.get('kouwenAppearance').getSnapshot().value,appearance)
 assert.deepEqual(JSON.parse(readFileSync(cache,'utf8')),appearance)
 assert.equal(lstatSync(cache).mode&0o777,0o600)
 assert.deepEqual(descriptor(unrelated).value,{voice:'fictional-original',enabled:true})
 assert.equal(Object.keys(value()).length,9)
}
try {
 initProfile(dir,['test-bundle'])
 const bundle=join(dir,'node_modules','test-bundle')
 mkdirSync(bundle,{recursive:true});writeFileSync(join(home,'package.json'),'{"name":"fictional-settings-only"}\n')
 writeFileSync(join(bundle,'package.json'),JSON.stringify({name:'test-bundle',version:'1.0.0',dsh:{bundle:{patch:'cordis.patch.yml'}}}))
 writeFileSync(join(bundle,'cordis.patch.yml'),JSON.stringify([{insert:[
   {id:ns,name:'cordis:appearance',config:{}},
   {id:unrelated,name:'cordis:sentinel',config:{voice:'fictional-original',enabled:true}}
 ]}]))
 writeFileSync(join(dir,'cordis.yml'),'[]\n')
 async function start(){
   ctx=new Context();ctx.baseUrl=pathToFileURL(home).href+'/'
   await ctx.plugin(Loader);ctx.provide('profileContext',profile)
   ctx.provide('appReady',{onReady:f=>{f();return()=>{}}})
   ctx.loader.builtins.appearance=candidate
   // A separate fictional settings sentinel, not the customer's TTS plugin.
   ctx.loader.builtins.sentinel={name:'sentinel',Config:z.object({voice:z.string().volatile(),enabled:z.boolean().volatile()}),apply(){}}
   await ctx.plugin(Editor);await ctx.plugin(Settings)
   await mountRootInclude(ctx,join(dir,'cordis.yml'),readProfilePatches('dsh',profile));await ctx.loader.await()
   assert.equal(descriptor().autoGenerate,false)
   const form={getSnapshot(){const r=descriptor();return {status:'ready',writable:true,revision:r.revision,value:r.value,base:r.base}},
     async mutate(ops,revision){try{await ctx.settings.mutate(ns,ops,revision);accepted++;return true}catch{return false}}}
   let loaded
   globalThis.window={__ModuleLoader__:{load(m){loaded=m}}}
   try{runInThisContext(readFileSync(join(candidatePath,'client.js'),'utf8'))}finally{delete globalThis.window}
   const client=loaded.factory(n=>{if(n==='react')return {createElement(){}};if(n==='@deepseek-ai/dsh-client-ui-primitives/client')return {Button(){},Switch(){}};throw Error('unexpected module')})
   client.apply({configForms:{get(n){assert.equal(n,ns);return form},whileServed(names,fn){assert.deepEqual(names,[ns]);return fn()}},
     slots:{inject(slot,fn){assert.equal(slot,'settings.section');return fn()},register(entry,page){registration={entry,page};return()=>{registration=null}}},
     effect(f){unregister=f()}})
   assert.equal(registration.entry.id,'kouwen');assert.equal(registration.entry.order,21)
   return {form,save:registration.entry.inject().saveAppearance}
 }
 async function stop(){unregister?.();unregister=null;await ctx.fiber.dispose();ctx=null}
 let page=await start()
 expect('tide',true);const initial=value(),old=descriptor().revision
 assert.equal(await page.save({...initial,clarificationVoice:'stella',clarificationMode:'cloud'},old),true)
 expect('stella',true,'cloud')
 const stored=readFileSync(profile.patchPath,'utf8')
 assert.match(stored,/clarificationVoice:\s*stella/)
 assert.doesNotMatch(stored,/textToSpeech|text-to-speech|fictional-other-tts-settings/)
 assert.equal(await page.save({...value(),clarificationVoice:'tide'},old),false)
 assert.equal(await page.save({...value(),clarificationVoice:'not-official'},descriptor().revision),false)
 await assert.rejects(ctx.settings.mutate(ns,[{op:'set',path:['clarificationVoice'],value:'not-official'}],descriptor().revision))
 assert.equal(readFileSync(profile.patchPath,'utf8'),stored);expect('stella',true,'cloud')
 await stop();page=await start();expect('stella',true,'cloud')
 assert.equal(await page.save({...value(),clarificationReadAloud:false},descriptor().revision),true);expect('stella',false)
 const stopped=readFileSync(profile.patchPath,'utf8')
 assert.match(stopped,/clarificationReadAloud:\s*false/);assert.doesNotMatch(stopped,/textToSpeech|text-to-speech|fictional-other-tts-settings/)
 await stop();page=await start();expect('stella',false)
 assert.equal(accepted,2);assert.equal(external,0)
 console.log(JSON.stringify({officialVersion:req('@deepseek-ai/dsh-settings/package.json').version,actualOfficialSettings:true,actualOfficialConfigEditor:true,actualOfficialLoader:true,syntheticConfigFormsSlot:true,order:21,tideToStella:true,profileRestartStella:true,disableReadAloudPersisted:true,staleAndUnknownRejected:true,appearanceExactlyFour:true,unrelatedFictionalSettingsUnchanged:true,external,devices:0,actualInstalledApp:false}))
} finally {if(ctx){unregister?.();await ctx.fiber.dispose()}rmSync(tmp,{recursive:true,force:true})}
