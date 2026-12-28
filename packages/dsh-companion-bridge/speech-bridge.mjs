// MIT. Private speech over the original paired official runtime. No task
// creation and no installed-plugin default entrypoint: caller owns lease,
// socket identity, credential-change/Stop signal, and actual provider scope.
import {createConnection} from 'node:net'
import {once} from 'node:events'
import {speechReady,speechFinalProof,speechGoalHash,validSpeechAudio,listeningSpeechReady,listeningSpeechFinal,nativeListeningReady,nativeListeningFinal} from './speech-contract.mjs'
function readAudio(socket,signal,size){
  return new Promise((resolve,reject)=>{
    let n=0,parts=[]
    const cleanup=()=>{socket.off('data',data);socket.off('close',fail);signal.removeEventListener('abort',fail)}
    const fail=()=>{cleanup();parts=[];reject(Error('KOUWEN_SPEECH_DENIED'))}
    const data=chunk=>{
      n+=chunk.length;if(n>size)return fail()
      parts.push(chunk)
      if(n===size){cleanup();resolve(Buffer.concat(parts));parts=[]}
    }
    socket.on('data',data);socket.once('close',fail);signal.addEventListener('abort',fail,{once:true})
    if(signal.aborted)fail()
  })
}
export function runSpeechChannel(g,secret,path,controller,transcribe){
  return runSpeechWire(g,secret,path,controller,transcribe,0)
}
export function runListeningSpeechChannel(g,secret,path,controller,transcribe){
  return runSpeechWire(g,secret,path,controller,transcribe,1)
}
export function runNativeListeningSpeechChannel(g,secret,path,controller,transcribe){
  return runSpeechWire(g,secret,path,controller,transcribe,2)
}
async function runSpeechWire(g,secret,path,controller,transcribe,mode){
  const listening=mode!==0,native=mode===2
  const signal=controller.signal
  const current=()=>!signal.aborted&&Date.now()<g.expiresAtMs
  const timeout=setTimeout(()=>controller.abort(),Math.max(1,g.expiresAtMs-Date.now()))
  let socket
  try{
    if(!current())throw Error('KOUWEN_SPEECH_DENIED')
    socket=createConnection({path})
    socket.on('error',()=>controller.abort())
    socket.once('close',()=>controller.abort())
    await once(socket,'connect',{signal})
    if(!current())throw Error('KOUWEN_SPEECH_DENIED')
    const read=readAudio(socket,signal,44+g.frames*960)
    const ids=listening?{generation:g.generation,epoch:g.epoch,ordinal:g.ordinal}:{}
    if(native)Object.assign(ids,{scopeRevision:g.scopeRevision,receiverConfiguration:g.receiverConfiguration})
    const ready={kind:'speech-ready',nonce:g.nonce,requestId:g.requestId,
      protocol:native?'kouwen-native-listening-speech-v2':listening?'kouwen-listening-speech-v2':'kouwen-speech-v1',
      proof:native?nativeListeningReady(secret,g):listening?listeningSpeechReady(secret,g):speechReady(secret,g),...ids}
    if(!socket.write(Buffer.from(JSON.stringify(ready)+'\n')))throw Error('KOUWEN_SPEECH_DENIED')
    const audio=await read
    socket.on('data',()=>controller.abort())
    if(!current()||!validSpeechAudio(g,audio))throw Error('KOUWEN_SPEECH_DENIED')
    const text=await transcribe({audio,frames:g.frames,signal,current})
    if(!current()||typeof text!=='string'||text.trim()!==text||!text||Array.from(text).length>2000||
       /[\p{Cc}\p{Cf}\p{Cs}\p{Zl}\p{Zp}]/u.test(text))throw Error('KOUWEN_SPEECH_DENIED')
    const goalHash=speechGoalHash(text)
    const reply={kind:'speech-final',nonce:g.nonce,requestId:g.requestId,frames:g.frames,audioHash:g.audioHash,
      goalHash,text,proof:native?nativeListeningFinal(secret,g,goalHash):listening?listeningSpeechFinal(secret,g,goalHash):speechFinalProof(secret,g,goalHash),...ids}
    if(!socket.write(Buffer.from(JSON.stringify(reply)+'\n')))throw Error('KOUWEN_SPEECH_DENIED')
    return goalHash
  }finally{
    clearTimeout(timeout)
    if(socket&&!socket.destroyed){
      const done=once(socket,'finish',{signal:AbortSignal.timeout(500)}).catch(()=>{})
      socket.end();await done;socket.destroy()
    }
  }
}


// This lane owns only one ASR request, not any DSH Agent/Session. A
// cooperative AbortSignal is a local veto; wait for the async provider
// actually to unwind before admitting another segment.
export function createListeningSpeechLane({run,consume,wake}){
  if(![run,consume,wake].every(x=>typeof x==='function'))throw Error('KOUWEN_LISTENING_DENIED')
  let active=null,last=null,retired=false
  function accept(g,path){
    // g is the internally parsed, HMAC-checked grant. No parser/source can
    // treat an old nonce, regressed generation or repeated ordinal as new.
    if(retired||active||!g||!Number.isSafeInteger(g.generation)||g.generation<1||
       !Number.isSafeInteger(g.epoch)||g.epoch<0||!Number.isSafeInteger(g.ordinal)||g.ordinal<1||
       Date.now()>=g.expiresAtMs||
       (last!==null&&(g.generation<last[0]||
         g.generation===last[0]&&(g.epoch!==last[1]||g.ordinal<=last[2]||
           (g.scopeRevision??null)!==last[3]||(g.receiverConfiguration??null)!==last[4])))||
       !consume(g))return false
    last=[g.generation,g.epoch,g.ordinal,g.scopeRevision??null,g.receiverConfiguration??null]
    const a={controller:new AbortController()}
    active=a
    void (async()=>{
      try{await run(g,path,a.controller)}
      catch{} // unconfirmed utterance is never replayed or delegated
      finally{if(active===a){active=null;if(!retired)wake()}}
    })()
    return true
  }
  function revoke(){retired=true;active?.controller.abort()}
  return Object.freeze({accept,revoke,busy:()=>active!==null,retired:()=>retired})
}
