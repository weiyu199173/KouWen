/** Actual pinned DSH SDK runtime + native Team/subagent plugins against a
 * finite SYNTHETIC Messages receiver. No real model, keys, or devices. */
import assert from 'node:assert/strict'
import { createServer } from 'node:http'
import { once } from 'node:events'
import { mkdtemp, rm, writeFile, readFile } from 'node:fs/promises'
import { randomUUID } from 'node:crypto'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { DeepSeekHarness } from '@deepseek-ai/dsh-sdk-client'
import { createTreeProjection, toBriefingView } from './tree-projection.mjs'
const dir=fileURLToPath(new URL('.',import.meta.url))
const rootDir=join(dir,'../..')
const allowedTools=['subagent','team_task_create','team_task_get','team_task_list','team_task_update'].sort()
const sleep=ms=>new Promise(r=>setTimeout(r,ms))
export const TEAM_GOAL='虚构两项文字校验，仅本机团队演练'
// Same official locked runtime, one fixed fictional goal. Standalone
// checks and the original Host's isolated private worker share this code.
export async function runTeamFixture({owner,goal=TEAM_GOAL,mode='complete',signal,onSnapshot=()=>{},onHeld=()=>{}}){
if(goal!==TEAM_GOAL||!['complete','stop','failure','hold','budget'].includes(mode)||
   !owner||!/^[a-f0-9]{32}$/.test(owner.taskId)||!Number.isSafeInteger(owner.revision)||owner.revision<1||
   !Number.isSafeInteger(owner.turn)||owner.turn<1||typeof onSnapshot!=='function'||typeof onHeld!=='function')
  throw Error('Invalid isolated Team fixture')
signal?.throwIfAborted()
const stop=mode==='stop'||mode==='hold',fail=mode==='failure',streamBudget=mode==='budget'?8:20
const home=await mkdtemp(join(tmpdir(),'kouwen-team-fixture-'))
const grant={source:'dsh_local_fixture',grantId:randomUUID(),owner:{...owner},
  rootSessionId:'session-'+randomUUID().replaceAll('-',''),maxStreams:streamBudget,maxSessions:3,
  maxSpawnAttempts:3,maxTaskCreates:2,maxToolCalls:64,durationMs:30000,maxBytesPerStream:262144}
const evidenceFile=join(home,'admission.json'), admissionPatch=join(home,'team-admission.patch.yml')
await writeFile(admissionPatch,JSON.stringify([{insert:[{id:'kouwen-team-admission',
  name:pathToFileURL(join(rootDir,'team-admission.mjs')).href,config:{grant,evidenceFile}}]}]),{mode:0o600})
const admissionEvidence=async()=>JSON.parse(await readFile(evidenceFile,'utf8'))
const publicBudget=({grantId,...counts})=>counts
let harness, root, projection, subscription, listen, receipt, rpcCompleted=false, closing
let observerFailed=false
const closeHarness=()=>harness?(closing??=harness.close()):Promise.resolve()
const cancel=()=>{
  projection?.withdraw(owner)
  void closeHarness().catch(()=>{})
}
signal?.addEventListener('abort',cancel,{once:true})
const requests=new Map(), children=new Map(), rootSteps=[], events=[], views=[], errors=[]
const open=new Set(), held=new Set()
let total=0, peakChildren=0, done=false, removed=0
const maxRequests=20
let stepSerial=0
function send(res,blocks) {
  const seq=++stepSerial
  res.writeHead(200,{'content-type':'text/event-stream'})
  const tool=blocks.some(x=>x.type==='tool_use')
  const out=[{type:'message_start',message:{id:'msg_qa_'+seq,model:'deepseek-flash',usage:{input_tokens:3,output_tokens:0}}}]
  blocks.forEach((b,i)=>{
    out.push({type:'content_block_start',index:i,content_block:b.type==='tool_use'?{...b,input:{}}:{type:'text',text:''}})
    out.push({type:'content_block_delta',index:i,delta:b.type==='tool_use'?{type:'input_json_delta',partial_json:JSON.stringify(b.input)}:{type:'text_delta',text:b.text}})
    out.push({type:'content_block_stop',index:i})
  })
  out.push({type:'message_delta',delta:{stop_reason:tool?'tool_use':'end_turn'},usage:{output_tokens:1}},{type:'message_stop'})
  for(const e of out)res.write(`event: ${e.type}\ndata: ${JSON.stringify(e)}\n\n`)
  res.end()
}
const use=(name,input)=>({type:'tool_use',id:'toolu_qa_'+(++stepSerial),name,input})
const text=s=>({type:'text',text:s})
const makeTask=k=>use('team_task_create',{subject:'QA_'+k,description:'虚构校验 '+k,write_scopes:[],...(k==='B'?{blocked_by:['task-1']}: {})})
const spawn=k=>use('subagent',{name:k.toLowerCase(),description:'QA '+k,prompt:'QA_CHILD_'+k+' 仅校验本机虚构任务，禁止系统操作。'})
const claim=(k,revision,action)=>use('team_task_update',{task_id:k==='A'?'task-1':'task-2',expected_revision:revision,action})
const server=createServer(async(req,res)=>{
  open.add(res);res.once('close',()=>{open.delete(res);if(held.delete(res))removed++})
  try{
    assert.equal(req.method,'POST');assert.equal(req.url,'/v1/messages')
    if(++total>maxRequests)throw Error('fixture request bound exceeded')
    const admission=await admissionEvidence();assert.equal(admission.grantId,grant.grantId);assert.ok(total<=admission.streams)
    const chunks=[];let size=0
    for await(const c of req){size+=c.length;assert.ok(size<262144);chunks.push(c)}
    const body=JSON.parse(Buffer.concat(chunks).toString())
    assert.equal(body.model,'deepseek-flash')
    assert.equal(body.max_tokens,512);assert.equal(body.thinking?.type,'disabled')
    assert.deepEqual(body.tools.map(x=>x.name).sort(),allowedTools)
    assert.ok(!Object.hasOwn(body,'dsh_session_log')&&!Object.hasOwn(body,'dsh_plugin_packages'))
    assert.ok(body.messages.every(m=>m.content.every(c=>!['image','document'].includes(c.type))))
    const id=req.headers['x-deepseek-harness-session-id']
    assert.equal(typeof id,'string')
    const n=1+(requests.get(id)??0);requests.set(id,n)
    const raw=JSON.stringify(body.messages)
    if(id===root.id){
      rootSteps.push(n)
      if(n===1)return send(res,[makeTask('A'),makeTask('B')])
      if(n===2)return send(res,[use('team_task_update',{task_id:'task-2',expected_revision:1,action:'set_dependencies',blocked_by:[]})])
      if(n===3)return send(res,[spawn('A'),spawn('B')])
      if(n===4&&!stop)return send(res,[spawn('C')]) // both children are held in first response; prove live capacity
      // Parent receives real child completion via DSH, no fabricated result.
      if(!stop&&!fail&&raw.includes('QA_CHILD_DONE_A')&&raw.includes('QA_CHILD_DONE_B')){
        done=true;return send(res,[text('QA_PARENT_REVIEW_COMPLETE')])
      }
      return send(res,[text('QA_PARENT_WAITING')])
    }
    let k=children.get(id)
    if(!k){k=raw.includes('QA_CHILD_A')?'A':raw.includes('QA_CHILD_B')?'B':'?'; assert.ok(['A','B'].includes(k)); children.set(id,k);peakChildren=Math.max(peakChildren,children.size)}
    // Delay first two distinct child requests just until root's capacity
    // counterexample attempted; limited by the outer harness watchdog.
    if(n===1){
      if(stop)return send(res,[claim(k,k==='A'?1:2,'claim')])
      const until=Date.now()+2500
      const capacityObserved=()=>events.some(n=>n.method==='session.event'&&n.params.sessionId===root.id&&
        n.params.event.type==='tool/result'&&n.params.event.data.error?.code==='ACTIVATION_LIMIT_REACHED')
      // Delay until the actual official capacity result, not merely the
      // request that will later propose a third child. This is an observation
      // barrier in the synthetic receiver, not a production scheduler.
      while(!capacityObserved()&&Date.now()<until)await sleep(20)
      assert.equal(capacityObserved(),true,'official active-capacity result required')
      return send(res,[claim(k,k==='A'?99:2,'claim')]) // A stale CAS must produce no durable mutation.
    }
    if(stop&&n===2){held.add(res);return}
    if(fail&&k==='B'&&n===2){res.writeHead(503,{'content-type':'application/json'});res.end(JSON.stringify({error:{message:'QA_SYNTH_PRIVATE_FAILURE'}}));return}
    if(k==='A'&&n===2)return send(res,[claim(k,1,'claim')])
    if(n===(k==='A'?3:2))return send(res,[claim(k,k==='A'?2:3,'complete')])
    if(n===(k==='A'?4:3))return send(res,[text('QA_CHILD_DONE_'+k)])
    throw Error('unexpected child request')
  }catch(e){errors.push(String(e?.message??'fixture failed'));res.writeHead(400,{'content-type':'application/json'});res.end(JSON.stringify({error:{message:'QA contract refused'}}))}
})
try{
  server.listen(0,'127.0.0.1');await once(server,'listening')
  const port=server.address().port
  signal?.throwIfAborted()
  harness=new DeepSeekHarness({profile:'sdk-minimal',patches:[join(rootDir,'desktop.patch.yml'),join(dir,'team-fixture.patch.yml'),admissionPatch],
    cwd:home,processCwd:home,dshHome:home,env:{HOME:home,USERPROFILE:home,TMPDIR:home,TEMP:home,TMP:home,PATH:process.env.PATH,
      DEEPSEEK_API_KEY:'offline-fixture',DEEPSEEK_BASE_URL:`http://127.0.0.1:${port}`,
      XK_TEAM_TEST_PORT:String(port),NODE_OPTIONS:'--import='+pathToFileURL(join(dir,'loopback-guard.mjs')).href,
      DSH_SYSTEM_PROMPT:'仅合成测试，本机内部任务管理，禁止系统操作。'},
    model:'deepseek-flash',reasoningEffort:'off',maxTokens:512,approvalRequests:true,requestTimeoutMs:12000})
  harness.client.start()
  harness.client.onRequest(async()=>({outcome:'rejected'}))
  root=harness.session(grant.rootSessionId)
  await harness.start()
  const ready=await admissionEvidence();assert.equal(ready.grantId,grant.grantId);assert.equal(ready.streams,0);assert.equal(ready.toolCalls,0)
  signal?.throwIfAborted()
  projection=createTreeProjection({rootSessionId:root.id,owner})
  subscription=harness.client.subscribeSessionTree(root.id)
  // The subscription queues the root's input receipt even if it arrived
  // before the RPC returned. Only this receipt may establish the lane.
  receipt=await harness.client.prompt(root.id,[{type:'text',text:'QA_PARENT '+goal}])
  signal?.throwIfAborted()
  assert.equal(projection.bindReceipt(receipt),true)
  assert.equal(projection.bindReceipt(receipt),false)
  listen=(async()=>{try{while(true){
    const event=await subscription.next()
    if(signal?.aborted)break
    events.push(event)
    if(projection.accept(event)){
      const view=projection.snapshot();views.push(view)
      try{if(!toBriefingView(view,owner))throw Error('projection');onSnapshot(view)}
      catch{observerFailed=true}
    }
  }}catch{ /* close */ }})()
  if(stop){
    const until=Date.now()+12000
    while(held.size<2&&Date.now()<until&&!signal?.aborted)await sleep(20)
    signal?.throwIfAborted()
    assert.equal(held.size,2,'both actual child HTTP streams pending')
    assert.equal(projection.snapshot().teamTasks.filter(t=>t.status==='in_progress').length,2)
    onHeld()
    assert.equal(projection.withdraw({...owner,turn:owner.turn+1}),false)
    if(mode==='hold'){
      assert.ok(signal)
      const heldDeadline=Date.now()+30000
      while(!signal.aborted&&Date.now()<heldDeadline)await sleep(20)
      assert.equal(signal.aborted,true,'bounded waiting for actual parent stop')
    }else assert.equal(projection.withdraw(owner),true)
    const withdrawn=projection.snapshot()
    await closeHarness()
    const drain=Date.now()+3000
    while(removed<2&&Date.now()<drain)await sleep(20)
    assert.equal(removed,2,'both child connections were closed')
    assert.equal(done,false)
    assert.deepEqual(projection.snapshot(),withdrawn)
    for(const event of events)assert.equal(projection.accept(event),false)
  }else{
    await harness.client.request('session/wait',{sessionId:root.id},18000)
    rpcCompleted=true
    await sleep(20)
    signal?.throwIfAborted()
    const evidence=await admissionEvidence()
    if(mode==='budget'){
      assert.equal(evidence.streams,streamBudget);assert.equal(total,streamBudget)
      assert.ok(evidence.deniedStreams>0);assert.equal(done,false)
      assert.equal(observerFailed,false);assert.deepEqual(errors,[])
      assert.equal(projection.fail({owner,rootSessionId:root.id,treeWait:rpcCompleted}),true)
      const partial=projection.snapshot();assert.ok(toBriefingView(partial,owner))
      assert.equal(partial.events.some(e=>e.stage==='root_complete'),false)
      onSnapshot(partial)
      return {mode:'budget',syntheticRequests:total,actualChildren:children.size,admission:publicBudget(evidence),
        childStreamsClosed:removed,rootTreeWait:rpcCompleted,rootReview:done,projection:partial,answer:null}
    }
    assert.equal(done,!fail,'root synthesized success only after both child outputs returned')
  }
  const budgetProof=await admissionEvidence();assert.equal(budgetProof.streams,total);assert.equal(budgetProof.deniedStreams,0);assert.equal(budgetProof.childStarts,2)
  assert.equal(observerFailed,false)
  assert.deepEqual(errors,[])
  assert.equal(peakChildren,2)
  assert.ok(total<=maxRequests)
  const starts=events.filter(n=>n.method==='subagent.started'&&n.params.parentSessionId===root.id)
  assert.equal(starts.length,2)
  const childIds=starts.map(n=>n.params.childSessionId);assert.equal(new Set(childIds).size,2)
  assert.ok(childIds.every(id=>children.has(id)))
  const authoritative=events.filter(n=>n.method==='session.event'&&n.params.sessionId===root.id&&n.params.event.type==='team/task')
  const snapshots=authoritative.map(n=>n.params.event.data.task)
  assert.equal(snapshots.filter(t=>t.status==='pending').length,3)
  const toolErrors=events.filter(n=>n.method==='session.event'&&n.params.event.type==='tool/result'&&n.params.event.data.message.isError===true).map(n=>({code:n.params.event.data.error?.code,name:n.params.event.data.error?.name}))
  if(stop){assert.equal(snapshots.filter(t=>t.status==='completed').length,0);assert.equal(snapshots.filter(t=>t.status==='in_progress').length,2)}
  if(!stop&&!fail){
    assert.deepEqual(toolErrors.map(e=>e.code).sort(),['ACTIVATION_LIMIT_REACHED','TEAM_TASK_STALE_REVISION'])
    for(const [k,id] of [['A','task-1'],['B','task-2']]){
      const list=snapshots.filter(t=>t.id===id)
      assert.deepEqual(list.map(t=>[t.revision,t.status]),k==='A'?[[1,'pending'],[2,'in_progress'],[3,'completed']]:
        [[1,'pending'],[2,'pending'],[3,'in_progress'],[4,'completed']])
      assert.equal(list.at(-2).ownerId,list.at(-1).ownerId)
      assert.equal(children.get(list.at(-1).ownerId),k)
    }
    const finished=events.filter(n=>n.method==='subagent.finished'&&n.params.parentSessionId===root.id)
    assert.ok(childIds.every(id=>finished.some(n=>n.params.childSessionId===id&&n.params.status==='ok')))
    assert.ok(events.some(n=>n.method==='session.event'&&n.params.sessionId===root.id&&n.params.event.type==='assistant/message'&&n.params.event.data.message.content.some(b=>b.type==='text'&&b.text==='QA_PARENT_REVIEW_COMPLETE')))
    const before=projection.snapshot();for(const event of events)projection.accept(event);assert.deepEqual(projection.snapshot(),before)
    const mismatched={method:'session.event',params:{...authoritative.at(-1).params,sessionId:'unknown-session'}};assert.equal(projection.accept(mismatched),false)
    assert.equal(projection.finish({owner:{...owner,revision:owner.revision+1},rootSessionId:root.id,treeWait:true,rootReply:true}),false)
    assert.equal(projection.finish({owner,rootSessionId:root.id,treeWait:false,rootReply:true}),false)
    assert.equal(projection.finish({owner,rootSessionId:root.id,treeWait:rpcCompleted,rootReply:done}),true)
  }
  if(fail){
    assert.equal(projection.snapshot().children.filter(c=>c.state==='failed').length,1)
    assert.equal(projection.snapshot().teamTasks.filter(t=>t.status==='completed').length,1)
    assert.equal(projection.finish({owner,rootSessionId:root.id,treeWait:true,rootReply:true}),false)
    assert.equal(projection.fail({owner,rootSessionId:root.id,treeWait:rpcCompleted}),true)
  }
  // The actual ready dependency changed from a blocked B to unblocked,
  // before either child claim; no simulated child/task rows.
  assert.ok(views.some(v=>v.teamTasks.some(t=>t.teamTaskId==='task-2'&&t.blockedBy[0]==='task-1'&&t.ready===false)))
  assert.ok(views.some(v=>v.teamTasks.some(t=>t.teamTaskId==='task-2'&&t.teamTaskRevision===2&&t.blockedBy.length===0&&t.ready===true)))
  const state=projection.snapshot()
  const briefView=toBriefingView(state,owner);assert.ok(briefView)
  assert.equal(briefView.taskRow.teamTasks,2);assert.equal(briefView.taskRow.children,2)
  assert.equal(briefView.facts.length,state.events.length)
  assert.equal(briefView.detail.observedOnly,stop||fail)
  assert.ok(views.every(v=>toBriefingView(v,owner)!==null))
  assert.equal(toBriefingView(state,{...owner,revision:owner.revision+1}),null)
  assert.equal(toBriefingView(state,{...owner,turn:owner.turn+1}),null)
  assert.equal(toBriefingView({...state,source:'deepseek'},owner),null)
  const forged=structuredClone(state);forged.events[0].title='QA_PRIVATE_SPOOF'
  assert.doesNotMatch(JSON.stringify(toBriefingView(forged,owner)),/QA_PRIVATE_SPOOF/)
  forged.events[0].fixed=true;assert.equal(toBriefingView(forged,owner),null)
  const invalid=structuredClone(state);invalid.teamTasks[0].teamTaskRevision=0
  assert.equal(toBriefingView(invalid,owner),null)
  const repeated=structuredClone(state);repeated.events[1].sequence=1
  assert.equal(toBriefingView(repeated,owner),null)
  const rawLabel=JSON.stringify(briefView)
  assert.ok(!rawLabel.includes(root.id)&&!rawLabel.includes(receipt))
  assert.deepEqual(state.events.map(e=>e.sequence),state.events.map((_,i)=>i+1))
  assert.ok(views.some(v=>v.children.some(c=>c.state==='created')))
  assert.ok(views.some(v=>v.children.every(c=>c.state==='working')&&v.children.length===2))
  const serialized=JSON.stringify(views.concat([state]))
  for(const forbidden of [root.id,receipt,...childIds,'QA_PARENT','QA_CHILD','QA_SYNTH_PRIVATE_FAILURE','toolu_qa_','write_scopes','offline-fixture'])assert.ok(!serialized.includes(forbidden))
  const wrong=createTreeProjection({rootSessionId:root.id,owner})
  assert.equal(wrong.bindReceipt('wrong-receipt'),true)
  for(const event of events)assert.equal(wrong.accept(event),false)
  assert.equal(wrong.snapshot().events.length,0)
  assert.equal(state.events.at(-1).stage,stop?'root_withdrawn':fail?'root_incomplete':'root_complete')
  assert.equal(state.events.at(-1).fixed,true)
  assert.equal(state.events.filter(e=>e.stage==='root_complete').length,stop||fail?0:1)
  state.events[0].title='mutated caller copy'
  assert.notEqual(projection.snapshot().events[0].title,state.events[0].title)
  if(!signal?.aborted)onSnapshot(projection.snapshot())
  const answer=state.status==='fixture-complete'&&events.findLast(n=>n.method==='session.event'&&
    n.params.sessionId===root.id&&n.params.event.type==='assistant/message'&&
    n.params.event.data.message.content.some(b=>b.type==='text'&&b.text==='QA_PARENT_REVIEW_COMPLETE'))
    ?'QA_PARENT_REVIEW_COMPLETE':null // only after verified actual root assistant message
  return {mode:stop?'cancel':fail?'failure':'complete',syntheticRequests:total,actualChildren:childIds.length,
    realTeamEvents:snapshots.map(t=>({task:t.id,revision:t.revision,status:t.status,owner:t.ownerId?children.get(t.ownerId):null})),
    childStreamsClosed:removed,rootTreeWait:rpcCompleted,rootReview:done,toolErrors,projection:projection.snapshot(),tools:allowedTools,visibleSnapshots:views.length,briefFacts:briefView.facts.length,parentRows:1,details:briefView.detail,admission:publicBudget(budgetProof),answer}
}catch(e){
  if(!signal?.aborted)throw e
  // Early actual withdrawal is permitted, but it is not evidence that
  // both children had started, nor proof of remote cancellation.
  await closeHarness().catch(()=>{})
  return {mode:'cancel',syntheticRequests:total,actualChildren:children.size,childStreamsClosed:removed,
    rootTreeWait:false,rootReview:false,projection:projection?.snapshot()??null,answer:null}
}finally{
  signal?.removeEventListener('abort',cancel)
  try{await closeHarness()}finally{
    subscription?.close();await listen;server.closeAllConnections();await new Promise(r=>server.close(r));
    await rm(home,{recursive:true,force:true,maxRetries:3})
  }
}
}
// Preserve the standalone original QA scenarios as explicit CLI-only entry.
if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  const args=process.argv.slice(2),stop=args.includes('--stop'),fail=args.includes('--fail'),budget=args.includes('--budget')
  if(args.length>1||args.some(x=>!['--stop','--fail','--budget'].includes(x)))throw Error('QA only; no external configuration')
  try{
    const result=await runTeamFixture({owner:{taskId:'a'.repeat(32),revision:1,turn:1},mode:stop?'stop':fail?'failure':budget?'budget':'complete'})
    console.log(JSON.stringify(result))
  }catch(e){console.error('QA not accepted:',e?.name??'unknown');process.exitCode=1}
}
