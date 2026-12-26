// MIT. The same official alpha.2 credential recipient and preconnected TLS
// implementation, but a separately signed full-desktop, multi-observation
// task lane. No Key to Python, Files, Session/Agent, logs or disk images.
import {openSync,readSync,closeSync,fstatSync,lstatSync,realpathSync,writeFileSync,unlinkSync,renameSync,constants} from 'node:fs'
import {join,basename} from 'node:path'
import {createConnection} from 'node:net'
import {createHash,createHmac,timingSafeEqual} from 'node:crypto'
import {once} from 'node:events'
import {createVisionAuthorization,connectOfficial} from './root-visual-carrier.mjs'

const MAX_BODY=12*1024*1024,MAX_REPLY=65536,FRAME_CAP=MAX_BODY+65536
export const DESKTOP_PROMPT='You are the visual computer-use capability of the same KouWen user task, not a separate assistant. Read the supplied protected desktop image and literal goal. Blacked-out regions are off-limits; never infer or recover secrets. Observe the original image pixel dimensions. For a low-risk user-authorized action, return one canonical Freefall line: move x y, click x y, double x y, rightclick x y, drag x1 y1 x2 y2, scroll x y dx dy, press ctrl+tab (or another real key chord), type "text". No shell commands, scripts, external tools or invented results. With a previous submitted action, independently assess the new image: previous is verified, not_applied, or unknown. If unknown, return needs_user; never blindly repeat. On the first observation previous is none. A reviewRefusal is a local, proven no-input refusal of a prior proposal, not an attempt or authority. Use the new image to choose a different permitted action or needs_user. Never repeat or bypass a protected target, infer blacked-out pixels, or type into an unproven keyboard focus. If no keyboard focus is available, use a visible unmasked application launcher or control. Only when availableApps is present for a current expressly authorized application task, use the native Freefall form open \"exact-registered-id.desktop\" selecting an exact id from that actual directory. No path, folder, argument, URL, arbitrary executable or unlisted app. A submitted open is an OS activation request; verify the requested application from a later actual image and the local afterAppFocus witness (matched/not_matched/unknown); without matched do not claim success or issue more input. If reviewRefusal is app_already_focused, inspect the image without reopening. observeOnly means no action whatsoever: return done or needs_user from the image. existingFocusOnly permits only the exact selected registered-app open form to focus an already existing window, never any keyboard, pointer, or new app launch. The history is a complete recent suffix of the original local task action ledger; earlierRetained counts earlier locally retained actions and earlierVerified/earlierNotApplied describe their actual readback state. Do not invent their details. If the task is satisfied return done with a concise factual summary in the user language. For sensitive, irreversible, financial, external communication, credentials or ambiguously authorized actions return needs_user with a concise explanation before input. Return only JSON with exactly kind (action, done, needs_user), previous, command (one line for action; otherwise empty), summary.'
const hex=(s,n)=>typeof s==='string'&&new RegExp('^[a-f0-9]{'+n+'}$').test(s)
const sha=s=>createHash('sha256').update(s,'utf8').digest('hex')
const mac=(k,a)=>createHmac('sha256',Buffer.from(k,'hex')).update(JSON.stringify(a)).digest('hex')
const equal=(a,b)=>hex(a,64)&&hex(b,64)&&timingSafeEqual(Buffer.from(a,'hex'),Buffer.from(b,'hex'))
const exact=(x,ks)=>x&&typeof x==='object'&&!Array.isArray(x)&&Object.keys(x).length===ks.length&&ks.every(k=>Object.hasOwn(x,k))
const reviewRefusals=new Set(['keyboard_focus_unavailable','keyboard_focus_protected','keyboard_syntax_invalid','pointer_syntax_invalid','pointer_outside_observation','pointer_protected_target','pointer_protected_drag','action_kind_unsupported','app_selection_unavailable','app_registration_changed','app_window_unavailable','app_already_focused','app_activation_not_sent'])
const contextFields=['goal','width','height','afterAction','totalActions','earlierRetained','earlierVerified','earlierNotApplied','history']
const appSensitive=/keepass|1password|bitwarden|lastpass|passbolt|password|secrets?|credential|private key|wallet|banking|密码|口令|密钥|银行|支付|私密|kouwen|叩问/i
function validAppChoices(rows){
 if(!Array.isArray(rows))return false
 const seen=new Set()
 for(const r of rows){
   if(!exact(r,['id','name','categories'])||typeof r.id!=='string'||r.id.length>255||!/^[A-Za-z0-9][A-Za-z0-9._-]*\.desktop$/.test(r.id)||seen.has(r.id)||
      !isText(r.name,512)||!r.name.trim()||/\p{C}/u.test(r.name)||appSensitive.test(r.id+' '+r.name)||!Array.isArray(r.categories)||
      r.categories.some(c=>typeof c!=='string'||c.length>64||!/^[A-Za-z][A-Za-z0-9-]*$/.test(c)||appSensitive.test(c))||
      JSON.stringify([...new Set(r.categories)].sort())!==JSON.stringify(r.categories))return false
   seen.add(r.id)
 }
 return true
}
const isOpen=s=>typeof s==='string'&&/^open "[A-Za-z0-9][A-Za-z0-9._-]*\.desktop"$/.test(s)
function validContextShape(c,g){
 if(!c||typeof c!=='object'||Array.isArray(c))return false
 const keys=[...contextFields]
 if(Object.hasOwn(c,'reviewRefusal')){if(!reviewRefusals.has(c.reviewRefusal)||g.ordinal<=1)return false;keys.push('reviewRefusal')}
 if(Object.hasOwn(c,'availableApps')){if(!validAppChoices(c.availableApps))return false;keys.push('availableApps')}
 if(Object.hasOwn(c,'afterAppFocus')){if(!['matched','not_matched','unknown'].includes(c.afterAppFocus)||!c.afterAction||!isOpen(c.history?.at(-1)?.command))return false;keys.push('afterAppFocus')}
 if(Object.hasOwn(c,'observeOnly')){if(c.observeOnly!==true||c.afterAction||c.totalActions!==0||Object.hasOwn(c,'availableApps')||Object.hasOwn(c,'existingFocusOnly'))return false;keys.push('observeOnly')}
 if(Object.hasOwn(c,'existingFocusOnly')){if(c.existingFocusOnly!==true||!Array.isArray(c.history)||c.history.some(h=>!isOpen(h?.command)))return false;keys.push('existingFocusOnly')}
 return exact(c,keys)
}
const positive=n=>Number.isSafeInteger(n)&&n>0
const ident=s=>String(s.dev)+':'+String(s.ino)
const ownDir=p=>{try{const s=lstatSync(p,{bigint:true});return realpathSync(p)===p&&s.isDirectory()&&s.uid===BigInt(process.getuid())&&(s.mode&0o777n)===0o700n?ident(s):null}catch{return null}}
const ownSocket=p=>{try{const s=lstatSync(p,{bigint:true});return s.isSocket()&&s.uid===BigInt(process.getuid())&&(s.mode&0o777n)===0o600n?ident(s):null}catch{return null}}
export const DESKTOP_GRANT_FIELDS=['kind','nonce','requestId','taskId','revision','rootRequestId','inputHash','goalHash','ordinal','frameOrdinal','bodyHash']
const F=DESKTOP_GRANT_FIELDS
const DIAGNOSTIC_REASONS=new Set(['provider_claim_unconfirmed','provider_authorization_unconfirmed',
 'provider_peer_unconfirmed','provider_body_unconfirmed','provider_tls_unconfirmed','provider_permit_unconfirmed',
 'provider_response_unconfirmed','provider_decision_invalid','provider_result_unconfirmed'])
export function desktopVisualDiagnostic(g,secret,reason,state){
 if(!verifyDesktopVisualGrant(g,secret)||!(state==='completed'&&reason==='none')&&
   (!DIAGNOSTIC_REASONS.has(reason)||!['started','failed'].includes(state)))return null
 return Object.freeze({kind:'root-desktop-visual-diagnostic',reason,state,
   proof:mac(secret,['kouwen-root-desktop-visual-diagnostic-v1',...F.map(k=>g[k]),reason,state])})
}
export function verifyDesktopVisualGrant(g,secret){
 return hex(secret,64)&&exact(g,[...F,'mac'])&&g.kind==='root-desktop-visual'&&hex(g.nonce,64)&&hex(g.requestId,24)&&hex(g.taskId,32)&&positive(g.revision)&&
 typeof g.rootRequestId==='string'&&/^[a-f0-9]{24,64}$/.test(g.rootRequestId)&&hex(g.inputHash,64)&&hex(g.goalHash,64)&&positive(g.ordinal)&&positive(g.frameOrdinal)&&hex(g.bodyHash,64)&&
 equal(g.mac,mac(secret,['kouwen-root-desktop-visual-grant-v1',...F.map(k=>g[k])]))?g:null
}
function readGrant(root,secret){
 let fd
 try{fd=openSync(join(root,'root-desktop-visual-grant.json'),constants.O_RDONLY|constants.O_NOFOLLOW|constants.O_NONBLOCK)
  const s=fstatSync(fd);if(!s.isFile()||s.uid!==process.getuid()||s.nlink!==1||(s.mode&0o777)!==0o600||s.size<1||s.size>2048)return null
  const b=Buffer.alloc(2049),n=readSync(fd,b,0,b.length,0);if(n!==s.size)return null
  const text=b.subarray(0,n).toString('utf8'),g=JSON.parse(text)
  return JSON.stringify(g)===text?verifyDesktopVisualGrant(g,secret):null
 }catch{return null}finally{if(fd!==undefined)closeSync(fd)}
}
function isText(s,bytes){return typeof s==='string'&&s.isWellFormed()&&Buffer.byteLength(s)<=bytes}
export function verifyDesktopVisionBody(bodyText,g){
 try{
   if(!isText(bodyText,MAX_BODY)||sha(bodyText)!==g.bodyHash)return null
   const b=JSON.parse(bodyText)
   if(JSON.stringify(b)!==bodyText||!exact(b,['model','response_format','messages','reasoning_effort'])||b.model!=='deepseek-flash'||b.reasoning_effort!=='none'||
      !exact(b.response_format,['type'])||b.response_format.type!=='json_object'||!Array.isArray(b.messages)||b.messages.length!==2)return null
   const [system,user]=b.messages
   if(!exact(system,['role','content'])||system.role!=='system'||system.content!==DESKTOP_PROMPT||
      !exact(user,['role','content'])||user.role!=='user'||!Array.isArray(user.content)||user.content.length!==2)return null
   const [txt,img]=user.content
   if(!exact(txt,['type','text'])||txt.type!=='text'||!isText(txt.text,128*1024)||!exact(img,['type','image_url'])||img.type!=='image_url'||
       !exact(img.image_url,['url','detail'])||img.image_url.detail!=='original')return null
   const c=JSON.parse(txt.text)
   if(JSON.stringify(c)!==txt.text||!validContextShape(c,g)||!isText(c.goal,128*1024)||sha(c.goal)!==g.goalHash||
      !positive(c.width)||!positive(c.height)||c.width*c.height>16_000_000||typeof c.afterAction!=='boolean'||!Array.isArray(c.history)||[c.totalActions,c.earlierRetained,c.earlierVerified,c.earlierNotApplied].some(n=>!Number.isSafeInteger(n)||n<0)||
      c.totalActions>g.ordinal-1||c.totalActions!==c.earlierRetained+c.history.length||c.earlierRetained!==c.earlierVerified+c.earlierNotApplied||c.totalActions>0&&!c.history.length||
      c.history.some((h,i)=>!exact(h,['state','command'])||!['submitted','readback_verified','readback_not_applied'].includes(h.state)||!isText(h.command,16000)||!h.command.trim()||
        (h.state==='submitted'&&i!==c.history.length-1))||
      (g.ordinal===1&&(c.afterAction||c.totalActions))||c.afterAction!==(c.history[c.history.length-1]?.state==='submitted'))return null
   const prefix='data:image/png;base64,',t=img.image_url.url
   if(typeof t!=='string'||!t.startsWith(prefix)||t.length>MAX_BODY)return null
   const encoded=t.slice(prefix.length),png=Buffer.from(encoded,'base64')
   if(png.length<33||png.length>8*1024*1024||png.toString('base64')!==encoded||
      !png.subarray(0,8).equals(Buffer.from([137,80,78,71,13,10,26,10]))||png.readUInt32BE(8)!==13||png.subarray(12,16).toString()!=='IHDR'||
      png.readUInt32BE(16)!==c.width||png.readUInt32BE(20)!==c.height)return null
   // Keep provider wire exact full-image coordinates. Same PNG hash is OK on
   // a DISTINCT actual producer ordinal, e.g. no-change independent readback.
   return Object.freeze({frameOrdinal:g.frameOrdinal,frameHash:sha(encoded)})
 }catch{return null}
}
export function checkedDesktopModelDecision(body){
 try{
  const r=JSON.parse(body);if(!Array.isArray(r?.choices)||r.choices.length!==1)return null
  const c=r.choices[0];if(c.finish_reason!=='stop'||c.message?.role!=='assistant'||!isText(c.message?.content,4096))return null
  const d=JSON.parse(c.message.content)
  if(!exact(d,['kind','previous','command','summary'])||!['action','done','needs_user'].includes(d.kind)||
     !['none','verified','not_applied','unknown'].includes(d.previous)||!isText(d.command,16000)||!isText(d.summary,4096)||
     (d.kind==='action'?(!d.command.trim()||d.command.includes('\n')||d.command.includes('\r')||d.previous==='unknown'):(d.command!=='')))return null
  return Object.freeze(d)
 }catch{return null}
}
export function desktopDecisionAllowedForContext(decision,context){
 return decision?.kind!=='action'||context?.observeOnly!==true&&(context?.existingFocusOnly!==true||isOpen(decision.command))
}
function one(socket,signal){
 return new Promise((resolve,reject)=>{
  const chunks=[];let size=0
  const clear=()=>{socket.off('data',data);socket.off('close',fail);signal.removeEventListener('abort',fail)}
  const fail=()=>{clear();reject(Error('desktop visual input retired'))}
  const data=c=>{size+=c.length;if(size>FRAME_CAP)return fail();const end=c.indexOf(10);chunks.push(c)
   if(end<0)return;if(end!==c.length-1)return fail();clear()
   try{const s=Buffer.concat(chunks,size).subarray(0,size-1).toString('utf8'),v=JSON.parse(s);if(JSON.stringify(v)!==s)throw Error();resolve(v)}catch{reject(Error('desktop visual frame refused'))}
  }
  socket.on('data',data);socket.once('close',fail);signal.addEventListener('abort',fail,{once:true});if(signal.aborted)fail()
 })
}

export function startIndependentRootDesktopVisualCarrier(ctx,{root,secret,ownerCurrent,claimDesktopVisual}={}){
 const rootId=typeof root==='string'&&ownDir(root)
 if(!rootId||!hex(secret,64)||typeof ownerCurrent!=='function'||typeof claimDesktopVisual!=='function')return null
 let active=null,closed=false,readyId=null,ready=false,lastSeen=null,diagId=null
 const authorization=createVisionAuthorization(ctx)
 const owns=()=>{try{return !closed&&ownDir(root)===rootId&&ownerCurrent()===true}catch{return false}}
 const live=a=>owns()&&active===a&&!a.controller.signal.aborted&&ownSocket(a.path)===a.socketId&&JSON.stringify(readGrant(root,secret))===JSON.stringify(a.grant)
 const readyPath=join(root,'root-desktop-visual-ready.json')
 const diagPath=join(root,'root-desktop-visual-diagnostic.json'),nextDiagPath=join(root,'root-desktop-visual-diagnostic.next')
 // Observability is not permission. The private fixed metadata has no task,
 // goal, frame, command, provider body, credential or exception. Authenticate
 // the current grant via the HMAC only; no stale file can explain a new task.
 function note(a,reason,state){
  if(!owns()||active!==a)return
  let tempId=null
  const gid=path=>{try{const s=lstatSync(path,{bigint:true});return s.isFile()&&s.uid===BigInt(process.getuid())&&s.nlink===1n&&(s.mode&0o777n)===0o600n?ident(s):false}catch(e){return e?.code==='ENOENT'?null:false}}
  try{
   if(gid(diagPath)!==diagId)return
   const row=desktopVisualDiagnostic(a.grant,secret,reason,state);if(!row)return
   writeFileSync(nextDiagPath,JSON.stringify(row),{flag:'wx',mode:0o600})
   tempId=gid(nextDiagPath)
   if(!tempId||!owns()||active!==a||gid(diagPath)!==diagId||gid(nextDiagPath)!==tempId)return
   renameSync(nextDiagPath,diagPath);diagId=gid(diagPath);tempId=null
  }catch{}finally{try{if(tempId&&ownDir(root)===rootId&&gid(nextDiagPath)===tempId)unlinkSync(nextDiagPath)}catch{}}
 }
 void(async()=>{try{const yes=await authorization?.configured()===true;if(!owns())return
   writeFileSync(readyPath,JSON.stringify({kind:'root-desktop-visual-ready',configured:yes,proof:mac(secret,['kouwen-root-desktop-visual-ready-v1',basename(root),yes])}),{flag:'wx',mode:0o600})
   readyId=ident(lstatSync(readyPath,{bigint:true}));ready=yes
 }catch{}})()
 async function run(a){
  const {grant:g,controller:c,path}=a;let socket=null,connection=null,claim=null
  let phase='provider_claim_unconfirmed',succeeded=false
  const at=reason=>{phase=reason;note(a,reason,'started')}
  try{
   at(phase)
   if(!live(a))return
   claim=claimDesktopVisual(g);if(typeof claim?.admit!=='function'||typeof claim?.finish!=='function'||!live(a))return
   at('provider_authorization_unconfirmed')
   const access=await authorization.authorize(c.signal);if(!access||!access.current()||!live(a))return
   at('provider_peer_unconfirmed')
   socket=createConnection({path});socket.on('error',()=>c.abort());socket.once('close',()=>c.abort())
   await once(socket,'connect',{signal:c.signal});if(!live(a))return
   at('provider_body_unconfirmed')
   const input=one(socket,c.signal)
   socket.write(JSON.stringify({kind:'root-desktop-visual-local-ready',nonce:g.nonce,requestId:g.requestId,
    proof:mac(secret,['kouwen-root-desktop-visual-local-ready-v1',...F.map(k=>g[k])])})+'\n')
   const v=await input
   if(!live(a)||!exact(v,['kind','nonce','requestId','payloadJson'])||v.kind!=='root-desktop-visual-body'||v.nonce!==g.nonce||v.requestId!==g.requestId)return
   const witness=verifyDesktopVisionBody(v.payloadJson,g)
   if(!witness||claim.admit(witness)!==true||!live(a))return
   at('provider_tls_unconfirmed')
   connection=await connectOfficial(access.headers,c.signal);if(!access.current()||!live(a))return
   at('provider_permit_unconfirmed')
   const read=one(socket,c.signal),clockNs=process.hrtime.bigint().toString()
   socket.write(JSON.stringify({kind:'root-desktop-visual-task-ready',nonce:g.nonce,requestId:g.requestId,clockNs,
    proof:mac(secret,['kouwen-root-desktop-visual-task-ready-v1',...F.map(k=>g[k]),clockNs])})+'\n')
   const permit=await read;socket.on('data',()=>c.abort())
   if(!live(a)||!exact(permit,['kind','nonce','requestId','deadlineNs','proof'])||permit.kind!=='root-desktop-visual-send'||permit.nonce!==g.nonce||permit.requestId!==g.requestId||
      typeof permit.deadlineNs!=='string'||!/^\d{1,24}$/.test(permit.deadlineNs)||!equal(permit.proof,mac(secret,['kouwen-root-desktop-visual-send-v1',g.nonce,g.requestId,g.bodyHash,permit.deadlineNs])))return
   const deadline=BigInt(permit.deadlineNs),now=process.hrtime.bigint()
   if(deadline<=now||deadline-now>50_000_000n||!access.current()||!live(a))return
   // No filesystem/diagnostic write inside the existing 50ms send aperture.
   phase='provider_response_unconfirmed'
   const body=await connection.send(v.payloadJson,deadline,()=>live(a)&&access.current())
   phase='provider_decision_invalid'
   const decision=checkedDesktopModelDecision(body)
   if(!live(a)||!decision||Buffer.byteLength(body)>MAX_REPLY)return
   const taskContext=JSON.parse(JSON.parse(v.payloadJson).messages[1].content[0].text)
   if(!desktopDecisionAllowedForContext(decision,taskContext))return
   phase='provider_result_unconfirmed'
   claim.finish(true,decision.kind!=='action');claim=null
   socket.end(JSON.stringify({kind:'root-desktop-visual-result',nonce:g.nonce,requestId:g.requestId,bodyJson:body,
    proof:mac(secret,['kouwen-root-desktop-visual-result-v1',g.nonce,g.requestId,sha(body)])})+'\n');succeeded=true
  }catch{}finally{
   note(a,succeeded?'none':phase,succeeded?'completed':'failed')
   if(claim)try{claim.finish(false,true)}catch{}
   connection?.close()
   if(socket&&!socket.destroyed){try{if(!socket.writableEnded)socket.end();await once(socket,'finish',{signal:AbortSignal.timeout(1000)})}catch{}socket.destroy()}
   c.abort();if(active===a)active=null
  }
 }
 return Object.freeze({poll(){if(!owns()){active?.controller.abort();return}if(!ready)return
  if(active){if(!live(active))active.controller.abort();return}
  const path=join(root,'root-desktop-visual.sock'),socketId=ownSocket(path),g=socketId&&readGrant(root,secret)
  if(!g||lastSeen===g.nonce+':'+g.requestId)return
  // The actual root execution claim retains monotonically spent ordinals.
  // Only suppress the same lingering file here, no unlimited historical set.
  lastSeen=g.nonce+':'+g.requestId;active={grant:g,path,socketId,controller:new AbortController()};void run(active)
 },close(){closed=true;ready=false;active?.controller.abort();try{if(readyId&&ownDir(root)===rootId&&ident(lstatSync(readyPath,{bigint:true}))===readyId)unlinkSync(readyPath)}catch{}try{if(diagId&&ownDir(root)===rootId&&ident(lstatSync(diagPath,{bigint:true}))===diagId)unlinkSync(diagPath)}catch{}}})
}
