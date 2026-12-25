// Actual official ASR provider, explicit private pipe boundary *only* for
// the cloud which denies AF_UNIX. Original exact selected WAV follows one
// bounded authenticated JSON offer; returned text is a synthetic receiver
// result, not acoustic recognition. No real service or device.
import assert from 'node:assert/strict'
import {revisionSpeechOffer,revisionSpeechFixtureReceipt,revisionOnsetOffer,revisionTaskOffer} from '../../packages/dsh-companion-bridge/revision-speech-contract.mjs'
import {runOfficialSpeechFixture} from './official_speech_provider_probe.mjs'
try{
  const modules=process.argv[2],key=process.env.KOUWEN_TEST_PAIR_SECRET
  assert.equal(process.argv.length,3);assert.match(key??'',/^[a-f0-9]{64}$/)
  const chunks=[];let n=0
  for await(const b of process.stdin){n+=b.length;if(n>666*960+44+16384)throw Error('fixture bound');chunks.push(b)}
  const buf=Buffer.concat(chunks),i=buf.indexOf(10)
  assert.ok(i>0&&i<=16384)
  const envelope=JSON.parse(buf.subarray(0,i).toString('utf8')),raw=envelope.speech
  let context
  if(raw?.revision===1){assert.deepEqual(Object.keys(envelope),['speech']);context={batchId:raw.batchId,taskId:raw.taskId,revision:1}}
  else{
    assert.ok(envelope.first&&envelope.onset&&raw.revision===2)
    const prev=envelope.first,first=revisionSpeechOffer(prev.speech,key,{batchId:raw.batchId,taskId:raw.taskId,revision:1})
    assert.ok(first)
    const task=revisionTaskOffer(prev.task,key,first,prev.final);assert.ok(task)
    const onset=revisionOnsetOffer(envelope.onset,key,task,first);assert.ok(onset)
    context={batchId:raw.batchId,taskId:raw.taskId,revision:2,epoch:onset.epoch,ordinal:onset.ordinal,
      previousOrdinal:first.speech.ordinal,previousNonce:first.speech.nonce,previousRequestId:first.speech.requestId}
  }
  const offer=revisionSpeechOffer(raw,key,context);assert.ok(offer)
  const wav=buf.subarray(i+1)
  const text=raw.revision===1?'请用一句话形容水面上的月光。':'现在改用一句话形容窗外的雨。'
  // Before any provider call, check the exact inner waveform hash/size.
  const receipts=revisionSpeechFixtureReceipt(offer,key,wav,text);assert.ok(receipts)
  const result=await runOfficialSpeechFixture(modules,'scoped_complete',wav,null,null,false,text)
  assert.equal(result.transcript,text);assert.equal(result.ownedPosts,1);assert.equal(result.validated,1)
  const report={actualOfficialService:result.actualOfficialService,actualOfficialProvider:result.actualOfficialProvider,
    actualArtifactCodeMatches:result.actualArtifactCodeMatches,ownedPosts:result.ownedPosts,validated:result.validated,
    frames:result.frames,realProvider:0,device:0}
  process.stdout.write(JSON.stringify({...receipts,report})+'\n')
}catch{process.stdout.write('{"fixtureFailed":true,"realProvider":0,"device":0}\n');process.exitCode=2}
