// Actual official alpha.1 AgentLoop testkit and public controller methods.
// All prompts and HTTP responses fictional. Only fixed owned numeric 127.
import {allowOwnedPort,blockCount} from './actual-revision-guard.mjs'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {createServer, request as httpRequest} from 'node:http'
import {once} from 'node:events'
import {Context} from '@deepseek-ai/cordis'
import {mountAgentLoopTestDependencies,mountAgentLoopTestHarness} from '@deepseek-ai/dsh-agent-loop-testkit'
import {LlmAdapter} from '@deepseek-ai/dsh-llm'
import {SessionController} from '@deepseek-ai/dsh-api-session-controller'
import {SessionCommandController} from './controller-src/commands.ts'
import {ApiSessionAgentController} from './controller-src/agent.ts'
import {StateController} from './controller-src/state/controller.ts'
import AttachmentStore from '@deepseek-ai/dsh-attachment'
import FileUploads from '@deepseek-ai/dsh-client-file-upload'
import {revisionBoundary} from './revision-contract.mjs'
const PERSONA='你是虚空叩问。直接回答本人本次明确文字目标；没有看到、执行或独立核验的事情不得声称完成。'
const HASH=s=>createHash('sha256').update(s).digest('hex')
const first='虚构任务甲',second='现在改为虚构任务乙',foreignText='虚构的另一个手输输入'
const finishText='虚构模型答复'
const timeout=ms=>new Promise((_,reject)=>{const t=setTimeout(()=>reject(Error('fixture timeout')),ms);t.unref()})
const wait=p=>Promise.race([p,timeout(5000)])
const block=t=>[{type:'text',text:t}]
function project(req){return req.messages.map(m=>({role:m.role,content:m.content.map(b=>({type:b.type,text:b.text}))}))}
async function exercise(caseKind){
 const positive=caseKind==='correction', steer=caseKind==='steer'
 const ctx=new Context()
 const sid='session-'+(positive?'c':steer?'e':'d').repeat(32),taskId='a'.repeat(32),owner={},proofs=new Map()
 let agent,gate,ticket,seq=-1,claimed=null,port,posts=0,modelStreams=0,cancelCalls=0,tools=0,rejected=0,heldRes=null,oldClosed=false
 const events=[],sent=[],sockets=new Set()
 let firstSeenResolve;const firstSeen=new Promise(resolve=>firstSeenResolve=resolve)
 const server=createServer((req,res)=>{
   if(req.socket.remoteAddress!=='127.0.0.1'||req.method!=='POST'||req.url!=='/v1/messages'){res.writeHead(400).end();return}
   let chunks=[],n=0
   req.on('data',b=>{n+=b.length;if(n>24576)req.destroy();else chunks.push(b)})
   req.on('end',()=>{
     const body=JSON.parse(Buffer.concat(chunks).toString())
     assert.equal(body.sessionId,sid);assert.equal(body.model,'deepseek-flash')
     assert.equal(body.maxTokens,1024);assert.equal(body.reasoningEffort,'off')
     assert.deepEqual(body.messages[0],{role:'system',content:block(PERSONA)})
     posts++;sent.push(body.messages)
     if((positive||steer)&&posts===1){heldRes=res;res.on('close',()=>oldClosed=true);firstSeenResolve();return}
     res.setHeader('content-type','application/json');res.end(JSON.stringify({text:finishText+posts}))
     if(posts===1)firstSeenResolve()
   })
 })
 server.on('connection',s=>{sockets.add(s);s.once('close',()=>sockets.delete(s))})
 server.listen(0,'127.0.0.1');await once(server,'listening');port=server.address().port;allowOwnedPort(port)
 try{
   await mountAgentLoopTestDependencies(ctx,{systemPrompt:{includeHarnessIdentity:false,includeRuntimeContext:false,personaPrefix:PERSONA}})
   class OwnedAdapter extends LlmAdapter {
     async resolveModel(provider,model){return {provider,id:model,name:model,defaultMaxTokens:1024,
       reasoning:{efforts:[{id:'off',name:'off'}],defaultEffort:'off'}}}
     async *stream(req){
       assert.equal(req.sessionId,sid);assert.equal(req.provider,'deepseek-official');assert.equal(req.model,'deepseek-flash')
       const data=JSON.stringify({sessionId:sid,model:req.model,maxTokens:req.maxTokens,reasoningEffort:req.reasoningEffort,messages:project(req)})
       assert.ok(Buffer.byteLength(data)<=24576)
       const result=await new Promise((resolve,reject)=>{
         const h=httpRequest({hostname:'127.0.0.1',port,path:'/v1/messages',method:'POST',agent:false,signal:req.signal,
           headers:{'Content-Type':'application/json','Content-Length':Buffer.byteLength(data)}},r=>{
           let b='';r.on('data',x=>b+=x);r.on('end',()=>{try{resolve(JSON.parse(b).text)}catch(e){reject(e)}})
           r.on('error',reject)
         });h.on('error',reject);h.end(data)
       })
       yield {type:'block-start',index:0,blockType:'text'};yield {type:'text-delta',index:0,text:result}
       yield {type:'block-end',index:0,block:{type:'text',text:result}};yield {type:'finish',reason:{kind:'stop'}}
     }
   }
   ctx.llm.registerAdapter(['deepseek-official'],new OwnedAdapter())
   const h=await mountAgentLoopTestHarness(ctx)
   agent=await h.create(sid,{provider:'deepseek-official',model:'deepseek-flash',reasoningEffort:'off',maxTokens:1024},{cwd:process.cwd()})
   const session=agent.session
   const attachments=Object.create(AttachmentStore.prototype)
   const uploads=Object.assign(Object.create(FileUploads.prototype),{stagedFiles:new WeakMap()})
   const cc={effect:ctx.effect.bind(ctx),agents:ctx.agents,sessions:ctx.sessions,sessionProjections:ctx.sessionProjections,
     attachments,fileUploads:uploads,typertGateway:{getPendingRemoteEvents(){return []}}}
   const api=new ApiSessionAgentController(cc),commands=new SessionCommandController(cc,api,process.cwd())
   const stateController=new StateController(cc,{usingObservation(){throw Error('cold not allowed')}})
   const receiver={ctx:cc,commands,stateController}
   const ctrl={prompt:(...x)=>SessionController.prototype.prompt.call(receiver,...x),
     state:(...x)=>SessionController.prototype.state.call(receiver,...x),
     cancel:(...x)=>SessionController.prototype.cancel.call(receiver,...x),
     updateQueue:(...x)=>SessionController.prototype.updateQueue.call(receiver,...x)}
   const sig=AbortSignal.timeout(10000)
   const getState=()=>ctrl.state({sessionId:sid},sig)
   const packet=(req,text,mode='queue')=>({sessionId:sid,requestId:req,mode,content:block(text)})
   const grant=(revision,text)=>{
     const receipt={},requestId=String(revision).repeat(24),goalHash=HASH(text)
     proofs.set(receipt,{taskId,revision,requestId,goalHash});return gate.reserve(owner,receipt,{revision,requestId,goalHash})
   }
   if(!steer)gate=revisionBoundary({owner,agent,session,taskId,sessionId:sid,baselineCursor:session.seq-1,
     deadline:performance.now()+10000,clock:()=>performance.now(),
     current:()=>ctx.agents.get(sid)===agent,
     finalCurrent:(proof,scope)=>proofs.has(proof)&&JSON.stringify(proofs.get(proof))===JSON.stringify(scope)})
   ctx.on('session/event',(s,e)=>{
     if(s!==session)return
     events.push({seq:e.seq,type:e.type,turn:e.data?.turn,step:e.data?.step,
       rpc:e.type==='user/message'?e.data?.source?.rpcId:undefined,reason:e.type==='turn/end'?e.data.reason.kind:undefined})
     seq=e.seq
     if(!steer)gate.observe(owner,s,e)
   })
   ctx.on('agent/pre-step',(p,next)=>{
     if(p.agent!==agent)return next()
     claimed=p
     if(!steer&&!gate.preStep(owner,ticket,p)){rejected++;return Promise.resolve({kind:'reject'})}
     return next()
   },{global:true,prepend:true})
   ctx.on('agent/request',(p,next)=>{
     if(p.agent!==agent)return next()
     if(!steer)assert.ok(gate.prepareRequest(owner,ticket,p),'actual prepared identity')
     return next()
   },{global:true,prepend:true})
   ctx.on('llm/stream',(req,next)=>{
     if(req.sessionId!==sid)throw Error('foreign fixture request')
     // Existing dedicated PERSONA guard as before; check, do not rewrite,
     // the exact actual public system row, then match actual own history.
     assert.deepEqual(req.messages[0].content,block(PERSONA))
     assert.equal(req.messages[0].role,'system')
     if(!steer)assert.ok(gate.allowWire(owner,ticket,{...req,messages:req.messages.slice(1)}),'actual deriveMessages gate')
     assert.ok(!req.tools||req.tools.length===0)
     modelStreams++;return next()
   },{global:true,prepend:true})
   ctx.on('tools/pre-execute',e=>{tools++;return {kind:'deny',reason:'fixture-no-tools'}},{global:true,prepend:true})

   if(steer){
     assert.ok((await ctrl.prompt(packet('1'.repeat(24),first),sig)).accepted)
     await wait(firstSeen)
     assert.ok((await ctrl.prompt(packet('2'.repeat(24),second,'steer'),sig)).accepted)
     const during=await getState();assert.equal(during.running,true)
     assert.equal(posts,1);assert.equal(during.queue.length,1);assert.equal(during.queue[0].rpcId,'2'.repeat(24));assert.equal(during.queue[0].placement,'steering')
     // Actual SDK steering stays pending while the first HTTP response is held.
     heldRes.end(JSON.stringify({text:'first fixture complete'}))
     await wait(agent.whenIdle())
     assert.equal(posts,2);assert.equal(tools,0)
     let turns=events.filter(e=>e.type==='turn/start')
     let steps=events.filter(e=>e.type==='step/start')
     assert.equal(turns.length,1);assert.deepEqual(steps.map(e=>[e.turn,e.step]),[[1,1],[1,2]])
     return {officialSteerActual:true,heldFirstPosts:1,totalPosts:posts,turns:1,steps:2,tools,realProvider:0}
   }

   const old=grant(1,first);assert.ok(old);ticket=old
   assert.ok(gate.promptReceipt(owner,old,await ctrl.prompt(gate.beginPrompt(owner,old,first),sig)))
   if(positive){
     await wait(firstSeen);assert.equal(posts,1)
     assert.ok(gate.retireForOnset(owner));assert.equal(gate.publishable(owner,old),false)
     // No official cancel until actual complete new final accepted.
     const b=grant(2,second);assert.ok(b);assert.equal(gate.beginPrompt(owner,b,second),null)
     const before=await getState(),oldSignal=claimed.signal,oldTurn=claimed.turn,oldStep=claimed.step
     assert.equal(before.cursor,session.seq-1);assert.equal(before.running,true)
     const readNow=()=>({agent:ctx.agents.get(sid),session:agent.session,seq:agent.session.seq,turn:oldTurn,step:oldStep,
       signal:oldSignal,running:agent.status==='running',queue:[...agent.inbox.nextTurn,...agent.inbox.nextStep],pendingInput:[]})
     assert.ok(gate.cancelExact(owner,old,before,readNow,p=>{cancelCalls++;return ctrl.cancel(p)}))
     assert.equal(cancelCalls,1);assert.ok(oldSignal.aborted)
     assert.equal(gate.beginPrompt(owner,b,second),null)
     await wait(agent.whenIdle())
     const oldEnd=events.find(e=>e.type==='turn/end'&&e.turn===oldTurn);assert.equal(oldEnd.reason,'aborted')
     let drained=await getState()
     if(drained.queue.length){
       const q=gate.takeOldRemoval(owner,old,drained);assert.ok(q)
       assert.ok(gate.removalReceipt(owner,old,await ctrl.updateQueue(q)));drained=await getState()
     }
     assert.ok(gate.confirmIdle(owner,old,drained));assert.equal(gate.publishable(owner,old),false)
     if(heldRes&&!heldRes.writableEnded)heldRes.end(JSON.stringify({text:'fixture late old'}))
     ticket=b
     const cmd=gate.beginPrompt(owner,b,second);assert.equal(cmd.sessionId,sid)
     assert.ok(gate.promptReceipt(owner,b,await ctrl.prompt(cmd,sig)))
     await wait(agent.whenIdle())
     assert.ok(gate.confirmIdle(owner,b,await getState()));assert.ok(gate.publishable(owner,b))
     assert.equal(gate.publishable(owner,old),false);assert.equal(posts,2);assert.equal(tools,0)
     assert.deepEqual(sent[0].map(m=>m.role),['system','user'])
     assert.deepEqual(sent[1].map(m=>m.role),['system','user','user'])
     return {actualOfficialCorrection:true,sameOfficialSession:true,posts,modelStreams,cancelCalls,turns:events.filter(e=>e.type==='turn/start').length,
       firstAbort:oldEnd.reason,oldSocketClosed:oldClosed,lateOldPublished:false,latestPublished:true,tools,realProvider:0}
   }
   await wait(agent.whenIdle())
   assert.ok(gate.confirmIdle(owner,old,await getState()));assert.ok(gate.publishable(owner,old))
   assert.ok(gate.retireForOnset(owner));const b=grant(2,second)
   // Simulate real manual official input to the same dedicated preview Session
   // immediately before correction dispatch. No broad cancel and no second wire.
   assert.ok((await ctrl.prompt(packet('f'.repeat(24),foreignText),sig)).accepted)
   await wait(agent.whenIdle())
   assert.equal(gate.beginPrompt(owner,b,second),null);assert.equal(posts,1);assert.ok(rejected>=1)
   return {actualOfficialForeignInput:true,posts,modelStreams,rejected,cancelCalls,latestPublished:false,tools,realProvider:0}
 }catch(e){
   console.error('fixture failure',caseKind,e.stack,JSON.stringify({posts,modelStreams,cancelCalls,rejected,report:gate?.report(),events}));throw e
 }finally{
   for(const s of sockets)s.destroy()
   await new Promise(resolve=>server.close(resolve))
   await ctx.fiber.dispose()
 }
}
for(const kind of ['correction','foreign','steer']){
 const result=await exercise(kind);assert.equal(blockCount(),0);console.log(JSON.stringify({...result,blockedExternal:0}))
}
