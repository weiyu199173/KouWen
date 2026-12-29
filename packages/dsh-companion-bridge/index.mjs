// MIT. Official DSH owns the Agent, provider, credentials and workbench.
// Loaded without side effects unless exact per-launch pairing is present.
import {openSync,closeSync,readSync,fstatSync,lstatSync,realpathSync,readdirSync,constants,watch} from 'node:fs'
import {join,isAbsolute} from 'node:path'
import {createConnection} from 'node:net'
import {networkInterfaces} from 'node:os'
import {randomUUID} from 'node:crypto'
import {once} from 'node:events'
import {signedGrant,readyProof,goal,leaseFor,addLease,live,retire,settle,streamAllowed,actualText,exact,PROVIDER,MODEL,PRESET,REQUEST_GATE_CODES,STREAM_GATE_CODES} from './contract.mjs'
import {installWireFence} from './wire-fence.mjs'
import {createNativeOwnerLane,readOwnerGrant} from './native-owner-bridge.mjs'
import {workspaceWitness} from './workspace-scope.mjs'
import {readSpeechGrant,publishSpeechProviderStatus,readListeningSpeechGrant,publishListeningSpeechStatus,readNativeListeningGrant,publishNativeListeningStatus} from './speech-contract.mjs'
import {runSpeechChannel,runListeningSpeechChannel,runNativeListeningSpeechChannel,createListeningSpeechLane} from './speech-bridge.mjs'
import {loadOfficialSpeechServices,transcribeApprovedOfficialSpeech,transcribeOwnedSpeechFixture,describeNativeListeningRecipient} from './speech-provider.mjs'

export const name='kouwen-companion-bridge'
export const inject=['appReady','sessionController','workspaceRegistry','agents','llm','tools','deepseekAuth','deepseekLlmApiExtensions']
const REAL_URL='https://api.deepseek.com/anthropic/v1/messages'
export const DIAGNOSTIC_STAGES=Object.freeze([
  'goal_decode','workspace_validate','workspace_create','workspace_identity',
  'session_create','created_session_id','created_workspace_membership','created_preset',
  'agent_resolve','agent_identity','model_select','session_list','follow_open',
  'follow_identity','session_publish','route_recheck','prompt_dispatch','prompt_receipt',
  'observe_events','terminal_idle','answer_publish'])
export function diagnosticFacts(stage,terminal,promptInvoked,promptAccepted,lease,fenceIntact){
  if(!DIAGNOSTIC_STAGES.includes(stage)||typeof terminal!=='boolean'||
     typeof promptInvoked!=='boolean'||typeof promptAccepted!=='boolean'||
     typeof fenceIntact!=='boolean'||promptAccepted&&!promptInvoked)throw Error('KOUWEN_DIAGNOSTIC_DENIED')
  const count=k=>lease===null?0:lease[k]
  const preparedRequests=count('prepared'),llmStreams=count('streamed'),
    preparedWire=count('wirePrepared'),ownedPostAttempts=count('posts')
  if(![preparedRequests,llmStreams,preparedWire,ownedPostAttempts].every(x=>x===0||x===1)||
     ownedPostAttempts>preparedWire||preparedWire>llmStreams||llmStreams>preparedRequests||
     !promptInvoked&&(preparedRequests||llmStreams||preparedWire||ownedPostAttempts))throw Error('KOUWEN_DIAGNOSTIC_DENIED')
  const requestGate=lease?.requestGate??'not_reached',streamGate=lease?.streamGate??'not_reached'
  if(!REQUEST_GATE_CODES.includes(requestGate)||!STREAM_GATE_CODES.includes(streamGate))throw Error('KOUWEN_DIAGNOSTIC_DENIED')
  return {kind:'diagnostic',stage,terminal,promptInvoked,promptAccepted,
    preparedRequests,llmStreams,preparedWire,ownedPostAttempts,fenceIntact,requestGate,streamGate}
}
const privateDir=p=>{try{const s=lstatSync(p);return realpathSync(p)===p&&s.isDirectory()&&!s.isSymbolicLink()&&s.uid===process.getuid()&&(s.mode&0o777)===0o700}catch{return false}}
const socketOwned=p=>{try{const s=lstatSync(p);return s.isSocket()&&s.uid===process.getuid()&&(s.mode&0o777)===0o600}catch{return false}}
// Notifications are only wakeups, not grants. Existing poll() always
// rechecks the private directory/socket, signed grant and nonce consumption.
// Keep the old timer for dropped watch events or unsupported filesystems.
const grantNames=new Set(['grant.json','speech-grant.json','bridge.sock','speech.sock',
  'listening-speech-grant.json','listening-speech-grant.tmp','listening-speech.sock'])
export function watchGrantPublication(root,poll,{fallbackMs=500,names=grantNames}={}){
  let closed=false,queued=false,watcher=null
  const wake=()=>{
    if(closed||queued)return
    queued=true
    queueMicrotask(()=>{queued=false;if(!closed)poll()})
  }
  const closeWatcher=()=>{if(watcher!==null){watcher.close();watcher=null}}
  if(privateDir(root)){
    try{
      watcher=watch(root,{persistent:false},(_event,file)=>{
        if(file==null||names.has(file.toString()))wake()
      })
      watcher.on('error',closeWatcher)
    }catch{closeWatcher()}
  }
  const fallback=setInterval(wake,fallbackMs)
  wake()
  return ()=>{if(!closed){closed=true;clearInterval(fallback);closeWatcher()}}
}

function readArm(root,secret){
  let fd
  try{
    fd=openSync(join(root,'grant.json'),constants.O_RDONLY|constants.O_NOFOLLOW)
    const s=fstatSync(fd)
    if(!s.isFile()||s.uid!==process.getuid()||s.nlink!==1||(s.mode&0o777)!==0o600||s.size>2048)return null
    const buffer=Buffer.alloc(2049),n=readSync(fd,buffer,0,buffer.length,0)
    if(n!==s.size||n>2048)return null
    const text=buffer.subarray(0,n).toString('utf8').trim()
    const parsed=JSON.parse(text)
    return JSON.stringify(parsed)===text?signedGrant(parsed,secret):null
  }catch{return null}finally{if(fd!==undefined)closeSync(fd)}
}
function consume(root,g){
  try{const fd=openSync(join(root,'used-'+g.nonce),constants.O_WRONLY|constants.O_CREAT|constants.O_EXCL|constants.O_NOFOLLOW,0o600);closeSync(fd);return true}catch{return false}
}
function onlyLoopback(){
  const all=networkInterfaces()
  return Object.keys(all).length===1&&Object.values(all).flat().every(x=>x.internal===true)
}
export function routeChecker(ctx,fixtureOrigin){
  const destination=fixtureOrigin?fixtureOrigin+'/v1/messages':REAL_URL
  return async()=>{
    try{
      if(ctx.deepseekAuth.routeKind(PROVIDER)!=='api-key')return false
      const candidates=ctx.deepseekAuth.candidates({consumer:name,accepts:['api-key'],billing:'api-key',destination:{url:destination}})
      // Metadata/status only. Never call resolve(), authorize() or export Key.
      return Array.isArray(candidates)&&candidates.length===1&&candidates[0].kind==='api-key'&&
        candidates[0].endpoint===destination&&!('unresolved' in candidates[0])&&await candidates[0].configured()===true
    }catch{return false}
  }
}
function readOne(socket,signal){
  return new Promise((resolve,reject)=>{
    let bytes=Buffer.alloc(0)
    const clear=()=>{socket.off('data',onData);socket.off('close',closed);signal.removeEventListener('abort',closed)}
    const fail=()=>{clear();reject(Error('KOUWEN_PRIVATE_INPUT_DENIED'))}
    const closed=()=>fail()
    const onData=chunk=>{
      if(bytes.length+chunk.length>16384)return fail()
      bytes=Buffer.concat([bytes,chunk])
      const end=bytes.indexOf(10)
      if(end<0)return
      if(end!==bytes.length-1)return fail()
      clear()
      try{
        const text=bytes.subarray(0,end).toString('utf8'),parsed=JSON.parse(text)
        if(JSON.stringify(parsed)!==text)throw Error('KOUWEN_PRIVATE_INPUT_DENIED')
        resolve(parsed)
      }catch{reject(Error('KOUWEN_PRIVATE_INPUT_DENIED'))}
    }
    socket.on('data',onData);socket.once('close',closed);signal.addEventListener('abort',closed,{once:true})
    if(signal.aborted)fail()
  })
}
const idle=state=>state?.active===true&&state.running===false&&Array.isArray(state.queue)&&state.queue.length===0&&
  Array.isArray(state.pendingInput)&&state.pendingInput.length===0
export async function waitOwnIdle(controller,sessionId,signal){
  // Actual app emits durable turn/end before its outer loop becomes idle.
  // Observe only the exact active session; an inactive/null queue is unknown.
  const stop=AbortSignal.any([signal,AbortSignal.timeout(2500)])
  while(!stop.aborted){
    try{if(idle(await controller.state({sessionId},stop))&&!stop.aborted)return true}catch{return false}
    await new Promise(resolve=>setTimeout(resolve,50))
  }
  return false
}

// A private D-only pair is independent of old text/voice/first transport.
// No wire/LLM/tool hooks, speech service/status or historical fixed goal.
// Only the original signed owner lane may observe or delegate professional D.
function applyDOnly(ctx,root,secret,reviewedScope){
  let stopped=false,stopGrantWake=null
  const lane=createNativeOwnerLane(ctx,null,{secret,dOnly:true,reviewedScope,
    consume:g=>privateDir(root)&&consume(root,g),wake:()=>poll()})
  function poll(){
    if(stopped||!privateDir(root)||lane.busy())return
    const path=join(root,'bridge.sock')
    if(!socketOwned(path))return
    const g=readOwnerGrant(join(root,'grant.json'),secret)
    if(g)lane.accept(g,path)
  }
  for(const event of ['loader/volatile-update','llm/adapters-updated','credentials/reference-updated',
    'credentials/record-updated','loader/partial-dispose','deepseek-account/signed-out'])
    ctx.on(event,()=>lane.revoke(),{global:true})
  const cancelReady=ctx.appReady.onReady(()=>{
    if(stopped||stopGrantWake!==null)return
    stopGrantWake=watchGrantPublication(root,poll,{names:new Set(['grant.json','bridge.sock'])})
  })
  ctx.effect(()=>()=>{stopped=true;stopGrantWake?.();lane.close();cancelReady?.()})
}

export function apply(ctx,config={}){
  if(process.platform!=='linux'||typeof process.getuid!=='function')return
  if(!exact(config,[])&&!exact(config,['fixtureOrigin']))return
  const fixtureOrigin=config.fixtureOrigin
  if(fixtureOrigin!==undefined&&(!(typeof fixtureOrigin==='string'&&/^http:\/\/127\.0\.0\.1:[1-9][0-9]{0,4}$/.test(fixtureOrigin))||
      Number(fixtureOrigin.split(':').at(-1))>65535||process.env.DEEPSEEK_API_KEY!=='offline-fixture'||!onlyLoopback()))return
  const runtime=process.env.XDG_RUNTIME_DIR
  const data=process.env.XDG_DATA_HOME||(process.env.HOME?join(process.env.HOME,'.local','share'):null)
  if(typeof runtime!=='string'||!isAbsolute(runtime)||typeof data!=='string'||!isAbsolute(data))return
  const pairId=process.env.DSH_KOUWEN_PAIR_ID,secret=process.env.DSH_KOUWEN_PAIR_SECRET
  // An explicitly launched original native Host and its once-selected
  // official Desktop share this per-launch capability. Neither is a Key.
  // Default normal app launches have no capability and never poll a grant.
  if(!(/^[a-f0-9]{32}$/.test(pairId??''))||!(/^[a-f0-9]{64}$/.test(secret??'')))return
  delete process.env.DSH_KOUWEN_PAIR_SECRET
  // Only a separately confirmed native voice preview selects the private
  // speech-before-task stage; old ordinary and unpaired apps are unchanged.
  const voicePreview=process.env.DSH_KOUWEN_VOICE_PREVIEW==='1'
  // This separate repeatable transcript-only path is a synthetic fixture
  // until the real continuous native scope and provider permission exist.
  const listeningPreview=process.env.DSH_KOUWEN_LISTENING_PREVIEW==='1'
  // Explicit private installed launcher mode, never an ordinary pairing,
  // fixture origin or old voice-before-task path.
  const nativeListening=process.env.DSH_KOUWEN_NATIVE_LISTENING==='1'
  const dOnlyMode=process.env.DSH_KOUWEN_NATIVE_D_ONLY
  const dOnlyScope=process.env.DSH_KOUWEN_D_SCOPE_SHA256
  if(dOnlyMode!==undefined||dOnlyScope!==undefined){
    // No ambiguous mode or downgrade to old paired dispatch. Even an
    // inactive legacy flag is rejected rather than silently interpreted.
    if(dOnlyMode!=='1'||fixtureOrigin!==undefined||
       dOnlyScope!==undefined&&!/^[a-f0-9]{64}$/.test(dOnlyScope)||
       ['DSH_KOUWEN_VOICE_PREVIEW','DSH_KOUWEN_LISTENING_PREVIEW',
        'DSH_KOUWEN_NATIVE_LISTENING','DSH_KOUWEN_DIRECT_FIRST'].some(k=>process.env[k]!==undefined))return
    delete process.env.DSH_KOUWEN_D_SCOPE_SHA256
    return applyDOnly(ctx,join(runtime,'kouwen-dsh-'+pairId),secret,dOnlyScope??null)
  }
  if((listeningPreview&&(voicePreview||fixtureOrigin===undefined||nativeListening))||
     (nativeListening&&(voicePreview||fixtureOrigin!==undefined)))return
  const root=join(runtime,'kouwen-dsh-'+pairId),workspace=join(data,'kouwen','desktop-text-workspace')
  let fence
  try{fence=installWireFence(ctx,fixtureOrigin?fixtureOrigin+'/v1/messages':REAL_URL)}catch{return}
  const route=routeChecker(ctx,fixtureOrigin)
  const checkRoute=async()=>fence.intact()&&await route()&&fence.intact()
  let stopGrantWake=null,active=null,stopped=false,unknown=false,spent=false,speechSpent=false,speechHash=null,speechServices=null,speechReady=false
  let listeningReady=false,listeningServices=null,nativeRecipient=null,nativeReadiness=null
  const nativeOwnerLane=nativeListening?createNativeOwnerLane(ctx,fence,{secret,consume:g=>consume(root,g),wake:()=>poll(),
    directFirst:process.env.DSH_KOUWEN_DIRECT_FIRST==='1'}):null
  const listeningLane=(listeningPreview||nativeListening)?createListeningSpeechLane({
    consume:g=>consume(root,g),wake:()=>poll(),
    run:async(g,path,controller)=>{
      const services=loadOfficialSpeechServices(ctx);listeningServices=services
      if(controller.signal.aborted||stopped||!listeningReady)throw Error('KOUWEN_LISTENING_DENIED')
      // Exact loaded official ASR service, no Agent, Session, copied Key
      // or alternate HTTP client. Real and synthetic domains cannot mix.
      if(nativeListening){
        const recipient=await describeNativeListeningRecipient(services,controller.signal)
        if(!nativeRecipient||recipient.configuration!==nativeRecipient.configuration||
           g.receiverConfiguration!==recipient.configuration||controller.signal.aborted)throw Error('KOUWEN_NATIVE_LISTENING_DENIED')
        await runNativeListeningSpeechChannel(g,secret,path,controller,
          scope=>transcribeApprovedOfficialSpeech(services,scope))
      }else{
        await runListeningSpeechChannel(g,secret,path,controller,
          scope=>transcribeOwnedSpeechFixture(services,scope,fixtureOrigin))
      }
    }
  }):null
  const retireListening=()=>{
    if(!listeningLane)return
    listeningReady=false;nativeRecipient=null;nativeReadiness?.abort();listeningLane.revoke()
    try{if(privateDir(root))nativeListening?publishNativeListeningStatus(root,secret,null):publishListeningSpeechStatus(root,secret,false)}catch{}
  }
  const revoke=()=>{
    retireListening();nativeOwnerLane?.revoke()
    if(voicePreview&&speechSpent){speechHash=null;unknown=true}
    if(active){retire(active.lease);active.controller.abort()}
  }
  // Non-secret change observation is not an atomic HTTP/destination proof.
  for(const event of ['loader/volatile-update','llm/adapters-updated','credentials/reference-updated','credentials/record-updated'])
    ctx.on(event,()=>revoke(),{global:true})
  if(voicePreview)ctx.on('loader/partial-dispose',entry=>{
    if(speechServices&&(entry===speechServices.providerEntry||!speechServices.providerCurrent()))revoke()
  },{global:true})
  if(nativeOwnerLane){
    ctx.on('loader/partial-dispose',()=>nativeOwnerLane.revoke(),{global:true})
    // Account sign-out is an actual provider lifecycle event. Retire the
    // exact pending local witness, not another professional Session.
    ctx.on('deepseek-account/signed-out',()=>nativeOwnerLane.revoke(),{global:true})
  }
  if(listeningPreview||nativeListening)ctx.on('loader/partial-dispose',entry=>{
    if(listeningServices&&(entry===listeningServices.providerEntry||!listeningServices.providerCurrent()))retireListening()
  },{global:true})
  ctx.on('llm/stream',(req,next)=>{
    const l=leaseFor(req?.sessionId)
    return l?fence.dispatch(l,req,next):next()
  },{global:true,prepend:true})
  ctx.on('tools/pre-execute',(exec,next)=>leaseFor(exec?.agent?.session?.id)?
    {kind:'deny',reason:'KOUWEN_TEXT_ONLY'}:next(),{global:true,prepend:true})
  ctx.on('agent/request-finish',(event,next)=>leaseFor(event?.agent?.session?.id)?undefined:next(),{global:true,prepend:true})

  async function cancelOwn(l){
    if(!l?.accepted||l.terminal)return false
    try{
      const state=await ctx.sessionController.state({sessionId:l.id},AbortSignal.timeout(2500))
      if(!Array.isArray(state?.queue))return false
      const matches=state.queue.filter(x=>x.rpcId===l.grant.requestId)
      if(matches.length===1&&typeof matches[0].id==='string')
        await ctx.sessionController.updateQueue({sessionId:l.id,itemId:matches[0].id,action:{kind:'remove'}})
      else if(matches.length!==0)return false
      // Public cancel(sessionId) has no exact active-turn CAS. A manually
      // entered official prompt could succeed the old turn between checks;
      // this preview never issues that broad cancel in a persistent app.
      // Original local veto is immediate; one already-sent service request
      // may still finish. Ask the user to stop the visible official task if
      // necessary. A queue-remove receipt is not a confirmed remote stop.
      return false
    }catch{return false}
  }

  async function run(g,path){
    const controller=new AbortController()
    const timeout=setTimeout(()=>{retire(active?.lease);controller.abort()},Math.max(1,g.expiresAtMs-Date.now()))
    let socket=null,l=null,iterator=null,scopeWitness=null,completed=false,stage="goal_decode",promptInvoked=false,promptAccepted=false
    active={controller,lease:null}
    const send=fields=>{
      if(!socket||socket.destroyed)return false
      const b=Buffer.from(JSON.stringify({taskId:g.taskId,revision:g.revision,requestId:g.requestId,...fields})+'\n')
      return b.length<=24576&&socket.write(b)===true
    }
    const guard=()=>{if(!l||!live(l)||controller.signal.aborted||scopeWitness!==null&&!scopeWitness.current())throw Error('KOUWEN_RETIRED')}
    const record=(next,terminal=false)=>{
      stage=next
      return send(diagnosticFacts(stage,terminal,promptInvoked,promptAccepted,l,fence.intact()))
    }
    const checkpoint=next=>{
      if(!record(next))throw Error('KOUWEN_CHANNEL_DENIED')
    }
    try{
      if(!await checkRoute()||controller.signal.aborted)throw Error('KOUWEN_ROUTE_DENIED')
      socket=createConnection({path})
      socket.on('error',()=>{retire(l);controller.abort()})
      socket.once('close',()=>{retire(l);controller.abort()})
      await once(socket,'connect',{signal:controller.signal})
      const read=readOne(socket,controller.signal)
      if(!send({kind:'ready',nonce:g.nonce,proof:readyProof(secret,g),protocol:'kouwen-text-v2'}))throw Error('KOUWEN_CHANNEL_DENIED')
      // The ready proof stays the first private envelope; after the exact
      // text is read, subsequent diagnostic envelopes contain enum/counts only.
      const text=goal(g,await read)
      if(stopped||text===null||controller.signal.aborted)throw Error('KOUWEN_GOAL_DENIED')
      socket.on('data',()=>{retire(l);controller.abort()})
      checkpoint('workspace_validate')
      if(!privateDir(workspace)||readdirSync(workspace).length!==0)throw Error('KOUWEN_WORKSPACE_DENIED')
      const id='session-'+randomUUID().replaceAll('-','')
      l=addLease(id,g,text,async()=>scopeWitness?.current()===true&&await checkRoute()&&scopeWitness.current());l.signal=controller.signal;active.lease=l
      guard()
      checkpoint('workspace_create')
      const w=await ctx.workspaceRegistry.create(workspace);guard()
      checkpoint('workspace_identity')
      scopeWitness=w&&workspaceWitness(ctx.workspaceRegistry,w.id,workspace)
      if(!scopeWitness||!scopeWitness.current())throw Error('KOUWEN_WORKSPACE_DENIED')
      checkpoint('session_create')
      const created=await ctx.sessionController.create({workspaceId:w.id,sessionId:id,agentPreset:PRESET});guard()
      checkpoint('created_session_id')
      if(created?.sessionId!==id)throw Error('KOUWEN_SESSION_DENIED')
      checkpoint('created_workspace_membership')
      if(!scopeWitness.current()||!Array.isArray(w.sessionIds)||!w.sessionIds.includes(id))throw Error('KOUWEN_SESSION_DENIED')
      checkpoint('created_preset')
      if(created.agentPreset!==PRESET)throw Error('KOUWEN_SESSION_DENIED')
      // Official selectModel also saves a global default. Select through the
      // exact actual live Agent without changing unrelated user preferences.
      checkpoint('agent_resolve')
      // Verified public controller receiver (not core AgentRegistry).
      const found=await ctx.sessionController.resolveAgent(id);guard()
      checkpoint('agent_identity')
      if(!found?.agent||found.agent.session.id!==id)throw Error('KOUWEN_SESSION_DENIED')
      checkpoint('model_select')
      found.agent.model.select({provider:PROVIDER,model:MODEL,reasoningEffort:'off'})
      checkpoint('session_list')
      const listed=await ctx.sessionController.list({},controller.signal);guard()
      if(listed.items.filter(x=>x.sessionId===id).length!==1)throw Error('KOUWEN_SESSION_DENIED')
      checkpoint('follow_open')
      iterator=ctx.sessionController.follow({address:{kind:'session',sessionId:id},activate:false},controller.signal)[Symbol.asyncIterator]()
      const opening=await iterator.next();guard()
      checkpoint('follow_identity')
      if(opening.done||opening.value?.type!=='snapshot'||opening.value.header?.id!==id||
          !Number.isSafeInteger(opening.value.cursor))throw Error('KOUWEN_SESSION_DENIED')
      l.ready=true
      checkpoint('session_publish')
      if(!send({kind:'session',sessionId:id}))throw Error('KOUWEN_CHANNEL_DENIED')
      checkpoint('route_recheck')
      guard();if(!await checkRoute())throw Error('KOUWEN_ROUTE_DENIED')
      checkpoint('prompt_dispatch')
      guard();l.accepted=true;promptInvoked=true
      const receipt=await ctx.sessionController.prompt({requestId:g.requestId,sessionId:id,mode:'queue',
        content:[{type:'text',text}]},controller.signal)
      promptAccepted=receipt?.accepted===true
      checkpoint('prompt_receipt')
      if(!promptAccepted)throw Error('KOUWEN_PROMPT_DENIED')
      guard()
      checkpoint('observe_events')
      if(!send({kind:'progress',sessionId:id,stage:'input_accepted'}))throw Error('KOUWEN_CHANNEL_DENIED')
      let last=opening.value.cursor,answer=null,step=false
      for(let i=0;i<256;i++){
        const item=await iterator.next();guard();if(item.done)break
        if(item.value?.type==='assistant-stream')continue
        const e=item.value?.type==='event'?item.value.event:null
        if(!e||!Number.isSafeInteger(e.seq)||e.seq<=last)throw Error('KOUWEN_EVENT_DENIED')
        last=e.seq;const d=e.data
        if(e.type==='turn/start'){
          if(l.turn!==null||d?.turn===undefined){l.foreign=true;throw Error('KOUWEN_TURN_DENIED')}
          l.turn=d.turn
        }else if(e.type==='user/message'){
          if(l.matched||d?.source?.kind!=='user'||d.source.rpcId!==g.requestId||
            !Array.isArray(d.content)||d.content.length!==1||d.content[0]?.type!=='text'||d.content[0].text!==text){
            l.foreign=true;throw Error('KOUWEN_INPUT_DENIED')
          }
          l.matched=true
        }else if(e.type==='step/start'&&l.turn!==null){
          if(step)throw Error('KOUWEN_SECOND_STEP_DENIED')
          step=true
          if(!send({kind:'progress',sessionId:id,stage:'model_step'}))throw Error('KOUWEN_CHANNEL_DENIED')
        }else if(e.type==='llm/retry'||e.type==='llm/retry-started'){
          throw Error('KOUWEN_RETRY_DENIED')
        }else if(e.type==='assistant/message'&&d?.turn===l.turn){
          if(!l.matched||!step||answer!==null||d.interrupted===true)throw Error('KOUWEN_ANSWER_DENIED')
          answer=actualText(d.message)
          if(answer===null)throw Error('KOUWEN_ANSWER_DENIED')
        }else if(e.type==='turn/end'&&d?.turn===l.turn){
          if(!l.matched||!step||answer===null||l.prepared!==1||l.streamed!==1||l.posts!==1||l.wirePrepared!==1||d.reason?.kind!=='completed')
            throw Error('KOUWEN_TERMINAL_DENIED')
          checkpoint('terminal_idle')
          guard();settle(l)
          const known=await waitOwnIdle(ctx.sessionController,id,controller.signal)
          if(controller.signal.aborted)throw Error('KOUWEN_RETIRED')
          checkpoint('answer_publish')
          if(!send({kind:'answer',sessionId:id,text:answer,actualTerminal:true,queueIdleKnown:known,modelPosts:l.posts}))
            throw Error('KOUWEN_CHANNEL_DENIED')
          completed=true
          if(!known)unknown=true
          return
        }
      }
      throw Error('KOUWEN_TERMINAL_DENIED')
    }catch{
      retire(l);controller.abort();unknown=true
      try{record(stage,true)}catch{}
      send({kind:'unconfirmed',sessionId:l?.id??null,actualTerminal:false})
      await cancelOwn(l)
    }finally{
      if(!completed)retire(l)
      clearTimeout(timeout)
      try{await iterator?.return?.()}catch{}
      if(socket&&!socket.destroyed){
        const done=once(socket,'finish',{signal:AbortSignal.timeout(1000)}).catch(()=>{})
        socket.end();await done;socket.destroy()
      }
      active=null
    }
  }
  async function runSpeech(g,path){
    const controller=new AbortController()
    active={controller,lease:null}
    try{
      // Optional official registry/plugin, not a second Agent. Missing
      // registration or unavailable module closes this new voice attempt.
      const services=loadOfficialSpeechServices(ctx);speechServices=services
      if(controller.signal.aborted||stopped)throw Error('KOUWEN_SPEECH_RETIRED')
      speechHash=await runSpeechChannel(g,secret,path,controller,scope=>fixtureOrigin?
        transcribeOwnedSpeechFixture(services,scope,fixtureOrigin):transcribeApprovedOfficialSpeech(services,scope))
    }catch{speechHash=null;unknown=true}
    finally{active=null;poll()}
  }
  function poll(){
    if(stopped||!privateDir(root))return
    // Speech is independent of the old text task's spent, active or
    // unknown state. Never put a transcript hash into speechHash or arm D.
    if(listeningReady&&listeningLane&&!listeningLane.busy()&&!listeningLane.retired()){
      const path=join(root,'listening-speech.sock')
      if(socketOwned(path)){
        const g=nativeListening?readNativeListeningGrant(root,secret):readListeningSpeechGrant(root,secret)
        if(g&&(!nativeListening||nativeRecipient&&g.receiverConfiguration===nativeRecipient.configuration))listeningLane.accept(g,path)
      }
    }
    // New native listening may not fall through the historical fixed-D
    // task grant. The actual independent root must bind a separate trusted
    // execution adapter; the official workbench's manual sessions are untouched.
    if(nativeListening){
      // Reuse the original independent task socket and pair. Never route
      // these transactions through the microphone activation connection
      // or old one-shot DSH goal. Mute leaves admitted independent work.
      const path=join(root,'bridge.sock')
      if(nativeOwnerLane&&!nativeOwnerLane.busy()&&socketOwned(path)){
        const g=readOwnerGrant(join(root,'grant.json'),secret)
        if(g)nativeOwnerLane.accept(g,path)
      }
      return
    }
    if(unknown||spent||active)return
    if(voicePreview&&speechHash===null){
      if(!speechReady||speechSpent)return
      const path=join(root,'speech.sock')
      if(!socketOwned(path))return
      const g=readSpeechGrant(root,secret)
      if(g&&consume(root,g)){speechSpent=true;void runSpeech(g,path)}
      return
    }
    const path=join(root,'bridge.sock')
    if(!socketOwned(path))return
    const g=readArm(root,secret)
    if(!g)return
    // A provider transcript cannot create a task on its own; wait for the
    // exact original Host task grant and bind it to that final speech hash.
    if(voicePreview&&(g.goalHash!==speechHash||!speechServices?.providerCurrent())){unknown=true;return}
    if(consume(root,g)){spent=true;void run(g,path)}
  }
  const cancelReady=ctx.appReady.onReady(()=>{
    if(stopped||stopGrantWake!==null)return
    if(voicePreview){
      // Inform that the official voice module/service is already available.
      // No grant, audio, provider invocation, credential lookup or task.
      try{speechReady=loadOfficialSpeechServices(ctx).providerCurrent()}catch{speechReady=false}
      try{
        if(!privateDir(root))throw Error('KOUWEN_SPEECH_DENIED')
        publishSpeechProviderStatus(root,secret,speechReady)
      }catch{speechReady=false}
    }
    if(listeningLane&&!listeningLane.retired()){
      if(nativeListening){
        // Availability and exact receiver configuration only. No WAV,
        // credential resolve, task, user approval or microphone call.
        nativeReadiness=new AbortController()
        void (async()=>{
          try{
            listeningServices=loadOfficialSpeechServices(ctx)
            const recipient=await describeNativeListeningRecipient(listeningServices,nativeReadiness.signal)
            if(stopped||listeningLane.retired()||nativeReadiness.signal.aborted||!privateDir(root))throw Error('KOUWEN_NATIVE_LISTENING_DENIED')
            nativeRecipient=recipient;listeningReady=true
            publishNativeListeningStatus(root,secret,recipient);poll()
          }catch{retireListening()}
        })()
      }else{
        try{
          listeningServices=loadOfficialSpeechServices(ctx)
          listeningReady=listeningServices.providerCurrent()
          if(!privateDir(root))throw Error('KOUWEN_LISTENING_DENIED')
          publishListeningSpeechStatus(root,secret,listeningReady)
        }catch{listeningReady=false;listeningLane.revoke()}
      }
    }
    stopGrantWake=watchGrantPublication(root,poll)
  })
  ctx.effect(()=>()=>{stopped=true;stopGrantWake?.();revoke();nativeOwnerLane?.close();cancelReady?.();fence.dispose()})
}
