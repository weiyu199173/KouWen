// Fictional local official runtime; actual authenticated Desktop Peer and
// original session/title projection. Client UI uses exact service interfaces
// in a test double, never opens an actual window.
import assert from 'node:assert/strict'
import {createRequire,syncBuiltinESMExports} from 'node:module'
import {pathToFileURL} from 'node:url'
import {join} from 'node:path'
import {mkdtempSync,readFileSync,writeFileSync,rmSync,unlinkSync,existsSync} from 'node:fs'
import {createHmac,createHash} from 'node:crypto'
import {tmpdir} from 'node:os'
import vm from 'node:vm'
import {Readable,PassThrough} from 'node:stream'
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
let nav,route,closeUI,clientRoot,foreignRoot,scoped,open=[],mainView=false,openSucceeds=true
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
  const agentB=await harness.create('session-'+'1'.repeat(32),{provider:'fictional',model:'fictional',reasoningEffort:'off',maxTokens:1024},{cwd:root})
  agentB.session.append([['session/title',{title:'Fictional independent task',source:{kind:'user'},messageSeqs:[]}]])
  assert.equal(officialSessionTitle(ctx,agentB),'Fictional independent task')
  new conn.ConnectionAuthentication(ctx)
  await ctx.plugin({inject:['connection:authentication'],apply(c){new conn.HostConnectionService(c,[])}}).await()
  await ctx.plugin(auth,{readSecret:()=>credential}).await()
  const peer=ctx.connection.authentication.authenticate({headers:new Headers({cookie:'dsh-desktop-session='+credential})}).peer
  assert.equal(actualDesktopPeer(ctx,peer),true)
  assert.equal(actualDesktopPeer(ctx,ctx.connection.browserPeer),false)
  const other=ctx.connection.createPeer({principal:{kind:'owner'}})
  assert.equal(actualDesktopPeer(ctx,other),false)
  // Use actual Cordis caller with the same service declaration boundary as
  // the ordinary plugin, not a fake object containing connection directly.
  // WebServer socket I/O alone is replaced by an in-memory route registry.
  ctx.provide('webServer',{register(row){assert.equal(row.path,'/kw-ordinary-navigation');assert.equal(row.auth,'required');route=row;return ()=>{route=null}}})
  if(!ctx.get('sessionController'))ctx.provide('sessionController',{state:async()=>({active:true,running:false,queue:[],pendingInput:[]})})
  await ctx.plugin({name:'fixture-ordinary-scope',inject:['agents','sessionController'],apply(c){
    scoped=c;nav=startOrdinaryNavigation(c,{root,secret,ownerCurrent:()=>ordinaryPairReady(root,secret)})
  }}).await()
  assert.throws(()=>scoped.connection.browserPeer) // exact old direct-service error
  assert.equal(actualDesktopPeer(scoped,peer),true)
  assert.equal(actualDesktopPeer(scoped,other),false)
  assert.equal(actualDesktopPeer(scoped,ctx.connection.browserPeer),false)
  assert.ok(route)
  const actualClient=await load('@deepseek-ai/dsh-client-connection/client')
  const makeClient=who=>{
    const c=new Context()
    actualClient.installConnection(c,{transport:{fetch:async(input,init)=>{
      assert.ok(route);const req=Readable.from([Buffer.from(init.body)])
      req.url=new URL(input,'http://fixture.invalid/').pathname;req.method=init.method;req.headers=init.headers
      assert.ok(req.url.startsWith('/kw-ordinary-navigation/'))
      const res=new PassThrough(),chunks=[];let status,headers
      res.writeHead=(code,h)=>{status=code;headers=h;return res}
      res.on('data',chunk=>chunks.push(chunk))
      await route.handler(req,res,who)
      return new Response(Buffer.concat(chunks),{status,headers})
    }}})
    return c
  }
  clientRoot=makeClient(peer);foreignRoot=makeClient(other)
  const s=new AbortController().signal,routeCall=(k,p,who=peer)=>
    (who===peer?clientRoot:foreignRoot).get('connection').rpc.call('/kw-ordinary-navigation',k,p,s)
  const g={taskId:'c'.repeat(32),revision:1,requestId:'d'.repeat(24)}
  assert.equal(nav.complete(agent,g),'Fictional official task')
  assert.equal((await routeCall('take',{},other)).value,null)
  assert.equal(existsSync(join(root,'ordinary-navigation-ready.json')),false)
  assert.equal((await routeCall('probe',{stage:'applied'})).value,true)
  assert.equal(existsSync(join(root,'ordinary-navigation-ready.json')),false) // diagnostic cannot grant readiness
  assert.equal((await routeCall('take',{})).value,null)
  const r=JSON.parse(readFileSync(join(root,'ordinary-navigation-ready.json')))
  assert.equal(r.proof,sign(['kouwen-ordinary-navigation-ready-v1',root.split('/').pop(),r.expiresAtMs]))
  const nonce='e'.repeat(64),expiresAtMs=Date.now()+6500
  writeFileSync(join(root,'ordinary-navigation-grant.json'),JSON.stringify({kind:'ordinary-navigation-request',nonce,...g,expiresAtMs,
    proof:sign(['kouwen-ordinary-navigation-v1',nonce,g.taskId,g.revision,g.requestId,expiresAtMs])}),{mode:0o600})
  // Actual first claim remains valid while an unrelated task completes.
  const pendingA=(await routeCall('take',{})).value
  assert.ok(pendingA?.ticket)
  const gB={taskId:'2'.repeat(32),revision:2,requestId:'3'.repeat(24)}
  assert.equal(nav.complete(agentB,gB),'Fictional independent task')
  assert.deepEqual((await routeCall('take',{})).value,pendingA)
  const nameFor=v=>'ordinary-navigation-title-'+createHash('sha256').update(v.taskId+':'+v.revision+':'+v.requestId).digest('hex').slice(0,16)+'.json'
  const titleA=JSON.parse(readFileSync(join(root,nameFor(g)))),titleB=JSON.parse(readFileSync(join(root,nameFor(gB))))
  assert.equal(titleA.title,'Fictional official task');assert.equal(titleB.title,'Fictional independent task')
  assert.equal(titleA.proof,sign(['kouwen-ordinary-navigation-title-v1',g.taskId,g.revision,g.requestId,titleA.title]))
  assert.equal(titleB.proof,sign(['kouwen-ordinary-navigation-title-v1',gB.taskId,gB.revision,gB.requestId,titleB.title]))
  const generation={},id=agent.session.id,idB=agentB.session.id
  let selectedId=null
  let plugin
  vm.runInNewContext(readFileSync(new URL('./client.js',import.meta.url),'utf8'),{window:{__ModuleLoader__:{load(m){plugin=m.factory()}}},setInterval,clearInterval,AbortSignal})
  plugin.apply({connection:{generation:{getSnapshot:()=>generation},rpc:clientRoot.get('connection').rpc},
    sessions:{list:{getSnapshot:()=>({byId:{[id]:{id},[idB]:{id:idB}}})},retainInfo:s=>({getSnapshot:()=>({retainedBy:mainView&&s===selectedId?{mainView:1}:{}})})},
    workspaces:{list:{getSnapshot:()=>({archivedSessionIds:[]})}},
    remoteAccess:{source:(k,s,a)=>({getSnapshot:()=>k==='session'&&[id,idB].includes(s)&&a==='session/follow'})},
    uiWorkspace:{openSession:s=>{open.push(s);selectedId=s;mainView=openSucceeds}},effect(fn){closeUI=fn()}})
  await new Promise(r=>setTimeout(r,300))
  assert.deepEqual(open,[id])
  const result=JSON.parse(readFileSync(join(root,'ordinary-navigation-result-'+nonce+'.json')))
  assert.equal(result.status,'opened');assert.equal(result.proof,sign(['kouwen-ordinary-navigation-result-v1',nonce,'opened']))
  assert.equal((await routeCall('take',{})).value,null)
  const diagnostic=JSON.parse(readFileSync(join(root,'ordinary-navigation-diagnostic.json')))
  assert.equal(diagnostic.route,'registered');assert.equal(diagnostic.clientApplied,true);assert.equal(diagnostic.generationReady,true)
  assert.equal(diagnostic.peerAdmitted,true);assert.equal(diagnostic.claim,'admitted');assert.equal(diagnostic.ack,'opened')
  // A void open call alone is not a verified selection; read-back failure
  // is refused even though the same actual private RPC reached the Client.
  openSucceeds=false;mainView=false
  const nonce2='f'.repeat(64),until2=Date.now()+6500
  writeFileSync(join(root,'ordinary-navigation-grant.json'),JSON.stringify({kind:'ordinary-navigation-request',nonce:nonce2,...g,expiresAtMs:until2,
    proof:sign(['kouwen-ordinary-navigation-v1',nonce2,g.taskId,g.revision,g.requestId,until2])}),{mode:0o600})
  await new Promise(r=>setTimeout(r,900))
  const refused=JSON.parse(readFileSync(join(root,'ordinary-navigation-result-'+nonce2+'.json')))
  assert.equal(refused.status,'not_admitted');assert.equal(open.length,2)
  openSucceeds=true;mainView=false
  const nonceB='4'.repeat(64),untilB=Date.now()+6500
  writeFileSync(join(root,'ordinary-navigation-grant.json'),JSON.stringify({kind:'ordinary-navigation-request',nonce:nonceB,...gB,expiresAtMs:untilB,
    proof:sign(['kouwen-ordinary-navigation-v1',nonceB,gB.taskId,gB.revision,gB.requestId,untilB])}),{mode:0o600})
  await new Promise(r=>setTimeout(r,900))
  const resultB=JSON.parse(readFileSync(join(root,'ordinary-navigation-result-'+nonceB+'.json')))
  assert.equal(resultB.status,'opened');assert.deepEqual(open,[id,id,idB])
  // Starting a new turn of B retires its old completion only; A's title survives.
  nav.begin(gB)
  assert.equal(existsSync(join(root,nameFor(gB))),false)
  assert.equal(existsSync(join(root,nameFor(g))),true)
  unlinkSync(ordinaryReady)
  assert.equal(ordinaryPairReady(root,secret),false)
  assert.equal((await routeCall('take',{})).value,null)
  assert.equal(existsSync(join(root,'ordinary-navigation-ready.json')),false)
  assert.equal(existsSync(join(root,'ordinary-navigation-title.json')),false)
  assert.equal(existsSync(join(root,nameFor(g))),false)
  assert.equal(existsSync(join(root,'ordinary-navigation-diagnostic.json')),false)
  assert.equal(outside,0)
  console.log(JSON.stringify({actualScopedDesktopPeer:true,foreignOwnerRejected:true,actualSessionProjection:true,actualRouteAndClientRpc:true,exactClientInvocation:open.length,verifiedSelection:2,independentTitles:2,pendingUnrelatedCompletionPreserved:true,steeredRevisionNavigation:true,unconfirmedSelectionRejected:1,duplicateRejected:true,external:outside}))
}finally{closeUI?.();nav?.close();await clientRoot?.fiber.dispose();await foreignRoot?.fiber.dispose();await ctx.fiber.dispose();rmSync(root,{recursive:true,force:true})}
