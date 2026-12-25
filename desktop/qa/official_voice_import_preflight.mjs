// MIT. Read-only preflight from the actual installed companion package.
// No profile/config/credential reads, plugin activation, network or device.
import {readFile,realpath} from 'node:fs/promises'
import {createHash} from 'node:crypto'
import {createRequire} from 'node:module'
import {dirname,isAbsolute,join} from 'node:path'
import {pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'

const PROVIDER='@deepseek-ai/dsh-speech-to-text-deepseek'
const VERSION='0.4.0-alpha.1'
const HASH='fdb34a77387080adc0e832a34b69a92d5634df35fd5a092a5f38c24efb8bf977'
export async function checkInstalledPeer(manifest){
  const reported={companionManifest:false,peerResolved:false,officialProviderVersion:false,
    actualProviderCode:false,dynamicImport:false,realProvider:0,device:0}
  try{
    assert.ok(isAbsolute(manifest))
    const path=await realpath(manifest),dir=dirname(path)
    const m=JSON.parse(await readFile(path,'utf8'))
    assert.equal(m.name,'@kouwen/dsh-companion-bridge');assert.equal(m.version,'0.1.0-preview.6')
    assert.equal(m.engines.dsh,VERSION);assert.equal(m.peerDependencies[PROVIDER],VERSION)
    reported.companionManifest=true
    const require=createRequire(pathToFileURL(path))
    const providerPath=require.resolve(PROVIDER)
    const providerManifest=require.resolve(PROVIDER+'/package.json')
    reported.peerResolved=true
    const p=JSON.parse(await readFile(providerManifest,'utf8'))
    reported.officialProviderVersion=p.name===PROVIDER&&p.version===VERSION
    assert.equal(reported.officialProviderVersion,true)
    reported.actualProviderCode=createHash('sha256').update(await readFile(providerPath)).digest('hex')===HASH
    assert.equal(reported.actualProviderCode,true)
    // The same exact helper used by the installed plugin makes the dynamic
    // import from its actual package location. Require resolution is only
    // for metadata/code verification, not the production import itself.
    const {loadOfficialSpeechProvider}=await import(pathToFileURL(join(dir,'speech-provider.mjs')).href)
    const apply=await loadOfficialSpeechProvider()
    const actual=await import(pathToFileURL(providerPath).href)
    reported.dynamicImport=typeof apply==='function'&&apply===actual.apply
    assert.equal(reported.dynamicImport,true)
    return reported
  }catch{return reported}
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  const result=await checkInstalledPeer(process.argv[2]??'')
  process.stdout.write(JSON.stringify(result)+'\n')
  if(!result.dynamicImport)process.exitCode=2
}
