// MIT. Original official selected preset, workspace, configured model, tools,
// approvals and service quota. No alternate provider or invented tool blacklist.
import {openSync,closeSync,readSync,fstatSync,lstatSync,realpathSync,readdirSync,writeFileSync,unlinkSync,constants} from 'node:fs'
import {join,isAbsolute,basename} from 'node:path'
import {createConnection} from 'node:net'
import {createHash,createHmac,randomUUID,timingSafeEqual} from 'node:crypto'
import {once} from 'node:events'
import {originalNormalMemoryModule,connectNormalMemory} from './ordinary-memory.mjs'
import {startIndependentRootModelCarrier} from './root-model-carrier.mjs'
import {startRootClarificationTtsCarrier} from './root-clarification-tts-carrier.mjs'
import {startFreefallProviderCarrier,createDirectFreefallClaim} from './freefall-provider-carrier.mjs'
import {startIndependentRootVisualCarrier} from './root-visual-carrier.mjs'
import {startIndependentRootDesktopVisualCarrier} from './root-desktop-visual-carrier.mjs'
import {startOrdinaryNavigation,ordinaryPairReady} from './ordinary-navigation.mjs'
import {installOrdinaryTaskOwners} from './ordinary-task-owner.mjs'
import {verifyOrdinaryAmendment,listenOrdinaryAmendments} from './ordinary-amend.mjs'
import {createOrdinaryParallelRegistry,ordinaryLaneNames} from './ordinary-parallel-registry.mjs'
export const name='kouwen-ordinary'
export const inject=['appReady','sessionController','workspaceRegistry','agents','tools','agentPresets']
const FRAME_BYTES=32*1024*1024
const F=['nonce','taskId','revision','requestId','goalHash','source','speech','sessionId']
const hex=(s,n)=>typeof s==='string'&&new RegExp('^[a-f0-9]{'+n+'}$').test(s)
const sha=s=>createHash('sha256').update(s,'utf8').digest('hex')
const mac=(k,a)=>createHmac('sha256',Buffer.from(k,'hex')).update(JSON.stringify(a)).digest('hex')
const equal=(a,b)=>hex(a,64)&&hex(b,64)&&timingSafeEqual(Buffer.from(a,'hex'),Buffer.from(b,'hex'))
const exact=(x,keys)=>x!==null&&typeof x==='object'&&Object.keys(x).length===keys.length&&keys.every(k=>Object.hasOwn(x,k))
const dir=p=>{try{const s=lstatSync(p);return realpathSync(p)===p&&s.isDirectory()&&s.uid===process.getuid()&&(s.mode&0o777)===0o700}catch{return false}}
const ident=s=>String(s.dev)+':'+String(s.ino)
const socketIdentity=p=>{try{const s=lstatSync(p,{bigint:true});return s.isSocket()&&s.uid===BigInt(process.getuid())&&(s.mode&0o777n)===0o600n?ident(s):null}catch{return null}}
const rootIdentity=p=>{try{return dir(p)?ident(lstatSync(p,{bigint:true})):null}catch{return null}}
const rootExecutionValid=r=>exact(r,['requestId','inputHash'])&&typeof r.requestId==='string'&&/^[a-f0-9]{24,64}$/.test(r.requestId)&&hex(r.inputHash,64)
function validInput(g){
  if(g.sessionId!==null&&!(typeof g.sessionId==='string'&&/^session-[a-f0-9]{32}$/.test(g.sessionId)))return false
  if(g.source==='text')return g.speech===null
  const r=g.speech
  return g.source==='voice'&&exact(r,['epoch','ordinal','nonce','requestId','goalHash'])&&
    Number.isSafeInteger(r.epoch)&&r.epoch>=1&&Number.isSafeInteger(r.ordinal)&&r.ordinal>=1&&
    hex(r.nonce,64)&&hex(r.requestId,24)&&r.goalHash===(g.rootExecution?.inputHash??g.goalHash)
}
export function verifyOrdinaryGrant(g,secret){
  const delegated=exact(g,[...F,'rootExecution','mac'])
  const fields=delegated?[...F,'rootExecution']:F
  const domain=delegated?'kouwen-ordinary-root-execution-v1':'kouwen-ordinary-grant-v1'
  return hex(secret,64)&&exact(g,[...fields,'mac'])&&(!delegated||rootExecutionValid(g.rootExecution))&&hex(g.nonce,64)&&hex(g.taskId,32)&&(g.revision===1||delegated&&Number.isSafeInteger(g.revision)&&g.revision>1&&g.sessionId!==null)&&hex(g.requestId,24)&&hex(g.goalHash,64)&&validInput(g)&&equal(g.mac,mac(secret,[domain,...fields.map(k=>g[k])]))?g:null
}
function readGrantInfo(root,secret,name){
  if(name!=='ordinary-grant.json'&&!/^o-[a-f0-9]{16}\.json$/.test(name))return null
  let fd
  try{
    fd=openSync(join(root,name),constants.O_RDONLY|constants.O_NOFOLLOW|constants.O_NONBLOCK)
    const s=fstatSync(fd,{bigint:true});if(!s.isFile()||s.uid!==BigInt(process.getuid())||s.nlink!==1n||(s.mode&0o777n)!==0o600n||s.size<1n||s.size>2048n)return null
    const b=Buffer.alloc(2049),n=readSync(fd,b,0,b.length,0);if(BigInt(n)!==s.size)return null
    const raw=b.subarray(0,n).toString('utf8'),g=JSON.parse(raw)
    return JSON.stringify(g)===raw&&verifyOrdinaryGrant(g,secret)?{id:ident(s),grant:g}:null
  }catch{return null}finally{if(fd!==undefined)closeSync(fd)}
}
// The hashed names are labels, not an authority. Require the exact verified
// signed original grant, actual socket inode and original private directory.
export function discoverOrdinaryLanes(root,secret,{parallel=false}={}){
  if(!rootIdentity(root))return []
  try{
    const names=['ordinary-grant.json',...(parallel?readdirSync(root).filter(n=>/^o-[a-f0-9]{16}\.json$/.test(n)):[])]
    const out=[]
    for(const name of names){
      const info=readGrantInfo(root,secret,name);if(!info)continue
      const g=info.grant,legacy=name==='ordinary-grant.json',derived=ordinaryLaneNames(g)
      if(!derived||!legacy&&(!g.rootExecution||derived.grant!==name))continue
      const path=join(root,legacy?'ordinary.sock':derived.socket),socketId=socketIdentity(path)
      if(socketId)out.push({g,path,name,socketId,grantId:info.id,legacy})
    }
    return out
  }catch{return []}
}
// Same production poll transition, separately testable without pretending
// the cloud's synthetic local peers are an installed Desktop transport.
export function advanceOrdinaryLanes({lanes,active,candidates,ownerCurrent,liveLane,run,speechPoll}){
  if(!ownerCurrent()){for(const lane of active.values())lane.t.controller.abort();return}
  for(const lane of active.values())if(!liveLane(lane))lane.t.controller.abort()
  for(const candidate of candidates){
    const {g}=candidate
    if(active.has(g.taskId))continue
    const t=lanes.admit(g);if(!t)continue
    const lane={...candidate,t,voicePending:g.source==='voice'}
    active.set(g.taskId,lane);void run(lane)
  }
  if(![...active.values()].some(lane=>lane.voicePending))speechPoll()
}
function one(socket,signal){
  return new Promise((resolve,reject)=>{
    let b=Buffer.alloc(0)
    const clear=()=>{socket.off('data',data);socket.off('close',fail);signal.removeEventListener('abort',fail)}
    const fail=()=>{clear();reject(Error('ordinary input denied'))}
    const data=c=>{b=Buffer.concat([b,c]);if(b.length>16384)return fail();const end=b.indexOf(10);if(end<0)return;if(end!==b.length-1)return fail();clear();try{const raw=b.subarray(0,end).toString('utf8'),x=JSON.parse(raw);if(JSON.stringify(x)!==raw)throw Error();resolve(x)}catch{reject(Error('ordinary input denied'))}}
    socket.on('data',data);socket.once('close',fail);signal.addEventListener('abort',fail,{once:true});if(signal.aborted)fail()
  })
}
const idle=s=>s?.active===true&&s.running===false&&Array.isArray(s.queue)&&s.queue.length===0&&Array.isArray(s.pendingInput)&&s.pendingInput.length===0
async function knownIdle(controller,id,signal){
  while(!signal.aborted){try{if(idle(await controller.state({sessionId:id},signal)))return true}catch{return false}
    await new Promise(r=>setTimeout(r,30))}
  return false
}
const presetValid=s=>typeof s==='string'&&s.length>0&&s.trim()===s&&Buffer.byteLength(s)<=256&&!/[\x00-\x1f\x7f]/.test(s)
export function selectedWorkspace(path,identity){
  if(typeof path!=='string'||!isAbsolute(path)||typeof identity!=='string'||!/^\d+:\d+$/.test(identity))return false
  try{const s=lstatSync(path,{bigint:true});return s.isDirectory()&&realpathSync(path)===path&&String(s.dev)+':'+String(s.ino)===identity}catch{return false}
}
export function officialPresetRequest(requested){
  if(!presetValid(requested))throw Error('invalid official preset selection')
  return requested==='default'?{}:{agentPreset:requested}
}
function answerText(m){
  if(m?.role!=='assistant'||m.source?.kind!=='model'||!Array.isArray(m.content))return null
  const t=m.content.filter(x=>x?.type==='text'&&typeof x.text==='string').map(x=>x.text).join('\n').trim()
  if(!t)return null
  // The actual original model result remains whole. The renderer alone
  // crops its small ambient bubble; the full original Session is untouched.
  return t
}
export function stopExact(ctx,agent,g,text,from=0){
  try{
    if(ctx.agents.get(agent.session.id)!==agent||agent.status!=='running')return false
    const events=agent.session.snapshotEvents(from)
    let opened=null,ended=true,match=false,foreign=false
    for(const e of events){
      if(e.type==='turn/start'){opened=e.data.turn;ended=false;match=false;foreign=false}
      else if(e.type==='turn/end'&&e.data.turn===opened)ended=true
      else if(!ended&&e.type==='user/message'&&e.data?.source?.kind==='user'){
        if(match||e.data.source.rpcId!==g.requestId||!Array.isArray(e.data.content)||e.data.content.length!==1||e.data.content[0]?.type!=='text'||e.data.content[0].text!==text)foreign=true
        else match=true
      }
    }
    if(ended||opened===null||!match||foreign||agent.inbox.hasPending)return false
    agent.cancel({kind:'user'},{keepInbox:true});return true
  }catch{return false}
}
export async function ordinaryTurn(ctx,{g,text,workspace,signal,send,guard,selectAgent,memory=null,preset="chat",resumeSession=null,navigation=null,onControl=null,registerAmend=null}){
  const controller=ctx.sessionController,id=resumeSession??('session-'+randomUUID().replaceAll('-',''))
  let iterator=null,created=false,prompted=false,matched=false,turn=null,step=false,answer=null,completed=false,agent=null,last=null,startSeq=0,owner=null,latestEnded=false
  let latest=g,controlReady=false,controlPending=null,stepOpen=false,observedStepRequest=null
  const seenUsers=new Set(),acceptedRequests=new Set(),actualStepRequests=new Set()
  const ensure=()=>{if(signal.aborted||!guard())throw Error('ordinary retired')}
  const emit=(kind,extra={})=>{ensure();if(!send({kind,taskId:latest.taskId,revision:latest.revision,requestId:latest.requestId,sessionId:id,...extra}))throw Error('ordinary channel denied')}
  try{
    ensure();if(g.sessionId!==resumeSession)throw Error('continuation identity mismatch')
    const w=await ctx.workspaceRegistry.create(workspace);ensure()
    if(!w||typeof w.id!=='string'||!w.id)throw Error('ordinary workspace denied')
    // Use the same actual original Workspace environment as the API
    // controller. A changed/nonlocal directory must not silently receive
    // the locally selected scope.
    if(typeof ctx.workspaceRegistry.environments?.mainDirectory==='function'){
      const effective=await ctx.workspaceRegistry.environments.mainDirectory(w.defaultEnvironmentId);ensure()
      if(typeof effective!=='string'||realpathSync(effective)!==workspace)throw Error('ordinary workspace environment changed')
    }
    let c=null
    if(resumeSession!==null){
      if(!Array.isArray(w.sessionIds)||!w.sessionIds.includes(id))throw Error('existing official session is no longer selected')
    }else{
      c=await controller.create({workspaceId:w.id,sessionId:id,...officialPresetRequest(preset)});ensure()
      if(c?.sessionId!==id||!presetValid(c.agentPreset)||preset!=='default'&&c.agentPreset!==preset||
         !Array.isArray(w.sessionIds)||!w.sessionIds.includes(id))throw Error('ordinary session denied')
    }
    created=true
    const found=await controller.resolveAgent(id);ensure();agent=found?.agent
    if(!agent||agent.session.id!==id)throw Error('ordinary agent denied')
    // Existing Sessions retain their actual original provider/model/preset
    // and current official permission settings. Never recreate or reselect
    // them based on the user's words.
    const actualPreset=ctx.agentPresets?.presetForSession(agent.session)??c?.agentPreset
    if(!presetValid(actualPreset)||c&&actualPreset!==c.agentPreset)throw Error('official preset unknown or changed')
    if(!Array.isArray(ctx.tools.getAll(agent)))throw Error('official tools registry unavailable')
    if(resumeSession!==null&&!idle(await controller.state({sessionId:id},signal)))throw Error('existing official session not idle')
    owner=selectAgent(agent,actualPreset)||null
    iterator=controller.follow({address:{kind:'session',sessionId:id},activate:false},signal)[Symbol.asyncIterator]()
    const opening=await iterator.next();ensure()
    if(opening.done||opening.value?.type!=='snapshot'||opening.value.header?.id!==id||!Number.isSafeInteger(opening.value.cursor))throw Error('ordinary follow denied')
    last=opening.value.cursor;startSeq=last+1
    if(resumeSession!==null){
      const state=await controller.state({sessionId:id},signal);ensure()
      if(!idle(state)||state.cursor!==last)throw Error('existing session changed before continuation')
    }
    emit('session')
    if(memory&&memory.classify(text)!==null){
      const m=await memory.run(g,text,agent,signal);ensure()
      if(m?.kind!=='local_memory_command'||!['completed','rejected'].includes(m.status)||m.documented!==true||
        m.modelPosts!==0||m.sessionId!==id||m.requestId!==g.requestId||typeof m.commandId!=='string'||!m.commandId||
        typeof m.text!=='string'||!m.text.trim()||Buffer.byteLength(m.text)>FRAME_BYTES)throw Error('local memory unconfirmed')
      emit('ordinary-memory-answer',{status:m.status,text:m.text,documented:true,modelPosts:0,commandId:m.commandId})
      completed=true;return {completed:true,id,localMemory:true}
    }
    prompted=true
    function emitStep(){
      if(acceptedRequests.has(latest.requestId)&&actualStepRequests.has(latest.requestId)&&observedStepRequest!==latest.requestId){
        observedStepRequest=latest.requestId;step=true;emit('progress',{stage:'model_step'})
      }
    }
    const r=await controller.prompt({requestId:g.requestId,sessionId:id,mode:'queue',content:[{type:'text',text}]},signal);ensure()
    if(r?.accepted!==true)throw Error('ordinary prompt denied')
    acceptedRequests.add(g.requestId)
    controlReady=true
    if(typeof onControl==='function')onControl(async amend=>{
      if(!controlReady||controlPending||!owner||typeof registerAmend!=='function'||!registerAmend(owner,amend))return false
      latest=amend;latestEnded=false;answer=null;observedStepRequest=null
      const pending=(async()=>{
        const result=await controller.prompt({requestId:amend.requestId,sessionId:id,mode:amend.mode,content:[{type:'text',text:amend.goal}]},signal)
        ensure();if(result?.accepted!==true)throw Error('ordinary amendment denied')
        acceptedRequests.add(amend.requestId)
        emit('ordinary-amend-accepted',{mode:amend.mode,priorRevision:amend.priorRevision})
        emitStep()
      })()
      controlPending=pending
      try{await pending;return true}finally{if(controlPending===pending)controlPending=null}
    })
    emit('progress',{stage:'input_accepted'})
    function observe(e){
      if(!e||!Number.isSafeInteger(e.seq)||e.seq<=last)throw Error('ordinary event denied')
      last=e.seq;const d=e.data
      if(e.type==='turn/start'){
        if(turn!==null||d?.turn===undefined)throw Error('foreign turn')
        turn=d.turn;answer=null;latestEnded=false;stepOpen=false
      }else if(e.type==='user/message'&&d?.source?.kind==='user'){
        const claimed=owner?.grants?.get(d.source.rpcId)??(d.source.rpcId===g.requestId?g:null)
        if(!claimed||seenUsers.has(d.source.rpcId)||!Array.isArray(d.content)||d.content.length!==1||d.content[0]?.type!=='text'||
          typeof d.content[0].text!=='string'||sha(d.content[0].text)!==claimed.goalHash)throw Error('foreign input')
        seenUsers.add(d.source.rpcId);matched=true
        if(stepOpen)actualStepRequests.add(d.source.rpcId)
        emitStep()
      }else if(e.type==='step/start'&&turn!==null){
        if(owner?.turns&&!owner.turns.has(turn))throw Error('unadmitted original turn')
        stepOpen=true;step=true
        if(seenUsers.has(latest.requestId))actualStepRequests.add(latest.requestId)
        emitStep()
      }else if(e.type==='step/end'){stepOpen=false}
      else if(e.type==='assistant/message'&&d?.turn===turn){
        if(!matched||!step||d.interrupted===true)throw Error('ordinary answer denied')
        if(seenUsers.has(latest.requestId)&&actualStepRequests.has(latest.requestId))answer=answerText(d.message)
      }else if(e.type==='turn/end'&&d?.turn===turn){
        if(!matched||!step||d.reason?.kind!=='completed')throw Error('ordinary unconfirmed terminal')
        turn=null;stepOpen=false;latestEnded=true
      }
    }
    while(true){
      const item=await iterator.next();ensure();if(item.done)break
      if(item.value?.type==='assistant-stream')continue
      observe(item.value?.type==='event'?item.value.event:null)
      if(!latestEnded)continue
      if(controlPending){await controlPending;ensure()}
      if(owner?.tree){
        // Original SDK completion: parent idle, join actual evolving tree,
        // then read the exact newly settled original Session suffix. The
        // first activation/turn.end is not task completion.
        while(true){
          const stable=await owner.tree.waitForStable();ensure()
          if(stable.state!=='idle'||owner.foreign)throw Error('official tree result unknown')
          for(const e of agent.session.snapshotEvents(last+1))observe(e)
          if(agent.status!=='idle'||agent.session.seq!==stable.seq)continue
          const state=await controller.state({sessionId:id},signal);ensure()
          if(!idle(state)||agent.session.seq!==stable.seq)continue
          if(!latestEnded||turn!==null||!answer||!seenUsers.has(latest.requestId))throw Error('official tree has no confirmed final answer')
          break
        }
      }else{
        if(!await knownIdle(controller,id,signal))throw Error('ordinary unconfirmed terminal')
        for(const e of agent.session.snapshotEvents(last+1))observe(e)
        if(!latestEnded||!answer||!seenUsers.has(latest.requestId))throw Error('ordinary unconfirmed terminal')
      }
      controlReady=false
      emit('ordinary-answer',{text:answer,actualTerminal:true,queueIdleKnown:true,...(navigation?{sessionTitle:navigation.complete(agent,latest)}:{})})
      completed=true;return {completed:true,id,revision:latest.revision}
    }
    throw Error('ordinary unknown terminal')
  }catch{
    // Same synchronous live Agent/Session event check and cancellation.
    // Do not cancel a successor or an unrelated manual official user turn.
    if(prompted&&agent){try{
      if(!owner?.foreign){
        // The active turn may contain more than one exact signed input
        // after steer. Do not mistake its own previous inputs for a
        // foreign turn, but never cancel an actual manual successor.
        if(owner&&agent.status==='running'&&ctx.agents.get(agent.session.id)===agent&&
          !agent.inbox.hasPending&&owner.turns.has(turn)&&turn!==null)
          agent.cancel({kind:'user'},{keepInbox:true})
        else stopExact(ctx,agent,latest,latest.goal??text,startSeq)
        if(owner?.tree)await owner.tree.retireChildren()
        const s=await controller.state({sessionId:id},AbortSignal.timeout(1000))
        const queue=s?.queue
        if(Array.isArray(queue)){
          for(const requestId of owner?.grants.keys()??[g.requestId]){
            const hits=queue.filter(x=>x.rpcId===requestId)
            if(hits.length===1&&typeof hits[0].id==='string')
              await controller.updateQueue({sessionId:id,itemId:hits[0].id,action:{kind:'remove'}})
          }
        }
      }
    }catch{}}
    return {completed:false,id:created?id:null}
  }finally{controlReady=false;try{await iterator?.return?.()}catch{}}
}
export function apply(ctx,config={}){
  const pair=process.env.DSH_KOUWEN_ORDINARY_ID,secret=process.env.DSH_KOUWEN_ORDINARY_SECRET
  if(process.platform!=='linux'||!hex(pair,32)||!hex(secret,64)||!exact(config,[]))return
  delete process.env.DSH_KOUWEN_ORDINARY_SECRET
  const runtime=process.env.XDG_RUNTIME_DIR,data=process.env.XDG_DATA_HOME
  if(!runtime||!data||!isAbsolute(runtime)||!isAbsolute(data))return
  const root=join(runtime,'kouwen-ordinary-'+pair)
  const explicitWorkspace=process.env.DSH_KOUWEN_ORDINARY_WORKSPACE
  const identity=process.env.DSH_KOUWEN_ORDINARY_WORKSPACE_IDENTITY
  const preset=process.env.DSH_KOUWEN_ORDINARY_PRESET??'chat'
  delete process.env.DSH_KOUWEN_ORDINARY_WORKSPACE;delete process.env.DSH_KOUWEN_ORDINARY_WORKSPACE_IDENTITY;delete process.env.DSH_KOUWEN_ORDINARY_PRESET
  const workspace=explicitWorkspace??join(data,'kouwen','desktop-text-workspace')
  const workspaceCurrent=()=>explicitWorkspace!==undefined?selectedWorkspace(workspace,identity):dir(workspace)
  if(!dir(root)||!workspaceCurrent()||!presetValid(preset)||explicitWorkspace===undefined&&readdirSync(workspace).length!==0)return
  let timer=null,stopped=false,speech=null,memory=null,rootModel=null,scheduleCarrier=null,rootVisual=null,desktopVisual=null,freefallProvider=null,clarificationTts=null,parallelReadyId=null
  const pairIdentity=rootIdentity(root)
  if(!pairIdentity)return
  const rootRequested=process.env.DSH_KOUWEN_ROOT_MODEL==='1';delete process.env.DSH_KOUWEN_ROOT_MODEL
  const clarificationRequested=rootRequested&&process.env.DSH_KOUWEN_ROOT_CLARIFICATION_TTS==='1';delete process.env.DSH_KOUWEN_ROOT_CLARIFICATION_TTS
  const desktopRequested=rootRequested&&process.env.DSH_KOUWEN_ROOT_DESKTOP_VISUAL==='1';delete process.env.DSH_KOUWEN_ROOT_DESKTOP_VISUAL
  const freefallRequested=desktopRequested&&process.env.DSH_KOUWEN_ROOT_FREEFALL_V1==='1';delete process.env.DSH_KOUWEN_ROOT_FREEFALL_V1
  const originalVoiceIntentRequested=freefallRequested&&process.env.DSH_KOUWEN_ROOT_FREEFALL_VOICE_INTENT_V1==='1';delete process.env.DSH_KOUWEN_ROOT_FREEFALL_VOICE_INTENT_V1
  const visualRequested=!desktopRequested&&rootRequested&&process.env.DSH_KOUWEN_ROOT_VISUAL==='1';delete process.env.DSH_KOUWEN_ROOT_VISUAL
  const scheduleRequested=rootRequested&&process.env.DSH_KOUWEN_SCHEDULE_OWNER==='1';delete process.env.DSH_KOUWEN_SCHEDULE_OWNER
  const audioEnabled=process.env.DSH_KOUWEN_ORDINARY_VOICE==='1'
  delete process.env.DSH_KOUWEN_ORDINARY_VOICE
  const memoryRequested=process.env.DSH_KOUWEN_ORDINARY_MEMORY==='1';delete process.env.DSH_KOUWEN_ORDINARY_MEMORY
  let navigation=null
  const ownerCurrent=()=>!stopped&&rootIdentity(root)===pairIdentity&&workspaceCurrent()
  const taskOwners=installOrdinaryTaskOwners(ctx,workspaceCurrent)
  const lanes=createOrdinaryParallelRegistry({verify:g=>verifyOrdinaryGrant(g,secret),
    verifyAmend:g=>verifyOrdinaryAmendment(g,secret),ownerCurrent})
  const active=new Map()
  function liveLane(lane){
    if(!ownerCurrent()||active.get(lane.t.grant.taskId)!==lane||!lanes.current(lane.t)||socketIdentity(lane.path)!==lane.socketId)return false
    const info=readGrantInfo(root,secret,lane.name)
    return !!info&&info.id===lane.grantId&&JSON.stringify(info.grant)===JSON.stringify(lane.t.grant)
  }
  async function run(lane){
    const {t,path}=lane,g=t.grant,c=t.controller
    let socket=null,owner=null,controlHandler=null,controlOff=null,result=null
    const sendWire=fields=>{
      if(!socket||socket.destroyed||!liveLane(lane))return false
      const b=Buffer.from(JSON.stringify({taskId:t.latest.taskId,revision:t.latest.revision,requestId:t.latest.requestId,...fields})+'\n')
      if(b.length>FRAME_BYTES)return false;socket.write(b);return true
    }
    const send=fields=>liveLane(lane)&&lanes.observe(t,fields)&&sendWire(fields)
    async function claimVoice(ref,hash){
      lane.voicePending=true
      try{
        if(!speech||!liveLane(lane))return false
        const end=performance.now()+2000
        let claimed=speech.claim(ref,hash)
        while(claimed===null&&liveLane(lane)&&performance.now()<end){
          await new Promise(r=>setTimeout(r,20));claimed=speech.claim(ref,hash)
        }
        return claimed===true&&liveLane(lane)
      }finally{lane.voicePending=false}
    }
    try{
      if(!liveLane(lane))throw Error('ordinary lane retired')
      socket=createConnection({path})
      socket.on('error',()=>c.abort());socket.once('close',()=>c.abort())
      await once(socket,'connect',{signal:c.signal})
      const read=one(socket,c.signal)
      if(!sendWire({kind:'ordinary-ready',nonce:g.nonce,proof:mac(secret,['kouwen-ordinary-task-ready-v1',g.nonce,g.taskId,g.revision,g.requestId])}))throw Error()
      const v=await read
      if(!liveLane(lane)||!exact(v,['kind','nonce','taskId','revision','requestId','goal'])||v.kind!=='ordinary-goal'||F.slice(0,4).some(k=>v[k]!==g[k])||typeof v.goal!=='string'||!v.goal.trim()||v.goal.trim()!==v.goal||sha(v.goal)!==g.goalHash||Buffer.byteLength(v.goal)>8000)throw Error()
      controlOff=listenOrdinaryAmendments(socket,c.signal,async frame=>{
        const amend=lanes.canAmend(t,frame)
        if(!liveLane(lane)||!amend||!controlHandler||amend.sessionId!==owner?.agent?.session?.id||
          !rootModel?.claimExecution({...amend.rootExecution,goalHash:amend.goalHash},amend.mode==='steer'?'revise':'continue'))return false
        if(amend.source==='voice'&&!await claimVoice(amend.speech,amend.rootExecution.inputHash))return false
        return liveLane(lane)&&controlHandler(amend)
      },()=>c.abort())
      if(g.rootExecution&&!rootModel?.claimExecution({...g.rootExecution,goalHash:g.goalHash}))throw Error('root proposal not current')
      if(g.source==='voice'&&!await claimVoice(g.speech,g.rootExecution?.inputHash??g.goalHash))throw Error('ordinary speech not current')
      lane.voicePending=false
      if(!liveLane(lane))throw Error('ordinary scope retired')
      // Only this same ongoing or completed local task may own this Session;
      // the parallel registry already validated a continuation. The real
      // original ordinaryTurn remains the executor and evidence source.
      navigation?.begin(g)
      result=await ordinaryTurn(ctx,{g,text:v.goal,workspace,preset,resumeSession:g.sessionId,signal:c.signal,send,guard:()=>liveLane(lane),
        memory,navigation:navigation?{complete:(a,g2)=>liveLane(lane)&&g2.taskId===t.latest.taskId&&g2.revision===t.latest.revision&&g2.requestId===t.latest.requestId?navigation.complete(a,g2):null}:null,onControl:fn=>{controlHandler=fn},
        registerAmend:(a,g2)=>lanes.amend(t,g2,()=>taskOwners.registerAmend(a,g2)),
        selectAgent:(agent,actualPreset)=>owner=taskOwners.open(agent,actualPreset,g,c.signal)})
      if(!result.completed&&!c.signal.aborted)sendWire({kind:'unconfirmed',sessionId:result.id,actualTerminal:false})
    }catch{}finally{
      controlOff?.()
      const known=lanes.finish(t,result)
      if(owner)taskOwners.retire(owner,{known})
      lane.voicePending=false
      if(active.get(g.taskId)===lane)active.delete(g.taskId)
      if(socket&&!socket.destroyed){const done=once(socket,'finish',{signal:AbortSignal.timeout(1000)}).catch(()=>{});socket.end();await done;socket.destroy()}
    }
  }
  function parallelReady(){
    try{const p=join(root,'ordinary-parallel-ready.json'),s=lstatSync(p,{bigint:true})
      return parallelReadyId!==null&&s.isFile()&&s.uid===BigInt(process.getuid())&&s.nlink===1n&&
        (s.mode&0o777n)===0o600n&&ident(s)===parallelReadyId
    }catch{return false}
  }
  function poll(){
    rootModel?.poll();rootVisual?.poll();desktopVisual?.poll();freefallProvider?.poll();scheduleCarrier?.poll();clarificationTts?.poll()
    // Preserve legacy single pathname for the existing main task. Additional
    // authorized independent tasks use exclusive deterministic per-task paths.
    const candidate=ownerCurrent()?discoverOrdinaryLanes(root,secret,{parallel:parallelReady()}):[]
    // Complete upstream ASR and consume its exact receipt before allowing a
    // newer utterance to replace it. Running DSH work is not a mic lock.
    advanceOrdinaryLanes({lanes,active,candidates:candidate,ownerCurrent,liveLane,run,speechPoll:()=>speech?.poll()})
  }
  async function start(){
    if(stopped||timer!==null)return
    if(memoryRequested){
      let memoryReady=false
      try{
        const mod=originalNormalMemoryModule(ctx)
        if(mod)memory=await connectNormalMemory(ctx,mod,{verify:g=>verifyOrdinaryGrant(g,secret),
          currentGrant:g=>{const lane=active.get(g.taskId);return !!lane&&liveLane(lane)&&JSON.stringify(lane.t.grant)===JSON.stringify(g)},
          ownerCurrent:()=>!stopped&&dir(root)&&workspaceCurrent()})
        memoryReady=memory!==null
        // If the exact loaded classifier is present but its private
        // selected connector is unavailable, never silently send a
        // recognized explicit local-memory request to the model.
        if(mod&&!memory)memory={classify:t=>mod.ns.classifyNormalMemory(t),
          run:async()=>({status:'not_admitted'}),close:async()=>{}}
      }catch{memory=null} // optional memory cannot lock ordinary text or voice
      if(stopped){await memory?.close();return}
      try{writeFileSync(join(root,'ordinary-memory-ready.json'),JSON.stringify({kind:'ordinary-memory-ready',ready:memoryReady,
        proof:mac(secret,['kouwen-ordinary-memory-ready-v1',basename(root),memoryReady])}),{flag:'wx',mode:0o600})}catch{}
    }
    try{writeFileSync(join(root,'ordinary-ready.json'),JSON.stringify({kind:'ordinary-ready',proof:mac(secret,['kouwen-ordinary-ready-v1',basename(root)])}),{flag:'wx',mode:0o600})}catch{return}
    navigation=startOrdinaryNavigation(ctx,{root,secret,ownerCurrent:()=>!stopped&&dir(root)&&workspaceCurrent()&&ordinaryPairReady(root,secret)})
    if(rootRequested)rootModel=startIndependentRootModelCarrier(ctx,{root,secret,webEnabled:process.env.DSH_KOUWEN_ROOT_WEB==='1',clarificationEnabled:clarificationRequested,ownerCurrent:()=>!stopped&&dir(root)&&workspaceCurrent()})
    if(clarificationRequested&&rootModel)try{clarificationTts=startRootClarificationTtsCarrier(ctx,{root,secret,
      ownerCurrent:()=>ownerCurrent()&&rootModel!==null&&ordinaryPairReady(root,secret),
      claimClarification:r=>rootModel.claimClarification(r)})}catch{}
    if(rootModel&&ownerCurrent()){
      const p=join(root,'ordinary-parallel-ready.json')
      try{writeFileSync(p,JSON.stringify({kind:'ordinary-parallel-ready',proof:mac(secret,['kouwen-ordinary-parallel-ready-v1',basename(root)])}),{flag:'wx',mode:0o600})
        parallelReadyId=ident(lstatSync(p,{bigint:true}))}catch{}
    }
    if(visualRequested&&rootModel)try{rootVisual=startIndependentRootVisualCarrier(ctx,{root,secret,
      ownerCurrent:()=>!stopped&&dir(root)&&workspaceCurrent()&&rootModel!==null,
      claimVisual:g=>rootModel.claimVisual(g)})}catch{}
    if(freefallRequested&&rootModel)try{freefallProvider=startFreefallProviderCarrier(ctx,{root,secret,
      ownerCurrent:()=>!stopped&&dir(root)&&workspaceCurrent()&&rootModel!==null,
      claimSession:g=>rootModel.claimFreefallDesktopSession(g),
      claimDirect:createDirectFreefallClaim(
        ()=>!stopped&&dir(root)&&workspaceCurrent()&&rootModel!==null&&ordinaryPairReady(root,secret),
        ()=>speech)})}catch{}
    if(desktopRequested&&!freefallRequested&&rootModel)try{desktopVisual=startIndependentRootDesktopVisualCarrier(ctx,{root,secret,
      ownerCurrent:()=>!stopped&&dir(root)&&workspaceCurrent()&&rootModel!==null,
      claimDesktopVisual:g=>rootModel.claimDesktopVisual(g)})}catch{}
    if(scheduleRequested&&rootModel)try{scheduleCarrier=ctx.get('kouwenDotSchedule')?.connectOwner({
      root,secret,workspace,ownerCurrent:()=>!stopped&&dir(root)&&workspaceCurrent()&&rootModel!==null})}catch{}
    timer=setInterval(poll,100);poll()
    // Source checkout has no extra installed files; the deterministic
    // package copies the exact shared original companion speech modules.
    if(audioEnabled)void import('./ordinary-speech.mjs').then(m=>{
      if(stopped||!dir(root))return
      speech=m.startOrdinarySpeech(ctx,{root,secret,ownerCurrent:()=>!stopped&&dir(root)&&workspaceCurrent(),originalVoiceIntent:originalVoiceIntentRequested})
      speech.poll()
    }).catch(()=>{}) // No verified native speech row means voice stays unavailable.
  }
  const stopReady=ctx.appReady.onReady(()=>void start())
  ctx.effect(()=>()=>{stopped=true;clearInterval(timer);lanes.close();active.clear();try{const p=join(root,'ordinary-parallel-ready.json');if(parallelReadyId&&rootIdentity(root)===pairIdentity&&ident(lstatSync(p,{bigint:true}))===parallelReadyId)unlinkSync(p)}catch{};speech?.close();rootVisual?.close();desktopVisual?.close();freefallProvider?.close();clarificationTts?.close();rootModel?.close();scheduleCarrier?.close();stopReady?.();void memory?.close();taskOwners.close();navigation?.close();for(const file of ["ordinary-ready.json","ordinary-memory-ready.json"])try{unlinkSync(join(root,file))}catch{}})
}
