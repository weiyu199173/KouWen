import assert from 'node:assert/strict'
import test from 'node:test'
import {mkdtempSync,rmSync,writeFileSync,unlinkSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createHash,createHmac} from 'node:crypto'
import {createServer} from 'node:net'
import {once} from 'node:events'
import * as p7 from '../dsh-companion-bridge/speech-contract.mjs'
const moduleDir=process.env.KOUWEN_ORDINARY_PACK_MODULES
assert.ok(moduleDir,'Use exact local unpacked ordinary candidate, not an installed user profile')
const load=n=>import(pathToFileURL(join(moduleDir,n)))
const original=await load('speech-contract.mjs'),preview=await load('speech-preview-contract.mjs'),ordinary=await load('ordinary-speech.mjs')
const secret='a'.repeat(64),hash=x=>createHash('sha256').update(x).digest('hex')
const mac=a=>createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(a)).digest('hex')
function write(root,file,v){writeFileSync(join(root,file),JSON.stringify(v),{mode:0o600})}
function grant(epoch=1,ordinal=1,nonce='b'.repeat(64)){
  const g={nonce,expiresAtMs:Date.now()+30000,requestId:'c'.repeat(24),epoch,ordinal,frames:31,audioHash:hash('fictional PCM bytes')}
  return {...g,mac:mac(['kouwen-speech-preview-grant-v1',...original.SPEECH_FIELDS.map(k=>g[k])])}
}
function seal(g,goal){
  const x={kind:'speech-preview-seal',nonce:g.nonce,requestId:g.requestId,epoch:g.epoch,ordinal:g.ordinal,frames:g.frames,audioHash:g.audioHash,goalHash:goal}
  return {...x,mac:mac(['kouwen-speech-preview-seal-v1',...Object.values(x)])}
}
function ref(g,goal){return {epoch:g.epoch,ordinal:g.ordinal,nonce:g.nonce,requestId:g.requestId,goalHash:goal}}
test('preview has a distinct verified ordinary grant domain and cannot be claimed before complete seal',()=>{
  const dir=mkdtempSync(join(tmpdir(),'kw-fictional-early-'))
  try{
    const raw=grant(),goal=hash('fictional transcript')
    write(dir,'speech-preview-grant.json',raw);write(dir,'speech-grant.json',raw)
    assert.equal(original.readSpeechGrant(dir,secret),null)
    const g=preview.readSpeechPreviewGrant(dir,secret);assert.ok(g)
    const receipts=ordinary.createSpeechReceipts(),p={g,goalHash:goal,proof:()=>true}
    assert.equal(receipts.beginPreview(g),true)
    assert.equal(receipts.claim(ref(g,goal),goal),false)
    assert.equal(ordinary.promoteSealedPreview(receipts,dir,secret,p),false)
    assert.equal(receipts.claim(ref(g,goal),goal),false)
    write(dir,'speech-preview-seal.json',seal({...g,audioHash:hash('different')},goal))
    assert.equal(ordinary.promoteSealedPreview(receipts,dir,secret,p),false)
    write(dir,'speech-preview-seal.json',seal(g,goal))
    assert.equal(ordinary.promoteSealedPreview(receipts,dir,secret,{...p,proof:()=>false}),false)
    assert.equal(ordinary.promoteSealedPreview(receipts,dir,secret,p),true)
    assert.equal(receipts.claim(ref(g,goal),goal),true)
    assert.equal(receipts.claim(ref(g,goal),goal),false)
    assert.equal(ordinary.promoteSealedPreview(receipts,dir,secret,p),false)
  }finally{rmSync(dir,{recursive:true,force:true})}
})
test('resumed utterance can send its new complete grant; an old preview seal cannot replace newer complete result',()=>{
  const dir=mkdtempSync(join(tmpdir(),'kw-fictional-early-'))
  try{
    const g=grant(),old=hash('first temporary transcript'),complete=hash('different complete transcript')
    write(dir,'speech-preview-grant.json',g)
    const partial=preview.readSpeechPreviewGrant(dir,secret),receipts=ordinary.createSpeechReceipts()
    assert.ok(receipts.canPreview(partial))
    assert.ok(receipts.beginPreview(partial)) // speculative attempt does not consume a new complete waveform
    const final={...partial,frames:partial.frames+15,nonce:'d'.repeat(64),audioHash:hash('new complete waveform after actual continuation')}
    assert.equal(receipts.begin({...final,frames:partial.frames}),false) // same-size changed prefix is not append-only continuation
    assert.ok(receipts.begin(final));assert.ok(receipts.finish(final,complete,()=>true))
    write(dir,'speech-preview-seal.json',seal(partial,old))
    assert.equal(ordinary.promoteSealedPreview(receipts,dir,secret,{g:partial,goalHash:old,proof:()=>true}),false)
    assert.equal(receipts.claim(ref(partial,old),old),false)
    assert.equal(receipts.claim(ref(final,complete),complete),true)
    assert.equal(preview.previewSealCurrent(dir,secret,partial,old,partial.expiresAtMs),false)
  }finally{rmSync(dir,{recursive:true,force:true})}
})

test('normal signed 120-second grant is exact; P7 still rejects it and normal rejects 120s plus one frame',()=>{
  const g=grant();delete g.mac
  const signed=frames=>{const x={...g,frames};return {...x,mac:original.signSpeech(secret,x)}}
  assert.equal(original.validateSpeechGrant(signed(4000),secret).frames,4000)
  assert.equal(original.validateSpeechGrant(signed(4001),secret),null)
  assert.equal(p7.validateSpeechGrant(signed(4000),secret),null)
  assert.equal(p7.validateSpeechGrant(signed(666),secret).frames,666)
})
test('actual private ordinary WAV channel carries 4000 frames once and a full long receipt without truncation',async t=>{
  const dir=mkdtempSync(join(tmpdir(),'kw-fictional-capacity-')),path=join(dir,'speech.sock')
  const wave=Buffer.alloc(44+4000*960),g={...grant(),frames:4000,audioHash:hash(wave)},text='虚构'.repeat(3500)
  const actual=await load('speech-bridge.mjs');let calls=0,resolveReply,rejectReply,peer
  const reply=new Promise((resolve,reject)=>{resolveReply=resolve;rejectReply=reject});reply.catch(()=>{})
  const server=createServer(s=>{peer=s;let line='',count=0;s.on('error',rejectReply);s.on('data',chunk=>{line+=chunk.toString('utf8');for(let i; (i=line.indexOf('\n'))>=0;){const raw=line.slice(0,i);line=line.slice(i+1);try{const r=JSON.parse(raw);count++;if(count===1){assert.equal(r.proof,original.speechReady(secret,g));s.write(wave)}else{assert.equal(count,2);resolveReply(r)}}catch(e){rejectReply(e)}}})})
  try{
    server.listen(path)
    try{await once(server,'listening')}catch(e){if(['EPERM','EACCES','ENOTSUP'].includes(e.code)){t.skip('Cloud AF_UNIX unavailable');return}throw e}
    const controller=new AbortController()
    const goal=await actual.runSpeechChannel(g,secret,path,controller,async({audio,frames,current})=>{calls++;assert.equal(frames,4000);assert.deepEqual(audio,wave);assert.ok(current());return text})
    const r=await reply
    assert.equal(calls,1);assert.equal(r.text,text);assert.equal(goal,hash(text));assert.equal(r.goalHash,goal);assert.equal(r.proof,original.speechFinalProof(secret,g,goal))
  }finally{peer?.destroy();if(server.listening)await new Promise(r=>server.close(r));rmSync(dir,{recursive:true,force:true})}
})

function originalEarlySeal(g,goal,finalFrames,finalAudioHash,extra={}){
  const x={kind:'speech-preview-seal-v2',nonce:g.nonce,requestId:g.requestId,epoch:g.epoch,ordinal:g.ordinal,frames:g.frames,audioHash:g.audioHash,goalHash:goal,
      finalFrames,finalAudioHash,...extra}
  return {...x,mac:mac(['kouwen-speech-preview-seal-v2',...Object.values(x)])}
}
test('original Freefall early speech promotes only current hard-sealed signed sent/full wave identity',()=>{
  const dir=mkdtempSync(join(tmpdir(),'kw-freefall-original-early-'))
  try{
    const raw=grant(7,12),goal=hash('fictional exact provider text'),full=hash('actual different final waveform with original quiet tail')
    write(dir,'speech-preview-grant.json',raw)
    const g=preview.readSpeechPreviewGrant(dir,secret),receipts=ordinary.createSpeechReceipts(),p={g,goalHash:goal,proof:()=>true}
    assert.ok(receipts.beginPreview(g))
    assert.equal(receipts.claim(ref(g,goal),goal),false)
    assert.equal(ordinary.promoteSealedPreview(receipts,dir,secret,p),false)
    for(const invalid of [
      originalEarlySeal(g,goal,30,full),originalEarlySeal(g,goal,4001,full),
      originalEarlySeal(g,goal,31,full),originalEarlySeal(g,goal,35,g.audioHash),
      originalEarlySeal({...g,ordinal:13},goal,35,full),originalEarlySeal({...g,epoch:8},goal,35,full),
      originalEarlySeal({...g,audioHash:hash('wrong sent')},goal,35,full),
      originalEarlySeal(g,hash('different raw provider text'),35,full),
      {...originalEarlySeal(g,goal,35,full),finalAudioHash:hash('tampered final hash')},
      originalEarlySeal(g,goal,35,full,{source:'renderer'}),
    ]){
      write(dir,'speech-preview-seal.json',invalid)
      assert.equal(preview.previewSealCurrent(dir,secret,g,goal),false)
      assert.equal(ordinary.promoteSealedPreview(receipts,dir,secret,p),false)
    }
    write(dir,'speech-preview-seal.json',originalEarlySeal(g,goal,35,full))
    assert.equal(preview.previewSealCurrent(dir,secret,g,goal,g.expiresAtMs),false)
    assert.equal(preview.previewSealCurrent(dir,secret,g,goal),true)
    assert.equal(ordinary.promoteSealedPreview(receipts,dir,secret,p),true)
    assert.equal(receipts.claim(ref(g,hash('old or modified text')),hash('old or modified text')),false)
    assert.equal(receipts.claim(ref(g,goal),goal),true)
    assert.equal(receipts.claim(ref(g,goal),goal),false)
    assert.equal(ordinary.promoteSealedPreview(receipts,dir,secret,p),false)
  }finally{rmSync(dir,{recursive:true,force:true})}
})
test('same actual speculative waveform cannot enter final lane after unknown ASR; different continued speech can',()=>{
  const dir=mkdtempSync(join(tmpdir(),'kw-freefall-unknown-early-'))
  try{
    const raw=grant(7,12),goal=hash('fictional text')
    write(dir,'speech-preview-grant.json',raw)
    const g=preview.readSpeechPreviewGrant(dir,secret),receipts=ordinary.createSpeechReceipts()
    assert.ok(receipts.beginPreview(g))
    receipts.invalidate()
    const repeated={...g,nonce:'d'.repeat(64),requestId:'e'.repeat(24)}
    assert.equal(receipts.canPreview(repeated),false)
    assert.equal(receipts.begin(repeated),false)
    assert.equal(receipts.begin({...repeated,ordinal:g.ordinal-1}),false)
    assert.equal(receipts.claim(ref(g,goal),goal),false)
    const next={...repeated,frames:g.frames+15,audioHash:hash('genuine continued utterance waveform')}
    assert.equal(receipts.begin(next),true)
    assert.equal(receipts.finish(next,goal,()=>true),true)
    assert.equal(receipts.claim(ref(next,goal),goal),true)
    assert.equal(receipts.begin(repeated),false)
    assert.equal(receipts.begin({...next,ordinal:g.ordinal+1,audioHash:g.audioHash}),true)
  }finally{rmSync(dir,{recursive:true,force:true})}
})

test('real continued speech can have a newer speculative original waveform without replaying older waves',()=>{
  const dir=mkdtempSync(join(tmpdir(),'kw-freefall-continued-early-'))
  try{
    const raw=grant(7,12),goal=hash('fictional original text')
    write(dir,'speech-preview-grant.json',raw)
    const g=preview.readSpeechPreviewGrant(dir,secret),receipts=ordinary.createSpeechReceipts()
    assert.ok(receipts.beginPreview(g))
    const second={...g,frames:g.frames+13,nonce:'d'.repeat(64),requestId:'d'.repeat(24),audioHash:hash('genuine continuation')}
    assert.equal(receipts.beginPreview({...second,frames:g.frames}),false)
    assert.ok(receipts.beginPreview(second))
    const replay={...g,frames:second.frames+1,nonce:'e'.repeat(64),requestId:'e'.repeat(24)}
    assert.equal(receipts.beginPreview(replay),false)
    assert.equal(receipts.begin(replay),false)
    write(dir,'speech-preview-seal.json',originalEarlySeal(g,goal,56,hash('old final')))
    assert.equal(ordinary.promoteSealedPreview(receipts,dir,secret,{g,goalHash:goal,proof:()=>true}),false)
    write(dir,'speech-preview-seal.json',originalEarlySeal(second,goal,56,hash('new current final tail')))
    assert.equal(ordinary.promoteSealedPreview(receipts,dir,secret,{g:second,goalHash:goal,proof:()=>true}),true)
    assert.equal(receipts.claim(ref(g,goal),goal),false)
    assert.equal(receipts.claim(ref(second,goal),goal),true)
  }finally{rmSync(dir,{recursive:true,force:true})}
})
