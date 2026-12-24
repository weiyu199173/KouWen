// QA only: original Host's private scoped pipe -> one actual official Web
// Session. No generic RPC, browser owner token, second SDK or custom Agent.
import {createReadStream,fstatSync,closeSync,writeSync,writeFileSync,renameSync} from 'node:fs'
import {createInterface} from 'node:readline'
import {randomUUID} from 'node:crypto'
import {isAbsolute,join,resolve} from 'node:path'

export const name='kouwen-official-web-host-bridge-proof'
export const inject=['appReady','sessionController','workspaceRegistry','webServer','llm','tools']
const GOAL='写一个日落短剧',ANSWER='虚构模型完整答复'
const exact=(v,names)=>v&&typeof v==='object'&&!Array.isArray(v)&&
  Object.keys(v).length===names.length&&names.every(k=>Object.hasOwn(v,k))
const textIs=(content,value)=>Array.isArray(content)&&content.length===1&&
  content[0]?.type==='text'&&content[0]?.text===value
const validOrigin=v=>typeof v==='string'&&/^http:\/\/127\.0\.0\.1:[1-9][0-9]{0,4}$/.test(v)&&Number(v.split(':').at(-1))<=65535
function parse(line){
  if(typeof line!=='string'||Buffer.byteLength(line)>4096)throw Error('Bad fixture envelope')
  const r=JSON.parse(line)
  if(!exact(r,['id','taskId','revision','goal'])||typeof r.id!=='string'||typeof r.taskId!=='string'||!(/^[a-f0-9]{24}$/.test(r.id))||
     !(/^[a-f0-9]{32}$/.test(r.taskId))||r.revision!==1||r.goal!==GOAL)throw Error('Bad fixture identity')
  return Object.freeze(r)
}
export function apply(ctx,config){
  const inFd=Number(process.env.XK_WEB_HOST_IN),outFd=Number(process.env.XK_WEB_HOST_OUT)
  if(!exact(config,['root','workspace','reportFile'])||!isAbsolute(config.root)||resolve(config.root)!==config.root||
      config.workspace!==join(config.root,'workspace')||config.reportFile!==join(config.root,'host-proof.json')||
      process.cwd()!==config.workspace||process.env.DSH_HOME!==join(config.root,'dsh-home')||
      process.env.XK_WEB_HOST_BRIDGE_PROBE!=='1'||process.env.XK_OFFICIAL_WEB_PROOF!=='1'||
      process.env.DEEPSEEK_API_KEY!=='offline-fixture'||
      ![inFd,outFd].every(fd=>Number.isSafeInteger(fd)&&fd>=3&&fd<=1024&&fstatSync(fd).isFIFO())||inFd===outFd)
    throw Error('Private synthetic host bridge required')
  const lifetime=new AbortController()
  const input=createInterface({input:createReadStream(null,{fd:inFd,autoClose:true}),crlfDelay:Infinity})
  let envelope=null,owned=null,started=false,terminal=false,accepted=false,streams=0,deniedStreams=0,deniedTools=0,seq=0
  const expected='session-'+randomUUID().replaceAll('-','')
  const proof={stage:'waiting_pipe',failed:false,origin:null,taskId:null,revision:null,requestId:null,sessionId:null,
    workspaceAttached:false,officialListed:false,followOpened:false,matchedInput:false,matchedAnswer:false,
    completedTerminal:false,promptAccepted:false,localWithdrawn:false,streams:0,deniedStreams:0,deniedTools:0}
  const report=()=>{
    Object.assign(proof,{streams,deniedStreams,deniedTools})
    const tmp=config.reportFile+'.'+randomUUID()
    writeFileSync(tmp,JSON.stringify(proof),{flag:'wx',mode:0o600});renameSync(tmp,config.reportFile)
  }
  const mark=stage=>{proof.stage=stage;report()}
  // Private pipe EOF is a veto, not a claim that the official cancel or
  // process cleanup succeeded. Original Host's capability independently
  // closes the sole fake model receiver before a stale answer can return.
  const retire=()=>{
    if(lifetime.signal.aborted)return
    lifetime.abort();proof.localWithdrawn=true;report()
    if(owned!==null&&accepted&&!terminal){try{ctx.sessionController.cancel({sessionId:owned})}catch{}}
    try{closeSync(outFd)}catch{}
  }
  let resolveInput
  const first=new Promise(resolve=>{resolveInput=resolve})
  input.on('line',line=>{
    if(envelope!==null||terminal||lifetime.signal.aborted){retire();return}
    try{
      envelope=parse(line);Object.assign(proof,{taskId:envelope.taskId,revision:envelope.revision,requestId:envelope.id})
      mark('owned_pipe');resolveInput(envelope)
    }catch{proof.failed=true;report();retire();resolveInput(null)}
  })
  input.once('close',()=>{retire();resolveInput(null)})
  // Scope-bound fixture gate, not acceptance for arbitrary official user tasks.
  ctx.on('llm/stream',(req,next)=>{
    let ok=false
    try{ok=accepted&&!lifetime.signal.aborted&&owned===expected&&req.sessionId===owned&&
      req.signal?.aborted===false&&req.provider==='deepseek-official'&&req.model==='deepseek-flash'&&
      req.maxTokens===1024&&req.reasoningEffort==='off'&&req.purpose===undefined&&streams===0&&
      Buffer.byteLength(JSON.stringify({messages:req.messages,tools:req.tools}))<=512*1024}catch{}
    if(!ok){deniedStreams++;report();throw Error('Synthetic Host stream denied')}
    streams++;report();return next()
  },{global:true})
  ctx.on('tools/pre-execute',()=>{deniedTools++;report();return {kind:'deny',reason:'Synthetic Host tool denied'}},{global:true})
  const send=(fields)=>{
    lifetime.signal.throwIfAborted()
    const frame={id:envelope.id,taskId:envelope.taskId,revision:envelope.revision,...fields}
    // Bounded tiny local pipe only. No token, private session ID or raw
    // official telemetry enters the original Host envelope.
    const b=Buffer.from(JSON.stringify(frame)+'\n');if(b.length>4096)throw Error('Oversize fixture reply')
    if(writeSync(outFd,b)!==b.length)throw Error('Unconfirmed private pipe write')
  }
  const progress=stage=>send({kind:'progress',stage,sequence:++seq})
  const exercise=async()=>{
    const signal=AbortSignal.any([lifetime.signal,AbortSignal.timeout(20000)])
    let iterator=null
    try{
      const request=await first
      if(request===null||lifetime.signal.aborted)return
      let origin=null
      for(let i=0;i<60;i++){
        signal.throwIfAborted()
        try{const selected=ctx.webServer.getOrigin();if(validOrigin(selected)){origin=selected;break}}catch{}
        await new Promise(resolve=>setTimeout(resolve,25))
      }
      if(origin===null)throw Error('No actual loopback Web runtime')
      proof.origin=origin;mark('ready')
      const workspace=await ctx.workspaceRegistry.create(config.workspace)
      signal.throwIfAborted()
      const created=await ctx.sessionController.create({workspaceId:workspace.id,sessionId:expected,agentPreset:'standard'})
      signal.throwIfAborted()
      if(created.sessionId!==expected||!workspace.sessionIds.includes(expected))throw Error('Unconfirmed official session')
      owned=created.sessionId;proof.sessionId=owned;proof.workspaceAttached=true;mark('session_created')
      await ctx.sessionController.selectModel({sessionId:owned,provider:'deepseek-official',model:'deepseek-flash',reasoningEffort:'off'})
      signal.throwIfAborted()
      const list=await ctx.sessionController.list({},signal)
      if(list.items.filter(row=>row.sessionId===owned).length!==1)throw Error('Missing official list row')
      proof.officialListed=true
      iterator=ctx.sessionController.follow({address:{kind:'session',sessionId:owned},activate:false},signal)[Symbol.asyncIterator]()
      const opening=await iterator.next()
      if(opening.done||opening.value?.type!=='snapshot'||opening.value.header?.id!==owned||
         !Number.isSafeInteger(opening.value.cursor))throw Error('No actual follow opening')
      proof.followOpened=true;mark('follow_opened')
      // Mark internal admission intent before the official call, whose LLM
      // stream can start before this awaited input acknowledgement resolves.
      // No other input channel or session can get this one synthetic slot.
      signal.throwIfAborted();accepted=true
      const receipt=await ctx.sessionController.prompt({requestId:request.id,sessionId:owned,mode:'queue',
        content:[{type:'text',text:request.goal}]},signal)
      if(receipt?.accepted!==true)throw Error('No actual prompt receipt')
      signal.throwIfAborted();proof.promptAccepted=true;mark('prompt_accepted');progress('sdk_received')
      let last=opening.value.cursor,turn=null,step=false
      for(let i=0;i<256;i++){
        signal.throwIfAborted();const item=await iterator.next();if(item.done)break
        if(item.value?.type==='assistant-stream')continue
        const event=item.value?.type==='event'?item.value.event:null
        if(!event||!Number.isSafeInteger(event.seq)||event.seq<=last)throw Error('Invalid official sequence')
        last=event.seq;const d=event.data
        if(event.type==='turn/start'){
          if(turn!==null||d?.turn===undefined)throw Error('Unexpected extra turn')
          turn=d.turn
        }else if(event.type==='user/message'&&d?.source?.kind==='user'&&d.source.rpcId===request.id){
          if(proof.matchedInput||!textIs(d.content,request.goal))throw Error('Wrong actual user input')
          proof.matchedInput=true;mark('matched_input')
        }else if(event.type==='step/start'&&turn!==null&&!step){
          step=true;progress('model_step')
        }else if(event.type==='assistant/message'&&d?.turn===turn&&d.interrupted!==true&&
          d.message?.source?.kind==='model'&&d.message.source.provider==='deepseek-official'&&
          d.message.source.model==='deepseek-flash'&&textIs(d.message.content,ANSWER)){
          if(!proof.matchedInput||proof.matchedAnswer||!step)throw Error('Wrong actual assistant response')
          proof.matchedAnswer=true;mark('matched_answer');progress('text_formed')
        }else if(event.type==='turn/end'&&d?.turn===turn){
          if(!proof.matchedInput||!proof.matchedAnswer||d.reason?.kind!=='completed'||
             streams!==1||deniedStreams!==0||deniedTools!==0)throw Error('Unconfirmed actual terminal')
          signal.throwIfAborted();terminal=true;proof.completedTerminal=true;mark('completed')
          send({kind:'suggestion',text:ANSWER});return
        }
      }
      throw Error('No actual terminal')
    }catch{
      if(!lifetime.signal.aborted){proof.failed=true;report();retire()}
    }finally{try{await iterator?.return?.()}catch{}}
  }
  const cancelReady=ctx.appReady.onReady(()=>{if(started||lifetime.signal.aborted)return;started=true;void exercise()})
  ctx.effect(()=>()=>{retire();cancelReady?.();input.close()})
  report()
}
