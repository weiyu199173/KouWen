// MIT. Explicit isolated official Desktop two-final experiment. Only the
// index.mjs owned numeric-loopback fixture mode may invoke this entry. No
// real account, old P7 or normal Desktop launch can select it.
import {lstatSync,realpathSync,readdirSync} from 'node:fs'
import {join} from 'node:path'
import {createConnection} from 'node:net'
import {randomUUID,createHmac} from 'node:crypto'
import {once} from 'node:events'
import {exact,leaseFor,PROVIDER,MODEL,PRESET} from './contract.mjs'
import {installWireFence} from './wire-fence.mjs'
import {loadOfficialSpeechServices,transcribeOwnedSpeechFixture} from './speech-provider.mjs'
import {publishSpeechProviderStatus} from './speech-contract.mjs'
import {readRevisionRecord,runRevisionSpeechChannel} from './revision-speech-bridge.mjs'
import {revisionSpeechOffer,revisionTaskOffer,revisionOnsetOffer} from './revision-speech-contract.mjs'
import {revisionOfficialSession} from './revision-official-session.mjs'
const fail=()=>{throw Error('KOUWEN_REVISION_EXPERIMENT_DENIED')}
const wait=ms=>new Promise(r=>setTimeout(r,ms))
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b)
const privateDir=p=>{try{const s=lstatSync(p);return realpathSync(p)===p&&s.isDirectory()&&!s.isSymbolicLink()&&s.uid===process.getuid()&&(s.mode&0o777)===0o700}catch{return false}}
const ownedSocket=p=>{try{const s=lstatSync(p);return s.isSocket()&&s.uid===process.getuid()&&(s.mode&0o777)===0o600}catch{return false}}
export const revisionReadyProof=(secret,batch,g)=>createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(
  ['kouwen-revision-control-ready-v1',batch,g.taskId,g.revision,g.requestId,g.nonce])).digest('hex')

// Bounded private channel receives only a first exact record, one onset,
// one second exact record. It never treats a partial line as authority.
export function revisionChannel(socket,controller){
  let buf=Buffer.alloc(0),queue=[],taken=0
  const abort=()=>controller.abort()
  socket.on('error',abort);socket.on('close',abort)
  socket.on('data',chunk=>{
    if(controller.signal.aborted)return
    if(buf.length+chunk.length>49152){abort();return}
    buf=Buffer.concat([buf,chunk]);let i
    while((i=buf.indexOf(10))>=0){
      try{
        if(!i||i>24576||taken+queue.length>=3)fail()
        const line=buf.subarray(0,i).toString('utf8');buf=buf.subarray(i+1)
        const record=JSON.parse(line);if(JSON.stringify(record)!==line)fail()
        queue.push(record)
      }catch{abort();return}
    }
  })
  return {send(record){
    if(controller.signal.aborted||socket.destroyed)return false
    const b=Buffer.from(JSON.stringify(record)+'\n')
    return b.length<=24576&&socket.write(b)===true
  },async read(){
    while(!controller.signal.aborted){
      if(queue.length){taken++;return queue.shift()}
      await wait(15)
    }
    fail()
  }}
}

export function applyRevisionFixture(ctx,{root,workspace,secret,fixtureOrigin,route}){
  // Defense in depth: do not call this branch directly with a real endpoint.
  if(!/^http:\/\/127\.0\.0\.1:[1-9][0-9]{0,4}$/.test(fixtureOrigin??'')||
     Number(fixtureOrigin.split(':').at(-1))>65535||process.env.DEEPSEEK_API_KEY!=='offline-fixture'||
     process.env.DSH_KOUWEN_REVISION_FIXTURE!=='1'||typeof route!=='function')return false
  let fence
  try{fence=installWireFence(ctx,fixtureOrigin+'/v1/messages')}catch{return false}
  const lifetime=new AbortController(),signal=lifetime.signal,deadline=performance.now()+150000
  let timer=null,expiry=null,started=false,session=null,peer=null,services=null,ready=false,ownedId=null
  const current=()=>!signal.aborted&&performance.now()<deadline&&fence.intact()
  const routeCurrent=async()=>current()&&await route()&&current()
  const revoke=()=>{clearInterval(timer);clearTimeout(expiry);lifetime.abort();session?.close();peer?.destroy()}
  for(const event of ['loader/volatile-update','llm/adapters-updated','credentials/reference-updated','credentials/record-updated'])
    ctx.on(event,revoke,{global:true})
  ctx.on('loader/partial-dispose',entry=>{if(services&&(entry===services.providerEntry||!services.providerCurrent()))revoke()},{global:true})
  ctx.on('llm/stream',(req,next)=>{const l=leaseFor(req?.sessionId);return l?fence.dispatch(l,req,next):
    ownedId!==null&&req?.sessionId===ownedId?(async function*(){fail()})():next()},{global:true,prepend:true})
  ctx.on('tools/pre-execute',(exec,next)=>leaseFor(exec?.agent?.session?.id)||ownedId!==null&&exec?.agent?.session?.id===ownedId?{kind:'deny',reason:'KOUWEN_TEXT_ONLY'}:next(),{global:true,prepend:true})
  ctx.on('agent/request-finish',(e,next)=>leaseFor(e?.agent?.session?.id)||ownedId!==null&&e?.agent?.session?.id===ownedId?undefined:next(),{global:true,prepend:true})
  async function until(read){
    while(current()){const value=read();if(value)return value;await wait(25)}
    fail()
  }
  async function speech(context){
    const filename=`speech-${context.revision}.offer`,sock=join(root,`speech-${context.revision}.sock`)
    const raw=await until(()=>ownedSocket(sock)&&readRevisionRecord(root,filename))
    const verified=revisionSpeechOffer(raw,secret,context)
    if(!verified||!current())fail()
    const one=new AbortController(),cancel=()=>one.abort()
    signal.addEventListener('abort',cancel,{once:true})
    try{
      if(signal.aborted)fail()
      if(!services?.providerCurrent())fail()
      const result=await runRevisionSpeechChannel({root,secret,context,controller:one,
        transcribe:scope=>transcribeOwnedSpeechFixture(services,scope,fixtureOrigin)})
      if(!current()||!same(result.offer,verified))fail()
      return {raw,...result}
    }finally{signal.removeEventListener('abort',cancel)}
  }
  async function run(firstRaw){
    try{
      if(!current()||!privateDir(workspace)||readdirSync(workspace).length!==0||!await routeCurrent())fail()
      services=loadOfficialSpeechServices(ctx)
      const context={batchId:firstRaw.batchId,taskId:firstRaw.taskId,revision:1}
      const a=await speech(context)
      const path=join(root,'revision-control.sock')
      const task1=await until(()=>ownedSocket(path)&&readRevisionRecord(root,'task-1.offer'))
      const g=revisionTaskOffer(task1,secret,a.offer,a.final);if(!g||!current())fail()
      peer=createConnection({path});const channel=revisionChannel(peer,lifetime)
      await once(peer,'connect',{signal})
      if(!channel.send({kind:'revision-ready',batchId:context.batchId,taskId:g.taskId,requestId:g.requestId,
          proof:revisionReadyProof(secret,context.batchId,g)}))fail()
      const first=await channel.read()
      if(first.kind!=='first'||!same(first.speech,a.raw)||!same(first.final,a.final)||!same(first.task,task1))fail()
      const id='session-'+randomUUID().replaceAll('-',''),w=await ctx.workspaceRegistry.create(workspace)
      if(!current()||!w||typeof w.id!=='string'||!w.id)fail()
      ownedId=id
      const created=await ctx.sessionController.create({workspaceId:w.id,sessionId:id,agentPreset:PRESET})
      if(!current()||created?.sessionId!==id||created.agentPreset!==PRESET||!Array.isArray(w.sessionIds)||!w.sessionIds.includes(id))fail()
      const resolved=await ctx.sessionController.resolveAgent(id),agent=resolved?.agent
      if(!current()||agent?.session?.id!==id)fail()
      agent.model.select({provider:PROVIDER,model:MODEL,reasoningEffort:'off'})
      const listed=await ctx.sessionController.list({},signal)
      if(!current()||listed.items.filter(x=>x.sessionId===id).length!==1)fail()
      const observed=[a]
      session=revisionOfficialSession({ctx,agent,taskId:context.taskId,batchId:context.batchId,secret,deadline,signal,current,
        checkRoute:routeCurrent,fenceIntact:()=>fence.intact(),
        speechObserved:(offer,final)=>observed.some(x=>same(offer,x.offer)&&same(final,x.final))})
      function emit(row,kind,more={}){
        if(!current()||!channel.send({kind,taskId:row.grant.taskId,revision:row.grant.revision,requestId:row.grant.requestId,sessionId:id,...more}))fail()
      }
      async function drive(row){
        emit(row,'session')
        if(!await session.dispatch(row))return false
        emit(row,'progress',{stage:'sdk_received'})
        let answer,settled=false,stepped=false
        const result=session.result(row).then(r=>{answer=r;settled=true})
        while(current()&&!settled){
          if(!stepped&&session.progress(row)?.modelStep){stepped=true;emit(row,'progress',{stage:'model_step'})}
          await wait(25)
        }
        await result
        if(answer&&current()){
          if(!stepped)emit(row,'progress',{stage:'model_step'}) // actual completed model proof
          emit(row,'answer',{result:answer})
          return true
        }
        return false
      }
      const row1=session.take(first);if(!row1)fail()
      // Read the onset independently while the actual first model is active.
      const d1=drive(row1);d1.catch(revoke)
      const onsetMessage=await channel.read()
      if(!exact(onsetMessage,['kind','onset'])||onsetMessage.kind!=='onset')fail()
      const onset=revisionOnsetOffer(onsetMessage.onset,secret,g,a.offer)
      if(!onset||!session.onset(onsetMessage.onset))fail()
      emit(row1,'onset-ack')
      await d1
      const prior=a.offer.speech
      const b=await speech({...context,revision:2,epoch:onset.epoch,ordinal:onset.ordinal,previousOrdinal:prior.ordinal,
        previousNonce:prior.nonce,previousRequestId:prior.requestId})
      observed.push(b)
      const second=await channel.read()
      if(second.kind!=='second'||!same(second.speech,b.raw)||!same(second.final,b.final))fail()
      const row2=session.take(second);if(!row2||!await drive(row2))fail()
      // Stay joined to original Host until explicit channel close/expiry.
      while(current())await wait(50)
    }catch{revoke()}
    finally{session?.close();peer?.destroy()}
  }
  function poll(){
    if(started||!ready||!current()||!privateDir(root)||!ownedSocket(join(root,'speech-1.sock')))return
    const raw=readRevisionRecord(root,'speech-1.offer')
    if(!raw)return
    if(!revisionSpeechOffer(raw,secret,{batchId:raw.batchId,taskId:raw.taskId,revision:1})){revoke();return}
    started=true;clearInterval(timer);void run(raw)
  }
  const cancelReady=ctx.appReady.onReady(()=>{
    if(!current())return
    try{ready=loadOfficialSpeechServices(ctx).providerCurrent();if(!privateDir(root))fail();publishSpeechProviderStatus(root,secret,ready)}
    catch{ready=false}
    if(ready){timer=setInterval(poll,200);poll()}
  })
  expiry=setTimeout(revoke,150000)
  ctx.effect(()=>()=>{clearInterval(timer);clearTimeout(expiry);revoke();cancelReady?.();fence.dispose()})
  return true
}
