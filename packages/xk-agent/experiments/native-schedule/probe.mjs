// A trusted QA operator, not a scheduling tool or a model. All management,
// timing, persistence, dispatch, and CAS use the locked official service.
import assert from 'node:assert/strict'
import {readFile,writeFile,rename} from 'node:fs/promises'
import {resolveEveryOccurrence} from '@deepseek-ai/dsh-schedule'
const nap=ms=>new Promise(r=>setTimeout(r,ms))
export const inject=['schedule','agents']
export function apply(ctx,config){
  assert.equal(process.env.DEEPSEEK_API_KEY,'offline-fixture')
  const {rootId,stage,seedFile,reportFile,goFile}=config
  assert.match(rootId,/^session-[a-f0-9]{32}$/)
  assert.ok(['seed','restart','verify'].includes(stage))
  const target={kind:'session',sessionId:rootId}
  const until=async(fn,ms=7500)=>{
    const end=performance.now()+ms
    while(performance.now()<end){const v=await fn();if(v)return v;await nap(25)}
    throw Error('Schedule QA deadline')
  }
  const dispose=ctx.on('schedule/resolve-agent',async(id)=>{
    assert.equal(id,rootId,'unexpected session activation')
    return await until(()=>ctx.agents.get(id))
  },{global:true})
  const write=async(file,data)=>{await writeFile(file+'.temp',JSON.stringify(data),{mode:0o600});await rename(file+'.temp',file)}
  const fileExists=async file=>{try{await readFile(file);return true}catch(e){if(e.code==='ENOENT')return false;throw e}}
  const exercise=async()=>{
    await until(()=>fileExists(goFile))
    assert.ok(ctx.agents.get(rootId),'only explicitly restored synthetic session may be used')
    const service=ctx.schedule
    if(stage==='seed'){
      const create=(name,seconds)=>service.create({title:name,prompt:'QA_ONLY_'+name,timing:{kind:'every',every_seconds:seconds},target},rootId)
      const recurring=await create('RECURRING',60)
      const paused=await create('PAUSED',60)
      const deleted=await create('DELETED',60)
      const p=await service.edit({id:paused.id,action:'update',patch:{active:false},expectedUpdatedAt:paused.updatedAt},rootId)
      assert.equal(p.status,'paused','seed pause '+JSON.stringify({code:p.code}));assert.notEqual(p.updatedAt,paused.updatedAt)
      const stale=await service.edit({id:paused.id,action:'update',patch:{active:true},expectedUpdatedAt:paused.updatedAt},rootId)
      assert.equal(stale.code,'schedule_conflict')
      const staleDelete=await service.edit({id:paused.id,action:'delete',expectedUpdatedAt:paused.updatedAt},rootId)
      assert.equal(staleDelete.code,'schedule_conflict')
      assert.equal((await service.edit({id:deleted.id,action:'delete',expectedUpdatedAt:deleted.updatedAt},rootId)).deleted,true)
      assert.equal((await service.view({id:deleted.id})).code,'schedule_not_found')
      assert.equal((await service.history({id:recurring.id,limit:10})).records.length,0)
      const list=await service.list()
      assert.equal(list.total,2)
      const seed={recurring:recurring.id,paused:paused.id,deleted:deleted.id,firstAt:recurring.scheduledAt,pausedRevision:p.updatedAt}
      await write(seedFile,seed)
      return {stage,records:list.total,staleUpdate:true,staleDelete:true,pause:true,deleted:true,receipts:0}
    }
    const seed=JSON.parse(await readFile(seedFile,'utf8'))
    assert.equal((await service.list()).total,2)
    const paused=await service.view({id:seed.paused})
    assert.equal(paused.status,'paused');assert.equal(paused.updatedAt,seed.pausedRevision)
    assert.equal((await service.view({id:seed.deleted})).code,'schedule_not_found')
    assert.equal((await service.history({id:seed.paused,limit:10})).records.length,0)
    const read=async()=>{const h=await service.history({id:seed.recurring,limit:10});return h.records.length?h:undefined}
    const h=await until(read)
    assert.equal(h.records.length,1,'only one durable receipt for missed occurrences')
    const receipt=h.records[0]
    const latest=resolveEveryOccurrence({scheduledAt:seed.firstAt,everySeconds:60},Date.now())
    assert.equal(Date.parse(latest.occurrenceAt)-Date.parse(seed.firstAt),120000)
    assert.equal(receipt.scheduledAt,latest.occurrenceAt)
    assert.equal(receipt.targetSessionId,rootId)
    const entry=await service.view({id:seed.recurring})
    assert.equal(entry.scheduledAt,latest.nextScheduledAt)
    assert.equal(entry.lastDelivery.messageId,receipt.messageId)
    if(stage==='restart'){
      await write(seedFile,{...seed,messageId:receipt.messageId})
    }else{
      assert.equal(receipt.messageId,seed.messageId)
      // Explicitly revoke further deliveries with the currently read CAS.
      const stopped=await service.edit({id:entry.id,action:'update',patch:{active:false},expectedUpdatedAt:entry.updatedAt},rootId)
      assert.equal(stopped.status,'paused','verify pause '+JSON.stringify({code:stopped.code}))
      assert.equal((await service.history({id:entry.id,limit:10})).records.length,1)
    }
    return {stage,records:2,receipts:1,missedOccurrences:3,latestOnly:true,pausedReceipts:0,deleted:true,sameTarget:true,activeAtReceipt:entry.executionActive===true,restartedNoReplay:stage==='verify'}
  }
  // Never block startup on a pending activation; bounded external driver
  // starts the exact root through SDK session/resume then sets the go file.
  const work=exercise().then(result=>write(reportFile,{ok:true,...result}),error=>write(reportFile,{ok:false,message:stage+': '+String(error?.message??'fixture failure')}))
  return async()=>{dispose();await work}
}
