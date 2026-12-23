// Explicit real Team worker. Only the locally confirmed original Host
// selects this entry. No fixture port, fake key, file, image, or second turn.
import { createInterface } from 'node:readline'
import { mkdtemp,rm,statfs } from 'node:fs/promises'
import { join } from 'node:path'
import { prepareTeamSession,runTeamRoot } from './team-session.mjs'
const apiKey=process.env.DEEPSEEK_API_KEY
if(process.argv.length!==2||process.env.XK_DSH_NATIVE_TEXT_ONLY!=='1'||
   process.env.XK_DSH_TEAM_CLOUD_APPROVED!=='1'||!apiKey?.trim()||apiKey.trim()==='offline-fixture'||
   process.env.XK_FIXTURE_PORT||process.env.XK_DSH_SURFACE||process.env.XK_DSH_BOUND_RELAY_PORT)
  throw Error('Explicit Team consent required')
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
    if(!t||Object.keys(t).sort().join(',')!=='goal,id,revision,taskId,turn'||
      !/^[a-f0-9]{24}$/.test(t.id)||!/^([a-f0-9]{32})$/.test(t.taskId)||!Number.isSafeInteger(t.revision)||t.revision<1||
      !Number.isSafeInteger(t.turn)||t.turn<1||typeof t.goal!=='string'||!t.goal.trim()||t.goal.length>2000)throw Error('Invalid Team turn')
    metadata={id:t.id,taskId:t.taskId,revision:t.revision,turn:t.turn}
    // The locked SDK can retain diagnostic/provider errors in its temporary
    // state. Refuse outside the Linux private temporary-memory filesystem.
    // tmpfs can swap; do not promise absolute erasure after an abnormal kill.
    if((await statfs('/dev/shm')).type!==0x01021994)throw Error('Private temporary memory unavailable')
    home=await mkdtemp(join('/dev/shm','kouwen-team-private-'))
    const owner={taskId:t.taskId,revision:t.revision,turn:t.turn}
    const session=await prepareTeamSession({home,owner,source:'deepseek_team',apiKey,consent:'exact-local-goal-and-cost'})
    const say=frame=>{if(!stop.signal.aborted)process.stdout.write(JSON.stringify({...metadata,...frame})+'\n')}
    const result=await runTeamRoot(session,{goal:t.goal,signal:stop.signal,onSnapshot:team=>say({kind:'team_progress',team})})
    if(result.answer&&result.projection.status==='team-complete'&&!result.answer.includes(apiKey.trim()))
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
