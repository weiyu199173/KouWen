import {rc1,fixtureModule,fixtureModuleUrl,fixtureWorkspace} from './official-fixture-runtime.mjs'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
const api=await fixtureModule('dsh-api-session-controller')
const messages=await fixtureModule('dsh-llm')
const {Session}=await fixtureModule('dsh-session-store')
const {ArraySessionData}=await fixtureModule('dsh-session-data')
const {checkSessionLog,buildSessionHeader}=await fixtureModule('dsh-session')
await fixtureModule('dsh-agent')
import {createOfficialDshExecutor} from '../official-dsh-executor.mjs'
const sha=s=>createHash('sha256').update(s).digest('hex')
const sessionId=n=>'session-'+n.toString(16).padStart(32,'0')
const requestId=n=>n.toString(16).padStart(24,'0')
const sessions=new Map(),agentMap=new Map()
const {workspace,workspaces,env}=fixtureWorkspace('owned-project','/synthetic-owned-project')
let creates=0,followups=0,replacements=0,afterCreate=null,afterFollowup=null
let current=true,allowed=true
const controller=Object.create(api.SessionController.prototype)
// Exercise original exported controller facade plus original official Session,
// message factory and validated event log. The business service/Agent driver
// is synthetic to keep this software-only; no installed app, model or tools.
controller.commands={create:async request=>{
  assert.deepEqual(request,{workspaceId:workspace.id,sessionId:request.sessionId,agentPreset:'official-workbench'})
  creates++
  const id=request.sessionId
  const header=buildSessionHeader(id,{cwd:workspace.path})
  const data=new ArraySessionData(checkSessionLog(id,header,[],undefined,'create'),{})
  const session=Session.fromData(data,{mode:'create'})
  const queue=[],nextStep=[]
  const agent={id,session,status:'idle',ctx:{},model:{current:()=>({provider:'deepseek-official',model:'deepseek-flash',reasoningEffort:'off'})},
    inbox:{nextTurn:queue,nextStep,replace(oldId,message){
      const index=queue.findIndex(m=>m.id===oldId)
      if(index<0)return false
      session.append('agent/inbox/spliced',{target:'next-turn',start:index,removedCount:1,inserted:[message]})
      queue.splice(index,1,message);replacements++;return true
    }},
    followup(message){
      session.append('agent/inbox/spliced',{target:'next-turn',start:queue.length,inserted:[message]})
      queue.push(message);followups++;this.status='running';afterFollowup?.()
    }}
  sessions.set(id,session);agentMap.set(id,agent);workspace.sessionIds.push(id)
  afterCreate?.()
  return {sessionId:id,agentPreset:request.agentPreset}
}}
controller.agents={resolveAgent:async id=>({agent:agentMap.get(id)})}
const agents={get:id=>agentMap.get(id),turnBoundaryOf:()=>({lastTurn:0,openTurnStartSeq:null})}
const persistence={stat:async id=>sessions.has(id)?{header:sessions.get(id).header}:undefined}
const presets={resolve:async id=>({id}),composedPreset:()=> 'official-workbench'}
const rows=[{options:{name:'@deepseek-ai/dsh-api-session-controller'},moduleNamespace:api,id:'session-controller',fiber:{},disabled:false},
  {options:{name:'@deepseek-ai/dsh-llm'},moduleNamespace:messages,id:'llm',fiber:{},disabled:false}]
const loader={entries:()=>rows,resolve:id=>rows.find(e=>e.id===id)}
const ctx={get:k=>({sessionController:controller,workspaceRegistry:workspaces,agentPresets:presets,sessionPersistence:persistence,
  sessions,agents,loader})[k]}
const spent=new Set()
const owner={current:s=>current&&allowed&&s.workspaceId===workspace.id,
  consume:s=>{if(spent.has(s.requestId))return false;spent.add(s.requestId);return true}}
const carrier=createOfficialDshExecutor(ctx,owner)
const make=(n,goal,changes={})=>({relation:'new',profileRef:'fixture-profile',projectRef:'fixture-project',
  taskId:'fixture-task',revision:1,authorityEpoch:1,ownerGeneration:1,
  requestId:requestId(n),goalHash:sha(goal),sessionId:sessionId(1),createdAt:null,
  workspaceId:workspace.id,workspacePath:workspace.path,agentPreset:'official-workbench',
  provider:'deepseek-official',model:'deepseek-flash',reasoningEffort:'off',configuration:'a'.repeat(64),prior:null,...changes})
const signal=new AbortController().signal
let first=make(1,'first D')
let a=await carrier.dispatch(first,'first D',signal)
assert.equal(a.status,'submitted');assert.equal(a.session_ref,sessionId(1));assert.equal(a.proof.requestId,first.requestId)
assert.equal(creates,1);assert.equal(followups,1);assert.equal(replacements,0)
assert.equal((await carrier.dispatch(first,'first D',signal)).status,'not_admitted')
const next=(n,relation,goal,previous,prevReceipt,changes={})=>make(n,goal,{relation,
  revision:previous.revision+1,createdAt:prevReceipt.proof.createdAt,
  prior:{requestId:previous.requestId,goalHash:previous.goalHash,revision:previous.revision},...changes})
let second=next(2,'continue','next D',first,a)
let b=await carrier.dispatch(second,'next D',signal)
assert.equal(b.status,'submitted');assert.equal(b.session_ref,a.session_ref)
assert.equal(creates,1);assert.equal(followups,2)
let third=next(3,'revise','corrected pending D',second,b)
let c=await carrier.dispatch(third,'corrected pending D',signal)
assert.equal(c.status,'submitted');assert.equal(c.session_ref,a.session_ref);assert.equal(replacements,1)
assert.equal(followups,2)
const agent=agentMap.get(a.session_ref),owned=agent.inbox.nextTurn.find(m=>m.id===c.proof.messageId)
assert.ok(owned);assert.equal(agent.inbox.nextTurn.some(m=>m.id===b.proof.messageId),false)
agent.session.append('agent/inbox/spliced',{target:'next-turn',start:agent.inbox.nextTurn.indexOf(owned),removedCount:1,inserted:[]})
agent.inbox.nextTurn.splice(agent.inbox.nextTurn.indexOf(owned),1)
agent.session.append('user/message',owned,{surfaceOp:'append'})
const fourth=next(4,'revise','cannot steer claimed D',third,c)
assert.equal((await carrier.dispatch(fourth,'cannot steer claimed D',signal)).status,'not_admitted')
assert.equal(followups,2);assert.equal(replacements,1)
const activeContinue=next(14,'continue','append after claimed D',third,c)
const d=await carrier.dispatch(activeContinue,'append after claimed D',signal)
assert.equal(d.status,'submitted');assert.equal(d.session_ref,a.session_ref);assert.equal(creates,1);assert.equal(followups,3)
const wrongRevision=next(5,'continue','wrong revision',third,c,{revision:third.revision})
assert.equal((await carrier.dispatch(wrongRevision,'wrong revision',signal)).status,'not_admitted')
const wrongSession=next(6,'continue','wrong session',third,c,{sessionId:sessionId(2)})
assert.equal((await carrier.dispatch(wrongSession,'wrong session',signal)).status,'not_admitted')
const badHash=next(7,'continue','wrong hash',third,c)
assert.equal((await carrier.dispatch(badHash,'tampered goal',signal)).status,'not_admitted')
const otherPreset=next(8,'continue','wrong preset',third,c,{agentPreset:'kouwen-native-text'})
assert.equal((await carrier.dispatch(otherPreset,'wrong preset',signal)).status,'not_admitted')
const blocked=next(9,'continue','blocked owner',third,c);allowed=false
assert.equal((await carrier.dispatch(blocked,'blocked owner',signal)).status,'not_admitted');allowed=true
const other=messages.createUserMessage({source:{kind:'user',rpcId:requestId(999)},content:[{type:'text',text:'independent user input'}]})
agent.followup(other)
const foreign=next(10,'continue','foreign collision',activeContinue,d)
assert.equal((await carrier.dispatch(foreign,'foreign collision',signal)).status,'not_admitted')
assert.equal(followups,4)
const withdrawn=make(11,'withdraw before enqueue',{sessionId:sessionId(11),taskId:'fixture-other'})
afterCreate=()=>{current=false}
const unk=await carrier.dispatch(withdrawn,'withdraw before enqueue',signal)
assert.equal(unk.status,'unknown');assert.equal(unk.session_ref,withdrawn.sessionId);assert.equal(unk.proof,null)
assert.equal(creates,2);assert.equal(followups,4)
current=true;afterCreate=null
assert.equal((await carrier.dispatch(withdrawn,'withdraw before enqueue',signal)).status,'not_admitted')
const crash=make(12,'ambiguous insertion',{sessionId:sessionId(12),taskId:'fixture-other2'})
afterFollowup=()=>{throw Error('synthetic post-insert failure')}
const ambiguous=await carrier.dispatch(crash,'ambiguous insertion',signal)
assert.equal(ambiguous.status,'unknown');assert.equal(ambiguous.session_ref,crash.sessionId)
assert.equal(creates,3);assert.equal(followups,5)
afterFollowup=null
assert.equal((await carrier.dispatch(crash,'ambiguous insertion',signal)).status,'not_admitted')
assert.equal(creates,3);assert.equal(followups,5)
if(rc1){
  env.resources.push({kind:'dir',path:'/unapproved'})
  const rejected=make(14,'multi-folder denied',{sessionId:sessionId(14)})
  assert.equal((await carrier.dispatch(rejected,'multi-folder denied',signal)).status,'not_admitted')
  assert.equal(creates,3);assert.equal(followups,5)
  env.resources.pop();env.updatedAt='fixture-v2'
  const changed=make(15,'resource changed at create',{sessionId:sessionId(15)})
  afterCreate=()=>{env.resources.push({kind:'dir',path:'/unapproved'});env.updatedAt='fixture-v3'}
  assert.equal((await carrier.dispatch(changed,'resource changed at create',signal)).status,'unknown')
  assert.equal(creates,4);assert.equal(followups,5)
  env.resources.pop();afterCreate=null
  assert.equal((await carrier.dispatch(changed,'resource changed at create',signal)).status,'not_admitted')
}
carrier.close();assert.equal((await carrier.dispatch(make(13,'closed',{sessionId:sessionId(13)}),'closed',signal)).status,'not_admitted')
console.log((rc1?'rc.1':'rc.4')+' official D carrier fixture: PASS (original Session+message log; synthetic create/resolve/Agent inbox; no external execution)')
