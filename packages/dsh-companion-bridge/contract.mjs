import {createHash,createHmac,timingSafeEqual} from 'node:crypto'

export const PROVIDER='deepseek-official', MODEL='deepseek-flash', MAX_TOKENS=1024
export const PRESET='kouwen-native-text'
export const PERSONA='你是虚空叩问。直接回答本人本次明确文字目标；没有看到、执行或独立核验的事情不得声称完成。'
export const MAX_GOAL_BYTES=8192, MAX_TEXT_BYTES=16384
const MAX_GRANT_MS=90000
const leases=new Map()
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
export function live(l){return !!l&&!l.revoked&&!l.terminal&&Date.now()<l.grant.expiresAtMs&&performance.now()<l.deadline}
export function leaseFor(id){return typeof id==='string'?leases.get(id):undefined}
export function addLease(id,g,text,checkRoute){
  if(typeof id!=='string'||!/^session-[a-f0-9]{32}$/.test(id)||leases.has(id)||!g||typeof checkRoute!=='function')throw Error('KOUWEN_SCOPE_DENIED')
  const l={id,grant:g,goal:text,checkRoute,deadline:performance.now()+Math.max(0,g.expiresAtMs-Date.now()),
    revoked:false,terminal:false,ready:false,accepted:false,prepared:0,streamed:0,
    turn:null,matched:false,foreign:false,wirePrepared:0,posts:0,signal:null}
  leases.set(id,l)
  return l
}
const noTools=req=>!('tools' in req)&&req.tools===undefined||
  own(req,'tools')&&Array.isArray(req.tools)&&req.tools.length===0
const textOnly=(blocks,text)=>Array.isArray(blocks)&&blocks.length===1&&blocks[0]?.type==='text'&&blocks[0].text===text
export function streamAllowed(l,req){
  if(!live(l)||!l.ready||!l.accepted||l.prepared!==1||l.streamed!==0||!req||
    req.sessionId!==l.id||req.provider!==PROVIDER||req.model!==MODEL||req.maxTokens!==MAX_TOKENS||
    req.reasoningEffort!=='off'||req.purpose!==undefined||req.signal?.aborted!==false||!noTools(req)||
    (req.system!==undefined&&req.system!==PERSONA)||req.images!==undefined||req.attachments!==undefined||
    !(req.toolHistory===undefined||Array.isArray(req.toolHistory)&&req.toolHistory.length===0)||!Array.isArray(req.messages))return false
  let users=0
  for(const m of req.messages){
    if(m?.role==='user'&&textOnly(m.content,l.goal)){users++;continue}
    if(m?.role==='system'&&textOnly(m.content,PERSONA))continue
    return false
  }
  return users===1&&Buffer.byteLength(JSON.stringify(req.messages))<=MAX_GOAL_BYTES+4096
}
export function actualText(message){
  if(message?.role!=='assistant'||message.source?.kind!=='model'||message.source.provider!==PROVIDER||
    message.source.model!==MODEL||!Array.isArray(message.content)||message.content.length===0||
    message.content.some(x=>x?.type!=='text'||typeof x.text!=='string'))return null
  const t=message.content.map(x=>x.text).join('\n').trim()
  return validText(t,MAX_TEXT_BYTES)?t:null
}
export function retire(l){if(l){l.revoked=true;l.goal=null}}
export function settle(l){l.terminal=true;l.goal=null}
