// Actual fixed alpha.2 TTS registry, fictional in-process audio provider and
// in-memory signed PCM speaker peer. No real API, output device or user text.
import assert from 'node:assert/strict'
import {createRequire,syncBuiltinESMExports} from 'node:module'
import {pathToFileURL} from 'node:url'
import {createHash,createHmac} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {join} from 'node:path'
import {EventEmitter} from 'node:events'
import {createClarificationTts} from './clarification-tts.mjs'
import {verifyClarificationTtsGrant,clarificationTtsFrame,createClarificationWireSink} from './root-clarification-tts-carrier.mjs'
const [fixture]=process.argv.slice(2),req=createRequire(join(fixture,'package/package.json'))
const source=join(fixture,'package/lib/index.js')
assert.equal(createHash('sha256').update(readFileSync(source)).digest('hex'),'ea6f169b4606ee08277c8cadc7231e320506e26397e2db1010befa0fa9e48eb8')
let outside=0
const deny=()=>{outside++;throw Error('no external traffic')}
for(const n of ['node:net','node:tls']){const x=req(n);if(x.connect)x.connect=deny;if(x.createConnection)x.createConnection=deny;if(x.Socket)x.Socket.prototype.connect=deny}
globalThis.fetch=deny;syncBuiltinESMExports()
const {Context}=await import(pathToFileURL(req.resolve('@deepseek-ai/cordis')))
const {default:TextToSpeech}=await import(pathToFileURL(source))
const ctx=new Context();await ctx.plugin(TextToSpeech,{defaultProvider:'deepseek-tts',voice:'stella'})
ctx.provide('readAloud',{})
let enabled=true,voice='tide',revision=1
ctx.provide('kouwenClarificationSpeech',{getSnapshot:()=>({revision,value:{enabled,voice,mode:enabled?'cloud':'off',systemVoice:'default',rate:0}})})
const service=ctx.get('textToSpeech'),seen=[],speaker=[];
const sha=s=>createHash('sha256').update(s).digest('hex'),secret='a'.repeat(64)
let shouldHold=false,entered=null,aborted=false,open=false
const unregister=service.register({info:{id:'deepseek-tts',name:'fictional provider',location:'cloud',audio:{encoding:'pcm-s16le',sampleRate:24000},maxCharacters:5000,voices:['stella','tide']},
 async *synthesize(input,signal){
  assert.equal(open,true);seen.push(input)
  yield new Uint8Array([1,0,2]);signal.throwIfAborted()
  if(shouldHold){entered?.();await new Promise(r=>signal.addEventListener('abort',()=>{aborted=true;r()},{once:true}));signal.throwIfAborted()}
  yield new Uint8Array([0,3,0])
 }})
const owner={},claims=new Map()
const adapter=createClarificationTts(ctx,{owner,enabled:()=>true,current:()=>true,claim:(_o,r)=>claims.get(r.requestId),digest:sha})
const question='请问您想查询哪个虚构城市？'
function grant(d){const g={kind:'root-clarification-tts',nonce:d.repeat(64),requestId:d.repeat(24),textHash:sha(question)}
 g.mac=createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(['kouwen-root-clarification-tts-grant-v1',...Object.values(g)])).digest('hex')
 return g}
class Peer extends EventEmitter {
 constructor(g){super();this.g=g;this.destroyed=false;this.raw=[];this.rate=null}
 write(b){
  const k=b.indexOf(10),r=JSON.parse(b.subarray(0,k).toString()),rest=b.subarray(k+1),send=(kind,fields,...args)=>queueMicrotask(()=>this.emit('data',Buffer.from(JSON.stringify(clarificationTtsFrame(secret,this.g,kind,fields,...args))+'\n')))
  if(r.kind.endsWith('-begin')){
   assert.deepEqual(r,clarificationTtsFrame(secret,this.g,'begin',{sampleRate:24000,channels:1,encoding:'pcm-s16le',voice},24000,1,'pcm-s16le',voice))
   assert.equal(rest.length,0);this.rate=r.sampleRate;open=true;speaker.push(r.voice);send('begin-ack',{},r.sampleRate,r.voice)
  }else if(r.kind.endsWith('-pcm')){
   assert.equal(open,true);assert.equal(r.bytes,rest.length);assert.equal(rest.length%2,0);assert.equal(r.hash,sha(rest))
   assert.deepEqual(r,clarificationTtsFrame(secret,this.g,'pcm',{seq:r.seq,bytes:r.bytes,hash:r.hash},r.seq,r.bytes,r.hash))
   this.raw.push(...rest);send('pcm-ack',{seq:r.seq},r.seq,r.hash)
  }else if(r.kind.endsWith('-end')){
   assert.deepEqual(r,clarificationTtsFrame(secret,this.g,'end',{seq:r.seq},r.seq))
   open=false;send('end-ack',{seq:r.seq},r.seq)
  }else assert.fail('unexpected traffic')
  return true
 }
 destroy(){this.destroyed=true;open=false;this.emit('close')}
}
async function speak(d,who=owner){
 const g=grant(d);assert.ok(verifyClarificationTtsGrant(g,secret))
 assert.equal(verifyClarificationTtsGrant({...g,textHash:'f'.repeat(64)},secret),null)
 claims.set(g.requestId,{requestId:g.requestId,kind:'clarify',text:question})
 const c=new AbortController(),p=new Peer(g)
 const r=await adapter.run(who,{requestId:g.requestId,textHash:g.textHash},c.signal,createClarificationWireSink(p,secret,g,c,()=>!c.signal.aborted))
 return {r,p}
}
assert.equal(adapter.available(),true)
// A denied actual speaker start cannot reach the configured provider.
const denied=grant('6')
claims.set(denied.requestId,{requestId:denied.requestId,kind:'clarify',text:question})
const deniedSink={begin:async()=>false,chunk:async()=>{throw Error('must not play')},end:async()=>false,abort(){},current:()=>true}
assert.equal((await adapter.run(owner,{requestId:denied.requestId,textHash:denied.textHash},new AbortController().signal,deniedSink)).status,'not_admitted')
assert.equal(seen.length,0)
assert.equal((await speak('1',{})).r.status,'not_admitted');assert.equal(seen.length,0)
const first=await speak('2');assert.equal(first.r.status,'stream_ended');assert.deepEqual(first.p.raw,[1,0,2,0,3,0])
assert.equal(seen[0].voice,'tide');assert.equal(service.snapshot().providers[0].voice,'stella')
assert.equal((await speak('2')).r.status,'not_admitted');assert.equal(seen.length,1)
voice='stella';revision++
const second=await speak('3');assert.equal(second.r.status,'stream_ended');assert.equal(seen[1].voice,'stella')
// User-local enable flips while genuine provider stream is held. Stop
// propagates into the actual official registry's combined abort signal.
shouldHold=true
const hold=new Promise(r=>entered=r)
const pending=speak('4')
await hold;enabled=false;revision++
const canceled=await pending
assert.equal(canceled.r.status,'withdrawn');assert.equal(aborted,true);assert.equal(canceled.p.destroyed,true)
assert.equal((await speak('5')).r.status,'not_admitted');assert.equal(seen.length,3)
assert.equal(outside,0)
adapter.close();await unregister();await ctx.fiber.dispose()
console.log(JSON.stringify({actualOfficialRegistry:true,fictionalProvider:true,noActualSpeaker:true,tideAndStella:true,unchangedSavedDSHVoice:true,exactPcmBlocks:true,foreignAndReplayRejected:true,enableOffAbortsActualRegistry:true,external:outside}))
