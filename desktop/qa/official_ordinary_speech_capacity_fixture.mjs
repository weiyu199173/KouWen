// Synthetic full-bound ordinary ASR through actual hash-pinned public alpha2
// Cordis Loader + original SpeechToText/DeepSeek provider, owned numeric127.
import assert from 'node:assert/strict'
import {runOfficialSpeechFixture} from './official_speech_provider_probe.mjs'
const [modules,packedOrdinary]=process.argv.slice(2)
assert.ok(modules&&packedOrdinary)
const frames=4000,wave=Buffer.alloc(44+frames*960)
wave.write('RIFF');wave.writeUInt32LE(wave.length-8,4);wave.write('WAVEfmt ',8);wave.writeUInt32LE(16,16)
wave.writeUInt16LE(1,20);wave.writeUInt16LE(1,22);wave.writeUInt32LE(16000,24);wave.writeUInt32LE(32000,28);wave.writeUInt16LE(2,32);wave.writeUInt16LE(16,34)
wave.write('data',36);wave.writeUInt32LE(wave.length-44,40)
const r=await runOfficialSpeechFixture(modules,'scoped_complete',wave,null,packedOrdinary,true,'0.4.0-alpha.2',true)
assert.equal(r.frames,4000);assert.equal(r.roundedSeconds,120);assert.equal(r.ownedPosts,1);assert.equal(r.validated,1)
assert.equal(r.actualLoadedOfficialRow,true);assert.equal(r.normalProviderUntouched,true);assert.equal(r.removedRowRejected,true)
assert.equal(r.realProvider,0);assert.equal(r.device,0)
process.stdout.write(JSON.stringify({frames:4000,roundedSeconds:120,actualOfficialLoader:true,ownedPosts:1,validated:1,realProvider:0,device:0})+'\n')
