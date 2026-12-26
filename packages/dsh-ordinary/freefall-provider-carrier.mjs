// App-owned Freefall provider lease on the existing native/official pair.
// No planner, extra provider, real API key export, or renderer endpoint.
import {openSync,readSync,closeSync,fstatSync,lstatSync,realpathSync,writeFileSync,unlinkSync,renameSync,constants} from 'node:fs'
import {join,basename} from 'node:path'
import {createConnection} from 'node:net'
import {createHmac,timingSafeEqual} from 'node:crypto'
import {once} from 'node:events'
import {startScopedFreefallProvider} from './freefall-official-stream.mjs'
import {createVisionAuthorization} from './root-visual-carrier.mjs'
const KIND='root-freefall-provider',DOMAIN='kouwen-root-freefall-provider'
const F=['kind','nonce','requestId','taskId','revision','rootRequestId','inputHash','goalHash']
const hex=(x,n)=>typeof x==='string'&&new RegExp('^[a-f0-9]{'+n+'}$').test(x)
const exact=(x,k)=>x&&typeof x==='object'&&!Array.isArray(x)&&Object.keys(x).length===k.length&&k.every(i=>Object.hasOwn(x,i))
const mac=(k,a)=>createHmac('sha256',Buffer.from(k,'hex')).update(JSON.stringify(a)).digest('hex')
const equal=(a,b)=>hex(a,64)&&hex(b,64)&&timingSafeEqual(Buffer.from(a,'hex'),Buffer.from(b,'hex'))
const yes=f=>{try{return f()===true}catch{return false}}
const id=s=>String(s.dev)+':'+String(s.ino)
const ownDir=p=>{try{const s=lstatSync(p,{bigint:true});return realpathSync(p)===p&&s.isDirectory()&&s.uid===BigInt(process.getuid())&&(s.mode&0o777n)===0o700n?id(s):null}catch{return null}}
const ownSocket=p=>{try{const s=lstatSync(p,{bigint:true});return s.isSocket()&&s.uid===BigInt(process.getuid())&&(s.mode&0o777n)===0o600n?id(s):null}catch{return null}}
const ownFile=p=>{try{const s=lstatSync(p,{bigint:true});return s.isFile()&&s.uid===BigInt(process.getuid())&&(s.mode&0o777n)===0o600n&&s.nlink===1n?id(s):null}catch{return null}}
const grantFields=g=>Object.hasOwn(g??{},'direct')?[...F,'direct']:F
const fields=g=>grantFields(g).map(k=>g[k])
function directValid(g){
 if(!Object.hasOwn(g,'direct'))return true
 const d=g.direct,r=d?.speech
 if(!exact(d,['source','speech'])||g.goalHash!==g.inputHash)return false
 if(d.source==='text')return r===null
 return d.source==='voice'&&exact(r,['epoch','ordinal','nonce','requestId','goalHash'])&&
  Number.isSafeInteger(r.epoch)&&r.epoch>=0&&Number.isSafeInteger(r.ordinal)&&r.ordinal>0&&
  hex(r.nonce,64)&&hex(r.requestId,24)&&r.goalHash===g.inputHash
}
export function verifyFreefallProviderGrant(g,secret){
 return hex(secret,64)&&exact(g,[...grantFields(g),'mac'])&&directValid(g)&&g.kind===KIND&&hex(g.nonce,64)&&hex(g.requestId,24)&&hex(g.taskId,32)&&
   Number.isSafeInteger(g.revision)&&g.revision>0&&typeof g.rootRequestId==='string'&&/^[a-f0-9]{24,64}$/.test(g.rootRequestId)&&hex(g.inputHash,64)&&hex(g.goalHash,64)&&
   equal(g.mac,mac(secret,[DOMAIN+'-grant-v1',...fields(g)]))?g:null
}
function readGrant(path,secret){
 let fd
 try{
  fd=openSync(path,constants.O_RDONLY|constants.O_NOFOLLOW|constants.O_NONBLOCK)
  const s=fstatSync(fd,{bigint:true})
  if(!s.isFile()||s.uid!==BigInt(process.getuid())||s.nlink!==1n||(s.mode&0o777n)!==0o600n||s.size<1n||s.size>2048n)return null
  const b=Buffer.alloc(2049),n=readSync(fd,b,0,b.length,0);if(BigInt(n)!==s.size)return null
  const t=b.subarray(0,n).toString('utf8'),g=JSON.parse(t)
  return JSON.stringify(g)===t&&verifyFreefallProviderGrant(g,secret)?{grant:g,id:id(s)}:null
 }catch{return null}finally{if(fd!==undefined)closeSync(fd)}
}
function one(peer,signal){
 return new Promise((resolve,reject)=>{
  let b=Buffer.alloc(0)
  const clear=()=>{peer.off('data',data);peer.off('close',fail);signal.removeEventListener('abort',fail)}
  const fail=()=>{clear();reject(Error('Freefall scope retired'))}
  const data=x=>{b=Buffer.concat([b,x]);if(b.length>4096)return fail();const n=b.indexOf(10);if(n<0)return;if(n!==b.length-1)return fail();clear()
    try{const t=b.subarray(0,n).toString('utf8'),v=JSON.parse(t);if(JSON.stringify(v)!==t)throw Error();resolve(v)}catch{reject(Error('invalid Freefall scope'))}}
  peer.on('data',data);peer.once('close',fail);signal.addEventListener('abort',fail,{once:true});if(signal.aborted)fail()
 })
}
// This is the original instant's private native input authority, not a
// model proposal. The carrier has already verified the same owner HMAC,
// private root/socket and one-use root request before invoking it.
export function createDirectFreefallClaim(ownerCurrent,speechCurrent){
 if(typeof ownerCurrent!=='function'||typeof speechCurrent!=='function')throw Error('invalid original local owner')
 return async(g,current)=>{
  const owned=()=>yes(ownerCurrent)
  if(!Object.hasOwn(g??{},'direct')||!directValid(g)||!owned()||!yes(current))return null
  if(g.direct.source==='voice'){
   const speech=speechCurrent()
   if(!speech||typeof speech.claim!=='function')return null
   const end=performance.now()+2000
   let claimed=speech.claim(g.direct.speech,g.inputHash)
   while(claimed===null&&owned()&&yes(current)&&performance.now()<end){
    await new Promise(r=>setTimeout(r,20));claimed=speech.claim(g.direct.speech,g.inputHash)
   }
   if(claimed!==true)return null
  }
  if(!owned()||!yes(current))return null
  let closed=false
  return Object.freeze({current:()=>!closed&&owned(),close(){closed=true}})
 }
}
export function startFreefallProviderCarrier(ctx,{root,secret,ownerCurrent,claimSession,claimDirect=null,makeProvider=startScopedFreefallProvider}={}){
 const rootId=typeof root==='string'&&ownDir(root)
 if(!rootId||!hex(secret,64)||![ownerCurrent,claimSession,makeProvider].every(x=>typeof x==='function')||claimDirect!==null&&typeof claimDirect!=='function')return null
 const auth=createVisionAuthorization(ctx);if(!auth)return null
 const path=join(root,KIND+'.sock'),grantPath=join(root,KIND+'-grant.json'),ready=join(root,KIND+'-ready.json'),next=join(root,KIND+'-ready.next')
 let closed=false,active=null,readyId=null,lastReady=null,checking=false,lastCheck=0
 const spent=new Set(),spentDirect=new Set(),owns=()=>!closed&&ownDir(root)===rootId&&yes(ownerCurrent)
 const remove=(p,witness)=>{try{if(witness&&ownFile(p)===witness)unlinkSync(p)}catch{}}
 const live=a=>{
   if(!owns()||active!==a||a.abort.signal.aborted||ownSocket(path)!==a.sockId||(a.claim!==null&&!yes(a.claim.current)))return false
   const row=readGrant(grantPath,secret)
   return !!row&&row.id===a.grantId&&JSON.stringify(row.grant)===JSON.stringify(a.g)
 }
 const publish=()=>{if(checking||!owns()||Date.now()-lastCheck<1000)return;checking=true;lastCheck=Date.now()
  void (async()=>{try{const configured=await auth.configured();if(!owns()||typeof configured!=='boolean'||configured===lastReady)return
   if(readyId!==null&&ownFile(ready)!==readyId)return
   if(readyId===null&&ownFile(ready)!==null)return
   writeFileSync(next,JSON.stringify({kind:KIND+'-ready',configured,proof:mac(secret,[DOMAIN+'-ready-v1',basename(root),configured])}),{flag:'wx',mode:0o600})
   const ni=ownFile(next);if(!ni||!owns()){remove(next,ni);return}
   renameSync(next,ready);readyId=ownFile(ready);lastReady=configured
  }catch{}finally{checking=false}})()}
 async function run(a){
  const c=a.abort,g=a.g,base=fields(g)
  let peer=null,provider=null
  try{
   if(!live(a))return
   peer=createConnection({path});peer.on('error',()=>c.abort());peer.once('close',()=>c.abort())
   await once(peer,'connect',{signal:c.signal});if(!live(a))return
   const read=one(peer,c.signal)
   peer.write(JSON.stringify({kind:KIND+'-ready-to-open',nonce:g.nonce,requestId:g.requestId,proof:mac(secret,[DOMAIN+'-ready-to-open-v1',...base])})+'\n')
   const start=await read
   peer.on('data',()=>c.abort()) // no additional input/control over this lease
   if(!live(a)||!exact(start,['kind','nonce','requestId','proof'])||start.kind!==KIND+'-open'||start.nonce!==g.nonce||start.requestId!==g.requestId||
      !equal(start.proof,mac(secret,[DOMAIN+'-open-v1',...base])))return
   // Only the original current model-proposed visual Task, with an actual
   // locally affirmed native scope, can acquire one streaming recipient.
   a.claim=Object.hasOwn(g,'direct')?(claimDirect&&await claimDirect(g,()=>live(a))):claimSession(g)
   if(!a.claim||!['current','close'].every(k=>typeof a.claim[k]==='function')||!live(a))return
   provider=await makeProvider(ctx,{owner:a,current:o=>o===a&&live(a)})
   if(!provider||!live(a)||!hex(provider.bearer,64)||provider.model!=='deepseek-flash'||typeof provider.url!=='string'||
      !/^http:\/\/127\.0\.0\.1:[1-9][0-9]{0,4}$/.test(provider.url))return
   const address=provider.url,bearer=provider.bearer,model=provider.model
   peer.write(JSON.stringify({kind:KIND+'-binding',nonce:g.nonce,requestId:g.requestId,address,bearer,model,
      proof:mac(secret,[DOMAIN+'-binding-v1',...base,address,bearer,model])})+'\n')
   // This same original peer remains the active local-task liveness witness.
   while(live(a)&&!peer.destroyed)await new Promise(r=>setTimeout(r,50))
  }catch{}finally{
   c.abort();try{provider?.close()}catch{};try{a.claim?.close()}catch{};try{peer?.destroy()}catch{}
   if(active===a)active=null
  }
 }
 return Object.freeze({poll(){
   if(!owns()){active?.abort.abort();return}publish()
   if(active){if(!live(active))active.abort.abort();return}
   if(lastReady!==true)return
   const sockId=ownSocket(path),row=readGrant(grantPath,secret)
   if(!sockId||!row||spent.has(row.grant.nonce)||spent.has(row.grant.requestId))return
   if(Object.hasOwn(row.grant,'direct')){
     const key=row.grant.rootRequestId
     if(spentDirect.has(key))return
     spentDirect.add(key)
    }
    spent.add(row.grant.nonce);spent.add(row.grant.requestId)
   active={g:row.grant,grantId:row.id,sockId,claim:null,abort:new AbortController()};void run(active)
  },close(){closed=true;active?.abort.abort();remove(ready,readyId)}})
}
