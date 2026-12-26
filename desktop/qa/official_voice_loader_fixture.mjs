// MIT. Actual official Loader + original official SpeechToText and ASR code,
// one strict owned localhost receipt. No GUI, actual credential or user profile.
import assert from 'node:assert/strict'
import {runOfficialSpeechFixture} from './official_speech_provider_probe.mjs'
const [modules,companion,version='0.4.0-alpha.1']=process.argv.slice(2)
assert.ok(process.argv.length===4||process.argv.length===5)
const wave=Buffer.alloc(44+960*40)
wave.write('RIFF');wave.writeUInt32LE(wave.length-8,4);wave.write('WAVEfmt ',8);wave.writeUInt32LE(16,16);wave.writeUInt16LE(1,20);wave.writeUInt16LE(1,22)
wave.writeUInt32LE(16000,24);wave.writeUInt32LE(32000,28);wave.writeUInt16LE(2,32);wave.writeUInt16LE(16,34)
wave.write('data',36);wave.writeUInt32LE(wave.length-44,40)
const result=await runOfficialSpeechFixture(modules,'scoped_complete',wave,null,companion,true,version)
assert.equal(result.ownedPosts,1);assert.equal(result.validated,1);assert.equal(result.realProvider,0)
assert.equal(result.actualLoadedOfficialRow,true);assert.equal(result.normalProviderUntouched,true);assert.equal(result.removedRowRejected,true)
process.stdout.write(JSON.stringify({actualOfficialLoader:true,ownedPosts:1,validated:1,normalProviderUntouched:true,missingRemovedRowDenied:true,realProvider:0,device:0})+'\n')
