// Software fixture: actual Node net.Socket over an owned numeric loopback
// endpoint. Only the private-path connector is replaced to avoid cloud
// AF_UNIX restrictions. No account, model, audio device or external network.
// Run each mode with --unhandled-rejections=strict to detect process crashes.
import assert from 'node:assert/strict'
import net from 'node:net'
import {once} from 'node:events'
import {syncBuiltinESMExports} from 'node:module'
import {pathToFileURL} from 'node:url'
import {join} from 'node:path'
const [moduleDir,mode='backpressure']=process.argv.slice(2)
assert.ok(['backpressure','late','complete'].includes(mode))
const nativeConnect=net.createConnection,secret='a'.repeat(64),wave=Buffer.alloc(44+960)
const original=await import(pathToFileURL(join(moduleDir,'speech-contract.mjs')))
const g={nonce:'b'.repeat(64),requestId:'c'.repeat(24),epoch:1,ordinal:1,frames:1,expiresAtMs:Date.now()+5000,audioHash:original.hashAudio(wave)}
let peer,client,readyCount=0,finalCount=0,calls=0,blockedWrite=false,aborted=false,reply
const controller=new AbortController()
const server=net.createServer(s=>{
 peer=s;s.on('error',()=>{})
 if(mode==='backpressure'){
   // The client is actually corked with a 1B high-water mark. Its ready
   // write returns false and cannot drain. Real peer reset causes the
   // ordinary socket error→abort before the audio promise was awaited.
   setTimeout(()=>s.resetAndDestroy(),25);return
 }
 let buf=''
 s.on('data',chunk=>{buf+=chunk.toString('utf8');for(let i;(i=buf.indexOf('\n'))>=0;){
   const v=JSON.parse(buf.slice(0,i));buf=buf.slice(i+1)
   if(v.kind==='speech-ready'){readyCount++;assert.equal(v.proof,original.speechReady(secret,g));s.write(wave)}
   else{finalCount++;reply=v}
 }})
})
try{
 server.listen(0,'127.0.0.1');await once(server,'listening')
 const port=server.address().port,ownedPath='/fictional/owned-speech.sock'
 net.createConnection=options=>{
   assert.deepEqual(options,{path:ownedPath})
   const s=client=nativeConnect({host:'127.0.0.1',port,writableHighWaterMark:1})
   if(mode==='backpressure'){
     s.cork()
     const write=s.write.bind(s);s.write=(...args)=>{const ok=write(...args);if(!ok)blockedWrite=true;return ok}
   }
   return s
 }
 syncBuiltinESMExports()
 const {runSpeechChannel}=await import(pathToFileURL(join(moduleDir,'speech-bridge.mjs')))
 const result=await runSpeechChannel(g,secret,ownedPath,controller,async({audio,frames,signal,current})=>{
   calls++;assert.deepEqual(audio,wave);assert.equal(frames,1);assert.ok(current())
   if(mode==='late'){
     const ended=new Promise(resolve=>signal.addEventListener('abort',()=>{aborted=true;resolve()},{once:true}))
     peer.resetAndDestroy();await ended
   }
   return 'fictional complete transcript'
 }).then(value=>({ok:true,value}),error=>({ok:false,message:error.message}))
 await new Promise(r=>setTimeout(r,60)) // allow actual late errors/rejections to surface under strict mode
 if(mode==='backpressure'){
   assert.equal(blockedWrite,true);assert.equal(controller.signal.aborted,true)
   assert.equal(result.ok,false);assert.equal(calls,0);assert.equal(finalCount,0)
 }else if(mode==='late'){
   assert.equal(aborted,true);assert.equal(result.ok,false);assert.equal(calls,1);assert.equal(finalCount,0)
 }else{
   assert.equal(result.ok,true);assert.equal(calls,1);assert.equal(readyCount,1);assert.equal(finalCount,1)
   assert.equal(reply.text,'fictional complete transcript');assert.equal(reply.proof,original.speechFinalProof(secret,g,result.value))
 }
 console.log(JSON.stringify({mode,actualNodeSocket:true,actualBackpressure:blockedWrite,actualAbort:controller.signal.aborted,calls,finalCount,ownedLocalOnly:true}))
}finally{
 net.createConnection=nativeConnect;syncBuiltinESMExports()
 client?.destroy();peer?.destroy();if(server.listening)await new Promise(r=>server.close(r))
}
