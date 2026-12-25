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
    const read=readAudio(socket,signal,44+g.frames*960)
    const ready={kind:'speech-ready',nonce:g.nonce,requestId:g.requestId,protocol:'kouwen-speech-v1',proof:speechReady(secret,g)}
    if(!socket.write(Buffer.from(JSON.stringify(ready)+'\n')))throw Error('KOUWEN_SPEECH_DENIED')
    const audio=await read
    socket.on('data',()=>controller.abort())
    if(!current()||!validSpeechAudio(g,audio))throw Error('KOUWEN_SPEECH_DENIED')
    const text=await transcribe({audio,frames:g.frames,signal,current})
    if(!current()||typeof text!=='string'||text.trim()!==text||!text||Array.from(text).length>2000||
       /[\p{Cc}\p{Cf}\p{Cs}\p{Zl}\p{Zp}]/u.test(text))throw Error('KOUWEN_SPEECH_DENIED')
    const goalHash=speechGoalHash(text)
    const reply={kind:'speech-final',nonce:g.nonce,requestId:g.requestId,frames:g.frames,audioHash:g.audioHash,
      goalHash,text,proof:speechFinalProof(secret,g,goalHash)}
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
