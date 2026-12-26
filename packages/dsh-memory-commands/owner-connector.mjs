// Private internal entry of the original authenticated companion carrier.
// Only an explicit new local-memory grant, in addition to the exact existing
// owner/official Session citation, can execute an actual native command.
// No Remote handler, no independent server or model call.
import {createHash,createHmac,timingSafeEqual} from 'node:crypto'
import {createAccess,registerMemoryCommand,selectedMemoryConfig} from './index.mjs'
import {naturalMemoryCommand,naturalMemoryIntent} from './natural-tool.mjs'
const fields=['nonce','expiresAtMs','taskId','revision','requestId','sessionId','goalHash','device','inode']
const hex=(s,n)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/u.test(s)
const decimal=s=>typeof s==='string'&&/^(?:0|[1-9][0-9]{0,23})$/u.test(s)
const exact=(x,keys)=>x&&typeof x==='object'&&!Array.isArray(x)&&Object.keys(x).length===keys.length&&keys.every(k=>Object.hasOwn(x,k))
export function signLocalMemoryGrant(secret,g){
  if(!hex(secret,64)||!g)return null
  return createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(['kouwen-memory-local-v1',...fields.map(k=>g[k])])).digest('hex')
}
export function verifyLocalMemoryGrant(secret,raw,now=Date.now()){
  if(!exact(raw,[...fields,'mac'])||!hex(raw.mac,64)||!hex(raw.nonce,64)||!hex(raw.taskId,32)||
    !hex(raw.requestId,24)||!hex(raw.goalHash,64)||typeof raw.sessionId!=='string'||!/^session-[a-f0-9]{32}$/u.test(raw.sessionId)||
    !Number.isSafeInteger(raw.revision)||raw.revision<1||!Number.isSafeInteger(raw.expiresAtMs)||
    !Number.isFinite(now)||raw.expiresAtMs<=now||raw.expiresAtMs-now>90000||!decimal(raw.device)||!decimal(raw.inode))return null
  const mac=signLocalMemoryGrant(secret,raw)
  if(!mac||!timingSafeEqual(Buffer.from(mac,'hex'),Buffer.from(raw.mac,'hex')))return null
  return Object.freeze(Object.fromEntries(fields.map(k=>[k,raw[k]])))
}
const outcome=status=>Object.freeze({kind:'local_memory_command',status,modelPosts:0})
function sameSelection(a,b){return !!a&&!!b&&a.profile===b.profile&&a.repo===b.repo&&
  a.expectedIdentity?.length===2&&b.expectedIdentity?.length===2&&a.expectedIdentity.every((x,i)=>x===b.expectedIdentity[i])}
// The formal ordinary path consumes the *already authenticated* original
// normal request through the trusted carrier's verifier; no second signed
// transport, old completed task, artificial batch deadline or task count.
// It is not a Remote entrypoint or a renderer capability.
export function createNormalMemoryOwnerConnector({ctx,owner,selected,verifyCurrentRequest,currentOwner}){
  if(typeof verifyCurrentRequest!=='function')return null
  return createLocalMemoryOwnerConnector({ctx,owner,selected,currentOwner,normal:true,verifyCurrentRequest})
}
export function createLocalMemoryOwnerConnector({ctx,owner,secret,selected,currentOwner,clock=Date.now,normal=false,verifyCurrentRequest}){
  if(!owner||(!normal&&!hex(secret,64))||(normal&&typeof verifyCurrentRequest!=='function')||!ctx?.agents||typeof currentOwner!=='function'||!selected||selected.expectedIdentity?.length!==2)return null
  const commands=ctx.get('commands');if(!commands)return null
  const frozen=Object.freeze({profile:selected.profile,repo:selected.repo,expectedIdentity:Object.freeze([...selected.expectedIdentity])})
  const selectionCurrent=()=>sameSelection(frozen,selectedMemoryConfig({
    DSH_KOUWEN_MEMORY_REPO:frozen.repo,DSH_KOUWEN_MEMORY_PROFILE:frozen.profile,
    DSH_KOUWEN_MEMORY_IDENTITY:frozen.expectedIdentity.join(':')
  }))
  if(!selectionCurrent())return null
  let access
  try{access=createAccess(frozen)}catch{return null}
  if(!access)return null
  const nonces=new Set(),requests=new Set(),transported=new Set(),views=new WeakMap()
  let active=null,closed=false,stage='remember',saved=null
  function valid(r,phase){
    try{return !closed&&active===r&&!r.signal.aborted&&(normal||clock()<r.g.expiresAtMs)&&selectionCurrent()&&
      ctx.agents.get(r.g.sessionId)===r.agent&&r.agent.session===r.session&&(r.agent.status==='idle'||normal&&r.agent.status==='running')&&
      r.session.header?.meta?.parentSession==null&&Number(r.session.header?.meta?.delegationDepth??0)===0&&
      currentOwner(r.citation,{agent:r.agent,session:r.session,grant:r.g,raw:r.raw,text:r.text,selected:frozen},phase)===true}catch{return false}
  }
  // One exact official Agent registration lives under this connector, not
  // globally. Its native command handler preserves the same Session's
  // recent read witness for later explicit CAS correction/deletion.
  async function native(a){
    let record=views.get(a)
    if(record&&record.session!==a.session)return null
    if(!record){
      if(typeof a.ctx?.plugin!=='function')return null
      record={session:a.session,dispose:null}
      const fiber=a.ctx.plugin({name:'kouwen-current-owner-memory',inject:['commands'],apply(commandCtx){
      record.dispose=registerMemoryCommand(commandCtx,access,i=>{
        const r=active
        if(!r||r.claimed||r.agent!==a||i.agent!==a||i.agent.session!==r.session||i.signal!==r.signal||
          i.rawInput.trim()!==r.command.slice('/memory'.length).trim()||!valid(r,'handler'))return false
        r.claimed=true
        return true
      },({req,result,invocation})=>{
        const r=active
        if(!r||invocation.agent!==a||invocation.signal!==r.signal||!valid(r,'handler'))return false
        r.reviewed=true
        if(result.status==='unknown'){r.unknown=true;return true}
        if(normal)return true // exact canonical invocation + original CAS/one-match display
        if(r.operation==='remember'){
          // An unchanged existing fact is not a newly saved test fact.
          if(req.op!=='remember'||req.body!==r.body||result.status!=='saved'||!Number.isSafeInteger(result.id)||result.id<1)return false
          r.stored={id:result.id,body:r.body,agent:a,session:r.session}
          return true
        }
        // The single explicit read may disclose only the freshly created
        // exact fact, before native command/done logs it. No old result can
        // escape via official history if the file or record changed.
        return req.op==='find'&&req.query===r.query&&result.status==='found'&&result.matches===1&&
          result.ids?.length===1&&result.ids[0]===saved?.id&&result.fact?.id===saved?.id&&
          result.fact?.text===saved.body&&result.fact?.truncated===false&&result.fact?.source==='explicit_local_save'
      },{normal})
      }})
      try{await fiber.await();if(closed||typeof record.dispose!=='function'){await fiber.dispose();return null}}catch{await fiber.dispose();return null}
      views.set(a,record);disposers.add(()=>fiber.dispose())
    }
    return record
  }
  const disposers=new Set()
  async function run(who,{raw,text,agent,citation},signal){
    if(who!==owner||closed||active||!signal||signal.aborted||!normal&&nonces.size>=64)return outcome('not_admitted')
    let g
    const command=naturalMemoryCommand(text,{normal}),act=naturalMemoryIntent(text,{normal})
    if(normal){
      try{
        const v=verifyCurrentRequest(raw,{agent,session:agent?.session,text,selected:frozen})
        if(v&&hex(v.nonce,64)&&hex(v.taskId,32)&&hex(v.requestId,24)&&hex(v.goalHash,64)&&
          typeof v.sessionId==='string'&&Number.isSafeInteger(v.revision)&&v.revision>=1)
          g=Object.freeze({nonce:v.nonce,taskId:v.taskId,revision:v.revision,requestId:v.requestId,sessionId:v.sessionId,
            goalHash:v.goalHash,device:frozen.expectedIdentity[0],inode:frozen.expectedIdentity[1]})
      }catch{}
    }else g=verifyLocalMemoryGrant(secret,raw,clock())
    if(!g||!command||nonces.has(g.nonce)||requests.has(g.requestId)||!agent?.session||agent.session.id!==g.sessionId||
      g.device!==frozen.expectedIdentity[0]||g.inode!==frozen.expectedIdentity[1]||
      createHash('sha256').update(text,'utf8').digest('hex')!==g.goalHash)return outcome('not_admitted')
    const savePrefix='/memory 记住：',findPrefix='/memory 查找并显示：'
    const operation=normal?act?.op:command.startsWith(savePrefix)?'remember':command.startsWith(findPrefix)?'find':null
    const body=operation==='remember'?command.slice(savePrefix.length):null
    const query=operation==='find'?command.slice(findPrefix.length):null
    if(!operation||!normal&&(stage!==operation||operation==='remember'&&(!body||Array.from(body).length>200)||
      operation==='find'&&(!saved||saved.agent!==agent||saved.session!==agent.session||typeof query!=='string'||query.length<2||!saved.body.includes(query))))
      return outcome('not_admitted')
    const local=new AbortController()
    const r={g,raw,text,agent,session:agent.session,citation,command,operation,body,query,stored:null,reviewed:false,unknown:false,signal:AbortSignal.any(normal?[signal,local.signal]:[signal,local.signal,
      AbortSignal.timeout(Math.max(1,g.expiresAtMs-clock()))]),local,claimed:false}
    active=r
    if(!valid(r,'before')){active=null;return outcome('not_admitted')}
    // A fresh authorized request consumes its one use even if the local
    // command fails / becomes unknown. The old P7 model grant is a different
    // signature domain and cannot be passed as a local memory capability.
    nonces.add(g.nonce);requests.add(g.requestId);if(!normal)stage='spent'
    const base=r.session.seq
    try{
      if(!await native(agent)||!valid(r,'before'))return outcome('unknown')
      const execution=await commands.execute(agent,command,[],r.signal)
      if(!r.claimed||!valid(r,'after')||!execution||typeof execution.commandId!=='string'||
        !['success','error'].includes(execution.result?.kind))return outcome('unknown')
      const all=r.session.snapshotEvents(base),e=normal?all.filter(x=>x.data?.commandId===execution.commandId):all
      // A normal command may occur during another actual task's model
      // progress. Only our exact native command lifecycle is authoritative;
      // unrelated event traffic must not manufacture or invalidate its ack.
      if(e.length!==2||e[0].type!=='command/run'||e[1].type!=='command/done'||
        e.some(x=>x.data?.commandId!==execution.commandId)||e[0].data.name!=='memory'||
        e[1].data.kind!==execution.result.kind||e[1].data.text!==execution.result.text)
        return outcome('unknown')
      if(r.unknown||!r.reviewed&&(!normal||execution.result.kind!=='error'||execution.result.text?.includes('状态未确认')))
        return outcome('unknown')
      if(!normal&&r.operation==='remember'&&execution.result.kind==='success'&&r.stored){saved=r.stored;stage='find'}
      // The same actual native command owns the result. A successful local
      // operation can be rendered by the original Host as a local receipt,
      // not a DSH model answer or a synthetic task completion.
      return Object.freeze({kind:'local_memory_command',status:execution.result.kind==='success'?'completed':'rejected',
        modelPosts:0,documented:true,sessionId:g.sessionId,requestId:g.requestId,commandId:execution.commandId,
        text:typeof execution.result.text==='string'?execution.result.text:''})
    }catch{return outcome('unknown')}
    finally{if(active===r)active=null}
  }
  async function close(who){
    if(who!==owner)return false
    closed=true;active?.local.abort()
    for(const dispose of disposers)await dispose()
    disposers.clear();await access.close();return true
  }
  function claimTransport(who,raw){
    if(normal)return false
    const g=verifyLocalMemoryGrant(secret,raw,clock())
    if(who!==owner||closed||!g||transported.has(g.nonce)||transported.size>=64||nonces.has(g.nonce)||requests.has(g.requestId)||
      g.device!==frozen.expectedIdentity[0]||g.inode!==frozen.expectedIdentity[1]||!selectionCurrent())return false
    transported.add(g.nonce);return true
  }
  return Object.freeze({run,close,claimTransport,status:()=>normal?(closed?'closed':active?'busy':'ready'):stage,identity:frozen.expectedIdentity})
}
