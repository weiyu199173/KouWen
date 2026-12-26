// Actual fixed published alpha.2 credential service + actual reused TLS.
// The entire desktop payload here is a generated solid-color PNG; only an
// in-process fictional store and numeric loopback TLS accept the requests.
import assert from 'node:assert/strict'
import {createRequire,syncBuiltinESMExports} from 'node:module'
import {pathToFileURL} from 'node:url'
import {join,basename} from 'node:path'
import {readFileSync,mkdtempSync,rmSync,existsSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {execFileSync} from 'node:child_process'
import {createHash,createHmac} from 'node:crypto'
import {once} from 'node:events'
import {deflateSync} from 'node:zlib'
const [fixture]=process.argv.slice(2),req=createRequire(join(fixture,'package.json'))
const shaFile=p=>createHash('sha256').update(readFileSync(join(fixture,'node_modules/@deepseek-ai',p,'lib/index.js'))).digest('hex')
assert.equal(shaFile('dsh-deepseek-auth'),'73bf773e8f9b0f27390b3ae942a9f1823f90c0c80c0b8d4863d4988c33de9669')
assert.equal(shaFile('dsh-credentials'),'6155be56e9d428fa707d2dbc4a51d90d5ea5c9ce5ae4b9157a3778b454ae3da0')
assert.equal(shaFile('dsh-launch-environment'),'6aab33b43d6caa4ee483f7d796a17afb400fca02b7a259fb55d486626e6bb7f0')
const dir=mkdtempSync(join(tmpdir(),'kw-full-visual-fiction-')),cert=join(dir,'cert.pem'),key=join(dir,'key.pem')
const https=req('node:https'),tls=req('node:tls'),net=req('node:net'),dns=req('node:dns')
const synthetic='fictional-local-full-visual-credential',secret='a'.repeat(64)
const commands=['click 200 180','press ctrl+tab','type "fictional"','scroll 400 300 0 120','drag 300 300 600 500']
let describes=0,resolves=0,posts=0,preconnections=0,external=0,configured=true,DESKTOP_PROMPT,verifyDesktopVisionBody
function crc32(b){let c=0xffffffff;for(const x of b){c^=x;for(let i=0;i<8;i++)c=(c>>>1)^((c&1)?0xedb88320:0)}return (c^0xffffffff)>>>0}
function chunk(name,data){const t=Buffer.from(name),out=Buffer.alloc(12+data.length);out.writeUInt32BE(data.length);t.copy(out,4);data.copy(out,8);out.writeUInt32BE(crc32(Buffer.concat([t,data])),out.length-4);return out}
function png(){const w=1920,h=1080,head=Buffer.alloc(13);head.writeUInt32BE(w);head.writeUInt32BE(h,4);head[8]=8;head[9]=2;const scan=Buffer.alloc((w*3+1)*h);return Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk('IHDR',head),chunk('IDAT',deflateSync(scan)),chunk('IEND',Buffer.alloc(0))])}
execFileSync('openssl',['req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost','-out',cert,'-keyout',key],{stdio:'ignore'})
const server=https.createServer({key:readFileSync(key),cert:readFileSync(cert)},(r,s)=>{
 let body='';r.on('data',part=>body+=part);r.on('end',()=>{
  assert.equal(r.method,'POST');assert.equal(r.url,'/chat/completions');assert.equal(r.headers.authorization,'Bearer '+synthetic)
  const data=JSON.parse(body),text=JSON.parse(data.messages[1].content[0].text)
  assert.equal(data.model,'deepseek-flash');assert.ok(!Object.hasOwn(data,'max_tokens'));assert.equal(data.messages[0].content,DESKTOP_PROMPT);assert.deepEqual([text.width,text.height],[1920,1080]);assert.equal(text.history.length,posts)
  const result={kind:posts<commands.length?'action':'done',previous:posts?'verified':'none',command:commands[posts]??'',summary:'fictional'}
  posts++;const reply=JSON.stringify({choices:[{finish_reason:'stop',message:{role:'assistant',content:JSON.stringify(result)}}],model:'deepseek-flash',usage:{total_tokens:1}})
  s.writeHead(200,{'Content-Type':'application/json','Content-Length':Buffer.byteLength(reply)});s.end(reply)
 })
})
server.listen(0,'127.0.0.1');await once(server,'listening')
try{
 const originalTLS=tls.connect
 tls.connect=(opts,...rest)=>{assert.equal(opts.host,'api.deepseek.com');assert.equal(opts.servername,'api.deepseek.com');assert.equal(opts.rejectUnauthorized,true);preconnections++;return originalTLS({...opts,host:'127.0.0.1',port:server.address().port,servername:'localhost',ca:readFileSync(cert)},...rest)}
 const origSocket=net.Socket.prototype.connect
 net.Socket.prototype.connect=function(...args){let v=args[0];if(Array.isArray(v))v=v[0];if(v?.host!=='127.0.0.1'){external++;throw Error('fixture forbids external or Unix connection')}return origSocket.apply(this,args)}
 const deny=()=>{external++;throw Error('fixture external forbidden')};globalThis.fetch=deny
 for(const k of Object.keys(dns))if((k==='lookup'||k==='lookupService'||k.startsWith('resolve')||k==='reverse')&&typeof dns[k]==='function')dns[k]=deny
 for(const k of Object.keys(dns.promises))if((k==='lookup'||k==='lookupService'||k.startsWith('resolve')||k==='reverse')&&typeof dns.promises[k]==='function')dns.promises[k]=deny
 syncBuiltinESMExports()
 const load=async n=>import(pathToFileURL(req.resolve(n)))
 const {Context}=await load('@deepseek-ai/cordis'),{DeepSeekAuth}=await load('@deepseek-ai/dsh-deepseek-auth'),{credentialRef}=await load('@deepseek-ai/dsh-credentials')
 const old=await import('./root-visual-carrier.mjs'),newer=await import('./root-desktop-visual-carrier.mjs');({DESKTOP_PROMPT,verifyDesktopVisionBody}=newer)
 const ctx=new Context(),ref=credentialRef('FICTIONAL_FULL_VISUAL_KEY')
 ctx.provide('credentials',{describe:async k=>{assert.equal(k,ref);describes++;return {configured}},resolve:async k=>{assert.equal(k,ref);resolves++;return configured?{value:synthetic}:undefined}})
 await ctx.plugin(DeepSeekAuth)
 const dispose=ctx.deepseekAuth.connect('api-key','deepseek-official',()=>({baseURL:'https://api.deepseek.com',reference:ref}))
 const carrier=newer.startIndependentRootDesktopVisualCarrier(ctx,{root:dir,secret,ownerCurrent:()=>true,claimDesktopVisual:()=>{throw Error('no actual grant here')}})
 assert.ok(carrier);const readyPath=join(dir,'root-desktop-visual-ready.json')
 for(let n=0;n<100&&!existsSync(readyPath);n++)await new Promise(r=>setTimeout(r,10))
 const ready=JSON.parse(readFileSync(readyPath,'utf8')),mac=(a)=>createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(a)).digest('hex')
 assert.deepEqual(ready,{kind:'root-desktop-visual-ready',configured:true,proof:mac(['kouwen-root-desktop-visual-ready-v1',basename(dir),true])});assert.equal(resolves,0);assert.equal(posts,0);carrier.close();assert(!existsSync(readyPath))
 const auth=old.createVisionAuthorization(ctx),image=png().toString('base64'),sha=s=>createHash('sha256').update(s).digest('hex'),history=[]
 for(let k=0;k<6;k++){
  const goal='fictional cross-application desktop task',body=JSON.stringify({model:'deepseek-flash',response_format:{type:'json_object'},messages:[{role:'system',content:DESKTOP_PROMPT},{role:'user',content:[{type:'text',text:JSON.stringify({goal,width:1920,height:1080,afterAction:k>0,totalActions:history.length,earlierRetained:0,earlierVerified:0,earlierNotApplied:0,history})},{type:'image_url',image_url:{url:'data:image/png;base64,'+image,detail:'original'}}]}],reasoning_effort:'none'})
  const g={kind:'root-desktop-visual',nonce:(String(k+1)).repeat(64),requestId:(String(k+1)).repeat(24),taskId:'b'.repeat(32),revision:1,rootRequestId:'c'.repeat(24),inputHash:'d'.repeat(64),goalHash:sha(goal),ordinal:k+1,frameOrdinal:100+k*3,bodyHash:sha(body)}
  g.mac=mac(['kouwen-root-desktop-visual-grant-v1',...newer.DESKTOP_GRANT_FIELDS.map(f=>g[f])])
  assert.ok(newer.verifyDesktopVisualGrant(g,secret));assert.equal(verifyDesktopVisionBody(body,g).frameOrdinal,100+k*3)
  const ctrl=new AbortController(),access=await auth.authorize(ctrl.signal);assert.ok(access?.current());const conn=await old.connectOfficial(access.headers,ctrl.signal)
  assert.equal(posts,k);const response=await conn.send(body,process.hrtime.bigint()+50_000_000n,()=>access.current());conn.close()
  const d=newer.checkedDesktopModelDecision(response);assert.equal(d.previous,k?'verified':'none')
  if(k>0)history[history.length-1].state='readback_verified'
  if(d.kind==='action')history.push({state:'submitted',command:d.command});else assert.equal(k,5)
 }
 assert.equal(posts,6);assert.equal(resolves,6);assert.equal(external,0);dispose();await ctx.dispose?.()
 console.log(JSON.stringify({actualOfficialAuth:true,actualOfficialCredentialHelpers:true,actualNewCarrierReadyNoKeyResolution:true,fullResolution:[1920,1080],actualPrivateTlsPosts:posts,distinctNativeOrdinals:6,unknownExternalConnections:external,noSession:true,userDevices:0}))
}finally{server.closeAllConnections();server.close();rmSync(dir,{recursive:true,force:true})}
