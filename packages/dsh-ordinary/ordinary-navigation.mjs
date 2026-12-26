// MIT. A navigation capability for the one original, authenticated Desktop
// Client. No cookie/token access, Session creation, prompt, or agent tool.
import {createHash,createHmac,randomUUID,timingSafeEqual} from 'node:crypto'
import {openSync,closeSync,readSync,fstatSync,lstatSync,writeFileSync,renameSync,unlinkSync,constants} from 'node:fs'
import {basename,join} from 'node:path'
const raw=x=>x?.[Symbol.for('cordis.original')]??x
const sha=x=>createHash('sha256').update(x).digest('hex')
const authHash='902f4945667c93cb55d75448b76e217fc38535a172ef74ccbf8e58672532d0b5'
const exact=(x,k)=>x!==null&&typeof x==='object'&&Object.keys(x).length===k.length&&k.every(v=>Object.hasOwn(x,v))
const hex=(x,n)=>typeof x==='string'&&x.length===n&&/^[a-f0-9]+$/.test(x)
const mac=(secret,a)=>createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(a)).digest('hex')
const eq=(a,b)=>hex(a,64)&&hex(b,64)&&timingSafeEqual(Buffer.from(a,'hex'),Buffer.from(b,'hex'))
const ok=value=>({ok:true,value})
// Companion shutdown removes this original, signed ordinary readiness first.
// Do not keep publishing a private Session title for an exited local owner.
export function ordinaryPairReady(root,secret){
  let fd
  try{
    fd=openSync(join(root,'ordinary-ready.json'),constants.O_RDONLY|constants.O_NOFOLLOW|constants.O_NONBLOCK)
    const s=fstatSync(fd)
    if(!s.isFile()||s.uid!==process.getuid()||s.nlink!==1||(s.mode&0o777)!==0o600||s.size<1||s.size>512)return false
    const b=Buffer.alloc(513),n=readSync(fd,b,0,b.length,0);if(n!==s.size)return false
    const text=b.subarray(0,n).toString('utf8'),r=JSON.parse(text)
    return JSON.stringify(r)===text&&exact(r,['kind','proof'])&&r.kind==='ordinary-ready'&&
      eq(r.proof,mac(secret,['kouwen-ordinary-ready-v1',basename(root)]))
  }catch{return false}finally{if(fd!==undefined)closeSync(fd)}
}
// Cordis direct service access requires an inject declaration on the actual
// caller fiber. The ordinary Host did not declare connection; use the same
// explicit get('connection') used by its real RPC registration, without
// weakening any private Desktop authentication or browser-peer check.
function desktopPeerDecision(ctx,peer) {
  try {
    const p=raw(peer),f=p.ctx.fiber,a=f.parent?.fiber
    if(p.principal.kind!=='owner')return 'principal'
    if(p.signal.aborted!==false||f.state!==2||a.state!==2)return 'inactive'
    if(raw(p.ctx.registry)!==raw(ctx.registry))return 'registry'
    if(a.runtime.name!=='host-authentication-desktop')return 'provider'
    if(sha(Function.prototype.toString.call(raw(a.runtime.callback)))!==authHash)return 'fingerprint'
    const connection=ctx.get('connection')
    if(!connection||!connection.browserPeer)return 'connection'
    return raw(connection.browserPeer)===p?'browser':'admitted'
  } catch{return 'unavailable'}
}
export function actualDesktopPeer(ctx,peer) {return desktopPeerDecision(ctx,peer)==='admitted'}
export function safeTitle(title){
  return typeof title==='string'&&title.trim()===title&&title.length>0&&Array.from(title).length<=160&&
    !/[\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069\ud800-\udfff]/u.test(title)?title:null
}
export function officialSessionTitle(ctx,agent){
  try {
    if(raw(ctx.agents.get(agent.session.id))!==raw(agent)||raw(ctx.get('sessions').get(agent.session.id))!==raw(agent.session))return null
    return projectedTitle(ctx,agent.session)
  } catch{return null}
}
function projectedTitle(ctx,session){
  try{return safeTitle(ctx.get('sessionProjections').getProjections(session,['title']).values.title)}catch{return null}
}
const requestKeys=['kind','nonce','taskId','revision','requestId','expiresAtMs','proof']
export function startOrdinaryNavigation(ctx,{root,secret,ownerCurrent}){
  let closed=false,completion=null,pending=null,pinned=null,dispose=null
  const spent=new Set(),alive=()=>!closed&&ownerCurrent()
  const read=()=>{
    let fd
    try{
      fd=openSync(join(root,'ordinary-navigation-grant.json'),constants.O_RDONLY|constants.O_NOFOLLOW|constants.O_NONBLOCK)
      const s=fstatSync(fd);if(!s.isFile()||s.uid!==process.getuid()||s.nlink!==1||(s.mode&0o777)!==0o600||s.size<1||s.size>2048)return null
      const b=Buffer.alloc(2049),n=readSync(fd,b,0,b.length,0);if(n!==s.size)return null
      const raw=b.subarray(0,n).toString('utf8'),g=JSON.parse(raw)
      if(JSON.stringify(g)!==raw||!exact(g,requestKeys)||g.kind!=='ordinary-navigation-request'||!hex(g.nonce,64)||
        !hex(g.taskId,32)||g.revision!==1||!hex(g.requestId,24)||!Number.isSafeInteger(g.expiresAtMs)||
        g.expiresAtMs<=Date.now()||g.expiresAtMs>Date.now()+8000||
        !eq(g.proof,mac(secret,['kouwen-ordinary-navigation-v1',g.nonce,g.taskId,g.revision,g.requestId,g.expiresAtMs])))return null
      return g
    }catch{return null}finally{if(fd!==undefined)closeSync(fd)}
  }
  const write=(name,obj)=>{
    const tmp=join(root,'.nav-'+randomUUID())
    try{if(!alive())return false;writeFileSync(tmp,JSON.stringify(obj),{flag:'wx',mode:0o600});if(!alive())return false;renameSync(tmp,join(root,name));return true}
    catch{return false}finally{try{unlinkSync(tmp)}catch{}}
  }
  // Fixed, bounded, local-only stage observations. No actual session/title,
  // peer identity, contents, credential, token or error string is exported.
  // Reading this file never authorizes/reports a working navigation.
  let diagnostic={kind:'ordinary-navigation-diagnostic',route:'starting',requestReached:false,
    clientApplied:false,generationReady:false,peerAdmitted:false,peerRejected:null,claim:'none',ack:'none'}
  const note=patch=>{
    const next={...diagnostic,...patch}
    if(JSON.stringify(next)!==JSON.stringify(diagnostic)||patch.route!==undefined){
      diagnostic=next;write('ordinary-navigation-diagnostic.json',diagnostic)
    }
  }
  let readyAt=0
  const ready=()=>{
    const now=Date.now();if(now-readyAt<1500)return
    const expiresAtMs=now+4000
    if(write('ordinary-navigation-ready.json',{kind:'ordinary-navigation-ready',expiresAtMs,
      proof:mac(secret,['kouwen-ordinary-navigation-ready-v1',basename(root),expiresAtMs])}))readyAt=now
  }
  let lastTitle=null
  const publishTitle=()=>{
    const c=completion
    if(!alive()||!c)return
    try{
      if(raw(ctx.get('sessions').get(c.session.id))!==raw(c.session))return
      const title=projectedTitle(ctx,c.session)
      if(title===lastTitle)return
      if(write('ordinary-navigation-title.json',{kind:'ordinary-navigation-title',taskId:c.taskId,revision:c.revision,requestId:c.requestId,
        title,proof:mac(secret,['kouwen-ordinary-navigation-title-v1',c.taskId,c.revision,c.requestId,title])}))lastTitle=title
    }catch{}
  }
  const current=(g)=>{
    try{
      const c=completion
      return alive()&&c&&g&&g.taskId===c.taskId&&g.revision===c.revision&&g.requestId===c.requestId&&
        raw(ctx.get('sessions').get(c.session.id))===raw(c.session)
    }catch{return false}
  }
  const result=(g,status)=>write('ordinary-navigation-result-'+g.nonce+'.json',{kind:'ordinary-navigation-result',nonce:g.nonce,status,
    proof:mac(secret,['kouwen-ordinary-navigation-result-v1',g.nonce,status])})
  const clearOwned=()=>{completion=pending=pinned=null;for(const f of ['ordinary-navigation-ready.json','ordinary-navigation-title.json','ordinary-navigation-diagnostic.json'])try{unlinkSync(join(root,f))}catch{}}
  const handle=async(endpoint,payload,signal,peer)=>{
    if(!alive()){clearOwned();return ok(null)}
    if(signal.aborted)return ok(null)
    const decision=desktopPeerDecision(ctx,peer)
    note({requestReached:true,...(decision==='admitted'?{peerAdmitted:true}:
      diagnostic.peerRejected===null?{peerRejected:decision}:{})})
    if(decision!=='admitted')return ok(null)
    if(pinned===null)pinned=raw(peer)
    if(raw(peer)!==pinned)return ok(null)
    if(endpoint==='probe'&&exact(payload,['stage'])&&payload.stage==='applied'){
      note({clientApplied:true});return ok(true)
    }
    if(endpoint==='take'&&exact(payload,[])){
      note({clientApplied:true,generationReady:true});ready();publishTitle();const g=read()
      if(!current(g)||spent.has(g.nonce))return ok(null)
      if(!pending||pending.g.nonce!==g.nonce)pending={g,ticket:randomUUID(),claimed:false}
      return ok(pending.claimed?null:{ticket:pending.ticket})
    }
    if(endpoint==='claim'&&exact(payload,['ticket'])&&pending&&!pending.claimed&&payload.ticket===pending.ticket){
      note({claim:'requested'})
      const g=read()
      if(!current(g)||g.nonce!==pending.g.nonce||spent.has(g.nonce)){note({claim:'denied'});return ok(null)}
      const id=completion.session.id
      let s;try{s=await ctx.sessionController.state({sessionId:id},signal)}catch{note({claim:'denied'});return ok(null)}
      if(!current(read())||read()?.nonce!==g.nonce||signal.aborted||!actualDesktopPeer(ctx,peer)||
        s?.active!==true||typeof s.running!=='boolean'||!Array.isArray(s.queue)||!Array.isArray(s.pendingInput)){note({claim:'denied'});return ok(null)}
      spent.add(g.nonce);pending.claimed=true;note({claim:'admitted'})
      return ok({sessionId:id})
    }
    if(endpoint==='ack'&&exact(payload,['ticket','opened'])&&pending?.claimed&&payload.ticket===pending.ticket&&typeof payload.opened==='boolean'){
      const g=read(),p=pending;pending=null
      if(!current(g)||g.nonce!==p.g.nonce)return ok(null)
      const status=payload.opened?'opened':'not_admitted'
      if(!result(g,status))return ok(null)
      note({ack:status});return ok(true)
    }
    return ok(null)
  }
  try{
    dispose=ctx.get('connection').rpc.handle('/kw-ordinary-navigation',handle)
    note({route:typeof dispose==='function'?'registered':'unavailable'})
  }catch{note({route:'unavailable'})}
  return {
    complete(agent,g){
      const title=officialSessionTitle(ctx,agent)
      if(alive()&&/^session-[a-f0-9]{32}$/.test(agent.session.id)){
        completion={taskId:g.taskId,revision:g.revision,requestId:g.requestId,session:agent.session};pending=null;lastTitle=undefined;publishTitle()
      }
      return title
    },
    close(){closed=true;clearOwned();try{void dispose?.()}catch{}}
  }
}
