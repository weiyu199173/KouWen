// Run only inside the isolated fixture assembled by prepare-official-alpha1.py.
// Actual published official Settings Host, Loader and Client ConfigForms.
// The editor's document, RPC, native window and UI slot/React are substitutes.
import assert from 'node:assert/strict'
import {mkdtempSync,mkdirSync,readFileSync,writeFileSync,rmSync,lstatSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join,isAbsolute} from 'node:path'
import {runInThisContext} from 'node:vm'
import {execFileSync} from 'node:child_process'
import * as cordis from '@deepseek-ai/cordis'
import * as store from '@deepseek-ai/dsh-client-store'
import Loader from '@deepseek-ai/cordis-plugin-loader'
import Settings from '@deepseek-ai/dsh-settings'
import * as candidate from './candidate/index.mjs'

assert(process.argv.length===3&&isAbsolute(process.argv[2]))
const repo=process.argv[2], base=mkdtempSync(join(tmpdir(),'kw-official-alpha-settings-'))
const data=join(base,'data'),home=join(base,'home'),patch=join(base,'appearance.json')
mkdirSync(data,{mode:0o700});mkdirSync(home,{mode:0o700})
process.env.XDG_DATA_HOME=data
const D={translucency:85,intensity:100,reduce:false,follow:true}
const NEW={translucency:35,intensity:125,reduce:true,follow:false}
const OTHER={...NEW,intensity:110}
const CHANGED={...NEW,intensity:115}
const target=join(data,'kouwen','appearance','accepted.json')
let host,client,registration,compete=false,attempts=0,edits=0

const loaded=(source,requires)=>{
  let module
  globalThis.window={__ModuleLoader__:{load(m){module=m}}}
  try{
    runInThisContext(readFileSync(source,'utf8'),{filename:source})
    return module.factory(name=>{
      assert(Object.hasOwn(requires,name),'unexpected module '+name)
      return requires[name]
    })
  }finally{delete globalThis.window}
}
const cache=()=>JSON.parse(readFileSync(target,'utf8'))
const stored=()=>JSON.parse(readFileSync(patch,'utf8'))
const wait=async(predicate)=>{
  for(let i=0;i<100;i++){
    if(predicate())return
    await new Promise(r=>setTimeout(r,10))
  }
  throw Error('settings observation did not settle')
}
function expectCache(expected){
  assert.deepEqual(cache(),expected)
  assert.equal(lstatSync(target).mode&0o777,0o600)
  expectHost(expected)
}
function expectHost(expected){
  // Actual original paired Host/SQLite and fixed Python reader. No native
  // runner, network, model, device, or actual official/user profile.
  const script=`
import json,sys,tempfile
from pathlib import Path
from unittest.mock import patch
from desktop.assistant import Assistant
from desktop.assistant.official_desktop_link import OfficialDesktopLink
from desktop.qa.native_official_companion_text import CompanionHost
with tempfile.TemporaryDirectory(dir=sys.argv[2]) as directory:
    root=Path(directory);pair=root/"pair";pair.mkdir(mode=0o700)
    link=OfficialDesktopLink(pair,"a"*64,object())
    host=CompanionHost(Assistant(root/"test.sqlite3"),dsh=link,dsh_text_only=True,
        canonical_workbench=True,appearance_data_root=Path(sys.argv[1]))
    try:
        with patch("desktop.qa.native_official_companion_text._canonical_workbench_available",return_value=False):
            state=host.snapshot(native=True)
        assert not link.used and link.model_posts==0 and host._dsh_task is None and host._continuous_voice is None
        print(json.dumps(state.get("officialAppearance")))
    finally:host.begin_shutdown()
`
  const result=execFileSync('python3',['-B','-c',script,data,base],{cwd:repo,encoding:'utf8',timeout:5000})
  assert.deepEqual(JSON.parse(result),expected)
}
async function start(){
  host=new cordis.Context()
  await host.plugin(Loader)
  let entry
  host.provide('profileContext',{home,name:'fictional'})
  // Deliberately substitute JUST the profile editor, not the Settings
  // service or loader. Its private document starts empty; upstream live
  // configuration tests use this exact resolveConfig/update/await sequence.
  host.provide('configEditor',{
    entries(){return entry?[entry]:[]},
    configuration(){return entry?[{entry,inherited:{},override:entry.options.config??{}}]:[]},
    async edit(wanted,change){
      assert.equal(wanted.id,entry.id)
      const next=change(entry.options.config??{},{})
      entry.fiber.resolveConfig(next)
      await entry.update({config:next})
      await entry.fiber.await()
      writeFileSync(patch,JSON.stringify(next),{mode:0o600})
      edits++
      host.emit('app-boot/config-reload')
    }
  })
  await host.plugin(Settings)
  host.loader.builtins.appearance=candidate
  const config=stored()
  const id=await host.loader.create({id:'kouwen-appearance',name:'cordis:appearance',config})
  entry=host.loader.resolve(id)
  await entry.fiber.await()
  const section=host.settings.describe().find(x=>x.ns==='kouwen-appearance')
  assert.equal(section.autoGenerate,false)
  const clientForms=loaded(new URL('./node_modules/@deepseek-ai/dsh-client-ui-settings/lib/client.js',import.meta.url).pathname,
      {'@deepseek-ai/cordis':cordis,'@deepseek-ai/dsh-client-store':store})
  client=new cordis.Context()
  const listeners=new Set()
  const remote={
    $on(name,fn){if(name==='settings/document-updated')listeners.add(fn);return ()=>listeners.delete(fn)},
    settings:{
      async describe(){return {ok:true,value:{namespaces:host.settings.describe({redactSecrets:true}),writable:true,hasDocument:true}}},
      async mutate(ns,ops,revision){
        assert.equal(ns,'kouwen-appearance')
        attempts++
        try{
          await host.settings.mutate(ns,ops,revision)
          // Actual unrelated official settings edit races the response. It
          // is NOT performed by the production candidate (only here).
          if(compete){compete=false;await host.settings.mutate(ns,[{op:'set',path:['intensity'],value:110}])}
          return {ok:true,value:host.settings.describe({redactSecrets:true}).find(x=>x.ns===ns)}
        }catch{return {ok:false,error:'refused'}}
      }
    }
  }
  host.on('settings/document-updated',()=>{for(const l of [...listeners])l()})
  client.provide('remote',remote);client.provide('remote:settings',remote.settings)
  await client.plugin(clientForms)
  const form=client.configForms.get('kouwen-appearance')
  await wait(()=>form.getSnapshot().status==='ready')
  const userPage=loaded(new URL('./candidate/client.js',import.meta.url).pathname,{
    react:{createElement(){},useState(){}},
    '@deepseek-ai/dsh-client-ui-primitives/client':{Button(){},Switch(){}}
  })
  client.provide('slots',{
    inject(name,fn){assert.equal(name,'settings.section');return fn()},
    register(options,Page){registration={options,Page};return()=>{registration=undefined}}
  })
  await client.plugin(userPage)
  await wait(()=>registration?.options?.id==='kouwen')
  assert.equal(registration.options.order,21)
  assert.equal(registration.options.label(),'叩问')
  return {form,...registration.options.inject()}
}
async function close(){
  if(client)await client.fiber.dispose()
  if(host)await host.fiber.dispose()
  client=host=registration=undefined
}
try{
  // Seed only a private fictional configuration file. No official app,
  // credentials or existing personal configuration is read.
  writeFileSync(patch,'{}',{mode:0o600})
  let page=await start()
  assert.deepEqual(page.form.getSnapshot().value,D);expectCache(D)
  const initial=page.form.getSnapshot().revision
  assert.equal(await page.saveAppearance(NEW,initial),true)
  assert.deepEqual(stored(),NEW);expectCache(NEW)
  assert.deepEqual(page.form.getSnapshot().value,NEW)
  assert.equal(await page.saveAppearance(D,initial),false);expectCache(NEW)
  assert.equal(attempts,1)
  // Actual runtime re-created; synthetic document is the explicit fixture
  // persistence boundary, not a claim of the original installed DSH profile.
  await close();page=await start()
  assert.deepEqual(page.form.getSnapshot().value,NEW);expectCache(NEW)
  // Exact accepted mutation succeeds, but another real Host CAS changed
  // the latest value before its response is folded into official ConfigForms.
  // The original UI must not say that its requested preference was confirmed.
  compete=true
  assert.equal(await page.saveAppearance(CHANGED,page.form.getSnapshot().revision),false,'accepted is not exact current visual readback')
  await wait(()=>page.form.getSnapshot().value.intensity===OTHER.intensity)
  expectCache(OTHER);assert.deepEqual(stored(),OTHER)
  // A real rejected cache publication preserves the previous safely
  // accepted file; no rewrite of unknown file. Next genuine accepted
  // revision publishes its new selected four values.
  const old=readFileSync(target)
  const {chmodSync}=await import('node:fs')
  chmodSync(target,0o644)
  const next={...NEW,translucency:20}
  assert.equal(await page.saveAppearance(next,page.form.getSnapshot().revision),true)
  assert.deepEqual(stored(),next);assert.deepEqual(readFileSync(target),old)
  expectHost(null) // invalid target is not a new visual state
  chmodSync(target,0o600);expectCache(OTHER)
  assert.equal(await page.resetAppearance(page.form.getSnapshot().revision),true)
  assert.deepEqual(stored(),{});expectCache(D)
  assert.deepEqual(page.form.getSnapshot().value,D)
  assert.equal(attempts,4);assert.equal(edits,5)
  console.log(JSON.stringify({actualOfficialSettings:true,actualOfficialClientConfigForms:true,
    actualLoader:true,actualP7HostSnapshots:true,initial:true,saved:true,reopened:true,
    staleRefused:true,competingReadbackUnconfirmed:true,failedCachePreserved:true,reset:true,
    officialApp:false,nativeGui:false,externalModel:0,device:0}))
}finally{
  await close()
  rmSync(base,{recursive:true,force:true})
}
