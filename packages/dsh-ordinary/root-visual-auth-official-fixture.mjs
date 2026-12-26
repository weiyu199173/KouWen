// Actual locked published official auth/Cordis/credentials modules.
// Only an explicitly fictional credential-store service and a private TLS
// server; no user profile, external DNS, provider, screen or hardware.
import assert from 'node:assert/strict'
import {createRequire,syncBuiltinESMExports} from 'node:module'
import {pathToFileURL} from 'node:url'
import {join,basename} from 'node:path'
import {readFileSync,mkdtempSync,rmSync,writeFileSync,realpathSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {execFileSync} from 'node:child_process'
import {createHash,createHmac} from 'node:crypto'
import {once} from 'node:events'
const [fixture,root]=process.argv.slice(2),req=createRequire(join(fixture,'package.json'))
const sha=p=>createHash('sha256').update(readFileSync(join(fixture,'node_modules/@deepseek-ai',p,'lib/index.js'))).digest('hex')
assert.equal(sha('dsh-deepseek-auth'),'73bf773e8f9b0f27390b3ae942a9f1823f90c0c80c0b8d4863d4988c33de9669')
assert.equal(sha('dsh-credentials'),'6155be56e9d428fa707d2dbc4a51d90d5ea5c9ce5ae4b9157a3778b454ae3da0')
assert.equal(sha('dsh-launch-environment'),'6aab33b43d6caa4ee483f7d796a17afb400fca02b7a259fb55d486626e6bb7f0')
const dir=mkdtempSync(join(root??tmpdir(),'kw-visual-auth-fiction-')),cert=join(dir,'cert.pem'),key=join(dir,'key.pem')
const https=req('node:https'),tls=req('node:tls'),net=req('node:net'),dns=req('node:dns')
const synthetic='fictional-local-credential-not-a-real-key'
let describes=0,resolves=0,posts=0,preconnections=0,external=0,configured=true
execFileSync('openssl',['req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost','-out',cert,'-keyout',key],{stdio:'ignore'})
let server=https.createServer({key:readFileSync(key),cert:readFileSync(cert)},(r,s)=>{
 let body='';r.on('data',part=>body+=part);r.on('end',()=>{assert.equal(r.method,'POST');assert.equal(r.url,'/chat/completions');assert.equal(r.headers.authorization,'Bearer '+synthetic)
  let result={action:'done',evidence:'fictional',expected:'look'}
  if(root){
   const data=JSON.parse(body);assert.equal(data.model,'deepseek-flash');assert.equal(data.max_tokens,1024);assert.equal(data.reasoning_effort,'none')
   const previous=JSON.parse(data.messages[1].content[0].text).history
   assert.equal(previous.length,posts)
   if(posts===0)result={action:'click',x:12,y:20,evidence:'fictional',expected:'change'}
   else assert.equal(previous[0].pixelsChanged,true)
  }else assert.equal(body,'{"fictional":"ephemeral only"}')
  posts++
  if(root)writeFileSync(join(root,'fixture-visual-post-count'),String(posts),{mode:0o600})
  const reply=JSON.stringify({choices:[{finish_reason:'stop',message:{role:'assistant',content:JSON.stringify(result)}}],model:'deepseek-flash',usage:{total_tokens:1}})
  s.writeHead(200,{'Content-Type':'application/json','Content-Length':Buffer.byteLength(reply)});s.end(reply)
 })
})
server.listen(0,'127.0.0.1');await once(server,'listening')
try{
 const originalTLS=tls.connect
 tls.connect=(opts,...rest)=>{assert.equal(opts.host,'api.deepseek.com');assert.equal(opts.servername,'api.deepseek.com');assert.equal(opts.rejectUnauthorized,true)
   preconnections++;return originalTLS({...opts,host:'127.0.0.1',port:server.address().port,servername:'localhost',ca:readFileSync(cert)},...rest)}
 // Nothing can resolve a public hostname or call an unowned external socket.
 const origSocket=net.Socket.prototype.connect
 net.Socket.prototype.connect=function(...args){let v=args[0];if(Array.isArray(v))v=v[0];if(v?.host!=='127.0.0.1'&&!(root&&[join(root,'root-model.sock'),join(root,'root-visual.sock')].includes(v?.path))) {external++;throw Error('unexpected external socket')}return origSocket.apply(this,args)}
 const deny=()=>{external++;throw Error('fixture external forbidden')}
 globalThis.fetch=deny
 for(const k of Object.keys(dns))if((k==='lookup'||k==='lookupService'||k.startsWith('resolve')||k==='reverse')&&typeof dns[k]==='function')dns[k]=deny
 for(const k of Object.keys(dns.promises))if((k==='lookup'||k==='lookupService'||k.startsWith('resolve')||k==='reverse')&&typeof dns.promises[k]==='function')dns.promises[k]=deny
 syncBuiltinESMExports()
 const load=async n=>import(pathToFileURL(req.resolve(n)))
 const {Context}=await load('@deepseek-ai/cordis'),{DeepSeekAuth}=await load('@deepseek-ai/dsh-deepseek-auth'),{credentialRef}=await load('@deepseek-ai/dsh-credentials')
 const {createVisionAuthorization,connectOfficial}=await import('./root-visual-carrier.mjs')
 const ctx=new Context(),ref=credentialRef('FICTIONAL_DIRECT_VISUAL_KEY')
 ctx.provide('credentials',{describe:async k=>{assert.equal(k,ref);describes++;return {configured}},resolve:async k=>{assert.equal(k,ref);resolves++;return configured?{value:synthetic}:undefined}})
 await ctx.plugin(DeepSeekAuth)
 let dispose=ctx.deepseekAuth.connect('api-key','deepseek-official',()=>({baseURL:'https://api.deepseek.com',reference:ref}))
 if(root){
  const secret=process.env.FICTIONAL_ROOT_TEST_SECRET
  assert.ok(realpathSync(root)===root&&/^[a-f0-9]{64}$/.test(secret))
  const {default:LlmRuntime,LlmAdapter}=await load('@deepseek-ai/dsh-llm')
  const {startIndependentRootModelCarrier}=await import('./root-model-carrier.mjs')
  const {startIndependentRootVisualCarrier}=await import('./root-visual-carrier.mjs')
  await ctx.plugin(LlmRuntime)
  ctx.provide('agentDefaultModel',{currentSelection:()=>({provider:'fictional',model:'fictional-model',reasoningEffort:'high'})})
  class FixtureAdapter extends LlmAdapter{
   async resolveModel(provider,model){return {provider,id:model,name:model,defaultMaxTokens:4096,reasoning:{efforts:[{id:'high',name:'High'}],defaultEffort:'high'}}}
   async *stream(r){
    assert.equal(r.sessionId,undefined);assert.deepEqual(r.tools,[])
    const d=JSON.parse(r.messages[0].content[0].text);assert.equal(d.capabilities.visual,true)
    const t=JSON.stringify({kind:'visual',goal:'fictional selected visual goal'})
    yield {type:'block-start',index:0,blockType:'text'};yield {type:'text-delta',index:0,text:t}
    yield {type:'block-end',index:0,block:{type:'text',text:t}};yield {type:'finish',reason:{kind:'stop'}}
   }
  }
  ctx.llm.registerAdapter(['fictional'],new FixtureAdapter())
  const carrier=startIndependentRootModelCarrier(ctx,{root,secret,ownerCurrent:()=>true})
  const visual=startIndependentRootVisualCarrier(ctx,{root,secret,ownerCurrent:()=>true,claimVisual:g=>carrier.claimVisual(g)})
  assert.ok(carrier&&visual);assert.equal(ctx.get('agents'),undefined);assert.equal(ctx.get('sessions'),undefined)
  const proof=createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(['kouwen-ordinary-ready-v1',basename(root)])).digest('hex')
  writeFileSync(join(root,'ordinary-ready.json'),JSON.stringify({kind:'ordinary-ready',proof}),{flag:'wx',mode:0o600})
  setInterval(()=>{carrier.poll();visual.poll()},20)
  await new Promise(()=>{})
 }
 const auth=createVisionAuthorization(ctx);assert.equal(await auth.configured(),true);assert.equal(describes,1);assert.equal(resolves,0);assert.equal(posts,0)
 const ctrl=new AbortController(),access=await auth.authorize(ctrl.signal);assert.ok(access?.current());assert.equal(resolves,1)
 const connection=await connectOfficial(access.headers,ctrl.signal);assert.equal(preconnections,1);assert.equal(posts,0)
 const body=await connection.send('{"fictional":"ephemeral only"}',process.hrtime.bigint()+50_000_000n,()=>access.current())
 assert.equal(posts,1);assert.equal(JSON.parse(body).choices[0].finish_reason,'stop');connection.close()
 // Expired short final aperture is strictly denied after verified TLS.
 const a2=await auth.authorize(ctrl.signal),c2=await connectOfficial(a2.headers,ctrl.signal);assert.equal(posts,1)
 await assert.rejects(c2.send('{"fictional":"ephemeral only"}',process.hrtime.bigint()-1n,()=>true));c2.close();assert.equal(posts,1)
 // Route substitution never releases the old authorization or resolves it.
 dispose();dispose=ctx.deepseekAuth.connect('api-key','deepseek-official',()=>({baseURL:'https://example.org',reference:ref}))
 assert.equal(access.current(),false);assert.equal(await auth.configured(),false);assert.equal(await auth.authorize(ctrl.signal),null);assert.equal(resolves,2)
 dispose();dispose=ctx.deepseekAuth.connect('api-key','deepseek-official',()=>({baseURL:'https://api.deepseek.com',reference:ref}))
 configured=false;assert.equal(await auth.configured(),false);assert.equal(await auth.authorize(ctrl.signal),null);assert.equal(posts,1)
 dispose();ctx.deepseekAuth.connect('account','deepseek-official',()=>({baseURL:'https://api.deepseek.com'}))
 assert.equal(await auth.configured(),false);assert.equal(await auth.authorize(ctrl.signal),null)
 assert.equal(external,0);await ctx.dispose?.()
 console.log(JSON.stringify({actualOfficialAuth:true,actualOfficialCredentialsHelpers:true,configuredMetadataNoSecretRead:true,ownedTLSPreconnectNoPost:true,loopbackPosts:posts,expiredFinalDenied:true,wrongRouteAndOAuthDenied:true,noExternal:true,noSession:true}))
}finally{server.closeAllConnections();server.close();rmSync(dir,{recursive:true,force:true})}
