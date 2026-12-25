// MIT. Explicit two-final private Unix speech receiver building on the
// original speech channel. Not wired to installed P7 or automatically run.
import {constants,openSync,closeSync,fstatSync,readSync,lstatSync,realpathSync} from 'node:fs'
import {join} from 'node:path'
import {revisionSpeechOffer} from './revision-speech-contract.mjs'
import {speechGoalHash,speechFinalProof} from './speech-contract.mjs'
import {runSpeechChannel} from './speech-bridge.mjs'
const privateRoot=root=>{try{const s=lstatSync(root);return realpathSync(root)===root&&s.isDirectory()&&!s.isSymbolicLink()&&s.uid===process.getuid()&&(s.mode&0o777)===0o700}catch{return false}}
export function readRevisionRecord(root,name){
  if(!privateRoot(root)||!['speech-1.offer','speech-2.offer','task-1.offer','task-2.offer','onset-2.offer'].includes(name))return null
  let fd
  try{
    fd=openSync(join(root,name),constants.O_RDONLY|constants.O_NOFOLLOW|constants.O_NONBLOCK)
    const s=fstatSync(fd)
    if(!s.isFile()||s.uid!==process.getuid()||s.nlink!==1||(s.mode&0o777)!==0o600||!s.size||s.size>4096)return null
    const buffer=Buffer.alloc(4097),n=readSync(fd,buffer,0,buffer.length,0)
    if(n!==s.size)return null
    const text=buffer.subarray(0,n).toString('utf8'),value=JSON.parse(text)
    return JSON.stringify(value)===text?value:null
  }catch{return null}finally{if(fd!==undefined)closeSync(fd)}
}
function consume(root,nonce){
  try{const fd=openSync(join(root,'used-revision-'+nonce),constants.O_WRONLY|constants.O_CREAT|constants.O_EXCL|constants.O_NOFOLLOW,0o600);closeSync(fd);return true}catch{return false}
}
export async function runRevisionSpeechChannel({root,secret,context,controller,transcribe}){
  if(!(controller instanceof AbortController)||controller.signal.aborted||typeof transcribe!=='function'||![1,2].includes(context?.revision))throw Error('KOUWEN_REVISION_SPEECH_DENIED')
  const raw=readRevisionRecord(root,`speech-${context.revision}.offer`),offer=revisionSpeechOffer(raw,secret,context)
  if(!offer)throw Error('KOUWEN_REVISION_SPEECH_DENIED')
  const path=join(root,`speech-${context.revision}.sock`),s=lstatSync(path),g=offer.speech
  if(!s.isSocket()||s.uid!==process.getuid()||(s.mode&0o777)!==0o600||!consume(root,g.nonce))throw Error('KOUWEN_REVISION_SPEECH_DENIED')
  let text=null
  const goalHash=await runSpeechChannel(g,secret,path,controller,async scope=>{text=await transcribe(scope);return text})
  if(controller.signal.aborted&&goalHash===null||!text||speechGoalHash(text)!==goalHash)throw Error('KOUWEN_REVISION_SPEECH_DENIED')
  // runSpeechChannel actually sent this final on the exact consumed peer.
  // The later original Host task offer must bind it before creating work.
  const final=Object.freeze({kind:'speech-final',nonce:g.nonce,requestId:g.requestId,frames:g.frames,audioHash:g.audioHash,
    goalHash,text,proof:speechFinalProof(secret,g,goalHash)})
  return Object.freeze({offer,final})
}
