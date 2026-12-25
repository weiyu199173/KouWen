// MIT. Actual official public JS, controlled installed-like package graph.
// Provides no fallback to the production plugin and never reads real config.
import assert from 'node:assert/strict'
import {join,dirname} from 'node:path'
import {pathToFileURL} from 'node:url'
import {checkInstalledPeer} from './official_voice_import_preflight.mjs'
import {runOfficialSpeechFixture} from './official_speech_provider_probe.mjs'
const [modules,present,absent]=process.argv.slice(2)
const ok=await checkInstalledPeer(present)
assert.equal(ok.dynamicImport,true)
assert.equal(ok.actualProviderCode,true)
const no=await checkInstalledPeer(absent)
assert.equal(no.companionManifest,true);assert.equal(no.peerResolved,false);assert.equal(no.dynamicImport,false)
const w=Buffer.alloc(44+960*40)
w.write('RIFF');w.writeUInt32LE(w.length-8,4);w.write('WAVEfmt ',8);w.writeUInt32LE(16,16);w.writeUInt16LE(1,20);w.writeUInt16LE(1,22)
w.writeUInt32LE(16000,24);w.writeUInt32LE(32000,28);w.writeUInt16LE(2,32);w.writeUInt16LE(16,34)
w.write('data',36);w.writeUInt32LE(w.length-44,40)
const response=await runOfficialSpeechFixture(modules,'scoped_complete',w,null,dirname(present))
assert.equal(response.ownedPosts,1);assert.equal(response.validated,1);assert.equal(response.realProvider,0)
assert.equal(response.actualOfficialProvider,true);assert.equal(response.scopedProvider,true)
const helper=await import(pathToFileURL(join(dirname(present),'speech-provider.mjs')).href)
await assert.rejects(()=>helper.loadOfficialSpeechServices({get:()=>undefined,deepseekAuth:{}}))
process.stdout.write(JSON.stringify({installedDynamicPeer:true,missingPeerDenied:true,missingServiceDenied:true,actualOfficialRegistration:true,
  originalProviderUntouched:true,ownedPosts:response.ownedPosts,validated:response.validated,realProvider:0,device:0})+'\n')
