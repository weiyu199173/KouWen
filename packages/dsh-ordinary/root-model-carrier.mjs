// MIT. One private, explicitly paired cognitive lane. No Agent/Session/task
// or alternate provider. No raw text in the signed grant or on disk.
import {openSync,closeSync,readSync,fstatSync,lstatSync,realpathSync,writeFileSync,unlinkSync,constants} from 'node:fs'
import {join,basename} from 'node:path'
import {createConnection} from 'node:net'
import {createHash,createHmac,timingSafeEqual} from 'node:crypto'
import {once} from 'node:events'
import {createIndependentRootModel} from './independent-root-model.mjs'
import {createIndependentRootWeb} from './independent-root-web.mjs'
const CAP=32*1024*1024
const hex=(s,n)=>typeof s==='string'&&new RegExp('^[a-f0-9]{'+n+'}$').test(s)
const sha=s=>createHash('sha256').update(s,'utf8').digest('hex')
const mac=(k,a)=>createHmac('sha256',Buffer.from(k,'hex')).update(JSON.stringify(a)).digest('hex')
const equal=(a,b)=>hex(a,64)&&hex(b,64)&&timingSafeEqual(Buffer.from(a,'hex'),Buffer.from(b,'hex'))
const exact=(x,ks)=>x&&typeof x==='object'&&!Array.isArray(x)&&Object.keys(x).length===ks.length&&ks.every(k=>Object.hasOwn(x,k))
const ident=s=>String(s.dev)+':'+String(s.ino)
const ownDir=p=>{try{const s=lstatSync(p,{bigint:true});return realpathSync(p)===p&&s.isDirectory()&&s.uid===BigInt(process.getuid())&&(s.mode&0o777n)===0o700n?ident(s):null}catch{return null}}
const ownSocket=p=>{try{const s=lstatSync(p,{bigint:true});return s.isSocket()&&s.uid===BigInt(process.getuid())&&(s.mode&0o777n)===0o600n?ident(s):null}catch{return null}}
const validControl=x=>exact(x,['rootRequestId','inputHash','goalHash','taskId','revision'])&&
  typeof x.rootRequestId==='string'&&/^[a-f0-9]{24,64}$/.test(x.rootRequestId)&&hex(x.inputHash,64)&&
  hex(x.goalHash,64)&&hex(x.taskId,32)&&Number.isSafeInteger(x.revision)&&x.revision>=1
export function verifyRootModelGrant(g,secret){
  const control=exact(g,['nonce','requestId','payloadHash','visualControl','mac'])
  if(!hex(secret,64)||(!control&&!exact(g,['nonce','requestId','payloadHash','mac']))||!hex(g.nonce,64)||
    typeof g.requestId!=='string'||!/^[a-f0-9]{24,64}$/.test(g.requestId)||!hex(g.payloadHash,64)||
    control&&(!validControl(g.visualControl)||g.visualControl.rootRequestId===g.requestId))return null
  const values=[control?'kouwen-root-model-control-grant-v1':'kouwen-root-model-grant-v1',g.nonce,g.requestId,g.payloadHash]
  if(control)values.push(g.visualControl)
  return equal(g.mac,mac(secret,values))?g:null
}
// Only an authenticated current original control witness may preserve the
// still-unclaimed desktop candidate. Bind its exact task/revision now (it is
// narrower than the original unbound proposal), never mint a new execution.
// Only a completed cognitive proposal from the current authorized input
// creates one execution candidate. Task aliases remain local selections;
// the original Python Root binds their actual current Delegation in its
// signed ordinary lane. This mapping cannot grant Stop or new tools.
export function spokenCandidate(requestId,payload,p){
  if(typeof requestId!=='string'||!/^[a-f0-9]{24,64}$/.test(requestId)||!p||!['reply','clarify'].includes(p.kind)||
     typeof p.message!=='string'||!p.message.isWellFormed()||!p.message.trim()||p.message.includes('\0'))return null
  const explicitSpoken=exact(p,['kind','message','spoken']),detailedShape=p.kind==='reply'&&exact(p,['kind','message','spoken','spokenDetailed'])&&p.spokenDetailed===true
  const detailed=detailedShape&&payload.detailedSpeech===true
  if(!exact(p,['kind','message'])&&!explicitSpoken&&!detailedShape)return null
  if((explicitSpoken||detailedShape||p.kind==='reply')&&payload.voiceReply!==true)return null
  const text=explicitSpoken||detailedShape?p.spoken:p.message
  if(typeof text!=='string'||!text.isWellFormed()||!text.trim()||text.includes('\0')||
      (!detailed&&Array.from(text).length>120)||Buffer.byteLength(text)>16*1024*1024)return null
  return Object.freeze({requestId,textHash:sha(text),kind:detailed?'detailed_reply':p.kind,text})
}
export function ordinaryExecutionCandidate(requestId,payload,p){
  if(typeof requestId!=='string'||!/^[a-f0-9]{24,64}$/.test(requestId)||
    typeof payload?.text!=='string'||typeof p?.goal!=='string'||!p.goal.isWellFormed()||!p.goal.trim()||Buffer.byteLength(p.goal)>8000)return null
  let kind=null
  if(exact(p,['kind','goal'])&&['delegate','continue','independent','revise'].includes(p.kind))kind=p.kind
  if(exact(p,['kind','target','goal'])&&['continue_parallel','revise_parallel'].includes(p.kind)&&
    Array.isArray(payload.parallelTasks)&&payload.parallelTasks.some(row=>row.target===p.target&&
      (row.state==='active'||p.kind==='continue_parallel'&&row.state==='completed')))
    kind=p.kind==='continue_parallel'?'continue':'revise'
  return kind?Object.freeze({requestId,inputHash:sha(payload.text),goalHash:sha(p.goal),kind}):null
}
// Both hashes are already bound to the actual matching execution
// candidate; original native receives the actual user's literal.
export function currentDesktopControlLiteral(payload,control){
 return payload?.task?.state==='active'&&typeof payload.task.goal==='string'&&
  (sha(payload.task.goal)===control.goalHash||sha(payload.task.goal)===control.inputHash)&&payload.capabilities?.visual===true
}
export function bindExistingDesktopControl(v,c){
  if(!v||!validControl(c)||v.lane==='selected'||v.requestId!==c.rootRequestId||
     v.inputHash!==c.inputHash||v.goalHash!==c.goalHash||
     v.taskId!==null&&(v.taskId!==c.taskId||v.revision!==c.revision))return false
  v.taskId=c.taskId;v.revision=c.revision;return true
}
const WEB_FIELDS=['kind','nonce','requestId','taskId','revision','rootRequestId','inputHash','queryHash']
export function verifyRootWebGrant(g,secret){
  return hex(secret,64)&&exact(g,[...WEB_FIELDS,'mac'])&&g.kind==='root-web'&&hex(g.nonce,64)&&hex(g.requestId,24)&&hex(g.taskId,32)&&
    Number.isSafeInteger(g.revision)&&g.revision>0&&typeof g.rootRequestId==='string'&&/^[0-9a-f]{24,64}$/.test(g.rootRequestId)&&hex(g.inputHash,64)&&hex(g.queryHash,64)&&
    equal(g.mac,mac(secret,['kouwen-root-web-grant-v1',...WEB_FIELDS.map(k=>g[k])]))?g:null
}
function readGrant(root,secret){
  let fd
  try{
    fd=openSync(join(root,'root-model-grant.json'),constants.O_RDONLY|constants.O_NOFOLLOW|constants.O_NONBLOCK)
    const s=fstatSync(fd)
    if(!s.isFile()||s.uid!==process.getuid()||s.nlink!==1||(s.mode&0o777)!==0o600||s.size<1||s.size>1024)return null
    const b=Buffer.alloc(1025),n=readSync(fd,b,0,b.length,0);if(n!==s.size)return null
    const raw=b.subarray(0,n).toString('utf8'),g=JSON.parse(raw)
    return JSON.stringify(g)===raw?(verifyRootModelGrant(g,secret)||verifyRootWebGrant(g,secret)):null
  }catch{return null}finally{if(fd!==undefined)closeSync(fd)}
}
function one(socket,signal){
  return new Promise((resolve,reject)=>{
    const parts=[];let size=0
    const clear=()=>{socket.off('data',data);socket.off('close',fail);signal.removeEventListener('abort',fail)}
    const fail=()=>{clear();reject(Error('root input retired'))}
    const data=c=>{parts.push(c);size+=c.length;if(size>CAP)return fail();const end=c.indexOf(10)
      if(end<0)return;if(end!==c.length-1)return fail()
      clear()
      try{const raw=Buffer.concat(parts,size).subarray(0,size-1).toString('utf8'),v=JSON.parse(raw)
        if(JSON.stringify(v)!==raw)throw Error();resolve(v)}catch{reject(Error('root input denied'))}
    }
    socket.on('data',data);socket.once('close',fail);signal.addEventListener('abort',fail,{once:true});if(signal.aborted)fail()
  })
}
export function startIndependentRootModelCarrier(ctx,{root,secret,ownerCurrent,webEnabled=false,clarificationEnabled=false}={}){
  const rootId=typeof root==='string'&&ownDir(root)
  if(!rootId||!hex(secret,64)||typeof ownerCurrent!=='function')return null
  let active=null,closed=false,readyId=null,clarification=null
  const owner={},spent=new Set();const executions=new Map();let webExecution=null,webReadyId=null,visualExecution=null;const desktopExecutions=new Map()
  const owns=()=>{try{return !closed&&ownDir(root)===rootId&&ownerCurrent()===true}catch{return false}}
  const live=a=>owns()&&active===a&&!a.controller.signal.aborted&&ownSocket(a.path)===a.socketId&&
    JSON.stringify(readGrant(root,secret))===JSON.stringify(a.grant)
  const model=createIndependentRootModel(ctx,{owner,verifyCurrentInput:i=>active?.input===i,current:i=>active?.input===i&&live(active)})
  if(!model||!owns())return null
  const web=webEnabled?createIndependentRootWeb(ctx,{owner,verifyCurrentQuery:q=>active?.webQuery===q,current:q=>active?.webQuery===q&&live(active)}):null
  const route=()=>{try{const v=ctx.get('agentDefaultModel').currentSelection();return v?.provider&&v?.model?{provider:v.provider,model:v.model,reasoningEffort:v.reasoningEffort??null}:null}catch{return null}}
  const webPath=join(root,'root-web-ready.json')
  if(web?.available())try{writeFileSync(webPath,JSON.stringify({kind:'root-web-ready',proof:mac(secret,['kouwen-root-web-ready-v1',basename(root)])}),{flag:'wx',mode:0o600});webReadyId=ident(lstatSync(webPath,{bigint:true}))}catch{}
  const readyPath=join(root,'root-model-ready.json')
  try{
    writeFileSync(readyPath,JSON.stringify({kind:'root-model-ready',proof:mac(secret,['kouwen-root-model-ready-v1',basename(root)])}),{flag:'wx',mode:0o600})
    readyId=ident(lstatSync(readyPath,{bigint:true}))
  }catch{model.close();return null}
  async function run(a){
    const {grant:g,controller:c,path}=a
    let socket=null
    try{
      if(!live(a))return
      socket=createConnection({path})
      socket.on('error',()=>c.abort());socket.once('close',()=>c.abort())
      await once(socket,'connect',{signal:c.signal})
      if(!live(a))return
      const read=one(socket,c.signal)
      if(g.kind==='root-web'){
        const fields=WEB_FIELDS.map(k=>g[k])
        socket.write(JSON.stringify({kind:'root-web-task-ready',nonce:g.nonce,requestId:g.requestId,
          proof:mac(secret,['kouwen-root-web-task-ready-v1',...fields])})+'\n')
        const v=await read;socket.on('data',()=>c.abort())
        if(!live(a)||!web||!exact(v,['kind','nonce','requestId','query'])||v.kind!=='root-web-query'||
          v.nonce!==g.nonce||v.requestId!==g.requestId||typeof v.query!=='string'||!v.query.isWellFormed()||
          sha(v.query)!==g.queryHash||!webExecution||webExecution.requestId!==g.rootRequestId||
          webExecution.inputHash!==g.inputHash||webExecution.queryHash!==g.queryHash)return
        const selectedRoute=webExecution.route;webExecution=null
        a.webQuery={requestId:g.requestId,query:v.query}
        const result=await web.run(owner,a.webQuery,selectedRoute,c.signal)
        if(!live(a))return
        const resultJson=JSON.stringify(result)
        const reply=JSON.stringify({kind:'root-web-result',nonce:g.nonce,requestId:g.requestId,resultJson,
          proof:mac(secret,['kouwen-root-web-result-v1',g.nonce,g.requestId,sha(resultJson)])})+'\n'
        if(Buffer.byteLength(reply)<=CAP)socket.end(reply)
        return
      }
      const readyValues=['kouwen-root-model-task-ready-v1',g.nonce,g.requestId,g.payloadHash]
      if(g.visualControl)readyValues.push(g.visualControl)
      socket.write(JSON.stringify({kind:'root-model-task-ready',nonce:g.nonce,requestId:g.requestId,
        proof:mac(secret,readyValues)})+'\n')
      const v=await read
      socket.on('data',()=>c.abort())
      if(!live(a)||!exact(v,['kind','nonce','requestId','payloadJson'])||v.kind!=='root-model-input'||
        v.nonce!==g.nonce||v.requestId!==g.requestId||typeof v.payloadJson!=='string'||!v.payloadJson.isWellFormed()||
        sha(v.payloadJson)!==g.payloadHash)return
      const payload=JSON.parse(v.payloadJson)
      if(JSON.stringify(payload)!==v.payloadJson)return
      a.input={requestId:g.requestId,payload}
      const priorRoute=route()
      // The private control identity is carried in the signed grant ONLY.
      // The model sees the original normal RootIntent user/task context,
      // not task IDs, hashes or an additional execution permission.
      const control=g.visualControl
      const controlCurrent=!control?payload.activeVisual!==true:(a.controlBound&&currentDesktopControlLiteral(payload,control)&&
        desktopExecutions.get(control.rootRequestId)===a.controlCandidate)
      const r=controlCurrent?await model.run(owner,a.input,c.signal):{status:'not_admitted'}
      if(!live(a))return
      const t=r.status==='completed'?r.text:''
      // One actual completed model selection, not another task authority.
      // Never persist text, raw input, context, or a provider credential.
      if(r.status==='completed'&&(!control||controlCurrent&&payload.activeVisual===true)){
        try{
          const p=JSON.parse(t)
          if(clarificationEnabled===true)clarification=spokenCandidate(g.requestId,payload,p)
          const ordinary=ordinaryExecutionCandidate(g.requestId,payload,p)
          if(ordinary&&(!control||ordinary.kind==='independent'))executions.set(g.requestId,ordinary)
          if(payload.capabilities?.visual===true&&(exact(p,['kind','goal'])||payload.appLaunch===true&&exact(p,['kind','goal','appLaunch'])&&p.appLaunch===true||payload.observeOnlyAvailable===true&&exact(p,['kind','goal','observeOnly'])&&p.observeOnly===true)&&p.kind==='visual'&&
            typeof p.goal==='string'&&p.goal.isWellFormed()&&p.goal.trim()&&Buffer.byteLength(p.goal)<=8000)
          {
            const candidate={requestId:g.requestId,inputHash:sha(payload.text),goalHash:sha(p.goal),
              taskId:null,revision:null,ordinal:1,busy:false,last:null,lane:null}
            if(!control)visualExecution=candidate
            desktopExecutions.set(g.requestId,candidate)
          }
          if(!control&&web&&priorRoute&&JSON.stringify(priorRoute)===JSON.stringify(route())&&payload.capabilities?.publicWeb===true&&
             exact(p,['kind','query'])&&p.kind==='web_lookup'&&typeof p.query==='string'&&p.query.isWellFormed()&&p.query.trim()===p.query&&p.query&&Buffer.byteLength(p.query)<=8000)
            webExecution={requestId:g.requestId,inputHash:sha(payload.text),queryHash:sha(p.query),route:priorRoute}
        }catch{}
      }
      const reply=JSON.stringify({kind:'root-model-text',nonce:g.nonce,requestId:g.requestId,status:r.status,text:t,
        proof:mac(secret,['kouwen-root-model-result-v1',g.nonce,g.requestId,r.status,sha(t)])})+'\n'
      if(Buffer.byteLength(reply)<=CAP)socket.end(reply)
    }catch{}finally{
      if(socket&&!socket.destroyed){try{if(!socket.writableEnded)socket.end();await once(socket,'finish',{signal:AbortSignal.timeout(1000)})}catch{}socket.destroy()}
      c.abort()
      if(active===a)active=null
    }
  }
  return Object.freeze({
    poll(){
      if(!owns()){active?.controller.abort();return}
      if(active){if(!live(active))active.controller.abort();return}
      const path=join(root,'root-model.sock'),socketId=ownSocket(path)
      if(!socketId)return
      const g=readGrant(root,secret)
      if(!g||spent.has(g.nonce)||spent.has(g.requestId))return
      spent.add(g.nonce);spent.add(g.requestId)
      let controlCandidate=null,controlBound=false
      if(g.kind!=='root-web'){
        clarification=null;webExecution=null
        if(g.visualControl){
          controlCandidate=desktopExecutions.get(g.visualControl.rootRequestId)
          controlBound=bindExistingDesktopControl(controlCandidate,g.visualControl)
          // Old task may be waiting for real system consent and has not
          // yet claimed the desktop provider. Do not retire that proof
          // for a current signed Stop/ordinary question.
        }else{
          if(visualExecution&&!['desktop','freefall'].includes(visualExecution.lane))desktopExecutions.delete(visualExecution.requestId)
          visualExecution=null
        }
      }
      active={grant:g,path,socketId,controller:new AbortController(),input:null,controlCandidate,controlBound}
      void run(active)
    },
    // Only the original completed exact model clarification can be read,
    // once, by the trusted native Host with the matching request/text hash.
    claimClarification(request){
      const v=clarification
      if(clarificationEnabled!==true||!owns()||!v||!exact(request,['requestId','textHash'])||
        request.requestId!==v.requestId||request.textHash!==v.textHash)return null
      clarification=null;return Object.freeze({requestId:v.requestId,kind:v.kind,text:v.text})
    },
    claimExecution(request,expectedKind=null){
      const v=executions.get(request?.requestId)
      if(!owns()||!v||!exact(request,['requestId','inputHash','goalHash'])||
        v.inputHash!==request.inputHash||v.goalHash!==request.goalHash||
        (expectedKind===null?!['delegate','continue','independent'].includes(v.kind):v.kind!==expectedKind))return false
      executions.delete(v.requestId);return true
    },
    claimVisual(g){
      const v=visualExecution
      if(!owns()||!v||['desktop','freefall'].includes(v.lane)||v.busy||g?.rootRequestId!==v.requestId||g.inputHash!==v.inputHash||g.goalHash!==v.goalHash||
         g.ordinal!==v.ordinal||!hex(g.taskId,32)||!Number.isSafeInteger(g.revision)||g.revision<1||
         v.taskId!==null&&(v.taskId!==g.taskId||v.revision!==g.revision))return null
      v.lane='selected';v.taskId=g.taskId;v.revision=g.revision;v.busy=true;let witness=null,finished=false
      // Current selected-window preview's execution limit belongs here only
      // as a compatibility boundary, not as the future entire-desktop policy.
      return Object.freeze({
       admit(w){if(finished||witness||visualExecution!==v||!owns()||!exact(w,['capture','frameHash'])||
         !hex(w.frameHash,64)||typeof w.capture!=='number'||!Number.isFinite(w.capture)||w.capture<=0||
         v.last&&(w.capture<=v.last.capture||w.frameHash===v.last.frameHash))return false
        witness=Object.freeze({...w});return true},
       finish(known){if(finished)return;finished=true;if(visualExecution!==v)return
        if(known!==true||!witness||!owns()||v.ordinal===2){visualExecution=null;return}
        v.last=witness;v.ordinal++;v.busy=false
       }
      })
    },
    claimFreefallDesktopSession(g){
      const v=desktopExecutions.get(g?.rootRequestId)
      if(!owns()||!v||v.lane!==null||v.busy||g.inputHash!==v.inputHash||g.goalHash!==v.goalHash||
        !hex(g.taskId,32)||!Number.isSafeInteger(g.revision)||g.revision<1||
        v.taskId!==null&&(v.taskId!==g.taskId||v.revision!==g.revision))return null
      v.lane='freefall';v.taskId=g.taskId;v.revision=g.revision
      let finished=false
      return Object.freeze({
        current(){return !finished&&owns()&&desktopExecutions.get(v.requestId)===v&&v.taskId===g.taskId&&v.revision===g.revision},
        close(){if(finished)return;finished=true;if(desktopExecutions.get(v.requestId)===v)desktopExecutions.delete(v.requestId)}
      })
    },
    claimDesktopVisual(g){
      const v=desktopExecutions.get(g?.rootRequestId)
      if(!owns()||!v||['selected','freefall'].includes(v.lane)||v.busy||g.inputHash!==v.inputHash||g.goalHash!==v.goalHash||g.ordinal!==v.ordinal||
         !hex(g.taskId,32)||!Number.isSafeInteger(g.revision)||g.revision<1||
         v.taskId!==null&&(v.taskId!==g.taskId||v.revision!==g.revision))return null
      v.lane='desktop';v.taskId=g.taskId;v.revision=g.revision;v.busy=true;let witness=null,finished=false
      return Object.freeze({
        admit(w){if(finished||witness||desktopExecutions.get(v.requestId)!==v||!owns()||!exact(w,['frameOrdinal','frameHash'])||
          !hex(w.frameHash,64)||!Number.isSafeInteger(w.frameOrdinal)||w.frameOrdinal<1||
          v.last&&w.frameOrdinal<=v.last.frameOrdinal)return false
          witness=Object.freeze({...w});return true},
        finish(known,terminal){if(finished)return;finished=true;if(desktopExecutions.get(v.requestId)!==v)return
          if(known!==true||!witness||!owns()||terminal===true){desktopExecutions.delete(v.requestId);if(visualExecution===v)visualExecution=null;return}
          v.last=witness;v.ordinal++;v.busy=false
        }
      })
    },
    close(){
      desktopExecutions.clear();executions.clear();webExecution=null;visualExecution=null;clarification=null;closed=true;active?.controller.abort();model.close();web?.close()
      try{if(webReadyId&&ownDir(root)===rootId&&ident(lstatSync(webPath,{bigint:true}))===webReadyId)unlinkSync(webPath)}catch{}
      try{if(ownDir(root)===rootId&&ident(lstatSync(readyPath,{bigint:true}))===readyId)unlinkSync(readyPath)}catch{}
    }
  })
}
