// Fictional local official runtime; actual authenticated Desktop Peer and
// original session/title projection. Client UI uses exact service interfaces
// in a test double, never opens an actual window.
import assert from 'node:assert/strict'
import {createRequire,syncBuiltinESMExports} from 'node:module'
import {pathToFileURL} from 'node:url'
import {join} from 'node:path'
import {mkdtempSync,readFileSync,writeFileSync,rmSync,unlinkSync,existsSync} from 'node:fs'
import {createHmac} from 'node:crypto'
import {tmpdir} from 'node:os'
import vm from 'node:vm'
import {actualDesktopPeer,officialSessionTitle,startOrdinaryNavigation,ordinaryPairReady} from './ordinary-navigation.mjs'
const [fixture,authPath]=process.argv.slice(2)
const req=createRequire(join(fixture,'package.json')),load=async n=>import(pathToFileURL(req.resolve(n)))
let outside=0
const deny=()=>{outside++;throw Error('no external calls')}
for(const n of ['node:net','node:tls']){const x=req(n);if(x.connect)x.connect=deny;if(x.createConnection)x.createConnection=deny;if(x.Socket)x.Socket.prototype.connect=deny}
const dns=req('node:dns');for(const k of ['lookup','lookupService','resolve','resolve4','resolve6']){if(dns[k])dns[k]=deny;if(dns.promises[k])dns.promises[k]=deny}
req('node:dgram').createSocket=deny;globalThis.fetch=deny;syncBuiltinESMExports()
const {Context}=await load('@deepseek-ai/cordis'),conn=await load('@deepseek-ai/dsh-client-connection')
const auth=await import(pathToFileURL(join(authPath,'lib/index.js')))
const {mountAgentLoopTestDependencies,mountAgentLoopTestHarness}=await load('@deepseek-ai/dsh-agent-loop-testkit')
const {LlmAdapter}=await load('@deepseek-ai/dsh-llm')
const {titleProjectionDefinition}=await load('@deepseek-ai/dsh-session-title')
const root=mkdtempSync(join(tmpdir(),'kw-nav-fictional-')),ctx=new Context(),secret='a'.repeat(64),credential='x'.repeat(43)
const sign=a=>createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(a)).digest('hex')
const ordinaryReady=join(root,'ordinary-ready.json')
writeFileSync(ordinaryReady,JSON.stringify({kind:'ordinary-ready',proof:sign(['kouwen-ordinary-ready-v1',root.split('/').pop()])}),{mode:0o600})
assert.equal(ordinaryPairReady(root,secret),true)
let nav,route,closeUI,open=[]
try{
  await mountAgentLoopTestDependencies(ctx,{workingDirectory:true,systemPrompt:{includeHarnessIdentity:false,includeRuntimeContext:false}})
  const persistence=await load('@deepseek-ai/dsh-session-persistence-jsonl')
  await ctx.plugin(persistence,{root:join(root,'sessions')})
  class Adapter extends LlmAdapter {async *stream(){throw Error('no model')}}
  ctx.llm.registerAdapter(['fictional'],new Adapter())
  const harness=await mountAgentLoopTestHarness(ctx)
  await ctx.sessionProjections.register(titleProjectionDefinition)
  const agent=await harness.create('session-'+'b'.repeat(32),{provider:'fictional',model:'fictional',reasoningEffort:'off',maxTokens:1024},{cwd:root})
  agent.session.append([['session/title',{title:'Fictional official task',source:{kind:'user'},messageSeqs:[]}]])
  assert.equal(officialSessionTitle(ctx,agent),'Fictional official task')
  new conn.ConnectionAuthentication(ctx)
  await ctx.plugin({inject:['connection:authentication'],apply(c){new conn.HostConnectionService(c,[])}}).await()
  await ctx.plugin(auth,{readSecret:()=>credential}).await()
  const peer=ctx.connection.authentication.authenticate({headers:new Headers({cookie:'dsh-desktop-session='+credential})}).peer
  assert.equal(actualDesktopPeer(ctx,peer),true)
  assert.equal(actualDesktopPeer(ctx,ctx.connection.browserPeer),false)
  const other=ctx.connection.createPeer({principal:{kind:'owner'}})
  assert.equal(actualDesktopPeer(ctx,other),false)
  const carrier={registry:ctx.registry,agents:ctx.agents,connection:ctx.connection,
    get(k){return k==='connection'?{rpc:{handle(channel,h){assert.equal(channel,'/kw-ordinary-navigation');route=h;return ()=>{}}}}:ctx.get(k)},
    sessionController:{state:async()=>({active:true,running:false,queue:[],pendingInput:[]})}}
  nav=startOrdinaryNavigation(carrier,{root,secret,ownerCurrent:()=>ordinaryPairReady(root,secret)})
  const g={taskId:'c'.repeat(32),revision:1,requestId:'d'.repeat(24)}
  assert.equal(nav.complete(agent,g),'Fictional official task')
  const s=new AbortController().signal,routeCall=(k,p,who=peer)=>route(k,p,s,who)
  assert.equal((await routeCall('take',{},other)).value,null)
  assert.equal((await routeCall('take',{})).value,null)
  const r=JSON.parse(readFileSync(join(root,'ordinary-navigation-ready.json')))
  assert.equal(r.proof,sign(['kouwen-ordinary-navigation-ready-v1',root.split('/').pop(),r.expiresAtMs]))
  const nonce='e'.repeat(64),expiresAtMs=Date.now()+6500
  writeFileSync(join(root,'ordinary-navigation-grant.json'),JSON.stringify({kind:'ordinary-navigation-request',nonce,...g,expiresAtMs,
    proof:sign(['kouwen-ordinary-navigation-v1',nonce,g.taskId,g.revision,g.requestId,expiresAtMs])}),{mode:0o600})
  const generation={},id=agent.session.id
  let plugin
  vm.runInNewContext(readFileSync(new URL('./client.js',import.meta.url),'utf8'),{window:{__ModuleLoader__:{load(m){plugin=m.factory()}}},setInterval,clearInterval,AbortSignal})
  plugin.apply({connection:{generation:{getSnapshot:()=>generation},rpc:{call:async(c,k,p)=>routeCall(k,p)}},
    sessions:{list:{getSnapshot:()=>({byId:{[id]:{id}}})}},workspaces:{list:{getSnapshot:()=>({archivedSessionIds:[]})}},
    remoteAccess:{source:(k,s,a)=>({getSnapshot:()=>k==='session'&&s===id&&a==='session/follow'})},
    uiWorkspace:{openSession:s=>open.push(s)},effect(fn){closeUI=fn()}})
  await new Promise(r=>setTimeout(r,150))
  assert.deepEqual(open,[id])
  const result=JSON.parse(readFileSync(join(root,'ordinary-navigation-result-'+nonce+'.json')))
  assert.equal(result.status,'opened');assert.equal(result.proof,sign(['kouwen-ordinary-navigation-result-v1',nonce,'opened']))
  assert.equal((await routeCall('take',{})).value,null)
  unlinkSync(ordinaryReady)
  assert.equal(ordinaryPairReady(root,secret),false)
  assert.equal((await routeCall('take',{})).value,null)
  assert.equal(existsSync(join(root,'ordinary-navigation-ready.json')),false)
  assert.equal(existsSync(join(root,'ordinary-navigation-title.json')),false)
  assert.equal(outside,0)
  console.log(JSON.stringify({actualDesktopPeer:true,foreignOwnerRejected:true,actualSessionProjection:true,exactClientInvocation:open.length,duplicateRejected:true,external:outside}))
}finally{closeUI?.();nav?.close();await ctx.fiber.dispose();rmSync(root,{recursive:true,force:true})}
