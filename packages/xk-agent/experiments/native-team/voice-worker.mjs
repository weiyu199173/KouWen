// Explicit fake-only private natural voice Team worker. Uses the original
// official Team SDK session; no real credential, arbitrary URL, user CLI,
// fixed topic, or second runtime.
import { createInterface } from 'node:readline'
import { mkdtemp,rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { prepareTeamSession,runTeamRoot } from '../../team-session.mjs'

const c=JSON.parse(process.env.XK_DSH_VOICE_TEAM_FIXTURE||'null')
if(process.argv.length!==2||!c||Object.keys(c).sort().join(',')!=='fixturePort,streamBudget'||
   !Number.isInteger(c.fixturePort)||c.fixturePort<=0||c.fixturePort>=65536||c.streamBudget!==10||
   process.env.DEEPSEEK_API_KEY!=='offline-fixture'||process.env.XK_DSH_NATIVE_TEXT_ONLY!=='1'||
   process.env.XK_FIXTURE_PORT||process.env.XK_DSH_TEAM_CLOUD_APPROVED||process.env.XK_DSH_SURFACE||
   process.env.XK_DSH_BOUND_RELAY_PORT||process.env.XK_DSH_PUBLIC_SEARCH)
  throw Error('explicit owned natural Team fixture only')
const input=createInterface({input:process.stdin,crlfDelay:Infinity}),lines=input[Symbol.asyncIterator]()
const stop=new AbortController()
let count=0,metadata,home
input.on('line',()=>{if(++count>1)stop.abort()})
input.once('close',()=>stop.abort())
process.stdout.on('error',()=>stop.abort())
try{
  const first=await lines.next()
  if(!first.done&&!stop.signal.aborted){
    const t=JSON.parse(first.value)
    if(!t||Array.isArray(t)||Object.keys(t).sort().join(',')!=='goal,id,revision,taskId,turn'||
      typeof t.id!=='string'||!/^[a-f0-9]{24}$/.test(t.id)||
      typeof t.taskId!=='string'||!/^[a-f0-9]{32}$/.test(t.taskId)||
      !Number.isSafeInteger(t.revision)||t.revision<1||t.revision>2||!Number.isSafeInteger(t.turn)||t.turn<1||
      typeof t.goal!=='string'||!t.goal.trim()||t.goal.length>2000)throw Error('invalid natural Team turn')
    metadata={id:t.id,taskId:t.taskId,revision:t.revision,turn:t.turn}
    home=await mkdtemp(join(tmpdir(),'kw-voice-team-fixture-'))
    const owner={taskId:t.taskId,revision:t.revision,turn:t.turn}
    const session=await prepareTeamSession({home,owner,source:'dsh_voice_team_fixture',
      apiKey:'offline-fixture',fixturePort:c.fixturePort,consent:'fictional',streamBudget:c.streamBudget})
    const say=frame=>{if(!stop.signal.aborted)process.stdout.write(JSON.stringify({...metadata,...frame})+'\n')}
    const result=await runTeamRoot(session,{goal:t.goal,signal:stop.signal,onSnapshot:team=>say({kind:'team_progress',team})})
    // The original gateway waits for a valid terminal AND suggestion. The
    // SDK's team closure and private local cleanup must settle first.
    await rm(home,{recursive:true,force:true,maxRetries:3});home=undefined
    if(result.projection?.source==='dsh_voice_team_fixture'&&result.projection.status==='fixture-complete'&&
      typeof result.answer==='string'&&result.answer.trim()&&!result.answer.includes('offline-fixture'))
      say({kind:'suggestion',text:result.answer})
    else say({kind:'team_failure'})
  }
}catch{
  if(metadata&&!stop.signal.aborted)process.stdout.write(JSON.stringify({...metadata,kind:'team_failure'})+'\n')
  process.exitCode=stop.signal.aborted?0:1
}finally{
  input.close();process.stdin.unref()
  if(home)await rm(home,{recursive:true,force:true,maxRetries:3})
}
