// MIT. One original private DSH pairing; only an exact Root accepted
// clarification may be read by the original selected DeepSeek TTS provider.
// No renderer text endpoint, credential copy, persistent audio or real device here.
import {openSync,closeSync,readSync,fstatSync,lstatSync,realpathSync,writeFileSync,renameSync,unlinkSync,constants} from 'node:fs'
import {join,basename} from 'node:path'
import {createConnection} from 'node:net'
import {once} from 'node:events'
import {createHash,createHmac,timingSafeEqual} from 'node:crypto'
import {createClarificationTts,rootSpeechPreference} from './clarification-tts.mjs'

const KIND='root-clarification-tts',DOMAIN='kouwen-root-clarification-tts'
const F=['kind','nonce','requestId','textHash']
const hex=(s,n)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/.test(s)
const reqId=s=>typeof s==='string'&&/^[a-f0-9]{24,64}$/.test(s)
const exact=(x,k)=>x&&typeof x==='object'&&!Array.isArray(x)&&Object.keys(x).length===k.length&&k.every(v=>Object.hasOwn(x,v))
const digest=s=>createHash('sha256').update(s).digest('hex')
const mac=(secret,a)=>createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(a)).digest('hex')
const equal=(a,b)=>hex(a,64)&&hex(b,64)&&timingSafeEqual(Buffer.from(a,'hex'),Buffer.from(b,'hex'))
const identity=s=>String(s.dev)+':'+String(s.ino)
const dirId=p=>{try{const s=lstatSync(p,{bigint:true});return realpathSync(p)===p&&s.isDirectory()&&s.uid===BigInt(process.getuid())&&(s.mode&0o777n)===0o700n?identity(s):null}catch{return null}}
const socketId=p=>{try{const s=lstatSync(p,{bigint:true});return s.isSocket()&&s.uid===BigInt(process.getuid())&&(s.mode&0o777n)===0o600n?identity(s):null}catch{return null}}
const statuses=['not_admitted','withdrawn','unknown','stream_ended']
export const WORK_SPEECH_TEXT=Object.freeze({"dsh_received":"DSH 已接收这项任务，正在处理。","dsh_result":"DSH 已返回本次任务结果，请在工作台查看。","dsh_unconfirmed":"这次没有得到 DSH 的确定结果。","visual_no_input":"这次还没有完成电脑操作。","visual_review":"这次的电脑操作结果需要你核对。","visual_observed":"已经查看当前桌面，没有执行电脑操作。","visual_unknown":"还没确认这次电脑操作是否成功，不会重复操作。","web_result":"查到了公开资料，结果已经显示。","web_empty":"这次没能查到可核对的资料。"})
function validWorkReceipt(r,g){
 return exact(r,['rootRequestId','taskId','revision','status'])&&reqId(r.rootRequestId)&&r.rootRequestId!==g.requestId&&
   hex(r.taskId,32)&&Number.isSafeInteger(r.revision)&&r.revision>0&&typeof r.status==='string'&&Object.hasOwn(WORK_SPEECH_TEXT,r.status)&&
   digest(WORK_SPEECH_TEXT[r.status])===g.textHash
}

export function verifyClarificationTtsGrant(g,secret){
  if(!hex(secret,64)||g?.kind!==KIND||!hex(g.nonce,64)||!reqId(g.requestId)||!hex(g.textHash,64))return null
  if(exact(g,[...F,'receipt','mac'])&&validWorkReceipt(g.receipt,g))
    return equal(g.mac,mac(secret,[DOMAIN+'-work-grant-v1',...F.map(k=>g[k]),g.receipt]))?g:null
  return exact(g,[...F,'mac'])&&equal(g.mac,mac(secret,[DOMAIN+'-grant-v1',...F.map(k=>g[k])]))?g:null
}
function readGrant(root,secret){
  let fd
  try{
    fd=openSync(join(root,KIND+'-grant.json'),constants.O_RDONLY|constants.O_NOFOLLOW|constants.O_NONBLOCK)
    const s=fstatSync(fd,{bigint:true})
    if(!s.isFile()||s.uid!==BigInt(process.getuid())||s.nlink!==1n||(s.mode&0o777n)!==0o600n||s.size<1n||s.size>1024n)return null
    const b=Buffer.alloc(1025),n=readSync(fd,b,0,b.length,0);if(BigInt(n)!==s.size)return null
    const text=b.subarray(0,n).toString('utf8'),g=JSON.parse(text)
    return JSON.stringify(g)===text&&verifyClarificationTtsGrant(g,secret)?{g,id:identity(s)}:null
  }catch{return null}finally{if(fd!==undefined)closeSync(fd)}
}
const common=g=>({nonce:g.nonce,requestId:g.requestId,textHash:g.textHash})
const proof=(secret,g,k,...args)=>mac(secret,[DOMAIN+'-'+k+'-v1',g.nonce,g.requestId,g.textHash,...(g.receipt?[g.receipt]:[]),...args])
export function clarificationTtsFrame(secret,g,k,fields={},...args){
  return {kind:KIND+'-'+k,...common(g),...fields,proof:proof(secret,g,k,...args)}
}
function one(socket,signal){
  return new Promise((resolve,reject)=>{
    let b=Buffer.alloc(0)
    const cleanup=()=>{socket.off('data',on);socket.off('close',fail);signal.removeEventListener('abort',fail)}
    const fail=()=>{cleanup();reject(Error('clarification output unavailable'))}
    const on=x=>{
      b=Buffer.concat([b,x]);if(b.length>4096)return fail();const n=b.indexOf(10)
      if(n<0)return;if(n!==b.length-1)return fail();cleanup()
      try{const t=b.subarray(0,n).toString('utf8'),v=JSON.parse(t);if(JSON.stringify(v)!==t)throw Error();resolve(v)}catch{reject(Error('clarification output denied'))}
    }
    socket.on('data',on);socket.once('close',fail);signal.addEventListener('abort',fail,{once:true});if(signal.aborted)fail()
  })
}
const matches=(v,expected)=>exact(v,Object.keys(expected))&&Object.entries(expected).every(([k,x])=>k==='proof'?equal(v[k],x):v[k]===x)
// Bounded in-memory PCM blocks are flow-control granularity, not an utterance
// length restriction. Only a current authenticated speaker ACK advances the
// original TTS stream. The adapter invokes begin() before any synthesis.
export function createClarificationWireSink(socket,secret,g,controller,live){
  let seq=0,rate=0,opened=false
  const frame=(k,fields,...args)=>clarificationTtsFrame(secret,g,k,fields,...args)
  const check=()=>!controller.signal.aborted&&live()===true&&!socket.destroyed
  async function exchange(out,expect,pcm=null){
    if(!check())return false
    const signal=controller.signal,read=one(socket,signal)
    const write=Promise.resolve().then(async()=>{
      if(!check())throw Error('retired clarification output')
      const head=Buffer.from(JSON.stringify(out)+'\n')
      if(!socket.write(pcm?Buffer.concat([head,pcm]):head))await once(socket,'drain',{signal})
    })
    const [ack]=await Promise.all([read,write])
    return check()&&matches(ack,expect)
  }
  return Object.freeze({
    current:check,
    async begin(sampleRate,voice){
      if(opened||!Number.isSafeInteger(sampleRate)||sampleRate<=0||!['tide','stella'].includes(voice)||!check())return false
      rate=sampleRate
      opened=await exchange(frame('begin',{sampleRate,channels:1,encoding:'pcm-s16le',voice},sampleRate,1,'pcm-s16le',voice),frame('begin-ack',{},sampleRate,voice))
      return opened
    },
    async chunk(data){
      if(!opened||!(data instanceof Uint8Array)||data.byteLength%2||!check())return false
      const step=Math.max(2,Math.min(8192,Math.floor(rate*.16)*2))
      for(let off=0;off<data.byteLength;off+=step){
        if(!check())return false
        const pcm=Buffer.from(data.subarray(off,off+step)),hash=digest(pcm),number=++seq
        if(!await exchange(frame('pcm',{seq:number,bytes:pcm.length,hash},number,pcm.length,hash),frame('pcm-ack',{seq:number},number,hash),pcm))return false
      }
      return check()
    },
    async end(){if(!opened||!check())return false;const ok=await exchange(frame('end',{seq},seq),frame('end-ack',{seq},seq));if(ok)opened=false;return ok},
    abort(){controller.abort();socket.destroy()}
  })
}
export function startRootClarificationTtsCarrier(ctx,{root,secret,ownerCurrent,claimClarification}={}){
  const rootId=typeof root==='string'&&dirId(root)
  if(!rootId||!hex(secret,64)||typeof ownerCurrent!=='function'||typeof claimClarification!=='function')return null
  let closed=false,active=null,ready=null,readyId=null
  const owner={},spent=new Set()
  const owns=()=>{try{return !closed&&dirId(root)===rootId&&ownerCurrent()===true}catch{return false}}
  const live=a=>{if(!owns()||active!==a||a.controller.signal.aborted||socketId(a.path)!==a.socketId)return false
    const row=readGrant(root,secret)
    return !!row&&row.id===a.grantId&&JSON.stringify(row.g)===JSON.stringify(a.g)}
  const adapter=createClarificationTts(ctx,{owner,enabled:owns,current:r=>!!active&&live(active)&&
    r.requestId===active.g.requestId&&r.textHash===active.g.textHash,
    // Trusted same private Host signs an exact actual local Task receipt,
    // not a generated model answer. Only the closed phrase corresponding
    // to that receipt can be synthesized, after the original peer/current
    // check. No renderer-provided text and no task content goes to TTS.
    claim:(_owner,r)=>{
      const a=active
      return a?.g.receipt&&live(a)&&r.requestId===a.g.requestId&&r.textHash===a.g.textHash&&validWorkReceipt(a.g.receipt,a.g)
        ?Object.freeze({requestId:r.requestId,kind:'work_status',text:WORK_SPEECH_TEXT[a.g.receipt.status]})
        :claimClarification(r)
    },digest})
  const readyPath=join(root,KIND+'-ready.json'),temp=join(root,KIND+'-ready.next')
  const fileId=p=>{try{const s=lstatSync(p,{bigint:true});return s.isFile()&&s.uid===BigInt(process.getuid())&&s.nlink===1n&&(s.mode&0o777n)===0o600n?identity(s):false}catch(e){return e?.code==='ENOENT'?null:false}}
  // Independent settings-only proof. System mode needs no mounted cloud
  // TTS and no network. A missing/unreadable or expired record denies output.
  const prefsPath=join(root,'root-speech-preferences.json'),prefsTemp=join(root,'root-speech-preferences.next')
  let prefsId=null,lastPrefs=null,lastPrefsAt=0
  function retirePreferences(){
    try{if(prefsId&&dirId(root)===rootId&&fileId(prefsPath)===prefsId)unlinkSync(prefsPath)}catch{}
    prefsId=null;lastPrefs=null;lastPrefsAt=0
  }
  function publishPreferences(){
    const p=owns()?rootSpeechPreference(ctx):null
    if(!p){retirePreferences();return}
    const value=JSON.stringify(p),now=Date.now()
    if(value===lastPrefs&&now-lastPrefsAt<2000)return
    let ownTemp=null
    try{
      if(fileId(prefsPath)!==prefsId)return
      const row={kind:'root-speech-preferences',...p,issuedMs:now,
        proof:mac(secret,['kouwen-root-speech-preferences-v1',basename(root),p.revision,p.mode,p.voice,p.systemVoice,p.rate,now])}
      writeFileSync(prefsTemp,JSON.stringify(row),{flag:'wx',mode:0o600})
      ownTemp=fileId(prefsTemp)
      if(!ownTemp||!owns()||fileId(prefsPath)!==prefsId||fileId(prefsTemp)!==ownTemp)return
      renameSync(prefsTemp,prefsPath);ownTemp=null;prefsId=fileId(prefsPath)
      lastPrefs=value;lastPrefsAt=now
    }catch{}finally{try{if(ownTemp&&dirId(root)===rootId&&fileId(prefsTemp)===ownTemp)unlinkSync(prefsTemp)}catch{}}
  }
  function publish(yes){
    if(!owns()||ready===yes)return
    let old=null
    try{
      if(fileId(readyPath)!==readyId)return
      writeFileSync(temp,JSON.stringify({kind:KIND+'-ready',configured:yes,proof:mac(secret,[DOMAIN+'-ready-v1',basename(root),yes])}),{flag:'wx',mode:0o600})
      old=fileId(temp);if(!old||!owns()||fileId(readyPath)!==readyId||fileId(temp)!==old)return
      renameSync(temp,readyPath);old=null;readyId=fileId(readyPath);ready=yes
    }catch{}finally{try{if(old&&dirId(root)===rootId&&fileId(temp)===old)unlinkSync(temp)}catch{}}
  }
  async function run(a){
    const g=a.g,c=a.controller;let socket=null
    try{
      if(!live(a))return
      socket=createConnection({path:a.path})
      socket.on('error',()=>c.abort());socket.once('close',()=>c.abort())
      await once(socket,'connect',{signal:c.signal});if(!live(a))return
      const read=one(socket,c.signal)
      const write=Promise.resolve().then(async()=>{if(!live(a))throw Error();if(!socket.write(JSON.stringify(clarificationTtsFrame(secret,g,'local-ready'))+'\n'))await once(socket,'drain',{signal:c.signal})})
      const [start]=await Promise.all([read,write])
      if(!live(a)||!matches(start,clarificationTtsFrame(secret,g,'start')))return
      const result=await adapter.run(owner,{requestId:g.requestId,textHash:g.textHash},c.signal,
        createClarificationWireSink(socket,secret,g,c,()=>live(a)))
      if(live(a)&&statuses.includes(result?.status)&&!socket.destroyed)
        socket.end(JSON.stringify(clarificationTtsFrame(secret,g,'result',{status:result.status},result.status))+'\n')
    }catch{}finally{
      if(socket&&!socket.destroyed){const done=once(socket,'finish',{signal:AbortSignal.timeout(1000)}).catch(()=>{});socket.end();await done;socket.destroy()}
      c.abort();if(active===a)active=null
    }
  }
  return Object.freeze({poll(){
    if(!owns()){retirePreferences();active?.controller.abort();return}
    publishPreferences();
    const yes=adapter.available();publish(yes)
    if(active){if(!live(active)||!yes)active.controller.abort();return}
    if(!yes||ready!==true)return
    const path=join(root,KIND+'.sock'),s=socketId(path),row=s&&readGrant(root,secret),g=row?.g
    if(!g||spent.has(g.nonce)||spent.has(g.requestId))return
    spent.add(g.nonce);spent.add(g.requestId)
    active={g,path,socketId:s,grantId:row.id,controller:new AbortController()};void run(active)
  },close(){retirePreferences();closed=true;adapter.close();active?.controller.abort();try{if(readyId&&dirId(root)===rootId&&fileId(readyPath)===readyId)unlinkSync(readyPath)}catch{}}})
}
