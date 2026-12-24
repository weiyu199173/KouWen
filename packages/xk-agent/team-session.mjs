/** Shared official Team harness initialization + receipt-bound observation.
 * The only transport override is a trusted local fixture explicitly using
 * the reserved fake key; real source must use the locked official default.
 * No parallel Agent runtime. No new scope/media/input capability.
 */
import { DeepSeekHarness } from '@deepseek-ai/dsh-sdk-client'
import { randomUUID } from 'node:crypto'
import { writeFile,readFile } from 'node:fs/promises'
import { join } from 'node:path'
import { fileURLToPath,pathToFileURL } from 'node:url'
import { createTreeProjection } from './team-projection.mjs'
const here=fileURLToPath(new URL('.',import.meta.url))
const pause=ms=>new Promise(r=>setTimeout(r,ms))
const exactOwner=o=>o&&/^[a-f0-9]{32}$/.test(o.taskId)&&Number.isSafeInteger(o.revision)&&o.revision>0&&Number.isSafeInteger(o.turn)&&o.turn>0
const budgetCounts=({grantId,...counts})=>counts
export async function prepareTeamSession({home,owner,source,apiKey,fixturePort,consent,streamBudget=20}){
  const voiceFixture=source==='dsh_voice_team_fixture'
  const fixture=source==='dsh_local_fixture'||voiceFixture
  if(!exactOwner(owner)||!Number.isSafeInteger(streamBudget)||streamBudget<1||streamBudget>(voiceFixture?10:20)||
    !(fixture&&apiKey==='offline-fixture'&&Number.isSafeInteger(fixturePort)&&fixturePort>0&&fixturePort<65536&&consent==='fictional'||
      source==='deepseek_team'&&typeof apiKey==='string'&&apiKey.trim()&&apiKey.trim()!=='offline-fixture'&&
      fixturePort===undefined&&consent==='exact-local-goal-and-cost'))throw Error('Invalid authorized Team source')
  const grant={source,receiver:fixture?'loopback':'https://api.deepseek.com/anthropic',consent,grantId:randomUUID(),
    owner:{taskId:owner.taskId,revision:owner.revision,turn:owner.turn},rootSessionId:'session-'+randomUUID().replaceAll('-',''),
    maxStreams:streamBudget,maxSessions:voiceFixture?2:3,maxSpawnAttempts:voiceFixture?1:fixture?3:2,maxTaskCreates:voiceFixture?1:2,
    maxToolCalls:voiceFixture?32:64,durationMs:30000,maxBytesPerStream:262144}
  const evidenceFile=join(home,'admission.json'),admissionPatch=join(home,'team-admission.patch.yml')
  await writeFile(admissionPatch,JSON.stringify([{insert:[{id:'kouwen-team-admission',
    name:pathToFileURL(join(here,'team-admission.mjs')).href,config:{grant,evidenceFile}}]}]),{mode:0o600})
  const readAdmission=async()=>{const e=JSON.parse(await readFile(evidenceFile,'utf8'));if(e.grantId!==grant.grantId)throw Error('Wrong Team grant');return e}
  const env={HOME:home,USERPROFILE:home,TMPDIR:home,TEMP:home,TMP:home,PATH:process.env.PATH,
    DEEPSEEK_API_KEY:apiKey,DSH_SYSTEM_PROMPT:voiceFixture?'仅本机合成语音委托回环。你可直接文字回答、规划或确需协作时选择一个内部子智能体及一个账本任务，无需强行协作。禁止系统操作、外部读取、文件图像。':fixture?'仅合成测试，本机内部任务管理，禁止系统操作。':
    '你是虚空叩问主智能体。本次只有文字团队协作，最多两个直接子智能体、两个账本任务，只能用获准内部团队工具。不能操作电脑、读取文件或发送图像。必须基于真实子运行与账本汇总；未完成请如实说明。'}
  if(fixture)Object.assign(env,{DEEPSEEK_BASE_URL:'http://127.0.0.1:'+fixturePort,XK_TEAM_TEST_PORT:String(fixturePort),
    NODE_OPTIONS:'--import='+pathToFileURL(join(here,'experiments/native-team/loopback-guard.mjs')).href})
  const harness=new DeepSeekHarness({profile:'sdk-minimal',
    patches:[join(here,'desktop.patch.yml'),join(here,'team-capability.patch.yml'),admissionPatch],
    cwd:home,processCwd:home,dshHome:home,env,model:'deepseek-flash',reasoningEffort:'off',maxTokens:512,
    approvalRequests:true,requestTimeoutMs:12000})
  const root=harness.session(grant.rootSessionId)
  const projection=createTreeProjection({rootSessionId:root.id,owner,source})
  let closing,started=false
  const close=()=>closing??=harness.close()
  const start=async()=>{
    if(started||closing)throw Error('Team session already consumed')
    started=true;harness.client.start();harness.client.onRequest(async()=>({outcome:'rejected'}))
    await harness.start()
    const ready=await readAdmission()
    if(ready.streams!==0||ready.toolCalls!==0||ready.closed!==false)throw Error('Team admission unavailable')
  }
  return {harness,root,projection,start,close,admissionEvidence:readAdmission,source,owner}
}

export async function runTeamRoot(session,{goal,signal,onSnapshot=()=>{},onEvent=()=>{}}){
  if(typeof goal!=='string'||!goal.trim()||goal.length>2000||!signal||signal.aborted)throw Error('Invalid Team goal')
  const {harness,root,projection,source,owner}=session
  let subscription,listener,rootText='',textSeq=-1,terminalSeq=-1,observerFailed=false,treeWait=false
  const cancel=()=>{projection.withdraw(owner);void session.close().catch(()=>{})}
  signal.addEventListener('abort',cancel,{once:true})
  try{
    await session.start();signal.throwIfAborted()
    subscription=harness.client.subscribeSessionTree(root.id)
    const receipt=await harness.client.prompt(root.id,[{type:'text',text:'用户目标\n'+goal}])
    if(!projection.bindReceipt(receipt))throw Error('Team inbox identity unavailable')
    listener=(async()=>{
      try{while(!signal.aborted){
        const event=await subscription.next()
        if(signal.aborted)break
        try{onEvent(event)}catch{observerFailed=true}
        if(!projection.accept(event))continue
        // Only capture public root assistant text, never stream, reasoning,
        // raw tool results, or error bodies. Root evidence must settle after
        // all actual child work, as checked by the shared tree producer.
        const e=event.params?.event
        if(event.method==='session.event'&&event.params.sessionId===root.id){
          if(e?.type==='assistant/message'&&e.data?.interrupted!==true){
            rootText=(e.data?.message?.content??[]).filter(b=>b?.type==='text'&&typeof b.text==='string').map(b=>b.text).join('\n').trim()
            textSeq=e.seq
          }
          if(e?.type==='turn/end')terminalSeq=e.data?.reason?.kind==='completed'?e.seq:-1
        }
        try{onSnapshot(projection.snapshot())}catch{observerFailed=true}
      }}catch{/* closing or lost observer: final proof below must fail closed */}
    })()
    await harness.client.request('session/wait',{sessionId:root.id},28000)
    treeWait=true
    // A wait return is not the last observed durable frame. Briefly drain
    // actual events; never synthesize proof based on time or idle alone.
    const deadline=performance.now()+800
    const observedReady=()=>{
      const state=projection.snapshot()
      return state.root.state==='reviewing'||(source==='dsh_voice_team_fixture'&&
        state.root.state==='working'&&state.children.length===0&&state.teamTasks.length===0)
    }
    while(!signal.aborted&&performance.now()<deadline&&!(rootText&&terminalSeq>textSeq&&observedReady()))
      await pause(10)
    signal.throwIfAborted()
    const budget=await session.admissionEvidence()
    const observed=projection.snapshot()
    const matchingVoiceCounts=source!=='dsh_voice_team_fixture'||(budget.deniedTools===0&&
      budget.childStarts===observed.children.length&&budget.childSettled===observed.children.length&&
      budget.spawnAttempts===observed.children.length&&budget.taskCreates===observed.teamTasks.length)
    let answer=null
    if(!observerFailed&&matchingVoiceCounts&&budget.deniedStreams===0&&budget.closed===false&&rootText&&rootText.length<=16000&&terminalSeq>textSeq&&
      !rootText.includes(process.env.DEEPSEEK_API_KEY?.trim()||'\u0000')&&
      projection.finish({owner,rootSessionId:root.id,treeWait:true,rootReply:true}))answer=rootText
    else projection.fail({owner,rootSessionId:root.id,treeWait:true})
    const state=projection.snapshot()
    onSnapshot(state)
    return {answer,projection:state,rootTreeWait:treeWait,admission:budgetCounts(budget)}
  }finally{
    signal.removeEventListener('abort',cancel)
    try{await session.close()}finally{subscription?.close();await listener}
  }
}
