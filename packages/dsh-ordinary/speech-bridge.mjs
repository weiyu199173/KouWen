// MIT. Private speech over the original paired official runtime. No task
// creation and no installed-plugin default entrypoint: caller owns lease,
// socket identity, credential-change/Stop signal, and actual provider scope.
import {createConnection} from 'node:net'
import {once} from 'node:events'
import {speechReady,speechFinalProof,speechGoalHash,validSpeechAudio} from './speech-contract.mjs'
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
export async function runSpeechChannel(g,secret,path,controller,transcribe){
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
    const ready={kind:'speech-ready',nonce:g.nonce,requestId:g.requestId,protocol:'kouwen-speech-v1',proof:speechReady(secret,g)}
    const read=readAudio(socket,signal,44+g.frames*960)
    // Both operations belong to this task. In particular, a socket error
    // aborts the audio reader synchronously while the ready write may be
    // waiting for drain. Attach the rejection handlers in the same turn,
    // before any write can throw, block, or emit an abort. Promise.all
    // still propagates failures to the existing owned caller; no retry.
    const write=Promise.resolve().then(()=>{
      if(!current())throw Error('KOUWEN_SPEECH_DENIED')
      if(!socket.write(Buffer.from(JSON.stringify(ready)+'\n')))return once(socket,'drain',{signal})
    })
    const [audio]=await Promise.all([read,write])
    socket.on('data',()=>controller.abort())
    if(!current()||!validSpeechAudio(g,audio))throw Error('KOUWEN_SPEECH_DENIED')
    const text=await transcribe({audio,frames:g.frames,signal,current})
    if(!current()||typeof text!=='string'||text.trim()!==text||!text||Buffer.byteLength(text,'utf8')>24576||
       /[\p{Cc}\p{Cf}\p{Cs}\p{Zl}\p{Zp}]/u.test(text))throw Error('KOUWEN_SPEECH_DENIED')
    const goalHash=speechGoalHash(text)
    const reply={kind:'speech-final',nonce:g.nonce,requestId:g.requestId,frames:g.frames,audioHash:g.audioHash,
      goalHash,text,proof:speechFinalProof(secret,g,goalHash)}
    // The original Python bounded signed-line reader is the exact transport
    // limit. Long transcripts are never clipped into a different command.
    const line=Buffer.from(JSON.stringify(reply)+'\n')
    if(line.byteLength>24577)throw Error('KOUWEN_SPEECH_DENIED')
    if(!socket.write(line))await once(socket,'drain',{signal})
    return goalHash
  }finally{
    clearTimeout(timeout)
    if(socket&&!socket.destroyed){
      const done=once(socket,'finish',{signal:AbortSignal.timeout(500)}).catch(()=>{})
      socket.end();await done;socket.destroy()
    }
  }
}
