// MIT. Dormant explicit joint carrier candidate, NOT included in the original
// P7 bundle or launched by the original native entry. Same official runtime,
// same original P7 module instance/lease Map, sequential child plugin contexts.
// No capability means no hooks, poll, provider lookup or model request.
import {createHash,createHmac,timingSafeEqual} from 'node:crypto'
import {openSync,readSync,fstatSync,closeSync,lstatSync,realpathSync,writeFileSync,fsyncSync,renameSync,constants} from 'node:fs'
import {join,isAbsolute} from 'node:path'
import {exact,signedGrant,PROVIDER,MODEL} from './contract.mjs'
const p7Inject=Object.freeze(['appReady','sessionController','workspaceRegistry','agents','llm','tools','deepseekAuth','deepseekLlmApiExtensions'])

const ROW='kouwen-companion-bridge',PACKAGE='@kouwen/dsh-companion-bridge'
const APPLY_HASH='5e143ecd16b204a921b600e1924a871b5da70b8357e1b3b4004dca110b944925'
const MEMORY_API=Object.freeze({
  apply:'0cd9f8894bf9a50a1248c9b340eed291300466694fe5a80e46b8476415eac4be',
  selectedMemoryConfig:'4be1711cc71de606725546ae035a8b55294c8a5d709cf4ac0a1b39dc304cf148',
  createLocalMemoryOwnerConnector:'66b7c39a3919ffc19e3ff7d0c21bb8f5b6b35d6025952633d92450ccc89fb71d',
  publishMemoryOwnerReady:'3471bc1ac8e21ff229ca0d6107bc8c313763ca4a704257532f06168eaa207ac6',
  runLocalMemorySocket:'4e340518f76041395e0a2981be0d5d30a47d271a0fbab26bdf91d01b28e8850c'
})
const MEMORY_FLAG='DSH_KOUWEN_JOINT_MEMORY_PREVIEW'
const MARKER_FIELDS=['kind','epoch','textPair','voicePair','taskId','revision','requestId','sessionId']
const ENV_KEYS=['DSH_KOUWEN_PAIR_ID','DSH_KOUWEN_PAIR_SECRET','DSH_KOUWEN_VOICE_PREVIEW']
const JOINT_KEYS=['DSH_KOUWEN_JOINT_EPOCH','DSH_KOUWEN_JOINT_TEXT_ID','DSH_KOUWEN_JOINT_TEXT_SECRET',
  'DSH_KOUWEN_JOINT_VOICE_ID','DSH_KOUWEN_JOINT_VOICE_SECRET','DSH_KOUWEN_JOINT_DEADLINE']
const hex=(x,n)=>typeof x==='string'&&x.length===n&&/^[a-f0-9]+$/.test(x)
const raw=x=>x?.[Symbol.for('cordis.original')]??x
const fail=()=>Error('KOUWEN_JOINT_DENIED')
const privateDir=p=>{try{const s=lstatSync(p);return isAbsolute(p)&&realpathSync(p)===p&&s.isDirectory()&&!s.isSymbolicLink()&&s.uid===process.getuid()&&(s.mode&0o777)===0o700}catch{return false}}
const privateFile=p=>{try{const s=lstatSync(p);return s.isFile()&&!s.isSymbolicLink()&&s.uid===process.getuid()&&s.nlink===1&&(s.mode&0o777)===0o600}catch{return false}}
function readRecord(path){
  let fd
  try{
    fd=openSync(path,constants.O_RDONLY|constants.O_NOFOLLOW|constants.O_NONBLOCK)
    const s=fstatSync(fd);if(!s.isFile()||s.uid!==process.getuid()||s.nlink!==1||(s.mode&0o777)!==0o600||s.size<=0||s.size>2048)throw fail()
    const b=Buffer.alloc(2049),n=readSync(fd,b,0,b.length,0)
    if(n!==s.size)throw fail()
    const text=b.subarray(0,n).toString('utf8'),item=JSON.parse(text)
    if(JSON.stringify(item)!==text)throw fail()
    return item
  }catch(e){if(e.code==='ENOENT')return null;throw fail()}finally{if(fd!==undefined)closeSync(fd)}
}
function mac(secret,values){return createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(values)).digest('hex')}
function equals(a,b){return hex(a,64)&&hex(b,64)&&timingSafeEqual(Buffer.from(a,'hex'),Buffer.from(b,'hex'))}
export function handoffAllowed(marker,scope,oldArm,now=Date.now()){
  if(!scope||!hex(scope.epoch,32)||!hex(scope.text?.id,32)||!hex(scope.text?.secret,64)||
    !hex(scope.voice?.id,32)||!hex(scope.voice?.secret,64)||scope.text.id===scope.voice.id||scope.text.secret===scope.voice.secret||
    !Number.isSafeInteger(scope.deadline)||scope.deadline<=now||
    !exact(marker,[...MARKER_FIELDS,'proof'])||marker.kind!=='kouwen-joint-text-complete-v1'||
    marker.epoch!==scope.epoch||marker.textPair!=='kouwen-dsh-'+scope.text.id||marker.voicePair!=='kouwen-dsh-'+scope.voice.id||
    !hex(marker.taskId,32)||marker.revision!==1||!hex(marker.requestId,24)||
    typeof marker.sessionId!=='string'||!/^session-[a-f0-9]{32}$/.test(marker.sessionId)||
    !equals(marker.proof,mac(scope.text.secret,MARKER_FIELDS.map(k=>marker[k])))||
    !Number.isSafeInteger(oldArm?.expiresAtMs)||oldArm.expiresAtMs>scope.deadline)return false
  // The old grant is a historical proof only, never a current task grant.
  // Check its original signed shape without re-arming the old deadline.
  const grant=signedGrant(oldArm,scope.text.secret,oldArm.expiresAtMs-1)
  return Boolean(grant&&grant.taskId===marker.taskId&&grant.revision===marker.revision&&grant.requestId===marker.requestId)
}
const idle=x=>x?.active===true&&x.running===false&&Array.isArray(x.queue)&&x.queue.length===0&&
  Array.isArray(x.pendingInput)&&x.pendingInput.length===0&&Number.isSafeInteger(x.cursor)
async function exactOfficialCompletionProof(controller,marker,oldArm,signal){
  // Only the authenticated first task's own fresh Session. No catalog,
  // foreign Session data, attachments, activation, cancel or model call.
  const request={sessionId:marker.sessionId}
  const start=await controller.state(request,signal)
  if(signal.aborted||!idle(start))return false
  const events=await controller.events({address:{kind:'session',sessionId:marker.sessionId},
    throughSeq:start.cursor,maxMessages:4},signal)
  if(signal.aborted||events?.hasMore!==false||!Array.isArray(events.records)||events.records.length>256)return false
  let last=-1,turn=null,user=false,answer=false,end=false,step=false
  for(const item of events.records){
    const e=item?.type==='event'?item.event:null,d=e?.data
    if(!e||!Number.isSafeInteger(e.seq)||e.seq<=last||e.seq>start.cursor)return false
    last=e.seq
    if(e.type==='turn/start'){if(turn!==null||!Number.isSafeInteger(d?.turn))return false;turn=d.turn}
    else if(e.type==='user/message'){
      if(user||end||d?.source?.kind!=='user'||d.source.rpcId!==marker.requestId||
        !Array.isArray(d.content)||d.content.length!==1||d.content[0]?.type!=='text'||typeof d.content[0].text!=='string'||
        createHash('sha256').update(d.content[0].text).digest('hex')!==oldArm.goalHash)return false
      user=true
    }else if(e.type==='step/start'){if(turn===null||step||end)return false;step=true}
    else if(e.type==='llm/retry'||e.type==='llm/retry-started')return false
    else if(e.type==='assistant/message'){
      if(answer||!user||!step||end||d?.turn!==turn||d.interrupted===true||d.message?.role!=='assistant'||
        d.message?.source?.kind!=='model'||d.message.source.provider!==PROVIDER||d.message.source.model!==MODEL)return false
      answer=true
    }else if(e.type==='turn/end'){if(end||!answer||d?.turn!==turn||d.reason?.kind!=='completed')return false;end=true}
  }
  if(!user||!step||!answer||!end)return false
  const after=await controller.state(request,signal)
  return !signal.aborted&&idle(after)&&after.cursor===start.cursor?Object.freeze({cursor:start.cursor}):false
}
export async function exactOfficialCompletion(controller,marker,oldArm,signal){
  return Boolean(await exactOfficialCompletionProof(controller,marker,oldArm,signal))
}
export function originalP7(ctx){
  const loader=ctx.get('loader')
  if(!loader||typeof loader.entries!=='function'||typeof loader.resolve!=='function')throw fail()
  const matches=[...loader.entries()].filter(e=>e.options?.id===ROW&&e.options?.name===PACKAGE)
  if(matches.length!==1)throw fail()
  const entry=matches[0],fiber=entry.fiber,namespace=entry.moduleNamespace,fn=namespace?.apply
  if(entry.disabled!==false||!fiber||typeof entry.id!=='string'||Object.prototype.toString.call(namespace)!=='[object Module]'||
     namespace.name!==ROW||!Array.isArray(namespace.inject)||namespace.inject.length!==p7Inject.length||p7Inject.some((k,i)=>namespace.inject[i]!==k)||typeof fn!=='function'||createHash('sha256').update(Function.prototype.toString.call(fn)).digest('hex')!==APPLY_HASH)throw fail()
  const current=()=>{
    try{
      const e=loader.resolve(entry.id)
      return raw(e)===raw(entry)&&e.disabled===false&&e.fiber===fiber&&e.moduleNamespace===namespace&&namespace.apply===fn
    }catch{return false}
  }
  if(!current())throw fail()
  return {fn,current}
}
// Resolve only the actual loaded official Loader entry. No guessed package
// peer, copied memory module or ambient module resolution.
export function originalMemoryModule(ctx){
  const loader=ctx.get('loader')
  if(!loader||typeof loader.entries!=='function'||typeof loader.resolve!=='function')throw fail()
  const matches=[...loader.entries()].filter(e=>e.options?.id==='kouwen-memory-commands'&&e.options?.name==='@kouwen/dsh-memory-commands')
  if(matches.length!==1)throw fail()
  const entry=matches[0],fiber=entry.fiber,ns=entry.moduleNamespace
  if(entry.disabled!==false||!fiber||typeof entry.id!=='string'||Object.prototype.toString.call(ns)!=='[object Module]'||
      ns.name!=='kouwen-memory-commands'||!Array.isArray(ns.inject)||ns.inject.length!==1||ns.inject[0]!=='commands'||
      Object.entries(MEMORY_API).some(([k,hash])=>typeof ns[k]!=='function'||createHash('sha256').update(Function.prototype.toString.call(ns[k])).digest('hex')!==hash))throw fail()
  const current=()=>{try{const e=loader.resolve(entry.id);return raw(e)===raw(entry)&&e.disabled===false&&
    e.fiber===fiber&&e.moduleNamespace===ns}catch{return false}}
  if(!current())throw fail()
  return {ns,current}
}
// Actual Session.snapshotEvents(nextIndex) is inclusive at the next index;
// public Controller.state.cursor is the last existing event (seq-1).
export function exactMemoryEvents(session,cursor,phase){
  if(!Number.isSafeInteger(cursor)||!Number.isSafeInteger(session?.seq)||typeof session?.snapshotEvents!=='function')return false
  const events=session.snapshotEvents(cursor)
  if(!Array.isArray(events)||session.seq!==cursor+events.length)return false
  if(phase==='before')return events.length===0
  const start=events[0]
  if(!start||start.type!=='command/run'||start.seq!==cursor||start.data?.name!=='memory'||
      typeof start.data.commandId!=='string'||start.data?.source?.kind!=='user'||Object.hasOwn(start.data,'args'))return false
  if(phase==='handler')return events.length===1
  const end=events[1]
  return phase==='after'&&events.length===2&&end?.seq===cursor+1&&end.type==='command/done'&&
    end.data?.commandId===start.data.commandId&&['success','error'].includes(end.data?.kind)
}
export function exactMemoryBinding(lane,supplied,bound,stage){
  try{
    return supplied===lane.citation&&lane.agent.session===lane.session&&lane.agent.status==='idle'&&
      bound.agent===lane.agent&&bound.session===lane.session&&bound.grant.taskId===lane.marker.taskId&&
      bound.grant.revision===lane.marker.revision&&bound.grant.sessionId===lane.marker.sessionId&&
      bound.selected.profile===lane.selected.profile&&bound.selected.repo===lane.selected.repo&&
      bound.grant.device===lane.selected.expectedIdentity[0]&&bound.grant.inode===lane.selected.expectedIdentity[1]&&
      exactMemoryEvents(lane.session,lane.cursor,stage)
  }catch{return false}
}
// P7 reads these *local pairing capabilities* synchronously at apply() and
// deletes the ordinary pair secret. Supply them only inside the child
// fiber's synchronous application, never leave them in shared environment,
// never touch model credentials. Original P7 is not re-imported/copied.
export async function startOriginalSlot(ctx,original,slot,voice){
  if(!original.current()||ENV_KEYS.some(k=>process.env[k]!==undefined))throw fail()
  const oldFetch=globalThis.fetch,service=raw(ctx.deepseekLlmApiExtensions),
    prepare=service?.prepare,headers=service?.headers
  if(typeof oldFetch!=='function'||typeof prepare!=='function'||typeof headers!=='function')throw fail()
  let applied=false
  const f=ctx.plugin({inject:p7Inject,apply(c){
    if(!original.current()||ENV_KEYS.some(k=>process.env[k]!==undefined))throw fail()
    try{
      process.env.DSH_KOUWEN_PAIR_ID=slot.id
      process.env.DSH_KOUWEN_PAIR_SECRET=slot.secret
      if(voice)process.env.DSH_KOUWEN_VOICE_PREVIEW='1'
      original.fn(c,{})
      applied=globalThis.fetch!==oldFetch&&raw(c.deepseekLlmApiExtensions)===service&&
        service.prepare!==prepare&&service.headers!==headers
      if(!applied)throw fail()
    }finally{for(const k of ENV_KEYS)delete process.env[k]}
  }})
  try{await f.await();if(!applied||!original.current())throw fail()}
  catch(e){await f.dispose();throw fail()}
  return {async retire(){
    await f.dispose()
    return globalThis.fetch===oldFetch&&raw(ctx.deepseekLlmApiExtensions)===service&&service.prepare===prepare&&service.headers===headers&&original.current()
  }}
}
function publishJointReady(root,scope){
  if(!privateDir(root))throw fail()
  const kind='kouwen-joint-ready-v1',textPair='kouwen-dsh-'+scope.text.id,voicePair='kouwen-dsh-'+scope.voice.id
  const status={kind,epoch:scope.epoch,textPair,voicePair,deadline:scope.deadline}
  status.proof=mac(scope.text.secret,Object.values(status))
  const tmp=join(root,'joint-ready.tmp'),target=join(root,'joint-ready.json')
  try{lstatSync(target);throw fail()}catch(e){if(e.code!=='ENOENT')throw e}
  const fd=openSync(tmp,constants.O_WRONLY|constants.O_CREAT|constants.O_EXCL|constants.O_NOFOLLOW,0o600)
  try{writeFileSync(fd,JSON.stringify(status));fsyncSync(fd)}finally{closeSync(fd)}
  renameSync(tmp,target)
}
export const name='kouwen-joint-companion'
export const inject=p7Inject
export function apply(ctx,config={}){
  if(process.platform!=='linux'||!exact(config,[])||ENV_KEYS.some(k=>process.env[k]!==undefined)||
    JOINT_KEYS.some(k=>process.env[k]===undefined))return
  const [epoch,textId,textSecret,voiceId,voiceSecret,deadline]=JOINT_KEYS.map(k=>process.env[k])
  for(const k of JOINT_KEYS)delete process.env[k]
  const memoryFlag=process.env[MEMORY_FLAG];delete process.env[MEMORY_FLAG]
  if(memoryFlag!==undefined&&memoryFlag!=='1')return
  const scope={epoch,text:{id:textId,secret:textSecret},voice:{id:voiceId,secret:voiceSecret},deadline:Number(deadline),memory:memoryFlag==='1'}
  if(!hex(epoch,32)||!hex(textId,32)||!hex(voiceId,32)||!hex(textSecret,64)||!hex(voiceSecret,64)||
    textId===voiceId||textSecret===voiceSecret||!/^\d+$/.test(deadline)||!Number.isSafeInteger(scope.deadline)||
    scope.deadline<=Date.now()||scope.deadline-Date.now()>300000)return
  const runtime=process.env.XDG_RUNTIME_DIR
  if(typeof runtime!=='string'||!isAbsolute(runtime))return
  const textRoot=join(runtime,'kouwen-dsh-'+textId),voiceRoot=join(runtime,'kouwen-dsh-'+voiceId)
  if(!privateDir(textRoot)||!privateDir(voiceRoot))return
  let stopped=false,phase='starting',active=null,timer=null,busy=false,owner,memory=null
  const signal=AbortSignal.timeout(Math.max(1,scope.deadline-Date.now()))
  async function closeMemory(){
    const m=memory;memory=null
    if(m){await m.connector.close(m.owner);if(m.fiber)await m.fiber.dispose()}
  }
  async function close(){
    stopped=true;phase='closed';if(timer!==null)clearInterval(timer)
    try{await closeMemory()}finally{const slot=active;active=null;if(slot)await slot.retire()}
  }
  const rootsCurrent=()=>!stopped&&!signal.aborted&&owner.current()&&privateDir(textRoot)&&privateDir(voiceRoot)
  function originalCitationCurrent(marker,grant){
    const currentMarker=readRecord(join(textRoot,'joint-handoff.json')),currentGrant=readRecord(join(textRoot,'grant.json'))
    return rootsCurrent()&&JSON.stringify(currentMarker)===JSON.stringify(marker)&&JSON.stringify(currentGrant)===JSON.stringify(grant)&&
      handoffAllowed(currentMarker,scope,currentGrant)&&privateFile(join(textRoot,'used-'+grant.nonce))
  }
  async function openMemory(marker,grant,completed){
    const mod=originalMemoryModule(ctx), selected=mod.ns.selectedMemoryConfig()
    const agent=ctx.agents.get(marker.sessionId),session=agent?.session
    if(!selected||!agent||session?.id!==marker.sessionId||agent.status!=='idle'||session.seq!==completed.cursor+1||
      typeof session.snapshotEvents!=='function'||!originalCitationCurrent(marker,grant))throw fail()
    const ownerProof=Object.freeze({}),citation=Object.freeze({})
    let connector, cursor=session.seq
    const lane={owner:ownerProof,connector:null,fiber:null,mod,agent,session,selected,citation,marker,grant,lastNonce:null,cursor}
    const currentOwner=(supplied,bound,stage)=>{
      try{
        return memory===lane&&phase==='memory'&&mod.current()&&originalCitationCurrent(marker,grant)&&
          ctx.agents.get(marker.sessionId)===agent&&exactMemoryBinding(lane,supplied,bound,stage)
      }catch{return false}
    }
    const fiber=ctx.plugin({inject:['commands','agents'],apply(c){
      connector=mod.ns.createLocalMemoryOwnerConnector({ctx:c,owner:ownerProof,secret:scope.text.secret,selected,currentOwner})
    }})
    try{await fiber.await();if(!connector||!mod.current()||!originalCitationCurrent(marker,grant)||session.seq!==cursor)throw fail()}
    catch(e){await fiber.dispose();throw fail()}
    lane.connector=connector;lane.fiber=fiber;memory=lane;phase='memory'
    if(!mod.ns.publishMemoryOwnerReady({root:textRoot,secret:scope.text.secret,epoch:scope.epoch,
      taskId:marker.taskId,revision:marker.revision,originalRequestId:marker.requestId,sessionId:marker.sessionId,connector}))throw fail()
  }
  async function poll(){
    if(stopped||busy||!['text','memory'].includes(phase))return
    busy=true
    try{
      if(!rootsCurrent())throw fail()
      const marker=readRecord(join(textRoot,'joint-handoff.json'))
      if(marker===null){if(phase==='memory')throw fail();return}
      const grant=readRecord(join(textRoot,'grant.json'))
      if(!handoffAllowed(marker,scope,grant)||!privateFile(join(textRoot,'used-'+grant.nonce)))throw fail()
      if(phase==='text'){
        const completed=await exactOfficialCompletionProof(ctx.sessionController,marker,grant,signal)
        if(!completed||!rootsCurrent())throw fail()
        if(scope.memory){await openMemory(marker,grant,completed);return}
      }else{
        const lane=memory
        if(!lane||!lane.mod.current()||!originalCitationCurrent(lane.marker,lane.grant)||
          lane.agent.session.id!==marker.sessionId||!exactMemoryEvents(lane.agent.session,lane.cursor,'before'))throw fail()
        const nextGrant=readRecord(join(textRoot,'memory-grant.json'))
        if(!nextGrant||nextGrant.nonce===lane.lastNonce)return
        lane.lastNonce=nextGrant.nonce
        const outcome=await lane.mod.ns.runLocalMemorySocket({root:textRoot,secret:scope.text.secret,owner:lane.owner,
          connector:lane.connector,agent:lane.agent,citation:lane.citation,signal})
        if(outcome!=='completed'||!rootsCurrent()||!lane.mod.current()||!exactMemoryEvents(lane.agent.session,lane.cursor,'after'))throw fail()
        lane.cursor=lane.agent.session.seq
        if(lane.connector.status()==='find')return
        if(lane.connector.status()!=='spent')throw fail()
        await closeMemory()
      }
      phase='switching';const old=active;active=null
      if(!old||!await old.retire()||stopped||signal.aborted||!owner.current())throw fail()
      if(!await exactOfficialCompletion(ctx.sessionController,marker,grant,signal)||stopped||!owner.current())throw fail()
      const next=await startOriginalSlot(ctx,owner,scope.voice,true)
      if(stopped||signal.aborted){await next.retire();throw fail()}
      active=next;phase='voice';clearInterval(timer)
    }catch{try{await close()}catch{}}
    finally{busy=false}
  }
  const cancel=ctx.appReady.onReady(async()=>{
    try{
      if(stopped||phase!=='starting'||signal.aborted)throw fail()
      owner=originalP7(ctx)
      // If the new explicit memory round is requested, fail before any
      // text/model task when the actual loaded protected module/selection
      // is unavailable. This is not yet a current owner/command grant.
      if(scope.memory){
        const mod=originalMemoryModule(ctx)
        if(!mod.ns.selectedMemoryConfig()||!ctx.get('commands')||!mod.current())throw fail()
      }
      const first=await startOriginalSlot(ctx,owner,scope.text,false)
      if(stopped||signal.aborted){await first.retire();throw fail()}
      active=first;publishJointReady(textRoot,scope);phase='text';timer=setInterval(()=>void poll(),500)
    }catch{try{await close()}catch{}}
  })
  const expire=()=>void close().catch(()=>{})
  signal.addEventListener('abort',expire,{once:true})
  ctx.effect(()=>()=>{signal.removeEventListener('abort',expire);cancel?.();void close().catch(()=>{})})
}
