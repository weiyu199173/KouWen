// Explicit local QA worker only. It consumes the original Host's single
// admitted private turn and runs the same official SDK Team fixture.
// Ordinary pet.ts never imports this entry or this profile.
import { createInterface } from 'node:readline'
import { isAbsolute } from 'node:path'
import { writeFile } from 'node:fs/promises'
import { writeFileSync } from 'node:fs'
import { runTeamFixture, TEAM_GOAL } from './run.mjs'

const [mode, report, ...extra]=process.argv.slice(2)
if(extra.length||!['complete','failure','hold','budget','generic'].includes(mode)||!isAbsolute(report||'')||
   process.env.DEEPSEEK_API_KEY!=='offline-fixture'||process.env.XK_DSH_NATIVE_TEXT_ONLY!=='1'||
   process.env.XK_DSH_SURFACE||process.env.XK_DSH_BOUND_RELAY_PORT)
  throw Error('Invalid isolated Team bridge')

const input=createInterface({input:process.stdin,crlfDelay:Infinity}), lines=input[Symbol.asyncIterator]()
const stop=new AbortController()
let count=0
input.on('line',()=>{if(++count>1)stop.abort()})
input.once('close',()=>stop.abort())
process.stdout.on('error',()=>stop.abort())
let metadata
try{
  const first=await lines.next()
  if(!first.done&&!stop.signal.aborted){
    const turn=JSON.parse(first.value)
    if(!turn||Array.isArray(turn)||Object.keys(turn).sort().join(',')!=='goal,id,revision,taskId,turn'||
       typeof turn.id!=='string'||!/^[a-f0-9]{24}$/.test(turn.id)||
       typeof turn.taskId!=='string'||!/^[a-f0-9]{32}$/.test(turn.taskId)||
       !Number.isSafeInteger(turn.revision)||turn.revision<1||!Number.isSafeInteger(turn.turn)||turn.turn<1||
       turn.goal!==TEAM_GOAL)throw Error('Invalid isolated Team turn')
    const {id,taskId,revision}=turn
    metadata={id,taskId,revision,turn:turn.turn}
    const say=(frame)=>{
      if(!stop.signal.aborted)process.stdout.write(JSON.stringify({...metadata,...frame})+'\n')
    }
    const result=await runTeamFixture({owner:{taskId,revision,turn:turn.turn},goal:turn.goal,mode,signal:stop.signal,
      onSnapshot:team=>say({kind:'team_progress',team}),
      onHeld:()=>writeFileSync(report+'.held','both local child streams held',{mode:0o600,flag:'wx'})})
    // Only bounded fixture-run counts. A Host stop never reads private SDK
    // diagnostics or retries. Report is a disposable exclusive QA file.
    const stats={mode:result.mode,syntheticRequests:result.syntheticRequests,actualChildren:result.actualChildren,
      childStreamsClosed:result.childStreamsClosed,rootTreeWait:result.rootTreeWait,
      rootReview:result.rootReview,status:result.projection?.status??null,
      modelStreams:result.admission?.streams??null,deniedStreams:result.admission?.deniedStreams??null,
      childStarts:result.admission?.childStarts??null}
    await writeFile(report,JSON.stringify(stats),{mode:0o600,flag:'wx'})
    if(result.answer&&result.projection?.status==='fixture-complete')say({kind:'suggestion',text:result.answer})
    else say({kind:'team_failure'})
  }
}catch{
  if(metadata&&!stop.signal.aborted)process.stdout.write(JSON.stringify({...metadata,kind:'team_failure'})+'\n')
  process.exitCode=stop.signal.aborted?0:1
}finally{
  input.close()
  process.stdin.unref()
}
