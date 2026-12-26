// MIT. One explicit independent selected-window route using the actual
// official alpha.2 credential service. No credential outside this process,
// no Files/Agent/Session, no raw image on disk, no provider/URL selection.
import {openSync,readSync,closeSync,fstatSync,lstatSync,realpathSync,writeFileSync,unlinkSync,constants} from 'node:fs'
import {join,basename} from 'node:path'
import {createConnection} from 'node:net'
import {connect as tlsConnect} from 'node:tls'
import {Agent,request as httpsRequest} from 'node:https'
import {createHash,createHmac,timingSafeEqual} from 'node:crypto'
import {once} from 'node:events'
const URL='https://api.deepseek.com/chat/completions',MAX_BODY=12*1024*1024,MAX_REPLY=65536,FRAME_CAP=MAX_BODY+65536
const hex=(s,n)=>typeof s==='string'&&new RegExp('^[a-f0-9]{'+n+'}$').test(s)
const sha=s=>createHash('sha256').update(s,'utf8').digest('hex')
const mac=(k,a)=>createHmac('sha256',Buffer.from(k,'hex')).update(JSON.stringify(a)).digest('hex')
const equal=(a,b)=>hex(a,64)&&hex(b,64)&&timingSafeEqual(Buffer.from(a,'hex'),Buffer.from(b,'hex'))
const exact=(x,ks)=>x&&typeof x==='object'&&!Array.isArray(x)&&Object.keys(x).length===ks.length&&ks.every(k=>Object.hasOwn(x,k))
const raw=x=>x?.[Symbol.for('cordis.original')]??x
const ident=s=>String(s.dev)+':'+String(s.ino)
const ownDir=p=>{try{const s=lstatSync(p,{bigint:true});return realpathSync(p)===p&&s.isDirectory()&&s.uid===BigInt(process.getuid())&&(s.mode&0o777n)===0o700n?ident(s):null}catch{return null}}
const ownSocket=p=>{try{const s=lstatSync(p,{bigint:true});return s.isSocket()&&s.uid===BigInt(process.getuid())&&(s.mode&0o777n)===0o600n?ident(s):null}catch{return null}}
const F=['kind','nonce','requestId','taskId','revision','rootRequestId','inputHash','goalHash','ordinal','bodyHash']
export function verifyRootVisualGrant(g,secret){
  return hex(secret,64)&&exact(g,[...F,'mac'])&&g.kind==='root-visual'&&hex(g.nonce,64)&&hex(g.requestId,24)&&hex(g.taskId,32)&&
    Number.isSafeInteger(g.revision)&&g.revision>0&&typeof g.rootRequestId==='string'&&/^[a-f0-9]{24,64}$/.test(g.rootRequestId)&&
    hex(g.inputHash,64)&&hex(g.goalHash,64)&&[1,2].includes(g.ordinal)&&hex(g.bodyHash,64)&&
    equal(g.mac,mac(secret,['kouwen-root-visual-grant-v1',...F.map(k=>g[k])]))?g:null
}
function readGrant(root,secret){
 let fd
 try{fd=openSync(join(root,'root-visual-grant.json'),constants.O_RDONLY|constants.O_NOFOLLOW|constants.O_NONBLOCK)
  const s=fstatSync(fd);if(!s.isFile()||s.uid!==process.getuid()||s.nlink!==1||(s.mode&0o777)!==0o600||s.size<1||s.size>1024)return null
  const b=Buffer.alloc(1025),n=readSync(fd,b,0,b.length,0);if(n!==s.size)return null
  const t=b.subarray(0,n).toString('utf8'),g=JSON.parse(t)
  return JSON.stringify(g)===t?verifyRootVisualGrant(g,secret):null
 }catch{return null}finally{if(fd!==undefined)closeSync(fd)}
}
const AUTH_REQUEST=()=>({consumer:'kouwen-root-visual',accepts:['api-key'],billing:'api-key',route:'deepseek-official',destination:{url:URL},apiKeyHeaders:['authorization']})
export function createVisionAuthorization(ctx){
 let auth,credentials
 try{auth=ctx.get('deepseekAuth');credentials=ctx.get('credentials')}catch{return null}
 if(typeof credentials?.describe!=='function'||typeof credentials?.resolve!=='function'||typeof auth?.routeKind!=='function'||typeof auth?.candidates!=='function'||typeof auth?.authorize!=='function')return null
 const candidate=()=>{
  try{if(raw(ctx.get('deepseekAuth'))!==raw(auth)||raw(ctx.get('credentials'))!==raw(credentials)||auth.routeKind('deepseek-official')!=='api-key')return null
   const c=auth.candidates(AUTH_REQUEST())
   return Array.isArray(c)&&c.length===1&&c[0]?.kind==='api-key'&&c[0].endpoint===URL&&typeof c[0].configured==='function'&&!('unresolved' in c[0])?c[0]:null
  }catch{return null}
 }
 return Object.freeze({
   async configured(){try{const c=candidate();return !!c&&await c.configured()===true&&candidate()!==null}catch{return false}},
   async authorize(signal){
    try{const c=candidate();if(signal.aborted||!c||typeof c.reference!=='string')return null
     const reference=c.reference
     const a=await auth.authorize(AUTH_REQUEST(),signal)
     const current=()=>!signal.aborted&&candidate()?.reference===reference
     if(!current()||a?.kind!=='api-key'||a.endpoint!==URL||a.reference!==reference||!exact(a.headers,['authorization'])||
        typeof a.headers.authorization!=='string'||!/^Bearer [!-~]{1,512}$/.test(a.headers.authorization))return null
     // Only the actual outbound fixed HTTPS request will consume this header.
     return Object.freeze({headers:Object.freeze({authorization:a.headers.authorization}),current})
    }catch{return null}
   }
 })
}
export function verifyVisionBody(bodyText,g){
 try{
   if(typeof bodyText!=='string'||!bodyText.isWellFormed()||Buffer.byteLength(bodyText)>MAX_BODY||sha(bodyText)!==g.bodyHash)return null
   const b=JSON.parse(bodyText)
   if(!exact(b,['model','response_format','messages','reasoning_effort','max_tokens'])||b.model!=='deepseek-flash'||b.reasoning_effort!=='none'||
      b.max_tokens!==1024||!exact(b.response_format,['type'])||b.response_format.type!=='json_object'||!Array.isArray(b.messages)||b.messages.length!==2)return null
   const [system,user]=b.messages
   if(!exact(system,['role','content'])||system.role!=='system'||typeof system.content!=='string'||system.content.length>10000||
      !exact(user,['role','content'])||user.role!=='user'||!Array.isArray(user.content)||user.content.length!==2)return null
   const [txt,img]=user.content
   if(!exact(txt,['type','text'])||txt.type!=='text'||typeof txt.text!=='string'||txt.text.length>20000||
      !exact(img,['type','image_url'])||img.type!=='image_url'||!exact(img.image_url,['url','detail'])||img.image_url.detail!=='original')return null
   const c=JSON.parse(txt.text)
   if(!exact(c,['goal','width','height','monotonicSeconds','history','historyPixelSize'])||typeof c.goal!=='string'||sha(c.goal)!==g.goalHash||
      !Number.isInteger(c.width)||!Number.isInteger(c.height)||c.width<1||c.height<1||c.width>1280||c.height>960||
      typeof c.monotonicSeconds!=='number'||!Number.isFinite(c.monotonicSeconds)||c.monotonicSeconds<=0||
      !Array.isArray(c.historyPixelSize)||c.historyPixelSize.length!==2||!c.historyPixelSize.every(v=>Number.isInteger(v)&&v>0)||
      !Array.isArray(c.history)||c.history.length!==g.ordinal-1)return null
   if(g.ordinal===2){
    const previous=c.history[0]
    if(!exact(previous,['submitted','pixelsChanged','verified'])||previous.pixelsChanged!==true||previous.verified!==false||
       previous.submitted?.action!=='click'||!Number.isInteger(previous.submitted.x)||!Number.isInteger(previous.submitted.y))return null
   }
   const prefix='data:image/png;base64,',t=img.image_url.url
   if(typeof t!=='string'||!t.startsWith(prefix)||t.length>MAX_BODY)return null
   const encoded=t.slice(prefix.length),png=Buffer.from(encoded,'base64')
   if(png.length<33||png.length>8*1024*1024||png.toString('base64')!==encoded||
      !png.subarray(0,8).equals(Buffer.from([137,80,78,71,13,10,26,10]))||png.readUInt32BE(8)!==13||
      png.subarray(12,16).toString()!=='IHDR'||png.readUInt32BE(16)!==c.width||png.readUInt32BE(20)!==c.height)return null
   return Object.freeze({capture:c.monotonicSeconds,frameHash:sha(encoded)})
 }catch{return null}
}
function normalizeResponse(data){
 try{
  const r=JSON.parse(data),choice=r?.choices?.length===1&&r.choices[0],m=choice?.message
  if((r.object!==undefined&&r.object!=='chat.completion')||r.error!=null||choice?.finish_reason!=='stop'||m?.role!=='assistant'||
     typeof m.content!=='string'||!m.content.trim()||!m.content.isWellFormed()||m.content.length>4096||
     m.refusal!=null&&m.refusal!==''||m.tool_calls!=null&&(!Array.isArray(m.tool_calls)||m.tool_calls.length)||m.function_call!=null||m.audio!=null)return null
  return JSON.stringify({choices:[{finish_reason:'stop',message:{role:'assistant',content:m.content}}],
     ...(typeof r.model==='string'&&/^[a-z0-9][a-z0-9._-]{0,79}$/i.test(r.model)?{model:r.model}:{}),
     usage:Object.fromEntries(['prompt_tokens','completion_tokens','total_tokens'].filter(k=>Number.isSafeInteger(r.usage?.[k])&&r.usage[k]>=0).map(k=>[k,r.usage[k]]))})
 }catch{return null}
}
// Real production transport: an already-verified TLS connection; no HTTP
// bytes until the owner sends the one signed frame; no redirect/reconnect.
export async function connectOfficial(headers,signal){
 const socket=tlsConnect({host:'api.deepseek.com',port:443,servername:'api.deepseek.com',rejectUnauthorized:true,ALPNProtocols:['http/1.1'],minVersion:'TLSv1.2'})
 const abort=()=>socket.destroy()
 socket.on('error',()=>{});signal.addEventListener('abort',abort,{once:true})
 if(signal.aborted)abort()
 let agent,used=false
 try{
   await once(socket,'secureConnect',{signal});if(!socket.authorized||socket.destroyed||signal.aborted)throw Error()
   agent=new Agent({keepAlive:false,maxSockets:1});agent.createConnection=()=>{if(used||socket.destroyed||signal.aborted)throw Error();used=true;return socket}
   return Object.freeze({
    async send(body,deadline,live){
     if(used||socket.destroyed||signal.aborted||!live()||process.hrtime.bigint()>=deadline)throw Error()
     return new Promise((resolve,reject)=>{
      let settled=false
      const fail=()=>{if(!settled){settled=true;reject(Error('visual transport incomplete'))}}
      let req
      try{req=httpsRequest(URL,{method:'POST',agent,signal,timeout:20000,headers:{...headers,'content-type':'application/json','accept':'application/json','accept-encoding':'identity','content-length':Buffer.byteLength(body)}},res=>{
       const ct=res.headers['content-type'],enc=res.headers['content-encoding'],len=res.headers['content-length'],te=res.headers['transfer-encoding']
       if(res.statusCode!==200||typeof ct!=='string'||ct.split(';')[0].trim().toLowerCase()!=='application/json'||
          enc!==undefined&&enc!=='identity'||te!==undefined&&te!=='chunked'||te===undefined&&(!/^[0-9]{1,7}$/.test(len??'')||Number(len)<1||Number(len)>MAX_REPLY)||
          te!==undefined&&len!==undefined){res.destroy();fail();return}
       let size=0,parts=[]
       res.on('data',x=>{if(settled)return;size+=x.length;if(size>MAX_REPLY){res.destroy();fail()}else parts.push(x)})
       res.on('error',fail);res.on('aborted',fail)
       res.on('end',()=>{if(settled)return;if(!res.complete||signal.aborted||!size||len!==undefined&&Number(len)!==size){fail();return}
        const normalized=normalizeResponse(Buffer.concat(parts).toString('utf8'));parts=[]
        if(!normalized){fail();return}settled=true;resolve(normalized)
       })
      });req.on('error',fail);req.on('timeout',()=>req.destroy());req.once('socket',s=>{if(s!==socket||signal.aborted||!live()||process.hrtime.bigint()>=deadline){req.destroy();fail();return}req.end(body)})}
      catch{if(req)req.destroy();fail()}
     })
    },close(){signal.removeEventListener('abort',abort);agent.destroy();socket.destroy()}
   })
 }catch{signal.removeEventListener('abort',abort);socket.destroy();agent?.destroy();throw Error('official visual connection unavailable')}
}
function one(socket,signal){
 return new Promise((resolve,reject)=>{
  const chunks=[];let size=0
  const clear=()=>{socket.off('data',data);socket.off('close',fail);signal.removeEventListener('abort',fail)}
  const fail=()=>{clear();reject(Error('visual input retired'))}
  const data=c=>{size+=c.length;if(size>FRAME_CAP)return fail();const end=c.indexOf(10);chunks.push(c)
   if(end<0)return
   if(end!==c.length-1)return fail()
   clear();try{const s=Buffer.concat(chunks,size).subarray(0,size-1).toString('utf8'),v=JSON.parse(s);if(JSON.stringify(v)!==s)throw Error();resolve(v)}catch{reject(Error('visual frame denied'))}
  }
  socket.on('data',data);socket.once('close',fail);signal.addEventListener('abort',fail,{once:true});if(signal.aborted)fail()
 })
}
export function startIndependentRootVisualCarrier(ctx,{root,secret,ownerCurrent,claimVisual}={}){
 const rootId=typeof root==='string'&&ownDir(root)
 if(!rootId||!hex(secret,64)||typeof ownerCurrent!=='function'||typeof claimVisual!=='function')return null
 let active=null,closed=false,readyId=null,ready=false
 const spent=new Set(),authorization=createVisionAuthorization(ctx)
 const owns=()=>{try{return !closed&&ownDir(root)===rootId&&ownerCurrent()===true}catch{return false}}
 const live=a=>owns()&&active===a&&!a.controller.signal.aborted&&ownSocket(a.path)===a.socketId&&JSON.stringify(readGrant(root,secret))===JSON.stringify(a.grant)
 const readyPath=join(root,'root-visual-ready.json')
 // Only configured presence; no key resolution and no TLS at startup.
 void (async()=>{try{const yes=await authorization?.configured()===true
   if(!owns())return
   writeFileSync(readyPath,JSON.stringify({kind:'root-visual-ready',configured:yes,proof:mac(secret,['kouwen-root-visual-ready-v1',basename(root),yes])}),{flag:'wx',mode:0o600})
   readyId=ident(lstatSync(readyPath,{bigint:true}));ready=yes
 }catch{}})()
 async function run(a){
  const {grant:g,controller:c,path}=a;let socket=null,connection=null,claim=null,witness=null
  try{
   if(!live(a))return
   // The claim refers to the actual latest completed root visual proposal
   // and the trusted selected-window local Task. No renderer/API grants.
   claim=claimVisual(g);if(typeof claim?.admit!=='function'||typeof claim?.finish!=='function'||!live(a))return
   const access=await authorization.authorize(c.signal);if(!access||!access.current()||!live(a))return
   socket=createConnection({path});socket.on('error',()=>c.abort());socket.once('close',()=>c.abort())
   await once(socket,'connect',{signal:c.signal});if(!live(a))return
   // First verify the very small signed original peer greeting. The image
   // crosses only the private in-memory socket, not an external destination.
   const input=one(socket,c.signal)
   socket.write(JSON.stringify({kind:'root-visual-local-ready',nonce:g.nonce,requestId:g.requestId,
    proof:mac(secret,['kouwen-root-visual-local-ready-v1',...F.map(k=>g[k])])})+'\n')
   const v=await input
   if(!live(a)||!exact(v,['kind','nonce','requestId','payloadJson'])||v.kind!=='root-visual-body'||v.nonce!==g.nonce||v.requestId!==g.requestId)return
   witness=verifyVisionBody(v.payloadJson,g)
   if(!witness||claim.admit(witness)!==true||!live(a))return
   // Prepare original fixed TLS BEFORE the Python final fresh owner + native
   // frame witness. The only post-gate IPC message is a tiny signed permit.
   connection=await connectOfficial(access.headers,c.signal);if(!access.current()||!live(a))return
   const read=one(socket,c.signal),clockNs=process.hrtime.bigint().toString()
   socket.write(JSON.stringify({kind:'root-visual-task-ready',nonce:g.nonce,requestId:g.requestId,clockNs,
    proof:mac(secret,['kouwen-root-visual-task-ready-v1',...F.map(k=>g[k]),clockNs])})+'\n')
   const permit=await read;socket.on('data',()=>c.abort())
   if(!live(a)||!exact(permit,['kind','nonce','requestId','deadlineNs','proof'])||permit.kind!=='root-visual-send'||
      permit.nonce!==g.nonce||permit.requestId!==g.requestId||typeof permit.deadlineNs!=='string'||!/^\d{1,24}$/.test(permit.deadlineNs)||
      !equal(permit.proof,mac(secret,['kouwen-root-visual-send-v1',g.nonce,g.requestId,g.bodyHash,permit.deadlineNs])))return
   const deadline=BigInt(permit.deadlineNs),now=process.hrtime.bigint()
   if(deadline<=now||deadline-now>50_000_000n||!access.current()||!live(a))return
   // No credential or image goes to disk, preflight or renderer. The actual
   // preconnected socket performs this single write inside the original
   // shared-monotonic final aperture; no retry even if acknowledgement lost.
   const body=await connection.send(v.payloadJson,deadline,()=>live(a)&&access.current())
   if(!live(a)||typeof body!=='string'||Buffer.byteLength(body)>MAX_REPLY)return
   claim.finish(true);claim=null
   socket.end(JSON.stringify({kind:'root-visual-result',nonce:g.nonce,requestId:g.requestId,bodyJson:body,
     proof:mac(secret,['kouwen-root-visual-result-v1',g.nonce,g.requestId,sha(body)])})+'\n')
  }catch{}finally{
   if(claim)try{claim.finish(false)}catch{}
   connection?.close()
   if(socket&&!socket.destroyed){try{if(!socket.writableEnded)socket.end();await once(socket,'finish',{signal:AbortSignal.timeout(1000)})}catch{}socket.destroy()}
   c.abort();if(active===a)active=null
  }
 }
 return Object.freeze({poll(){if(!owns()){active?.controller.abort();return}if(!ready)return
  if(active){if(!live(active))active.controller.abort();return}
  const path=join(root,'root-visual.sock'),socketId=ownSocket(path),g=socketId&&readGrant(root,secret)
  if(!g||spent.has(g.nonce)||spent.has(g.requestId))return
  spent.add(g.nonce);spent.add(g.requestId);active={grant:g,path,socketId,controller:new AbortController()};void run(active)
 },close(){closed=true;ready=false;active?.controller.abort();try{if(readyId&&ownDir(root)===rootId&&ident(lstatSync(readyPath,{bigint:true}))===readyId)unlinkSync(readyPath)}catch{}}})
}
