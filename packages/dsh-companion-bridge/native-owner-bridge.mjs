// MIT. Native typed owner transactions over the existing paired bridge.sock.
// The ASR activation socket and old one-shot v2 task channel remain separate.
// Only the original explicitly paired native mode may register this lane.
import {createHash,createHmac,timingSafeEqual} from 'node:crypto'
import {openSync,closeSync,readSync,fstatSync,constants} from 'node:fs'
import {createConnection} from 'node:net'
import {once} from 'node:events'
import {exact,PROVIDER,MODEL} from './contract.mjs'
import {createOfficialFirstProvider,FIRST_ENDPOINT} from './first-provider.mjs'
import {createOfficialDshExecutor,loadOfficialDshServices} from './official-dsh-executor.mjs'
import {createOfficialDshObserver,checkedObservationScope} from './official-dsh-observe.mjs'
import {openOfficialDshReceiver,describeOfficialDshReceiver,DSH_MESSAGES_ENDPOINT} from './official-dsh-receiver.mjs'
import {workspaceWitness} from './workspace-scope.mjs'

const FIELDS=['kind','nonce','expiresAtMs','requestId','op','payloadHash']
const OPS=['status','describe-d','first','d','d-status','d-stop']
const D_ONLY_METADATA=new Set(['status','describe-d'])
const D_ONLY_EXECUTION=new Set(['d','d-status','d-stop'])
const MAX=131072
const deny=()=>Error('KOUWEN_NATIVE_OWNER_DENIED')
const sha=s=>createHash('sha256').update(s).digest('hex')
const hex=(v,n)=>typeof v==='string'&&v.length===n&&/^[0-9a-f]+$/.test(v)
const req=v=>typeof v==='string'&&/^[0-9a-f]{24,64}$/.test(v)
const token=v=>typeof v==='string'&&v.length>0&&Buffer.byteLength(v)<=512&&!/[\p{Cc}\p{Cf}\p{Cs}\s]/u.test(v)
const uint=(v,n=0)=>Number.isSafeInteger(v)&&v>=n
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b)
const raw=v=>v?.[Symbol.for('cordis.original')]??v
function mac(secret,values){
  if(!hex(secret,64))throw deny()
  return createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(values)).digest('hex')
}
const equal=(a,b)=>hex(a,64)&&hex(b,64)&&timingSafeEqual(Buffer.from(a,'hex'),Buffer.from(b,'hex'))
export function signOwnerGrant(secret,g){return mac(secret,['kouwen-owner-grant-v3',...FIELDS.map(k=>g[k])])}
export function checkedOwnerGrant(raw,secret,now=Date.now()){
  if(!exact(raw,[...FIELDS,'mac'])||raw.kind!=='owner-v3'||!hex(secret,64)||
     !hex(raw.nonce,64)||!req(raw.requestId)||!OPS.includes(raw.op)||!hex(raw.payloadHash,64)||
     !uint(raw.expiresAtMs)||!Number.isFinite(now)||raw.expiresAtMs<=now||raw.expiresAtMs-now>90000||
     !equal(raw.mac,signOwnerGrant(secret,raw)))return null
  return Object.freeze(Object.fromEntries(FIELDS.map(k=>[k,raw[k]])))
}
export function readOwnerGrant(path,secret){
  let fd
  try{
    fd=openSync(path,constants.O_RDONLY|constants.O_NOFOLLOW|constants.O_NONBLOCK)
    const s=fstatSync(fd)
    if(!s.isFile()||s.uid!==process.getuid()||s.nlink!==1||(s.mode&0o777)!==0o600||s.size<=0||s.size>2048)return null
    const b=Buffer.alloc(2049),n=readSync(fd,b,0,b.length,0)
    if(n!==s.size||n>2048)return null
    const t=b.subarray(0,n).toString('utf8'),g=JSON.parse(t)
    return JSON.stringify(g)===t?checkedOwnerGrant(g,secret):null
  }catch{return null}finally{if(fd!==undefined)closeSync(fd)}
}
export function ownerReady(secret,g){
  return {kind:'owner-ready',protocol:'kouwen-native-owner-v3',nonce:g.nonce,requestId:g.requestId,op:g.op,
    proof:mac(secret,['kouwen-owner-ready-v3',g.nonce,g.requestId,g.op,g.payloadHash])}
}
// An old paired owner cannot impersonate a D-only owner or a different
// reviewed descriptor. The future Host must verify this proof *before*
// sending the payload. All legacy ready/admit/reply bytes remain unchanged.
export function ownerDOnlyReady(secret,g,scopeSha256){
  if(!(scopeSha256===null||hex(scopeSha256,64)))throw deny()
  return {kind:'owner-ready',protocol:'kouwen-native-owner-d-only-v1',nonce:g.nonce,
    requestId:g.requestId,op:g.op,scopeSha256,
    proof:mac(secret,['kouwen-d-only-ready-v1',g.nonce,g.requestId,g.op,g.payloadHash,scopeSha256])}
}
export function ownerPayload(secret,g,value){
  if(!exact(value,['payload','proof'])||!value.payload||typeof value.payload!=='object'||
     Array.isArray(value.payload)||sha(JSON.stringify(value.payload))!==g.payloadHash||
     !equal(value.proof,mac(secret,['kouwen-owner-admit-v3',g.nonce,g.requestId,g.op,g.payloadHash])))return null
  return value.payload
}
export function ownerReply(secret,g,seq,kind,data){
  return {nonce:g.nonce,requestId:g.requestId,op:g.op,seq,kind,data,
    proof:mac(secret,['kouwen-owner-reply-v3',g.nonce,g.requestId,g.op,seq,kind,sha(JSON.stringify(data))])}
}
function readOne(socket,signal){
  return new Promise((resolve,reject)=>{
    let buffer=Buffer.alloc(0)
    const clean=()=>{socket.off('data',onData);socket.off('close',fail);signal.removeEventListener('abort',fail)}
    const fail=()=>{clean();reject(deny())}
    const onData=chunk=>{
      if(buffer.length+chunk.length>MAX)return fail()
      buffer=Buffer.concat([buffer,chunk])
      const i=buffer.indexOf(10)
      if(i<0)return
      if(i!==buffer.length-1)return fail()
      clean()
      try{
        const t=buffer.subarray(0,i).toString('utf8'),x=JSON.parse(t)
        if(JSON.stringify(x)!==t)throw deny()
        resolve(x)
      }catch{reject(deny())}
    }
    socket.on('data',onData);socket.once('close',fail);signal.addEventListener('abort',fail,{once:true})
    if(signal.aborted)fail()
  })
}
const BIND=['v','op','profile_ref','task_id','revision','utterance_id','utterance_revision',
  'source_epoch','authority_epoch','owner_generation','request_id','provider_name','deadline_ns',
  'source','project_ref','dsh_session_ref','text_hash','context_hash','context_allowed',
  'want_frame','clock_ref','request_seq']
export function firstPayload(p,g){
  if(!exact(p,['binding','ownerProviderName','configuration','maxTokens','system','text'])||!exact(p.binding,BIND)||
     !hex(p.configuration,64)||!uint(p.maxTokens,1)||p.maxTokens>16384||
     typeof p.system!=='string'||typeof p.text!=='string'||
     Buffer.byteLength(p.system)>32768||Buffer.byteLength(p.text)>16384)return false
  const b=p.binding
  if(b.v!==1||b.op!=='reserve'||b.request_id!==g.requestId||!token(b.provider_name)||p.ownerProviderName!==b.provider_name||
     b.want_frame!==false||!['voice','text'].includes(b.source)||
     ![b.profile_ref,b.task_id,b.utterance_id,b.clock_ref].every(token)||
     ![b.project_ref,b.dsh_session_ref].every(v=>v===null||token(v))||
     ![b.utterance_revision,b.source_epoch,b.authority_epoch,b.owner_generation].every(v=>uint(v))||
     !uint(b.request_seq,1)||!uint(b.revision,1)||!uint(b.deadline_ns,1)||
     typeof b.context_allowed!=='boolean'||!hex(b.text_hash,64)||!hex(b.context_hash,64))return false
  try{
    const v=JSON.parse(p.text)
    if(!exact(v,['utterance'])&&!exact(v,['utterance','authorized_context']))return false
    const context=v.authorized_context??''
    return typeof v.utterance==='string'&&v.utterance.trim().length>0&&sha(v.utterance)===b.text_hash&&
      typeof context==='string'&&Buffer.byteLength(context)<=4096&&sha(context)===b.context_hash&&
      (b.context_allowed||!context)&&JSON.stringify(v)===p.text
  }catch{return false}
}
const DESC=['workspaceId','workspacePath','agentPreset','provider','model','reasoningEffort']
// The reviewed descriptor is nonsecret. Bind the exact actual official
// receiver, selected workspace and role together; the receiver fingerprint
// alone would not constrain which directory or preset a new D can use.
export function reviewedDDescriptorSha256(d){
  if(!exact(d,[...DESC,'endpoint','configuration'])||
     ![d.workspaceId,d.agentPreset,d.model].every(token)||d.agentPreset==='kouwen-native-text'||
     !['deepseek-official','deepseek-account'].includes(d.provider)||
     ![null,'off','low','high','max'].includes(d.reasoningEffort)||
     typeof d.workspacePath!=='string'||!d.workspacePath.startsWith('/')||
     d.workspacePath.includes('\0')||Buffer.byteLength(d.workspacePath)>4096||
     d.endpoint!==DSH_MESSAGES_ENDPOINT||!hex(d.configuration,64))return null
  return sha(JSON.stringify(['kouwen-d-only-reviewed-v1',...DESC.map(k=>d[k]),d.endpoint,d.configuration]))
}
async function describeD(ctx,selection,signal){
  if(!exact(selection,DESC)||![selection.workspaceId,selection.agentPreset,selection.model].every(token)||
     selection.agentPreset==='kouwen-native-text'||!['deepseek-official','deepseek-account'].includes(selection.provider)||
     !(selection.reasoningEffort===null||token(selection.reasoningEffort))||
     typeof selection.workspacePath!=='string'||!selection.workspacePath.startsWith('/')||
     Buffer.byteLength(selection.workspacePath)>4096)return null
  try{
    const s=loadOfficialDshServices(ctx),witness=await openOfficialDshReceiver(ctx,signal)
    const receiver=witness?.descriptor
    if(!receiver||receiver.provider!==selection.provider||receiver.model!==selection.model||
       receiver.reasoningEffort!==selection.reasoningEffort)return null
    const scopeWitness=workspaceWitness(s.workspaces,selection.workspaceId,selection.workspacePath)
    const current=()=>{
      return !signal.aborted&&witness.current()&&s.current()&&scopeWitness?.current()===true
    }
    if(!current())return null
    const preset=await s.presets.resolve(selection.agentPreset)
    if(!current()||preset?.id!==selection.agentPreset||preset.broken!==undefined)return null
    // Original individually approved DSH role/receiver. No dependence on
    // the direct first model, its key or its configuration fingerprint.
    return {descriptor:{...selection,endpoint:receiver.endpoint,configuration:receiver.configuration},current}
  }catch{return null}
}

export function createNativeOwnerLane(ctx,fence,{secret,consume,wake,directFirst=false,dOnly=false,reviewedScope=null}){
  if(typeof dOnly!=='boolean'||typeof directFirst!=='boolean'||!hex(secret,64)||
     (dOnly ? fence!==null||directFirst||!(reviewedScope===null||hex(reviewedScope,64)) :
              reviewedScope!==null||typeof fence?.intact!=='function'))throw deny()
  let first=null,dsh=null,observer=null,active=null,closed=false
  // No old wire/first fence in D-only operation. The original full DSH
  // executor uses its own authenticated live reservation, actual recipient,
  // workspace and preset witnesses and real Session insertion proof.
  const descriptorAllowed=d=>d?.current()===true&&(!dOnly||reviewedScope===null||
    reviewedDDescriptorSha256(d.descriptor)===reviewedScope)
  const getFirst=()=>{if(dOnly||directFirst)return null;try{return first??=createOfficialFirstProvider(ctx,fence)}catch{return null}}
  const dCurrent=scope=>!!active&&active.current()&&active.scope!==null&&active.dshCurrent?.()===true&&same(active.scope,scope)
  const getDsh=()=>{try{return dsh??=createOfficialDshExecutor(ctx,{current:dCurrent,
    consume:scope=>{if(!dCurrent(scope)||active.consumed)return false;active.consumed=true;return true}})}catch{return null}}
  const observeCurrent=scope=>active?.op==='d-status'&&dCurrent(scope)
  const stopCurrent=(scope,id)=>active?.op==='d-stop'&&active.stopId===id&&dCurrent(scope)
  const getObserver=()=>{try{return observer??=createOfficialDshObserver(ctx,{
    current:observeCurrent,stopCurrent,
    consumeStop:(scope,id)=>{if(!stopCurrent(scope,id)||active.consumed)return false;active.consumed=true;return true}
  })}catch{return null}}
  function retire(){
    active?.controller.abort()
    first?.close();dsh?.close();observer?.close();first=dsh=observer=null
  }
  async function run(g,path,entry){
    const c=entry.controller,signal=c.signal,deadline=performance.now()+Math.max(0,g.expiresAtMs-Date.now())
    const current=entry.current=()=>!closed&&active===entry&&!signal.aborted&&
      Date.now()<g.expiresAtMs&&performance.now()<deadline&&(dOnly||fence.intact())
    const limit=setTimeout(()=>c.abort(),Math.max(1,g.expiresAtMs-Date.now()))
    let socket,seq=0,attempted=false
    async function write(value){
      if(!current()||!socket||socket.destroyed)throw deny()
      const bytes=Buffer.from(JSON.stringify(value)+'\n')
      if(bytes.length>MAX)throw deny()
      if(!socket.write(bytes))await once(socket,'drain',{signal})
    }
    const send=(kind,data)=>write(ownerReply(secret,g,++seq,kind,data))
    try{
      if(!current())throw deny()
      socket=createConnection({path})
      socket.on('error',()=>c.abort());socket.once('close',()=>c.abort())
      await once(socket,'connect',{signal})
      const payload=readOne(socket,signal)
      // readOne rejects on close while ready write is pending.
      payload.catch(()=>{})
      await write(dOnly?ownerDOnlyReady(secret,g,reviewedScope):ownerReady(secret,g))
      const p=ownerPayload(secret,g,await payload)
      socket.on('data',()=>c.abort())
      if(!current()||p===null)throw deny()
      if(g.op==='status'){
        if(!exact(p,[]))throw deny()
        const provider=getFirst()
        const description=provider?await provider.describe(signal):null
        let dService=false
        try{dService=loadOfficialDshServices(ctx).current()===true}catch{}
        const dReceiver=dService?await describeOfficialDshReceiver(ctx,signal):null
        await send('status',{first:description,dService,dReceiver})
      }else if(g.op==='describe-d'){
        const d=await describeD(ctx,p,signal)
        await send('d-description',{descriptor:descriptorAllowed(d)?d.descriptor:null})
      }else if(g.op==='first'){
        if(dOnly||directFirst||!firstPayload(p,g))throw deny()
        const provider=getFirst(),reservation=provider&&await provider.reserve({configuration:p.configuration,
          signal,current,wantFrame:false,maxTokens:p.maxTokens})
        if(!reservation){await send('error',{status:'not_admitted'});return}
        attempted=true
        try{
          for await(const event of reservation.stream({system:p.system,text:p.text,frame:null})){
            if(event.kind==='delta')await send('delta',{text:event.text})
            else if(event.kind==='finish'&&event.reason==='stop')await send('finish',{reason:'stop'})
            else throw deny()
          }
        }finally{reservation.cancel()}
      }else if(g.op==='d-status'||g.op==='d-stop'){
        if(!exact(p,g.op==='d-status'?['scope']:['scope','stopId'])||
           g.op==='d-stop'&&p.stopId!==g.requestId)throw deny()
        const scope=checkedObservationScope(p.scope)
        const selection=Object.fromEntries(DESC.map(k=>[k,scope[k]]))
        const d=await describeD(ctx,selection,signal)
        if(!current()||!descriptorAllowed(d)||d.descriptor.configuration!==scope.configuration||
           d.descriptor.endpoint!==scope.endpoint){await send('d-observation',{status:'unavailable',proof:null,answer:null});return}
        const obs=getObserver()
        if(!obs){await send('d-observation',{status:'unavailable',proof:null,answer:null});return}
        // Exact Host read or Stop permit has crossed the original signed
        // pairing; no use of ASR activation, broad Session enumeration or
        // second socket. A Stop local one-use admit occurred at ready.
        entry.scope=scope;entry.dshCurrent=d.current
        entry.stopId=g.op==='d-stop'?p.stopId:null
        attempted=g.op==='d-stop'
        const receipt=g.op==='d-status'?await obs.observe(scope,signal):await obs.stop(scope,p.stopId,signal)
        await send('d-observation',receipt)
      }else{
        if(!exact(p,['scope','goal','configuration'])||p.scope?.requestId!==g.requestId||p.scope?.configuration!==p.configuration||
           !hex(p.configuration,64))throw deny()
        const selection=Object.fromEntries(DESC.map(k=>[k,p.scope[k]]))
        const d=await describeD(ctx,selection,signal)
        if(!current()||!descriptorAllowed(d)||d.descriptor.configuration!==p.configuration){await send('receipt',{status:'not_admitted',session_ref:null,proof:null});return}
        const executor=getDsh()
        if(!executor){await send('receipt',{status:'not_admitted',session_ref:null,proof:null});return}
        // Authenticated Host payload is sent only after its durable exact
        // D reservation is consumed. Its data hash and admission proof are
        // bound to this live request; Node consumes that local witness once.
        entry.scope=p.scope;entry.dshCurrent=d.current
        attempted=true
        await send('receipt',await executor.dispatch(p.scope,p.goal,signal))
      }
    }catch{
      try{await send('error',{status:attempted?'unknown':'not_admitted'})}catch{}
    }finally{
      clearTimeout(limit)
      if(socket&&!socket.destroyed){
        const done=once(socket,'finish',{signal:AbortSignal.timeout(1000)}).catch(()=>{})
        socket.end();await done;socket.destroy()
      }
      if(active===entry)active=null
      wake()
    }
  }
  function accept(g,path){
    // Metadata-only D setup cannot execute or receive a goal/Session
    // payload, and D-only never admits first/ASR or any legacy task op.
    if(closed||active!==null||
       dOnly&&!(D_ONLY_METADATA.has(g?.op)||reviewedScope!==null&&D_ONLY_EXECUTION.has(g?.op))||
       !consume(g))return false
    const entry={controller:new AbortController(),current:()=>false,scope:null,consumed:false,op:g.op,stopId:null}
    active=entry
    void run(g,path,entry)
    return true
  }
  return {accept,busy:()=>active!==null,revoke:retire,close(){closed=true;retire()}}
}
