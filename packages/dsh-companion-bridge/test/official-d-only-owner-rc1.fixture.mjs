// Signed D-only native bridge + exact stable RC1 public SDK modules.
// Synthetic original service/Agent driver and Unix sockets only; no app,
// user profile, credential read, microphone, graphics, provider or tools.
import assert from 'node:assert/strict'
import {rc1,fixtureModule,fixtureWorkspace} from './official-fixture-runtime.mjs'
import {pair,sha} from './d-only-peer-fixture.mjs'
import {reviewedDDescriptorSha256} from '../native-owner-bridge.mjs'
import {DSH_MESSAGES_ENDPOINT} from '../official-dsh-receiver.mjs'
assert.equal(rc1,true,'requires exact hash-locked RC1 actual modules')
const api=await fixtureModule('dsh-api-session-controller')
const messages=await fixtureModule('dsh-llm')
const {Session}=await fixtureModule('dsh-session-store')
const {ArraySessionData}=await fixtureModule('dsh-session-data')
const {checkSessionLog,buildSessionHeader}=await fixtureModule('dsh-session')
await fixtureModule('dsh-agent')
const plugin=await fixtureModule('dsh-llm-deepseek-api-key')
const {AgentDefaultModelConfig}=await fixtureModule('dsh-agent-default-model')
const requestId=n=>n.toString(16).padStart(32,'0')
const sessionId=n=>'session-'+requestId(n)
const sessions=new Map(),agentMap=new Map()
const {workspace,workspaces,env}=fixtureWorkspace('owned-workspace','/synthetic-owned')
let creates=0,followups=0,replacements=0,removes=0,cancels=0,afterCreate=null,model='deepseek-flash'
const controller=Object.create(api.SessionController.prototype)
controller.commands={create:async request=>{
  assert.equal(request.workspaceId,workspace.id)
  assert.equal(request.agentPreset,'official-workbench')
  creates++
  const id=request.sessionId,header=buildSessionHeader(id,{cwd:workspace.path})
  const session=Session.fromData(new ArraySessionData(checkSessionLog(id,header,[],undefined,'create'),{}),{mode:'create'})
  const queue=[],nextStep=[]
  const agent={id,session,status:'idle',ctx:{},model:{current:()=>({provider:'deepseek-official',model,reasoningEffort:'off'})},
    inbox:{nextTurn:queue,nextStep,
      replace(oldId,message){
        const i=queue.findIndex(m=>m.id===oldId);if(i<0)return false
        session.append('agent/inbox/spliced',{target:'next-turn',start:i,removedCount:1,inserted:[message],outcome:'canceled'})
        queue.splice(i,1,message);replacements++;return true
      },remove(oldId){
        const i=queue.findIndex(m=>m.id===oldId);if(i<0)return false
        session.append('agent/inbox/spliced',{target:'next-turn',start:i,removedCount:1,inserted:[],outcome:'canceled'})
        queue.splice(i,1);removes++;return true
      }},
    followup(message){
      assert.equal(message.content.length,1);assert.equal(message.content[0].type,'text')
      session.append('agent/inbox/spliced',{target:'next-turn',start:queue.length,inserted:[message]})
      queue.push(message);followups++;this.status='running'
    },cancel(){cancels++;assert.fail('never broad Session cancel')}}
  sessions.set(id,session);agentMap.set(id,agent);workspace.sessionIds.push(id)
  afterCreate?.()
  return {sessionId:id,agentPreset:request.agentPreset}
}}
controller.agents={resolveAgent:async id=>({agent:agentMap.get(id)})}
const agents={get:id=>agentMap.get(id),turnBoundaryOf:()=>({lastTurn:0,openTurnStartSeq:null})}
const persistence={stat:async id=>sessions.has(id)?{header:sessions.get(id).header}:undefined}
const presets={resolve:async id=>({id}),composedPreset:()=> 'official-workbench'}
// Synthetic nonsecret official provider metadata. Never resolve an actual
// key or touch a DSH Home; actual openOfficialDshReceiver verifies modules.
const config={baseURL:'https://api.deepseek.com/anthropic',thinking:'disabled',reasoningEffort:'off'}
for(const k of ['apiKey','apiKeyEnv','reference','key'])Object.defineProperty(config,k,{get(){assert.fail('credential read')}})
const fiber={state:2,effectiveConfig:config,ctx:{get:()=>null}};fiber.ctx.fiber=fiber
const providerRow={options:{id:'llm-deepseek-api-key',name:'@deepseek-ai/dsh-llm-deepseek-api-key'},
  id:'provider',disabled:false,moduleNamespace:plugin,fiber}
const llm={listProviders:()=>[{id:'deepseek-official'}],listConfigurableProviders:()=>[{provider:'deepseek-official',settingsNs:'llm-deepseek-api-key'}]}
const selection=Object.create(AgentDefaultModelConfig.prototype)
selection.config={provider:{get:()=> 'deepseek-official'},model:{get:()=>model},reasoningEffort:{get:()=> 'off'}}
const auth={routeKind:()=> 'api-key',candidates:r=>{
  assert.equal(r.destination.url,DSH_MESSAGES_ENDPOINT)
  const c={kind:'api-key',endpoint:DSH_MESSAGES_ENDPOINT,configured:async()=>true}
  for(const k of ['resolve','reference','headers'])Object.defineProperty(c,k,{get(){assert.fail('raw credential resolution')}})
  return [c]
}}
const rows=[{options:{name:'@deepseek-ai/dsh-api-session-controller'},moduleNamespace:api,id:'controller',fiber:{},disabled:false},
  {options:{name:'@deepseek-ai/dsh-llm'},moduleNamespace:messages,id:'messages',fiber:{},disabled:false},providerRow]
const loader={entries:()=>rows,resolve:id=>rows.find(e=>e.id===id)}
const services=k=>{
  const result=({sessionController:controller,workspaceRegistry:workspaces,agentPresets:presets,sessionPersistence:persistence,
    sessions,agents,loader,llm,agentDefaultModel:selection,deepseekAuth:auth})[k]
  if(!result)assert.fail('unexpected public service '+k)
  return result
}
const selected={workspaceId:workspace.id,workspacePath:workspace.path,agentPreset:'official-workbench',
  provider:'deepseek-official',model:'deepseek-flash',reasoningEffort:'off'}
const originalFetch=globalThis.fetch;globalThis.fetch=()=>assert.fail('no live fetch')
let setup=null,exec=null
try{
  setup=await pair(services)
  const stat=await setup.exchange('status',{})
  assert.equal(stat.data.first,null);assert.equal(stat.data.dService,true)
  const described=await setup.exchange('describe-d',selected)
  const reviewed=described.data.descriptor
  assert.ok(reviewed);assert.equal(reviewed.endpoint,DSH_MESSAGES_ENDPOINT)
  assert.equal(reviewed.configuration,stat.data.dReceiver.configuration)
  assert.equal(creates,0);assert.equal(followups,0)
  const scopeSha256=reviewedDDescriptorSha256(reviewed)
  assert.ok(scopeSha256)
  await setup.close();setup=null
  exec=await pair(services,{scopeSha256})
  assert.deepEqual((await exec.exchange('describe-d',selected)).data.descriptor,reviewed)
  assert.equal((await exec.exchange('describe-d',{...selected,agentPreset:'other-workbench'})).data.descriptor,null)
  assert.equal((await exec.exchange('describe-d',{...selected,workspacePath:'/other'})).data.descriptor,null)
  const make=(n,goal,changes={})=>({relation:'new',profileRef:'fixture-profile',projectRef:'fixture-project',
    taskId:'fixture-task',revision:1,authorityEpoch:1,ownerGeneration:1,
    requestId:requestId(n),goalHash:sha(goal),sessionId:sessionId(1),createdAt:null,
    ...selected,configuration:reviewed.configuration,prior:null,...changes})
  const dispatch=async(s,goal)=>(await exec.exchange('d',{scope:s,goal,configuration:s.configuration},{requestId:s.requestId})).data
  const observeScope=(s,r)=>({
    profileRef:s.profileRef,projectRef:s.projectRef,taskId:s.taskId,revision:s.revision,authorityEpoch:s.authorityEpoch,
    ownerGeneration:s.ownerGeneration,requestId:s.requestId,goalHash:s.goalHash,sessionId:s.sessionId,
    createdAt:r.proof.createdAt,messageId:r.proof.messageId,insertionSeq:r.proof.insertionSeq,
    ...selected,endpoint:reviewed.endpoint,configuration:reviewed.configuration})
  const observe=async s=>(await exec.exchange('d-status',{scope:s})).data
  const stop=async(s,n)=>(await exec.exchange('d-stop',{scope:s,stopId:requestId(n)},{requestId:requestId(n)})).data
  const next=(n,relation,goal,pre,receipt,changes={})=>make(n,goal,{relation,
    revision:pre.revision+1,createdAt:receipt.proof.createdAt,
    prior:{requestId:pre.requestId,goalHash:pre.goalHash,revision:pre.revision},...changes})
  const first=make(1,'first goal'),a=await dispatch(first,'first goal')
  assert.equal(a.status,'submitted');assert.equal(a.session_ref,first.sessionId)
  assert.equal(creates,1);assert.equal(followups,1)
  assert.equal((await dispatch(first,'first goal')).status,'not_admitted') // new wire nonce, same durable request
  const other=make(2,'second independent goal',{taskId:'other-task',sessionId:sessionId(2)})
  const b=await dispatch(other,'second independent goal')
  assert.equal(b.status,'submitted');assert.equal(creates,2)
  const second=next(3,'continue','continue first',first,a),c=await dispatch(second,'continue first')
  assert.equal(c.status,'submitted');assert.equal(c.session_ref,a.session_ref)
  const revised=next(4,'revise','revise first',second,c),r=await dispatch(revised,'revise first')
  assert.equal(r.status,'submitted');assert.equal(r.session_ref,a.session_ref)
  assert.equal(creates,2);assert.equal(followups,3);assert.equal(replacements,1)
  const aObs=observeScope(first,a),bObs=observeScope(other,b),rObs=observeScope(revised,r)
  assert.equal((await observe(aObs)).status,'queued')
  assert.equal((await observe(bObs)).status,'queued')
  assert.equal((await observe(rObs)).status,'queued')
  const stopped=await stop(rObs,100)
  assert.equal(stopped.status,'stopped');assert.equal(stopped.proof.stage,'pending-remove')
  assert.equal(removes,1);assert.equal(cancels,0)
  assert.equal((await observe(aObs)).status,'queued')
  assert.equal((await observe(bObs)).status,'queued')
  // One actual original Session turn completes; only public output text.
  const agent=agentMap.get(other.sessionId),session=agent.session
  const message=agent.inbox.nextTurn.find(m=>m.id===b.proof.messageId)
  assert.ok(message)
  session.append('turn/start',{turn:1})
  const i=agent.inbox.nextTurn.indexOf(message)
  session.append('agent/inbox/spliced',{target:'next-turn',start:i,removedCount:1,inserted:[]})
  agent.inbox.nextTurn.splice(i,1)
  session.append('step/start',{turn:1,step:1})
  session.append('user/message',message,{surfaceOp:'append'})
  assert.equal((await observe(bObs)).status,'running')
  assert.equal((await stop(bObs,101)).status,'unknown');assert.equal(cancels,0)
  const answer=messages.createAssistantMessage({content:[{type:'reasoning',text:'private no display'},{type:'text',text:'verified goal answer'}],
    source:{provider:'deepseek-official',model:'deepseek-flash'}})
  session.append('assistant/message',{turn:1,step:1,message:answer,stream:[]},{surfaceOp:'append'})
  session.append('step/end',{turn:1,step:1})
  session.append('turn/end',{turn:1,reason:{kind:'completed'}});agent.status='idle'
  const complete=await observe(bObs)
  assert.equal(complete.status,'completed');assert.equal(complete.answer,'verified goal answer')
  assert.equal(JSON.stringify(complete).includes('private no display'),false)
  // A different valid official preset, receiver or workspace is never the
  // same reviewed binding. More than one directory is an expanded range.
  const novel=make(5,'wrong preset',{taskId:'novel',sessionId:sessionId(5),agentPreset:'other-workbench'})
  assert.equal((await dispatch(novel,'wrong preset')).status,'not_admitted')
  model='deepseek-v4-pro'
  const changed=make(6,'changed receiver',{taskId:'novel',sessionId:sessionId(6),model})
  assert.equal((await dispatch(changed,'changed receiver')).status,'not_admitted')
  model='deepseek-flash'
  env.resources.push({kind:'dir',path:'/unapproved'})
  const expanded=make(7,'expanded workspace',{taskId:'novel',sessionId:sessionId(7)})
  assert.equal((await dispatch(expanded,'expanded workspace')).status,'not_admitted')
  assert.equal((await observe(aObs)).status,'unavailable')
  env.resources.pop()
  assert.equal(creates,2);assert.equal(followups,3)
  const tampered=make(8,'goal hash',{taskId:'novel',sessionId:sessionId(8)})
  assert.equal((await dispatch(tampered,'changed goal text')).status,'not_admitted')
  // Mutation during original create is uncertainty, no new goal enqueue.
  afterCreate=()=>{env.resources.push({kind:'dir',path:'/unapproved-during-create'})}
  const uncertain=make(9,'uncertain workspace',{taskId:'novel',sessionId:sessionId(9)})
  const unknown=await dispatch(uncertain,'uncertain workspace')
  assert.equal(unknown.status,'unknown');assert.equal(unknown.proof,null)
  env.resources.pop();afterCreate=null
  assert.equal((await dispatch(uncertain,'uncertain workspace')).status,'not_admitted')
  assert.equal(creates,3);assert.equal(followups,3);assert.equal(cancels,0)
  assert.ok(exec.calls.every(k=>!k.toLowerCase().includes('speech')&&!k.toLowerCase().includes('transcri')))
  console.log('D-only signed RC1 bridge: metadata setup, two independent Sessions, exact continue/revise, observe, pending Stop, active Stop unknown, scope mutation/duplicate negative PASS')
}finally{
  if(setup!==null)await setup.close()
  if(exec!==null)await exec.close()
  globalThis.fetch=originalFetch
}
