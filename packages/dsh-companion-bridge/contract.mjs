import {createHash,createHmac,timingSafeEqual} from 'node:crypto'

export const PROVIDER='deepseek-official', MODEL='deepseek-flash', MAX_TOKENS=1024
export const PRESET='kouwen-native-text'
export const PERSONA='你是虚空叩问。直接回答本人本次明确文字目标；没有看到、执行或独立核验的事情不得声称完成。'
export const MAX_GOAL_BYTES=8192, MAX_TEXT_BYTES=16384
const MAX_GRANT_MS=90000
const leases=new Map()
const revisions=new WeakMap()
const own=(v,k)=>Object.hasOwn(v,k)
export const exact=(v,keys)=>v!==null&&typeof v==='object'&&!Array.isArray(v)&&
  Object.keys(v).length===keys.length&&keys.every(k=>own(v,k))
const hex=(s,n)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/.test(s)
const equalHex=(a,b,n)=>hex(a,n)&&hex(b,n)&&timingSafeEqual(Buffer.from(a,'hex'),Buffer.from(b,'hex'))
const validText=(s,max)=>typeof s==='string'&&s.trim()===s&&s.length>0&&
  Buffer.byteLength(s)<=max&&!/[\u0000-\u001f\u007f]/.test(s.replaceAll('\n',''))
export function grant(raw,now=Date.now()){
  if(!exact(raw,['nonce','expiresAtMs','taskId','revision','requestId','goalHash','provider','model','maxTokens','reasoningEffort'])||
    !hex(raw.nonce,64)||!hex(raw.taskId,32)||!hex(raw.requestId,24)||!hex(raw.goalHash,64)||
    raw.revision!==1||!Number.isSafeInteger(raw.expiresAtMs)||!Number.isFinite(now)||
    raw.expiresAtMs<=now||raw.expiresAtMs-now>MAX_GRANT_MS||
    raw.provider!==PROVIDER||raw.model!==MODEL||raw.maxTokens!==MAX_TOKENS||raw.reasoningEffort!=='off')return null
  return Object.freeze({...raw})
}
const grantFields=['nonce','expiresAtMs','taskId','revision','requestId','goalHash','provider','model','maxTokens','reasoningEffort']
function mac(secret,values){
  if(!hex(secret,64))return null
  return createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(values)).digest('hex')
}
export function signGrant(secret,g){return mac(secret,['kouwen-grant-v2',...grantFields.map(k=>g[k])])}
export function signedGrant(raw,secret,now=Date.now()){
  if(!exact(raw,[...grantFields,'mac']))return null
  const {mac:signature,...plain}=raw,g=grant(plain,now)
  return g&&equalHex(signature,signGrant(secret,g),64)?g:null
}
export function readyProof(secret,g){return mac(secret,['kouwen-ready-v2',g.nonce,g.taskId,g.revision,g.requestId])}
export function goal(g,raw){
  if(!exact(raw,['kind','nonce','taskId','revision','requestId','goal'])||raw.kind!=='goal'||
     !equalHex(raw.nonce,g.nonce,64)||raw.taskId!==g.taskId||raw.revision!==g.revision||
     raw.requestId!==g.requestId||!validText(raw.goal,MAX_GOAL_BYTES))return null
  return equalHex(createHash('sha256').update(raw.goal,'utf8').digest('hex'),g.goalHash,64)?raw.goal:null
}
export function live(l){return !!l&&!l.revoked&&!l.terminal&&Date.now()<l.grant.expiresAtMs&&performance.now()<l.deadline&&(!revisionChecks(l)||revisionChecks(l).current()===true)}
export function leaseFor(id){return typeof id==='string'?leases.get(id):undefined}
function makeLease(id,g,text,checkRoute){
  if(typeof id!=='string'||!/^session-[a-f0-9]{32}$/.test(id)||!g||typeof checkRoute!=='function')throw Error('KOUWEN_SCOPE_DENIED')
  const l={id,grant:g,goal:text,checkRoute,deadline:performance.now()+Math.max(0,g.expiresAtMs-Date.now()),
    revoked:false,terminal:false,ready:false,accepted:false,prepared:0,streamed:0,
    turn:null,matched:false,foreign:false,wirePrepared:0,posts:0,signal:null,
    requestGate:'not_reached',streamGate:'not_reached'}
  leases.set(id,l)
  return l
}
export function addLease(id,g,text,checkRoute){
  if(leases.has(id))throw Error('KOUWEN_SCOPE_DENIED')
  return makeLease(id,g,text,checkRoute)
}
// Separate internal two-turn capability. Only the revision runtime, after its
// proven predecessor drain, may replace the exact revoked own lease. Ordinary
// addLease still never replaces any session. Not exported through npm entry.
export function addRevisionLease(id,g,text,checkRoute,previous,checks){
  if(typeof checks?.current!=='function'||typeof checks?.clear!=='function'||typeof checks?.prepared!=='function'||typeof checks?.matches!=='function'||
     typeof checks?.claim!=='function'||typeof checks?.wireMatches!=='function'||
     (previous===null?leases.has(id):leases.get(id)!==previous||!previous.revoked||!revisions.has(previous)||
       previous.grant.taskId!==g.taskId||previous.grant.revision!==1||g.revision!==2)||
     (previous===null&&g.revision!==1))throw Error('KOUWEN_SCOPE_DENIED')
  const l=makeLease(id,g,text,checkRoute);revisions.set(l,checks);return l
}
export function revisionChecks(l){return l&&revisions.get(l)}
const noTools=req=>!('tools' in req)&&req.tools===undefined||
  own(req,'tools')&&Array.isArray(req.tools)&&req.tools.length===0
const textOnly=(blocks,text)=>Array.isArray(blocks)&&blocks.length===1&&blocks[0]?.type==='text'&&blocks[0].text===text
const emptyArray=x=>Array.isArray(x)&&x.length===0&&Reflect.ownKeys(x).length===1
// Locked official alpha1 session.toolHistory() returns the exact snapshot
// { tools:[], updates:[] } even for the dedicated tool-free preset.
export function emptyToolHistory(history){
  return history===undefined||Array.isArray(history)&&history.length===0||
    (history!==null&&typeof history==='object'&&Object.getPrototypeOf(history)===Object.prototype&&
     Reflect.ownKeys(history).length===2&&exact(history,['tools','updates'])&&
     emptyArray(history.tools)&&emptyArray(history.updates))
}
export const REQUEST_GATE_CODES=Object.freeze(['not_reached','scope_denied','original_prepare','original_failed',
  'scope_retired','provider_denied','model_denied','reasoning_denied','route_denied','admitted'])
export const STREAM_GATE_CODES=Object.freeze(['not_reached','scope_denied','identity_denied','provider_denied',
  'model_denied','token_denied','reasoning_denied','purpose_denied','signal_denied','tools_denied',
  'system_denied','media_denied','tool_history_denied','messages_denied','goal_denied','message_size_denied',
  'wire_fence_denied','route_or_current_denied','admitted'])
export function streamDenial(l,req){
  if(!live(l)||!l.ready||!l.accepted||l.prepared!==1||l.streamed!==0||!req)return 'scope_denied'
  if(req.sessionId!==l.id)return 'identity_denied'
  if(req.provider!==PROVIDER)return 'provider_denied'
  if(req.model!==MODEL)return 'model_denied'
  if(req.maxTokens!==MAX_TOKENS)return 'token_denied'
  if(req.reasoningEffort!=='off')return 'reasoning_denied'
  if(req.purpose!==undefined)return 'purpose_denied'
  if(req.signal?.aborted!==false)return 'signal_denied'
  if(!noTools(req))return 'tools_denied'
  if(req.system!==undefined&&req.system!==PERSONA)return 'system_denied'
  if(req.images!==undefined||req.attachments!==undefined)return 'media_denied'
  if(!emptyToolHistory(req.toolHistory))return 'tool_history_denied'
  if(!Array.isArray(req.messages))return 'messages_denied'
  const revision=revisionChecks(l)
  if(revision){
    if(Buffer.byteLength(JSON.stringify(req.messages))>MAX_GOAL_BYTES*2+MAX_TEXT_BYTES+4096)return 'message_size_denied'
    return revision.matches(req)?null:'messages_denied'
  }
  let users=0
  for(const m of req.messages){
    if(m?.role==='user'&&textOnly(m.content,l.goal)){users++;continue}
    if(m?.role==='system'&&textOnly(m.content,PERSONA))continue
    return m?.role==='user'?'goal_denied':m?.role==='system'?'system_denied':'messages_denied'
  }
  if(users!==1)return 'messages_denied'
  if(Buffer.byteLength(JSON.stringify(req.messages))>MAX_GOAL_BYTES+4096)return 'message_size_denied'
  return null
}
export function streamAllowed(l,req){return streamDenial(l,req)===null}
export function actualText(message){
  if(message?.role!=='assistant'||message.source?.kind!=='model'||message.source.provider!==PROVIDER||
    message.source.model!==MODEL||!Array.isArray(message.content)||message.content.length===0||
    message.content.some(x=>x?.type!=='text'||typeof x.text!=='string'))return null
  const t=message.content.map(x=>x.text).join('\n').trim()
  return validText(t,MAX_TEXT_BYTES)?t:null
}
export function retire(l){if(l){l.revoked=true;l.goal=null;revisionChecks(l)?.clear()}}
export function settle(l){l.terminal=true;l.goal=null;revisionChecks(l)?.clear()}
