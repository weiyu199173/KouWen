// Existing private pair transport, no public Remote, server or new model.
import {createHmac,timingSafeEqual,createHash} from 'node:crypto'
import {constants,openSync,readSync,closeSync,fstatSync,lstatSync,realpathSync,writeFileSync,fsyncSync,linkSync,unlinkSync} from 'node:fs'
import {join,isAbsolute} from 'node:path'
import {createConnection} from 'node:net'
import {verifyLocalMemoryGrant} from './owner-connector.mjs'
const MAX=8192
const hex=(s,n)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/u.test(s)
const exact=(x,keys)=>x&&typeof x==='object'&&!Array.isArray(x)&&Object.keys(x).length===keys.length&&keys.every(k=>Object.hasOwn(x,k))
const fields=['nonce','taskId','revision','requestId','sessionId']
const own=(g,x)=>fields.every(k=>x[k]===g[k])
const mac=(secret,values)=>hex(secret,64)?createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(values)).digest('hex'):null
const equals=(a,b)=>hex(a,64)&&hex(b,64)&&timingSafeEqual(Buffer.from(a,'hex'),Buffer.from(b,'hex'))
export const memoryReadyMac=(secret,g)=>mac(secret,['kouwen-memory-ready-v1',...fields.map(k=>g[k])])
export const memoryGoalMac=(secret,g)=>mac(secret,['kouwen-memory-goal-v1',...fields.map(k=>g[k]),g.goalHash])
export const memoryReceiptMac=(secret,r)=>mac(secret,['kouwen-memory-receipt-v1',...fields.map(k=>r[k]),r.status,r.modelPosts,r.commandId,r.text])
const project=g=>Object.fromEntries(fields.map(k=>[k,g[k]]))
const privateRoot=p=>{try{const s=lstatSync(p);return isAbsolute(p)&&realpathSync(p)===p&&s.isDirectory()&&s.uid===process.getuid()&&(s.mode&0o777)===0o700}catch{return false}}
function privateSocket(p){try{const s=lstatSync(p);return s.isSocket()&&s.uid===process.getuid()&&(s.mode&0o777)===0o600}catch{return false}}
// Only the already verified original owner/citation caller publishes this
// readiness. The connector's actual pinned identity is the sole source of
// device/inode, and the paired root already owns the private carrier.
export function publishMemoryOwnerReady({root,secret,epoch,taskId,revision,originalRequestId,sessionId,connector}){
  if(!privateRoot(root)||!hex(secret,64)||!hex(epoch,32)||!hex(taskId,32)||!Number.isSafeInteger(revision)||revision<1||
    !hex(originalRequestId,24)||typeof sessionId!=='string'||!/^session-[a-f0-9]{32}$/u.test(sessionId)||
    connector?.status()!=='remember'||connector.identity?.length!==2)return false
  const [device,inode]=connector.identity
  if(![device,inode].every(s=>typeof s==='string'&&/^(?:0|[1-9][0-9]{0,23})$/u.test(s)))return false
  const record={kind:'memory-owner-ready',epoch,taskId,revision,originalRequestId,sessionId,device,inode}
  record.mac=mac(secret,['kouwen-memory-owner-ready-v1',epoch,taskId,revision,originalRequestId,sessionId,device,inode])
  const tmp=join(root,'memory-owner-ready.tmp'),target=join(root,'memory-owner-ready.json')
  let fd,created=false
  try{
    try{lstatSync(target);return false}catch(e){if(e.code!=='ENOENT')return false}
    fd=openSync(tmp,constants.O_WRONLY|constants.O_CREAT|constants.O_EXCL|constants.O_NOFOLLOW,0o600);created=true
    writeFileSync(fd,JSON.stringify(record));fsyncSync(fd);closeSync(fd);fd=undefined
    linkSync(tmp,target);unlinkSync(tmp);created=false;return true
  }catch{return false}finally{if(fd!==undefined)closeSync(fd);if(created)try{unlinkSync(tmp)}catch{}}
}
function readGrant(root,secret){
  let fd
  try{
    fd=openSync(join(root,'memory-grant.json'),constants.O_RDONLY|constants.O_NOFOLLOW)
    const s=fstatSync(fd)
    if(!s.isFile()||s.uid!==process.getuid()||s.nlink!==1||(s.mode&0o777)!==0o600||s.size>2048||s.size===0)return null
    const b=Buffer.alloc(2049),n=readSync(fd,b,0,b.length,0)
    if(n!==s.size)return null
    const text=b.subarray(0,n).toString('utf8'),raw=JSON.parse(text)
    if(JSON.stringify(raw)!==text)return null
    return verifyLocalMemoryGrant(secret,raw)?raw:null
  }catch{return null}finally{if(fd!==undefined)closeSync(fd)}
}
// The same actual connector is called for real Unix IO and controlled
// software exchange; model payload is neither generated nor sent here.
export async function exchangeLocalMemory({raw,secret,owner,connector,agent,citation,signal,exchange}){
  const g=verifyLocalMemoryGrant(secret,raw)
  if(!g||signal?.aborted||agent?.session?.id!==g.sessionId)return 'not_admitted'
  const hello={kind:'memory_ready',...project(g),mac:memoryReadyMac(secret,g)}
  const request=await exchange.sendReadyReadGoal(hello,signal)
  if(!exact(request,['kind',...fields,'goal','mac'])||request.kind!=='memory_goal'||!own(g,request)||
    typeof request.goal!=='string'||Buffer.byteLength(request.goal)>4096||
    !equals(request.mac,memoryGoalMac(secret,g))||createHash('sha256').update(request.goal,'utf8').digest('hex')!==g.goalHash||
    signal.aborted)return 'not_admitted'
  const result=await connector.run(owner,{raw,text:request.goal,agent,citation},signal)
  const status=result?.status
  if(result?.kind!=='local_memory_command'||result.modelPosts!==0||!['not_admitted','unknown','rejected','completed'].includes(status))return 'unknown'
  const known=['completed','rejected'].includes(status)
  if(known&&(result.sessionId!==g.sessionId||result.requestId!==g.requestId||typeof result.commandId!=='string'||
    result.commandId.length>128||typeof result.text!=='string'||Buffer.byteLength(result.text)>4096))return 'unknown'
  const reply={kind:'memory_receipt',...project(g),status,modelPosts:0,commandId:known?result.commandId:null,text:known?result.text:null}
  reply.mac=memoryReceiptMac(secret,reply)
  if(signal.aborted)return 'unknown'
  await exchange.sendReceipt(reply,signal)
  return status
}
function write(socket,record,signal){
  if(signal.aborted||socket.destroyed)throw Error('KOUWEN_MEMORY_CHANNEL')
  const bytes=JSON.stringify(record)+'\n'
  if(Buffer.byteLength(bytes)>MAX)throw Error('KOUWEN_MEMORY_CHANNEL')
  return new Promise((resolve,reject)=>socket.write(bytes,e=>e?reject(e):resolve()))
}
function read(socket,signal){
  return new Promise((resolve,reject)=>{
    let total=Buffer.alloc(0)
    const clean=()=>{socket.off('data',incoming);socket.off('close',failed);socket.off('error',failed);signal.removeEventListener('abort',failed)}
    const failed=()=>{clean();reject(Error('KOUWEN_MEMORY_CHANNEL'))}
    const incoming=chunk=>{
      if(total.length+chunk.length>MAX)return failed()
      total=Buffer.concat([total,chunk]);const end=total.indexOf(10)
      if(end<0)return
      if(end!==total.length-1)return failed()
      clean()
      try{const text=total.subarray(0,end).toString('utf8'),record=JSON.parse(text)
        if(JSON.stringify(record)!==text)throw Error('KOUWEN_MEMORY_CHANNEL');resolve(record)}catch(e){reject(e)}
    }
    socket.on('data',incoming);socket.on('close',failed);socket.on('error',failed);signal.addEventListener('abort',failed,{once:true})
    if(signal.aborted)failed()
  })
}
// Keep actual physical peer loss wired into the complete command lifetime,
// not just the initial JSONL read. A disconnected holder cannot keep an
// admitted helper running, and an old retired socket cannot revoke a later
// exchange. Completion already delivered remains a separate receipt.
export function ownSocketLifetime(socket,signal,deadlineSignal){
  const disconnected=new AbortController()
  const abort=()=>disconnected.abort()
  socket.on('close',abort);socket.on('error',abort)
  const local=AbortSignal.any([signal,deadlineSignal,disconnected.signal])
  const stop=()=>socket.destroy()
  local.addEventListener('abort',stop,{once:true})
  if(local.aborted)stop()
  let closed=false
  return {signal:local,retire(){if(closed)return;closed=true;socket.off('close',abort);socket.off('error',abort);local.removeEventListener('abort',stop)}}
}
// Caller supplies the original trusted current Session citation from signed
// joint handoff. No filesystem discovery, credentials or observer app.
export async function runLocalMemorySocket({root,secret,owner,connector,agent,citation,signal}){
  if(!signal||signal.aborted||!privateRoot(root))return 'not_admitted'
  const raw=readGrant(root,secret),path=join(root,'memory.sock')
  if(!raw||!privateSocket(path))return 'not_admitted'
  const g=verifyLocalMemoryGrant(secret,raw)
  if(!g||agent?.session?.id!==g.sessionId||connector.claimTransport(owner,raw)!==true)return 'not_admitted'
  let socket
  try{
    socket=createConnection({path});socket.on('error',()=>{})
    const lifetime=ownSocketLifetime(socket,signal,AbortSignal.timeout(Math.max(1,g.expiresAtMs-Date.now()))),local=lifetime.signal
    try{
      await new Promise((resolve,reject)=>{
        const cleanup=()=>{socket.off('connect',ok);socket.off('error',bad);socket.off('close',bad);local.removeEventListener('abort',bad)}
        const ok=()=>{cleanup();resolve()},bad=()=>{cleanup();reject(Error('KOUWEN_MEMORY_CHANNEL'))}
        socket.once('connect',ok);socket.once('error',bad);socket.once('close',bad);local.addEventListener('abort',bad,{once:true})
        if(local.aborted)bad()
      })
      // Host may answer immediately after receiving ready; install the read
      // listener before that write so no actual complete line can be lost.
      const exchange={
        async sendReadyReadGoal(hello,sig){const pending=read(socket,sig);try{await write(socket,hello,sig)}catch(e){socket.destroy();await pending.catch(()=>{});throw e}return pending},
        sendReceipt:(receipt,sig)=>write(socket,receipt,sig)
      }
      return await exchangeLocalMemory({raw,secret,owner,connector,agent,citation,signal:local,exchange})
    }finally{lifetime.retire()}
  }catch{return 'unknown'}finally{try{socket?.destroy()}catch{}}
}
