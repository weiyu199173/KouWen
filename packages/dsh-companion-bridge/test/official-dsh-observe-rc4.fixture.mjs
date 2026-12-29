import {rc1,fixtureModule,fixtureModuleUrl,fixtureWorkspace} from './official-fixture-runtime.mjs'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
const api=await fixtureModule('dsh-api-session-controller')
const messages=await fixtureModule('dsh-llm')
const {Session}=await fixtureModule('dsh-session-store')
const {ArraySessionData}=await fixtureModule('dsh-session-data')
const {checkSessionLog,buildSessionHeader}=await fixtureModule('dsh-session')
await fixtureModule('dsh-agent')
import {createOfficialDshObserver} from '../official-dsh-observe.mjs'
const sha=s=>createHash('sha256').update(s).digest('hex')
// Exact published runtime source, not an invented active-cancel service.
// Re-audit before transferring the rc.4 finding to another SDK revision.
if(rc1){for(const pkg of ['dsh-api-session-controller','dsh-agent','dsh-agent-loop'])fixtureModuleUrl(pkg)}else for(const [pkg,hash] of Object.entries({
  'dsh-api-session-controller':'b01d403a8519fe3f1b18fd7f4a1733b345c0465582776f594d8d13b3b0310c28',
  'dsh-agent':'337db845f34d05255be899166299be01c56b0d92c46dddcf2b7f07eafafd6587',
  'dsh-agent-loop':'0fd3fdba8bc06c1b88e364495b93ee19809f6ea55eb9d00ab52268b2dc3c14d0'
}))assert.equal(sha(readFileSync(new URL('../../xk-agent/node_modules/@deepseek-ai/'+pkg+'/lib/index.js',import.meta.url))),hash)
const id=n=>'session-'+n.toString(16).padStart(32,'0')
const req=n=>n.toString(16).padStart(32,'0')
const sessions=new Map(),agentMap=new Map()
const {workspace,workspaces,env}=fixtureWorkspace('approved','/synthetic-selected')
const presets={resolve:async id=>({id}),composedPreset:()=> 'workbench'}
const persistence={stat:async id=>sessions.has(id)?{header:sessions.get(id).header}:undefined}
const agents={get:k=>agentMap.get(k),turnBoundaryOf:()=>({openTurnStartSeq:null,lastTurn:0})}
const controller=Object.create(api.SessionController.prototype)
controller.commands={create:()=>{throw Error('observer must not create')}}
controller.agents={resolveAgent:()=>{throw Error('observer must not resume')}}
const rows=[{options:{name:'@deepseek-ai/dsh-api-session-controller'},moduleNamespace:api,id:'controller',fiber:{},disabled:false},
    {options:{name:'@deepseek-ai/dsh-llm'},moduleNamespace:messages,id:'message',fiber:{},disabled:false}]
const ctx={get:k=>({sessionController:controller,workspaceRegistry:workspaces,agentPresets:presets,
    sessionPersistence:persistence,sessions,agents,loader})[k]}
const loader={entries:()=>rows,resolve:k=>rows.find(r=>r.id===k)}
const permitted=new Map(),stops=new Map(),spent=new Set()
let removes=0,cancels=0
const owner={
    current:s=>permitted.get(s.requestId)===JSON.stringify(s),
    stopCurrent:(s,n)=>permitted.get(s.requestId)===JSON.stringify(s)&&stops.get(n)===s.requestId,
    consumeStop:(s,n)=>{if(!owner.stopCurrent(s,n)||spent.has(n))return false;spent.add(n);return true}
}
const observer=createOfficialDshObserver(ctx,owner),signal=new AbortController().signal
function setup(n,goal,session=null){
    if(session===null){
        const key=id(n),header=buildSessionHeader(key,{cwd:workspace.path})
        session=Session.fromData(new ArraySessionData(checkSessionLog(key,header,[],undefined,'create'),{}),{mode:'create'})
        const queue=[],nextStep=[]
        const agent={id:key,session,status:'idle',ctx:{},model:{current:()=>({provider:'deepseek-official',model:'deepseek-flash',reasoningEffort:'off'})},
          inbox:{nextTurn:queue,nextStep,remove(messageId){
            const i=queue.findIndex(m=>m.id===messageId);if(i<0)return false
            session.append('agent/inbox/spliced',{target:'next-turn',start:i,removedCount:1,inserted:[],outcome:'canceled'})
            queue.splice(i,1);removes++;return true
          }},cancel(){cancels++;throw Error('no broad cancel')}}
        workspace.sessionIds.push(key);sessions.set(key,session);agentMap.set(key,agent)
    }
    const agent=agentMap.get(session.id),message=messages.createUserMessage({
      source:{kind:'user',rpcId:req(n)},content:[{type:'text',text:goal}]})
    const q=agent.inbox.nextTurn,insertion=session.append('agent/inbox/spliced',
       {target:'next-turn',start:q.length,inserted:[message]});q.push(message)
    const scope={profileRef:'profile',projectRef:'project',taskId:req(1000+n),revision:1,
        authorityEpoch:1,ownerGeneration:1,requestId:req(n),goalHash:sha(goal),sessionId:session.id,
        createdAt:session.header.createdAt,messageId:message.id,insertionSeq:insertion.seq,
        workspaceId:workspace.id,workspacePath:workspace.path,agentPreset:'workbench',
        provider:'deepseek-official',model:'deepseek-flash',reasoningEffort:'off',
        endpoint:'https://api.deepseek.com/anthropic/v1/messages',configuration:'a'.repeat(64)}
    permitted.set(scope.requestId,JSON.stringify(scope))
    return {scope,session,agent,message}
}
function enter(f,turn=1,foreign=false){
    const {session,agent,message}=f,q=agent.inbox.nextTurn,i=q.findIndex(m=>m.id===message.id)
    assert.ok(i>=0)
    session.append('turn/start',{turn})
    session.append('agent/inbox/spliced',{target:'next-turn',start:i,removedCount:1,inserted:[]});q.splice(i,1)
    session.append('step/start',{turn,step:1})
    session.append('user/message',message,{surfaceOp:'append'})
    if(foreign){
      const other=messages.createUserMessage({source:{kind:'user',rpcId:req(888)},content:[{type:'text',text:'unrelated foreign goal'}]})
      session.append('user/message',other,{surfaceOp:'append'})
    }
    agent.status='running'
}
function answer(f,text,turn=1,{provider='deepseek-official',interrupted=false}={}){
    const content=[{type:'reasoning',text:'must not expose private reasoning'},{type:'text',text}]
    const message=messages.createAssistantMessage({content,source:{provider,model:'deepseek-flash'}})
    f.session.append('assistant/message',{turn,step:1,message,stream:[],...(interrupted?{interrupted:true}:{})},{surfaceOp:'append'})
}
function end(f,kind='completed',turn=1){
    f.session.append('step/end',{turn,step:1})
    const reason=kind==='aborted'?{kind,reason:{kind:'user'}}:
      kind==='error'?{kind,error:{message:'private raw failure with path',code:'UNKNOWN'}}:{kind}
    f.session.append('turn/end',{turn,reason})
    f.agent.status='idle'
}
const a=setup(1,'first request'),b=setup(2,'independent other session')
let x=await observer.observe(a.scope,signal)
assert.equal(x.status,'queued');assert.equal(x.proof.eventSeq,a.scope.insertionSeq);assert.equal(x.answer,null)
assert.equal((await observer.observe(b.scope,signal)).status,'queued')
enter(a)
x=await observer.observe(a.scope,signal)
assert.equal(x.status,'running');assert.equal(x.proof.turn,1);assert.equal(x.proof.stage,'entered')
answer(a,'actual visible answer')
x=await observer.observe(a.scope,signal);assert.equal(x.status,'running') // no terminal yet
end(a)
x=await observer.observe(a.scope,signal)
assert.equal(x.status,'completed');assert.equal(x.answer,'actual visible answer')
assert.equal(x.proof.answerHash,sha(x.answer));assert.equal(x.proof.requestId,a.scope.requestId)
assert.equal(x.proof.ownerGeneration,a.scope.ownerGeneration);assert.equal(x.proof.turn,1)
assert.equal(x.proof.reason,'completed');assert.equal(JSON.stringify(x).includes('private reasoning'),false)
assert.equal((await observer.observe(b.scope,signal)).status,'queued')
const second=setup(3,'second same Session',a.session)
assert.equal((await observer.observe(second.scope,signal)).status,'queued')
enter(second,2);answer(second,'second answer',2);end(second,'completed',2)
assert.equal((await observer.observe(second.scope,signal)).answer,'second answer')
assert.equal((await observer.observe(a.scope,signal)).answer,'actual visible answer') // old proof never successor
const stop=setup(4,'cancel exact queued',b.session)
const stopId=req(500);stops.set(stopId,stop.scope.requestId)
const before=b.agent.inbox.nextTurn.map(m=>m.id)
assert.equal(before.includes(b.message.id),true)
const stopped=await observer.stop(stop.scope,stopId,signal)
assert.equal(stopped.status,'stopped');assert.equal(stopped.proof.stage,'pending-remove')
assert.equal(stopped.proof.reason,'canceled');assert.equal(removes,1)
assert.equal(b.agent.inbox.nextTurn.some(m=>m.id===b.message.id),true)
assert.equal(b.agent.inbox.nextTurn.some(m=>m.id===stop.message.id),false)
assert.equal((await observer.stop(stop.scope,stopId,signal)).status,'stopped')
assert.equal(removes,1);assert.equal(cancels,0)
enter(b)
const activeStop=req(501);stops.set(activeStop,b.scope.requestId)
assert.equal((await observer.stop(b.scope,activeStop,signal)).status,'unknown')
assert.equal(cancels,0);assert.equal(spent.has(activeStop),false)
end(b,'aborted')
x=await observer.observe(b.scope,signal)
assert.equal(x.status,'stopped');assert.equal(x.proof.stage,'turn-end');assert.equal(x.proof.reason,'aborted')
const failed=setup(5,'failure')
enter(failed);end(failed,'error')
x=await observer.observe(failed.scope,signal)
assert.equal(x.status,'failed');assert.equal(x.proof.reason,'error')
assert.equal(JSON.stringify(x).includes('private raw failure'),false)
const clipped=setup(6,'token ceiling');enter(clipped);answer(clipped,'partial visible');end(clipped,'max-tokens')
assert.equal((await observer.observe(clipped.scope,signal)).status,'failed')
const foreign=setup(7,'mixed turn');enter(foreign,1,true);answer(foreign,'mixed answer');end(foreign)
x=await observer.observe(foreign.scope,signal);assert.equal(x.status,'unknown')
assert.equal(x.proof.reason,'mixed-user-input');assert.equal(x.answer,null)
const wrong=setup(8,'changed route');enter(wrong);answer(wrong,'unknown route output',1,{provider:'other'});end(wrong)
x=await observer.observe(wrong.scope,signal);assert.equal(x.status,'unknown');assert.equal(x.proof.reason,'model-mismatch')
const replaced=setup(9,'pending revision')
const newMessage=messages.createUserMessage({source:{kind:'user',rpcId:req(900)},content:[{type:'text',text:'new revision'}]})
replaced.session.append('agent/inbox/spliced',{target:'next-turn',start:0,removedCount:1,inserted:[newMessage],outcome:'canceled'})
replaced.agent.inbox.nextTurn.splice(0,1,newMessage)
assert.equal((await observer.observe(replaced.scope,signal)).status,'superseded')
const malformed={...a.scope,goalHash:'b'.repeat(64)}
assert.equal((await observer.observe(malformed,signal)).status,'unavailable')
permitted.set(malformed.requestId,JSON.stringify(malformed))
assert.equal((await observer.observe(malformed,signal)).status,'unavailable') // exact original message hash
permitted.set(a.scope.requestId,JSON.stringify(a.scope))
const revoked=setup(10,'withdraw observation');permitted.delete(revoked.scope.requestId)
assert.equal((await observer.observe(revoked.scope,signal)).status,'unavailable')
const long=setup(11,'large answer');enter(long);answer(long,'汉'.repeat(4000));end(long)
x=await observer.observe(long.scope,signal);assert.equal(x.status,'completed')
assert.equal(x.proof.answerTruncated,true);assert.ok(Buffer.byteLength(x.answer)<=8192)
const account=setup(12,'actual configured account task')
account.scope.provider='deepseek-account';account.scope.configuration='d'.repeat(64)
account.agent.model.current=()=>({provider:'deepseek-account',model:'deepseek-flash',reasoningEffort:'off'})
permitted.set(account.scope.requestId,JSON.stringify(account.scope))
enter(account);answer(account,'account visible result',1,{provider:'deepseek-account'});end(account)
assert.equal((await observer.observe(account.scope,signal)).status,'completed')
const otherRoute={...account.scope,provider:'deepseek-official'}
permitted.set(otherRoute.requestId,JSON.stringify(otherRoute))
assert.equal((await observer.observe(otherRoute,signal)).status,'unavailable')
// Actual Session objects must leave both a same-Session queued successor
// and another active Session untouched when exact active CAS is unavailable.
const target=setup(13,'active exact target'),queuedNeighbor=setup(14,'owned successor',target.session)
const otherActive=setup(15,'independent running session')
enter(target);enter(otherActive)
const activeId=req(513);stops.set(activeId,target.scope.requestId)
const targetCut=target.session.seq,otherCut=otherActive.session.seq,removeCut=removes
const unknown=await observer.stop(target.scope,activeId,signal)
assert.deepEqual(unknown,{status:'unknown',proof:null,answer:null})
assert.equal(spent.has(activeId),false);assert.equal(cancels,0)
assert.equal(target.session.seq,targetCut);assert.equal(otherActive.session.seq,otherCut)
assert.equal(removes,removeCut)
assert.equal((await observer.observe(queuedNeighbor.scope,signal)).status,'queued')
assert.equal((await observer.observe(otherActive.scope,signal)).status,'running')
// Only genuine subsequently observed exact turn/end(aborted) may change
// unknown to stopped; it is not an acknowledgement of our denied action.
end(target,'aborted')
x=await observer.stop(target.scope,activeId,signal)
assert.equal(x.status,'stopped');assert.equal(x.proof.stage,'turn-end')
assert.equal(x.proof.turn,1);assert.ok(x.proof.eventSeq>=targetCut)
assert.equal(cancels,0);assert.equal(spent.has(activeId),false)
assert.equal((await observer.observe(queuedNeighbor.scope,signal)).status,'queued')
assert.equal(otherActive.session.seq,otherCut);assert.equal((await observer.observe(otherActive.scope,signal)).status,'running')
if(rc1){
  const before=queuedNeighbor.session.seq
  env.resources.push({kind:'dir',path:'/unapproved'})
  assert.equal((await observer.observe(queuedNeighbor.scope,signal)).status,'unavailable')
  assert.equal((await observer.stop(queuedNeighbor.scope,req(999),signal)).status,'not_admitted')
  assert.equal(queuedNeighbor.session.seq,before)
  env.resources.pop()
}
observer.close();assert.equal((await observer.observe(a.scope,signal)).status,'unavailable')
console.log((rc1?'rc.1':'rc.4')+' actual Session log lifecycle: queued/running/completed/failed/aborted/exact pending stop/foreign/target proof PASS; synthetic events only')
