// MIT. An authenticated, task-scoped transport for the ORIGINAL Freefall
// DeepSeekProvider, not a planner/agent/controller or a general API proxy.
// The real official key remains inside the mounted DSH process. The original
// Freefall provider sees only a random, ephemeral localhost capability.
import {createServer} from 'node:http'
import {Agent,request as httpsRequest} from 'node:https'
import {connect as tlsConnect} from 'node:tls'
import {randomBytes,timingSafeEqual} from 'node:crypto'
import {once} from 'node:events'
import {createVisionAuthorization} from './root-visual-carrier.mjs'

const URL='https://api.deepseek.com/chat/completions',MODEL='deepseek-flash'
const BODY_BYTES=32*1024*1024 // actual existing private transport envelope
const exact=(x,k)=>x&&typeof x==='object'&&!Array.isArray(x)&&Object.keys(x).length===k.length&&k.every(n=>Object.hasOwn(x,n))
const yes=f=>{try{return f()===true}catch{return false}}
const normalText=t=>typeof t==='string'&&t.isWellFormed()&&!t.includes('\0')
const isBearer=(t,expected)=>typeof t==='string'&&/^Bearer [0-9a-f]{64}$/.test(t)&&timingSafeEqual(Buffer.from(t.slice(7),'hex'),Buffer.from(expected,'hex'))
// Fixed local outcome tags only. Never include an upstream body, local or
// official Bearer, image, user text, exception message or destination data.
const FAILURE_REASONS=new Set(['scope_retired','recipient_denied','route_denied','body_invalid','body_limit',
 'decision_body_invalid','official_authorization_unconfirmed','tls_unconfirmed','upstream_transport_unconfirmed',
 'upstream_sse_unconfirmed','upstream_http_unconfirmed','completion_unconfirmed',
 ...[400,401,403,404,405,413,429,500,502,503,504].map(x=>'upstream_http_'+x)])
class FreefallStreamFailure extends Error{
 constructor(reason){super('Freefall provider unavailable');this.reason=FAILURE_REASONS.has(reason)?reason:'upstream_transport_unconfirmed'}
}
const httpReason=status=>FAILURE_REASONS.has('upstream_http_'+status)?'upstream_http_'+status:'upstream_http_unconfirmed'

function imagePart(p){
 if(!exact(p,['type','image_url'])||p.type!=='image_url'||!exact(p.image_url,['url'])||typeof p.image_url.url!=='string')return false
 const prefix='data:image/jpeg;base64,',s=p.image_url.url
 if(!s.startsWith(prefix)||s.length>BODY_BYTES)return false
 const encoded=s.slice(prefix.length),b=Buffer.from(encoded,'base64')
 return b.length>=4&&b.toString('base64')===encoded&&b[0]===255&&b[1]===216&&b[b.length-2]===255&&b[b.length-1]===217
}
// Exact a85dec96 OpenAICompatibleProvider.build_payload plus the original
// DeepSeekProvider thinking disabled. Keep all actual conversation text,
// inline already-protected JPEGs, token preference and streaming deltas;
// only reject malformed/external recipients, other vendors, raw file URLs
// or tools. No new parsing of the model's command grammar.
export function checkedFreefallDeepSeekPayload(raw){
 try{
  if(!Buffer.isBuffer(raw)||raw.length<1||raw.length>BODY_BYTES)return null
  const t=raw.toString('utf8');if(!Buffer.from(t,'utf8').equals(raw))return null
  const b=JSON.parse(t)
  if(!exact(b,['model','messages','stream','max_tokens','temperature','stream_options','thinking'])||b.model!==MODEL||b.stream!==true||
    !Number.isSafeInteger(b.max_tokens)||b.max_tokens<1||b.temperature!==.2||
    !exact(b.stream_options,['include_usage'])||b.stream_options.include_usage!==true||
    !exact(b.thinking,['type'])||b.thinking.type!=='disabled'||!Array.isArray(b.messages)||!b.messages.length)return null
  for(let i=0;i<b.messages.length;i++){
   const m=b.messages[i]
   if(!exact(m,['role','content'])||!['system','user','assistant'].includes(m.role))return null
   if(normalText(m.content))continue
   if(i!==b.messages.length-1||m.role!=='user'||!Array.isArray(m.content)||!m.content.length)return null
   let image=false,text=false
   for(const p of m.content){
    if(imagePart(p)&&!text){image=true;continue}
    if(image&&!text&&exact(p,['type','text'])&&p.type==='text'&&normalText(p.text)){text=true;continue}
    return null
   }
   if(!image)return null
  }
  // Re-serialize the validated object so ambiguous duplicate JSON keys never
  // reach an upstream parser with a different interpretation.
  return JSON.stringify(b)
 }catch{return null}
}

// Direct authenticated TLS to the one already-authorized official recipient.
// Neither redirects, an environment HTTP proxy nor an additional provider.
export async function openOfficialFreefallStream(body,headers,signal,live){
 if(signal.aborted||!yes(live))throw new FreefallStreamFailure('scope_retired')
 const socket=tlsConnect({host:'api.deepseek.com',port:443,servername:'api.deepseek.com',rejectUnauthorized:true,ALPNProtocols:['http/1.1'],minVersion:'TLSv1.2'})
 const abort=()=>socket.destroy();socket.on('error',()=>{})
 signal.addEventListener('abort',abort,{once:true})
 let agent,used=false,req,res,stage='tls_unconfirmed'
 const close=()=>{signal.removeEventListener('abort',abort);res?.destroy();req?.destroy();agent?.destroy();socket.destroy()}
 try{
  if(signal.aborted)abort()
  await once(socket,'secureConnect',{signal})
  if(!socket.authorized||socket.destroyed||signal.aborted||!yes(live))throw Error('Freefall TLS not current')
  stage='upstream_transport_unconfirmed'
  agent=new Agent({keepAlive:false,maxSockets:1})
  agent.createConnection=()=>{if(used||socket.destroyed||signal.aborted)throw Error('retired Freefall connection');used=true;return socket}
  res=await new Promise((resolve,reject)=>{
   try{
    req=httpsRequest(URL,{method:'POST',agent,signal,headers:{authorization:headers.authorization,'content-type':'application/json',
      accept:'text/event-stream','accept-encoding':'identity','content-length':Buffer.byteLength(body)}},resolve)
    req.on('error',()=>reject(Error('Freefall provider transport unavailable')))
    req.once('socket',s=>{if(s!==socket||signal.aborted||!yes(live))req.destroy();else req.end(body)})
   }catch{reject(Error('Freefall provider transport unavailable'))}
  })
  if(signal.aborted||!yes(live)){close();throw Error('retired Freefall scope')}
  const ct=res.headers['content-type'],enc=res.headers['content-encoding']
  if(res.statusCode===200&&(typeof ct!=='string'||ct.split(';')[0].trim().toLowerCase()!=='text/event-stream'||enc!==undefined&&enc!=='identity')){
   close();throw new FreefallStreamFailure('upstream_sse_unconfirmed')
  }
  return Object.freeze({status:res.statusCode,stream:res,current:()=>!signal.aborted&&yes(live),close})
 }catch(e){close();throw new FreefallStreamFailure(signal.aborted||!yes(live)?'scope_retired':e instanceof FreefallStreamFailure?e.reason:stage)}
}
function fixedFailure(res,status,reason='upstream_transport_unconfirmed'){
 if(res.destroyed)return
 if(res.headersSent){res.destroy();return}
 res.writeHead([400,401,403,404,405,413,429,500,502,503,504].includes(status)?status:502,{'content-type':'application/json','cache-control':'no-store','connection':'close'})
 res.end(JSON.stringify({error:{message:'kouwen_freefall:'+(FAILURE_REASONS.has(reason)?reason:'upstream_transport_unconfirmed')}}))
}

// Construct from one *trusted actual* live application task witness. This
// function itself is not a renderer endpoint; its caller must have the
// original Root/native permission and exact official auth route. Do not call
// on start-up merely because a model is configured. close() is independent
// of network and invalidates the ephemeral capability and all active streams.
export async function startScopedFreefallProvider(ctx,{owner,current,openUpstream=openOfficialFreefallStream,acceptPayload=null,completePayload=null}={}){
 if(!owner||typeof current!=='function'||typeof openUpstream!=='function'||
    acceptPayload!==null&&typeof acceptPayload!=='function'||completePayload!==null&&typeof completePayload!=='function')return null
 const authorization=createVisionAuthorization(ctx)
 let closed=false,server
 const active=new Set(),sockets=new Set(),secret=randomBytes(32).toString('hex')
 const live=()=>!closed&&yes(()=>current(owner))
 if(!live()||!authorization||!await authorization.configured()||!live())return null
 const stop=()=>{if(closed)return;closed=true;for(const c of active)c.abort();for(const s of sockets)s.destroy();server?.close()}
 async function handle(req,res){
  const address=server.address(),local=req.socket.remoteAddress==='127.0.0.1'&&address&&req.headers.host==='127.0.0.1:'+address.port
  if(!local||!live()){fixedFailure(res,403,!live()?'scope_retired':'recipient_denied');return}
  // The original provider warms its loopback HTTP pool with HEAD /, no
  // remote contact or model charge. It carries no user content/key.
  if(req.method==='HEAD'&&req.url==='/'){res.writeHead(204,{'cache-control':'no-store'});res.end();return}
  if(req.method!=='POST'||req.url!=='/chat/completions'){fixedFailure(res,404,'route_denied');return}
  if(!isBearer(req.headers.authorization,secret)){fixedFailure(res,401,'recipient_denied');return}
  const content=req.headers['content-type']
  if(typeof content!=='string'||content.split(';')[0].trim().toLowerCase()!=='application/json'){fixedFailure(res,400,'body_invalid');return}
  const c=new AbortController();active.add(c)
  const retired=()=>!live()||req.aborted||res.destroyed
  const abort=()=>c.abort()
  req.once('aborted',abort);res.once('close',()=>{if(!res.writableEnded)abort()})
  const timer=setInterval(()=>{if(retired())abort()},100);timer.unref()
  let upstream=null
  try{
   const chunks=[];let size=0
   for await(const chunk of req){
    if(c.signal.aborted||retired())throw Error('retired')
    size+=chunk.length;if(size>BODY_BYTES){fixedFailure(res,413,'body_limit');return}chunks.push(chunk)
   }
   const body=checkedFreefallDeepSeekPayload(Buffer.concat(chunks,size))
   if(!body){fixedFailure(res,400,'body_invalid');return}
   if(acceptPayload!==null&&!yes(()=>acceptPayload(body))){fixedFailure(res,400,'decision_body_invalid');return}
   if(c.signal.aborted||retired())throw Error('retired')
   const access=await authorization.authorize(c.signal)
   const permits=()=>!c.signal.aborted&&!retired()&&access?.current()===true
   if(!access||!permits()){fixedFailure(res,403,retired()?'scope_retired':'official_authorization_unconfirmed');return}
   upstream=await openUpstream(body,access.headers,c.signal,permits)
   if(!upstream||!permits()||!yes(upstream.current)){fixedFailure(res,503,retired()?'scope_retired':'upstream_transport_unconfirmed');return}
   if(upstream.status!==200){fixedFailure(res,upstream.status,httpReason(upstream.status));return}
   res.writeHead(200,{'content-type':'text/event-stream','cache-control':'no-store','x-accel-buffering':'no','connection':'close'})
   // Forward original incremental SSE byte chunks, not generated text or a
   // completed JSON result. The original Freefall parser/line guard/decider
   // owns all text interpretation and command dispatch.
   for await(const chunk of upstream.stream){
    if(!permits()||!yes(upstream.current))throw Error('retired')
    if(!res.write(chunk))await once(res,'drain',{signal:c.signal})
   }
   if(!permits()||!yes(upstream.current)||upstream.stream.complete===false)throw new FreefallStreamFailure('upstream_sse_unconfirmed')
   if(completePayload!==null&&!yes(completePayload))throw new FreefallStreamFailure('completion_unconfirmed')
   res.end()
  }catch(e){fixedFailure(res,503,retired()?'scope_retired':e instanceof FreefallStreamFailure?e.reason:'upstream_transport_unconfirmed')}
  finally{clearInterval(timer);active.delete(c);c.abort();try{upstream?.close()}catch{}}
 }
 server=createServer((req,res)=>{void handle(req,res).catch(()=>fixedFailure(res,503))})
 server.on('connection',s=>{sockets.add(s);s.once('close',()=>sockets.delete(s))})
 try{server.listen(0,'127.0.0.1');await once(server,'listening');if(!live()){stop();return null}
  const a=server.address()
  if(!a||typeof a==='string'||a.address!=='127.0.0.1'){stop();return null}
  const expiry=setInterval(()=>{if(!live()){clearInterval(expiry);stop()}},100);expiry.unref()
  return Object.freeze({model:MODEL,url:'http://127.0.0.1:'+a.port,bearer:secret,close(){clearInterval(expiry);stop()}})
 }catch{stop();return null}
}
