// FIXTURE ONLY. One actual official Web runtime, one fixed synthetic Session.
// No new Web/Agent, generic prompt interface, external credential or UI fork.
import {randomUUID} from 'node:crypto'
import {isAbsolute,join,resolve} from 'node:path'
import {writeFileSync,renameSync} from 'node:fs'

export const name='kouwen-official-web-proof'
export const inject=['appReady','sessionController','workspaceRegistry','webServer','connection','llm','tools']
const GOAL='本机虚构指令：写一句关于日落的话。'
const ANSWER='本机合成答复：日落染红天际。'
const equal=(v,fields)=>v&&typeof v==='object'&&!Array.isArray(v)&&
  Object.keys(v).length===fields.length&&fields.every(k=>Object.hasOwn(v,k))
const originOk=v=>typeof v==='string'&&/^http:\/\/127\.0\.0\.1:[1-9][0-9]{0,4}$/.test(v)
const directText=(content,value)=>Array.isArray(content)&&content.length===1&&
  content[0]?.type==='text'&&content[0]?.text===value

export function apply(ctx,config){
  if(!equal(config,['root','workspace','reportFile'])||!isAbsolute(config.root)||
      resolve(config.root)!==config.root||config.workspace!==join(config.root,'workspace')||
      config.reportFile!==join(config.root,'proof.json')||
      process.env.XK_OFFICIAL_WEB_PROOF!=='1'||process.env.DEEPSEEK_API_KEY!=='offline-fixture'||
      process.env.DSH_HOME!==join(config.root,'dsh-home')||process.cwd()!==config.workspace)
    throw Error('Private synthetic Web proof setup required')
  const lifetime=new AbortController()
  const expected='session-'+randomUUID().replaceAll('-','')
  const requestId=randomUUID()
  let owned=null,started=false,streams=0,deniedStreams=0,deniedTools=0
  const proof={stage:'not_ready',origin:null,failed:false,officialHtml:false,workspaceAttached:false,officialListed:false,
    followOpened:false,inputAccepted:false,matchedInput:false,matchedAnswer:false,
    completedTerminal:false,streams:0,deniedStreams:0,deniedTools:0}
  const report=()=>{
    Object.assign(proof,{streams,deniedStreams,deniedTools})
    const tmp=config.reportFile+'.'+randomUUID()
    writeFileSync(tmp,JSON.stringify(proof),{mode:0o600,flag:'wx'})
    renameSync(tmp,config.reportFile)
  }
  const mark=stage=>{proof.stage=stage;report()}
  // These fixture-only global hooks are not a product restriction on the
  // official Web profile. The production connector must use SESSION-specific
  // authority and leave unrelated users' official features untouched.
  ctx.on('llm/stream',(req,next)=>{
    let ok=false
    try{
      ok=owned===expected&&!lifetime.signal.aborted&&req.signal?.aborted===false&&
        req.sessionId===owned&&req.provider==='deepseek-official'&&req.model==='deepseek-flash'&&
        req.maxTokens===1024&&req.reasoningEffort==='off'&&req.purpose===undefined&&streams===0&&
        Buffer.byteLength(JSON.stringify({messages:req.messages,tools:req.tools}))<=512*1024
    }catch{/* never trust malformed request */}
    if(!ok){deniedStreams++;report();throw Error('SYNTHETIC_WEB_STREAM_DENIED')}
    streams++;report();return next()
  },{global:true})
  ctx.on('tools/pre-execute',()=>{
    deniedTools++;report();return {kind:'deny',reason:'SYNTHETIC_WEB_TOOL_DENIED'}
  },{global:true})

  const exercise=async()=>{
    const signal=AbortSignal.any([lifetime.signal,AbortSignal.timeout(20000)])
    let iterator=null
    try{
      // The ready event and asynchronous port-zero listen may be separate.
      // Wait only for this actual official server, never start a substitute.
      let origin=null
      for(let i=0;i<60;i++){
        signal.throwIfAborted()
        try{
          const selected=ctx.webServer.getOrigin()
          if(originOk(selected)&&Number(selected.split(':').at(-1))<=65535){origin=selected;break}
        }catch{}
        await new Promise(resolve=>setTimeout(resolve,25))
      }
      if(origin===null)throw Error('Nonloopback Web bind')
      proof.origin=origin;mark('ready')
      // Use the actual official entry resource via its in-process trusted
      // browser Peer. This is a fixture-only HTML read, NOT an exported
      // owner cookie/token and not a claim of rendered browser navigation.
      const page=await ctx.webServer.readResource(new Request(origin+'/',{signal,headers:{accept:'text/html'}}),
        ctx.connection.browserPeer)
      if(page.status!==200||!page.headers.get('content-type')?.startsWith('text/html'))
        throw Error('Official frontend unavailable')
      const bytes=await page.arrayBuffer()
      if(bytes.byteLength===0||bytes.byteLength>2*1024*1024)throw Error('Invalid official HTML')
      const html=new TextDecoder().decode(bytes).toLowerCase()
      if(!html.includes('<html')||!html.includes('<script'))throw Error('Invalid official entry')
      proof.officialHtml=true;mark('frontend_read')
      const workspace=await ctx.workspaceRegistry.create(config.workspace)
      signal.throwIfAborted();mark('workspace_created')
      const created=await ctx.sessionController.create({workspaceId:workspace.id,sessionId:expected,agentPreset:'standard'})
      if(created.sessionId!==expected||!workspace.sessionIds.includes(expected))throw Error('Unconfirmed workspace session')
      owned=expected;proof.workspaceAttached=true;mark('session_created')
      await ctx.sessionController.selectModel({sessionId:owned,provider:'deepseek-official',
        model:'deepseek-flash',reasoningEffort:'off'})
      signal.throwIfAborted();mark('model_selected')
      // Official Web reads the SAME controller list and follow; never open
      // another SDK runtime or replay an answer into a synthetic UI.
      const initial=await ctx.sessionController.list({},signal)
      if(initial.items.filter(row=>row.sessionId===owned).length!==1)throw Error('Session missing from official list')
      proof.officialListed=true
      const follow=ctx.sessionController.follow({address:{kind:'session',sessionId:owned},
        activate:false},signal)
      iterator=follow[Symbol.asyncIterator]()
      const opening=await iterator.next()
      if(opening.done||opening.value?.type!=='snapshot'||opening.value.header?.id!==owned||
          !Number.isSafeInteger(opening.value.cursor)||!Array.isArray(opening.value.records))
        throw Error('No official follow opening')
      proof.followOpened=true;mark('follow_opened')
      let last=opening.value.cursor,turn=null
      const accepted=await ctx.sessionController.prompt({requestId,sessionId:owned,mode:'queue',
        content:[{type:'text',text:GOAL}]},signal)
      if(accepted?.accepted!==true)throw Error('No durable input admission')
      proof.inputAccepted=true;mark('input_accepted')
      for(let i=0;i<256;i++){
        signal.throwIfAborted()
        const item=await iterator.next()
        if(item.done)break
        if(item.value?.type==='assistant-stream')continue // not a durable reply
        const event=item.value?.type==='event'?item.value.event:null
        if(!event||!Number.isSafeInteger(event.seq)||event.seq<=last)throw Error('Invalid official follow sequence')
        last=event.seq
        const d=event.data
        if(event.type==='turn/start'){
          if(turn!==null||d?.turn===undefined)throw Error('Unexpected extra turn')
          turn=d.turn
        }else if(event.type==='user/message'&&d?.source?.kind==='user'&&d.source.rpcId===requestId){
          if(proof.matchedInput||!directText(d.content,GOAL))throw Error('Wrong durable user input')
          proof.matchedInput=true;mark('matched_input')
        }else if(event.type==='assistant/message'&&d?.turn===turn&&d.interrupted!==true&&
                d.message?.source?.kind==='model'&&d.message.source.provider==='deepseek-official'&&
                d.message.source.model==='deepseek-flash'&&directText(d.message.content,ANSWER)){
          if(!proof.matchedInput||proof.matchedAnswer)throw Error('Wrong durable reply')
          proof.matchedAnswer=true;mark('matched_answer')
        }else if(event.type==='turn/end'&&d?.turn===turn){
          if(!proof.matchedInput||!proof.matchedAnswer||d.reason?.kind!=='completed'||
              streams!==1||deniedStreams!==0||deniedTools!==0)throw Error('Unconfirmed official terminal')
          proof.completedTerminal=true;mark('completed');return
        }
      }
      throw Error('No completed official turn')
    }catch{
      // Preserve the last truthful milestone, not raw exceptions/paths/ids.
      proof.failed=true;report()
    }finally{
      try{await iterator?.return?.()}catch{}
    }
  }
  const cancelReady=ctx.appReady.onReady(()=>{
    if(started||lifetime.signal.aborted)return
    started=true;void exercise()
  })
  ctx.effect(()=>()=>{lifetime.abort();cancelReady?.()})
  report()
}
